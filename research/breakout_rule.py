"""Breakout Rule v1: can a breakout-led portfolio pass KGI's rules without Harvest?

RULES, fixed BEFORE this script was run:
1. Core: 55% in the 10 lowest 120-day-beta stocks, equal weight, needing 120-day beta below 1.0 and 250-day beta below 1.2.
   Caps: BANK + FIN at most 3, oil-linked at most 2, any other sector at most 2. The core is held and never sold.
2. Breakout trades: stocks outside the core, up to 8 at once, 3% each, highest volume ratio first.
3. Entry: close above the prior 20-day High and volume at least 1.5x its 20-day average. Buy at the next close.
   Four variants are tested: with or without ADX(14) >= 20 and +DI above -DI, and a 5-day or 10-day maximum hold.
4. Exit: next close after a close below the signal day's Low, or at the maximum hold, win or lose. Trades still open at the end stay open.
5. This never chooses trades to close by their profit, so it does not rely on KGI's answer to question 9.
Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table.

GATES, also fixed first. A variant must meet all of them:
- Qualifies in at least 50% of contests before Oct 2025, from Oct 2025, and Recession starts.
- Median return at least that of a 55% equal-weight basket of all liquid stocks sold on the last day, in both halves.
- Beats SET50 in at least 50% of all contests.
These contests shaped our ideas, so passing is not proof. The real test is data after 6 Nov 2026.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\breakout_rule.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as star
from staircase_grid import Market
from trigger_test import indicators
from year_test import Data

SPLIT = "2025-10-01"
VARIANTS = {"B+V, 10d": (False, 10), "B+V, 5d": (False, 5), "B+V+ADX, 10d": (True, 10), "B+V+ADX, 5d": (True, 5)}


def low_beta_plan(book, pos):
    names = book.universe(pos)
    short, long = book.beta(pos, 120), book.beta(pos, 250)
    ordered = short.reindex(names).dropna().sort_values()
    core = book.capped([s for s in ordered.index if ordered[s] < 1.0 and long.get(s, 9) < 1.2])
    return {"mode": book.data.regime(pos), "core": core, "size": 0.55, "sleeve": set(), "liquid": names}


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    star.BET_SIZE, star.MAX_BETS = 0.03, 8
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = star.Rulebook(data, frames, costs)
    with_volume, with_adx, ratio, low = {}, {}, {}, {}
    for symbol, frame in frames.items():
        table = indicators(frame)
        seen = np.cumsum(frame["Close"].notna().to_numpy()) >= 120
        base = table["breakout"].fillna(False) & table["volume"].fillna(False)
        with_volume[symbol] = base.to_numpy(dtype=bool) & seen
        with_adx[symbol] = (base & table["adx_trend"].fillna(False)).to_numpy(dtype=bool) & seen
        ratio[symbol] = table["VolRatio"].fillna(0).to_numpy(dtype=float)
        low[symbol] = frame["Low"].to_numpy(dtype=float)

    rows = []
    for ws in range(121, len(index) - mc.DAYS + 1):
        plan = low_beta_plan(book, ws - 1)
        for name, (adx, hold) in VARIANTS.items():
            star.HOLD = hold
            result, _ = star.run(market, with_adx if adx else with_volume, ratio, low, ws, mc.DAYS, plan, "B", sell_last=False)
            rows.append({**result, "Version": name, "Mode": plan["mode"], "Start": data.dates[ws]})
        basket, _ = star.run(market, with_volume, ratio, low, ws, mc.DAYS, plan, "B", use_bets=False, core_override=plan["liquid"])
        rows.append({**basket, "Version": "Basket, sold at end", "Mode": plan["mode"], "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "breakout_rule_contests.csv", index=False)
    order = [*VARIANTS, "Basket, sold at end"]
    views = {"ALL CONTESTS": table, "BEFORE OCT 2025": table[table["Start"] < SPLIT], "FROM OCT 2025": table[table["Start"] >= SPLIT],
             "RECESSION STARTS": table[table["Mode"] == "Recession"]}
    for title, part in views.items():
        print(f"\n{title}")
        print(part.groupby("Version").apply(star.stats, include_groups=False).reindex(order).round(2).to_string())

    print("\nGATES")
    for name in VARIANTS:
        pick = lambda view, version: views[view][views[view]["Version"] == version]
        checks = {}
        for view in ("BEFORE OCT 2025", "FROM OCT 2025", "RECESSION STARTS"):
            value = pick(view, name)["qualifies"].mean() * 100
            checks[f"Qualifies >= 50%: {view} ({value:.1f}%)"] = value >= 50
        for view in ("BEFORE OCT 2025", "FROM OCT 2025"):
            a, b = pick(view, name)["ret"].median(), pick(view, "Basket, sold at end")["ret"].median()
            checks[f"Median >= basket: {view} ({a:.2f} vs {b:.2f})"] = a >= b
        value = pick("ALL CONTESTS", name)["beat"].mean() * 100
        checks[f"Beats SET50 >= 50% ({value:.1f}%)"] = value >= 50
        print(name, "PASS" if all(checks.values()) else "FAIL")
        for label, passed in checks.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {label}")

    now = low_beta_plan(book, len(index) - 1)
    print("\nCore from the 6 Nov close:", " ".join(now["core"]))


if __name__ == "__main__":
    main()
