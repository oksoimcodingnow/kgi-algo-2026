"""PRACTICE ONLY, never submit (until KGI confirms fast same-day round trips are allowed).

Plan D (Randomly_protocol: low beta 5 at 80%, oil cap 1, Harvest 16 lots at +2%, at most 20 core trades)
plus a fast sleeve aimed at Most Active Trader and Precision Trader:
- 3 liquid SET50 stocks not in the core and not oil-linked, with the cheapest tick relative to price.
- FAST_MONEY of the capital split equally, each bought in FAST_LOTS lots.
- The oldest fast lot is sold when the price is FAST_GOAL above its cost (gross), and bought back the same day.
  Every fast sale is a winning round trip after fees. No cap on fast trades.
Fast trades live on their own symbols, so first-in first-out selling never touches a core lot.
Counters are kept in memory (practice only; the submission must survive restarts).
"""
import math

from strategy.Randomly_protocol import (CAPITAL, FEE, OIL, RULE_TICK_DATE, SECTORS, SKIP, build_plan, start_for,
                                        tick_size)
from strategy.Strategies_template import Strategy_template


def fast_names(handler, start, core, count=3):
    picks = []
    for symbol in SECTORS:
        if symbol in core or symbol in OIL or symbol in SKIP:
            continue
        bars = [bar for bar in handler.get_historical_data(symbol, 30) if bar["Date"] < start]
        if len(bars) < 20 or bars[-1]["Close"] <= 0:
            continue
        price = bars[-1]["Close"]
        value = sum(bar["Close"] * bar["Volume"] for bar in bars[-20:]) / 20
        if value >= 300_000_000:
            picks.append((tick_size(price, RULE_TICK_DATE) / price, symbol, price))
    return sorted(picks)[:count]


class Active_hybrid(Strategy_template):
    FAST_MONEY, FAST_LOTS, FAST_GOAL = 0.15, 8, 1.005
    CORE_GOAL, CORE_CAP, CORE_SAME_DAY = 1.02, 20, False
    plans = {}

    def __init__(self, handler):
        super().__init__("research", type(self).__name__, handler, timeframe="10s")
        self.last_bar = None
        self.sold_on = None
        self.core_trips = 0
        self.fast_trips = 0

    def on_data(self, bar):
        if bar["Timestamp"] == self.last_bar:
            return
        self.last_bar = bar["Timestamp"]
        symbol, date, clock = bar["ShareCode"], bar["Timestamp"][:10], bar["Timestamp"][11:19]
        if not ("10:05:00" <= clock < "12:25:00" or "14:35:00" <= clock < "16:25:00"):
            return
        start = start_for(date)
        if date < start:
            return
        plans = type(self).plans
        if start not in plans:
            plan = build_plan(self.handler, start)
            if plan and self.FAST_MONEY > 0:
                money = self.FAST_MONEY * CAPITAL / 3
                plan["fast"] = {s: int(money / ((p + tick_size(p, start)) * (1 + FEE))) // 100 * 100
                                for _, s, p in fast_names(self.handler, start, plan["targets"])}
            elif plan:
                plan["fast"] = {}
            plans[start] = plan
        plan = plans[start]
        if not plan:
            return
        price = bar["Close"]
        held = self.handler.get_total_stock_volume_by_symbol(symbol)

        if symbol in plan["fast"]:
            target = plan["fast"][symbol]
            if held > 0 and self.sell_oldest(symbol, date, price, held, self.FAST_GOAL):
                self.fast_trips += 1  # sell first: a sleeve that cannot fill completely must still trade
            elif held < target:
                size = min(target - held, math.ceil(target / (100 * self.FAST_LOTS)) * 100)
                size = min(size, int(self.handler.get_cash_balance() / (price * 1.02)) // 100 * 100)
                if size > 0:
                    self.handler.create_order_at_market(size, "Buy", symbol)
            return

        if symbol not in plan["targets"]:
            return
        target = plan["targets"][symbol]
        rebuy_ok = self.CORE_SAME_DAY or self.sold_on != date
        if held < target and rebuy_ok:
            size = min(target - held, math.ceil(target / 1600) * 100)
            size = min(size, int(self.handler.get_cash_balance() / (price * 1.02)) // 100 * 100)
            if size > 0:
                self.handler.create_order_at_market(size, "Buy", symbol)
        elif rebuy_ok and self.core_trips < self.CORE_CAP and self.sell_oldest(symbol, date, price, held, self.CORE_GOAL):
            self.core_trips += 1
            self.sold_on = date

    def sell_oldest(self, symbol, date, price, held, up):
        lots = [lot for lot in self.handler.get_stock_by_symbol(symbol) if lot.get_actual_vol() > 0]
        if not lots:
            return False
        entry = lots[0].get_buy_price() / (1 + FEE)
        step = tick_size(entry * up, date)
        goal = math.ceil(entry * up / step - 1e-9) * step
        if price - tick_size(price, date) + 1e-9 < goal:
            return False
        self.handler.create_order_at_market(lots[0].get_actual_vol(), "Sell", symbol)
        return self.handler.get_total_stock_volume_by_symbol(symbol) < held
