"""Protocol's idea 1: screen monthly, after classifying the market regime. Also checks season.

Rules fixed BEFORE looking at results:
- Regime at each month-end, from the SET50 index's last 63 trading days:
  Abundance = up more than 5%. Recession = down more than 5%. Normal = in between.
  This is a price-based label. It does not measure an actual economic recession.
- Three screens, each picks 10 stocks at month-end and holds one month, equal weight:
  Momentum = best return from 63 to 5 days ago. Low vol = lowest 60-day volatility.
  Reversal = worst return over the last 21 days.
- Cost: 0.98% (median round trip) for each position replaced. First month pays half.
- Judge against the equal-weight basket of the same stocks, which shares the survivorship bias.

Uses KGI's daily data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\regime_study.py
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "tradesim"
ROUND_TRIP = 0.0098
PICKS = 10
LOOKBACK = 63
THRESHOLD = 0.05


def load_closes():
    symbols = pd.read_csv("marketInfo/symbolSET50/Symbol_SET50.csv")["Symbol"].str.strip().tolist()
    closes = {}
    for symbol in [*symbols, "SET50"]:
        daily = pd.read_csv(os.path.join("marketInfo", "daily_history", f"{symbol}.csv"))
        closes[symbol] = daily.set_index("Date")["Close"]
    closes = pd.DataFrame(closes).sort_index()
    return closes.drop(columns="SET50"), closes["SET50"]


def regime_at(index, pos):
    change = index.iloc[pos] / index.iloc[pos - LOOKBACK] - 1
    label = "Abundance" if change > THRESHOLD else "Recession" if change < -THRESHOLD else "Normal"
    return label, change


def screen_scores(prices, pos):
    now = prices.iloc[pos]
    returns = prices.iloc[pos - 60 : pos + 1].pct_change(fill_method=None)
    enough = prices.iloc[: pos + 1].notna().sum() > LOOKBACK
    usable = now.notna() & prices.iloc[pos - LOOKBACK].notna() & enough
    return {
        "Momentum": (prices.iloc[pos - 5] / prices.iloc[pos - LOOKBACK] - 1)[usable].sort_values(ascending=False),
        "Low vol": returns.std()[usable].sort_values(),
        "Reversal": (now / prices.iloc[pos - 21] - 1)[usable].sort_values(),
    }


def monthly_rows(prices, index):
    dates = index.index.to_series()
    month_ends = dates.groupby(dates.str[:7]).last().tolist()[:-1]  # last month is incomplete
    positions = [index.index.get_loc(d) for d in month_ends]
    held, rows = {}, []
    for pos, next_pos in zip(positions, positions[1:]):
        if pos < LOOKBACK:
            continue
        regime, change = regime_at(index, pos)
        forward = prices.iloc[next_pos] / prices.iloc[pos] - 1
        market = index.iloc[next_pos] / index.iloc[pos] - 1
        scores = screen_scores(prices, pos)
        basket = forward[scores["Low vol"].index].mean()
        row = {"Month end": index.index[pos], "Regime": regime, "SET50 63d": change, "SET50 next": market,
               "Basket next": basket}
        for name, ranked in scores.items():
            picks = set(ranked.index[:PICKS])
            cost = ROUND_TRIP / 2 if name not in held else ROUND_TRIP * len(picks - held[name]) / PICKS
            held[name] = picks
            row[name] = forward[list(picks)].mean() - cost
        rows.append(row)
    return pd.DataFrame(rows)


def t_stat(values):
    return values.mean() / (values.std(ddof=1) / np.sqrt(len(values))) if len(values) > 2 else np.nan


def winter_windows(index):
    rows = []
    for year in sorted({int(d[:4]) for d in index.index}):
        window = index[(index.index >= f"{year}-12-17") & (index.index <= f"{year + 1}-01-15")]
        if len(window) < 10:
            continue
        curve = window.to_numpy()
        peak = np.maximum.accumulate(curve)
        rows.append({"Window": f"{window.index[0]} to {window.index[-1]}", "Days": len(window),
                     "SET50 %": round((curve[-1] / curve[0] - 1) * 100, 2),
                     "Max DD %": round(((peak - curve) / peak).max() * 100, 2)})
    return pd.DataFrame(rows)


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 200)
    prices, index = load_closes()
    months = monthly_rows(prices, index)
    months.round(5).to_csv(ROOT / "research" / "regime_study.csv", index=False)
    print(f"{len(months)} monthly decisions, {months['Month end'].iloc[0]} to {months['Month end'].iloc[-1]}")

    print("\nNext-month SET50 by regime:")
    print(months.groupby("Regime")["SET50 next"].agg(
        Months="size", Mean_pct=lambda x: round(x.mean() * 100, 2), Up=lambda x: f"{(x > 0).mean():.0%}").to_string())

    rows = []
    for regime in ["All", "Abundance", "Normal", "Recession"]:
        part = months if regime == "All" else months[months["Regime"] == regime]
        for name in ("Momentum", "Low vol", "Reversal"):
            edge = part[name] - part["Basket next"]
            rows.append({"Regime": regime, "Screen": name, "Months": len(part),
                         "Net %/mo": round(part[name].mean() * 100, 2),
                         "vs SET50": round((part[name] - part["SET50 next"]).mean() * 100, 2),
                         "vs basket": round(edge.mean() * 100, 2),
                         "Beat basket": f"{(edge > 0).mean():.0%}", "t": round(t_stat(edge), 2)})
    print("\nScreens after cost:")
    print(pd.DataFrame(rows).to_string(index=False))

    print("\nCompetition-season windows (17 Dec to 15 Jan):")
    print(winter_windows(index).to_string(index=False))

    calendar = index.groupby(index.index.str[:7]).last().pct_change().dropna()
    by_month = calendar.groupby(calendar.index.str[5:7]).agg(["size", "mean"])
    print("\nSET50 by calendar month (mean %, years):")
    print("  ".join(f"{m}:{row['mean'] * 100:+.1f}({int(row['size'])})" for m, row in by_month.iterrows()))

    label, change = regime_at(index, len(index) - 1)
    print(f"\nLatest regime ({index.index[-1]}): {label}, SET50 63-day change {change:+.2%}")


if __name__ == "__main__":
    main()
