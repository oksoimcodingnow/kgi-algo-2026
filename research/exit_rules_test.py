"""Entry and exit rules on top of the Switch picks, judged trade by trade.

Rules fixed BEFORE looking at results:
- Stocks: Switch picks from combo_test.py (momentum in Abundance, else low beta; BANK + FIN at most 3 of 10;
  MRDIYT excluded), chosen at each month-end with past data only. Each position is 9.5% of NAV.
- Three samples: daily bars Apr 2024-Sep 2025, daily bars Oct 2025-Sep 2026, 60-minute bars 1 Jul-6 Nov 2026.
- A signal at a bar's close fills at the NEXT tradable bar's close, paying half the stock's round-trip cost.
  On 60-minute bars only the 10:00, 11:00, 12:00, 14:00 and 15:00 bars can fill, because the 09:00, 13:00 and
  16:00 bars can contain auctions or the break, and KGI's auction ticks never fill.
- Rules (percent levels use closes; "wait" = bars before buying the stock again):
    Hold                = buy and keep until the stock leaves the monthly picks.
    Stop 4%             = sell at -4%, no re-buy until next month.
    Target 4 / stop 4   = sell at +4% or -4%, wait 5 bars.
    Take profit 3%      = sell at +3%, no stop, wait 5 bars.
    Trail 5%            = sell 5% below the peak since entry, wait 5 bars.
    Breakout + trail 4% = buy above the prior 20-bar high, sell 4% below the peak.
    Pullback            = buy 1.5 std below the 20-bar mean, sell at the mean or at -4%.
    Core 6 + pullback 4 = hold the first 6 picks, trade the other 4 with the Pullback rule.
- Contest check: every 20-day window as a fresh contest. Each position pays a full round trip and counts as one
  trade. A window passes if DD < 1.5x SET50's, exposure >= 50%, 5+ trades, 5+ stocks, average trade profit > 0.
- A rule is "promising" only if, in ALL three samples, its average closed trade is positive and its contest
  pass rate is higher than Hold's.

Uses KGI's data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\exit_rules_test.py
"""
import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

from combo_test import Pickers
from regime_study import ROOT, WORKSPACE
from year_test import ENTRY_COST, Data, max_dd

NAV0 = 10_000_000
SLOT = 0.095
BARS = 20
TRADABLE_HOURS = {"10", "11", "12", "14", "15"}
NEVER = 10**9


@dataclass(frozen=True)
class Rule:
    name: str
    entry: str = "always"
    stop: float | None = None
    target: float | None = None
    trail: float | None = None
    wait: int | None = 5  # None = no re-buy until next month
    core: int = 0
    exit_at_mean: bool = False


RULES = [
    Rule("Hold"),
    Rule("Stop 4%", stop=0.04, wait=None),
    Rule("Target 4 / stop 4", stop=0.04, target=0.04),
    Rule("Take profit 3%", target=0.03),
    Rule("Trail 5%", trail=0.05),
    Rule("Breakout + trail 4%", entry="breakout", trail=0.04),
    Rule("Pullback", entry="pullback", stop=0.04, exit_at_mean=True),
    Rule("Core 6 + pullback 4", entry="pullback", stop=0.04, exit_at_mean=True, core=6),
]


class Bars:
    def __init__(self, closes, intraday):
        self.index = list(closes.index)
        self.columns = list(closes.columns)
        self.where = {s: i for i, s in enumerate(self.columns)}
        filled = closes.ffill()
        self.raw = closes.to_numpy(dtype=float)
        self.last = filled.to_numpy(dtype=float)
        self.mean = filled.rolling(BARS).mean().to_numpy(dtype=float)
        self.std = filled.rolling(BARS).std().to_numpy(dtype=float)
        self.high = filled.rolling(BARS).max().shift(1).to_numpy(dtype=float)
        self.tradable = [t[11:13] in TRADABLE_HOURS for t in self.index] if intraday else [True] * len(self.index)


def load_60m(symbols):
    frames = {s: pd.read_csv(os.path.join("marketInfo", "intraday_history", "60m", f"{s}.csv")).set_index("Timestamp")["Close"]
              for s in symbols}
    return pd.DataFrame(frames).sort_index()


def monthly_picks(data, pickers):
    months = sorted({d[:7] for d in data.dates if d >= "2024-04"})
    picks = {}
    for month in months:
        pos = int(np.searchsorted(data.dates, f"{month}-01")) - 1
        picks[month] = pickers.switch(pos, [])
    return picks


