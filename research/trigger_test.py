"""Which entry trigger works on SET50 stocks after costs? Breakout, volume, Stochastic and ADX.

Rules fixed BEFORE looking at results:
- Daily bars from KGI, all stocks with 120+ days of data, excluding MRDIYT.
- Building blocks at a close:
    Breakout = close above the highest High of the prior 20 days.
    Volume = volume at least 1.5x the prior 20-day average.
    Sto up = slow %K(14,3) above %D(3). Sto cross = %K crosses above %D with %D below 30.
    ADX trend = ADX(14) at least 20 and +DI above -DI. ADX range = ADX below 20.
- 12 triggers are listed in TRIGGERS below.
- Trade: buy at the next close. Sell at the next close after any close below the signal day's Low, otherwise 10 days after entry.
  One open trade per stock. Each trade pays that stock's round-trip cost on the 16 Nov 2026 tick table.
- Excess = trade minus the equal-weight stock basket over the same days.
- A trigger survives only with 50+ trades, positive average net and excess in BOTH halves (split 1 Oct 2025),
  and a monthly-clustered excess t of at least 2.9 (about 0.05 / 12 tests).
- Today's SET50 members flatter past results. Closes are used for fills, while KGI cannot fill at auction prices.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\trigger_test.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
from regime_study import t_stat
from year_test import Data

SPLIT = "2025-10-01"
HOLD = 10
TESTS = 12
WATCH = ("OSP", "OR", "THAI", "DELTA")
TRIGGERS = {
    "Breakout": ("breakout",),
    "Breakout + Volume": ("breakout", "volume"),
    "Breakout + ADX": ("breakout", "adx_trend"),
    "Breakout + Sto": ("breakout", "sto_up"),
    "Breakout + Volume + ADX": ("breakout", "volume", "adx_trend"),
    "Breakout + Volume + Sto": ("breakout", "volume", "sto_up"),
    "Breakout + Volume + ADX + Sto": ("breakout", "volume", "adx_trend", "sto_up"),
    "Sto cross": ("sto_cross",),
    "Sto cross + Volume": ("sto_cross", "volume"),
    "Sto cross + ADX range": ("sto_cross", "adx_range"),
    "ADX trend start": ("adx_start",),
    "Volume on an up day": ("volume", "up_day"),
}


def indicators(frame):
    bars = frame[["High", "Low", "Close", "Volume"]].dropna()
    high, low, close, volume = bars["High"], bars["Low"], bars["Close"], bars["Volume"]
    lowest, highest = low.rolling(14).min(), high.rolling(14).max()
    fast = 100 * (close - lowest) / (highest - lowest).replace(0, np.nan)
    k = fast.rolling(3).mean()
    d = k.rolling(3).mean()
    up, down = high.diff(), -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    previous = close.shift(1)
    true_range = pd.concat([high - low, (high - previous).abs(), (low - previous).abs()], axis=1).max(axis=1)
    smooth = lambda x: x.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    atr = smooth(true_range).replace(0, np.nan)
    plus_di, minus_di = 100 * smooth(plus_dm) / atr, 100 * smooth(minus_dm) / atr
    adx = smooth(100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan))
    trend = (adx >= 20) & (plus_di > minus_di)
    table = pd.DataFrame({
        "breakout": close > high.shift(1).rolling(20).max(),
        "volume": volume >= 1.5 * volume.shift(1).rolling(20).mean(),
        "sto_up": k > d,
        "sto_cross": (k > d) & (k.shift(1) <= d.shift(1)) & (d < 30),
        "adx_trend": trend,
        "adx_range": adx < 20,
        "adx_start": trend & ~trend.shift(1, fill_value=False),
        "up_day": close > previous,
        "K": k, "D": d, "ADX": adx, "+DI": plus_di, "-DI": minus_di,
        "VolRatio": volume / volume.shift(1).rolling(20).mean(),
        "PriorHigh": high.shift(1).rolling(20).max(),
    })
    return table.reindex(frame.index)


def find_trades(data, frames, table_by_stock, parts, basket):
    trades = []
    for symbol, frame in frames.items():
        if symbol in mc.EXCLUDE:
            continue
        table = table_by_stock[symbol]
        fired = np.logical_and.reduce([table[p].fillna(False).to_numpy(dtype=bool) for p in parts])
        close, low = frame["Close"].to_numpy(dtype=float), frame["Low"].to_numpy(dtype=float)
        seen = np.cumsum(np.isfinite(close))
        cost = data.half_cost[symbol] * 2
        free = 0
        for t in np.flatnonzero(fired):
            entry = t + 1
            if t < free or seen[t] < 120 or entry >= len(close) - 1:
                continue
            leave = min(entry + HOLD, len(close) - 1)
            for u in range(entry, leave):
                if close[u] < low[t]:
                    leave = u + 1
                    break
            free = leave
            net = (close[leave] / close[entry] - 1 - cost) * 100
            market = ((1 + basket[entry + 1 : leave + 1]).prod() - 1) * 100
            trades.append({"Symbol": symbol, "Date": data.dates[entry], "Net": net, "Excess": net - market,
                           "Label": data.regime(t), "Days": leave - entry})
    return pd.DataFrame(trades)


def summarize(name, trades):
    early, late = trades[trades["Date"] < SPLIT], trades[trades["Date"] >= SPLIT]
    months = trades.groupby(trades["Date"].str[:7])["Excess"].mean()
    t_value = t_stat(months)
    recession = trades[trades["Label"] == "Recession"]
    survives = (len(trades) >= 50 and len(early) > 0 and len(late) > 0 and early["Net"].mean() > 0 and late["Net"].mean() > 0
                and early["Excess"].mean() > 0 and late["Excess"].mean() > 0 and t_value >= 2.9)
    return {"Trigger": name, "Trades": len(trades), "Win %": (trades["Net"] > 0).mean() * 100, "Avg net %": trades["Net"].mean(),
            "Median %": trades["Net"].median(), "Excess": trades["Excess"].mean(), "Early net": early["Net"].mean(),
            "Late net": late["Net"].mean(), "Early exc": early["Excess"].mean(), "Late exc": late["Excess"].mean(), "t": t_value,
            "Rec N": len(recession), "Rec net": recession["Net"].mean() if len(recession) else np.nan,
            "Rec exc": recession["Excess"].mean() if len(recession) else np.nan, "Survives": survives}


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    frames, _ = mc.load()
    data = Data()
    table_by_stock = {symbol: indicators(frame) for symbol, frame in frames.items()}
    basket = data.returns.mean(axis=1).fillna(0).to_numpy()

    rows, all_trades = [], {}
    for name, parts in TRIGGERS.items():
        trades = find_trades(data, frames, table_by_stock, parts, basket)
        all_trades[name] = trades
        rows.append(summarize(name, trades))
    result = pd.DataFrame(rows).sort_values("Avg net %", ascending=False)
    result.round(3).to_csv(mc.ROOT / "research" / "trigger_results.csv", index=False)
    print("TRIGGERS AFTER COSTS (10-day max hold)")
    print(result.round(2).to_string(index=False))
    print("\nSurvivors:", result[result["Survives"]]["Trigger"].tolist() or "none")

    print("\nYOUR STOCKS, past trades (n, win %, avg net %)")
    cells = {}
    for name in ("Breakout + Volume", "Breakout + Volume + ADX", "Sto cross", "Sto cross + Volume"):
        trades = all_trades[name]
        cells[name] = {s: (lambda p: f"{len(p)}, {(p['Net'] > 0).mean() * 100:.0f}%, {p['Net'].mean():+.2f}" if len(p) else "0")(trades[trades["Symbol"] == s])
                       for s in WATCH}
    print(pd.DataFrame(cells).to_string())

    print(f"\nSIGNAL CHECK AT {data.dates[-1]}")
    columns = ["breakout", "volume", "sto_up", "sto_cross", "adx_trend", "K", "D", "ADX", "+DI", "-DI", "VolRatio", "PriorHigh"]
    latest = pd.DataFrame({s: table_by_stock[s].iloc[-1][columns] for s in WATCH}).T
    latest.insert(0, "Close", [frames[s]["Close"].iat[-1] for s in WATCH])
    print(latest.to_string())
    print("\nFired in the last 5 sessions:")
    for name, parts in TRIGGERS.items():
        hits = [s for s, t in table_by_stock.items() if s not in mc.EXCLUDE
                and np.logical_and.reduce([t[p].iloc[-5:].fillna(False).to_numpy(dtype=bool) for p in parts]).any()]
        if hits:
            print(f"  {name}: {' '.join(hits)}")


if __name__ == "__main__":
    main()
