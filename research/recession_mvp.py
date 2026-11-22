"""Recession MVP: which simple setup most often finishes a 20-day contest at 0 or better?

Rules fixed BEFORE looking at results:
- Contests: every 20-day window that started while our label was Recession (SET50 down over 5% in 63 days).
- Setups: Harvest R2.1's trading rules at 55, 70 or 80% invested, on three stock lists:
    All liquid = every stock passing R2.1's liquidity rule.
    Low beta 20 / Low beta 10 = lowest 120-day beta, at most 3 from BANK + FIN.
  The frozen simulator is loaded unchanged except for its 80% entry size. Each list also runs as a plain hold sold at the end.
- Winner: among setups qualifying in at least 90% of contests, the most contests at 0 or better, then the best median.
- Windows overlap and come from few Recession episodes, so the count overstates the evidence.
- Practice research only. Harvest closes only winners and needs KGI's answer to ASK_KGI.md question 9.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\recession_mvp.py
"""
import os
import types

import numpy as np
import pandas as pd

import monte_carlo as mc
from combo_test import Pickers
from year_test import Data

LEVELS = (0.55, 0.70, 0.80)
LISTS = ("All liquid", "Low beta 20", "Low beta 10")
SOURCE = mc.ROOT / "research" / "pretests" / "harvest-r2.1-pretest" / "pretest.py"


def sized_simulator(costs):
    text = SOURCE.read_text(encoding="utf-8")
    assert text.count(".8 * INITIAL") == 1
    module = types.ModuleType("harvest_mvp")
    module.EXPOSURE = 0.8
    exec(compile(text.replace(".8 * INITIAL", "EXPOSURE * INITIAL"), str(SOURCE), "exec"), module.__dict__)
    module.Costs = costs
    return module


def allowed_names(picker, position, label):
    if label == "All liquid":
        return None
    size = 20 if label == "Low beta 20" else 10
    return set(picker.capped(picker.betas(position).index, n=size))


def stats(rows):
    frame = pd.DataFrame(rows)
    return {"Contests": len(frame), "At 0 or better": int((frame["ret"] >= 0).sum()), "Qualifies": int(frame["qualifies"].sum()),
            "Qualify %": frame["qualifies"].mean() * 100, "Beat SET50": int(frame["beat"].sum()),
            "Alpha-ok": int(frame["alpha"].sum()), "Median %": frame["ret"].median(), "Worst 5%": frame["ret"].quantile(.05),
            "Worst %": frame["ret"].min(), "Med DD %": frame["dd"].median()}


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 240)
    from tradeSim.CommissionService import commissionService as costs
    simulator = sized_simulator(costs)
    mc.harvest = simulator
    frames, index = mc.load()
    data = Data()
    picker = Pickers(data)
    starts = [s for s in range(max(121, mc.LOOKBACK if hasattr(mc, "LOOKBACK") else 121), len(index) - mc.DAYS + 1)
              if data.regime(s - 1) == "Recession"]
    episodes = np.split(np.array(starts), np.flatnonzero(np.diff(starts) > 1) + 1)
    print(f"{len(starts)} Recession-start contests from {len(episodes)} separate episodes")

    results, detail = [], {}
    for label in LISTS:
        for level in LEVELS:
            simulator.EXPOSURE = level
            harvested, held = [], []
            for s in starts:
                dates = index.index[s : s + mc.DAYS]
                names, sleeve = mc.choose(frames, s - 1, index.index[s - 1].date(), costs, allowed_names(picker, s - 1, label))
                bench = index.loc[dates]
                h, plain, _ = mc.play(frames, dates, names, sleeve, float(bench["Open"].iat[0]), bench["Close"].tolist(), costs)
                harvested.append({**h, "start": s})
                held.append({**plain, "start": s})
            for kind, rows in (("Harvest", harvested), ("Plain hold", held)):
                name = f"{kind} | {label} | {int(level * 100)}%"
                detail[name] = rows
                results.append({"Setup": name, **stats(rows)})

    table = pd.DataFrame(results)
    table.round(2).to_csv(mc.ROOT / "research" / "recession_mvp_results.csv", index=False)
    print(table.sort_values(["At 0 or better", "Median %"], ascending=False).round(2).to_string(index=False))
    set50 = pd.Series([r["set50"] for r in detail[results[0]["Setup"]]])
    print(f"\nSET50 in these contests: at 0 or better {(set50 >= 0).sum()}, median {set50.median():.2f}%, worst {set50.min():.2f}%")

    eligible = table[table["Qualify %"] >= 90].sort_values(["At 0 or better", "Median %"], ascending=False)
    if eligible.empty:
        print("\nNo setup qualified in at least 90% of contests.")
        return
    winner = eligible.iloc[0]["Setup"]
    print(f"\nWINNER by the fixed rule: {winner}")
    rows = pd.DataFrame(detail[winner])
    for episode in episodes:
        part = rows[rows["start"].isin(episode)]
        print(f"  {index.index[episode[0]].date()} to {index.index[episode[-1]].date()}: {len(part)} contests, "
              f"{int((part['ret'] >= 0).sum())} at 0 or better, median {part['ret'].median():.2f}%, SET50 median {part['set50'].median():.2f}%")
    position = len(index) - 1
    names, sleeve = mc.choose(frames, position, pd.Timestamp("2026-12-17").date(), costs, allowed_names(picker, position, winner.split(" | ")[1]))
    print(f"Stocks if it started from the 6 Nov close ({len(names)}):", " ".join(names))
    print("Harvest sleeve:", " ".join(sorted(sleeve)))


if __name__ == "__main__":
    main()
