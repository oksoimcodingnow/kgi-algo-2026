r"""At most 1 oil-linked stock instead of 2 in the submitted plan? Research only.

Why (3 Dec): on the real 2-23 Nov contest dates the plan picked PTTEP and PTT, both fell 11-13%, and it ranked last.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Base: submitted plan, 5 lowest 120-day beta at 80%, caps 2 per sector / FIN 3 / oil 2, 16 lots, +2%, cap 20.
- Test: same, but oil-linked (PTT PTTEP OR TOP BCP PTTGC IVL) at most 1.
- Same run() as param_check.py. Samples: every start 10-24 December 2010-2025, every 5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first. This is a safety change, so it only has to be no worse:
ADOPT if, in both samples, prize is at most 0.5 points below the base and qualify is at most 1 point below the base.
Shown too: how often the cap changes the picks, and the worst 5% of returns.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe oil_cap_check.py <folder used by december_backtest.py>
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


def capped(book, order, oil_cap):
    picks, used = [], {}
    for symbol in order:
        group = book.group(symbol)
        cap = 3 if group == "FIN" else oil_cap if group == "OIL" else 2
        if used.get(group, 0) >= cap:
            continue
        picks.append(symbol)
        used[group] = used.get(group, 0) + 1
        if len(picks) == 5:
            break
    return picks


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 200)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos, mode = ws - 1, plans(book, ws - 1)[0]
            order = ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()})
            base = capped(book, order, 2)
            assert base == book.capped(order, 5)
            for version, core in (("Oil cap 2 (submitted)", base), ("Oil cap 1", capped(book, order, 1))):
                result = run(market, ws, mc.DAYS, make_plan(book, pos, core, 0.80, mode), goal=2.0, split=16, cap=20)
                rows.append({**result, "Sample": sample, "Version": version, "Changed": core != base, "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "oil_cap_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Sample", "Version"], sort=False).agg(Qualify=("qualifies", pct), Prize=("prize", pct), Median=("ret", "median"),
                                                            Worst5=("ret", lambda r: r.quantile(0.05)), Changed=("Changed", pct))
    print(out.round(2).to_string())
    ok = all(out.loc[(s, "Oil cap 2 (submitted)"), "Prize"] - out.loc[(s, "Oil cap 1"), "Prize"] <= 0.5
             and out.loc[(s, "Oil cap 2 (submitted)"), "Qualify"] - out.loc[(s, "Oil cap 1"), "Qualify"] <= 1
             for s in ("December", "All months"))
    print("\nGATE:", "ADOPT oil cap 1" if ok else "keep oil cap 2")


if __name__ == "__main__":
    main()
