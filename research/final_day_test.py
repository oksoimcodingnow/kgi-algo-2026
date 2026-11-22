"""What changes if we do not sell every position on the contest's last day?

Rules fixed BEFORE looking at results:
- Every 20-day window is a fresh contest. Buy the 10 Switch picks (chosen at the prior month-end) at the first
  close, 9.5% each, each paying half its round-trip cost. Open positions count in NAV only (KGI's rule).
- Decisions use the previous close and fill at the next close. Versions:
    Sell all          = sell all 10 on the last day (what every TradeSim test so far did).
    Keep all open     = never sell. Fails the 5-round-trip rule by design; shows the cost saved.
    Close 5 blind     = on the last day sell the 5 lowest-ranked picks, chosen WITHOUT looking at profit.
    Close winners     = on the last day sell only positions showing a net profit.
    Take profit 3%    = sell any position at +3%, no re-buy, leave the rest open.
- Close winners and Take profit 3% make the average-profit rule easier by choosing which trades get counted.
  They are measured so we know how much the rule matters. Do NOT use them unless KGI confirms this is acceptable.
- A window qualifies if DD < 1.5x SET50's, exposure >= 50%, 5+ closed trades, 5+ stocks, average closed trade > 0.

Uses KGI's daily data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\final_day_test.py
"""
import os

import numpy as np
import pandas as pd

from combo_test import Pickers
from exit_rules_test import monthly_picks
from regime_study import ROOT, WORKSPACE
from year_test import Data, max_dd

SLOT = 0.095
STEPS = 20
VERSIONS = ["Sell all", "Keep all open", "Close 5 blind", "Close winners", "Take profit 3%"]
SAMPLES = {"Apr24-Sep25": ("2024-04-01", "2025-09-30"), "Oct25-Sep26": ("2025-10-01", "2026-09-30"),
           "Jul-Nov26": ("2026-07-01", "2026-11-06")}


def last_day_sales(version, prices, entry, half, held):
    if version == "Sell all":
        return held.copy()
    if version == "Close 5 blind":
        chosen = np.zeros(len(held), dtype=bool)
        chosen[-5:] = True
        return chosen & held
    if version == "Close winners":
        return held & (prices * (1 - half) > entry * (1 + half))
    return np.zeros(len(held), dtype=bool)


def run_window(closes, half, market, version, slot=SLOT):
    entry = closes[0]
    shares = slot / entry
    cash = 1 - np.sum(slot * (1 + half))
    held, pending, profits, nav, exposure = np.ones(len(entry), dtype=bool), np.zeros(len(entry), dtype=bool), [], [], []
    for day in range(STEPS + 1):
        prices = closes[day]
        if pending.any():
            cash += np.sum(shares[pending] * prices[pending] * (1 - half[pending]))
            profits.extend(shares[pending] * (prices[pending] * (1 - half[pending]) - entry[pending] * (1 + half[pending])))
            held &= ~pending
        invested = np.sum(shares[held] * prices[held])
        nav.append(cash + invested)
        exposure.append(invested / nav[-1])
        pending = np.zeros(len(entry), dtype=bool)
        if version == "Take profit 3%" and day < STEPS:
            pending = held & (prices >= entry * 1.03)
        if day == STEPS - 1:
            pending |= last_day_sales(version, prices, entry, half, held)
    path = np.r_[1.0, nav]
    total = path[-1] - 1
    bench = market[-1] / market[0] - 1
    dd_ok = max_dd(path) < 1.5 * max_dd(market)
    exposure_ok = np.mean(exposure) >= 0.5
    trades_ok = len(profits) >= 5
    payoff_ok = bool(profits) and np.mean(profits) > 0
    qualifies = dd_ok and exposure_ok and trades_ok and payoff_ok
    return {"ret": total * 100, "excess": (total - bench) * 100, "dd": max_dd(path) * 100, "dd_ok": dd_ok, "trades_ok": trades_ok,
            "payoff_ok": payoff_ok, "qualifies": qualifies, "alpha": qualifies and total >= 0 and total >= bench,
            "beat": total >= bench}


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 220)
    data = Data()
    picks = monthly_picks(data, Pickers(data))
    rows = []
    for sample, (first, last) in SAMPLES.items():
        start = int(np.searchsorted(data.dates, first))
        end = int(np.searchsorted(data.dates, f"{last}~")) - 1
        for version in VERSIONS:
            results = []
            for ws in range(start, end - STEPS + 1):
                names = picks[data.dates[ws][:7]]
                closes = data.marks[names].iloc[ws : ws + STEPS + 1].to_numpy(dtype=float)
                half = np.array([data.half_cost[s] for s in names])
                market = data.index.iloc[ws : ws + STEPS + 1].to_numpy(dtype=float)
                results.append(run_window(closes, half, market, version))
            frame = pd.DataFrame(results)
            rows.append({"Sample": sample, "Version": version, "Windows": len(frame),
                         "Avg return %": frame["ret"].mean(), "Avg excess": frame["excess"].mean(),
                         "Beat SET50 %": frame["beat"].mean() * 100, "DD pass %": frame["dd_ok"].mean() * 100,
                         "5+ trades %": frame["trades_ok"].mean() * 100, "Payoff>0 %": frame["payoff_ok"].mean() * 100,
                         "Qualifies %": frame["qualifies"].mean() * 100, "Alpha-ok %": frame["alpha"].mean() * 100})
    table = pd.DataFrame(rows)
    table.round(2).to_csv(ROOT / "research" / "final_day_results.csv", index=False)
    for sample in SAMPLES:
        print(f"\n{sample}")
        print(table[table["Sample"] == sample].drop(columns="Sample").round(2).to_string(index=False))


if __name__ == "__main__":
    main()
