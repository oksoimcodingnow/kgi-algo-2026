"""What, known before a contest starts, predicts a positive average trade?

Rules fixed BEFORE looking at results:
- Part A, market signals. Use the 608 Switch contest windows in exposure_windows.csv (80% exposure). The outcome is
  whether the average closed trade was positive. Signals are read at the close before each window.
- Earlier data = windows starting before 1 Oct 2025. Later data = the rest. Low and high thirds are set on earlier data.
- A market signal survives only if: high-vs-low gap is at least 10 points in BOTH halves, in the same direction,
  and its correlation beats a circular-shift test at p < 0.0056 (0.05 / 9 signals). Shifting respects overlapping windows.
- Part B, stock signals. Every 20 trading days, rank all usable stocks by each signal and compare with the next
  20-day return after that stock's round-trip cost. These periods do not overlap.
- A stock signal survives only if its mean rank correlation has |t| >= 2.7 (about 0.05 / 8) and the same sign in both halves.
- Survivors are leads, not proof. The stock list is today's SET50, which flatters past results.

Uses KGI's daily data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\payoff_drivers.py
"""
import os

import numpy as np
import pandas as pd

from combo_test import Pickers
from regime_study import LOOKBACK, ROOT, WORKSPACE, t_stat
from year_test import Data

SPLIT = "2025-10-01"
STEPS = 20
MARKET_P = 0.05 / 9
STOCK_T = 2.7


def market_signals(data):
    index = data.index
    above = (data.marks > data.marks.rolling(50).mean()).where(data.prices.notna())
    usual = data.vol20.expanding().median()
    frame = pd.DataFrame({
        "SET50 5-day change": index.pct_change(5, fill_method=None),
        "SET50 20-day change": index.pct_change(20, fill_method=None),
        "SET50 63-day change": index.pct_change(LOOKBACK, fill_method=None),
        "Gap to 50-day average": index / index.rolling(50).mean() - 1,
        "Gap to 120-day average": index / index.rolling(120).mean() - 1,
        "Fall from 120-day high": index / index.rolling(120).max() - 1,
        "Volatility vs usual": data.vol20 / usual,
        "Stocks above 50-day avg": above.mean(axis=1),
        "Stocks up over 20 days": (data.prices.pct_change(20, fill_method=None) > 0).where(data.prices.notna()).mean(axis=1),
    })
    return frame.shift(1), frame.iloc[-1]  # shifted: value at the close before each date


def shift_p(x, y):
    x, y = (x - x.mean()) / x.std(), y - y.mean()
    real = abs(np.mean(x * y))
    shifted = [abs(np.mean(np.roll(x, k) * y)) for k in range(1, len(x))]
    return (1 + np.sum(np.array(shifted) >= real)) / len(x)


def part_a(data):
    table = pd.read_csv(ROOT / "research" / "exposure_windows.csv")
    windows = table[table["Exposure"] == 80].set_index("Start")
    signals, latest = market_signals(data)
    y = windows["payoff_ok"].astype(float)
    qualifies = windows["qualifies"].astype(float)
    early, late = windows.index < SPLIT, windows.index >= SPLIT
    rows = []
    for name in signals.columns:
        x = signals[name].reindex(windows.index)
        ok = x.notna().to_numpy()
        low, high = x[early].quantile([1 / 3, 2 / 3])
        rate = lambda mask, side: y[mask & (x <= low if side == "low" else x >= high)].mean() * 100
        early_gap = rate(early, "high") - rate(early, "low")
        late_gap = rate(late, "high") - rate(late, "low")
        p = shift_p(x[ok].to_numpy(), y[ok].to_numpy())
        survives = abs(early_gap) >= 10 and abs(late_gap) >= 10 and np.sign(early_gap) == np.sign(late_gap) and p < MARKET_P
        third = "low" if latest[name] <= low else "high" if latest[name] >= high else "middle"
        best = x >= high if early_gap > 0 else x <= low
        rows.append({"Signal": name, "Early low %": rate(early, "low"), "Early high %": rate(early, "high"),
                     "Late low %": rate(late, "low"), "Late high %": rate(late, "high"), "p": p,
                     "Survives": survives, "Qualify in better third %": qualifies[best].mean() * 100,
                     "Now": latest[name], "Now in": third})
    print(f"PART A: market signals. Positive-average-trade rate overall {y.mean() * 100:.1f}%")
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    return pd.DataFrame(rows)


