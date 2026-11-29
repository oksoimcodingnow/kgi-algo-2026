"""Is Low beta 5 at 90% real, or a December fluke? Research only.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Same long public price history as december_backtest.py (today's SET50 list, so survivorship bias), Harvest on.
- Test A, all months: a start every 5th trading day, 2010-2025, 20-day contests.
  Versions: Defensive (control), Submitted rule, Low beta 5 at 90%.
- Test B, neighbours: every start 10-24 December, low beta with 3, 5 or 8 stocks at 80%, 90% or 95%.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATES, fixed first.
A1. Low beta beats Defensive outside December: in Recession starts of all months, prize at least 10% and above
    Defensive's, and qualifies in at least 70%.
A2. December is special only if December's Recession prize rate is more than twice the other months'.
B.  Robust if at least 6 of the 9 neighbours qualify in at least 50% of starts and win a prize in more years than Defensive.

From D:\\Medal\\kgi-algo-2026\\research (folder = the one december_backtest.py used):
    ..\\tradesim\\.venv\\Scripts\\python.exe low_beta_check.py <folder>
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
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data


def low_beta(book, pos, mode, count, size):
    score = {s: -b for s, b in book.beta(pos, 120).items()}
    return make_plan(book, pos, book.capped(ranked(book, pos, score), count), size, mode)


def prize(table):
    table["prize"] = table["qualifies"] & (table["ret"] >= 0) & (table["ret"] - table["set50"] >= 2)
    return table


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 230)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}
    run = lambda ws, plan: sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, "A", use_bets=False)[0]
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]

    # Test A
    rows = []
    for ws in starts[::5]:
        mode, defensive, attack = plans(book, ws - 1)
        rule = make_plan(book, ws - 1, attack["core"], 0.70, mode) if mode == "Abundance" else defensive
        for name, plan in {"Defensive": defensive, "Submitted rule": rule, "Low beta 5 at 90%": low_beta(book, ws - 1, mode, 5, 0.90)}.items():
            rows.append({**run(ws, plan), "Version": name, "Mode": mode, "Start": data.dates[ws], "Dec": data.dates[ws][5:7] == "12"})
    a = prize(pd.DataFrame(rows))
    a.round(4).to_csv(mc.ROOT / "research" / "low_beta_check_all_months.csv", index=False)
    out = a.groupby(["Mode", "Version"]).agg(N=("ret", "size"), Qualify=("qualifies", "mean"), Prize=("prize", "mean"),
                                             Median=("ret", "median"), Excess=("ret", lambda r: (r - a.loc[r.index, "set50"]).median()))
    out[["Qualify", "Prize"]] *= 100
    print("TEST A: every 5th start, 2010-2025\n" + out.round(2).to_string())
    by_year = a[(a["Version"] == "Low beta 5 at 90%") & (a["Mode"] == "Recession")].groupby(a["Start"].str[:4])["prize"].agg(["size", "sum"])
    print("\nLow beta, Recession starts by year (starts, prizes):\n" + by_year.T.to_string())

    rec = a[a["Mode"] == "Recession"]
    lb, df = rec[rec["Version"] == "Low beta 5 at 90%"], rec[rec["Version"] == "Defensive"]
    a1 = lb["prize"].mean() >= 0.10 and lb["prize"].mean() > df["prize"].mean() and lb["qualifies"].mean() >= 0.70
    dec, other = lb[lb["Dec"]]["prize"].mean(), lb[~lb["Dec"]]["prize"].mean()
    print(f"\nA1: low beta Recession prize {lb['prize'].mean()*100:.1f}% (Defensive {df['prize'].mean()*100:.1f}%), "
          f"qualifies {lb['qualifies'].mean()*100:.1f}% -> {'PASS' if a1 else 'FAIL'}")
    print(f"A2: Recession prize, December {dec*100:.1f}% ({lb['Dec'].sum()} starts) vs other months {other*100:.1f}% -> "
          f"{'December is special' if dec > 2 * other else 'not special'}")

    # Test B
    rows = []
    for ws in starts:
        if not "12-10" <= data.dates[ws][5:] <= "12-24":
            continue
        mode, defensive, _ = plans(book, ws - 1)
        chosen = {"Defensive": defensive}
        for count in (3, 5, 8):
            for size in (0.80, 0.90, 0.95):
                chosen[f"{count} at {size:.0%}"] = low_beta(book, ws - 1, mode, count, size)
        for name, plan in chosen.items():
            rows.append({**run(ws, plan), "Version": name, "Year": data.dates[ws][:4]})
    b = prize(pd.DataFrame(rows))
    years = b.groupby(["Version", "Year"], sort=False).agg(Q=("qualifies", "mean"), P=("prize", "any"), R=("ret", "median"))
    summary = years.groupby("Version", sort=False).agg(Qualify=("Q", "mean"), PrizeYears=("P", "sum"), Median=("R", "median"), Worst=("R", "min"))
    summary["Qualify"] *= 100
    summary["PerStart"] = b.groupby("Version", sort=False)["prize"].mean() * 100
    print("\nTEST B: December neighbours\n" + summary.round(2).to_string())
    control = summary.loc["Defensive", "PrizeYears"]
    good = sum((summary.loc[v, "Qualify"] >= 50) and (summary.loc[v, "PrizeYears"] > control) for v in summary.index[1:])
    print(f"B: {good} of 9 neighbours pass -> {'ROBUST' if good >= 6 else 'NOT ROBUST'}")


if __name__ == "__main__":
    main()
