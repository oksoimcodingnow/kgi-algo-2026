"""One-day TradeSim smoke test of the documented M-Trader TPO breakout."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
from strategy.Strategies_template import Strategy_template

SYMBOLS = ("ADVANC", "AOT", "AWC", "BANPU", "BBL")
PROFILE_DAY = "2026-09-09"
TEST_DAY = "2026-09-10"
TICKS = ROOT / "marketInfo" / "ticks"
RUN_NAME = "mtrader_tpo_" + uuid4().hex[:10]


def profile_levels(ticks):
    """Count each observed price once per 30-minute period."""
    observed = ticks.assign(period=ticks.TradeDateTime.dt.floor("30min"))
    counts = observed.groupby("LastPrice")["period"].nunique()
    prices, weights = list(counts.index), list(counts)
    # Resolve equal counts to the lower price.
    low = high = weights.index(max(weights))
    poc = prices[low]
    included = weights[low]
    while included < .70 * sum(weights):
        left = weights[low - 1] if low else -1
        right = weights[high + 1] if high + 1 < len(weights) else -1
        if left >= right:
            low -= 1
            included += weights[low]
        else:
            high += 1
            included += weights[high]
    return {"val": prices[low], "poc": poc, "vah": prices[high]}


def read_ticks(day):
    frame = pd.read_csv(TICKS / f"{day}.csv", parse_dates=["TradeDateTime"])
    frame = frame[frame.ShareCode.isin(SYMBOLS)]
    return frame.sort_values("TradeDateTime", kind="stable")


class TpoSmoke(Strategy_template):
    levels = {}
    signals = []

    def __init__(self, handler):
        super().__init__(RUN_NAME, "TpoSmoke", handler, timeframe="1min")
        self.minute = self.close = None
        self.tried_entry = False

    def on_data(self, bar):
        minute, close = bar["Timestamp"], bar["Close"]
        previous_minute, previous_close = self.minute, self.close
        self.minute, self.close = minute, close
        if previous_minute is None or minute == previous_minute:
            return
        clock = minute[11:16]
        if not ("10:01" <= clock < "12:30" or "14:01" <= clock < "16:30"):
            return
        symbol = bar["ShareCode"]
        levels = self.levels[symbol]
        held = self.handler.check_port_has_stock(symbol, 100)
        if not self.tried_entry and previous_close > levels["vah"]:
            self.tried_entry = True
            side = "Buy"
        elif held and previous_close < levels["val"]:
            side = "Sell"
        else:
            return
        result = self.handler.create_order_at_market(100, side, symbol)
        self.signals.append({"symbol": symbol, "side": side, "closed_bar": previous_minute,
                             "decision_minute": minute, "signal_close": previous_close,
                             "status": str(result)})


def main():
    result_dir = ROOT / "result" / RUN_NAME
    if result_dir.exists():
        raise RuntimeError(f"Result already exists: {result_dir}")
    prior = read_ticks(PROFILE_DAY)
    prior = prior[prior.Flag.isin(["Buy", "Sell"])]
    TpoSmoke.levels = {symbol: profile_levels(group) for symbol, group in prior.groupby("ShareCode")}
    day = read_ticks(TEST_DAY)
    assert set(TpoSmoke.levels) == set(SYMBOLS) == set(day.ShareCode)
    notebook = json.loads((ROOT / "TradingSimulation.ipynb").read_text(encoding="utf-8"))
    cells = ["".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"]
    ns = {"__name__": "__main__"}
    exec(cells[0], ns)
    ns.update(df=day, ticks_by_symbol={s: g.to_dict("records") for s, g in day.groupby("ShareCode")})
    # New output directory was checked above. Do not invoke notebook cleanup.
    engine = ns["TradeSim"].tradeSim(RUN_NAME, current_date=day.TradeDateTime.dt.date.iloc[0])
    ns.update(team_name=RUN_NAME, strategy_class=TpoSmoke,
              strategy_module=SimpleNamespace(__file__=__file__), trading_Sim=engine,
              strategy_runner=engine.get_strategy_runner(), with_visual=False)
    exec(cells[5], ns)
    print(json.dumps({"run": RUN_NAME, "profile_day": PROFILE_DAY, "test_day": TEST_DAY,
                      "levels": TpoSmoke.levels, "signals": TpoSmoke.signals}, indent=2))
    print((result_dir / f"{RUN_NAME}_portfolio_summary.csv").read_text())


if __name__ == "__main__":
    main()
