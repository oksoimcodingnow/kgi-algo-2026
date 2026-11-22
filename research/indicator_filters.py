"""Does any extra indicator improve Breakout + Volume?

Rules fixed BEFORE looking at results:
- Base trigger, entry, exit and costs are the same as trigger_test.py: close above the prior 20-day High, volume at least 1.5x average,
  buy at the next close, sell after a close below the signal day's Low or after 10 days.
- 15 single filters are added one at a time (see FILTERS).
- Choose on earlier data only: rank by average excess for trades before 1 Oct 2025, needing 30+ earlier trades.
  The top 4 also form 6 two-filter pairs. Those choices are then checked on trades from 1 Oct 2025, which played no part in choosing.
- A filter or pair "improves" Breakout + Volume if average net and excess are higher than the base in BOTH halves.
- It "survives" only if net and excess are also above 0 in both halves, with 30+ later trades and monthly-clustered excess t >= 3.0.
- Today's SET50 members flatter past results. Closes are used for fills, while KGI cannot fill at auction prices.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\indicator_filters.py
"""
import itertools
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
from trigger_test import find_trades, indicators, summarize
from year_test import Data

BASE = ("breakout", "volume")
FILTERS = {
    "Sto rising (K > D)": "sto_up",
    "Sto not overbought (K < 80)": "sto_not_high",
    "ADX trend": "adx_trend",
    "RSI above 60": "rsi_strong",
    "RSI below 75": "rsi_not_high",
    "MACD above signal": "macd_up",
    "MACD histogram rising": "macd_rising",
    "Above 50-day average": "above_50",
    "Above 120-day average": "above_120",
    "Bollinger upper break": "bb_break",
    "Closes in top 25% of day": "strong_close",
    "MFI above 60": "mfi_strong",
    "OBV at 20-day high": "obv_high",
    "ATR expanding": "atr_up",
    "SET50 above 50-day average": "market_up",
}


def extra(frame, market_up):
    bars = frame[["High", "Low", "Close", "Volume"]].dropna()
    high, low, close, volume = bars["High"], bars["Low"], bars["Close"], bars["Volume"]
    change = close.diff()
    smooth = lambda x: x.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    rsi = 100 - 100 / (1 + smooth(change.clip(lower=0)) / smooth(-change.clip(upper=0)).replace(0, np.nan))
    macd = close.ewm(span=12, adjust=False, min_periods=12).mean() - close.ewm(span=26, adjust=False, min_periods=26).mean()
    signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()
    histogram = macd - signal
    mean20, std20 = close.rolling(20).mean(), close.rolling(20).std()
    typical = (high + low + close) / 3
    flow = typical * volume
    up_flow = flow.where(typical > typical.shift(1), 0.0).rolling(14).sum()
    down_flow = flow.where(typical < typical.shift(1), 0.0).rolling(14).sum()
    mfi = 100 - 100 / (1 + up_flow / down_flow.replace(0, np.nan))
    obv = (np.sign(change.fillna(0)) * volume).cumsum()
    previous = close.shift(1)
    true_range = pd.concat([high - low, (high - previous).abs(), (low - previous).abs()], axis=1).max(axis=1)
    atr = smooth(true_range)
    lowest, highest = low.rolling(14).min(), high.rolling(14).max()
    k = (100 * (close - lowest) / (highest - lowest).replace(0, np.nan)).rolling(3).mean()
    table = pd.DataFrame({
        "sto_not_high": k < 80,
        "rsi_strong": rsi > 60,
        "rsi_not_high": rsi < 75,
        "macd_up": macd > signal,
        "macd_rising": histogram > histogram.shift(1),
        "above_50": close > close.rolling(50).mean(),
        "above_120": close > close.rolling(120).mean(),
        "bb_break": close > mean20 + 2 * std20,
        "strong_close": (close - low) >= 0.75 * (high - low),
        "mfi_strong": mfi > 60,
        "obv_high": obv >= obv.rolling(20).max(),
        "atr_up": atr > 1.2 * atr.shift(1).rolling(20).mean(),
    })
    table = table.reindex(frame.index)
    table["market_up"] = market_up.reindex(frame.index).fillna(False).astype(bool)
    return table


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 280)
    pd.set_option("display.max_columns", 30)
    frames, index = mc.load()
    data = Data()
    market_up = index["Close"] > index["Close"].rolling(50).mean()
    tables = {s: indicators(frame).join(extra(frame, market_up)) for s, frame in frames.items()}
    basket = data.returns.mean(axis=1).fillna(0).to_numpy()

    def test(name, parts):
        return summarize(name, find_trades(data, frames, tables, parts, basket))

    def early_count(parts):
        trades = find_trades(data, frames, tables, parts, basket)
        return int((trades["Date"] < "2025-10-01").sum())

    base = test("Breakout + Volume (base)", BASE)
    singles = [test(name, (*BASE, column)) for name, column in FILTERS.items()]
    table = pd.DataFrame([base, *singles])
    allowed = [row for row in singles if early_count((*BASE, FILTERS[row["Trigger"]])) >= 30]
    top = sorted(allowed, key=lambda row: row["Early exc"], reverse=True)[:4]
    pairs = []
    for a, b in itertools.combinations([row["Trigger"] for row in top], 2):
        pairs.append(test(f"{a} & {b}", (*BASE, FILTERS[a], FILTERS[b])))

    def improves(row):
        return all(row[c] > base[c] for c in ("Early net", "Late net", "Early exc", "Late exc"))

    def survives(row, parts):
        late = find_trades(data, frames, tables, parts, basket)
        late_count = int((late["Date"] >= "2025-10-01").sum())
        return (all(row[c] > 0 for c in ("Early net", "Late net", "Early exc", "Late exc")) and late_count >= 30 and row["t"] >= 3.0)

    columns = ["Trigger", "Trades", "Win %", "Avg net %", "Excess", "Early net", "Late net", "Early exc", "Late exc", "t", "Rec N", "Rec net", "Rec exc"]
    print("SINGLE FILTERS, sorted by earlier-data excess")
    print(table.sort_values("Early exc", ascending=False)[columns].round(2).to_string(index=False))
    print("\nChosen on earlier data:", [row["Trigger"] for row in top])
    print("\nTOP-4 PAIRS")
    print(pd.DataFrame(pairs)[columns].round(2).to_string(index=False))
    every = [*singles, *pairs]
    print("\nImproves on base in both halves:", [row["Trigger"] for row in every if improves(row)] or "none")
    names = {row["Trigger"]: (*BASE, FILTERS[row["Trigger"]]) for row in singles}
    names.update({f"{a} & {b}": (*BASE, FILTERS[a], FILTERS[b]) for a, b in itertools.combinations([row["Trigger"] for row in top], 2)})
    print("Survives:", [row["Trigger"] for row in every if survives(row, names[row["Trigger"]])] or "none")
    pd.DataFrame([base, *every]).round(3).to_csv(mc.ROOT / "research" / "indicator_filters_results.csv", index=False)


if __name__ == "__main__":
    main()
