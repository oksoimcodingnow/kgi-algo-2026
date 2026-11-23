"""Two versions, chosen once from the close before the contest.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Defensive: every liquid stock, equal weight, 60% invested.
- Attack: the 10 strongest stocks by momentum (63 to 5 days ago), equal weight, 90% invested.
  Caps: BANK + FIN at most 3, oil-linked at most 2, any other sector at most 2.
- Two-mode: Defensive if SET50's 63-day change is below -5%, otherwise Attack. No switching during the contest.
- Exit A (only if KGI allows it): Harvest on the 8 cheapest stocks, +1%, at most 20 closed trades.
- Exit B (if KGI says no): no Harvest, everything is sold on the last day.
- Control: Defensive in every contest, with the same exit.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table. Whole 100-share lots.

GATES for Two-mode, also fixed first:
- Qualifies in at least 90% of contests before Oct 2025 and from Oct 2025 (Exit B: at least 50%).
- Median return at least the control's in both halves.
- Best Alpha chance above the control's in both halves.
These results reuse data that shaped the rules, so passing is not proof. The real test is data after 6 Nov 2026.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\two_mode.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from regime_study import LOOKBACK
from staircase_grid import Market, tick
from year_test import Data

SPLIT = "2025-10-01"
VERSIONS = ("Defensive", "Attack", "Two-mode")


def make_plan(book, pos, core, size, mode):
    prices = book.data.prices
    cheap = sorted(core, key=lambda s: tick(prices[s].iat[pos]) / prices[s].iat[pos])[:8]
    return {"mode": mode, "core": core, "size": size, "sleeve": set(cheap), "liquid": book.universe(pos)}


def plans(book, pos):
    mode = book.data.regime(pos)
    names = book.universe(pos)
    prices = book.data.prices
    score = prices.iloc[pos - 5] / prices.iloc[pos - LOOKBACK] - 1
    ranked = list(score[names].dropna().sort_values(ascending=False).index)
    return mode, make_plan(book, pos, sorted(names), 0.60, mode), make_plan(book, pos, book.capped(ranked), 0.90, mode)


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
        for style in ("A", "B"):
            safe, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, defensive, style, use_bets=False)
            bold, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, attack, style, use_bets=False)
            chosen = safe if mode == "Recession" else bold
            for name, result in zip(VERSIONS, (safe, bold, chosen)):
                rows.append({**result, "Version": name, "Exit": style, "Mode": mode, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "two_mode_contests.csv", index=False)

    views = {"ALL CONTESTS": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT],
             "RECESSION STARTS": table[table["Mode"] == "Recession"], "NORMAL STARTS": table[table["Mode"] == "Normal"],
             "ABUNDANCE STARTS": table[table["Mode"] == "Abundance"]}
    for title, part in views.items():
        print(f"\n{title}")
        print(part.groupby(["Exit", "Version"], sort=False).apply(sp.stats, include_groups=False).round(2).to_string())

    print("\nGATES")
    for style, floor in (("A", 90), ("B", 50)):
        checks = {}
        for name in ("BEFORE OCT 2025", "FROM OCT 2025"):
            part = views[name][views[name]["Exit"] == style]
            two, control = part[part["Version"] == "Two-mode"], part[part["Version"] == "Defensive"]
            value = two["qualifies"].mean() * 100
            checks[f"Qualifies >= {floor}%: {name} ({value:.1f}%)"] = value >= floor
            a, b = two["ret"].median(), control["ret"].median()
            checks[f"Median >= control: {name} ({a:.2f} vs {b:.2f})"] = a >= b
            a, b = two["alpha"].mean() * 100, control["alpha"].mean() * 100
            checks[f"Alpha > control: {name} ({a:.1f}% vs {b:.1f}%)"] = a > b
        print(f"Exit {style}")
        for label, passed in checks.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {label}")
        print("  RESULT:", "PASS" if all(checks.values()) else "FAIL")

    mode, _, attack = plans(book, len(index) - 1)
    print(f"\nFROM THE 6 NOV CLOSE: {mode}. Two-mode would run", "Defensive" if mode == "Recession" else "Attack")
    print("Attack stocks at that close, for reference:", " ".join(attack["core"]))


if __name__ == "__main__":
    main()
