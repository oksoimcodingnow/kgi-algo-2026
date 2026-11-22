"""Bear, base and bull cases for the MVP setups.

Rules fixed BEFORE looking at results:
- Contests: every real 20-day window with at least 120 prior days of data, on all liquid stocks.
- Case uses SET50's return over the contest: Bear below -3%, Base from -3% to +3%, Bull above +3%.
  The case is known only afterwards, so it describes outcomes and is not a trading signal.
- Setups: Harvest and plain hold (sold at the end) at 55% and 80% invested.
- Also report how often each case followed a Recession, Normal or Abundance label at the start.
- Windows overlap, so counts overstate the number of independent markets. Daily fills assume orders fill.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\scenario_cases.py
"""
import os

import numpy as np
import pandas as pd

import monte_carlo as mc
from recession_mvp import sized_simulator
from year_test import Data

LEVELS = (0.55, 0.80)
CASES = ("Bear", "Base", "Bull")


def case_of(value):
    return "Bull" if value > 3 else "Bear" if value < -3 else "Base"


def main():
    os.chdir(mc.WORKSPACE)
    pd.set_option("display.width", 240)
    from tradeSim.CommissionService import commissionService as costs
    simulator = sized_simulator(costs)
    mc.harvest = simulator
    frames, index = mc.load()
    data = Data()
    starts = list(range(121, len(index) - mc.DAYS + 1))
    rows = []
    for level in LEVELS:
        simulator.EXPOSURE = level
        for s in starts:
            dates = index.index[s : s + mc.DAYS]
            names, sleeve = mc.choose(frames, s - 1, index.index[s - 1].date(), costs)
            bench = index.loc[dates]
            h, plain, _ = mc.play(frames, dates, names, sleeve, float(bench["Open"].iat[0]), bench["Close"].tolist(), costs)
            for kind, row in (("Harvest", h), ("Plain hold", plain)):
                rows.append({**row, "Setup": f"{kind} {int(level * 100)}%", "Start": str(dates[0].date()),
                             "Label": data.regime(s - 1), "Case": case_of(row["set50"])})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(mc.ROOT / "research" / "scenario_cases.csv", index=False)

    one = table[table["Setup"] == "Harvest 55%"]
    print(f"{len(one)} contests, {one['Start'].iloc[0]} to {one['Start'].iloc[-1]}")
    print("\nHow often each case happened, by label at the start (% of contests):")
    print((pd.crosstab(one["Label"], one["Case"], normalize="index") * 100).reindex(columns=CASES).round(1).assign(
        Contests=one["Label"].value_counts()).to_string())
    print("All:", (one["Case"].value_counts(normalize=True) * 100).reindex(CASES).round(1).to_dict())
    print("SET50 median by case:", one.groupby("Case")["set50"].median().reindex(CASES).round(2).to_dict())

    def summarize(part):
        return pd.Series({"Contests": len(part), "At 0+ %": (part["ret"] >= 0).mean() * 100, "Beat SET50 %": part["beat"].mean() * 100,
                          "Qualifies %": part["qualifies"].mean() * 100, "Alpha-ok %": part["alpha"].mean() * 100,
                          "Median %": part["ret"].median(), "Low 5%": part["ret"].quantile(.05), "High 5%": part["ret"].quantile(.95),
                          "Med DD %": part["dd"].median(), "SET50 med": part["set50"].median()})

    print("\nALL STARTS")
    print(table.groupby(["Case", "Setup"]).apply(summarize, include_groups=False).reindex(CASES, level=0).round(2).to_string())
    print("\nRECESSION STARTS ONLY")
    recession = table[table["Label"] == "Recession"]
    print(recession.groupby(["Case", "Setup"]).apply(summarize, include_groups=False).reindex(CASES, level=0).round(2).to_string())


if __name__ == "__main__":
    main()
