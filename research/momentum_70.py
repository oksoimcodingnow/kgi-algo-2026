"""Momentum Attack at 70%, used only after a rising market.

RULES, fixed BEFORE this script was run. Do not tune them on these results. Only 70% is tested.
- SET50 63-day change above +5% (Abundance) = the 10 strongest momentum stocks (63 to 5 days ago), sector caps, 70% invested.
- Otherwise = Defensive: every liquid stock, equal weight, 60%. No switching during the contest.
- Control: Defensive in every contest. Reference: the same plan with momentum at 90%.
- Exit A (only if KGI allows it): Harvest on the 8 cheapest stocks. Exit B (if KGI says no): sell everything on the last day.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table. Whole 100-share lots.

GATES, also fixed first:
- Qualifies in at least 90% of contests before Oct 2025, from Oct 2025 and Abundance starts (Exit B: at least 50%).
- Median return at least the control's in both halves.
- Best Alpha chance above the control's in both halves.
This reuses history that shaped the idea, so passing is not proof. The real test is data after 6 Nov 2026.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\momentum_70.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

SPLIT = "2025-10-01"
MAIN = "Momentum 70%"


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}

    rows = []
    for ws in range(121, len(index) - mc.DAYS + 1):
        mode, defensive, attack = plans(book, ws - 1)
        lighter = make_plan(book, ws - 1, attack["core"], 0.70, mode)
        for style in ("A", "B"):
            safe, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, defensive, style, use_bets=False)
            if mode == "Abundance":
                seventy, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, lighter, style, use_bets=False)
                ninety, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, attack, style, use_bets=False)
            else:
                seventy, ninety = safe, safe
            for name, result in (("Defensive", safe), (MAIN, seventy), ("Momentum 90%", ninety)):
                rows.append({**result, "Version": name, "Exit": style, "Mode": mode, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "momentum_70_contests.csv", index=False)
    views = {"ALL CONTESTS": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT],
             "ABUNDANCE STARTS": table[table["Mode"] == "Abundance"]}
    for title, part in views.items():
        print(f"\n{title}")
        print(part.groupby(["Exit", "Version"], sort=False).apply(sp.stats, include_groups=False).round(2).to_string())

    print("\nGATES")
    for style, floor in (("A", 90), ("B", 50)):
        checks = {}
        for name in ("BEFORE OCT 2025", "FROM OCT 2025", "ABUNDANCE STARTS"):
            part = views[name][views[name]["Exit"] == style]
            new, old = part[part["Version"] == MAIN], part[part["Version"] == "Defensive"]
            value = new["qualifies"].mean() * 100
            checks[f"Qualifies >= {floor}%: {name} ({value:.1f}%)"] = value >= floor
            if name != "ABUNDANCE STARTS":
                a, b = new["ret"].median(), old["ret"].median()
                checks[f"Median >= control: {name} ({a:.2f} vs {b:.2f})"] = a >= b
                a, b = new["alpha"].mean() * 100, old["alpha"].mean() * 100
                checks[f"Alpha > control: {name} ({a:.1f}% vs {b:.1f}%)"] = a > b
        print(f"Exit {style}")
        for label, passed in checks.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {label}")
        print("  RESULT:", "PASS" if all(checks.values()) else "FAIL")


if __name__ == "__main__":
    main()
