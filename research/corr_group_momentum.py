"""Does momentum in groups of highly correlated stocks tell us which groups lead next?

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Every 20 trading days, use only the past 120 days. Remove the market by subtracting the average stock's daily return.
- Build 10 groups: start with each stock alone and keep merging the two groups with the highest average correlation.
  A stock needs at least 100 days of data. A group needs at least 2 stocks with prices that day.
- Momentum, next-20-day return and PASS rule are the same as sector_momentum.py:
  the top 3 groups beat the all-group average in at least 55% of start days and by a median of at least +0.5 points,
  both before Oct 2025 and from Oct 2025. This is a signal check, before trading costs.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\corr_group_momentum.py
"""
import json
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
from sector_momentum import HORIZON, SPLIT, TOP, summary
from year_test import Data

GROUPS = 10
WINDOW = 120


def build_groups(returns):
    usable = returns.columns[returns.notna().sum() >= 100]
    past = returns[usable]
    corr = past.sub(past.mean(axis=1), axis=0).corr().fillna(0.0).to_numpy()
    groups = [[i] for i in range(len(usable))]
    while len(groups) > GROUPS:
        best, pair = -9.0, None
        for a in range(len(groups)):
            for b in range(a + 1, len(groups)):
                value = corr[np.ix_(groups[a], groups[b])].mean()
                if value > best:
                    best, pair = value, (a, b)
        a, b = pair
        groups[a] += groups.pop(b)
    return [[usable[i] for i in group] for group in groups]


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 220)
    frames, index = mc.load()
    data = Data()
    sectors = json.loads((mc.ROOT / "tradesim" / "strategy" / "practice_bot.json").read_text(encoding="utf-8"))["sectors"]
    names = [s for s in sectors if s in frames and s != "MRDIYT"]
    close = pd.DataFrame({s: frames[s]["Close"] for s in names}).reindex(index.index)
    opened = pd.DataFrame({s: frames[s]["Open"] for s in names}).reindex(index.index)
    returns = close.pct_change(fill_method=None)
    momentum = close.shift(5) / close.shift(63) - 1
    forward = (close.shift(-HORIZON) / opened.shift(-1) - 1) * 100

    rows, groups = [], []
    for pos in range(120, len(index) - HORIZON):
        if (pos - 120) % HORIZON == 0:
            groups = build_groups(returns.iloc[pos - WINDOW + 1 : pos + 1])
        scored = []
        for group in groups:
            now, ahead = momentum.iloc[pos][group].dropna(), forward.iloc[pos][group].dropna()
            if len(now) >= 2 and len(ahead) >= 2:
                scored.append((float(now.mean()), float(ahead.mean())))
        if len(scored) < 6:
            continue
        scored.sort(reverse=True)
        ahead = np.array([item[1] for item in scored])
        top, bottom, average = ahead[:TOP].mean(), ahead[-TOP:].mean(), ahead.mean()
        rank = pd.Series([item[0] for item in scored]).rank().corr(pd.Series(ahead).rank())
        rows.append({"Start": data.dates[pos], "Mode": data.regime(pos), "top": top, "bottom": bottom, "all": average,
                     "lead": top - average, "win": top > average, "rank_ic": rank})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "corr_group_momentum_days.csv", index=False)
    views = {"ALL": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT],
             "RECESSION": table[table["Mode"] == "Recession"], "NORMAL": table[table["Mode"] == "Normal"], "ABUNDANCE": table[table["Mode"] == "Abundance"],
             "ONE START EVERY 20 DAYS": table.iloc[::HORIZON]}
    print(pd.DataFrame({name: summary(part) for name, part in views.items()}).T.round(2).to_string())
    print(f"\nAverage rank match with the next 20 days (0 = none, 1 = perfect): {table['rank_ic'].mean():.3f}")
    checks = {}
    for name in ("BEFORE OCT 2025", "FROM OCT 2025"):
        part = views[name]
        checks[f"Top 3 lead >= 55%: {name} ({part['win'].mean() * 100:.1f}%)"] = part["win"].mean() >= 0.55
        checks[f"Median lead >= 0.5 pts: {name} ({part['lead'].median():.2f})"] = part["lead"].median() >= 0.5
    print("\nPASS RULE")
    for label, passed in checks.items():
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
    print("  RESULT:", "PASS" if all(checks.values()) else "FAIL")

    pos = len(index) - 1
    latest = build_groups(returns.iloc[pos - WINDOW + 1 : pos + 1])
    ranked = sorted(((float(momentum.iloc[pos][g].mean()) * 100, sorted(g)) for g in latest if len(g) >= 2), reverse=True)
    print(f"\nCORRELATION GROUPS AT {data.dates[pos]} (momentum %, stocks)")
    for value, group in ranked:
        print(f"{value:7.2f}  {' '.join(group)}")


if __name__ == "__main__":
    main()
