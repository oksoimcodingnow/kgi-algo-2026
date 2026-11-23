"""Staircase weights combined with our earlier findings: which setup is best for a Recession start?

Rules fixed BEFORE looking at results:
- Contests: all 20-day windows that started with a Recession label. Finalists also run on all contests.
- Lists of 10 (at most 3 BANK + FIN unless fixed, chosen with past data only):
    Low beta, no PTT/OR = lowest 120-day beta without PTT or OR.
    Least-linked = lowest 120-day correlation to SET50.
    Protocol's list = PTTEP BH TISCO TU HMPRO OSP BJC MINT BDMS ADVANC, ranked by beta. It was chosen with today's knowledge,
    so it is reported but cannot be a winner.
- Shapes: Equal. Stair = biggest in the lowest-risk stock, in steps of 10:9:...:1. Buy in 4 steps = equal, bought on days 1, 6, 11, 16.
- Size: 50% or 55% in the list, or 50% in the list plus 30% equally across the other liquid stocks (80%).
- Exit: Sell all = sell everything at the last close. Harvest = R2.1 style: 8 cheapest list stocks in 4 lots, sell the oldest lot at
  +1%, rebuy next open, at most 20 harvests, keep the rest open. Harvest needs KGI's answer to question 9.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 tick table, which is what the contest uses. Whole 100-share lots.
- Winner if KGI allows Harvest: qualifies in at least 90% of Recession contests, then the best median return.
- Winner if KGI says no: among Sell all setups, most qualifying contests, then the best median return.
- 54 setups on few Recession episodes means the winner is partly luck, so treat it as a candidate.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\staircase_grid.py
"""
import math
import os
from collections import deque

import numpy as np
import pandas as pd

import monte_carlo as mc
from combo_test import Pickers
from hedge_divergence import correlations
from year_test import Data, max_dd

INITIAL = 10_000_000
FEE = 0.00157 * 1.07
NEW_TICKS = ((2, 0.01), (10, 0.02), (25, 0.05), (50, 0.10), (100, 0.25), (200, 0.50), (400, 1.00))
PROTOCOL_LIST = ["PTTEP", "BH", "TISCO", "TU", "HMPRO", "OSP", "BJC", "MINT", "BDMS", "ADVANC"]
LISTS = ("Low beta, no PTT/OR", "Least-linked", "Protocol's list")
SHAPES = ("Equal", "Stair", "Buy in 4 steps")
SIZES = ("50%", "55%", "50% + 30% broad")
EXITS = ("Sell all", "Harvest")
SPLIT = "2025-10-01"


def tick(price):
    for limit, size in NEW_TICKS:
        if price < limit:
            return size
    return 2.0


class Market:
    def __init__(self, frames, index):
        self.names = list(frames)
        self.where = {s: i for i, s in enumerate(self.names)}
        self.open = np.column_stack([frames[s]["Open"].to_numpy(dtype=float) for s in self.names])
        self.high = np.column_stack([frames[s]["High"].to_numpy(dtype=float) for s in self.names])
        closes = pd.DataFrame({s: frames[s]["Close"] for s in self.names})
        self.close = closes.ffill().fillna(0.0).to_numpy(dtype=float)  # 0 = not listed yet, and never held
        self.index = index
        self.frames = frames


def weights_for(shape, size, count):
    core = 0.55 if size == "55%" else 0.50
    if shape == "Stair":
        steps = np.arange(count, 0, -1, dtype=float)
    else:
        steps = np.ones(count)
    return core * steps / steps.sum()


