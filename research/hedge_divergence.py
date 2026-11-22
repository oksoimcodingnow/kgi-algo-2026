"""Protocol's idea: hedge with negatively correlated stocks, and buy dips on bullish divergence.

Rules fixed BEFORE looking at results:
- KGI bans short selling, so a hedge can only be a stock held long that tends to move against SET50.
- Part 1, hedge: at each month-end, measure each stock's 120-day correlation to SET50. Check how many are negative,
  whether the 10 lowest (at most 3 BANK + FIN) stay low over the next 20 days, and how they do when SET50 falls.
- Part 2, divergence: bullish RSI(14) divergence on daily closes. A swing low is a close below the 2 closes on each side.
  Signal when the new swing low is below a swing low 5-30 days earlier, its RSI is higher, and the earlier RSI was under 35.
  It is known 2 days after the low. Buy at the next close. Sell after 10 days, or at the next close after closing below the low.
  Each trade pays the stock's round-trip cost. Excess = trade minus the equal-weight stock basket over the same days.
  It survives only if average net and excess are above 0 in BOTH halves (split 1 Oct 2025) and monthly-clustered t >= 2.
- Part 3, portfolio, every 20-day contest (each stock 1 position):
    Core only = 10 lowest-correlation stocks at 55%, sold on the last day.
    Core + dips, core open = also up to 5 divergence trades at 5% each. Core stays open; dip trades close by rule, win or lose.
    Core + dips, sell all = the same, with everything sold on the last day.
- Qualifies = DD < 1.5x SET50's, exposure >= 50%, 5+ closed trades, average closed trade > 0.
- Windows overlap and today's SET50 members flatter past results.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\hedge_divergence.py
"""
import os

import numpy as np
import pandas as pd

from combo_test import EXCLUDE, Pickers
from regime_study import ROOT, WORKSPACE, t_stat
from year_test import Data, max_dd

SPLIT = "2025-10-01"
STEPS = 20
HOLD = 10
CORE_SLOT = 0.055
DIP_SLOT = 0.05
MAX_DIPS = 5


def rsi(close, period=14):
    series = close.dropna()
    change = series.diff()
    gain = change.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-change.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    return (100 - 100 / (1 + gain / loss.replace(0, np.nan))).reindex(close.index)


def correlations(data, pos, picker):
    window = data.returns.iloc[pos - 119 : pos + 1]
    market = data.market.iloc[pos - 119 : pos + 1]
    names = [s for s in picker.names(pos) if window[s].notna().sum() >= 100]
    return window[names].corrwith(market).sort_values()


def part_one(data, picker):
    positions = [i for i, end in enumerate(data.month_end) if end and 120 <= i < len(data.dates) - STEPS]
    rows = []
    for pos in positions:
        corr = correlations(data, pos, picker)
        core = picker.capped(corr.index)
        next_r = data.returns.iloc[pos + 1 : pos + STEPS + 1]
        next_m = data.market.iloc[pos + 1 : pos + STEPS + 1]
        book = next_r[core].mean(axis=1)
        rows.append({"Date": data.dates[pos], "Negative": int((corr < 0).sum()), "Stocks": len(corr), "Lowest": corr.iloc[0],
                     "Core past corr": corr[core].mean(), "Core next corr": book.corr(next_m),
                     "Core next %": ((1 + book).prod() - 1) * 100, "SET50 next %": ((1 + next_m).prod() - 1) * 100})
    frame = pd.DataFrame(rows)
    fell = frame[frame["SET50 next %"] < 0]
    print(f"PART 1: {len(frame)} month-ends. Negative-correlation stocks per month: median {frame['Negative'].median():.0f} of "
          f"{frame['Stocks'].median():.0f}, max {frame['Negative'].max()}. Months with none: {(frame['Negative'] == 0).sum()}")
    print(f"10 lowest: past correlation {frame['Core past corr'].mean():.2f}, next-20-day correlation {frame['Core next corr'].mean():.2f}")
    print(f"When SET50 fell ({len(fell)} periods): core {fell['Core next %'].mean():.2f}% vs SET50 {fell['SET50 next %'].mean():.2f}%, "
          f"core rose in {(fell['Core next %'] > 0).sum()}")
    latest = correlations(data, len(data.dates) - 1, picker)
    print("Lowest today:", {k: round(v, 2) for k, v in latest.head(8).items()})
    return frame


