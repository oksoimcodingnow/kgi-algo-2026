r"""Do financial statements help pick stocks for a 20-day contest? Research only (outside data: not for submission
until KGI allows it).

Data: consolidated annual statements from Settrade's public API (fetched by a scratch script into fundamentals.csv:
Symbol, Year, NetProfit to parent, Equity of parent, Liabilities). Today's SET50 list (survivorship bias).

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- No look-ahead: a start in year Y uses fiscal year Y-1 from 1 April, otherwise Y-2.
- Measures: ROE = profit / equity (equity > 0); Growth = profit / last year's profit - 1 (both profits > 0);
  Low debt = - liabilities / equity. Higher is better for all three.
- Test 1, every start 10-24 December and every 5th start in all months, 2011-2025, liquid universe as usual:
  split stocks with a value into thirds; top third minus bottom third average 20-day return (no costs).
  A measure PREDICTS if the gap is at least +0.5 points in both samples and above 0 in both halves
  (2011-2017, 2018-2025) of the all-months sample.
- Test 2, only for measures that predict: D (Low beta 5 at 80%, 8 lots, +2%) picked only from stocks in the better
  half of that measure. GOOD if, in both samples, prize is at least 2 points above D and qualify at most 5 points lower.
  (All three are run and shown; only predicting measures can be GOOD.)
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe fund_check.py <folder used by december_backtest.py> <fundamentals.csv>
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build
from param_check import run
from risk_up import ranked
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

MEASURES = ("ROE", "Growth", "Low debt")


def measures(fund, day):
    year = int(day[:4]) - (1 if day[5:] >= "04-01" else 2)
    now = fund[fund["Year"] == year].set_index("Symbol")
    before = fund[fund["Year"] == year - 1].set_index("Symbol")["NetProfit"]
    out = {}
    eq, profit = now["Equity"], now["NetProfit"]
    out["ROE"] = (profit / eq)[eq > 0].dropna().to_dict()
    prior = before.reindex(now.index)
    out["Growth"] = (profit / prior - 1)[(profit > 0) & (prior > 0)].dropna().to_dict()
    out["Low debt"] = (-now["Liabilities"] / eq)[eq > 0].dropna().to_dict()
    return out


def main():
    folder, fund_path = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    fund = pd.read_csv(fund_path)
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 220)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    prices, days = data.prices, mc.DAYS
    starts = [ws for ws in range(260, len(index) - days + 1) if "2011" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]

    gaps, rows = [], []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos, day = ws - 1, data.dates[ws]
            names = book.universe(pos)
            move = {s: (prices[s].iat[ws + days - 1] / prices[s].iat[pos] - 1) * 100 for s in names}
            values = measures(fund, day)
            for name, value in values.items():
                have = [s for s in names if s in value and np.isfinite(move[s])]
                if len(have) >= 9:
                    order = sorted(have, key=lambda s: value[s])
                    k = len(order) // 3
                    gaps.append({"Sample": sample, "Measure": name, "Year": day[:4],
                                 "Gap": np.mean([move[s] for s in order[-k:]]) - np.mean([move[s] for s in order[:k]])})
            mode = plans(book, pos)[0]
            beta_score = {s: -b for s, b in book.beta(pos, 120).items()}
            order = ranked(book, pos, beta_score)
            versions = {"D": order}
            for name, value in values.items():
                have = [s for s in names if s in value]
                good = set(sorted(have, key=lambda s: value[s])[len(have) // 2:])
                versions[f"D, better half by {name}"] = [s for s in order if s in good]
            for name, ordered in versions.items():
                core = book.capped(ordered, 5)
                if len(core) < 5:
                    continue
                result = run(market, ws, days, make_plan(book, pos, core, 0.80, mode), goal=2.0, split=8)
                rows.append({**result, "Sample": sample, "Version": name, "Mode": mode, "Start": day})

    g = pd.DataFrame(gaps)
    g["Half"] = np.where(g["Year"] <= "2017", "2011-2017", "2018-2025")
    one = g.groupby(["Measure", "Sample"])["Gap"].mean().unstack()
    halves = g[g["Sample"] == "All months"].groupby(["Measure", "Half"])["Gap"].mean().unstack()
    print("TEST 1: top third minus bottom third, average 20-day points\n" + pd.concat([one, halves], axis=1).round(2).to_string())
    predicts = [m for m in MEASURES if m in one.index and (one.loc[m] >= 0.5).all() and (halves.loc[m] > 0).all()]
    print("Predicts:", predicts or "none")

    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "fund_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Sample", "Version"], sort=False).agg(N=("ret", "size"), Qualify=("qualifies", pct), Prize=("prize", pct),
                                                            Median=("ret", "median"))
    print("\nTEST 2: contests (8 lots, +2%)\n" + out.round(2).to_string())
    good = [m for m in predicts if all(out.loc[(s, f"D, better half by {m}"), "Prize"] - out.loc[(s, "D"), "Prize"] >= 2
                                       and out.loc[(s, "D"), "Qualify"] - out.loc[(s, f"D, better half by {m}"), "Qualify"] <= 5
                                       for s in ("December", "All months"))]
    print("\nGATE:", f"GOOD: {good}" if good else "no financial-statement filter passes both tests")


if __name__ == "__main__":
    main()
