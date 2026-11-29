r"""Many small signal trades on top of the core: do they add prize chance? Research only.

Protocol's idea (29 Nov): use several strategies at different times, each only looking for a winning trade.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Base: D = Low beta 5 at 80%, Harvest 8 lots, goal +2%, at most 20 Harvest trades (same as param_check.run).
- Sleeve: 4 slots of 4.75% of the starting money each. Candidates are liquid SET50 stocks (same filter as the core)
  that are not in the core. Signals are read at a close; a hit is bought at the next open (one tick worse, plus fees).
  At most one slot per stock. When several stocks fire, take the signal order below, then the symbol in A-Z order.
- Signals, read on day t-1's close:
  Breakout:  close is the highest of the last 21 closes.
  Dip:       close is at least 5% below the close 5 days earlier.
  Strong day: close is at least 3% above the day before.
  Pullback:  close above its 50-day average, and at least 3% below the close 3 days earlier.
- Exit: sold only when up the goal (+2%, also +1% tested), with the same limit-price logic as Harvest, never on the
  entry day. A slot frees up the day after a sale. Trades that never reach the goal are held to the end
  (open, so they count in NAV but not as round trips).
- Versions: base; each signal alone; all four together; all four with +1% goal.
- Samples: every start 10-24 December 2010-2025, every 5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first: a sleeve version is GOOD only if, in BOTH samples, its prize rate is at least 2 points above the
base and it qualifies no more than 5 points less often. If one is GOOD, it goes into the TradeSim candidate next.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe swing_check.py <folder used by december_backtest.py>
"""
import math
import os
import sys
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build
from param_check import run as base_run
from risk_up import ranked
from staircase_grid import Market
from star_portfolio import FEE, INITIAL, max_dd, tick
from two_mode import make_plan, plans
from year_test import Data

SIGNALS = ("Breakout", "Dip", "Strong day", "Pullback")
SLOTS, SLOT = 4, 0.0475


def fires(close, t, j, signal):
    """Signal on the close of day t for column j. close holds 0 before a stock lists."""
    c = close[t, j]
    if t < 51 or c <= 0 or close[t - 50, j] <= 0:
        return False
    if signal == "Breakout":
        return c >= close[t - 20: t + 1, j].max()
    if signal == "Dip":
        return c <= 0.95 * close[t - 5, j]
    if signal == "Strong day":
        return c >= 1.03 * close[t - 1, j]
    return c > close[t - 49: t + 1, j].mean() and c <= 0.97 * close[t - 3, j]


def limit_sell(market, t, j, fill, goal):
    """Net price per share if a lot bought at `fill` reaches +goal on day t, else None (same logic as Harvest)."""
    price, high = market.open[t, j], market.high[t, j]
    if not np.isfinite(price) or not np.isfinite(high):
        return None
    up = 1 + goal / 100
    step = tick(fill * up)
    limit = math.ceil(fill * up / step - 1e-9) * step
    trigger = limit + tick(limit)
    if price < trigger and high < trigger:
        return None
    return (price - tick(price) if price >= trigger else limit) * (1 - FEE)


