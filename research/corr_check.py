r"""How correlated are SET50 stocks, when does it rise, and does it matter for plan D? Research only.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Average correlation = mean of all pairwise correlations of daily returns over the last 60 trading days, across the
  liquid universe of that day (book.universe). Computed every 5th trading day 2010 to the last date.
- Part A (describe): by year, mean / highest / date of highest; December vs other months; level at the last date and
  its percentile in history.
- Part B (does it lead the market?): change in average correlation over the last 20 days vs SET50's next 20-day
  return; OLS with Newey-West t (lag 4). LEADS if |t| >= 2 and the slope has the same sign in both halves.
- Part C (does it matter for D?): for each all-months start, plan D (oil cap 1, 16 lots, +2%) and two numbers known
  at the start: market average correlation, and the average pairwise 120-day correlation among D's 5 picks.
  Split each into thirds. MATTERS if top third minus bottom third qualify rate (or prize rate) differs by at least
  5 points, with the same sign in both halves.
- Part D: the 5 picks and their correlation matrix at the last date (context for December, not a rule).

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe corr_check.py <folder used by december_backtest.py>
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build
from econ_check import ols_nw
from oil_cap_check import capped
from param_check import run
from risk_up import ranked
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data


def avg_corr(returns, names, pos, days):
    c = returns[names].iloc[pos - days + 1: pos + 1].dropna(axis=1, thresh=int(days * 0.8)).corr().to_numpy()
    n = len(c)
    return (c.sum() - n) / (n * (n - 1)) if n > 1 else np.nan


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
    returns, close, dates = data.returns, market.index["Close"].to_numpy(dtype=float), data.dates

    # Part A
    days = [p for p in range(260, len(index)) if dates[p][:4] >= "2010"][::5]
    series = pd.Series({p: avg_corr(returns, book.universe(p), p, 60) for p in days})
    s = pd.DataFrame({"pos": series.index, "Corr": series.values, "Date": [dates[p] for p in series.index]})
    s.round(4).to_csv(mc.ROOT / "research" / "corr_check_series.csv", index=False)
    s["Year"] = s.Date.str[:4]
    year = s.groupby("Year").agg(Mean=("Corr", "mean"), High=("Corr", "max"), When=("Corr", lambda c: s.loc[c.idxmax(), "Date"]))
    print("PART A, average pairwise correlation (60 days), by year\n" + year.round(3).to_string())
    dec = s.Date.str[5:7] == "12"
    last = s.iloc[-1]
    print(f"December mean {s[dec].Corr.mean():.3f} vs other months {s[~dec].Corr.mean():.3f}")
    print(f"Last date {last.Date}: {last.Corr:.3f}, percentile {100 * (s.Corr < last.Corr).mean():.0f}")

    # Part B
    s["Change"] = s.Corr.diff(4)
    s["Next SET50"] = [100 * (close[min(p + 20, len(close) - 1)] / close[p] - 1) for p in s.pos]
    b_rows = s.dropna().iloc[:-4]
    X = np.column_stack([np.ones(len(b_rows)), b_rows.Change * 100])
    b, t = ols_nw(b_rows["Next SET50"], X, 4)
    halves = [ols_nw(h["Next SET50"], np.column_stack([np.ones(len(h)), h.Change * 100]), 4)[0][1]
              for h in (b_rows[b_rows.Year <= "2017"], b_rows[b_rows.Year > "2017"])]
    leads = abs(t[1]) >= 2 and np.sign(halves[0]) == np.sign(halves[1])
    print(f"\nPART B, next 20-day SET50 % on 20-day change in correlation (per 0.01): slope {b[1]:+.3f}, t {t[1]:+.2f}, "
          f"halves {halves[0]:+.3f} / {halves[1]:+.3f} -> {'LEADS' if leads else 'does not lead'}")

    # Part C
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= dates[ws][:4] <= "2025"][::5]
    rows = []
    for ws in starts:
        pos, mode = ws - 1, plans(book, ws - 1)[0]
        core = capped(book, ranked(book, pos, {k: -v for k, v in book.beta(pos, 120).items()}), 1)
        r = run(market, ws, mc.DAYS, make_plan(book, pos, core, 0.80, mode), goal=2.0, split=16, cap=20)
        rows.append({"Year": dates[ws][:4], "Market corr": avg_corr(returns, book.universe(pos), pos, 60),
                     "Picks corr": avg_corr(returns, core, pos, 120), "qualifies": r["qualifies"], "dd": r["dd"],
                     "prize": r["qualifies"] and r["ret"] >= 0 and r["ret"] - r["set50"] >= 2})
    c = pd.DataFrame(rows).dropna()
    c.round(4).to_csv(mc.ROOT / "research" / "corr_check_contests.csv", index=False)
    print("\nPART C, plan D by thirds (all-months starts)")
    for col in ("Market corr", "Picks corr"):
        c["Third"] = pd.qcut(c[col], 3, labels=["Low", "Mid", "High"])
        tab = c.groupby("Third", observed=True).agg(Range=(col, lambda x: f"{x.min():.2f}-{x.max():.2f}"),
                                                    Qualify=("qualifies", lambda x: 100 * x.mean()),
                                                    Prize=("prize", lambda x: 100 * x.mean()), DD=("dd", "median"))
        print(f"{col}:\n" + tab.round(1).to_string())
        for m in ("qualifies", "prize"):
            gaps = [100 * (h[h.Third == "High"][m].mean() - h[h.Third == "Low"][m].mean())
                    for h in (c, c[c.Year <= "2017"], c[c.Year > "2017"])]
            ok = abs(gaps[0]) >= 5 and np.sign(gaps[1]) == np.sign(gaps[2])
            print(f"  High minus Low {m}: {gaps[0]:+.1f} (halves {gaps[1]:+.1f} / {gaps[2]:+.1f}) -> {'MATTERS' if ok else 'no'}")

    # Part D
    pos = len(index) - 1
    core = capped(book, ranked(book, pos, {k: -v for k, v in book.beta(pos, 120).items()}), 1)
    print(f"\nPART D, picks at {dates[pos]}: {core}, average pairwise correlation (120 days) {avg_corr(returns, core, pos, 120):.3f}")
    print(returns[core].iloc[pos - 119: pos + 1].corr().round(2).to_string())


if __name__ == "__main__":
    main()
