"""Practice bot for the frozen candidate plan. NOT a submission.

It keeps no memory between days. Each day it rebuilds its plan from past prices and the live portfolio.
Settings are in practice_bot.json. Harvest closes only winners, so it stays research until KGI answers question 9.

Plan:
- Recession with Harvest on: hold every liquid stock at 60%, with no breakout bets.
- Otherwise: 10-stock Star core, 60% in Recession and 75% in Normal or Abundance, plus up to 3 breakout bets at 5%.
- Harvest: sell the oldest lot of the 8 cheapest core stocks at +1%, rebuy the next day, at most 20 closed trades.
- With "two_mode" on: Abundance = top 10 momentum at 70%, otherwise every liquid stock at 60%, with no breakout bets.
"""
import math

from strategy.Strategies_template import Strategy_template

CAPITAL = 10_000_000
FEE = 0.00157 * 1.07
OIL = {"PTT", "PTTEP", "OR", "TOP", "BCP", "PTTGC", "IVL"}
SKIP = {"MRDIYT"}
RULE_TICK_DATE = "2026-11-16"  # stock screening always uses the contest's tick table, even on older practice days
OLD_TICKS = ((2, 0.01), (5, 0.02), (10, 0.05), (25, 0.10), (100, 0.25), (200, 0.50), (400, 1.00))
NEW_TICKS = ((2, 0.01), (10, 0.02), (25, 0.05), (50, 0.10), (100, 0.25), (200, 0.50), (400, 1.00))


def tick_size(price, date):
    table = NEW_TICKS if date >= "2026-11-16" else OLD_TICKS
    return next((size for limit, size in table if price < limit), 2.00)


def shares_for(money, price, date):
    return int(money / ((price + tick_size(price, date)) * (1 + FEE))) // 100 * 100


def beta(bars, market, days):
    closes = {bar["Date"]: bar["Close"] for bar in bars}
    stock, index = [], []
    for before, now in zip(market[-days - 1:-1], market[-days:]):
        if before["Date"] in closes and now["Date"] in closes:
            stock.append(closes[now["Date"]] / closes[before["Date"]] - 1)
            index.append(now["Close"] / before["Close"] - 1)
    if len(stock) < 100:
        return None
    mean_s, mean_m = sum(stock) / len(stock), sum(index) / len(index)
    variance = sum((m - mean_m) ** 2 for m in index)
    return sum((s - mean_s) * (m - mean_m) for s, m in zip(stock, index)) / variance if variance else None


def uptrend(bars):
    """ADX(14) at least 20 with +DI above -DI."""
    rate = 1 / 14
    tr = plus = minus = adx = None
    for before, now in zip(bars, bars[1:]):
        up, down = now["High"] - before["High"], before["Low"] - now["Low"]
        p = up if up > down and up > 0 else 0.0
        m = down if down > up and down > 0 else 0.0
        t = max(now["High"] - now["Low"], abs(now["High"] - before["Close"]), abs(now["Low"] - before["Close"]))
        tr = t if tr is None else tr + rate * (t - tr)
        plus = p if plus is None else plus + rate * (p - plus)
        minus = m if minus is None else minus + rate * (m - minus)
        if not tr:
            continue
        pdi, mdi = 100 * plus / tr, 100 * minus / tr
        dx = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0.0
        adx = dx if adx is None else adx + rate * (dx - adx)
    return adx is not None and adx >= 20 and plus > minus


def breakout_ratio(bars):
    """Volume ratio when today's bar is a confirmed breakout, otherwise None."""
    if len(bars) < 60:
        return None
    last, prior = bars[-1], bars[-21:-1]
    average = sum(bar["Volume"] for bar in prior) / 20
    if not average or last["Close"] <= max(bar["High"] for bar in prior) or last["Volume"] < 1.5 * average:
        return None
    return last["Volume"] / average if uptrend(bars) else None


def build_plan(handler, config):
    start = config["start"]
    market = [bar for bar in handler.get_historical_data("SET50", 420) if bar["Date"] < start]
    if len(market) < 64:
        return None
    change = market[-1]["Close"] / market[-64]["Close"] - 1
    mode = "Abundance" if change > 0.05 else "Recession" if change < -0.05 else "Normal"
    sectors, history, names = config["sectors"], {}, []
    for symbol in sectors:
        bars = [bar for bar in handler.get_historical_data(symbol, 420) if bar["Date"] < start]
        if symbol in SKIP or len(bars) < 120:
            continue
        price = bars[-1]["Close"]
        value = sum(bar["Close"] * bar["Volume"] for bar in bars[-20:]) / 20
        if value >= 100_000_000 and 2 * tick_size(price, RULE_TICK_DATE) / price + 2 * FEE <= 0.013:
            history[symbol] = bars
            names.append(symbol)

    def capped(ranked):
        picks, used = [], {}
        for symbol in ranked:
            group = "OIL" if symbol in OIL else "FIN" if sectors[symbol] in ("BANK", "FIN") else sectors[symbol]
            if used.get(group, 0) < (3 if group == "FIN" else 2):
                picks.append(symbol)
                used[group] = used.get(group, 0) + 1
            if len(picks) == 10:
                break
        return picks

    use_bets = config["bets"]
    if config.get("two_mode"):  # Abundance = top 10 momentum at 70%, otherwise every liquid stock at 60%
        use_bets = False
        core = capped(sorted(names, key=lambda s: history[s][-6]["Close"] / history[s][-64]["Close"], reverse=True)) if mode == "Abundance" else sorted(names)
    elif config.get("basket") or (mode == "Recession" and config["harvest"]):
        core, use_bets = sorted(names), False
    elif mode == "Abundance":
        core = capped(sorted(names, key=lambda s: history[s][-6]["Close"] / history[s][-64]["Close"], reverse=True))
    else:
        betas = {s: (beta(history[s], market, 120), beta(history[s], market, 250)) for s in names}
        fit = [s for s in names if betas[s][0] is not None and betas[s][0] < 1.0 and (betas[s][1] is None or betas[s][1] < 1.2)]
        core = capped(sorted(fit, key=lambda s: betas[s][0]))
    if config.get("two_mode"):
        size = 0.70 if mode == "Abundance" else 0.60
    else:
        size = 0.60 if mode == "Recession" or config.get("basket") else 0.75
    money = size * CAPITAL / max(len(core), 1)
    cost = lambda s: tick_size(history[s][-1]["Close"], RULE_TICK_DATE) / history[s][-1]["Close"]
    return {"mode": mode, "core": set(core), "names": names, "bets": use_bets,
            "targets": {s: shares_for(money, history[s][-1]["Close"], start) for s in core},
            "sleeve": set(sorted(core, key=lambda s: (cost(s), s))[:8]) if config["harvest"] else set()}


