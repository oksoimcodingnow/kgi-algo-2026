"""Run our frozen versions on the real MU/CU/TU contest dates, starting 2 Nov 2026.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Stocks and settings are chosen from the 30 Oct close only. No switching during the contest.
- Defensive: every liquid stock, equal weight, 60%.
- Momentum 70%: the 10 strongest stocks (63 to 5 days ago), sector caps, 70%.
- Our rule: Momentum 70% only if 30 Oct reads Abundance, otherwise Defensive.
- Exit A: Harvest (only if KGI allows it). Exit B: sell everything on the last day shown.
- Costs: same daily model as momentum_70.py. Daily bars, not KGI's tick engine.
- Prices after 6 Nov are public Yahoo daily prices. SET50 after 6 Nov is estimated from TDEX and fixed to the real 23 Nov close.
- Compared with KGI's live board. Teams are checked on exposure, 5+ trips, payoff, 5+ stocks and the estimated DD limit.
This is a one-off check. It must not be used to choose settings, and outside data must not enter a submission strategy.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\nov_contest.py <scratch folder>
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

START = "2026-11-02"
SET50_LAST = 993.38


def build_index(scratch):
    path = scratch / "marketInfo" / "daily_history" / "SET50.csv"
    local = pd.read_csv(mc.WORKSPACE / "marketInfo" / "daily_history" / "SET50.csv")
    tdex = pd.read_csv(scratch / "index_TDEX_BK.csv").set_index("Date")["Close"]
    anchor = local["Date"].max()
    later = tdex[tdex.index > anchor]
    raw = local["Close"].iat[-1] * later / tdex[anchor]
    drift = (SET50_LAST / raw.iat[-1]) ** (1 / len(raw))
    level = (raw * drift ** np.arange(1, len(raw) + 1)).round(2)
    new = pd.DataFrame({"Date": level.index, "Open": level.values, "High": level.values, "Low": level.values, "Close": level.values, "Volume": 0})
    pd.concat([local, new[local.columns]]).to_csv(path, index=False)


def board(scratch):
    data = json.loads((scratch.parent / "kgi_rankings.json").read_text(encoding="utf-8"))
    rows = []
    for group in data.values():
        rows += [dict(zip(group["keys"], row.split("|"))) for row in group["rows"]]
    table = pd.DataFrame(rows)
    for column in ("ExcessReturn", "PortReturn", "PortMaxdrawdown", "CalmarRatio", "TotalRoundTrip", "AvgPortExposure", "ExpectedPayoff", "StocksTraded"):
        table[column] = pd.to_numeric(table[column])
    table["Return"], table["DD"], table["Excess"] = table["PortReturn"] * 100, table["PortMaxdrawdown"] * 100, table["ExcessReturn"] * 100
    return table


def main():
    scratch = Path(sys.argv[1]).resolve()
    build_index(scratch)
    os.chdir(scratch)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)
    from tradeSim.CommissionService import commissionService as costs
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    empty = {s: np.zeros(len(index), dtype=bool) for s in frames}
    ws = data.dates.index(START)
    mode, defensive, attack = plans(book, ws - 1)
    momentum = make_plan(book, ws - 1, attack["core"], 0.70, mode)
    versions = {"Defensive": defensive, "Momentum 70%": momentum, "Our rule": momentum if mode == "Abundance" else defensive}
    print(f"30 Oct reading: {mode}. Our rule runs {'Momentum 70%' if mode == 'Abundance' else 'Defensive'}.")
    print("Momentum stocks:", " ".join(momentum["core"]))
    print("Defensive stocks:", len(defensive["core"]))

    rows = []
    for steps in range(1, len(index) - ws + 1):
        for name, plan in versions.items():
            for style in ("A", "B"):
                result, _ = sp.run(market, empty, empty, empty, ws, steps, plan, style, use_bets=False)
                rows.append({"Date": data.dates[ws + steps - 1], "Version": name, "Exit": style, **result})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "nov_contest_days.csv", index=False)

    teams = board(scratch)
    target = float((teams["PortReturn"] - teams["ExcessReturn"]).median() * 100)
    bench = table[(table["Version"] == "Defensive") & (table["Exit"] == "A")].set_index("Date")
    print("\nSET50 by date (estimate after 6 Nov):")
    print(bench[["set50"]].round(2).T.to_string())
    match = (bench["set50"] - target).abs().idxmin()
    print(f"\nKGI board SET50 {target:.3f}%. Closest date: {match} ({bench.loc[match, 'set50']:.2f}%).")

    for date in (match, data.dates[-1]):
        part = table[table["Date"] == date]
        limit = 1.5 * market.index.iloc[ws : data.dates.index(date) + 1]["Close"].pipe(lambda s: 100 * (1 - s / s.cummax()).max())
        passers = teams[(teams["AvgPortExposure"] >= .5) & (teams["TotalRoundTrip"] >= 5) & (teams["ExpectedPayoff"] > 0)
                        & (teams["StocksTraded"] >= 5) & (teams["DD"] < limit)]
        print(f"\n=== {date}: SET50 {part['set50'].iat[0]:.2f}%, DD limit about {limit:.2f}%. Board teams passing: {len(passers)}")
        if date != match:
            print("Board is not from this date, so ranks below compare different days.")
        out = []
        for _, row in part.iterrows():
            calmar = row["ret"] / row["dd"] if row["dd"] else 0
            out.append({"Version": row["Version"], "Exit": row["Exit"], "Return": row["ret"], "Excess": row["ret"] - row["set50"], "DD": row["dd"], "Calmar": calmar,
                        "Exposure": row["exposure"], "Trips": row["trades"], "Qualifies": row["qualifies"],
                        "Return rank": 1 + int((passers["Return"] > row["ret"]).sum()),
                        "Calmar rank": 1 + int((passers["CalmarRatio"] > calmar).sum()), "Of": len(passers) + 1})
        print(pd.DataFrame(out).round(3).to_string(index=False))
        print("Top passers:", ", ".join(f"{r.Team} {r.Return:+.2f}%/DD {r.DD:.2f}" for r in passers.sort_values("Return", ascending=False).head(4).itertuples()))


if __name__ == "__main__":
    main()
