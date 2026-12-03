r"""Econometrics on the submitted plan. Research only.

Plan D now: 5 lowest 120-day beta liquid SET50 stocks (caps 2 per sector, FIN 3, oil 1), 80%, Harvest 16 lots, +2%, cap 20.
OLS and Newey-West (HAC) standard errors are written out in numpy below (no statsmodels in KGI's environment).

RULES, fixed BEFORE this script was run. Do not tune them on these results.
Samples: every 5th start in all months 2010-2025 (20-day contests overlap 4 starts, so Newey-West lag 4), and every
start 10-24 December 2010-2025 (lag 10). Halves 2010-2017 and 2018-2025.

Test 1, Fama-MacBeth. At each start, across the liquid universe: 20-day return (close before the start to the close
on day 20) on beta (120 days), momentum (63 to 5 days back) and volatility (60-day st. dev.), each turned into a
z-score that day. Average the slopes over starts; t from Newey-West.
  LOW BETA PAYS if the beta slope is negative with t <= -2 in all months, and negative in both halves.

Test 2, predictive regression. Plan D's contest excess (return - SET50, points) on start conditions:
  SET50 63-day change (%), SET50 20-day volatility (daily %), average beta of D's picks, and gap = universe average
  beta - picks' average beta. Plain OLS with all four, Newey-West t.
  A condition PREDICTS if |t| >= 2 in all months and its slope has the same sign in both halves.

Test 3, only if something predicts. Fit test 2 on 2010-2017 starts (all months) only. In 2018-2025 December starts,
switch to Defensive (every liquid stock, 60%, same Harvest) when the fitted excess for D is below 0.
  GOOD if the switch rule's prize rate is at least 2 points above D and it qualifies at most 5 points less often.
Prize = qualifies, return at least 0, and at least 2 points above SET50.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe econ_check.py <folder used by december_backtest.py>
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build
from oil_cap_check import capped
from param_check import run
from risk_up import ranked
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

CONDITIONS = ["SET50 63d %", "SET50 vol %", "Picks beta", "Beta gap"]


def ols_nw(y, X, lag):
    """OLS slopes and Newey-West t-stats. X already holds a constant column."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    u = (y - X @ b)[:, None] * X
    S = u.T @ u
    for k in range(1, lag + 1):
        w = 1 - k / (lag + 1)
        G = u[k:].T @ u[:-k]
        S += w * (G + G.T)
    se = np.sqrt(np.diag(XtX_inv @ S @ XtX_inv))
    return b, b / se


def mean_nw(x, lag):
    b, t = ols_nw(x, np.ones((len(x), 1)), lag)
    return b[0], t[0]


