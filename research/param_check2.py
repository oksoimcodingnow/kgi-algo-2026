r"""Second sweep around the submitted plan (Low beta 5 at 80%, Harvest 8 lots, +2%, cap 20). Research only.

8 lots was the edge of the first sweep (param_check.py) and the best, so this goes further.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Same run() as param_check.py (checked there against star_portfolio.run), same data, costs and qualification.
- Base: 5 lowest 120-day beta at 80%, 8 lots, goal +2%, cap 20.
- Grid L: lots 6 / 8 / 12 / 16 x goal 1.5 / 2.0 / 2.5 % (cap 20, 80%).
- Grid C: cap 15 / 30 (8 lots, +2%, 80%).
- Grid M: money 75% / 90% (8 lots, +2%, cap 20).
- Samples: every start 10-24 December 2010-2025, every 5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first: BETTER only if, in each of the 4 cells (December / all months x 2010-2017 / 2018-2025), its prize
rate is at least 1 point above the base, and its qualify rate is no more than 3 points below the base in both samples.
In grid L, the setting's neighbours (next lots up and down at the same goal, next goal up and down at the same lots,
where they exist) must also have a prize rate at or above the base in both samples.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe param_check2.py <folder used by december_backtest.py>
"""
import os
import sys
from pathlib import Path

import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build
from param_check import run
from risk_up import ranked
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

LOTS, GOALS = (6, 8, 12, 16), (1.5, 2.0, 2.5)
name = lambda lots, goal, cap=20, size=0.80: f"lots {lots} goal {goal:.1f}% cap {cap} money {size:.0%}"
BASE = name(8, 2.0)


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 220)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    grid = {name(l, g): (l, g, 20, 0.80) for l in LOTS for g in GOALS}
    grid.update({name(8, 2.0, c): (8, 2.0, c, 0.80) for c in (15, 30)})
    grid.update({name(8, 2.0, 20, m): (8, 2.0, 20, m) for m in (0.75, 0.90)})
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos, mode = ws - 1, plans(book, ws - 1)[0]
            core = book.capped(ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()}), 5)
            made = {}
            for version, (lots, goal, cap, size) in grid.items():
                plan = made.setdefault(size, make_plan(book, pos, core, size, mode))
                rows.append({**run(market, ws, mc.DAYS, plan, goal=goal, split=lots, cap=cap), "Sample": sample, "Version": version,
                             "Half": "2010-2017" if data.dates[ws][:4] <= "2017" else "2018-2025", "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "param_check2_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    overall = t.groupby(["Version", "Sample"], sort=False).agg(Q=("qualifies", pct), P=("prize", pct), Trades=("trades", "mean")).unstack("Sample")
    cells = t.groupby(["Version", "Sample", "Half"], sort=False)["prize"].agg(pct).unstack(["Sample", "Half"])
    print(pd.concat([overall, cells.add_prefix("Prize ")], axis=1).round(1).to_string())

    margin = cells.sub(cells.loc[BASE], axis=1)
    qdrop = overall["Q"].loc[BASE] - overall["Q"]
    better = []
    for version, (lots, goal, cap, size) in grid.items():
        if version == BASE or not ((margin.loc[version] >= 1).all() and (qdrop.loc[version] <= 3).all()):
            continue
        if cap == 20 and size == 0.80:
            i, j = LOTS.index(lots), GOALS.index(goal)
            near = [name(LOTS[k], goal) for k in (i - 1, i + 1) if 0 <= k < len(LOTS)] + [name(lots, GOALS[k]) for k in (j - 1, j + 1) if 0 <= k < len(GOALS)]
            if any((overall.loc[n, "P"] < overall.loc[BASE, "P"]).any() for n in near):
                continue
        better.append(version)
    print("\nGATE:", f"BETTER than the submitted setting: {better}" if better else "nothing beats the submitted setting everywhere; keep 8 lots, +2%, cap 20, 80%")


if __name__ == "__main__":
    main()
