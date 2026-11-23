"""Star Portfolio v1: one frozen rulebook built from our findings.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
1. Mode, from the close before the contest: Recession = 60% core. Normal or Abundance = 75% core.
2. Universe: passes the liquidity rule, 120+ days of data, round trip at most 1.3%, not MRDIYT.
3. Core, 10 equal-weight stocks:
     Recession or Normal: lowest 120-day beta, needing 120-day beta below 1.0 and 250-day beta below 1.2.
     Abundance: strongest momentum (63 to 5 days ago).
     Caps: BANK + FIN at most 3, oil-linked (PTT PTTEP OR TOP BCP PTTGC IVL) at most 2, any other sector at most 2.
4. Bets: up to 3 stocks outside the core at 5% each. Trigger = close above the prior 20-day High, volume at least 1.5x
   its 20-day average, ADX(14) at least 20 and +DI above -DI. Buy at the next close.
   Sell at the next close after a close below the signal day's Low, or 10 days after entry.
5. Exit version:
     Star A (only if KGI allows it): the 8 cheapest core stocks are bought in 4 lots. Sell the oldest lot at +1%, rebuy next open,
     at most 20 harvests. Nothing else in the core is sold.
     Star B (if KGI says no): no harvesting. Everything still held is sold on the last day.
Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table. Whole 100-share lots.

GATES, also fixed first. Each version must meet all of them:
- Qualifies in at least 90% of contests before Oct 2025, from Oct 2025, and Recession starts (Star B: at least 50%).
- Median return at least that of the same-size equal-weight basket of all liquid stocks using the same exit, in both halves.
- Beats SET50 in at least 50% of all contests.
These results reuse data that shaped the rules, so passing is not proof. The real test is data after 6 Nov 2026.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\star_portfolio.py
"""
import math
import os
from collections import deque

import numpy as np
import pandas as pd

import monte_carlo as mc
from combo_test import Pickers
from regime_study import LOOKBACK
from staircase_grid import FEE, INITIAL, Market, tick
from trigger_test import indicators
from year_test import Data, max_dd

OIL = {"PTT", "PTTEP", "OR", "TOP", "BCP", "PTTGC", "IVL"}
SPLIT = "2025-10-01"
BET_SIZE = 0.05
MAX_BETS = 3
HOLD = 10
MAX_HARVESTS = 20


class Rulebook:
    def __init__(self, data, frames, costs):
        self.data, self.frames, self.costs = data, frames, costs
        self.picker = Pickers(data)
        self.cache = {}

    def beta(self, pos, days):
        key = ("beta", pos, days)
        if key not in self.cache:
            window = self.data.returns.iloc[max(1, pos - days + 1) : pos + 1]
            market = self.data.market.iloc[max(1, pos - days + 1) : pos + 1]
            self.cache[key] = pd.Series({s: window[s].cov(market) / market[window[s].notna()].var()
                                         for s in window if window[s].notna().sum() >= 100})
        return self.cache[key]

    def universe(self, pos):
        key = ("universe", pos)
        if key not in self.cache:
            liquid = mc.choose(self.frames, pos, pd.Timestamp(self.data.dates[pos]).date(), self.costs)[0]
            usable = self.data.usable(pos)
            self.cache[key] = [s for s in liquid if usable[s] and self.data.half_cost[s] * 2 <= 0.013]
        return self.cache[key]

    def group(self, symbol):
        if symbol in OIL:
            return "OIL"
        sector = self.data.sector[symbol]
        return "FIN" if sector in ("BANK", "FIN") else sector

    def capped(self, ranked, count=10):
        picks, used = [], {}
        for symbol in ranked:
            group = self.group(symbol)
            cap = 3 if group == "FIN" else 2
            if used.get(group, 0) >= cap:
                continue
            picks.append(symbol)
            used[group] = used.get(group, 0) + 1
            if len(picks) == count:
                break
        return picks

    def decide(self, pos):
        key = ("decide", pos)
        if key in self.cache:
            return self.cache[key]
        mode = self.data.regime(pos)
        names = self.universe(pos)
        short, long = self.beta(pos, 120), self.beta(pos, 250)
        if mode == "Abundance":
            score = self.data.prices.iloc[pos - 5] / self.data.prices.iloc[pos - LOOKBACK] - 1
            ranked = list(score[names].dropna().sort_values(ascending=False).index)
        else:
            ordered = short.reindex(names).dropna().sort_values()
            ranked = [s for s in ordered.index if ordered[s] < 1.0 and long.get(s, 9) < 1.2]
        core = self.capped(ranked)
        size = 0.60 if mode == "Recession" else 0.75
        cheap = sorted(core, key=lambda s: tick(self.data.prices[s].iat[pos]) / self.data.prices[s].iat[pos])[:8]
        self.cache[key] = {"mode": mode, "core": core, "size": size, "sleeve": set(cheap), "liquid": names}
        return self.cache[key]


