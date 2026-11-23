"""Apply Breakout + Volume + ADX to our 7-stock portfolio.

Rules fixed BEFORE looking at results:
- Our portfolio (55%): OSP 12, OR 10, TISCO 11, TU 10, BDMS 7, THAI 3, DELTA 2. It was chosen with today's knowledge,
  so past results are flattered and this is a mechanics check, not proof.
- Every real 20-day contest with 120+ prior days. Core buys at the first open + 1 tick.
- Trigger: close above the prior 20-day High, volume at least 1.5x its 20-day average, ADX(14) at least 20 and +DI above -DI.
  Buy at the next close. Sell at the next close after a close below the signal day's Low, or 10 days after entry.
  Trades still open when the contest ends stay open. If several fire, take the highest volume ratio.
- Sleeve stocks never overlap the core, because KGI sells lots first-in, first-out.
- Versions:
    Hold 7, sell all = control.
    Core + sleeve 3% = hold the 7 open, trigger on other SET50 stocks, up to 5 trades at 3% each.
    Core + sleeve 5% = the same at 5% each.
    Bets on trigger = TISCO, TU, BDMS and OR scaled to 55% and held; OSP 12, THAI 3 and DELTA 2 are bought only on the trigger.
- Best = among trigger versions, most qualifying Recession contests, then the best median.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\our_stocks_test.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
from staircase_grid import FEE, INITIAL, Market, tick
from trigger_test import indicators
from year_test import Data, max_dd

CORE = {"OSP": 12, "OR": 10, "TISCO": 11, "TU": 10, "BDMS": 7, "THAI": 3, "DELTA": 2}
STEADY = {"TISCO": 11, "TU": 10, "BDMS": 7, "OR": 10}
BETS = {"OSP": 0.12, "THAI": 0.03, "DELTA": 0.02}
VERSIONS = ("Hold 7, sell all", "Core + sleeve 3%", "Core + sleeve 5%", "Bets on trigger")
MAX_SLEEVE = 5
HOLD = 10


def setup(version, names):
    if version == "Bets on trigger":
        total = sum(STEADY.values())
        return {s: 0.55 * w / total for s, w in STEADY.items()}, dict(BETS)
    core = {s: w / 100 for s, w in CORE.items()}
    size = 0.03 if version.endswith("3%") else 0.05
    sleeve = {} if version == "Hold 7, sell all" else {s: size for s in names if s not in core and s not in mc.EXCLUDE}
    return core, sleeve


def run(market, signals, ratio, low, ws, steps, version):
    core, sleeve = setup(version, market.names)
    where = market.where
    cash = float(INITIAL)
    quantity = np.zeros(len(market.names))
    core_lots, sleeve_open, profits, navs, exposures, log = {}, {}, [], [INITIAL], [], []
    pending = {}
    limit = len(sleeve) if version == "Bets on trigger" else MAX_SLEEVE

    def buy(symbol, budget, price):
        nonlocal cash
        unit = (price + tick(price)) * (1 + FEE)
        blocks = int(min(budget, cash) / (100 * unit) + 1e-9)
        if blocks <= 0:
            return None
        cash -= blocks * 100 * unit
        quantity[where[symbol]] += blocks * 100
        return blocks * 100, unit

    for day in range(steps):
        t = ws + day
        if day == 0:
            for symbol, weight in core.items():
                price = market.open[t, where[symbol]]
                if np.isfinite(price) and price > 0:
                    bought = buy(symbol, weight * INITIAL, price)
                    if bought:
                        core_lots[symbol] = bought
        close = market.close[t]
        for symbol, trade in list(sleeve_open.items()):
            if trade["exit"] == t:
                price = close[where[symbol]]
                net = (price - tick(price)) * (1 - FEE)
                cash += trade["shares"] * net
                quantity[where[symbol]] -= trade["shares"]
                profits.append(trade["shares"] * (net - trade["unit"]))
                log.append({"Symbol": symbol, "Buy": trade["date"], "Sell": market.index.index[t].strftime("%Y-%m-%d"), "Shares": trade["shares"]})
                del sleeve_open[symbol]
        for symbol, signal_low in list(pending.items()):
            price = close[where[symbol]]
            bought = buy(symbol, sleeve[symbol] * INITIAL, price) if price > 0 else None
            if bought:
                sleeve_open[symbol] = {"shares": bought[0], "unit": bought[1], "low": signal_low, "entry": t, "exit": t + HOLD,
                                       "date": market.index.index[t].strftime("%Y-%m-%d")}
            del pending[symbol]
        if version == "Hold 7, sell all" and day == steps - 1:
            for symbol, (shares, unit) in core_lots.items():
                price = close[where[symbol]]
                net = (price - tick(price)) * (1 - FEE)
                cash += shares * net
                quantity[where[symbol]] -= shares
                profits.append(shares * (net - unit))
        equity = float(quantity @ close)
        navs.append(cash + equity)
        exposures.append(equity / navs[-1])
        if day == steps - 1:
            break
        for symbol, trade in sleeve_open.items():
            if close[where[symbol]] < trade["low"] and trade["exit"] > t + 1:
                trade["exit"] = t + 1
        room = limit - len(sleeve_open) - len(pending)
        if room > 0 and sleeve:
            hits = [s for s in sleeve if signals[s][t] and s not in sleeve_open and s not in pending]
            for symbol in sorted(hits, key=lambda s: (-ratio[s][t], s))[:room]:
                pending[symbol] = low[symbol][t]

    log.extend({"Symbol": s, "Buy": trade["date"], "Sell": None, "Shares": trade["shares"]} for s, trade in sleeve_open.items())
    bench = market.index.iloc[ws : ws + steps]
    path = bench["Close"].to_numpy(dtype=float)  # KGI measures SET50 from the first day's close
    ret, bench_ret = 100 * (navs[-1] / INITIAL - 1), 100 * (path[-1] / path[0] - 1)
    drawdown, bench_dd = 100 * max_dd(np.array(navs)), 100 * max_dd(path)
    exposure = 100 * float(np.mean(exposures))
    payoff = float(np.mean(profits)) if profits else 0.0
    qualifies = drawdown < 1.5 * bench_dd and exposure >= 50 and len(profits) >= 5 and payoff > 0
    return {"ret": ret, "set50": bench_ret, "dd": drawdown, "exposure": exposure, "trades": len(profits), "enough": len(profits) >= 5,
            "payoff_ok": payoff > 0, "dd_ok": drawdown < 1.5 * bench_dd, "qualifies": qualifies, "beat": ret > bench_ret,
            "alpha": qualifies and ret >= 0 and ret >= bench_ret, "case": "Bull" if bench_ret > 3 else "Bear" if bench_ret < -3 else "Base"}, log


def stats(frame):
    return pd.Series({"N": len(frame), "At 0+": (frame["ret"] >= 0).mean() * 100, "Beat": frame["beat"].mean() * 100,
                      "5+ trades": frame["enough"].mean() * 100, "Payoff>0": frame["payoff_ok"].mean() * 100, "DD ok": frame["dd_ok"].mean() * 100,
                      "Qualifies": frame["qualifies"].mean() * 100, "Alpha": frame["alpha"].mean() * 100, "Median %": frame["ret"].median(),
                      "Worst 5%": frame["ret"].quantile(.05), "Worst": frame["ret"].min(), "Exp %": frame["exposure"].mean(), "Trades": frame["trades"].mean()})


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    signals, ratio, low = {}, {}, {}
    for symbol, frame in frames.items():
        table = indicators(frame)
        seen = np.cumsum(frame["Close"].notna().to_numpy())
        signals[symbol] = (table["breakout"].fillna(False) & table["volume"].fillna(False) & table["adx_trend"].fillna(False)).to_numpy(dtype=bool) & (seen >= 120)
        ratio[symbol] = table["VolRatio"].fillna(0).to_numpy(dtype=float)
        low[symbol] = frame["Low"].to_numpy(dtype=float)

    rows = []
    for ws in range(121, len(index) - mc.DAYS + 1):
        label = data.regime(ws - 1)
        for version in VERSIONS:
            result, _ = run(market, signals, ratio, low, ws, mc.DAYS, version)
            rows.append({**result, "Version": version, "Label": label, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "our_stocks_contests.csv", index=False)
    print("ALL CONTESTS (% of contests)")
    print(table.groupby("Version", sort=False).apply(stats, include_groups=False).round(2).to_string())
    recession = table[table["Label"] == "Recession"]
    print("\nRECESSION STARTS")
    summary = recession.groupby("Version", sort=False).apply(stats, include_groups=False)
    print(summary.round(2).to_string())
    print("\nRECESSION STARTS BY CASE")
    print(recession.groupby(["case", "Version"], sort=False).apply(stats, include_groups=False).round(2).to_string())

    candidates = summary.drop(index="Hold 7, sell all").sort_values(["Qualifies", "Median %"], ascending=False)
    best = candidates.index[0]
    print(f"\nBEST TRIGGER VERSION: {best}")
    start = data.dates.index("2026-09-09")
    days = len([d for d in data.dates if "2026-09-09" <= d <= "2026-09-30"])
    result, log = run(market, signals, ratio, low, start, days, best)
    print("Daily-model check, 9-30 Sep:", {k: round(v, 2) if isinstance(v, float) else v for k, v in result.items()})
    print("Closed sleeve trades:", log)


if __name__ == "__main__":
    main()
