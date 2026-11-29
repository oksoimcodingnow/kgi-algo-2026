"""Can a drawdown brake stop Low beta 5 at 80% from failing to qualify? Research only.

Low beta fails to qualify mostly on the drawdown rule (our max DD must stay below 1.5 x SET50's max DD).

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Same data, costs, Harvest (+1%, buy back next day, at most 20) and qualification as star_portfolio.run.
- Brake trigger, checked at each close: our drawdown so far is at least 70% of 1.5 x SET50's drawdown so far,
  and at least 1%. It fires once and acts at the next open.
- Versions: no brake; "Stop buy-backs" (Harvest sales are no longer bought back); "Cut to 55%" (sell part of every
  holding, oldest lots first, so stocks are about 55% of the money; each sale counts as a closed trade).
- Samples: every start 10-24 December 2010-2025, and every 5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first. A brake passes only if, in BOTH samples, it qualifies at least 5 points more often than no brake
and its prize rate is no more than 2 points lower.

From D:\\Medal\\kgi-algo-2026\\research:
    ..\\tradesim\\.venv\\Scripts\\python.exe brake_check.py <folder used by december_backtest.py>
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
from star_portfolio import FEE, INITIAL, MAX_HARVESTS, max_dd, tick
from two_mode import make_plan, plans
from year_test import Data


def run(market, ws, steps, plan, brake):
    where, core, sleeve = market.where, plan["core"], plan["sleeve"]
    cash, lots, rebuy, profits, navs, exposures = float(INITIAL), {}, {}, [], [float(INITIAL)], []
    quantity = np.zeros(len(market.names))
    budget = plan["size"] * INITIAL / max(len(core), 1)
    path = market.index["Close"].to_numpy(dtype=float)[ws: ws + steps]
    fired, braking, harvests = False, False, 0

    def buy(symbol, money, price, split=1):
        nonlocal cash
        unit = (price + tick(price)) * (1 + FEE)
        blocks = int(min(money, cash) / (100 * unit) + 1e-9)
        if blocks <= 0:
            return
        parts = min(split, blocks)
        for lot in range(parts):
            lots.setdefault(symbol, deque()).append((100 * (blocks // parts + (lot < blocks % parts)), price + tick(price), unit))
        cash -= blocks * 100 * unit
        quantity[where[symbol]] += blocks * 100

    def sell(symbol, shares, price):
        nonlocal cash
        net = (price - tick(price)) * (1 - FEE)
        while shares > 0 and lots.get(symbol):
            size, fill, unit = lots[symbol][0]
            take = min(size, shares)
            if take == size:
                lots[symbol].popleft()
            else:
                lots[symbol][0] = (size - take, fill, unit)
            cash += take * net
            quantity[where[symbol]] -= take
            profits.append(take * (net - unit))
            shares -= take

    for day in range(steps):
        t = ws + day
        if day == 0:
            for symbol in core:
                price = market.open[t, where[symbol]]
                if np.isfinite(price) and price > 0:
                    buy(symbol, budget, price, 4 if symbol in sleeve else 1)
        if fired and not braking:
            braking = True
            if brake == "Cut to 55%":
                opens = market.open[t]
                equity = sum(quantity[where[s]] * opens[where[s]] for s in lots if np.isfinite(opens[where[s]]))
                nav = cash + equity
                if equity > 0.55 * nav:
                    share = 1 - 0.55 * nav / equity
                    for symbol in sorted(lots):
                        price = opens[where[symbol]]
                        if np.isfinite(price) and price > 0:
                            sell(symbol, int(quantity[where[symbol]] * share) // 100 * 100, price)
        for symbol in sorted(rebuy):
            if braking and brake == "Stop buy-backs":
                del rebuy[symbol]
                continue
            price = market.open[t, where[symbol]]
            if np.isfinite(price) and price > 0:
                wanted = rebuy.pop(symbol)
                buy(symbol, wanted * (price + tick(price)) * (1 + FEE), price)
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
        equity = float(quantity @ close)
        navs.append(cash + equity)
        exposures.append(equity / navs[-1])
        ours, bench = 100 * max_dd(np.array(navs)), 100 * max_dd(path[: day + 1])
        if brake != "No brake" and not fired and ours >= 1 and ours >= 0.7 * 1.5 * bench:
            fired = True

    ret, bench_ret = 100 * (navs[-1] / INITIAL - 1), 100 * (path[-1] / path[0] - 1)
    drawdown, bench_dd = 100 * max_dd(np.array(navs)), 100 * max_dd(path)
    exposure = 100 * float(np.mean(exposures))
    payoff = float(np.mean(profits)) if profits else 0.0
    qualifies = drawdown < 1.5 * bench_dd and exposure >= 50 and len(profits) >= 5 and payoff > 0
    return {"ret": ret, "set50": bench_ret, "dd": drawdown, "exposure": exposure, "trades": len(profits), "fired": fired,
            "dd_ok": drawdown < 1.5 * bench_dd, "payoff_ok": payoff > 0, "exposure_ok": exposure >= 50, "qualifies": qualifies}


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
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]

    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            mode = plans(book, ws - 1)[0]
            score = {s: -b for s, b in book.beta(ws - 1, 120).items()}
            plan = make_plan(book, ws - 1, book.capped(ranked(book, ws - 1, score), 5), 0.80, mode)
            check, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, "A", use_bets=False)
            for brake in ("No brake", "Stop buy-backs", "Cut to 55%"):
                result = run(market, ws, mc.DAYS, plan, brake)
                if brake == "No brake":
                    assert abs(result["ret"] - check["ret"]) < 1e-6, (data.dates[ws], result["ret"], check["ret"])
                rows.append({**result, "Sample": sample, "Version": brake, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table["prize"] = table["qualifies"] & (table["ret"] >= 0) & (table["ret"] - table["set50"] >= 2)
    table.round(4).to_csv(mc.ROOT / "research" / "brake_check_contests.csv", index=False)

    summary = {}
    for sample, part in table.groupby("Sample", sort=False):
        out = part.groupby("Version", sort=False).agg(N=("ret", "size"), Fired=("fired", "mean"), Qualify=("qualifies", "mean"),
                                                      DDok=("dd_ok", "mean"), PayoffOK=("payoff_ok", "mean"), ExposureOK=("exposure_ok", "mean"),
                                                      Prize=("prize", "mean"), Median=("ret", "median"))
        out[["Fired", "Qualify", "DDok", "PayoffOK", "ExposureOK", "Prize"]] *= 100
        summary[sample] = out
        print(f"\n{sample.upper()}\n" + out.round(2).to_string())
    print("\nGATE")
    for brake in ("Stop buy-backs", "Cut to 55%"):
        ok = all(s.loc[brake, "Qualify"] - s.loc["No brake", "Qualify"] >= 5 and s.loc["No brake", "Prize"] - s.loc[brake, "Prize"] <= 2
                 for s in summary.values())
        print(f"  {brake}: {'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
