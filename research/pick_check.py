"""Is 120-day beta a lucky way to pick the 5 stocks? Research only.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Same data folder, cost model, qualification and Harvest as december_backtest.py and low_beta_check.py.
- All versions hold 5 stocks at 80% with sector caps. Only the ranking changes:
  lowest 60-day beta, lowest 120-day beta (ours), lowest 250-day beta, lowest 120-day volatility.
- Two samples: every start 10-24 December 2010-2025, and every 5th start in all months 2010-2025.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATES, fixed first.
1. Not lucky: at least 2 of the 3 other rankings win a prize in at least 8% of December starts and in more December
   years than Defensive.
2. Switch only if another ranking beats 120-day beta on prize rate by at least 2 points in BOTH samples, and its
   qualify rate is no more than 5 points lower in both. Otherwise keep 120-day beta.

From D:\\Medal\\kgi-algo-2026\\research:
    ..\\tradesim\\.venv\\Scripts\\python.exe pick_check.py <folder used by december_backtest.py>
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

OURS = "Beta 120 (ours)"


def rankings(book, pos):
    window = book.data.returns.iloc[max(1, pos - 119): pos + 1]
    vol = {s: -window[s].std() for s in window if window[s].notna().sum() >= 100}
    return {"Beta 60": {s: -b for s, b in book.beta(pos, 60).items()} if pos > 60 else {},
            OURS: {s: -b for s, b in book.beta(pos, 120).items()},
            "Beta 250": {s: -b for s, b in book.beta(pos, 250).items()},
            "Volatility 120": vol}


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
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]

    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            mode, defensive, _ = plans(book, ws - 1)
            versions = {"Defensive": defensive}
            for name, score in rankings(book, ws - 1).items():
                versions[name] = make_plan(book, ws - 1, book.capped(ranked(book, ws - 1, score), 5), 0.80, mode)
            for name, plan in versions.items():
                result, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, "A", use_bets=False)
                rows.append({**result, "Sample": sample, "Version": name, "Year": data.dates[ws][:4], "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table["prize"] = table["qualifies"] & (table["ret"] >= 0) & (table["ret"] - table["set50"] >= 2)
    table.round(4).to_csv(mc.ROOT / "research" / "pick_check_contests.csv", index=False)

    summary = {}
    for sample, part in table.groupby("Sample", sort=False):
        years = part.groupby(["Version", "Year"], sort=False)["prize"].any().groupby("Version", sort=False).sum()
        out = part.groupby("Version", sort=False).agg(N=("ret", "size"), Qualify=("qualifies", "mean"), Prize=("prize", "mean"),
                                                      Median=("ret", "median"), Worst5=("ret", lambda r: r.quantile(.05)))
        out[["Qualify", "Prize"]] *= 100
        out["PrizeYears"] = years
        summary[sample] = out
        print(f"\n{sample.upper()}\n" + out.round(2).to_string())

    dec = summary["December"]
    others = [v for v in dec.index if v not in ("Defensive", OURS)]
    good = sum(dec.loc[v, "Prize"] >= 8 and dec.loc[v, "PrizeYears"] > dec.loc["Defensive", "PrizeYears"] for v in others)
    print(f"\nGATE 1: {good} of 3 other rankings pass -> {'NOT LUCKY' if good >= 2 else 'MAYBE LUCKY'}")
    better = [v for v in others if all(summary[s].loc[v, "Prize"] - summary[s].loc[OURS, "Prize"] >= 2
                                       and summary[s].loc[OURS, "Qualify"] - summary[s].loc[v, "Qualify"] <= 5 for s in summary)]
    print("GATE 2:", f"switch to {better}" if better else "keep 120-day beta")


if __name__ == "__main__":
    main()