def run(market, signals, ratio, low, ws, steps, plan, exit_style, use_bets=True, core_override=None, sell_last=True):
    where = market.where
    core = core_override if core_override is not None else plan["core"]
    harvesting = exit_style == "A"
    sleeve = plan["sleeve"] if harvesting and core_override is None else set()
    if harvesting and core_override is not None:
        sleeve = set(sorted(core, key=lambda s: tick(market.close[ws - 1, where[s]]) / market.close[ws - 1, where[s]])[:8])
    cash = float(INITIAL)
    quantity = np.zeros(len(market.names))
    lots, rebuy, bets, waiting, profits, navs, exposures, log = {}, {}, {}, {}, [], [INITIAL], [], []
    budget = plan["size"] * INITIAL / max(len(core), 1)
    allowed = [s for s in plan["liquid"] if s not in core] if use_bets else []

    def buy(symbol, money, price, split=1):
        nonlocal cash
        unit = (price + tick(price)) * (1 + FEE)
        blocks = int(min(money, cash) / (100 * unit) + 1e-9)
        if blocks <= 0:
            return None
        parts = min(split, blocks)
        for lot in range(parts):
            lots.setdefault(symbol, deque()).append((100 * (blocks // parts + (lot < blocks % parts)), price + tick(price), unit))
        cash -= blocks * 100 * unit
        quantity[where[symbol]] += blocks * 100
        return blocks * 100

    def date(t):
        return market.index.index[t].strftime("%Y-%m-%d")

    harvests = 0
    for day in range(steps):
        t = ws + day
        if day == 0:
            for symbol in core:
                price = market.open[t, where[symbol]]
                if np.isfinite(price) and price > 0:
                    buy(symbol, budget, price, 4 if symbol in sleeve else 1)
        for symbol in sorted(rebuy):
            price = market.open[t, where[symbol]]
            if np.isfinite(price) and price > 0:
                wanted = rebuy.pop(symbol)
                buy(symbol, wanted * (price + tick(price)) * (1 + FEE), price)
        if harvesting:
            for symbol in sorted(sleeve):
                if harvests >= MAX_HARVESTS or symbol in rebuy or not lots.get(symbol):
                    continue
                price, high = market.open[t, where[symbol]], market.high[t, where[symbol]]
                if not np.isfinite(price) or not np.isfinite(high):
                    continue
                shares, fill, unit = lots[symbol][0]
                step = tick(fill * 1.01)
                limit = math.ceil(fill * 1.01 / step - 1e-9) * step
                trigger = limit + tick(limit)
                gap = price >= trigger
                if not gap and high < trigger:
                    continue
                net = (price - tick(price) if gap else limit) * (1 - FEE)
                if net <= unit:
                    continue
                lots[symbol].popleft()
                cash += shares * net
                quantity[where[symbol]] -= shares
                rebuy[symbol] = shares
                profits.append(shares * (net - unit))
                harvests += 1
        close = market.close[t]
        for symbol, trade in list(bets.items()):
            if trade["exit"] == t:
                net = (close[where[symbol]] - tick(close[where[symbol]])) * (1 - FEE)
                cash += trade["shares"] * net
                quantity[where[symbol]] -= trade["shares"]
                profits.append(trade["shares"] * (net - trade["unit"]))
                log.append({"Symbol": symbol, "Buy": trade["date"], "Sell": date(t), "Shares": trade["shares"]})
                lots.pop(symbol, None)
                del bets[symbol]
        for symbol, signal_low in list(waiting.items()):
            price = close[where[symbol]]
            if price > 0 and (shares := buy(symbol, BET_SIZE * INITIAL, price)):
                bets[symbol] = {"shares": shares, "unit": (price + tick(price)) * (1 + FEE), "low": signal_low, "exit": t + HOLD, "date": date(t)}
            del waiting[symbol]
        if not harvesting and sell_last and day == steps - 1:
            for symbol, queue in lots.items():
                net = (close[where[symbol]] - tick(close[where[symbol]])) * (1 - FEE)
                for shares, _, unit in queue:
                    cash += shares * net
                    profits.append(shares * (net - unit))
                queue.clear()
            quantity[:] = 0
            for symbol, trade in bets.items():
                log.append({"Symbol": symbol, "Buy": trade["date"], "Sell": date(t), "Shares": trade["shares"]})
            bets.clear()
        equity = float(quantity @ close)
        navs.append(cash + equity)
        exposures.append(equity / navs[-1])
        if day == steps - 1:
            break
        for symbol, trade in bets.items():
            if close[where[symbol]] < trade["low"] and trade["exit"] > t + 1:
                trade["exit"] = t + 1
        room = MAX_BETS - len(bets) - len(waiting)
        if room > 0:
            hits = [s for s in allowed if signals[s][t] and s not in bets and s not in waiting]
            for symbol in sorted(hits, key=lambda s: (-ratio[s][t], s))[:room]:
                waiting[symbol] = low[symbol][t]
    log.extend({"Symbol": s, "Buy": trade["date"], "Sell": None, "Shares": trade["shares"]} for s, trade in bets.items())

    bench = market.index.iloc[ws : ws + steps]
    path = bench["Close"].to_numpy(dtype=float)  # KGI measures SET50 from the first day's close
    ret, bench_ret = 100 * (navs[-1] / INITIAL - 1), 100 * (path[-1] / path[0] - 1)
    drawdown, bench_dd = 100 * max_dd(np.array(navs)), 100 * max_dd(path)
    exposure = 100 * float(np.mean(exposures))
    payoff = float(np.mean(profits)) if profits else 0.0
    qualifies = drawdown < 1.5 * bench_dd and exposure >= 50 and len(profits) >= 5 and payoff > 0
    return {"ret": ret, "set50": bench_ret, "dd": drawdown, "exposure": exposure, "trades": len(profits), "dd_ok": drawdown < 1.5 * bench_dd,
            "payoff_ok": payoff > 0, "qualifies": qualifies, "beat": ret > bench_ret, "alpha": qualifies and ret >= 0 and ret >= bench_ret,
            "case": "Bull" if bench_ret > 3 else "Bear" if bench_ret < -3 else "Base"}, log


def stats(frame):
    return pd.Series({"N": len(frame), "At 0+": (frame["ret"] >= 0).mean() * 100, "Beat": frame["beat"].mean() * 100,
                      "DD ok": frame["dd_ok"].mean() * 100, "Payoff>0": frame["payoff_ok"].mean() * 100, "Qualifies": frame["qualifies"].mean() * 100,
                      "Alpha": frame["alpha"].mean() * 100, "Median %": frame["ret"].median(), "Worst 5%": frame["ret"].quantile(.05),
                      "Worst": frame["ret"].min(), "Med DD": frame["dd"].median(), "Exp %": frame["exposure"].mean(), "Trades": frame["trades"].mean()})


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = Rulebook(data, frames, costs)
    signals, ratio, low = {}, {}, {}
    for symbol, frame in frames.items():
        table = indicators(frame)
        seen = np.cumsum(frame["Close"].notna().to_numpy())
        signals[symbol] = (table["breakout"].fillna(False) & table["volume"].fillna(False) & table["adx_trend"].fillna(False)).to_numpy(dtype=bool) & (seen >= 120)
        ratio[symbol] = table["VolRatio"].fillna(0).to_numpy(dtype=float)
        low[symbol] = frame["Low"].to_numpy(dtype=float)

    rows = []
    for ws in range(121, len(index) - mc.DAYS + 1):
        plan = book.decide(ws - 1)
        for style in ("A", "B"):
            star, _ = run(market, signals, ratio, low, ws, mc.DAYS, plan, style)
            basket, _ = run(market, signals, ratio, low, ws, mc.DAYS, plan, style, use_bets=False, core_override=plan["liquid"])
            rows.append({**star, "Version": f"Star {style}", "Mode": plan["mode"], "Start": data.dates[ws]})
            rows.append({**basket, "Version": f"Basket {style}", "Mode": plan["mode"], "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "star_portfolio_contests.csv", index=False)
    order = ["Star A", "Basket A", "Star B", "Basket B"]
    views = {"ALL CONTESTS": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT],
             "RECESSION STARTS": table[table["Mode"] == "Recession"], "NORMAL STARTS": table[table["Mode"] == "Normal"],
             "ABUNDANCE STARTS": table[table["Mode"] == "Abundance"]}
    for title, part in views.items():
        print(f"\n{title}")
        print(part.groupby("Version").apply(stats, include_groups=False).reindex(order).round(2).to_string())
    print("\nRECESSION BY CASE (Star only)")
    part = views["RECESSION STARTS"]
    print(part[part["Version"].str.startswith("Star")].groupby(["Version", "case"]).apply(stats, include_groups=False).round(2).to_string())

    print("\nGATES")
    for style, floor in (("A", 90), ("B", 50)):
        star, basket = f"Star {style}", f"Basket {style}"
        def view(name, version):
            return views[name][views[name]["Version"] == version]
        checks = {}
        for name in ("BEFORE OCT 2025", "FROM OCT 2025", "RECESSION STARTS"):
            value = view(name, star)["qualifies"].mean() * 100
            checks[f"Qualifies >= {floor}%: {name} ({value:.1f}%)"] = value >= floor
        for name in ("BEFORE OCT 2025", "FROM OCT 2025"):
            a, b = view(name, star)["ret"].median(), view(name, basket)["ret"].median()
            checks[f"Median >= basket: {name} ({a:.2f} vs {b:.2f})"] = a >= b
        value = view("ALL CONTESTS", star)["beat"].mean() * 100
        checks[f"Beats SET50 >= 50% ({value:.1f}%)"] = value >= 50
        print(star)
        for label, passed in checks.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {label}")
        print("  RESULT:", "PASS" if all(checks.values()) else "FAIL")

    print("\nPLAN FROM THE 6 NOV CLOSE")
    now = book.decide(len(index) - 1)
    print(now["mode"], f"core {now['size'] * 100:.0f}%, {now['size'] * 10:.1f}% each:", " ".join(now["core"]))
    print("Star A harvest stocks:", " ".join(sorted(now["sleeve"])))
    start = data.dates.index("2026-09-09")
    days = len([d for d in data.dates if "2026-09-09" <= d <= "2026-09-30"])
    plan = book.decide(start - 1)
    print("\nPLAN FOR THE TRADESIM MONTH, chosen at", data.dates[start - 1], plan["mode"], plan["size"])
    print("Core:", plan["core"], "Harvest:", sorted(plan["sleeve"]))
    for style in ("A", "B"):
        result, log = run(market, signals, ratio, low, start, days, plan, style)
        print(style, {k: round(float(v), 2) if isinstance(v, (float, np.floating)) else v for k, v in result.items()})
        print("  bets:", log)


if __name__ == "__main__":
    main()
