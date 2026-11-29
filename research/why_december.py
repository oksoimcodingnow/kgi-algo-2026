"""Why does Low beta 5 do better in December? Research only, explains past results, picks nothing.

Questions, with what counts as an answer fixed BEFORE this script was run:
1. SET50's path: compare low beta's excess in December and other months within the same SET50 bands
   (SET50 over the contest below -2%, -2% to +2%, above +2%). If December is less than 1 point better
   inside the bands, December's edge is mostly that SET50 fell in those windows.
2. A few lucky stocks: drop the best stock from every contest (no costs, equal weight, held 20 days).
   If December's edge over other months shrinks by more than half, it came from a few stocks.
3. Calm stocks in December: split liquid stocks into beta thirds each start. If the low-beta third beats
   the high-beta third by at least 1 point more in December than in other months, in at least 60% of years,
   that is a December effect on calm stocks (for example tax-saving funds buying big stocks before year end).

From D:\\Medal\\kgi-algo-2026\\research:
    ..\\tradesim\\.venv\\Scripts\\python.exe why_december.py <folder used by december_backtest.py>
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build
from risk_up import ranked
from year_test import Data


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 220)
    frames, index = mc.load()
    data = Data()
    book = sp.Rulebook(data, frames, costs)
    prices, market = data.prices, index["Close"].to_numpy()
    days = mc.DAYS

    # Question 1 uses the saved contest results (Harvest, costs, 5 stocks at 80%).
    table = pd.read_csv(mc.ROOT / "research" / "pick_check_contests.csv")
    lb = table[table["Version"] == "Beta 120 (ours)"].copy()
    lb["Dec"] = lb["Start"].str[5:7] == "12"
    lb = lb[lb["Dec"] | (lb["Sample"] == "All months")].drop_duplicates("Start")
    lb["excess"] = lb["ret"] - lb["set50"]
    lb["Band"] = pd.cut(lb["set50"], [-100, -2, 2, 100], labels=["SET50 < -2%", "-2% to +2%", "SET50 > +2%"])
    q1 = lb.groupby(["Band", "Dec"], observed=True).agg(N=("excess", "size"), Excess=("excess", "median"),
                                                         Prize=("prize", lambda p: p.mean() * 100)).unstack("Dec")
    print("1. LOW BETA EXCESS BY SET50 BAND (median points; Dec = True)\n" + q1.round(2).to_string())
    share = lb.groupby("Dec")["Band"].value_counts(normalize=True).unstack().mul(100).round(0)
    print("Share of starts in each band (%):\n" + share.to_string())
    gaps = q1["Excess"][True] - q1["Excess"][False]
    print(f"December minus other months inside bands: {gaps.round(2).to_dict()}  -> "
          f"{'mostly SET50 path' if gaps.abs().max() < 1 else 'December still better inside bands'}")

    # Questions 2 and 3 use plain prices: no costs, equal weight, held 20 days.
    rows, thirds = [], []
    for ws in range(260, len(index) - days):
        day = data.dates[ws]
        if not "2010" <= day[:4] <= "2025":
            continue
        dec = "12-10" <= day[5:] <= "12-24"
        if not dec and ws % 5:
            continue
        pos = ws - 1
        bench = (market[ws + days - 1] / market[pos] - 1) * 100
        names = book.universe(pos)
        betas = book.beta(pos, 120)
        picks = book.capped(ranked(book, pos, {s: -b for s, b in betas.items()}), 5)
        moves = {s: (prices[s].iat[ws + days - 1] / prices[s].iat[pos] - 1) * 100 for s in names}
        moves = {s: m for s, m in moves.items() if np.isfinite(m)}
        got = [moves[s] for s in picks if s in moves]
        if len(got) == 5:
            rows.append({"Year": day[:4], "Dec": dec, "All5": np.mean(got) - bench, "Drop best": np.mean(sorted(got)[:-1]) - bench})
        ok = [s for s in names if s in betas.index and s in moves]
        if len(ok) >= 9:
            order = sorted(ok, key=lambda s: betas[s])
            k = len(order) // 3
            thirds.append({"Year": day[:4], "Dec": dec, "Low minus high": np.mean([moves[s] for s in order[:k]]) - np.mean([moves[s] for s in order[-k:]]),
                           "Low minus SET50": np.mean([moves[s] for s in order[:k]]) - bench})
    two = pd.DataFrame(rows)
    q2 = two.groupby("Dec")[["All5", "Drop best"]].mean()
    edge_all, edge_drop = q2.loc[True, "All5"] - q2.loc[False, "All5"], q2.loc[True, "Drop best"] - q2.loc[False, "Drop best"]
    print("\n2. LOW BETA 5, NO COSTS: average points vs SET50 (Dec = True)\n" + q2.round(2).to_string())
    print(f"December edge: all 5 {edge_all:+.2f}, without each contest's best stock {edge_drop:+.2f} -> "
          f"{'a few stocks' if abs(edge_drop) < abs(edge_all) / 2 else 'not just a few stocks'}")

    three = pd.DataFrame(thirds)
    q3 = three.groupby("Dec")[["Low minus high", "Low minus SET50"]].mean()
    print("\n3. BETA THIRDS, NO COSTS: average points (Dec = True)\n" + q3.round(2).to_string())
    by_year = three.groupby(["Year", "Dec"])["Low minus high"].mean().unstack()
    years_better = ((by_year[True] - by_year[False]) > 0).mean() * 100
    print("Low minus high by year:\n" + by_year.T.round(1).to_string())
    gap = q3.loc[True, "Low minus high"] - q3.loc[False, "Low minus high"]
    print(f"December gap {gap:+.2f} points, December better in {years_better:.0f}% of years -> "
          f"{'December effect on calm stocks' if gap >= 1 and years_better >= 60 else 'no clear December effect on calm stocks'}")


if __name__ == "__main__":
    main()
