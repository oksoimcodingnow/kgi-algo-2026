r"""Prize chance of whole plans, all with 8 Harvest lots (cap 20). Research only, compares, picks nothing by itself.

Reading at the start (SET50 63-day change): Abundance > +5%, Recession < -5%, otherwise Normal.
A Submitted: Abundance -> Momentum 10 at 70%, else Defensive (all liquid at 60%), goal +1%.
B Switch: as A, but Recession -> Low beta 5 at 80%.
C Low beta always: Low beta 5 at 80%, goal +1%.
D Low beta always, goal +2%.
Samples: every start 10-24 December 2010-2025 (also counted by year), every 5th start in all months.
Prize = qualifies, return at least 0, and at least 2 points above SET50.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe best_plan_check.py <folder used by december_backtest.py>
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
            pos = ws - 1
            mode, defensive, attack = plans(book, pos)
            submitted = make_plan(book, pos, attack["core"], 0.70, mode) if mode == "Abundance" else defensive
            low = make_plan(book, pos, book.capped(ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()}), 5), 0.80, mode)
            versions = {"A Submitted": (submitted, 1.0), "B Switch": (low if mode == "Recession" else submitted, 1.0),
                        "C Low beta always": (low, 1.0), "D Low beta always, +2%": (low, 2.0)}
            for name, (plan, goal) in versions.items():
                rows.append({**run(market, ws, mc.DAYS, plan, goal=goal, split=8), "Sample": sample, "Version": name,
                             "Mode": mode, "Year": data.dates[ws][:4], "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "best_plan_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Sample", "Version"], sort=False).agg(N=("ret", "size"), Qualify=("qualifies", pct), Prize=("prize", pct),
                                                            Median=("ret", "median"), Excess=("ret", lambda r: (r - t.loc[r.index, "set50"]).median()))
    print(out.round(2).to_string())
    dec = t[t["Sample"] == "December"]
    years = dec.groupby(["Version", "Year"], sort=False)["prize"].any().groupby("Version", sort=False).sum()
    print("\nDecember years with at least one prize start (of 16):\n" + years.to_string())
    print("\nBy reading (prize %):\n" + t.groupby(["Sample", "Mode", "Version"], sort=False)["prize"].agg(pct).unstack("Version").round(1).to_string())
    near = dec[dec["Start"].str[5:] == "12-17"] if (dec["Start"].str[5:] == "12-17").any() else None
    if near is not None:
        print("\n17 Dec starts: prize by year\n" + near.pivot_table(index="Year", columns="Version", values="prize", aggfunc="max").astype(int).to_string())


if __name__ == "__main__":
    main()
