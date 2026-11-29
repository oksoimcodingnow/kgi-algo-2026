r"""Does 8 Harvest lots (instead of 4) also suit the SUBMITTED rule? Research only.

Submitted rule: Momentum 10 at 70% if SET50 rose more than 5% over 63 days, otherwise Defensive (all liquid names at 60%).
Also shown: Low beta 5 at 80% (the planned falling-market switch).

RULES, fixed BEFORE this script was run: same run() as param_check.py (Harvest +1%, cap 20), lots 4 vs 8,
every start 10-24 December 2010-2025 and every 5th start in all months.
GATE: use 8 lots in the submitted rule only if, in BOTH samples, its prize rate is not lower than 4 lots
and its qualify rate is no more than 2 points lower.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe sub_lots_check.py <folder used by december_backtest.py>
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


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos = ws - 1
            mode, defensive, attack = plans(book, pos)
            submitted = make_plan(book, pos, attack["core"], 0.70, mode) if mode == "Abundance" else defensive
            low = make_plan(book, pos, book.capped(ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()}), 5), 0.80, mode)
            for name, plan in (("Submitted rule", submitted), ("Low beta 5 at 80%", low)):
                for lots in (4, 8):
                    rows.append({**run(market, ws, mc.DAYS, plan, split=lots), "Sample": sample, "Version": name, "Lots": lots})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    out = t.groupby(["Sample", "Version", "Lots"], sort=False).agg(N=("ret", "size"), Qualify=("qualifies", "mean"), Prize=("prize", "mean"),
                                                                    Median=("ret", "median"), Trades=("trades", "mean"))
    out[["Qualify", "Prize"]] *= 100
    print(out.round(2).to_string())
    ok = all(out.loc[(s, "Submitted rule", 8), "Prize"] >= out.loc[(s, "Submitted rule", 4), "Prize"]
             and out.loc[(s, "Submitted rule", 4), "Qualify"] - out.loc[(s, "Submitted rule", 8), "Qualify"] <= 2
             for s in ("December", "All months"))
    print("GATE:", "PASS, use 8 lots in the submitted rule" if ok else "FAIL, keep 4 lots in the submitted rule")


if __name__ == "__main__":
    main()
