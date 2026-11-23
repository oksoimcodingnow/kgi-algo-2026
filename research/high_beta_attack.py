"""High-beta Attack, used only after a rising market.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Mode, from the close before the contest, with no switching during it:
    SET50 63-day change above +5% (Abundance) = Attack. Otherwise = Defensive.
- Defensive (also the control in every contest): every liquid stock, equal weight, 60%.
- High-beta Attack: the 10 highest 120-day betas, equal weight.
  Caps: BANK + FIN at most 3, oil-linked at most 2, any other sector at most 2.
  Invested share = 1.10 / the 10 stocks' average beta, kept between 55% and 90%.
- Reference: the earlier momentum Attack at 90%, used in the same Abundance contests.
- Exit A (only if KGI allows it): Harvest on the 8 cheapest stocks. Exit B (if KGI says no): sell everything on the last day.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table. Whole 100-share lots.

GATES for High-beta two-mode, also fixed first:
- Qualifies in at least 90% of contests before Oct 2025, from Oct 2025 and Abundance starts (Exit B: at least 50%).
- Median return at least the control's in both halves.
- Best Alpha chance above the control's in both halves.
This reuses history that shaped the idea, so passing is not proof. The real test is data after 6 Nov 2026.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\high_beta_attack.py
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
TARGET_BETA = 1.10
MIN_SIZE, MAX_SIZE = 0.55, 0.90
MAIN = "High-beta two-mode"


def high_beta_plan(book, pos, mode):
    names = book.universe(pos)
    betas = book.beta(pos, 120).reindex(names).dropna().sort_values(ascending=False)
    core = book.capped(list(betas.index))
    average = float(betas[core].mean())
    size = min(MAX_SIZE, max(MIN_SIZE, TARGET_BETA / average))
    return make_plan(book, pos, core, size, mode), average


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

    rows, sizes = [], []
    for ws in range(121, len(index) - mc.DAYS + 1):
        mode, defensive, momentum = plans(book, ws - 1)
        high, average = high_beta_plan(book, ws - 1, mode)
        if mode == "Abundance":
            sizes.append((high["size"], average))
        for style in ("A", "B"):
            safe, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, defensive, style, use_bets=False)
            if mode == "Abundance":
                bold, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, high, style, use_bets=False)
                ref, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, momentum, style, use_bets=False)
            else:
                bold, ref = safe, safe
            for name, result in (("Defensive", safe), (MAIN, bold), ("Momentum two-mode", ref)):
                rows.append({**result, "Version": name, "Exit": style, "Mode": mode, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "high_beta_attack_contests.csv", index=False)
    used = np.array(sizes)
    print(f"Abundance contests {len(used)}: invested median {100 * np.median(used[:, 0]):.1f}%, range {100 * used[:, 0].min():.1f}-{100 * used[:, 0].max():.1f}%, "
          f"average beta median {np.median(used[:, 1]):.2f}")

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

    pos = len(index) - 1
    mode = data.regime(pos)
    plan, average = high_beta_plan(book, pos, mode)
    print(f"\nFROM THE 6 NOV CLOSE: {mode}, so the plan runs", "Attack" if mode == "Abundance" else "Defensive")
    print(f"High-beta list for reference, average beta {average:.2f}, would invest {100 * plan['size']:.1f}%:", " ".join(plan["core"]))


if __name__ == "__main__":
    main()
