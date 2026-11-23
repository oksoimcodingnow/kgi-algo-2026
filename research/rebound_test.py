"""Rebound bets inside a continuing Recession.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Contests: every real 20-day contest that starts in Recession (SET50 63-day change below -5%).
- Control: Defensive, every liquid stock, equal weight, 60%.
- Rebound version: the same 60% in every liquid stock except the 10 highest 120-day betas.
  When a trigger fires while SET50 is still in Recession, buy up to 3 of those 10 at the next close, 5% each, highest beta first.
  Sell at the next close after a close below the signal day's Low, or 10 days after entry.
- Triggers, all from data known at that day's close:
    Turn: SET50 made a 10-day closing low in the last 3 days and closed above yesterday's High.
    Reclaim: SET50 closed back above its 10-day average.
    Breadth: at least 80% of stocks rose today, after SET50 lost at least 3% over the previous 5 days.
- Exit A (only if KGI allows it): Harvest. Exit B (if KGI says no): sell everything on the last day.
- Costs: 0.168% per side plus 1 tick per side on the 16 Nov 2026 table. Whole 100-share lots.

GATES for each trigger, also fixed first:
- Qualifies in at least 90% of Recession contests with Harvest (at least 50% without).
- Median return and share beating SET50 both at least the control's.
- Median return at least the control's in more than half of the separate Recession episodes.
All Recession starts are before Oct 2025 and shaped earlier rules, so passing is not proof.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\rebound_test.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from staircase_grid import Market, tick
from year_test import Data

TRIGGERS = ("Turn", "Reclaim", "Breadth")
FORWARD = (5, 10)


def find_triggers(index, frames, data):
    close, high = index["Close"], index["High"]
    state = pd.Series(False, index=index.index)
    for pos in range(64, len(index)):
        state.iat[pos] = data.regime(pos) == "Recession"
    average = close.rolling(10).mean()
    turn = (close.rolling(3).min() <= close.rolling(10).min()) & (close > high.shift(1))
    reclaim = (close > average) & (close.shift(1) <= average.shift(1))
    moves = pd.DataFrame({s: f["Close"] for s, f in frames.items()}).reindex(index.index).diff()
    share = (moves > 0).sum(axis=1) / moves.notna().sum(axis=1).replace(0, np.nan)
    breadth = (share >= 0.80) & (close.shift(1) / close.shift(6) - 1 <= -0.03)
    return state, {name: (rule & state).to_numpy(dtype=bool) for name, rule in zip(TRIGGERS, (turn, reclaim, breadth))}


def forward_table(index, state, fired):
    opens, closes = index["Open"].to_numpy(dtype=float), index["Close"].to_numpy(dtype=float)
    rows = []
    groups = {"Any Recession day": state.to_numpy(dtype=bool), **fired}
    for name, mask in groups.items():
        row = {"Signal": name, "Days": int(mask.sum())}
        for days in FORWARD:
            spots = [t for t in np.flatnonzero(mask) if t + 1 + days <= len(index) - 1]
            values = np.array([100 * (closes[t + days + 1] / opens[t + 1] - 1) for t in spots])
            row[f"Median {days}d %"] = float(np.median(values)) if len(values) else np.nan
            row[f"Up {days}d %"] = float((values > 0).mean() * 100) if len(values) else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def plan_for(book, pos, rebound):
    names = sorted(book.universe(pos))
    betas = book.beta(pos, 120).reindex(names).dropna().sort_values(ascending=False)
    fast = list(betas.index[:10]) if rebound else []
    core = [s for s in names if s not in fast]
    prices = book.data.prices
    cheap = sorted(core, key=lambda s: tick(prices[s].iat[pos]) / prices[s].iat[pos])[:8]
    return {"mode": "Recession", "core": core, "size": 0.60, "sleeve": set(cheap), "liquid": names}, fast, betas


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    state, fired = find_triggers(index, frames, data)
    print("SET50 AFTER EACH SIGNAL (buy next open)")
    print(forward_table(index, state, fired).round(2).to_string(index=False))

    low = {s: f["Low"].to_numpy(dtype=float) for s, f in frames.items()}
    none = {s: np.zeros(len(index), dtype=bool) for s in frames}
    rows, episode, previous = [], 0, None
    for ws in range(121, len(index) - mc.DAYS + 1):
        if data.regime(ws - 1) != "Recession":
            continue
        episode += previous != ws - 1
        previous = ws
        control, _, _ = plan_for(book, ws - 1, False)
        rebound, fast, betas = plan_for(book, ws - 1, True)
        ratio = {s: np.full(len(index), float(betas.get(s, 0.0))) for s in frames}
        for style in ("A", "B"):
            result, _ = sp.run(market, none, ratio, low, ws, mc.DAYS, control, style, use_bets=False)
            rows.append({**result, "Version": "Control", "Exit": style, "Episode": episode, "Start": data.dates[ws]})
            for name in TRIGGERS:
                signals = {s: fired[name] if s in fast else none[s] for s in frames}
                result, _ = sp.run(market, signals, ratio, low, ws, mc.DAYS, rebound, style)
                rows.append({**result, "Version": name, "Exit": style, "Episode": episode, "Start": data.dates[ws]})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "rebound_contests.csv", index=False)
    print(f"\nRECESSION CONTESTS: {table['Start'].nunique()} from {episode} separate episodes")
    print(table.groupby(["Exit", "Version"], sort=False).apply(sp.stats, include_groups=False).round(2).to_string())

    print("\nGATES")
    for style, floor in (("A", 90), ("B", 50)):
        part = table[table["Exit"] == style]
        control = part[part["Version"] == "Control"]
        by_episode = control.groupby("Episode")["ret"].median()
        for name in TRIGGERS:
            test = part[part["Version"] == name]
            better = int((test.groupby("Episode")["ret"].median() >= by_episode).sum())
            checks = {f"Qualifies >= {floor}% ({test['qualifies'].mean() * 100:.1f}%)": test["qualifies"].mean() * 100 >= floor,
                      f"Median >= control ({test['ret'].median():.2f} vs {control['ret'].median():.2f})": test["ret"].median() >= control["ret"].median(),
                      f"Beats SET50 >= control ({test['beat'].mean() * 100:.1f}% vs {control['beat'].mean() * 100:.1f}%)": test["beat"].mean() >= control["beat"].mean(),
                      f"Better in over half of episodes ({better} of {episode})": better > episode / 2}
            print(f"Exit {style}, {name}: {'PASS' if all(checks.values()) else 'FAIL'}")
            for label, passed in checks.items():
                print(f"  {'PASS' if passed else 'FAIL'}  {label}")


if __name__ == "__main__":
    main()