def run(market, ws, steps, plan, candidates, signals, swing_goal, goal=2.0, split=8, cap=20):
    where, core, sleeve = market.where, plan["core"], plan["sleeve"]
    cash, lots, rebuy, profits, navs, exposures = float(INITIAL), {}, {}, [], [float(INITIAL)], []
    quantity = np.zeros(len(market.names))
    budget = plan["size"] * INITIAL / max(len(core), 1)
    path = market.index["Close"].to_numpy(dtype=float)[ws: ws + steps]
    harvests = 0
    swings, freed, swing_trades = {}, 0, 0  # symbol -> (shares, fill, unit, entry day)

    def buy(symbol, money, price, parts_wanted=1):
        nonlocal cash
        unit = (price + tick(price)) * (1 + FEE)
        blocks = int(min(money, cash) / (100 * unit) + 1e-9)
        if blocks <= 0:
            return
        parts = min(parts_wanted, blocks)
        for lot in range(parts):
            lots.setdefault(symbol, deque()).append((100 * (blocks // parts + (lot < blocks % parts)), price + tick(price), unit))
        cash -= blocks * 100 * unit
        quantity[where[symbol]] += blocks * 100

    for day in range(steps):
        t = ws + day
        if day == 0:
            for symbol in core:
                price = market.open[t, where[symbol]]
                if np.isfinite(price) and price > 0:
                    buy(symbol, budget, price, split if symbol in sleeve else 1)
        for symbol in sorted(rebuy):
            price = market.open[t, where[symbol]]
            if np.isfinite(price) and price > 0:
                wanted = rebuy.pop(symbol)
                buy(symbol, wanted * (price + tick(price)) * (1 + FEE), price)
        for symbol in sorted(sleeve):
            if harvests >= cap or symbol in rebuy or not lots.get(symbol):
                continue
            shares, fill, unit = lots[symbol][0]
            net = limit_sell(market, t, where[symbol], fill, goal)
            if net is None or net <= unit:
                continue
            lots[symbol].popleft()
            cash += shares * net
            quantity[where[symbol]] -= shares
            rebuy[symbol] = shares
            profits.append(shares * (net - unit))
            harvests += 1

        # Sleeve: exits first (never on the entry day), then new entries from yesterday's close.
        if signals:
            for symbol in sorted(swings):
                shares, fill, unit, entered = swings[symbol]
                if entered == day:
                    continue
                net = limit_sell(market, t, where[symbol], fill, swing_goal)
                if net is None or net <= unit:
                    continue
                del swings[symbol]
                cash += shares * net
                quantity[where[symbol]] -= shares
                profits.append(shares * (net - unit))
                swing_trades += 1
                freed += 1
            free = SLOTS - len(swings) - freed
            freed = 0
            for signal in signals:
                for symbol in candidates:
                    if free <= 0:
                        break
                    j = where[symbol]
                    if symbol in swings or not fires(market.close, t - 1, j, signal):
                        continue
                    price = market.open[t, j]
                    if not np.isfinite(price) or price <= 0:
                        continue
                    unit = (price + tick(price)) * (1 + FEE)
                    blocks = int(min(SLOT * INITIAL, cash) / (100 * unit) + 1e-9)
                    if blocks <= 0:
                        continue
                    cash -= blocks * 100 * unit
                    quantity[j] += blocks * 100
                    swings[symbol] = (blocks * 100, price + tick(price), unit, day)
                    free -= 1

        equity = float(quantity @ market.close[t])
        navs.append(cash + equity)
        exposures.append(equity / navs[-1])

    ret, bench_ret = 100 * (navs[-1] / INITIAL - 1), 100 * (path[-1] / path[0] - 1)
    drawdown, bench_dd = 100 * max_dd(np.array(navs)), 100 * max_dd(path)
    exposure = 100 * float(np.mean(exposures))
    payoff = float(np.mean(profits)) if profits else 0.0
    qualifies = drawdown < 1.5 * bench_dd and exposure >= 50 and len(profits) >= 5 and payoff > 0
    return {"ret": ret, "set50": bench_ret, "dd": drawdown, "trades": len(profits), "swing_trades": swing_trades,
            "open_swings": len(swings), "qualifies": qualifies}


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 220)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    versions = {"Base D": ((), 2.0), **{f"+ {s}": ((s,), 2.0) for s in SIGNALS},
                "+ All four": (SIGNALS, 2.0), "+ All four, +1% exits": (SIGNALS, 1.0)}
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos = ws - 1
            mode = plans(book, pos)[0]
            plan = make_plan(book, pos, book.capped(ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()}), 5), 0.80, mode)
            candidates = sorted(s for s in book.universe(pos) if s not in plan["core"])
            for name, (signals, swing_goal) in versions.items():
                result = run(market, ws, mc.DAYS, plan, candidates, signals, swing_goal)
                if name == "Base D":
                    check = base_run(market, ws, mc.DAYS, plan, goal=2.0, split=8)
                    assert abs(result["ret"] - check["ret"]) < 1e-6, (data.dates[ws], result["ret"], check["ret"])
                rows.append({**result, "Sample": sample, "Version": name, "Mode": mode, "Year": data.dates[ws][:4], "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t["beat2"] = t["ret"] - t["set50"] >= 2
    t.round(4).to_csv(mc.ROOT / "research" / "swing_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Sample", "Version"], sort=False).agg(Qualify=("qualifies", pct), Prize=("prize", pct), Beat2=("beat2", pct),
                                                            Median=("ret", "median"), Excess=("ret", lambda r: (r - t.loc[r.index, "set50"]).median()),
                                                            Swings=("swing_trades", "mean"), OpenAtEnd=("open_swings", "mean"))
    print(out.round(2).to_string())
    print("\nPrize % by reading:\n" + t.groupby(["Sample", "Mode", "Version"], sort=False)["prize"].agg(pct).unstack("Mode").round(1).to_string())
    good = [v for v in versions if v != "Base D" and all(
        out.loc[(s, v), "Prize"] - out.loc[(s, "Base D"), "Prize"] >= 2 and out.loc[(s, "Base D"), "Qualify"] - out.loc[(s, v), "Qualify"] <= 5
        for s in ("December", "All months"))]
    print("\nGATE:", f"GOOD: {good}" if good else "no sleeve version adds 2 points of prize chance in both samples")


if __name__ == "__main__":
    main()
