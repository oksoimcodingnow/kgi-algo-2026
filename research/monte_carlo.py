"""Monte Carlo: how often would Harvest and a plain hold win or lose a 20-day contest?

Rules fixed BEFORE looking at results:
- Harvest uses helloimnewbie's frozen R2.1 daily simulator, imported unchanged. Its daily fill model assumes orders fill.
- Plain hold = the same stocks at 80%, one lot each, all sold at the last close so KGI can count closed trades.
- Stocks: R2.1's liquidity rule at the prior close, excluding MRDIYT. Sleeve = the 8 cheapest stocks by one-tick cost.
- Set A, real history: 100 different 20-day windows drawn at random from Oct 2023 to Nov 2026 (seed 2026).
- Set B, simulated markets: 100 new paths starting from the 6 Nov 2026 prices. Each joins 4 random blocks of 5 real
  consecutive days, with all stocks and SET50 moving together. Uses the 16 Nov tick table and stocks with full history.
- Win = return above 0. Beat = return above SET50. Qualifies = DD < 1.5x SET50's, exposure >= 50%, 5+ closed trades,
  average closed trade > 0. Alpha-eligible = qualifies, return >= 0 and return >= SET50.
- Windows in Set A overlap in time and Set B reuses the same history, so 100 runs are not 100 independent markets.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\monte_carlo.py
"""
import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "tradesim"
RUNS = 100
SEED = 2026
EXTRA_SEEDS = (1, 2, 3, 4, 5)
DAYS = 20
BLOCK = 5
MIN_VALUE = 100_000_000
EXCLUDE = {"MRDIYT"}

sys.path.insert(0, str(WORKSPACE))
spec = importlib.util.spec_from_file_location(
    "harvest_r21", ROOT / "research" / "pretests" / "harvest-r2.1-pretest" / "pretest.py")
harvest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harvest)


def load():
    info = pd.read_csv("marketInfo/symbolSET50/Symbol_SET50.csv")
    symbols = info["Symbol"].str.strip().tolist()
    index = pd.read_csv(os.path.join("marketInfo", "daily_history", "SET50.csv"), parse_dates=["Date"]).set_index("Date").sort_index()
    frames = {}
    for symbol in symbols:
        frame = pd.read_csv(os.path.join("marketInfo", "daily_history", f"{symbol}.csv"), parse_dates=["Date"])
        frames[symbol] = frame.set_index("Date").sort_index().reindex(index.index)
    return frames, index


def choose(frames, position, date, costs, allowed=None):
    rows = []
    for name, frame in frames.items():
        if name in EXCLUDE or (allowed is not None and name not in allowed):
            continue
        past = frame.iloc[max(0, position - 20) : position + 1]
        if past["Close"].notna().sum() < 21:
            continue
        recent = past.iloc[-20:]
        value = float((recent["Close"] * recent["Volume"]).mean())
        if value < MIN_VALUE:
            continue
        last = float(past["Close"].iat[-1])
        rows.append((name, costs._get_slippage(last, date) / last, value))
    rows.sort(key=lambda row: (row[1], -row[2], row[0]))
    return sorted(row[0] for row in rows), {row[0] for row in rows[:8]}


def sold_hold(result, frames, dates, costs):
    last = dates[-1].date()
    nav = [harvest.INITIAL, *[day["nav_thb"] for day in result["sessions"]]]
    change, profits = 0.0, []
    for fill in result["fills"]:
        if fill["side"] != "buy":
            continue
        name, shares = fill["symbol"], fill["shares"]
        close = float(frames[name].loc[dates, "Close"].ffill().iat[-1])
        unit = costs.cal_unit_cost(100, fill["price"], "Buy")
        net = costs.cal_unit_cost(shares, costs.market_fill_price(close, "Sell", last), "Sell")
        profits.append(shares * (net - unit))
        change += shares * (net - close)
    nav[-1] += change
    return {"ret": 100 * (nav[-1] / harvest.INITIAL - 1), "dd": harvest.drawdown(nav), "exposure": result["exposure_pct"],
            "closed": len(profits), "payoff": float(np.mean(profits)) if profits else 0.0}


def judge(row, bench_ret, bench_dd):
    qualifies = row["dd"] < 1.5 * bench_dd and row["exposure"] >= 50 and row["closed"] >= 5 and row["payoff"] > 0
    return {**row, "win": row["ret"] > 0, "beat": row["ret"] > bench_ret, "qualifies": qualifies,
            "alpha": qualifies and row["ret"] >= 0 and row["ret"] >= bench_ret, "set50": bench_ret, "set50_dd": bench_dd}


def play(frames, dates, names, sleeve, bench_open, bench_closes, costs):
    picked = {name: frames[name] for name in names}
    with_harvest = harvest.simulate(dates, picked, names, sleeve)
    plain = harvest.simulate(dates, picked, names, set())
    path = list(bench_closes)  # KGI measures SET50 return and drawdown from the first day's close
    bench_ret, bench_dd = 100 * (path[-1] / path[0] - 1), harvest.drawdown(path)
    h = {"ret": with_harvest["return_pct"], "dd": with_harvest["drawdown_pct"], "exposure": with_harvest["exposure_pct"],
         "closed": with_harvest["closed"], "payoff": with_harvest["mean_payoff_thb"] or 0.0}
    return judge(h, bench_ret, bench_dd), judge(sold_hold(plain, picked, dates, costs), bench_ret, bench_dd), plain["return_pct"]