def find_events(data):
    events = []
    for symbol in data.prices.columns:
        if symbol in EXCLUDE:
            continue
        close = data.prices[symbol].to_numpy(dtype=float)
        strength = rsi(data.prices[symbol]).to_numpy(dtype=float)
        pivots = [p for p in range(2, len(close) - 2)
                  if np.isfinite(close[p - 2 : p + 3]).all()
                  and close[p] < min(close[p - 2], close[p - 1], close[p + 1], close[p + 2])]
        for p in pivots:
            earlier = [q for q in pivots if 5 <= p - q <= 30 and close[q] > close[p]
                       and strength[q] < 35 and strength[p] > strength[q]]
            entry = p + 3
            if not earlier or entry >= len(close) or not bool(data.usable(p + 2).get(symbol, False)):
                continue
            exit_pos = min(entry + HOLD, len(close) - 1)
            for t in range(entry, exit_pos):
                if close[t] < close[p]:
                    exit_pos = t + 1
                    break
            if exit_pos <= entry:
                continue
            events.append({"Symbol": symbol, "Signal": p + 2, "Entry": entry, "Exit": exit_pos, "RSI": strength[p],
                           "Date": data.dates[entry], "Net %": (close[exit_pos] / close[entry] - 1 - data.half_cost[symbol] * 2) * 100})
    frame = pd.DataFrame(events).sort_values(["Entry", "RSI", "Symbol"]).reset_index(drop=True)
    basket = data.returns.mean(axis=1)
    frame["Basket %"] = [((1 + basket.iloc[a + 1 : b + 1]).prod() - 1) * 100 for a, b in zip(frame["Entry"], frame["Exit"])]
    frame["Excess"] = frame["Net %"] - frame["Basket %"]
    return frame


def part_two(events):
    clustered = events.groupby(events["Date"].str[:7])["Excess"].mean()
    net_clustered = events.groupby(events["Date"].str[:7])["Net %"].mean()
    rows = []
    for label, part in (("All", events), ("Early", events[events["Date"] < SPLIT]), ("Late", events[events["Date"] >= SPLIT])):
        rows.append({"Sample": label, "Trades": len(part), "Win %": (part["Net %"] > 0).mean() * 100, "Avg net %": part["Net %"].mean(),
                     "Median net %": part["Net %"].median(), "Avg excess": part["Excess"].mean()})
    table = pd.DataFrame(rows)
    early, late = table.iloc[1], table.iloc[2]
    survives = early["Avg net %"] > 0 and late["Avg net %"] > 0 and early["Avg excess"] > 0 and late["Avg excess"] > 0 and t_stat(clustered) >= 2
    print("\nPART 2: bullish divergence trades after cost")
    print(table.round(2).to_string(index=False))
    print(f"Monthly-clustered t: excess {t_stat(clustered):.2f}, net {t_stat(net_clustered):.2f} ({len(clustered)} months). Survives: {survives}")
    return survives


