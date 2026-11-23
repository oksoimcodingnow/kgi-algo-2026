"""Defensive basket without the 10 highest-beta stocks.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Control: every liquid stock, equal weight, 60%.
- Test: the same, minus the 10 highest 120-day betas at the close before the contest. Only the cutoff of 10 is tested.
- Exit A (only if KGI allows it): Harvest on the 8 cheapest stocks. Exit B (if KGI says no): sell everything on the last day.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table. Whole 100-share lots.

GATES, also fixed first:
- Qualifies in at least 90% of contests before Oct 2025, from Oct 2025 and Recession starts (Exit B: at least 50%).
- Median return at least the control's in all three groups.
- Beats SET50 at least as often as the control overall.
- Median return at least the control's in more than half of the separate Recession episodes.
The idea came from the rebound test on the same history, so passing is not proof. The real test is data after 6 Nov 2026.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\low_beta_basket.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from rebound_test import plan_for
from staircase_grid import Market
from year_test import Data

SPLIT = "2025-10-01"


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

    rows, episode, previous = [], 0, None
    for ws in range(121, len(index) - mc.DAYS + 1):
        mode = data.regime(ws - 1)
        if mode == "Recession":
            episode += previous != ws - 1
            previous = ws
        control, _, _ = plan_for(book, ws - 1, False)
        test, _, _ = plan_for(book, ws - 1, True)
        for style in ("A", "B"):
            for name, plan in (("Control", control), ("No top 10 beta", test)):
                result, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, style, use_bets=False)
                rows.append({**result, "Version": name, "Exit": style, "Mode": mode, "Episode": episode if mode == "Recession" else 0, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "low_beta_basket_contests.csv", index=False)

    views = {"ALL CONTESTS": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT],
             "RECESSION STARTS": table[table["Mode"] == "Recession"], "NORMAL STARTS": table[table["Mode"] == "Normal"],
             "ABUNDANCE STARTS": table[table["Mode"] == "Abundance"]}
    for title, part in views.items():
        print(f"\n{title}")
        print(part.groupby(["Exit", "Version"], sort=False).apply(sp.stats, include_groups=False).round(2).to_string())

    print("\nGATES")
    for style, floor in (("A", 90), ("B", 50)):
        checks = {}
        for name in ("BEFORE OCT 2025", "FROM OCT 2025", "RECESSION STARTS"):
            part = views[name][views[name]["Exit"] == style]
            new, old = part[part["Version"] == "No top 10 beta"], part[part["Version"] == "Control"]
            value = new["qualifies"].mean() * 100
            checks[f"Qualifies >= {floor}%: {name} ({value:.1f}%)"] = value >= floor
            a, b = new["ret"].median(), old["ret"].median()
            checks[f"Median >= control: {name} ({a:.2f} vs {b:.2f})"] = a >= b
        part = table[table["Exit"] == style]
        new, old = part[part["Version"] == "No top 10 beta"], part[part["Version"] == "Control"]
        a, b = new["beat"].mean() * 100, old["beat"].mean() * 100
        checks[f"Beats SET50 >= control ({a:.1f}% vs {b:.1f}%)"] = a >= b
        down = views["RECESSION STARTS"]
        down = down[down["Exit"] == style]
        first = down[down["Version"] == "No top 10 beta"].groupby("Episode")["ret"].median()
        second = down[down["Version"] == "Control"].groupby("Episode")["ret"].median()
        better = int((first >= second).sum())
        checks[f"At least as good in over half of episodes ({better} of {len(first)})"] = better > len(first) / 2
        print(f"Exit {style}")
        for label, passed in checks.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {label}")
        print("  RESULT:", "PASS" if all(checks.values()) else "FAIL")

    plan, removed, _ = plan_for(book, len(index) - 1, True)
    print(f"\nFROM THE 6 NOV CLOSE: {len(plan['core'])} stocks kept, removed:", " ".join(removed))
    print("Kept:", " ".join(plan["core"]))


if __name__ == "__main__":
    main()
