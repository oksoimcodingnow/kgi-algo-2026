"""How hard are KGI's return and drawdown rules across past 20-trading-day windows of the real SET50 index?

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\window_stats.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

WORKSPACE = Path(__file__).resolve().parents[1] / "tradesim"
WINDOW = 20


def max_drawdown(curve):
    peak = np.maximum.accumulate(curve)
    return float(((peak - curve) / peak).max())


def main():
    index = pd.read_csv(WORKSPACE / "marketInfo" / "daily_history" / "SET50.csv").sort_values("Date")
    curve = index["Close"].to_numpy()

    rows = []
    for start in range(len(curve) - WINDOW):
        path = curve[start : start + WINDOW + 1] / curve[start]
        rows.append((path[-1] - 1, max_drawdown(path)))
    stats = pd.DataFrame(rows, columns=["ret", "dd"]) * 100

    print(f"Windows: {len(stats)} overlapping {WINDOW}-day periods, {index['Date'].iloc[0]} to {index['Date'].iloc[-1]}")
    print(f"SET50 return %: median {stats.ret.median():.2f}, 10th pct {stats.ret.quantile(.1):.2f}, "
          f"90th pct {stats.ret.quantile(.9):.2f}")
    print(f"SET50 up in {(stats.ret > 0).mean():.0%} of windows")
    print(f"SET50 max DD %: median {stats.dd.median():.2f}, 10th pct {stats.dd.quantile(.1):.2f}, "
          f"90th pct {stats.dd.quantile(.9):.2f}")
    print(f"KGI DD limit (1.5x) %: median {1.5 * stats.dd.median():.2f}, "
          f"tight case (10th pct) {1.5 * stats.dd.quantile(.1):.2f}")


if __name__ == "__main__":
    main()
