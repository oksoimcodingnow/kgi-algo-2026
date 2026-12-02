"""Randomly_protocol: Low beta 5 + Harvest for KGI Algo Trading 2026, KM League.

The plan is chosen once, from closes before the start day, and never changes:
- From the liquid SET50 stocks, take the 5 with the lowest beta to SET50 over the last 120 trading days
  (at most 2 per sector, 3 for banks and finance, 1 oil-linked). Put 80% of the money in them, equal weight.
Harvest: each stock is bought in 16 lots. When the oldest lot is up 2% after costs, it is sold and bought back
the next day. At most 20 closed trades. Nothing is sold at the end.

The bot keeps no memory between days. Each day it rebuilds the same plan from the same past closes,
and reads what it already holds from the portfolio.
"""
import math

from strategy.Strategies_template import Strategy_template

CONTEST_START = "2026-12-17"
TRIAL_START = "2026-09-09"  # KGI's trial run uses 9-10 Sep data
CAPITAL = 10_000_000
FEE = 0.00157 * 1.07
OIL = {"PTT", "PTTEP", "OR", "TOP", "BCP", "PTTGC", "IVL"}
SKIP = {"MRDIYT"}
SECTORS = dict(pair.split(":") for pair in (
    "ADVANC:ICT AOT:TRANS AWC:PROP BANPU:ENERG BBL:BANK BCP:ENERG BDMS:HELTH BEM:TRANS BH:HELTH BJC:COMM "
    "CCET:ETRON COM7:COMM CPALL:COMM CPF:FOOD CPN:PROP CRC:COMM DELTA:ETRON EGCO:ENERG GPSC:ENERG GULF:ENERG "
    "HMPRO:COMM IVL:PETRO KBANK:BANK KKP:BANK KTC:FIN LH:PROP MINT:TOURISM MRDIYT:COMM MTC:FIN OR:ENERG "
    "OSP:FOOD PTT:ENERG PTTEP:ENERG PTTGC:PETRO RATCH:ENERG SCB:BANK SCC:CONMAT SCGP:PKG TCAP:BANK TFG:FOOD "
    "THAI:TRANS TIDLOR:FIN TISCO:BANK TOP:ENERG TRUE:ICT TTB:BANK TU:FOOD WHA:PROP").split())
OLD_TICKS = ((2, 0.01), (5, 0.02), (10, 0.05), (25, 0.10), (100, 0.25), (200, 0.50), (400, 1.00))
NEW_TICKS = ((2, 0.01), (10, 0.02), (25, 0.05), (50, 0.10), (100, 0.25), (200, 0.50), (400, 1.00))
RULE_TICK_DATE = "2026-11-16"  # stocks are screened on the contest's tick table, even on trial days


def tick_size(price, date):
    table = NEW_TICKS if date >= "2026-11-16" else OLD_TICKS
    return next((size for limit, size in table if price < limit), 2.00)


def start_for(date):
    return CONTEST_START if date >= "2026-12-01" else TRIAL_START


def beta(bars, market, days=120):
    """Beta of daily returns against SET50 over the last 120 days both traded."""
    close = {bar["Date"]: bar["Close"] for bar in market}
    pairs = []
    for before, bar in zip(bars, bars[1:]):
        if before["Date"] in close and bar["Date"] in close and close[before["Date"]] > 0:
            pairs.append((bar["Close"] / before["Close"] - 1, close[bar["Date"]] / close[before["Date"]] - 1))
    pairs = pairs[-days:]
    if len(pairs) < 100:
        return None
    mean_s = sum(s for s, _ in pairs) / len(pairs)
    mean_m = sum(m for _, m in pairs) / len(pairs)
    cov = sum((s - mean_s) * (m - mean_m) for s, m in pairs) / (len(pairs) - 1)
    var = sum((m - mean_m) ** 2 for _, m in pairs) / (len(pairs) - 1)
    return cov / var if var > 0 else None


def build_plan(handler, start):
    market = [bar for bar in handler.get_historical_data("SET50", 420) if bar["Date"] < start]
    if len(market) < 120:
        return None
    history, names = {}, []
    for symbol in SECTORS:
        bars = [bar for bar in handler.get_historical_data(symbol, 420) if bar["Date"] < start]
        if symbol in SKIP or len(bars) < 120 or bars[-1]["Close"] <= 0:
            continue
        price = bars[-1]["Close"]
        value = sum(bar["Close"] * bar["Volume"] for bar in bars[-20:]) / 20
        if value >= 100_000_000 and 2 * tick_size(price, RULE_TICK_DATE) / price + 2 * FEE <= 0.013:
            history[symbol] = bars
            names.append(symbol)

    betas = {s: beta(history[s], market) for s in names}
    ranked = sorted((s for s in names if betas[s] is not None), key=lambda s: (betas[s], s))
    core, used = [], {}
    for symbol in ranked:
        group = "OIL" if symbol in OIL else "FIN" if SECTORS[symbol] in ("BANK", "FIN") else SECTORS[symbol]
        if used.get(group, 0) < (3 if group == "FIN" else 1 if group == "OIL" else 2):
            core.append(symbol)
            used[group] = used.get(group, 0) + 1
        if len(core) == 5:
            break
    if len(core) < 5:
        return None
    money = 0.80 * CAPITAL / len(core)
    targets = {}
    for symbol in core:
        price = history[symbol][-1]["Close"]
        targets[symbol] = int(money / ((price + tick_size(price, start)) * (1 + FEE))) // 100 * 100
    cost = {s: tick_size(history[s][-1]["Close"], RULE_TICK_DATE) / history[s][-1]["Close"] for s in core}
    return {"targets": targets, "sleeve": set(sorted(core, key=lambda s: (cost[s], s))[:8])}


class Randomly_protocol(Strategy_template):
    plans = {}  # speed cache only: the same plan is rebuilt from the same closes after any restart

    def __init__(self, handler):
        super().__init__("Randomly_protocol", "Randomly_protocol", handler, timeframe="10s")  # KGI needs the team name written here
        self.last_bar = None
        self.sold_on = None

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
            plans[start] = build_plan(self.handler, start)
        plan = plans[start]
        if not plan or symbol not in plan["targets"]:
            return

        price, target = bar["Close"], plan["targets"][symbol]
        held = self.handler.get_total_stock_volume_by_symbol(symbol)
        if held < target and self.sold_on != date:
            size = target - held
            if symbol in plan["sleeve"]:
                size = min(size, math.ceil(target / 1600) * 100)  # buy Harvest stocks in 16 lots
            size = min(size, int(self.handler.get_cash_balance() / (price * 1.02)) // 100 * 100)
            if size > 0:
                self.handler.create_order_at_market(size, "Buy", symbol)
        elif symbol in plan["sleeve"] and self.sold_on != date and self.handler.get_round_trip_count() < 20:
            self.harvest(symbol, date, price, held)

    def harvest(self, symbol, date, price, held):
        lots = [lot for lot in self.handler.get_stock_by_symbol(symbol) if lot.get_actual_vol() > 0]
        if not lots:
            return
        oldest = lots[0]
        entry = oldest.get_buy_price() / (1 + FEE)
        step = tick_size(entry * 1.02, date)
        goal = math.ceil(entry * 1.02 / step - 1e-9) * step  # +2%, rounded up to a valid price
        if price - tick_size(price, date) + 1e-9 >= goal:  # a market sell fills one tick below the last price
            self.handler.create_order_at_market(oldest.get_actual_vol(), "Sell", symbol)
            if self.handler.get_total_stock_volume_by_symbol(symbol) < held:
                self.sold_on = date  # do not buy back today
