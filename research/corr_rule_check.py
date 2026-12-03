r"""More stocks when SET50 stocks move apart? Research only.

Why (corr_check.py, 3 Dec): when the market's average correlation is low (below 0.20, the bottom third), plan D
qualifies 63% of the time against 82% when it is high; the drawdown limit is tight and one stock's own fall breaks it.
On 17 Nov 2026 the reading was 0.195.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Base: plan D, 5 lowest 120-day beta at 80% (caps 2 per sector, FIN 3, oil 1), 16 lots, +2%, cap 20.
- Rule N/T: if the average pairwise 60-day correlation of the liquid universe at the start is below T, take the N
  lowest-beta stocks (same caps) instead of 5; otherwise 5. N = 6 / 7 / 8, T = 0.20 (bottom-third edge) and 0.25
  (a neighbour, so one lucky edge does not decide). Same 80% split equally, all Harvested.
- Samples: every start 10-24 December 2010-2025, every 5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first (Protocol's target: qualify about 70%, prize as high as possible):
A rule is GOOD if, in both samples, it qualifies at least 3 points more often than the base and its prize rate is at
most 1 point below the base. It also needs a neighbour (N one up or down, same T; or the other T, same N) that
qualifies at least 1 point more often than the base in both samples. If several are GOOD, take the highest
December prize rate.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe corr_rule_check.py <folder used by december_backtest.py>
"""
import os
import sys
from pathlib import Path

import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from corr_check import avg_corr
from december_backtest import build
from param_check import run
from risk_up import ranked
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

COUNTS, EDGES = (6, 7, 8), (0.20, 0.25)
BASE = "Base: always 5"
name = lambda n, e: f"{n} stocks if corr < {e:.2f}"


def capped(book, order, count):
    picks, used = [], {}
    for symbol in order:
        group = book.group(symbol)
        cap = 3 if group == "FIN" else 1 if group == "OIL" else 2
        if used.get(group, 0) >= cap:
            continue
        picks.append(symbol)
        used[group] = used.get(group, 0) + 1
        if len(picks) == count:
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
            corr = avg_corr(data.returns, book.universe(pos), pos, 60)
            results = {n: run(market, ws, mc.DAYS, make_plan(book, pos, capped(book, order, n), 0.80, mode), goal=2.0, split=16, cap=20)
                       for n in (5,) + COUNTS}
            versions = {BASE: 5, **{name(n, e): (n if corr < e else 5) for n in COUNTS for e in EDGES}}
            for version, n in versions.items():
                rows.append({**results[n], "Sample": sample, "Version": version, "Corr": corr, "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "corr_rule_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Version", "Sample"], sort=False).agg(Q=("qualifies", pct), P=("prize", pct), DD=("dd", "median")).unstack("Sample")
    low = t[t.Corr < 0.20].groupby(["Version", "Sample"], sort=False).agg(Q=("qualifies", pct), P=("prize", pct)).unstack("Sample")
    print(pd.concat([out, low.add_prefix("Low-corr starts ")], axis=1).round(1).to_string())

    qgain = out["Q"].sub(out["Q"].loc[BASE], axis=1)
    pdrop = out["P"].loc[BASE] - out["P"]
    passes = lambda v, q: (qgain.loc[v] >= q).all()
    good = []
    for n in COUNTS:
        for e in EDGES:
            v = name(n, e)
            if not (passes(v, 3) and (pdrop.loc[v] <= 1).all()):
                continue
            neighbours = [name(m, e) for m in (n - 1, n + 1) if m in COUNTS] + [name(n, f) for f in EDGES if f != e]
            if any(passes(w, 1) for w in neighbours):
                good.append(v)
    best = max(good, key=lambda v: out.loc[v, ("P", "December")]) if good else None
    print("\nGOOD:", good or "none")
    print("GATE:", f"CHOSEN {best}" if best else "no rule passes; keep always 5")


if __name__ == "__main__":
    main()