def wants_entry(rule, bars, i, c, symbol, core):
    if rule.entry == "always" or symbol in core:
        return True
    if rule.entry == "breakout":
        return not np.isnan(bars.high[i, c]) and bars.last[i, c] > bars.high[i, c]
    return not np.isnan(bars.mean[i, c]) and bars.last[i, c] < bars.mean[i, c] - 1.5 * bars.std[i, c]


def wants_exit(rule, bars, i, c, position, symbol, core):
    price = bars.last[i, c]
    if symbol in core:
        return False
    if rule.stop and price <= position["entry"] * (1 - rule.stop):
        return True
    if rule.target and price >= position["entry"] * (1 + rule.target):
        return True
    if rule.trail and price <= position["peak"] * (1 - rule.trail):
        return True
    return bool(rule.exit_at_mean and not np.isnan(bars.mean[i, c]) and price >= bars.mean[i, c])


def simulate(bars, picks_by_month, rule, half_cost, first, last):
    start = int(np.searchsorted(bars.index, first))
    end = int(np.searchsorted(bars.index, f"{last}~")) - 1
    cash, positions, to_buy, to_sell, blocked, trades, rows = float(NAV0), {}, set(), set(), {}, [], []
    month, picks, core = None, [], set()

    for i in range(start, end + 1):
        stamp = bars.index[i]
        if stamp[:7] != month:
            month, picks = stamp[:7], picks_by_month[stamp[:7]]
            core = set(picks[: rule.core])
            blocked.clear()
            to_buy.clear()
            to_sell |= {s for s in positions if s not in picks}
            # Picks were decided at the last month-end close, so held names fill on the month's first tradable bar.
            to_buy |= {s for s in picks if s not in positions and (rule.entry == "always" or s in core)}

        if bars.tradable[i]:
            for symbol in sorted(to_sell):
                price = bars.raw[i, bars.where[symbol]]
                if np.isnan(price):
                    continue
                held = positions.pop(symbol)
                cash += held["shares"] * price * (1 - half_cost[symbol])
                trades.append({**held, "symbol": symbol, "exit": price, "exit_day": stamp[:10]})
                to_sell.discard(symbol)
            nav = cash + sum(p["shares"] * bars.last[i, bars.where[s]] for s, p in positions.items())
            for symbol in sorted(to_buy):
                price = bars.raw[i, bars.where[symbol]]
                if np.isnan(price):
                    continue
                to_buy.discard(symbol)
                if symbol in positions or symbol not in picks:
                    continue
                value = min(nav * SLOT, cash / (1 + half_cost[symbol]))
                if value <= 0:
                    continue
                cash -= value * (1 + half_cost[symbol])
                positions[symbol] = {"shares": value / price, "entry": price, "peak": price, "entry_day": stamp[:10]}

        invested = sum(p["shares"] * bars.last[i, bars.where[s]] for s, p in positions.items())
        nav = cash + invested
        rows.append({"Stamp": stamp, "NAV": nav, "Exposure": invested / nav})

        for symbol in picks:
            c = bars.where[symbol]
            if np.isnan(bars.last[i, c]):
                continue
            if symbol in positions and symbol not in to_sell:
                held = positions[symbol]
                held["peak"] = max(held["peak"], bars.last[i, c])
                if wants_exit(rule, bars, i, c, held, symbol, core):
                    to_sell.add(symbol)
                    blocked[symbol] = NEVER if rule.wait is None else i + rule.wait
            elif symbol not in positions and symbol not in to_buy and i >= blocked.get(symbol, -1):
                if wants_entry(rule, bars, i, c, symbol, core):
                    to_buy.add(symbol)

    open_trades = [{**p, "symbol": s, "exit": None, "exit_day": None} for s, p in positions.items()]
    return pd.DataFrame(rows).set_index("Stamp"), trades, open_trades


