"""PRACTICE ONLY, not a submission. Buy 10 liquid stocks once, hold, sell on the last practice day.

Any real strategy has to beat this after costs. Remove this file from strategy/ in KGI's official repo,
because that repo accepts exactly one strategy file.
"""
from strategy.Strategies_template import Strategy_template

BASKET = {"DELTA", "PTT", "BBL", "ADVANC", "PTTGC", "BCP", "CPALL", "BDMS", "IVL", "BH"}
ENTRY_DATE = "2026-09-09"
EXIT_DATE = "2026-09-30"
POSITION_BAHT = 950_000  # 95% of 10M across 10 stocks


class Baseline_hold(Strategy_template):
    def __init__(self, handler):
        super().__init__("research", "Baseline_hold", handler, timeframe="10s")
        self.last_bar = None

    def on_data(self, bar):
        symbol = bar["ShareCode"]
        if symbol not in BASKET or bar["Timestamp"] == self.last_bar:
            return
        self.last_bar = bar["Timestamp"]  # act at most once per 10-second bar

        date, clock = bar["Timestamp"][:10], bar["Timestamp"][11:19]
        held = self.handler.get_total_stock_volume_by_symbol(symbol)

        if date == ENTRY_DATE and "10:05:00" <= clock < "16:20:00":
            target = int(POSITION_BAHT / bar["Close"]) // 100 * 100
            if target > held:
                self.handler.create_order_at_market(target - held, "Buy", symbol)
        elif date == EXIT_DATE and "14:35:00" <= clock < "16:25:00" and held > 0:
            self.handler.create_order_at_market(held, "Sell", symbol)
