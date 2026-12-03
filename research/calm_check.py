r"""Which plan wins when SET50 stocks move apart (calm, low correlation)? Research only.

Why (corr_rule_check.py, 3 Dec): December starts with market correlation below 0.20 gave plan D a prize in 1 of 52
starts (2%), against 22% otherwise. The reading on 17 Nov 2026 was 0.195.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Low correlation = average pairwise 60-day correlation of the liquid universe at the start below 0.20.
- Candidates, all with Harvest 16 lots, +2%, cap 20, caps 2 per sector / FIN 3 / oil 1:
  Low beta 5 at 80% (= plan D, control), High beta 5 at 80%, Momentum 5 at 80% (63 to 5 days back),
  Strong 20 days 5 at 80%, Weak 20 days 5 at 80%, Low volatility 5 at 80% (120 days),
  Defensive (every liquid stock at 60%).
- Samples: December starts 10-24 Dec 2010-2025 with low correlation (main), and every 5th all-months start with
  low correlation (check).
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first (only 7 December years, so a candidate must win across years, not on average):
GOOD if, in low-correlation December starts, its prize rate is at least 10 points above plan D, it wins a prize in at
least 4 of the 7 years, and it qualifies at least 70%; AND in low-correlation all-months starts its prize rate is not
below plan D's. If GOOD, the switch rule (candidate when correlation < 0.20, else D) goes on to a TradeSim check.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe calm_check.py <folder used by december_backtest.py>
"""
import os
import sys
from pathlib import Path

import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from corr_check import avg_corr
from corr_rule_check import capped
from december_backtest import build
from param_check import run
from risk_up import ranked
from staircase_grid import Market
from two_mode import LOOKBACK, make_plan, plans
from year_test import Data

CONTROL = "Low beta (plan D)"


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
    prices = data.prices
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos = ws - 1
            corr = avg_corr(data.returns, book.universe(pos), pos, 60)
            if not corr < 0.20:
                continue
            mode, defensive, _ = plans(book, pos)
            beta = book.beta(pos, 120)
            recent = (prices.iloc[pos] / prices.iloc[pos - 20] - 1).to_dict()
            window = data.returns.iloc[max(1, pos - 119): pos + 1]
            scores = {CONTROL: {s: -b for s, b in beta.items()}, "High beta": beta.to_dict(),
                      "Momentum": (prices.iloc[pos - 5] / prices.iloc[pos - LOOKBACK] - 1).to_dict(),
                      "Strong 20 days": recent, "Weak 20 days": {s: -r for s, r in recent.items()},
                      "Low volatility": {s: -window[s].std() for s in window if window[s].notna().sum() >= 100}}
            versions = {n: make_plan(book, pos, capped(book, ranked(book, pos, sc), 5), 0.80, mode) for n, sc in scores.items()}
            versions["Defensive"] = defensive
            for name, plan in versions.items():
                rows.append({**run(market, ws, mc.DAYS, plan, goal=2.0, split=16, cap=20), "Sample": sample, "Version": name,
                             "Year": data.dates[ws][:4], "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "calm_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Version", "Sample"], sort=False).agg(N=("ret", "size"), Q=("qualifies", pct), P=("prize", pct),
                                                           Excess=("ret", lambda r: (r - t.loc[r.index, "set50"]).median())).unstack("Sample")
    dec = t[t.Sample == "December"]
    out["Prize years (Dec)"] = dec.groupby(["Version", "Year"], sort=False)["prize"].any().groupby("Version", sort=False).sum()
    out["Dec years"] = dec.groupby("Version", sort=False)["Year"].nunique()
    print(out.round(1).to_string())
    print("\nDecember prize % by year:\n" + dec.groupby(["Version", "Year"], sort=False)["prize"].agg(pct).unstack().round(0).to_string())
    good = [v for v in out.index if v != CONTROL
            and out.loc[v, ("P", "December")] - out.loc[CONTROL, ("P", "December")] >= 10
            and out.loc[v, "Prize years (Dec)"].item() >= 4 and out.loc[v, ("Q", "December")] >= 70
            and out.loc[v, ("P", "All months")] >= out.loc[CONTROL, ("P", "All months")]]
    print("\nGATE:", f"GOOD: {good}" if good else "nothing wins calm Decembers reliably; keep plan D")


if __name__ == "__main__":
    main()