def stock_signals(data, picker, pos):
    names = picker.names(pos)
    prices = data.marks[names]
    returns = data.returns[names]
    now = prices.iloc[pos]
    frame = pd.DataFrame({
        "Momentum 63 to 5 days": prices.iloc[pos - 5] / prices.iloc[pos - LOOKBACK] - 1,
        "20-day change": now / prices.iloc[pos - 20] - 1,
        "5-day change": now / prices.iloc[pos - 5] - 1,
        "Gap to 50-day average": now / prices.iloc[pos - 49 : pos + 1].mean() - 1,
        "Fall from 120-day high": now / prices.iloc[pos - 119 : pos + 1].max() - 1,
        "60-day volatility": returns.iloc[pos - 59 : pos + 1].std(),
        "120-day beta": picker.betas(pos),
        "Round-trip cost": pd.Series({s: data.half_cost[s] * 2 for s in names}),
    })
    return frame.dropna()


def part_b(data):
    picker = Pickers(data)
    start = int(np.searchsorted(data.dates, "2024-04-01"))
    records = []
    for ws in range(start, len(data.dates) - STEPS, STEPS):
        signals = stock_signals(data, picker, ws - 1)
        forward = data.marks[signals.index].iloc[ws + STEPS] / data.marks[signals.index].iloc[ws] - 1
        net = forward - signals["Round-trip cost"]
        for name in signals.columns:
            ranked = signals[name].sort_values()
            ic = signals[name].rank().corr(net.rank())
            records.append({"Date": data.dates[ws], "Signal": name, "IC": ic,
                            "Low 10 win %": (net[ranked.index[:10]] > 0).mean() * 100,
                            "High 10 win %": (net[ranked.index[-10:]] > 0).mean() * 100,
                            "Low 10 net %": net[ranked.index[:10]].mean() * 100,
                            "High 10 net %": net[ranked.index[-10:]].mean() * 100,
                            "All win %": (net > 0).mean() * 100})
    frame = pd.DataFrame(records)
    rows = []
    for name, part in frame.groupby("Signal", sort=False):
        early, late = part[part["Date"] < SPLIT], part[part["Date"] >= SPLIT]
        t_all, t_early, t_late = t_stat(part["IC"]), t_stat(early["IC"]), t_stat(late["IC"])
        rows.append({"Signal": name, "Periods": len(part), "Mean IC": part["IC"].mean(), "t": t_all, "t early": t_early,
                     "t late": t_late, "Low10 win": part["Low 10 win %"].mean(), "High10 win": part["High 10 win %"].mean(),
                     "All win": part["All win %"].mean(), "Low10 net": part["Low 10 net %"].mean(),
                     "High10 net": part["High 10 net %"].mean(),
                     "Survives": abs(t_all) >= STOCK_T and np.sign(t_early) == np.sign(t_late)})
    result = pd.DataFrame(rows)
    print("\nPART B: stock signals vs next 20 days after cost")
    print(result.round(3).to_string(index=False))
    return result


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    data = Data()
    market = part_a(data)
    stocks = part_b(data)
    market.round(4).to_csv(ROOT / "research" / "payoff_market_signals.csv", index=False)
    stocks.round(4).to_csv(ROOT / "research" / "payoff_stock_signals.csv", index=False)
    print("\nSurvivors:", market[market["Survives"]]["Signal"].tolist(), stocks[stocks["Survives"]]["Signal"].tolist())


if __name__ == "__main__":
    main()
