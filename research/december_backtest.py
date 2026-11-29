"""December-start contests, 2008-2025, on long public price history. Research only.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Prices: public Yahoo daily OHLCV for today's SET50 stocks (split-adjusted, no dividends), saved in a scratch folder.
  SET50 is stood in for by the TDEX ETF, which tracks it. Today's SET50 list leaves out past losers.
- Contests: 20 trading days starting between 10 and 24 December each year, same cost and qualification model as momentum_70.py.
  Starts in one year overlap, so each year counts as one result: the share of its starts that qualify or win.
- Versions, with Harvest: Defensive (control), our submitted rule, Low beta 5 at 90%, Strong 20 days 5 at 90%, Momentum 10 at 90%.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATES, fixed first. A riskier version passes only if:
- on average across years it qualifies in at least 50% of starts, and
- it wins a prize in at least 3 years (any start that year) and in more years than Defensive.
Outside data must not enter a submission strategy until KGI allows it.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\december_backtest.py <empty scratch folder>
"""
import json
import os
import shutil
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from risk_up import versions
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

BKK = timezone(timedelta(hours=7))


def chart(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?period1=1167609600&period2=1795000000&interval=1d"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    result = json.load(urllib.request.urlopen(request, timeout=30))["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    frame = pd.DataFrame({"Date": [datetime.fromtimestamp(t, BKK).strftime("%Y-%m-%d") for t in result["timestamp"]],
                          "Open": quote["open"], "High": quote["high"], "Low": quote["low"], "Close": quote["close"], "Volume": quote["volume"]})
    frame = frame.dropna(subset=["Open", "High", "Low", "Close"]).drop_duplicates("Date", keep="last")
    return frame[(frame["Close"] > 0) & (frame["Volume"].fillna(0) > 0)]


def build(folder):
    raw, target = folder / "raw", folder / "marketInfo"
    if not raw.exists():
        if (target / "daily_history" / "SET50.csv").exists():
            shutil.move(str(target / "daily_history"), str(raw))
        else:
            raw.mkdir(parents=True)
            for path in sorted((mc.WORKSPACE / "marketInfo" / "daily_history").glob("*.csv")):
                ticker = "TDEX.BK" if path.stem == "SET50" else path.stem.replace("__win", "") + ".BK"
                try:
                    chart(ticker).to_csv(raw / path.name, index=False)
                except Exception as error:
                    print("No data:", path.stem, str(error)[:60])
                time.sleep(0.15)
    shutil.copytree(mc.WORKSPACE / "marketInfo" / "symbolSET50", target / "symbolSET50", dirs_exist_ok=True)
    shutil.rmtree(target / "daily_history", ignore_errors=True)
    (target / "daily_history").mkdir(parents=True)
    # One calendar for everything: days from TDEX's first day on which at least 10 stocks traded.
    # TDEX misses some days (about 75 in 2024), so its last close is carried onto those days.
    stocks = {p.name: pd.read_csv(p) for p in raw.glob("*.csv") if p.stem != "SET50"}
    index = pd.read_csv(raw / "SET50.csv").set_index("Date")
    counts = pd.concat([f["Date"] for f in stocks.values()]).value_counts()
    calendar = sorted(d for d, n in counts.items() if n >= 10 and d >= index.index.min())
    for name, frame in stocks.items():
        frame[frame["Date"].isin(calendar)].to_csv(target / "daily_history" / name, index=False)
    filled = index.reindex(calendar)
    filled["Close"] = filled["Close"].ffill()
    for column in ("Open", "High", "Low"):
        filled[column] = filled[column].fillna(filled["Close"])
    filled["Volume"] = filled["Volume"].fillna(0)
    print(f"Calendar {calendar[0]} to {calendar[-1]}, {len(calendar)} days, SET50 stand-in filled on {int(index.reindex(calendar)['Close'].isna().sum())} days")
    filled.rename_axis("Date").reset_index().to_csv(target / "daily_history" / "SET50.csv", index=False)


def main():
    folder = Path(sys.argv[1]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 230)
    pd.set_option("display.max_columns", 30)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}
    print(f"Dates {data.dates[0]} to {data.dates[-1]}, stocks {len(frames)}")
    assert list(index.index.strftime("%Y-%m-%d")) == list(data.dates), "price and index calendars differ"

    rows = []
    for ws in range(260, len(index) - mc.DAYS + 1):
        day = data.dates[ws]
        if not ("12-10" <= day[5:] <= "12-24") or day[:4] > "2025":
            continue
        mode, defensive, attack = plans(book, ws - 1)
        rule = make_plan(book, ws - 1, attack["core"], 0.70, mode) if mode == "Abundance" else defensive
        risky = versions(book, ws - 1, mode)
        chosen = {"Defensive (control)": defensive, "Submitted rule": rule, "Low beta 5 at 90%": risky["Low beta 5 at 90%"],
                  "Strong 20 days, 5 at 90%": risky["Strong 20 days, 5 at 90%"], "Momentum 10 at 90%": risky["Momentum 10 at 90%"]}
        for name, plan in chosen.items():
            result, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, "A", use_bets=False)
            rows.append({**result, "Version": name, "Mode": mode, "Start": day, "Year": int(day[:4]), "Stocks": len(plan["liquid"])})
    table = pd.DataFrame(rows)
    table["prize"] = table["qualifies"] & (table["ret"] >= 0) & (table["ret"] - table["set50"] >= 2)
    table.round(4).to_csv(mc.ROOT / "research" / "december_backtest_contests.csv", index=False)

    years = table.groupby(["Version", "Year"], sort=False).agg(Qualify=("qualifies", "mean"), Prize=("prize", "any"), Return=("ret", "median"),
                                                               SET50=("set50", "median"), Mode=("Mode", "first"), Liquid=("Stocks", "first"))
    print("\nMedian return by year (%), with SET50 and the reading on the first start")
    wide = years["Return"].unstack(0).round(2)
    wide.insert(0, "SET50", years.xs("Defensive (control)")["SET50"].round(2))
    wide.insert(1, "Reading", years.xs("Defensive (control)")["Mode"])
    wide.insert(2, "Liquid", years.xs("Defensive (control)")["Liquid"])
    print(wide.to_string())
    print("\nPrize years (any start that year):")
    print(years["Prize"].unstack(0).astype(int).to_string())

    summary = years.groupby("Version", sort=False).agg(Years=("Qualify", "size"), Qualify=("Qualify", "mean"), PrizeYears=("Prize", "sum"),
                                                       MedianReturn=("Return", "median"), WorstYear=("Return", "min"))
    summary["Qualify"] *= 100
    print("\n" + summary.round(2).to_string())
    control = summary.loc["Defensive (control)", "PrizeYears"]
    print("\nGATES")
    for version in ("Low beta 5 at 90%", "Strong 20 days, 5 at 90%", "Momentum 10 at 90%"):
        q, p = summary.loc[version, "Qualify"], summary.loc[version, "PrizeYears"]
        ok = q >= 50 and p >= 3 and p > control
        print(f"  {version}: qualifies {q:.1f}%, prize years {int(p)} (control {int(control)}) -> {'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