def z(s):
    return (s - s.mean()) / s.std()


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 200)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    prices, close = data.prices, market.index["Close"].to_numpy(dtype=float)
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    samples = {"All months": (starts[::5], 4), "December": (december, 10)}

    # Test 1
    slopes = {}
    for sample, (chosen, lag) in samples.items():
        rows = []
        for ws in chosen:
            pos = ws - 1
            names = book.universe(pos)
            beta = book.beta(pos, 120).reindex(names)
            p = prices[names]
            fwd = p.iloc[pos + mc.DAYS] / p.iloc[pos] - 1
            mom = p.iloc[pos - 5] / p.iloc[pos - 63] - 1
            vol = p.iloc[pos - 60: pos + 1].pct_change().std()
            df = pd.DataFrame({"y": fwd * 100, "Beta": beta, "Momentum": mom, "Volatility": vol}).dropna()
            if len(df) < 15:
                continue
            X = np.column_stack([np.ones(len(df))] + [z(df[c]) for c in ("Beta", "Momentum", "Volatility")])
            b = np.linalg.lstsq(X, df["y"].to_numpy(), rcond=None)[0]
            rows.append({"Year": data.dates[ws][:4], "Beta": b[1], "Momentum": b[2], "Volatility": b[3]})
        slopes[sample] = (pd.DataFrame(rows), lag)
    print("TEST 1, Fama-MacBeth: average slope (20-day points per 1 st. dev.), Newey-West t")
    out = []
    for sample, (s, lag) in slopes.items():
        for c in ("Beta", "Momentum", "Volatility"):
            m, t = mean_nw(s[c].to_numpy(), lag)
            early, late = s[s.Year <= "2017"][c].mean(), s[s.Year > "2017"][c].mean()
            out.append({"Sample": sample, "Factor": c, "Slope": m, "t": t, "2010-17": early, "2018-25": late, "Starts": len(s)})
    t1 = pd.DataFrame(out)
    print(t1.round(3).to_string(index=False))
    b = t1[(t1.Sample == "All months") & (t1.Factor == "Beta")].iloc[0]
    pays = b.Slope < 0 and b.t <= -2 and b["2010-17"] < 0 and b["2018-25"] < 0
    print("Low beta pays:", "YES" if pays else "NO")

    # Test 2 (and data for test 3)
    rows = []
    for sample, (chosen, lag) in samples.items():
        for ws in chosen:
            pos, mode = ws - 1, plans(book, ws - 1)[0]
            names = book.universe(pos)
            beta = book.beta(pos, 120)
            core = capped(book, ranked(book, pos, {s: -v for s, v in beta.items()}), 1)
            r = run(market, ws, mc.DAYS, make_plan(book, pos, core, 0.80, mode), goal=2.0, split=16, cap=20)
            daily = np.diff(close[pos - 20: pos + 1]) / close[pos - 20: pos]
            rows.append({"Sample": sample, "ws": ws, "Year": data.dates[ws][:4], "Mode": mode, "Excess": r["ret"] - r["set50"],
                         "prize": r["qualifies"] and r["ret"] >= 0 and r["ret"] - r["set50"] >= 2, "qualifies": r["qualifies"],
                         "SET50 63d %": 100 * (close[pos] / close[pos - 63] - 1), "SET50 vol %": 100 * daily.std(),
                         "Picks beta": beta[core].mean(), "Beta gap": beta.reindex(names).mean() - beta[core].mean()})
    t = pd.DataFrame(rows)
    t.round(4).to_csv(mc.ROOT / "research" / "econ_check_contests.csv", index=False)
    print("Rows dropped for missing inputs:", int(t[CONDITIONS].isna().any(axis=1).sum()))
    t = t.dropna(subset=CONDITIONS)  # added after the first run: a missing SET50 or beta value broke the fit
    print("\nTEST 2, predictive regression of D's excess (points), Newey-West t")
    predicts = {}
    for sample, (_, lag) in samples.items():
        s = t[t.Sample == sample]
        X = np.column_stack([np.ones(len(s))] + [s[c] for c in CONDITIONS])
        b, tt = ols_nw(s["Excess"], X, lag)
        halves = [ols_nw(h["Excess"], np.column_stack([np.ones(len(h))] + [h[c] for c in CONDITIONS]), lag)[0]
                  for h in (s[s.Year <= "2017"], s[s.Year > "2017"])]
        r2 = 1 - np.var(s["Excess"] - X @ b) / np.var(s["Excess"])
        print(f"{sample}: N {len(s)}, R2 {r2:.3f}")
        for i, c in enumerate(CONDITIONS, 1):
            print(f"  {c:12s} slope {b[i]:+.3f}  t {tt[i]:+.2f}  halves {halves[0][i]:+.3f} / {halves[1][i]:+.3f}")
            if sample == "All months":
                predicts[c] = abs(tt[i]) >= 2 and np.sign(halves[0][i]) == np.sign(halves[1][i])
    found = [c for c, ok in predicts.items() if ok]
    print("Predicts:", found or "none")
    if not found:
        print("\nTEST 3 skipped: nothing predicts.")
        return

    # Test 3
    fit = t[(t.Sample == "All months") & (t.Year <= "2017")]
    b, _ = ols_nw(fit["Excess"], np.column_stack([np.ones(len(fit))] + [fit[c] for c in CONDITIONS]), 4)
    test = t[(t.Sample == "December") & (t.Year > "2017")].copy()
    test["Fitted"] = np.column_stack([np.ones(len(test))] + [test[c] for c in CONDITIONS]) @ b
    rule_prize, rule_q = [], []
    for _, row in test.iterrows():
        if row.Fitted >= 0:
            rule_prize.append(row.prize)
            rule_q.append(row.qualifies)
            continue
        pos = int(row.ws) - 1
        mode, defensive, _ = plans(book, pos)
        r = run(market, int(row.ws), mc.DAYS, defensive, goal=2.0, split=16, cap=20)
        rule_q.append(r["qualifies"])
        rule_prize.append(r["qualifies"] and r["ret"] >= 0 and r["ret"] - r["set50"] >= 2)
    d_p, d_q, s_p, s_q = test.prize.mean() * 100, test.qualifies.mean() * 100, np.mean(rule_prize) * 100, np.mean(rule_q) * 100
    print(f"\nTEST 3, December 2018-2025 ({len(test)} starts, switched {int((test.Fitted < 0).sum())}): "
          f"D prize {d_p:.1f} qualify {d_q:.1f}; switch rule prize {s_p:.1f} qualify {s_q:.1f}")
    print("GATE:", "GOOD" if s_p - d_p >= 2 and d_q - s_q <= 5 else "no gain; keep D")


if __name__ == "__main__":
    main()
