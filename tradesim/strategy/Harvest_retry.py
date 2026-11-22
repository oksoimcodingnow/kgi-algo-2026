"""Practice only: Harvest R2.1's rules, with one change: unfilled buys keep retrying.

Hold about 80% across 46 stocks. In 8 sleeve stocks, sell the oldest lot at +1%, at most once per stock per day and
20 lots in total, then buy the shares back the next day. Losing lots are never sold.
This closes only winners, so do NOT submit it unless KGI confirms that is acceptable (ASK_KGI.md question 9).
Do not put this file in KGI's official repo.
"""
import math

from strategy.Strategies_template import Strategy_template

NAMES = set("ADVANC AOT AWC BANPU BBL BCP BDMS BEM BH BJC CCET COM7 CPALL CPF CPN CRC DELTA EGCO GPSC GULF HMPRO IVL "
            "KBANK KKP KTC MINT MTC OR OSP PTT PTTEP PTTGC RATCH SCB SCC SCGP TCAP TFG THAI TIDLOR TISCO TOP TRUE TTB "
            "TU WHA".split())
SLEEVE = {"BH", "BBL", "ADVANC", "TCAP", "PTTEP", "SCB", "DELTA", "TOP"}
BUDGET = 8_000_000 / len(NAMES)
FEE = 0.00157 * 1.07
GAIN = 1.01
MAX_HARVESTS = 20
OLD_TICKS = ((2, 0.01), (5, 0.02), (10, 0.05), (25, 0.10), (100, 0.25), (200, 0.50), (400, 1.00))
NEW_TICKS = ((2, 0.01), (10, 0.02), (25, 0.05), (50, 0.10), (100, 0.25), (200, 0.50), (400, 1.00))


def tick_size(price, date):
    table = NEW_TICKS if date >= "2026-11-16" else OLD_TICKS
    return next((tick for limit, tick in table if price < limit), 2.00)


class Harvest_retry(Strategy_template):
    # A new instance is built each day, so state that must survive overnight is shared on the class.
    targets = {}
    last_sale = {}
    harvested = set()

    def __init__(self, handler):
        super().__init__("research", "Harvest_retry", handler, timeframe="10s")
        self.last_bar = None

    def on_data(self, bar):
        symbol = bar["ShareCode"]
        if symbol not in NAMES or bar["Timestamp"] == self.last_bar:
            return
        self.last_bar = bar["Timestamp"]
        date, clock = bar["Timestamp"][:10], bar["Timestamp"][11:19]
        if not ("10:05:00" <= clock < "12:25:00" or "14:35:00" <= clock < "16:25:00"):
            return
        price = bar["Close"]
        target = self.targets.setdefault(symbol, int(BUDGET / (price * (1 + FEE))) // 100 * 100)
        held = self.handler.get_total_stock_volume_by_symbol(symbol)

        if held < target and self.last_sale.get(symbol) != date:
            self.buy(symbol, target, held, price)
        elif symbol in SLEEVE:
            self.harvest(symbol, date, price)

    def buy(self, symbol, target, held, price):
        size = target - held
        if symbol in SLEEVE:  # keep the sleeve in about 4 lots
            size = min(size, math.ceil(target / 400) * 100)
        affordable = int(self.handler.get_cash_balance() / (price * 1.02)) // 100 * 100
        size = min(size, affordable)
        if size > 0:
            self.handler.create_order_at_market(size, "Buy", symbol)

    def harvest(self, symbol, date, price):
        lots = [lot for lot in self.handler.get_stock_by_symbol(symbol) if lot.get_actual_vol() > 0]
        if not lots:
            return
        oldest = lots[0]
        lot_id = oldest.get_order_opened_at()
        started = lot_id in self.harvested
        if not started and (len(self.harvested) >= MAX_HARVESTS or self.last_sale.get(symbol) == date):
            return
        entry = oldest.get_buy_price() / (1 + FEE)
        tick = tick_size(entry * GAIN, date)
        goal = math.ceil(entry * GAIN / tick - 1e-9) * tick
        if price - tick_size(price, date) + 1e-9 < goal:
            return
        before = self.handler.get_total_stock_volume_by_symbol(symbol)
        self.handler.create_order_at_market(oldest.get_actual_vol(), "Sell", symbol)
        if self.handler.get_total_stock_volume_by_symbol(symbol) < before:
            self.harvested.add(lot_id)
            self.last_sale[symbol] = date
