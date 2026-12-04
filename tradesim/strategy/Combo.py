"""PRACTICE ONLY, never submit. Plan D and fast trading in one bot.

Same picks and money as Randomly_protocol (low beta 5 at 80%, oil cap 1, 16 lots). Each core stock is either:
- fast: the oldest lot is sold at FAST_GOAL (default +0.5%) gross and bought back the same day (Most Active / Precision), or
- slow: plan D's Harvest, +2%, no buy-back on the day of a sale, at most 20 slow trades (Best Alpha).
FAST_STOCKS = how many core stocks are fast (those with the cheapest tick relative to price).
FAST_CAP = after this many fast trades every stock turns slow, so the cost of fast trading stops once the
trade count is high enough. Counters live in memory (practice only).
"""
import math

from strategy.Randomly_protocol import FEE, build_plan, start_for, tick_size
from strategy.Strategies_template import Strategy_template


class Combo(Strategy_template):
    FAST_STOCKS, FAST_CAP, FAST_GOAL = 5, 10_000, 1.005
    plans = {}

    def __init__(self, handler):
        super().__init__("research", type(self).__name__, handler, timeframe="10s")
        self.last_bar = None
        self.sold_on = None
        self.slow_trips = 0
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
            if plan:
                cost = {s: tick_size(p, start) / p for s, p in
                        ((s, self.handler.get_historical_data(s, 5)[-1]["Close"]) for s in plan["targets"])}
                plan["fast"] = set(sorted(plan["targets"], key=lambda s: (cost[s], s))[:self.FAST_STOCKS])
            plans[start] = plan
        plan = plans[start]
        if not plan or symbol not in plan["targets"]:
            return
        price, target = bar["Close"], plan["targets"][symbol]
        held = self.handler.get_total_stock_volume_by_symbol(symbol)
        buy = lambda: self.handler.create_order_at_market(size, "Buy", symbol) if (size := min(
            target - held, math.ceil(target / 1600) * 100, int(self.handler.get_cash_balance() / (price * 1.02)) // 100 * 100)) > 0 else None

        if symbol in plan["fast"] and self.fast_trips < self.FAST_CAP:
            if held > 0 and self.sell_oldest(symbol, date, price, held, self.FAST_GOAL):
                self.fast_trips += 1
            elif held < target:
                buy()
            return
        if held < target and self.sold_on != date:
            buy()
        elif self.sold_on != date and self.slow_trips < 20 and self.sell_oldest(symbol, date, price, held, 1.02):
            self.slow_trips += 1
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
