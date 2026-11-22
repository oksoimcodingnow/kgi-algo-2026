"""Rank SET50 stocks by what they cost to trade under the competition's tick table.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\cost_table.py

Round-trip cost at a flat price = 2 ticks + 2 x fee.
Breakeven days = days until a typical (1 sigma) move equals that cost = (cost / daily vol)^2.
Uses KGI's data only: latest daily closes, 60-day volatility, and continuous-session ticks.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "tradesim"
FEE = 0.00157 * 1.07
POSITION_BAHT = 2_000_000  # 10M split across the minimum 5 stocks


def current_tick_steps():
    tables = json.loads((WORKSPACE / "tradeSim" / "tick_size.json").read_text(encoding="utf-8"))["tables"]
    return max(tables, key=lambda t: t["effective_from"])["steps"]


def tick_for(price, steps):
    return next(s["tick"] for s in steps if s["below"] is None or price < s["below"])


def daily_stats(symbol, steps):
    daily = pd.read_csv(os.path.join("marketInfo", "daily_history", f"{symbol}.csv"))
    daily = daily.sort_values("Date")
    price = float(daily["Close"].iloc[-1])
    vol = float(np.log(daily["Close"]).diff().tail(60).std())
    tick = tick_for(price, steps)
    cost = 2 * tick / price + 2 * FEE
    return {
        "Symbol": symbol,
        "Close": price,
        "Tick": tick,
        "RoundTrip %": round(cost * 100, 3),
        "Daily vol %": round(vol * 100, 2),
        "Breakeven days": round((cost / vol) ** 2, 2),
    }


def fillable_value_by_symbol():
    """Median daily baht that could fill: continuous ticks, volume rounded down to 100s."""
    frames = []
    for path in sorted(Path("marketInfo/ticks").glob("*.csv")):
        day = pd.read_csv(path, usecols=["ShareCode", "LastPrice", "Volume", "Flag"])
        day = day[day["Flag"].isin(["Buy", "Sell"])]
        value = (day["Volume"] // 100 * 100) * day["LastPrice"]
        frames.append(value.groupby(day["ShareCode"]).sum())
    return pd.concat(frames, axis=1).median(axis=1)


def main():
    os.chdir(WORKSPACE)
    steps = current_tick_steps()
    symbols = pd.read_csv("marketInfo/symbolSET50/Symbol_SET50.csv")["Symbol"].str.strip()
    table = pd.DataFrame([daily_stats(s, steps) for s in symbols]).set_index("Symbol")
    fillable = fillable_value_by_symbol()
    table["Fillable M/day"] = (fillable / 1e6).round(1)
    table["2M as % of day"] = (POSITION_BAHT / fillable * 100).round(2)
    table = table.sort_values("RoundTrip %")

    out = ROOT / "research" / "cost_table.csv"
    table.to_csv(out)
    pd.set_option("display.width", 200)
    print(table.head(12).to_string())
    print("...")
    print(table.tail(5).to_string())
    print(f"\nRound-trip cost: median {table['RoundTrip %'].median():.2f}%, "
          f"range {table['RoundTrip %'].min():.2f}% to {table['RoundTrip %'].max():.2f}%")
    print(f"Median breakeven: {table['Breakeven days'].median():.2f} trading days")
    print(f"Stocks where a 2M position is under 5% of a day's fillable value: "
          f"{(table['2M as % of day'] < 5).sum()} of {len(table)}")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
