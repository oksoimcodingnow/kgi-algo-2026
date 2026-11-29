"""December stock check over 2008-2024. Research only.

RULES, fixed BEFORE this script was run.
- Same return, excess, consumer and past-winner method as december_stocks.py. Public Yahoo closes, split-adjusted, no dividends.
- Today's SET50 list, so past losers that left the index are missing. Stocks listed later simply have fewer years.
- A lead needs at least 10 years, excess above 0 in at least 70% of them, and t above 2.
- Fair test of the earlier picks: IVL, TISCO, CPF and SCC were found on 2016-2025, so judge them on 2008-2015 only.
  An earlier pick holds up if its average excess is above 0 and it beats the average stock in at least 5 of those 8 years.
  GPSC listed too late to have this test.
- Any window return beyond +/-60% is printed as a possible data error.
Outside data must not enter a submission strategy until KGI allows it.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\december_long.py <empty scratch folder>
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

from december_stocks import CONSUMER, window

ROOT = Path(__file__).resolve().parents[1]
BKK = timezone(timedelta(hours=7))
YEARS = range(2008, 2025)
EARLIER = ("IVL", "TISCO", "CPF", "SCC")


def chart(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?period1=1167609600&period2=1767139200&interval=1d"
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


def summary(returns, excess):
    rows = []
    for symbol in returns:
        r, e = returns[symbol].dropna(), excess[symbol].dropna()
        if len(r) < 3:
            continue
        spread = e.std(ddof=1)
        rows.append({"Symbol": symbol, "Years": len(r), "Avg %": r.mean(), "Median %": r.median(), "Up %": (r > 0).mean() * 100, "Avg excess": e.mean(),
                     "Beat %": (e > 0).mean() * 100, "t": e.mean() / (spread / np.sqrt(len(e))) if spread > 0 else 0, "Worst %": r.min()})
    out = pd.DataFrame(rows).set_index("Symbol")
    out["Lead"] = (out["Years"] >= 10) & (out["Beat %"] >= 70) & (out["t"] > 2)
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

    saved = []
    for label, first, last in (("11-30 Dec", 11, 30), ("17-30 Dec", 17, 30)):
        returns = pd.DataFrame({year: window(table, year, first, last) for year in YEARS}).T.reindex(YEARS)
        extreme = returns.stack()
        extreme = extreme[extreme.abs() > 60]
        average = returns.mean(axis=1)
        excess = returns.sub(average, axis=0)
        result = summary(returns, excess)
        result.insert(0, "Sector", [sector.get(s, "") for s in result.index])
        saved.append(result.assign(Window=label).reset_index())
        print(f"\n=== {label}, {YEARS[0]}-{YEARS[-1]}")
        print("Stocks counted per year:", returns.notna().sum(axis=1).to_dict())
        print("Possible data errors:", extreme.round(1).to_dict() or "none")
        print(average.round(2).to_frame("All %").T.to_string())
        print(f"Average stock: {average.mean():+.2f}%, up {(average > 0).sum()} of {len(average)} years")
        print(f"Leads: {list(result.index[result['Lead']]) or 'none'}. Stocks with t > 2: {(result['t'] > 2).sum()} of {len(result)}")
        print(result.head(12).round(2).to_string())
        print("Bottom 5:", ", ".join(f"{s} {v:+.2f}" for s, v in result["Avg excess"].tail(5).items()))

        names = [s for s in returns if sector.get(s) in CONSUMER]
        others = [s for s in returns if s not in names]
        gap = (returns[names].mean(axis=1) - returns[others].mean(axis=1)).dropna()
        print(f"Consumer minus others: {gap.mean():+.2f} pts, ahead {(gap > 0).sum()} of {len(gap)} years, t {gap.mean() / (gap.std(ddof=1) / np.sqrt(len(gap))):.2f}")
        for start, end in ((2008, 2015), (2016, 2024)):
            part = gap.loc[start:end]
            print(f"  {start}-{end}: {part.mean():+.2f} pts, ahead {(part > 0).sum()} of {len(part)}")

        print("Earlier picks on 2008-2015 only:")
        for symbol in EARLIER:
            part = excess.loc[2008:2015, symbol].dropna()
            holds = len(part) == 8 and part.mean() > 0 and (part > 0).sum() >= 5
            print(f"  {symbol}: years {len(part)}, avg excess {part.mean():+.2f}, beat {(part > 0).sum()}, return {returns.loc[2008:2015, symbol].mean():+.2f}%, {'HOLDS' if holds else 'does not hold'}")

        picks = []
        for year in range(2011, 2025):
            past = excess.loc[:year - 1]
            usable = past.columns[past.notna().sum() >= 3]
            top = [s for s in past[usable].mean().sort_values(ascending=False).index if pd.notna(returns.loc[year, s])][:5]
            picks.append({"Year": year, "Stocks": " ".join(top), "Top 5 %": returns.loc[year, top].mean(), "All %": average[year]})
        walk = pd.DataFrame(picks)
        walk["Ahead"] = walk["Top 5 %"] - walk["All %"]
        spread = walk["Ahead"].std(ddof=1)
        print(walk.round(2).to_string(index=False))
        print(f"Past winners bought next year: {walk['Ahead'].mean():+.2f} pts, ahead {(walk['Ahead'] > 0).sum()} of {len(walk)} years, t {walk['Ahead'].mean() / (spread / np.sqrt(len(walk))):.2f}")

    pd.concat(saved).round(3).to_csv(ROOT / "research" / "december_long.csv", index=False)


if __name__ == "__main__":
    main()
