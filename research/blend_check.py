r"""Momentum adjusted for beta: can it replace plan D, or win the calm Decembers? Research only.

Protocol's idea (3 Dec): momentum, but adjusted by beta according to how good the momentum is.
calm_check.py found plain Momentum wins calm (low-correlation) Decembers more often (23% vs 2%) but qualifies only 56%.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
Momentum window = 63 to 5 trading days back (as before). Beta = 120 days. All plans: 5 stocks at 80%, caps 2 per
sector / FIN 3 / oil 1, Harvest 16 lots, +2%, cap 20. Scores (higher is better):
- Alpha momentum: stock's return over the window minus beta x SET50's return over the same window
  (the part of the rise not explained by the market).
- Momentum minus beta: z-score of momentum minus z-score of beta (strong rise AND calm stock).
- Momentum per risk: momentum / 120-day volatility of daily returns.
Controls: plan D (low beta) and plain Momentum.
Samples: every start 10-24 December 2010-2025, every 5th start in all months. Low correlation = average pairwise
60-day correlation of the liquid universe below 0.20.
Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE A, replace plan D everywhere: prize at least 2 points above D in both samples, qualify at most 5 points below D.
GATE B, calm-December switch (same as calm_check.py): in low-correlation December starts prize at least 10 points
above D, a prize in at least 4 of the 7 years, qualify at least 70%; and in low-correlation all-months starts prize
not below D.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe blend_check.py <folder used by december_backtest.py>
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

D = "Low beta (plan D)"


def z(d):
    s = pd.Series(d).dropna()
    return (s - s.mean()) / s.std()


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
    prices, close = data.prices, market.index["Close"].to_numpy(dtype=float)
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos = ws - 1
            mode = plans(book, pos)[0]
            names = book.universe(pos)
            beta = book.beta(pos, 120).reindex(names).dropna()
            mom = (prices.iloc[pos - 5] / prices.iloc[pos - LOOKBACK] - 1)[beta.index]
            set50 = close[pos - 5] / close[pos - LOOKBACK] - 1
            vol = data.returns.iloc[pos - 119: pos + 1][beta.index].std()
            scores = {D: -beta, "Momentum": mom, "Alpha momentum": mom - beta * set50,
                      "Momentum minus beta": z(mom) - z(beta), "Momentum per risk": mom / vol}
            corr = avg_corr(data.returns, names, pos, 60)
            for name, score in scores.items():
                core = capped(book, ranked(book, pos, score.dropna().to_dict()), 5)
                r = run(market, ws, mc.DAYS, make_plan(book, pos, core, 0.80, mode), goal=2.0, split=16, cap=20)
                rows.append({**r, "Sample": sample, "Version": name, "Low corr": corr < 0.20, "Year": data.dates[ws][:4],
                             "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t.round(4).to_csv(mc.ROOT / "research" / "blend_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    agg = dict(Q=("qualifies", pct), P=("prize", pct))
    every = t.groupby(["Version", "Sample"], sort=False).agg(**agg).unstack("Sample")
    calm = t[t["Low corr"]].groupby(["Version", "Sample"], sort=False).agg(**agg).unstack("Sample")
    dec = t[t["Low corr"] & (t.Sample == "December")]
    years = dec.groupby(["Version", "Year"], sort=False)["prize"].any().groupby("Version", sort=False).sum()
    print("All starts\n" + every.round(1).to_string())
    print("\nLow-correlation starts\n" + calm.round(1).to_string() + "\nPrize years, calm December (of 7):\n" + years.to_string())

    a = [v for v in every.index if v != D and all(every.loc[v, ("P", s)] - every.loc[D, ("P", s)] >= 2
                                                  and every.loc[D, ("Q", s)] - every.loc[v, ("Q", s)] <= 5 for s in ("December", "All months"))]
    b = [v for v in calm.index if v != D and calm.loc[v, ("P", "December")] - calm.loc[D, ("P", "December")] >= 10
         and years[v] >= 4 and calm.loc[v, ("Q", "December")] >= 70 and calm.loc[v, ("P", "All months")] >= calm.loc[D, ("P", "All months")]]
    print("\nGATE A (replace D):", a or "none")
    print("GATE B (calm-December switch):", b or "none")


if __name__ == "__main__":
    main()
