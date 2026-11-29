"""Which SET50 stocks rise from 11 to 30 December? Research only.

RULES, fixed BEFORE this script was run.
- Prices: public Yahoo daily closes, split-adjusted, dividends not added, December 2015 to 2025. Saved in a scratch folder.
- Stocks: today's SET50 list, so past losers that left the index are missing (survivorship bias).
- Return: last close before 11 Dec to last close on or before 30 Dec. Also shown for 17-30 Dec, the part inside our contest.
- Excess: stock return minus the equal-weight average of all stocks available that year.
- Bonus idea: consumer stocks (COMM, FOOD, TOURISM sectors) should beat the other stocks.
- Persistence: each year from 2019, buy the 5 stocks with the best average excess in earlier years (at least 3 years each).
  A real seasonal pattern should beat the equal-weight average in most years.
- A stock counts as a lead only with at least 7 years, excess above 0 in at least 70% of them, and t above 2.
  With 48 stocks, about 1 can pass t above 2 by luck.
Outside data must not enter a submission strategy until KGI allows it.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\december_stocks.py <empty scratch folder>
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BKK = timezone(timedelta(hours=7))
YEARS = range(2016, 2026)
CONSUMER = {"COMM", "FOOD", "TOURISM"}


def chart(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?period1=1435708800&period2=1795000000&interval=1d"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    result = json.load(urllib.request.urlopen(request, timeout=30))["chart"]["result"][0]
    dates = [datetime.fromtimestamp(t, BKK).strftime("%Y-%m-%d") for t in result["timestamp"]]
    return pd.Series(result["indicators"]["quote"][0]["close"], index=dates, dtype=float).dropna().groupby(level=0).last()


def prices(folder, symbols):
    path = folder / "closes.csv"
    if path.exists():
        return pd.read_csv(path, index_col=0)
    data = {}
    for symbol in symbols:
        try:
            data[symbol] = chart(symbol.replace("__win", "") + ".BK")
        except Exception as error:
            print("No data:", symbol, str(error)[:60])
        time.sleep(0.15)
    table = pd.DataFrame(data).sort_index()
    table.to_csv(path)
    return table


def window(table, year, first, last):
    before = table.index[table.index < f"{year}-12-{first:02d}"]
    inside = table.index[(table.index >= f"{year}-12-{first:02d}") & (table.index <= f"{year}-12-{last:02d}")]
    if not len(before) or not len(inside):
        return pd.Series(dtype=float)
    start, end = table.loc[before[-1]], table.loc[inside[-1]]
    fresh = table.loc[before[-1]:inside[-1]].notna().all()
    return ((end / start - 1) * 100)[fresh].dropna()


def summary(returns):
    excess = returns.sub(returns.mean(axis=1), axis=0)
    rows = []
    for symbol in returns:
        r, e = returns[symbol].dropna(), excess[symbol].dropna()
        if len(r) < 3:
            continue
        rows.append({"Symbol": symbol, "Years": len(r), "Avg %": r.mean(), "Median %": r.median(), "Up %": (r > 0).mean() * 100, "Avg excess": e.mean(),
                     "Beat %": (e > 0).mean() * 100, "t": e.mean() / (e.std(ddof=1) / np.sqrt(len(e))) if e.std(ddof=1) > 0 else 0,
                     "Worst %": r.min(), "2025 %": returns[symbol].get(2025, np.nan)})
    out = pd.DataFrame(rows).set_index("Symbol")
    out["Lead"] = (out["Years"] >= 7) & (out["Beat %"] >= 70) & (out["t"] > 2)
    return out.sort_values("Avg excess", ascending=False)


def main():
    folder = Path(sys.argv[1]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    info = pd.read_csv(ROOT / "tradesim" / "marketInfo" / "symbolSET50" / "Symbol_SET50.csv")
    info.columns = info.columns.str.strip()
    sector = dict(zip(info["Symbol"].str.strip(), info["Sector"].str.strip()))
    table = prices(folder, list(sector))
    print(f"Stocks {table.shape[1]}, dates {table.index.min()} to {table.index.max()}")
    print("Sectors:", sorted(set(sector.values())))

    all_rows = []
    for label, first, last in (("11-30 Dec", 11, 30), ("17-30 Dec", 17, 30)):
        returns = pd.DataFrame({year: window(table, year, first, last) for year in YEARS}).T
        result = summary(returns)
        result.insert(0, "Sector", [sector.get(s, "") for s in result.index])
        result.insert(0, "Window", label)
        all_rows.append(result.reset_index())
        print(f"\n=== {label}: all stocks average by year")
        print(returns.mean(axis=1).round(2).to_frame("Equal-weight %").T.to_string())
        print(f"Years up: {(returns.mean(axis=1) > 0).sum()} of {len(returns)}. Leads: {list(result.index[result['Lead']]) or 'none'}. Stocks with t > 2: {(result['t'] > 2).sum()}")
        print(result.drop(columns=["Window"]).head(12).round(2).to_string())
        print("Bottom 5:", ", ".join(f"{s} {v:+.2f}" for s, v in result["Avg excess"].tail(5).items()))

        names = [s for s in returns if sector.get(s) in CONSUMER]
        others = [s for s in returns if s not in names]
        gap = returns[names].mean(axis=1) - returns[others].mean(axis=1)
        print(f"Consumer minus others: average {gap.mean():+.2f} pts, ahead in {(gap > 0).sum()} of {len(gap)} years, t {gap.mean() / (gap.std(ddof=1) / np.sqrt(len(gap))):.2f}")

        excess = returns.sub(returns.mean(axis=1), axis=0)
        picks = []
        for year in range(2019, 2026):
            past = excess.loc[:year - 1]
            usable = past.columns[past.notna().sum() >= 3]
            top = past[usable].mean().sort_values(ascending=False).index[:5]
            top = [s for s in top if pd.notna(returns.loc[year, s])]
            picks.append({"Year": year, "Stocks": " ".join(top), "Top 5 %": returns.loc[year, top].mean(), "All %": returns.loc[year].mean()})
        walk = pd.DataFrame(picks)
        walk["Ahead"] = walk["Top 5 %"] - walk["All %"]
        print("Past December winners, bought the next year:")
        print(walk.round(2).to_string(index=False))
        print(f"Average ahead {walk['Ahead'].mean():+.2f} pts, ahead in {(walk['Ahead'] > 0).sum()} of {len(walk)} years")

    pd.concat(all_rows).round(3).to_csv(ROOT / "research" / "december_stocks.csv", index=False)


if __name__ == "__main__":
    main()