def evaluate(curve, trades, open_trades, data):
    daily = curve.groupby(curve.index.str[:10]).agg(NAV=("NAV", "last"), Exposure=("Exposure", "mean"))
    days = list(daily.index)
    previous = data.dates[data.dates.index(days[0]) - 1]
    calendar = [previous, *days]
    day_of = {d: k for k, d in enumerate(calendar)}
    nav = np.r_[NAV0, daily["NAV"].to_numpy()]
    exposure = np.r_[daily["Exposure"].iat[0], daily["Exposure"].to_numpy()]
    bench = data.index.reindex(calendar).ffill().to_numpy()
    marks = data.marks.reindex(calendar).ffill()
    mark_values, columns = marks.to_numpy(), {s: i for i, s in enumerate(marks.columns)}

    every = [*trades, *open_trades]
    enter = np.array([day_of[t["entry_day"]] for t in every])
    leave = np.array([day_of[t["exit_day"]] if t["exit_day"] else NEVER for t in every])
    in_price = np.array([t["entry"] for t in every], dtype=float)
    out_price = np.array([t["exit"] if t["exit"] is not None else np.nan for t in every], dtype=float)
    shares = np.array([t["shares"] for t in every], dtype=float)
    stock = np.array([columns[t["symbol"]] for t in every])
    half = np.array([data.half_cost[t["symbol"]] for t in every], dtype=float)

    passed, alpha = [], []
    for ws in range(1, len(calendar) - 19):
        we = ws + 19
        path = nav[ws - 1 : we + 1] / nav[ws - 1]
        path[1:] *= 1 - exposure[ws] * ENTRY_COST
        market = bench[ws - 1 : we + 1] / bench[ws - 1]
        live = (enter <= we) & (leave >= ws)
        ok = max_dd(path) < 1.5 * max_dd(market) and exposure[ws : we + 1].mean() >= 0.5
        ok = ok and live.sum() >= 5 and len(set(stock[live])) >= 5
        if ok:
            p0 = np.where(enter[live] >= ws, in_price[live], mark_values[ws - 1, stock[live]])
            closed = leave[live] <= we
            p1 = np.where(closed, out_price[live], mark_values[we, stock[live]])
            profit = shares[live] * (p1 - p0) - shares[live] * (p0 + p1) * half[live]
            ok = profit.mean() > 0
        passed.append(ok)
        alpha.append(ok and path[-1] >= 1 and path[-1] >= market[-1])

    closed_profit = np.array([t["shares"] * (t["exit"] * (1 - data.half_cost[t["symbol"]])
                                             - t["entry"] * (1 + data.half_cost[t["symbol"]])) for t in trades])
    return {"Ret %": (nav[-1] / nav[0] - 1) * 100, "SET50 %": (bench[-1] / bench[0] - 1) * 100,
            "Max DD %": max_dd(nav) * 100, "SET50 DD": max_dd(bench) * 100, "Exposure %": exposure[1:].mean() * 100,
            "Trades": len(trades), "Win %": (closed_profit > 0).mean() * 100 if len(trades) else np.nan,
            "Avg trade": closed_profit.mean() if len(trades) else np.nan,
            "Contest pass %": np.mean(passed) * 100, "Alpha-ok %": np.mean(alpha) * 100, "Windows": len(passed)}


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)
    data = Data()
    picks = monthly_picks(data, Pickers(data))
    daily_bars = Bars(data.prices, intraday=False)
    hourly_bars = Bars(load_60m(list(data.prices.columns)), intraday=True)
    samples = {"Daily Apr24-Sep25": (daily_bars, "2024-04-01", "2025-09-30"),
               "Daily Oct25-Sep26": (daily_bars, "2025-10-01", "2026-09-30"),
               "60m Jul-Nov26": (hourly_bars, "2026-07-01", "2026-11-06")}

    rows = []
    for sample, (bars, first, last) in samples.items():
        for rule in RULES:
            curve, trades, open_trades = simulate(bars, picks, rule, data.half_cost, first, last)
            rows.append({"Sample": sample, "Rule": rule.name, **evaluate(curve, trades, open_trades, data)})
    results = pd.DataFrame(rows)
    results.round(3).to_csv(ROOT / "research" / "exit_rules_results.csv", index=False)
    for sample in samples:
        print(f"\n{sample}")
        print(results[results["Sample"] == sample].drop(columns="Sample").round(2).to_string(index=False))

    hold = results[results["Rule"] == "Hold"].set_index("Sample")["Contest pass %"]
    promising = []
    for rule in RULES[1:]:
        part = results[results["Rule"] == rule.name].set_index("Sample")
        if all(part.at[s, "Avg trade"] > 0 and part.at[s, "Contest pass %"] > hold[s] for s in samples):
            promising.append(rule.name)
    print("\nPromising by the fixed rule:", promising or "none")


if __name__ == "__main__":
    main()