def run(market, ws, core, broad, shape, size, exit_style):
    where = market.where
    weights = weights_for(shape, size, len(core))
    schedule = (0, 5, 10, 15) if shape == "Buy in 4 steps" else (0,)
    plans = {day: [] for day in range(mc.DAYS)}
    for symbol, weight in zip(core, weights):
        for day in schedule:
            plans[day].append((symbol, weight * INITIAL / len(schedule)))
    if size == "50% + 30% broad" and broad:
        for symbol in broad:
            plans[0].append((symbol, 0.30 * INITIAL / len(broad)))
    harvesting = exit_style == "Harvest"
    ranked = sorted(core, key=lambda s: tick(market.close[ws - 1, where[s]]) / market.close[ws - 1, where[s]])
    sleeve = set(ranked[:8]) if harvesting else set()

    cash = float(INITIAL)
    quantity = np.zeros(len(market.names))
    lots = {}
    pending, profits, navs, exposures = {}, [], [INITIAL], []

    def buy(symbol, budget, price, split=1):
        nonlocal cash
        fill = price + tick(price)
        unit = fill * (1 + FEE)
        blocks = int(min(budget, cash) / (100 * unit) + 1e-9)
        if blocks <= 0:
            return 0
        parts = min(split, blocks)
        for lot in range(parts):
            shares = 100 * (blocks // parts + (lot < blocks % parts))
            lots.setdefault(symbol, deque()).append((shares, fill, unit))
        total = blocks * 100
        cash -= total * unit
        quantity[where[symbol]] += total
        return total

    closes = market.close[ws : ws + mc.DAYS]
    for day in range(mc.DAYS):
        t = ws + day
        for symbol, budget in plans[day]:
            price = market.open[t, where[symbol]]
            if np.isfinite(price) and price > 0:
                split = 4 if symbol in sleeve and len(schedule) == 1 else 1
                buy(symbol, budget, price, split)
        for symbol in sorted(pending):
            price = market.open[t, where[symbol]]
            if np.isfinite(price) and price > 0:
                wanted = pending.pop(symbol)
                unit = (price + tick(price)) * (1 + FEE)
                buy(symbol, min(wanted * unit, cash), price)
        if harvesting and len(profits) < 20:
            for symbol in sorted(sleeve):
                if len(profits) >= 20 or symbol in pending or not lots.get(symbol):
                    continue
                price, high = market.open[t, where[symbol]], market.high[t, where[symbol]]
                if not np.isfinite(price) or not np.isfinite(high):
                    continue
                shares, fill, unit = lots[symbol][0]
                raw = fill * 1.01
                step = tick(raw)
                limit = math.ceil(raw / step - 1e-9) * step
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
                pending[symbol] = shares
                profits.append(shares * (net - unit))
        if not harvesting and day == mc.DAYS - 1:
            for symbol, queue in lots.items():
                close = closes[day, where[symbol]]
                net = (close - tick(close)) * (1 - FEE)
                for shares, _, unit in queue:
                    cash += shares * net
                    profits.append(shares * (net - unit))
                queue.clear()
            quantity[:] = 0
        equity = float(quantity @ closes[day])
        navs.append(cash + equity)
        exposures.append(equity / navs[-1])

    bench = market.index.iloc[ws : ws + mc.DAYS]
    path = bench["Close"].to_numpy(dtype=float)  # KGI measures SET50 from the first day's close
    ret = 100 * (navs[-1] / INITIAL - 1)
    bench_ret = 100 * (path[-1] / path[0] - 1)
    drawdown, bench_dd = 100 * max_dd(np.array(navs)), 100 * max_dd(path)
    exposure = 100 * float(np.mean(exposures))
    payoff = float(np.mean(profits)) if profits else 0.0
    qualifies = drawdown < 1.5 * bench_dd and exposure >= 50 and len(profits) >= 5 and payoff > 0
    return {"ret": ret, "set50": bench_ret, "dd": drawdown, "exposure": exposure, "trades": len(profits), "payoff": payoff,
            "exposure_ok": exposure >= 50, "payoff_ok": payoff > 0, "qualifies": qualifies, "beat": ret > bench_ret,
            "alpha": qualifies and ret >= 0 and ret >= bench_ret,
            "case": "Bull" if bench_ret > 3 else "Bear" if bench_ret < -3 else "Base"}


class Selector:
    def __init__(self, data, picker, frames, costs):
        self.data, self.picker, self.frames, self.costs = data, picker, frames, costs
        self.cache = {}

    def liquid(self, pos):
        key = ("liquid", pos)
        if key not in self.cache:
            self.cache[key] = mc.choose(self.frames, pos, pd.Timestamp(self.data.dates[pos]).date(), self.costs)[0]
        return self.cache[key]

    def core(self, label, pos):
        key = (label, pos)
        if key not in self.cache:
            liquid = set(self.liquid(pos))
            betas = self.picker.betas(pos)
            if label == "Protocol's list":
                chosen = sorted(PROTOCOL_LIST, key=lambda s: betas.get(s, 9))
            elif label == "Least-linked":
                order = [s for s in correlations(self.data, pos, self.picker).index if s in liquid]
                chosen = self.picker.capped(order)
            else:
                order = [s for s in betas.index if s in liquid and s not in {"PTT", "OR"}]
                chosen = self.picker.capped(order)
            self.cache[key] = chosen
        return self.cache[key]


def stats(rows):
    frame = pd.DataFrame(rows)
    return {"N": len(frame), "At 0+": int((frame["ret"] >= 0).sum()), "Beat": int(frame["beat"].sum()),
            "Qualifies": int(frame["qualifies"].sum()), "Qualify %": frame["qualifies"].mean() * 100, "Alpha": int(frame["alpha"].sum()),
            "Median %": frame["ret"].median(), "Worst 5%": frame["ret"].quantile(.05), "Worst": frame["ret"].min(),
            "Med DD": frame["dd"].median(), "Exp %": frame["exposure"].mean(), "Trades": frame["trades"].mean()}


def play(market, selector, starts, label, shape, size, exit_style):
    rows = []
    for ws in starts:
        core = selector.core(label, ws - 1)
        broad = [s for s in selector.liquid(ws - 1) if s not in core]
        rows.append({**run(market, ws, core, broad, shape, size, exit_style), "start": selector.data.dates[ws]})
    return rows


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    frames, index = mc.load()
    data = Data()
    picker = Pickers(data)
    selector = Selector(data, picker, frames, costs)
    market = Market(frames, index)
    every = list(range(121, len(index) - mc.DAYS + 1))
    recession = [s for s in every if data.regime(s - 1) == "Recession"]

    results = []
    for label in LISTS:
        for shape in SHAPES:
            for size in SIZES:
                for exit_style in EXITS:
                    rows = play(market, selector, recession, label, shape, size, exit_style)
                    results.append({"List": label, "Shape": shape, "Size": size, "Exit": exit_style, **stats(rows)})
    table = pd.DataFrame(results)
    table.round(3).to_csv(mc.ROOT / "research" / "staircase_grid_results.csv", index=False)
    columns = ["List", "Shape", "Size", "Exit", "At 0+", "Beat", "Qualifies", "Alpha", "Median %", "Worst 5%", "Worst", "Med DD", "Exp %", "Trades"]
    print(f"{len(table)} setups on {len(recession)} Recession contests")
    print("\nTOP 12 BY MEDIAN AMONG 90%+ QUALIFIERS")
    print(table[table["Qualify %"] >= 90].sort_values("Median %", ascending=False).head(12)[columns].round(2).to_string(index=False))
    print("\nTOP 8 SELL-ALL BY QUALIFYING COUNT")
    print(table[table["Exit"] == "Sell all"].sort_values(["Qualifies", "Median %"], ascending=False).head(8)[columns].round(2).to_string(index=False))
    print("\nAVERAGE EFFECT OF EACH CHOICE")
    for column in ("List", "Shape", "Size", "Exit"):
        print(table.groupby(column)[["Median %", "Worst 5%", "At 0+", "Qualifies", "Alpha"]].mean().round(2).to_string())
    print("\nPROTOCOL'S LIST, best rows (hindsight)")
    print(table[table["List"] == "Protocol's list"].sort_values("Median %", ascending=False).head(4)[columns].round(2).to_string(index=False))

    fair = table[table["List"] != "Protocol's list"]
    harvest_pool = fair[fair["Qualify %"] >= 90].sort_values("Median %", ascending=False)
    honest_pool = fair[fair["Exit"] == "Sell all"].sort_values(["Qualifies", "Median %"], ascending=False)
    finalists = {}
    if not harvest_pool.empty:
        finalists["If KGI allows Harvest"] = harvest_pool.iloc[0]
    finalists["If KGI says no"] = honest_pool.iloc[0]
    for title, row in finalists.items():
        print(f"\nWINNER, {title}: {row['List']} | {row['Shape']} | {row['Size']} | {row['Exit']}")
        rows = pd.DataFrame(play(market, selector, every, row["List"], row["Shape"], row["Size"], row["Exit"]))
        in_recession = rows[rows["start"].isin([data.dates[s] for s in recession])]
        groups = {"Recession": in_recession, **{f"Recession {c}": in_recession[in_recession["case"] == c] for c in ("Bear", "Base", "Bull")},
                  "All contests": rows, "All, before Oct 2025": rows[rows["start"] < SPLIT], "All, from Oct 2025": rows[rows["start"] >= SPLIT]}
        print(pd.DataFrame({k: stats(v.to_dict("records")) for k, v in groups.items() if len(v)}).T.round(2).to_string())
        latest = selector.core(row["List"], len(index) - 1)
        weights = weights_for(row["Shape"], row["Size"], len(latest))
        print("From the 6 Nov close:", {s: round(w * 100, 2) for s, w in zip(latest, weights)})


if __name__ == "__main__":
    main()
