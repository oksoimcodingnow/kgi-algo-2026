"""Do other settings beat Low beta 5 at 80% (Harvest +1%, 4 lots, cap 20)? Research only.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Same data, costs, qualification and Harvest logic as star_portfolio.run (checked: the base setting matches it).
- Base: 5 lowest 120-day beta stocks at 80%, sector caps (2 each, 3 FIN), Harvest +1% gross, 4 lots, at most 20.
- Family H, Harvest: goal 0.5 / 1 / 1.5 / 2 / 3 % x lots 2 / 4 / 8 (cap 20), plus cap 10 and cap 40, plus no Harvest.
- Family P, picks: 5, 6 or 7 stocks x 70 / 80 / 85 % of the money (fewer than 5 breaks KGI's 5-securities rule).
- Family S, sector caps: normal, at most 1 per sector, no caps.
- Samples: every start 10-24 December 2010-2025, and every 5th start in all months 2010-2025.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first (many settings are tried, so one must beat the base everywhere, not on average):
A setting is BETTER only if, in each of the 4 cells (December / all months x 2010-2017 / 2018-2025),
its prize rate is at least 1 point above the base, and its qualify rate overall is no more than 3 points below the base
in both samples. In Family H a better goal must also have both neighbouring goals (same lots) at or above the base
overall, so a lone lucky number does not count.

From D:\\Medal\\kgi-algo-2026\\research:
    ..\\tradesim\\.venv\\Scripts\\python.exe param_check.py <folder used by december_backtest.py>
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
from risk_up import ranked
from staircase_grid import Market
from star_portfolio import FEE, INITIAL, max_dd, tick
from two_mode import make_plan, plans
from year_test import Data

BASE = "H goal 1.0% lots 4 cap 20"
GOALS = (0.5, 1.0, 1.5, 2.0, 3.0)


def run(market, ws, steps, plan, goal=1.0, split=4, cap=20):
    where, core, sleeve = market.where, plan["core"], plan["sleeve"] if cap > 0 else set()
    cash, lots, rebuy, profits, navs, exposures = float(INITIAL), {}, {}, [], [float(INITIAL)], []
    quantity = np.zeros(len(market.names))
    budget = plan["size"] * INITIAL / max(len(core), 1)
    path = market.index["Close"].to_numpy(dtype=float)[ws: ws + steps]
    harvests, up = 0, 1 + goal / 100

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
            price, high = market.open[t, where[symbol]], market.high[t, where[symbol]]
            if not np.isfinite(price) or not np.isfinite(high):
                continue
            shares, fill, unit = lots[symbol][0]
            step = tick(fill * up)
            limit = math.ceil(fill * up / step - 1e-9) * step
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
        equity = float(quantity @ market.close[t])
        navs.append(cash + equity)
        exposures.append(equity / navs[-1])

    ret, bench_ret = 100 * (navs[-1] / INITIAL - 1), 100 * (path[-1] / path[0] - 1)
    drawdown, bench_dd = 100 * max_dd(np.array(navs)), 100 * max_dd(path)
    exposure = 100 * float(np.mean(exposures))
    payoff = float(np.mean(profits)) if profits else 0.0
    qualifies = drawdown < 1.5 * bench_dd and exposure >= 50 and len(profits) >= 5 and payoff > 0
    return {"ret": ret, "set50": bench_ret, "dd": drawdown, "trades": len(profits), "qualifies": qualifies}


def capped(book, order, count, rule):
    if rule == "normal":
        return book.capped(order, count)
    picks, used = [], set()
    for symbol in order:
        if rule == "1 per sector" and book.group(symbol) in used:
            continue
        picks.append(symbol)
        used.add(book.group(symbol))
        if len(picks) == count:
            break
    return picks


def main():
    if sys.argv[1] == "--report":
        return report(pd.read_csv(mc.ROOT / "research" / "param_check_contests.csv"))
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
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]

    harvest = {f"H goal {g:.1f}% lots {n} cap 20": dict(goal=g, split=n, cap=20) for g in GOALS for n in (2, 4, 8)}
    harvest.update({"H goal 1.0% lots 4 cap 10": dict(cap=10), "H goal 1.0% lots 4 cap 40": dict(cap=40), "H no Harvest": dict(cap=0)})

    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos, mode = ws - 1, plans(book, ws - 1)[0]
            order = ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()})
            base = make_plan(book, pos, book.capped(order, 5), 0.80, mode)
            check, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, base, "A", use_bets=False)
            tests = {name: (base, kw) for name, kw in harvest.items()}
            for count in (5, 6, 7):
                for size in (0.70, 0.80, 0.85):
                    tests[f"P {count} at {size:.0%}"] = (make_plan(book, pos, book.capped(order, count), size, mode), {})
            for rule in ("1 per sector", "no caps"):
                tests[f"S {rule}"] = (make_plan(book, pos, capped(book, order, 5, rule), 0.80, mode), {})
            for name, (plan, kw) in tests.items():
                result = run(market, ws, mc.DAYS, plan, **kw)
                if name == BASE:
                    assert abs(result["ret"] - check["ret"]) < 1e-6, (data.dates[ws], result["ret"], check["ret"])
                rows.append({**result, "Sample": sample, "Version": name, "Start": data.dates[ws],
                             "Half": "2010-2017" if data.dates[ws][:4] <= "2017" else "2018-2025"})
    table = pd.DataFrame(rows)
    table["prize"] = table["qualifies"] & (table["ret"] >= 0) & (table["ret"] - table["set50"] >= 2)
    table.round(4).to_csv(mc.ROOT / "research" / "param_check_contests.csv", index=False)
    report(table)


def report(table):
    cells = table.groupby(["Version", "Sample", "Half"], sort=False)["prize"].mean().mul(100).unstack(["Sample", "Half"])
    overall = table.groupby(["Version", "Sample"], sort=False).agg(Q=("qualifies", lambda q: q.mean() * 100),
                                                                   P=("prize", lambda p: p.mean() * 100),
                                                                   Trades=("trades", "mean")).unstack("Sample")
    report = pd.concat([overall, cells.add_prefix("Prize ")], axis=1)
    print(report.round(1).to_string())

    margin = cells.sub(cells.loc[BASE], axis=1)
    qdrop = overall["Q"].loc[BASE] - overall["Q"]
    better = []
    for name in cells.index:
        if name == BASE or not ((margin.loc[name] >= 1).all() and (qdrop.loc[name] <= 3).all()):
            continue
        if name.startswith("H goal") and "cap 20" in name:
            g, n = float(name.split()[2][:-1]), name.split()[4]
            i = GOALS.index(g)
            for j in (i - 1, i + 1):
                if 0 <= j < len(GOALS):
                    other = f"H goal {GOALS[j]:.1f}% lots {n} cap 20"
                    if (overall.loc[other, "P"] < overall.loc[BASE, "P"]).any():
                        break
            else:
                better.append(name)
            continue
        better.append(name)
    print("\nGATE:", f"BETTER than base: {better}" if better else "nothing beats the base everywhere; keep 5 at 80%, +1%, 4 lots, cap 20")


if __name__ == "__main__":
    main()
