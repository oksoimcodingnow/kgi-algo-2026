"""Practice only: our 7-stock core plus the September Breakout + Volume + ADX sleeve.

The sleeve dates come from research/our_stocks_test.py. They are fixed for this one practice month, so this file is
a mechanics check and not a live strategy. Do not put it in KGI's official repo.
"""
from strategy.Strategies_template import Strategy_template

CORE_BAHT = {"OSP": 1_200_000, "OR": 1_000_000, "TISCO": 1_100_000, "TU": 1_000_000,
             "BDMS": 700_000, "THAI": 300_000, "DELTA": 200_000}
SLEEVE = {  # symbol: (buy date, sell date or None, shares)
    "TOP": ("2026-09-10", "2026-09-15", 4_400),
    "PTTGC": ("2026-09-10", "2026-09-24", 5_900),
    "IVL": ("2026-09-10", "2026-09-24", 10_200),
    "BJC": ("2026-09-17", None, 16_500),
    "PTT": ("2026-09-25", None, 6_900),
}
START = "2026-09-09"


class Our_core_sleeve(Strategy_template):
    targets = {}  # shared because a new instance is built each day

    def __init__(self, handler):
        super().__init__("research", "Our_core_sleeve", handler, timeframe="10s")
        self.last_bar = None

    def on_data(self, bar):
        symbol = bar["ShareCode"]
        if (symbol not in CORE_BAHT and symbol not in SLEEVE) or bar["Timestamp"] == self.last_bar:
            return
        self.last_bar = bar["Timestamp"]
        date, clock = bar["Timestamp"][:10], bar["Timestamp"][11:19]
        if date < START or not ("10:05:00" <= clock < "12:25:00" or "14:35:00" <= clock < "16:25:00"):
            return
        held = self.handler.get_total_stock_volume_by_symbol(symbol)
        if symbol in CORE_BAHT:
            target = self.targets.setdefault(symbol, int(CORE_BAHT[symbol] / bar["Close"]) // 100 * 100)
            if held < target:
                self.handler.create_order_at_market(target - held, "Buy", symbol)
            return
        buy_date, sell_date, shares = SLEEVE[symbol]
        if clock < "15:00:00":  # the daily test traded these near the close
            return
        if sell_date and date >= sell_date:
            if held > 0:
                self.handler.create_order_at_market(held, "Sell", symbol)
        elif date >= buy_date and held < shares:
            self.handler.create_order_at_market(shares - held, "Buy", symbol)
