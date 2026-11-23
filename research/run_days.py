"""Run a strategy over KGI's practice days and check the four qualification rules.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\run_days.py Example_strategy
    tradesim\\.venv\\Scripts\\python.exe research\\run_days.py Example_strategy --start 2026-09-09 --end 2026-09-17

Uses the same day loop as KGI's notebook. Local results are practice only.
"""
import argparse
import contextlib
import importlib
import os
import shutil
import sys
import time
from pathlib import Path

import pandas as pd

WORKSPACE = Path(__file__).resolve().parents[1] / "tradesim"
TEAM = "research"


def trading_days(start, end):
    days = sorted(p.stem for p in (WORKSPACE / "marketInfo" / "ticks").glob("*.csv"))
    return [d for d in days if (not start or d >= start) and (not end or d <= end)]


def run_day(day, strategy_class, strategy_dir, TradeSim, StrategyHandler):
    day_df = pd.read_csv(f"./marketInfo/ticks/{day}.csv")
    day_df["TradeDateTime"] = pd.to_datetime(day_df["TradeDateTime"])
    day_ticks = {symbol: group.to_dict("records") for symbol, group in day_df.groupby("ShareCode")}
    trading_date = day_df["TradeDateTime"].dt.date.iloc[0]

    sim = TradeSim.tradeSim(TEAM, current_date=trading_date)
    runner = sim.get_strategy_runner()
    handlers = {
        symbol: StrategyHandler.StrategyHandler(strategy_class, runner, strategy_dir)
        for symbol in day_ticks
    }

    for tick in range(max(len(rows) for rows in day_ticks.values())):
        for symbol, rows in day_ticks.items():
            if tick >= len(rows):
                continue
            row = rows[tick]
            handlers[symbol].process_row(row)
            if not sim.isOrderbooksEmpty():
                sim.isMatch(row)
            sim.update_market_prices({row["ShareCode"]: row["LastPrice"]})

    sim.flushTransactionLog()
    sim.flushErrorLogger()
    sim.create_transaction_summarize(TEAM)
    snapshots = sim.portfolio.daily_snapshots
    benchmark_start = snapshots[0]["date"] if snapshots else str(trading_date)
    sim.save_summary_csv(trading_date, university_start_date=benchmark_start)
    sim.save_portfolio()
    return runner.get_portfolio_info()


def securities_traded():
    log = Path("result") / TEAM / f"{TEAM}_transaction_log.csv"
    return pd.read_csv(log)["Symbol"].nunique() if log.exists() else 0


def qualification(info, traded):
    max_dd = info["Max Drawdown (%)"] or 0.0
    bench_dd = info["Benchmark Max DD"] or 0.0
    limit = 1.5 * bench_dd
    return [
        (f"Max DD {max_dd:.2f}% < 1.5 x benchmark DD ({limit:.2f}%)", max_dd < limit),
        (f"Round trips {info['Round-Trip Count']} >= 5", info["Round-Trip Count"] >= 5),
        (f"Average exposure {info['Average Exposure']:.1%} >= 50%", info["Average Exposure"] >= 0.5),
        (f"Expected payoff {info['Expected Payoff']:.2f} baht > 0", info["Expected Payoff"] > 0),
        (f"Securities traded {traded} >= 5", traded >= 5),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("strategy", help="file name in tradesim/strategy, without .py")
    parser.add_argument("--start", help="first day, YYYY-MM-DD")
    parser.add_argument("--end", help="last day, YYYY-MM-DD")
    parser.add_argument("--keep", action="store_true", help="continue from the saved portfolio (restart test)")
    args = parser.parse_args()

    os.chdir(WORKSPACE)
    sys.path.insert(0, str(WORKSPACE))
    from tradeSim import RoundTrip, StrategyHandler, TradeSim

    module = importlib.import_module(f"strategy.{args.strategy}")
    strategy_class = getattr(module, args.strategy)
    strategy_dir = os.path.dirname(module.__file__)
    days = trading_days(args.start, args.end)
    if not days:
        sys.exit("No tick files in that date range.")

    if not args.keep:
        shutil.rmtree(Path("result") / TEAM, ignore_errors=True)
    rows, info = [], None
    for day in days:
        started = time.time()
        with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
            info = run_day(day, strategy_class, strategy_dir, TradeSim, StrategyHandler)
        rows.append({
            "Date": day,
            "NAV": round(info["Net Asset Value"], 2),
            "Return %": round(info["Return rate"], 4),
            "Bench %": round(info["Benchmark Return"] or 0.0, 4),
            "Max DD %": round(info["Max Drawdown (%)"] or 0.0, 4),
            "Round trips": info["Round-Trip Count"],
            "Exposure": round(info["Average Exposure"], 4),
            "Sec": round(time.time() - started, 1),
        })

    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
        RoundTrip.build_tables(os.path.join("result", TEAM), TEAM)

    print(pd.DataFrame(rows).to_string(index=False))
    print(f"\nExcess return {info['Excess Return']:.4f}%  Calmar {info['Calmar Ratio']:.3f}  "
          f"Win rate {info['Win Rate']:.1f}%")
    print("\nQualification:")
    checks = qualification(info, securities_traded())
    for label, passed in checks:
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
    print("QUALIFIES" if all(p for _, p in checks) else "DOES NOT QUALIFY")


if __name__ == "__main__":
    main()
