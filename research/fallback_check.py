r"""Fallback goal: if Harvest has fewer than 5 round trips late in the contest, lower the goal. Research only.

Why (Protocol, 2 Dec): worry that we close too few trades. On past prices, 16 lots at +2% ends with fewer than 5
round trips in 3.2% of December starts and 8.7% of all-month starts (fails KGI's 5-round-trip rule).
TradeSim sells first-in first-out (tradeSim/Portfolio.py), so a sale always closes the OLDEST lot. Buying extra cheap
lots and selling those first is impossible; the only fallback is a lower goal on the oldest lot.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Same logic as param_check.run (checked: with no fallback it matches exactly), same data, costs, qualification.
- Base: submitted plan, 5 lowest 120-day beta at 80%, 16 lots, goal +2%, cap 20.
- Fallback: from contest day D (0 = first day, 20 days in all), if fewer than 5 round trips so far, the goal for every
  later sale becomes G. D = 8 / 12 / 15, G = +1.0% / +0.5%. Still sold only above cost after fees.
- Samples: every start 10-24 December 2010-2025, every 5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first: a fallback is GOOD only if, in both samples, it qualifies at least 1 point more often than the base,
its qualify rate is not lower than the base in any of the 4 cells (December / all months x 2010-2017 / 2018-2025),
and its prize rate is at most 0.5 points below the base in each sample. If several are GOOD, take the highest
all-months qualify rate; it must also have a GOOD neighbour (next D up or down, same G).

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe fallback_check.py <folder used by december_backtest.py>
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

DAYS_FB, GOALS_FB = (8, 12, 15), (1.0, 0.5)
BASE = "Base: 16 lots +2%"
name = lambda d, g: f"Fallback day {d} to +{g:.1f}%"


def run(market, ws, steps, plan, goal=2.0, split=16, cap=20, fb_day=None, fb_goal=None):
    where, core, sleeve = market.where, plan["core"], plan["sleeve"]
    cash, lots, rebuy, profits, navs, exposures = float(INITIAL), {}, {}, [], [float(INITIAL)], []
    quantity = np.zeros(len(market.names))
    budget = plan["size"] * INITIAL / max(len(core), 1)
    path = market.index["Close"].to_numpy(dtype=float)[ws: ws + steps]
    harvests, fell_back = 0, False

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
        if fb_day is not None and day == fb_day and harvests < 5:
            fell_back = True
        up = 1 + (fb_goal if fell_back else goal) / 100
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
    return {"ret": ret, "set50": bench_ret, "dd": drawdown, "trades": len(profits), "qualifies": qualifies,
            "fell_back": fell_back}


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
    versions = {BASE: {}, **{name(d, g): dict(fb_day=d, fb_goal=g) for g in GOALS_FB for d in DAYS_FB}}
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos, mode = ws - 1, plans(book, ws - 1)[0]
            core = book.capped(ranked(book, pos, {s: -b for s, b in book.beta(pos, 120).items()}), 5)
            plan = make_plan(book, pos, core, 0.80, mode)
            for version, kw in versions.items():
                result = run(market, ws, mc.DAYS, plan, **kw)
                if version == BASE:
                    check = base_run(market, ws, mc.DAYS, plan, goal=2.0, split=16, cap=20)
                    assert abs(result["ret"] - check["ret"]) < 1e-6, (data.dates[ws], result["ret"], check["ret"])
                rows.append({**result, "Sample": sample, "Version": version, "Start": data.dates[ws],
                             "Half": "2010-2017" if data.dates[ws][:4] <= "2017" else "2018-2025"})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t["few"] = t["trades"] < 5
    t.round(4).to_csv(mc.ROOT / "research" / "fallback_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    overall = t.groupby(["Version", "Sample"], sort=False).agg(Q=("qualifies", pct), P=("prize", pct), Few=("few", pct),
                                                               FellBack=("fell_back", pct)).unstack("Sample")
    qcells = t.groupby(["Version", "Sample", "Half"], sort=False)["qualifies"].agg(pct).unstack(["Sample", "Half"])
    print(pd.concat([overall, qcells.add_prefix("Qualify ")], axis=1).round(1).to_string())

    qgain = overall["Q"].sub(overall["Q"].loc[BASE], axis=1)
    pdrop = overall["P"].loc[BASE] - overall["P"]
    cellgap = qcells.sub(qcells.loc[BASE], axis=1)
    good = [v for v in versions if v != BASE and (qgain.loc[v] >= 1).all() and (cellgap.loc[v] >= 0).all()
            and (pdrop.loc[v] <= 0.5).all()]
    chosen = None
    for v in sorted(good, key=lambda v: -overall.loc[v, ("Q", "All months")]):
        d, g = int(v.split()[2]), float(v.split("+")[1][:-1])
        i = DAYS_FB.index(d)
        if any(name(DAYS_FB[j], g) in good for j in (i - 1, i + 1) if 0 <= j < len(DAYS_FB)):
            chosen = v
            break
    print("\nGOOD:", good or "none")
    print("GATE:", f"CHOSEN {chosen}" if chosen else "no fallback passes; keep 16 lots +2% with no fallback")


if __name__ == "__main__":
    main()