class Practice_bot(Strategy_template):
    settings = None  # these class values are only speed caches and can always be rebuilt
    plan = None
    days = {}

    def __init__(self, handler):
        cls = type(self)
        if cls.settings is None:
            cls.settings = handler.load_json("practice_bot.json")
        super().__init__(cls.settings["owner"], "Practice_bot", handler, timeframe="10s")
        if cls.plan is None:
            cls.plan = build_plan(handler, cls.settings)
        self.last_bar = None
        self.sold_on = None
        self.today = self.prepare_day() if cls.plan else None

    def prepare_day(self):
        cls = type(self)
        market = self.handler.get_historical_data("SET50", 1)
        key = market[-1]["Date"] if market else ""
        if key in cls.days:
            return cls.days[key]
        plan, buys, exits = cls.plan, {}, set()
        if plan["bets"]:
            signals, held = [], []
            for symbol in plan["names"]:
                if symbol in plan["core"]:
                    continue
                bars = self.handler.get_historical_data(symbol, 420)
                if self.handler.get_total_stock_volume_by_symbol(symbol) > 0:
                    held.append(symbol)
                    if self.should_exit(symbol, bars):
                        exits.add(symbol)
                    continue
                ratio = breakout_ratio(bars)
                if ratio:
                    signals.append((-ratio, symbol, bars[-1]["Close"]))
            room = max(0, 3 - len(held))
            buys = {s: shares_for(0.05 * CAPITAL, close, cls.settings["start"]) for _, s, close in sorted(signals)[:room]}
        cls.days[key] = {"buys": buys, "exits": exits}
        return cls.days[key]

    def should_exit(self, symbol, bars):
        lots = [lot for lot in self.handler.get_stock_by_symbol(symbol) if lot.get_actual_vol() > 0]
        if not lots:
            return False
        opened = str(lots[0].get_order_opened_at())[:8]
        entry_day = f"{opened[:4]}-{opened[4:6]}-{opened[6:]}"
        dates = [bar["Date"] for bar in bars]
        if entry_day not in dates:
            return False
        entry = dates.index(entry_day)
        return len(dates) - entry >= 10 or (entry > 0 and bars[-1]["Close"] < bars[entry - 1]["Low"])

    def on_data(self, bar):
        plan = type(self).plan
        if not plan or bar["Timestamp"] == self.last_bar:
            return
        self.last_bar = bar["Timestamp"]
        config = type(self).settings
        symbol, date, clock = bar["ShareCode"], bar["Timestamp"][:10], bar["Timestamp"][11:19]
        if not config["start"] <= date <= config["end"]:
            return
        if not ("10:05:00" <= clock < "12:25:00" or "14:35:00" <= clock < "16:25:00"):
            return
        held = self.handler.get_total_stock_volume_by_symbol(symbol)
        if config["sell_last"] and date == config["end"]:
            if held > 0 and clock >= "14:35:00":
                self.handler.create_order_at_market(held, "Sell", symbol)
            return
        if symbol in plan["core"]:
            self.trade_core(symbol, date, bar["Close"], held)
        elif plan["bets"] and clock >= "15:00:00":
            self.trade_bet(symbol, held)

    def trade_core(self, symbol, date, price, held):
        plan = type(self).plan
        target = plan["targets"][symbol]
        if held < target and self.sold_on != date:
            size = target - held
            if symbol in plan["sleeve"]:
                size = min(size, math.ceil(target / 400) * 100)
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
        step = tick_size(entry * 1.01, date)
        goal = math.ceil(entry * 1.01 / step - 1e-9) * step
        if price - tick_size(price, date) + 1e-9 >= goal:
            self.handler.create_order_at_market(oldest.get_actual_vol(), "Sell", symbol)
            if self.handler.get_total_stock_volume_by_symbol(symbol) < held:
                self.sold_on = date

    def trade_bet(self, symbol, held):
        today = self.today
        if symbol in today["exits"]:
            if held > 0:
                self.handler.create_order_at_market(held, "Sell", symbol)
        elif symbol in today["buys"] and held < today["buys"][symbol]:
            self.handler.create_order_at_market(today["buys"][symbol] - held, "Buy", symbol)
