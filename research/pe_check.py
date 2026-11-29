r"""Does a low P/E help pick stocks for a 20-day contest? Research only (outside data: not for submission until KGI allows it).

Data: basic EPS from consolidated annual statements (Settrade public API) and split events (Yahoo), fetched by a
scratch script into eps.csv and splits.csv. Prices: the same split-adjusted Yahoo closes as the other tests.

RULES, fixed BEFORE this script was run, same as fund_check.py. Do not tune them on these results.
- No look-ahead: a start in year Y uses fiscal year Y-1 from 1 April, otherwise Y-2.
- EPS is put on today's share basis: divided by every split ratio dated after 31 December of its fiscal year.
- Measure: earnings yield = EPS / last close before the start (1 / P/E; losses give a negative yield). Higher = cheaper.
- Test 1: top third (cheapest) minus bottom third, average 20-day return, no costs. PREDICTS if at least +0.5 points
  in both samples and above 0 in both halves (2011-2017, 2018-2025) of the all-months sample.
- Test 2: D picked only from the cheaper half. GOOD if it predicts and, in both samples, prize is at least 2 points
  above D and qualify at most 5 points lower.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe pe_check.py <folder used by december_backtest.py> <folder with eps.csv and splits.csv>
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


def main():
    folder, fund = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    eps, splits = pd.read_csv(fund / "eps.csv"), pd.read_csv(fund / "splits.csv")
    factor = {}
    for row in eps.itertuples():
        later = splits[(splits["Symbol"] == row.Symbol) & (splits["Date"] > f"{row.Year}-12-31")]["Ratio"]
        factor[(row.Symbol, row.Year)] = row.EPS / float(np.prod(later)) if len(later) else row.EPS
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
    i = max(i for i, d in enumerate(data.dates) if d <= "2017-12-29")
    print("Check: PTT close at end-2017 =", round(float(prices["PTT"].iat[i]), 2), "(about 40-50 means split-adjusted)")
    starts = [ws for ws in range(260, len(index) - days + 1) if "2011" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]

    gaps, rows = [], []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos, day = ws - 1, data.dates[ws]
            year = int(day[:4]) - (1 if day[5:] >= "04-01" else 2)
            names = book.universe(pos)
            value = {s: factor[(s, year)] / prices[s].iat[pos] for s in names if (s, year) in factor and prices[s].iat[pos] > 0}
            move = {s: (prices[s].iat[ws + days - 1] / prices[s].iat[pos] - 1) * 100 for s in names}
            have = [s for s in value if np.isfinite(move[s]) and np.isfinite(value[s])]
            if len(have) >= 9:
                order = sorted(have, key=lambda s: value[s])
                k = len(order) // 3
                gaps.append({"Sample": sample, "Year": day[:4], "Gap": np.mean([move[s] for s in order[-k:]]) - np.mean([move[s] for s in order[:k]]),
                             "MedianPE": float(np.median([1 / value[s] for s in have if value[s] > 0]))})
            mode = plans(book, pos)[0]
            order = ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()})
            cheap = set(sorted(value, key=lambda s: value[s])[len(value) // 2:])
            for name, ordered in (("D", order), ("D, cheaper half by P/E", [s for s in order if s in cheap])):
                core = book.capped(ordered, 5)
                if len(core) < 5:
                    continue
                result = run(market, ws, days, make_plan(book, pos, core, 0.80, mode), goal=2.0, split=8)
                rows.append({**result, "Sample": sample, "Version": name, "Start": day})

    g = pd.DataFrame(gaps)
    g["Half"] = np.where(g["Year"] <= "2017", "2011-2017", "2018-2025")
    one = g.groupby("Sample")["Gap"].mean()
    halves = g[g["Sample"] == "All months"].groupby("Half")["Gap"].mean()
    print("Median P/E of the universe (sanity):", round(g["MedianPE"].median(), 1))
    print("TEST 1: cheapest third minus dearest third, average 20-day points:", one.round(2).to_dict(), "halves:", halves.round(2).to_dict())
    predicts = bool((one >= 0.5).all() and (halves > 0).all())
    print("Predicts:", predicts)

    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "pe_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Sample", "Version"], sort=False).agg(N=("ret", "size"), Qualify=("qualifies", pct), Prize=("prize", pct), Median=("ret", "median"))
    print("\nTEST 2: contests (8 lots, +2%)\n" + out.round(2).to_string())
    good = predicts and all(out.loc[(s, "D, cheaper half by P/E"), "Prize"] - out.loc[(s, "D"), "Prize"] >= 2
                            and out.loc[(s, "D"), "Qualify"] - out.loc[(s, "D, cheaper half by P/E"), "Qualify"] <= 5 for s in ("December", "All months"))
    print("\nGATE:", "GOOD: low P/E filter" if good else "low P/E does not pass both tests")


if __name__ == "__main__":
    main()
