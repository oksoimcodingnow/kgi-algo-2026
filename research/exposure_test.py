"""Fixed exposure for a whole contest, split by market type.

Rules fixed BEFORE looking at results:
- Every 20-day window from 1 Apr 2024 to 6 Nov 2026 is a fresh contest. Buy the 10 Switch picks at the first close,
  hold, and sell all on the last day. Exposure stays at one level: 55, 60, 70, 80 or 95%.
- Market type uses SET50's return over that window: Bull above +3%, Bear below -3%, Flat in between.
  This label is known only afterwards, so it describes results and cannot be used as a trading signal.
- Start label is the regime known at the close before the window (Abundance, Normal, Recession).
- A window qualifies if DD < 1.5x SET50's, exposure >= 50%, 5+ closed trades, 5+ stocks, average closed trade > 0.

Uses KGI's daily data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\exposure_test.py
"""
import os

import numpy as np
import pandas as pd

from combo_test import Pickers
from exit_rules_test import monthly_picks
from final_day_test import STEPS, run_window
from regime_study import ROOT, WORKSPACE
from year_test import Data, max_dd

LEVELS = [55, 60, 70, 80, 95]
PERIODS = {"Apr24-Sep25": ("2024-04-01", "2025-09-30"), "Oct25-Sep26": ("2025-10-01", "2026-09-30"),
           "Jul-Nov26": ("2026-07-01", "2026-11-06")}


def market_type(value):
    return "Bull" if value > 3 else "Bear" if value < -3 else "Flat"


def summarize(frame):
    return pd.Series({"Windows": len(frame), "Avg ret %": frame["ret"].mean(), "Avg excess": frame["excess"].mean(),
                      "Med DD %": frame["dd"].median(), "DD pass %": frame["dd_ok"].mean() * 100,
                      "Payoff>0 %": frame["payoff_ok"].mean() * 100, "Qualifies %": frame["qualifies"].mean() * 100,
                      "Alpha-ok %": frame["alpha"].mean() * 100,
                      "Med Calmar": (frame["ret"] / frame["dd"].replace(0, np.nan)).median()})


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 220)
    data = Data()
    picks = monthly_picks(data, Pickers(data))
    start = int(np.searchsorted(data.dates, "2024-04-01"))
    rows = []
    for ws in range(start, len(data.dates) - STEPS):
        names = picks[data.dates[ws][:7]]
        closes = data.marks[names].iloc[ws : ws + STEPS + 1].to_numpy(dtype=float)
        half = np.array([data.half_cost[s] for s in names])
        market = data.index.iloc[ws : ws + STEPS + 1].to_numpy(dtype=float)
        market_ret = (market[-1] / market[0] - 1) * 100
        for level in LEVELS:
            result = run_window(closes, half, market, "Sell all", slot=level / 1000)
            rows.append({**result, "Start": data.dates[ws], "End": data.dates[ws + STEPS], "Exposure": level,
                         "SET50 %": market_ret, "SET50 DD": max_dd(market) * 100, "Market": market_type(market_ret),
                         "Label": data.regime(ws - 1)})
    table = pd.DataFrame(rows)
    table.round(4).to_csv(ROOT / "research" / "exposure_windows.csv", index=False)
    one = table[table["Exposure"] == 95]

    print("WERE THE TEST PERIODS BULL OR BEAR?")
    period_rows = []
    for name, (first, last) in PERIODS.items():
        a, b = int(np.searchsorted(data.dates, first)) - 1, int(np.searchsorted(data.dates, f"{last}~")) - 1
        path = data.index.iloc[a : b + 1]
        part = one[(one["Start"] >= first) & (one["End"] <= last)]
        share = part["Market"].value_counts(normalize=True) * 100
        period_rows.append({"Period": name, "SET50 %": (path.iat[-1] / path.iat[0] - 1) * 100, "Max DD %": max_dd(path) * 100,
                            "Bull win %": share.get("Bull", 0), "Flat win %": share.get("Flat", 0),
                            "Bear win %": share.get("Bear", 0), "Worst 20d %": part["SET50 %"].min(),
                            "Best 20d %": part["SET50 %"].max()})
    print(pd.DataFrame(period_rows).round(2).to_string(index=False))
    full = data.index
    print(f"All KGI history {full.index[0]} to {full.index[-1]}: SET50 {(full.iat[-1] / full.iat[0] - 1) * 100:.2f}%, max DD {max_dd(full) * 100:.2f}%")
    print("All windows by market:", (one["Market"].value_counts(normalize=True) * 100).round(1).to_dict())

    print("\nALL WINDOWS BY EXPOSURE")
    print(table.groupby("Exposure").apply(summarize, include_groups=False).round(2).to_string())
    for column, title in (("Market", "BY MARKET TYPE (known only afterwards)"), ("Label", "BY LABEL KNOWN AT THE START")):
        print(f"\n{title}")
        print(table.groupby([column, "Exposure"]).apply(summarize, include_groups=False).round(2).to_string())

    print("\nQUALIFIES % BY PERIOD")
    cells = {}
    for name, (first, last) in PERIODS.items():
        part = table[(table["Start"] >= first) & (table["End"] <= last)]
        cells[name] = part.groupby("Exposure")["qualifies"].mean() * 100
    print(pd.DataFrame(cells).round(1).to_string())

    worst = one.loc[one["SET50 %"].idxmin()]
    print(f"\nWORST WINDOW {worst['Start']} to {worst['End']}: SET50 {worst['SET50 %']:.2f}%, SET50 DD {worst['SET50 DD']:.2f}%")
    print(table[table["Start"] == worst["Start"]][["Exposure", "ret", "excess", "dd", "dd_ok", "payoff_ok", "qualifies"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
