"""Riskier versions for contests that start after a flat or falling market (Normal or Recession reading).

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Only contests whose start reads Normal or Recession. Picks from the close before the start, no switching, Harvest on.
- Control: Defensive (every liquid stock, 60%), which is what our submitted file runs in these markets.
- Momentum 10 at 90%: the 10 strongest stocks (63 to 5 days ago), sector caps.
- Momentum 5 at 90%: the 5 strongest, sector caps.
- Low beta 5 at 90%: the 5 lowest 120-day betas, sector caps.
- Strong 20 days, 5 at 90%: the 5 strongest over the last 20 days, sector caps.
- Prize chance = qualifies, return at least 0, and at least 2 points above SET50.

GATES, also fixed first. A version passes only if, before Oct 2025 and from Oct 2025:
- prize chance is at least 3% and above the control's, and
- it qualifies in at least 85% of contests.
If more than one passes, the highest overall prize chance is preferred. These starts overlap, so treat small gaps as noise.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\risk_up.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from regime_study import LOOKBACK
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

SPLIT = "2025-10-01"


def ranked(book, pos, score):
    names = book.universe(pos)
    return [s for s in sorted(names, key=lambda s: (score.get(s, np.nan) if np.isfinite(score.get(s, np.nan)) else -np.inf, s), reverse=True)]


def versions(book, pos, mode):
    prices = book.data.prices
    momentum = (prices.iloc[pos - 5] / prices.iloc[pos - LOOKBACK] - 1).to_dict()
    recent = (prices.iloc[pos] / prices.iloc[pos - 20] - 1).to_dict()
    low_beta = {s: -b for s, b in book.beta(pos, 120).items()}
    return {"Momentum 10 at 90%": make_plan(book, pos, book.capped(ranked(book, pos, momentum)), 0.90, mode),
            "Momentum 5 at 90%": make_plan(book, pos, book.capped(ranked(book, pos, momentum), 5), 0.90, mode),
            "Low beta 5 at 90%": make_plan(book, pos, book.capped(ranked(book, pos, low_beta), 5), 0.90, mode),
            "Strong 20 days, 5 at 90%": make_plan(book, pos, book.capped(ranked(book, pos, recent), 5), 0.90, mode)}


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 20)
    from tradeSim.CommissionService import commissionService as costs
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}

    rows = []
    for ws in range(121, len(index) - mc.DAYS + 1):
        mode, defensive, _ = plans(book, ws - 1)
        if mode == "Abundance":
            continue
        for name, plan in {"Defensive (control)": defensive, **versions(book, ws - 1, mode)}.items():
            result, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, "A", use_bets=False)
            rows.append({**result, "Version": name, "Mode": mode, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table["prize"] = table["qualifies"] & (table["ret"] >= 0) & (table["ret"] - table["set50"] >= 2)
    table.round(4).to_csv(mc.ROOT / "research" / "risk_up_contests.csv", index=False)

    def summary(part):
        return part.groupby("Version", sort=False).agg(N=("ret", "size"), Qualify=("qualifies", "mean"), Prize=("prize", "mean"),
                                                         AtZero=("ret", lambda r: (r >= 0).mean()), Median=("ret", "median"),
                                                         Worst5=("ret", lambda r: r.quantile(.05)), MedDD=("dd", "median"))
    views = {"ALL": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT],
             "RECESSION": table[table["Mode"] == "Recession"], "NORMAL": table[table["Mode"] == "Normal"]}
    for title, part in views.items():
        out = summary(part)
        out[["Qualify", "Prize", "AtZero"]] *= 100
        print(f"\n{title} ({part['Start'].nunique()} contests)\n{out.round(2).to_string()}")

    print("\nGATES")
    halves = {name: summary(views[name]) for name in ("BEFORE OCT 2025", "FROM OCT 2025")}
    passed = []
    for version in table["Version"].unique()[1:]:
        checks = []
        for name, out in halves.items():
            prize, control, qualify = out.loc[version, "Prize"] * 100, out.loc["Defensive (control)", "Prize"] * 100, out.loc[version, "Qualify"] * 100
            checks += [prize >= 3 and prize > control, qualify >= 85]
            print(f"  {version}, {name}: prize {prize:.1f}% (control {control:.1f}%), qualifies {qualify:.1f}%")
        print(f"  -> {version}: {'PASS' if all(checks) else 'FAIL'}")
        if all(checks):
            passed.append(version)
    print("RESULT:", ", ".join(passed) if passed else "no version passed")


if __name__ == "__main__":
    main()
