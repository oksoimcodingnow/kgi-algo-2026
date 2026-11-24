"""Market-adjusted momentum at 60%.

RULES, fixed BEFORE this script was run. Do not tune them on these results. Only this one version is tested.
- Beta: each stock against SET50 over the last 120 trading days, known at the close before the contest.
- Score: sum of (stock return - beta x SET50 return) from 63 to 5 trading days ago.
- Hold the 10 highest scores among liquid stocks, with the usual sector caps, equal weight, 60% invested. No switching.
- Control: Defensive, every liquid stock at 60%.
- Exit A: Harvest (only if KGI allows it). Exit B: sell everything on the last day, shown for information.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table. Whole 100-share lots.

GATES for Exit A, also fixed first, before Oct 2025 and from Oct 2025:
- Qualifies in at least 90% of contests.
- Median return at least the control's.
- Best Alpha chance above the control's.
Then one look at 2-23 Nov: return above Defensive's. That is a single period and cannot prove the idea alone.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\residual_momentum.py <scratch folder with November prices>
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from regime_study import LOOKBACK
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

SPLIT = "2025-10-01"
MAIN = "Market-adjusted"


def pick(book, pos):
    names = book.universe(pos)
    beta = book.beta(pos, 120)
    window = book.data.returns.iloc[pos - LOOKBACK + 1 : pos - 4]
    market = book.data.market.iloc[pos - LOOKBACK + 1 : pos - 4]
    score = {s: float((window[s] - beta[s] * market).sum()) for s in names if s in beta.index and np.isfinite(beta[s]) and window[s].notna().sum() >= 50}
    return book.capped(sorted(score, key=lambda s: (-score[s], s)))


def setup(costs):
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}
    return frames, index, data, market, book, empty


def main():
    scratch = Path(sys.argv[1]).resolve()
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    _, index, data, market, book, empty = setup(costs)

    rows = []
    for ws in range(121, len(index) - mc.DAYS + 1):
        mode, defensive, _ = plans(book, ws - 1)
        adjusted = make_plan(book, ws - 1, pick(book, ws - 1), 0.60, mode)
        for style in ("A", "B"):
            for name, plan in (("Defensive", defensive), (MAIN, adjusted)):
                result, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, style, use_bets=False)
                rows.append({**result, "Version": name, "Exit": style, "Mode": mode, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "residual_momentum_contests.csv", index=False)
    views = {"ALL CONTESTS": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT]}
    for title, part in views.items():
        print(f"\n{title} ({part['Start'].nunique()} contests)")
        print(part.groupby(["Exit", "Version"], sort=False).apply(sp.stats, include_groups=False).round(2).to_string())

    print("\nGATES, Exit A")
    checks = {}
    for name in ("BEFORE OCT 2025", "FROM OCT 2025"):
        part = views[name][views[name]["Exit"] == "A"]
        new, old = part[part["Version"] == MAIN], part[part["Version"] == "Defensive"]
        value = new["qualifies"].mean() * 100
        checks[f"Qualifies >= 90%: {name} ({value:.1f}%)"] = value >= 90
        a, b = new["ret"].median(), old["ret"].median()
        checks[f"Median >= control: {name} ({a:.2f} vs {b:.2f})"] = a >= b
        a, b = new["alpha"].mean() * 100, old["alpha"].mean() * 100
        checks[f"Alpha > control: {name} ({a:.1f}% vs {b:.1f}%)"] = a > b
    for label, passed in checks.items():
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
    print("  RESULT:", "PASS" if all(checks.values()) else "FAIL")

    os.chdir(scratch)
    _, index, data, market, book, empty = setup(costs)
    ws = data.dates.index("2026-11-02")
    mode, defensive, _ = plans(book, ws - 1)
    adjusted = make_plan(book, ws - 1, pick(book, ws - 1), 0.60, mode)
    print(f"\n2-{data.dates[-1][-2:]} NOV (public daily prices, estimated SET50 path). 30 Oct reading: {mode}")
    print("Stocks:", " ".join(adjusted["core"]))
    out = []
    for style in ("A", "B"):
        for name, plan in (("Defensive", defensive), (MAIN, adjusted)):
            result, _ = sp.run(market, empty, empty, empty, ws, len(index) - ws, plan, style, use_bets=False)
            out.append({"Version": name, "Exit": style, **{k: result[k] for k in ("ret", "set50", "dd", "exposure", "trades", "qualifies")}})
    print(pd.DataFrame(out).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