def contest(data, ws, core, events_by_day, sell_all, use_dips):
    closes = data.marks
    held = {}
    cash = 1.0
    profits = []
    for symbol in core:
        price = closes[symbol].iat[ws]
        held[symbol] = {"shares": CORE_SLOT / price, "entry": price, "exit": None}
        cash -= CORE_SLOT * (1 + data.half_cost[symbol])
    nav, exposure = [], []
    last = ws + STEPS
    for t in range(ws, last + 1):
        for symbol in [s for s, p in held.items() if p["exit"] == t or (sell_all and t == last)]:
            p, half = held.pop(symbol), data.half_cost[symbol]
            price = closes[symbol].iat[t]
            cash += p["shares"] * price * (1 - half)
            profits.append(p["shares"] * (price * (1 - half) - p["entry"] * (1 + half)))
        if use_dips and ws < t < last:
            dips = sum(p["exit"] is not None for p in held.values())
            for event in events_by_day.get(t, []):
                if dips >= MAX_DIPS:
                    break
                symbol = event["Symbol"]
                if symbol in held or event["Signal"] < ws or cash < DIP_SLOT * 1.01:
                    continue
                price, half = closes[symbol].iat[t], data.half_cost[symbol]
                held[symbol] = {"shares": DIP_SLOT / price, "entry": price, "exit": int(event["Exit"])}
                cash -= DIP_SLOT * (1 + half)
                dips += 1
        invested = sum(p["shares"] * closes[s].iat[t] for s, p in held.items())
        nav.append(cash + invested)
        exposure.append(invested / nav[-1])
    return np.r_[1.0, nav], np.mean(exposure), profits


def part_three(data, picker, events):
    by_day = {day: part.to_dict("records") for day, part in events.groupby("Entry")}
    versions = {"Core only": (True, False), "Core + dips, core open": (False, True), "Core + dips, sell all": (True, True)}
    rows = []
    for ws in range(121, len(data.dates) - STEPS):
        core = picker.capped(correlations(data, ws - 1, picker).index)
        market = data.index.iloc[ws : ws + STEPS + 1].to_numpy(dtype=float)
        bench = (market[-1] / market[0] - 1) * 100
        kind = "Bull" if bench > 3 else "Bear" if bench < -3 else "Base"
        for name, (sell_all, dips) in versions.items():
            path, avg_exposure, profits = contest(data, ws, core, by_day, sell_all, dips)
            ret = (path[-1] - 1) * 100
            ok = max_dd(path) < 1.5 * max_dd(market) and avg_exposure >= 0.5 and len(profits) >= 5 and np.mean(profits) > 0
            rows.append({"Version": name, "Label": data.regime(ws - 1), "Case": kind, "ret": ret, "set50": bench, "dd": max_dd(path) * 100,
                         "exp": avg_exposure * 100, "trades": len(profits), "payoff": bool(profits) and np.mean(profits) > 0,
                         "qualifies": ok, "alpha": ok and ret >= 0 and ret >= bench})
    frame = pd.DataFrame(rows)
    frame.round(4).to_csv(ROOT / "research" / "hedge_divergence_contests.csv", index=False)

    def summarize(part):
        return pd.Series({"Contests": len(part), "At 0+": (part["ret"] >= 0).mean() * 100, "Beat SET50": (part["ret"] > part["set50"]).mean() * 100,
                          "Payoff>0": part["payoff"].mean() * 100, "Qualifies": part["qualifies"].mean() * 100, "Alpha-ok": part["alpha"].mean() * 100,
                          "Median %": part["ret"].median(), "Worst 5%": part["ret"].quantile(.05), "Med DD": part["dd"].median(),
                          "Exp %": part["exp"].mean(), "Trades": part["trades"].mean()})

    print("\nPART 3: all contests (% of contests)")
    print(frame.groupby("Version", sort=False).apply(summarize, include_groups=False).round(2).to_string())
    recession = frame[frame["Label"] == "Recession"]
    print("\nRecession starts")
    print(recession.groupby("Version", sort=False).apply(summarize, include_groups=False).round(2).to_string())
    print("\nRecession starts by case")
    print(recession.groupby(["Case", "Version"], sort=False).apply(summarize, include_groups=False).round(2).to_string())


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)
    data = Data()
    picker = Pickers(data)
    part_one(data, picker)
    events = find_events(data)
    events.round(4).to_csv(ROOT / "research" / "divergence_trades.csv", index=False)
    part_two(events)
    part_three(data, picker, events)


if __name__ == "__main__":
    main()