def real_windows(frames, index, costs, seed):
    rng = np.random.default_rng(seed)
    starts = rng.choice(np.arange(21, len(index) - DAYS + 1), RUNS, replace=False)
    out = []
    for start in sorted(int(s) for s in starts):
        dates = index.index[start : start + DAYS]
        names, sleeve = choose(frames, start - 1, index.index[start - 1].date(), costs)
        bench = index.loc[dates]
        out.append(play(frames, dates, names, sleeve, float(bench["Open"].iat[0]), bench["Close"].tolist(), costs))
    return out


def simulated_markets(frames, index, costs, seed):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2026-12-17", periods=DAYS)
    full = {name for name, frame in frames.items() if frame["Close"].notna().all() and frame["Open"].notna().all() and frame["High"].notna().all()}
    names, sleeve = choose(frames, len(index) - 1, dates[0].date(), costs, allowed=full)
    all_frames = {**{n: frames[n] for n in names}, "__SET50__": index}
    ratios = {}
    for name, frame in all_frames.items():
        previous = frame["Close"].shift(1).to_numpy()
        ratios[name] = (frame["Open"].to_numpy() / previous, frame["High"].to_numpy() / previous, frame["Close"].to_numpy() / previous)
    out = []
    for _ in range(RUNS):
        starts = rng.integers(1, len(index) - BLOCK + 1, DAYS // BLOCK)
        days = np.concatenate([np.arange(s, s + BLOCK) for s in starts])
        paths = {}
        for name, frame in all_frames.items():
            opens, highs, closes = (ratio[days] for ratio in ratios[name])
            close = float(frame["Close"].iat[-1]) * np.cumprod(closes)
            previous = np.r_[float(frame["Close"].iat[-1]), close[:-1]]
            paths[name] = pd.DataFrame({"Open": previous * opens, "High": previous * highs, "Close": close}, index=dates)
        bench = paths.pop("__SET50__")
        out.append(play(paths, dates, names, sleeve, float(bench["Open"].iat[0]), bench["Close"].tolist(), costs))
    return out


def summary(rows, name):
    frame = pd.DataFrame(rows)
    return {"Version": name, "Win": int(frame["win"].sum()), "Lose": int((frame["ret"] < 0).sum()), "Beat SET50": int(frame["beat"].sum()),
            "Qualifies": int(frame["qualifies"].sum()), "Alpha-ok": int(frame["alpha"].sum()),
            "Median %": frame["ret"].median(), "Worst 5%": frame["ret"].quantile(.05), "Worst": frame["ret"].min(),
            "Best": frame["ret"].max(), "Med DD %": frame["dd"].median()}


def report(title, results):
    harvest_rows = [r[0] for r in results]
    hold_rows = [r[1] for r in results]
    set50 = pd.Series([r[0]["set50"] for r in results])
    print(f"\n{title} ({len(results)} contests)")
    table = pd.DataFrame([summary(harvest_rows, "Harvest"), summary(hold_rows, "Plain hold, sold at end")])
    print(table.round(2).to_string(index=False))
    print(f"SET50: up {(set50 > 0).sum()}, down {(set50 < 0).sum()}, median {set50.median():.2f}%, worst {set50.min():.2f}%, best {set50.max():.2f}%")
    gap = pd.Series([r[0]["ret"] - r[2] for r in results])
    print(f"Harvest minus the same hold left open: median {gap.median():+.3f} pts, mean {gap.mean():+.3f}, Harvest ahead {(gap > 0).sum()} of {len(gap)}")
    frame = pd.DataFrame(harvest_rows).assign(kind=lambda f: np.where(f["set50"] > 3, "Bull", np.where(f["set50"] < -3, "Bear", "Flat")))
    print("Harvest by market:", {k: f"{len(p)} contests, {int(p['win'].sum())} wins, {int(p['qualifies'].sum())} qualify, {int(p['alpha'].sum())} alpha-ok"
                                 for k, p in frame.groupby("kind")})


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 220)
    from tradeSim.CommissionService import commissionService as costs
    harvest.Costs = costs
    frames, index = load()

    real = real_windows(frames, index, costs, SEED)
    simulated = simulated_markets(frames, index, costs, SEED)
    report("SET A: real past 20-day windows", real)
    report("SET B: simulated markets from 6 Nov prices", simulated)
    pd.DataFrame([r[0] for r in real]).round(4).to_csv(ROOT / "research" / "monte_carlo_real_harvest.csv", index=False)
    pd.DataFrame([r[0] for r in simulated]).round(4).to_csv(ROOT / "research" / "monte_carlo_simulated_harvest.csv", index=False)

    print("\nStability, Harvest with other random seeds (wins / qualifies / alpha-ok of 100):")
    for label, runner in (("Real", real_windows), ("Simulated", simulated_markets)):
        cells = []
        for seed in EXTRA_SEEDS:
            rows = pd.DataFrame([r[0] for r in runner(frames, index, costs, seed)])
            cells.append(f"{int(rows['win'].sum())}/{int(rows['qualifies'].sum())}/{int(rows['alpha'].sum())}")
        print(f"  {label}: " + "  ".join(cells))


if __name__ == "__main__":
    main()
