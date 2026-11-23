"""Does a sector's past momentum tell us which sectors lead next?

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Groups: the sectors in practice_bot.json, with BANK + FIN together and oil-linked stocks (PTT PTTEP OR TOP BCP PTTGC IVL) together.
  MRDIYT is left out. A group needs at least 2 stocks with prices that day.
- Momentum: each group's equal-weight return from 63 to 5 days ago, known at that day's close.
- Next 20 days: each group's equal-weight return from the next open to the close 20 trading days after the signal day.
- Test: the 3 strongest groups against the average of all groups. This is a signal check, before trading costs.

PASS, also fixed first:
- The top 3 beat the all-group average in at least 55% of start days, both before Oct 2025 and from Oct 2025.
- Their median lead is at least +0.5 points in both periods.
Start days overlap, so a separate count uses one start every 20 days.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\sector_momentum.py
"""
import json
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
from year_test import Data

OIL = {"PTT", "PTTEP", "OR", "TOP", "BCP", "PTTGC", "IVL"}
SPLIT = "2025-10-01"
HORIZON = 20
TOP = 3


def group_of(symbol, sector):
    if symbol in OIL:
        return "OIL"
    return "FIN" if sector in ("BANK", "FIN") else sector


def by_group(values, groups):
    table = values.T.groupby(groups).mean().T
    counts = values.notna().T.groupby(groups).sum().T
    return table.where(counts >= 2)


def summary(frame):
    return pd.Series({"Starts": len(frame), "Top 3 lead %": frame["win"].mean() * 100, "Median lead pts": frame["lead"].median(),
                      "Top 3 median %": frame["top"].median(), "All median %": frame["all"].median(), "Bottom 3 median %": frame["bottom"].median()})


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 220)
    frames, index = mc.load()
    data = Data()
    sectors = json.loads((mc.ROOT / "tradesim" / "strategy" / "practice_bot.json").read_text(encoding="utf-8"))["sectors"]
    names = [s for s in sectors if s in frames and s != "MRDIYT"]
    groups = pd.Series({s: group_of(s, sectors[s]) for s in names})
    close = pd.DataFrame({s: frames[s]["Close"] for s in names}).reindex(index.index)
    opened = pd.DataFrame({s: frames[s]["Open"] for s in names}).reindex(index.index)
    momentum = by_group(close.shift(5) / close.shift(63) - 1, groups)
    forward = by_group(close.shift(-HORIZON) / opened.shift(-1) - 1, groups) * 100

    rows = []
    for pos in range(120, len(index) - HORIZON):
        rank = momentum.iloc[pos].dropna().sort_values(ascending=False)
        ahead = forward.iloc[pos].reindex(rank.index).dropna()
        rank = rank.reindex(ahead.index)
        if len(rank) < 6:
            continue
        top, bottom = ahead.iloc[:TOP].mean(), ahead.iloc[-TOP:].mean()
        rows.append({"pos": pos, "Start": data.dates[pos], "Mode": data.regime(pos), "top": top, "bottom": bottom, "all": ahead.mean(),
                     "lead": top - ahead.mean(), "win": top > ahead.mean(), "rank_ic": rank.rank().corr(ahead.rank())})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "sector_momentum_days.csv", index=False)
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

    latest = momentum.iloc[-1].dropna().sort_values(ascending=False) * 100
    print(f"\nSECTOR MOMENTUM AT {data.dates[len(index) - 1]} (63 to 5 days ago, %)")
    print(latest.round(2).to_string())


if __name__ == "__main__":
    main()
