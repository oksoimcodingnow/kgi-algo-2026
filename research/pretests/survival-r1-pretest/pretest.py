"""Run the preregistered Survival-R1 daily-bar test once."""
import hashlib
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
START, END = "2025-09-01", "2026-09-08"
INITIAL_CASH, FEE = 10_000_000, 0.0016799
TICK_BANDS = [(2, .01), (5, .02), (10, .05), (25, .10), (50, .25),
              (100, .25), (200, .50), (400, 1.0), (float("inf"), 2.0)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tick(price):
    return next(size for limit, size in TICK_BANDS if price < limit)


def valid(price):
    return pd.notna(price) and price > 0


def drawdown(values):
    series = pd.Series(values)
    return float((1 - series / series.cummax()).max())


def simulate(sessions, opens, closes, eligible, below, exit_enabled):
    cash = INITIAL_CASH
    holdings, logs = {}, []
    eligible_names = list(eligible.columns[eligible.loc[sessions[0]]])
    budget = INITIAL_CASH * .8 / len(eligible_names) if eligible_names else 0
    for symbol in eligible_names:
        price = opens.at[sessions[0], symbol]
        if not valid(price):
            continue
        unit_cost = (price + tick(price)) * (1 + FEE)
        shares = int(budget / (100 * unit_cost)) * 100
        if shares:
            cost = unit_cost * shares
            holdings[symbol] = dict(shares=shares, cost=cost, mark=price, streak=0, sell=False)
            cash -= cost
    navs, exposures = [INITIAL_CASH], []
    for date in sessions:
        for symbol, position in list(holdings.items()):
            price = opens.at[date, symbol]
            if position["sell"] and valid(price):
                proceeds = (price - tick(price)) * (1 - FEE) * position["shares"]
                cash += proceeds
                logs.append(float(proceeds - position["cost"]))
                del holdings[symbol]
                continue
            close = closes.at[date, symbol]
            if valid(close):
                position["mark"] = close
            position["streak"] = position["streak"] + 1 if below.at[date, symbol] else 0
            if exit_enabled and position["streak"] >= 3:
                position["sell"] = True
        equity = sum(p["shares"] * p["mark"] for p in holdings.values())
        navs.append(cash + equity)
        exposures.append(equity / navs[-1])
    return dict(return_pct=100 * (navs[-1] / INITIAL_CASH - 1),
                dd_pct=100 * drawdown(navs), exits=len(logs),
                mean_payoff_thb=sum(logs) / len(logs) if logs else None,
                exposure_pct=100 * sum(exposures) / len(exposures))


def main():
    result_path = HERE / "results.json"
    if result_path.exists():
        raise SystemExit("Results already exist. Preserve the first run.")
    inputs = sorted((HERE.parent / "marketInfo" / "daily_history").glob("*.csv"))
    bars = {}
    for path in inputs:
        frame = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
        bars[path.stem] = frame.loc[:END]
    benchmark = bars.pop("SET50")
    if len(bars) != 48:
        raise ValueError("Expected 48 stocks plus SET50")
    dates = benchmark.index
    opens = pd.DataFrame({s: b.Open for s, b in bars.items()}, index=dates)
    closes = pd.DataFrame({s: b.Close for s, b in bars.items()}, index=dates).where(lambda x: x > 0)
    volumes = pd.DataFrame({s: b.Volume for s, b in bars.items()}, index=dates)
    eligible = ((closes.rolling(21).count() == 21)
                & ((closes * volumes).rolling(20).mean() >= 100_000_000)).shift(1, fill_value=False)
    below = closes < closes.rolling(20).mean()
    validation = dates[dates >= START]
    windows = []
    for offset in range(0, len(validation) - 19, 20):
        sessions = validation[offset:offset + 20]
        candidate = simulate(sessions, opens, closes, eligible, below, True)
        control = simulate(sessions, opens, closes, eligible, below, False)
        bench_open = benchmark.at[sessions[0], "Open"]
        bench_closes = benchmark.loc[sessions, "Close"].tolist()
        bench_dd = 100 * drawdown([bench_open, *bench_closes])
        excess = candidate["return_pct"] - 100 * (bench_closes[-1] / bench_open - 1)
        checks = dict(exits=candidate["exits"] >= 5,
                      payoff=(candidate["mean_payoff_thb"] or 0) > 0,
                      exposure=candidate["exposure_pct"] >= 50,
                      drawdown=candidate["dd_pct"] <= 1.4 * bench_dd)
        windows.append(dict(start=str(sessions[0].date()), end=str(sessions[-1].date()),
                            **candidate, control_dd_pct=control["dd_pct"],
                            control_return_pct=control["return_pct"], bench_dd_pct=bench_dd,
                            excess_pp=excess, failed=[key for key, ok in checks.items() if not ok]))
    data = pd.DataFrame(windows)
    full_passes = sum(not row["failed"] for row in windows)
    gates = dict(window_coverage=full_passes / len(windows) >= .75,
                 control_drawdown=bool(data.dd_pct.median() <= data.control_dd_pct.median()),
                 excess=bool(data.excess_pp.median() >= 0))
    summary = dict(verdict="PASS" if all(gates.values()) else "STOP", full_passes=full_passes,
                   total=len(windows), incomplete_sessions=len(validation) % 20, gates=gates,
                   median_exits=float(data.exits.median()),
                   median_payoff_thb=float(data.mean_payoff_thb.median()),
                   median_exposure_pct=float(data.exposure_pct.median()),
                   median_dd_pct=float(data.dd_pct.median()),
                   median_control_dd_pct=float(data.control_dd_pct.median()),
                   median_excess_pp=float(data.excess_pp.median()))
    report = dict(summary=summary, windows=windows, plan_sha256=digest(HERE / "PRETEST.md"),
                  script_sha256=digest(Path(__file__)), inputs={f.name: digest(f) for f in inputs})
    payload = json.dumps(report, indent=2, allow_nan=False)
    with result_path.open("x", encoding="utf-8") as output:
        output.write(payload)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
