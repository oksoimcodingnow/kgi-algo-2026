"""Stochastic contest risk simulator. It estimates risk and does not predict direction.

Rules fixed BEFORE looking at results:
- Model for each stock's daily log return: beta x market return + the stock's own return. Expected return is ZERO.
- Volatility: EWMA with lambda 0.94 for the market and every stock's own return, updated along each simulated path.
- Shocks: filtered historical simulation. Past standardized shocks are redrawn by whole days, so fat tails, jumps and
  moves shared across stocks stay in the sample. Only data up to the decision date is used.
- Contest: 20 days, bought at the decision close, all sold at the last close, paying each stock's cost. This models hold-and-sell.
  Harvest changes which trades count, so for Harvest plans only the risk columns (return and drawdown) apply.
- Validation, walk-forward: every 5th trading day from 250 days of history, 1,000 paths, for the all-liquid basket at 60% and
  the Star core at 60%. Compare predicted probabilities with what happened.
- A prediction is useful only if its Brier score beats the past base rate (positive skill). The 5-95% return range should
  contain about 90% of real outcomes (accept 85-95%).
- Today's forecast: 10,000 paths from the 6 Nov 2026 close.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\risk_sim.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as star
from year_test import Data

LAMBDA = 0.94
DAYS = 20
SEED = 2026
HISTORY = 500
OUR_STOCKS = {"OSP": 12, "OR": 10, "TISCO": 11, "TU": 10, "BDMS": 7, "THAI": 3, "DELTA": 2}
METRICS = {"positive": "Finishes at 0 or better", "beat": "Beats SET50", "dd_ok": "Passes drawdown", "payoff_ok": "Average trade > 0",
           "qualifies": "Qualifies (hold and sell)"}


def ewma(series):
    """Variance forecast known before each day, plus the forecast for the next day."""
    values = series[:, None] if series.ndim == 1 else series
    current = np.empty(values.shape[1])
    for k in range(values.shape[1]):  # start each stock from its own first 20 real days, not from days before it listed
        real = values[np.isfinite(values[:, k]), k]
        current[k] = max(np.mean(real[:20] ** 2), 1e-6) if len(real) else 1e-4
    variance = np.empty_like(values)
    for t in range(len(values)):
        variance[t] = current
        seen = np.isfinite(values[t])
        current = np.where(seen, np.maximum(LAMBDA * current + (1 - LAMBDA) * np.nan_to_num(values[t]) ** 2, 1e-6), current)
    if series.ndim == 1:
        return variance[:, 0], float(current[0])
    return variance, current


def fit(stock_logs, market_logs, pos):
    first = max(1, pos - HISTORY + 1)
    stocks, market = stock_logs[first : pos + 1], market_logs[first : pos + 1]
    recent_s, recent_m = stocks[-120:], market[-120:]
    betas = np.zeros(stocks.shape[1])
    for k in range(stocks.shape[1]):
        ok = np.isfinite(recent_s[:, k]) & np.isfinite(recent_m)
        betas[k] = np.cov(recent_s[ok, k], recent_m[ok])[0, 1] / np.var(recent_m[ok], ddof=1) if ok.sum() >= 60 else 1.0
    own = stocks - betas * market[:, None]
    market_clean = np.nan_to_num(market)
    market_var, market_next = ewma(market_clean)
    own_var, own_next = ewma(own)
    return betas, market_clean / np.sqrt(market_var), np.nan_to_num(own) / np.sqrt(own_var), market_next, own_next


def simulate(model, paths, rng):
    betas, market_shock, own_shock, market_var, own_var = model
    picks = rng.integers(0, len(market_shock), (paths, DAYS))
    market_var = np.full(paths, market_var)
    own_var = np.tile(own_var, (paths, 1))
    market_sum = np.zeros(paths)
    stock_sum = np.zeros((paths, len(betas)))
    market_path = np.empty((paths, DAYS))
    stock_path = np.empty((paths, DAYS, len(betas)), dtype=np.float32)
    for t in range(DAYS):
        chosen = picks[:, t]
        market_return = np.sqrt(market_var) * market_shock[chosen]
        own_return = np.sqrt(own_var) * own_shock[chosen]
        market_sum += market_return
        stock_sum += betas * market_return[:, None] + own_return
        market_path[:, t], stock_path[:, t] = market_sum, stock_sum
        market_var = LAMBDA * market_var + (1 - LAMBDA) * market_return ** 2
        own_var = LAMBDA * own_var + (1 - LAMBDA) * own_return ** 2
    return market_path, stock_path


def drawdown(path):
    peak = np.maximum.accumulate(path, axis=1)
    return ((peak - path) / peak).max(axis=1)


def judge(market_path, stock_path, weights, half):
    value = weights * np.exp(stock_path)
    invested = value.sum(axis=2)
    cash = 1 - np.sum(weights * (1 + half))
    nav = cash + invested
    final = cash + np.sum(value[:, -1] * (1 - half), axis=1)
    nav[:, -1] = final
    exposure = invested / nav
    exposure[:, -1] = 0
    path = np.column_stack([np.ones(len(nav)), nav])
    bench = np.column_stack([np.ones(len(nav)), np.exp(market_path)])
    ret, bench_ret = final - 1, bench[:, -1] - 1
    dd, bench_dd = drawdown(path), drawdown(bench)
    profit = np.mean(value[:, -1] * (1 - half) - weights * (1 + half), axis=1)
    dd_ok = dd < 1.5 * bench_dd
    payoff_ok = profit > 0
    qualifies = dd_ok & payoff_ok & (exposure.mean(axis=1) >= 0.5) & (weights.size >= 5)
    return {"ret": ret * 100, "dd": dd * 100, "positive": ret >= 0, "beat": ret > bench_ret, "dd_ok": dd_ok,
            "payoff_ok": payoff_ok, "qualifies": qualifies}


def forecast(stock_logs, market_logs, columns, half_cost, pos, names, weights, paths, rng):
    where = [columns.index(s) for s in names]
    model = fit(stock_logs[:, where], market_logs, pos)
    market_path, stock_path = simulate(model, paths, rng)
    half = np.array([half_cost[s] for s in names])
    return judge(market_path, stock_path, np.asarray(weights, dtype=float), half)


def validate(data, book, stock_logs, market_logs, columns):
    rng = np.random.default_rng(SEED)
    rows = []
    for pos in range(250, len(data.dates) - DAYS, 5):
        plan = book.decide(pos)
        for label, names in (("All-liquid basket", plan["liquid"]), ("Star core", plan["core"])):
            weights = np.full(len(names), 0.60 / len(names))
            result = forecast(stock_logs, market_logs, columns, data.half_cost, pos, names, weights, 1000, rng)
            where = [columns.index(s) for s in names]
            real_s = np.nan_to_num(stock_logs[pos + 1 : pos + DAYS + 1, where]).cumsum(axis=0)[None]
            real_m = np.nan_to_num(market_logs[pos + 1 : pos + DAYS + 1]).cumsum()[None]
            real = judge(real_m, real_s, weights, np.array([data.half_cost[s] for s in names]))
            row = {"Portfolio": label, "Date": data.dates[pos], "Mode": plan["mode"], "Low": np.quantile(result["ret"], .05),
                   "High": np.quantile(result["ret"], .95), "DD95": np.quantile(result["dd"], .95), "Real ret": real["ret"][0], "Real DD": real["dd"][0]}
            for key in METRICS:
                row[f"p_{key}"], row[f"y_{key}"] = float(result[key].mean()), float(real[key][0])
            rows.append(row)
    return pd.DataFrame(rows)


def skill_table(frame):
    rows = []
    for label, part in frame.groupby("Portfolio", sort=False):
        part = part.reset_index(drop=True)
        for key, title in METRICS.items():
            outcome = part[f"y_{key}"].to_numpy()
            model = part[f"p_{key}"].to_numpy()
            base = np.array([outcome[: max(i - 3, 0)].mean() if i >= 8 else np.nan for i in range(len(part))])
            ok = np.isfinite(base)
            brier, reference = np.mean((model[ok] - outcome[ok]) ** 2), np.mean((base[ok] - outcome[ok]) ** 2)
            rows.append({"Portfolio": label, "Prediction": title, "Avg predicted %": model[ok].mean() * 100, "Actual %": outcome[ok].mean() * 100,
                         "Model Brier": brier, "Base-rate Brier": reference, "Skill %": (1 - brier / reference) * 100 if reference else np.nan})
    return pd.DataFrame(rows)


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    frames, _ = mc.load()
    data = Data()
    book = star.Rulebook(data, frames, costs)
    columns = list(data.returns.columns)
    stock_logs = np.log1p(data.returns.to_numpy(dtype=float))
    market_logs = np.log1p(data.market.to_numpy(dtype=float))

    checks = validate(data, book, stock_logs, market_logs, columns)
    checks.round(4).to_csv(mc.ROOT / "research" / "risk_sim_validation.csv", index=False)
    print(f"WALK-FORWARD VALIDATION: {checks['Date'].nunique()} decision dates")
    print(skill_table(checks).round(3).to_string(index=False))
    print("\nRange checks")
    for label, part in checks.groupby("Portfolio", sort=False):
        inside = ((part["Real ret"] >= part["Low"]) & (part["Real ret"] <= part["High"])).mean() * 100
        below = (part["Real DD"] <= part["DD95"]).mean() * 100
        print(f"  {label}: real return inside 5-95% range {inside:.1f}% (target 90), real drawdown under predicted 95th percentile {below:.1f}% (target 95)")
    calibration = checks[checks["Portfolio"] == "All-liquid basket"].copy()
    calibration["Bin"] = pd.cut(calibration["p_dd_ok"], [0, .7, .8, .9, .95, 1.0], include_lowest=True)
    print("\nDrawdown-pass calibration, all-liquid basket")
    print(calibration.groupby("Bin", observed=True).agg(N=("p_dd_ok", "size"), Predicted=("p_dd_ok", "mean"), Actual=("y_dd_ok", "mean")).round(3).to_string())

    pos = len(data.dates) - 1
    plan = book.decide(pos)
    variance, next_var = ewma(np.nan_to_num(market_logs[max(1, pos - HISTORY + 1) : pos + 1]))
    print(f"\nTODAY'S FORECAST from {data.dates[pos]}: label {plan['mode']}, SET50 daily volatility forecast {np.sqrt(next_var) * 100:.2f}% "
          f"(usual {np.sqrt(np.median(variance)) * 100:.2f}%)")
    rng = np.random.default_rng(SEED + 1)
    portfolios = {"All-liquid basket": {s: 1 for s in plan["liquid"]}, "Star core": {s: 1 for s in plan["core"]}, "Our 7 stocks": OUR_STOCKS}
    rows = []
    for label, shape in portfolios.items():
        names = list(shape)
        raw = np.array([shape[s] for s in names], dtype=float)
        for size in (0.55, 0.60, 0.75, 0.80):
            result = forecast(stock_logs, market_logs, columns, data.half_cost, pos, names, raw / raw.sum() * size, 10_000, rng)
            rows.append({"Portfolio": label, "Exposure %": int(size * 100), "P(0+)": result["positive"].mean() * 100, "P(beat)": result["beat"].mean() * 100,
                         "P(DD ok)": result["dd_ok"].mean() * 100, "P(avg trade>0)": result["payoff_ok"].mean() * 100, "P(qualify)": result["qualifies"].mean() * 100,
                         "Median %": np.median(result["ret"]), "Bad 5%": np.quantile(result["ret"], .05), "Good 95%": np.quantile(result["ret"], .95),
                         "DD 95th": np.quantile(result["dd"], .95)})
    today = pd.DataFrame(rows)
    today.round(2).to_csv(mc.ROOT / "research" / "risk_sim_today.csv", index=False)
    print(today.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
