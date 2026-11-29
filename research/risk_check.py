r"""More risk for more prize chance? Research only.

Protocol (29 Nov): aim for prize 30-50% and accept qualifying around 70% or lower.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Same run() as param_check.py: Harvest 8 lots, cap 20. Goal +2% unless stated. Sector caps as usual.
- Control: D = Low beta 5 at 80%, goal +2%.
- Riskier versions, all 5 stocks at 95% (fewer than 5 breaks KGI's 5-securities rule):
  Low beta, High beta (120 days), Momentum (63 to 5 days ago), Strong 20 days, Weak 20 days (bounce),
  Low volatility (120 days). Plus Low beta 5 at 95% with goal +1%.
- Samples: every start 10-24 December 2010-2025, every 5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first: a version is a RISK UPGRADE only if, in BOTH samples, its prize rate is at least 1.5 x D's
and it qualifies in at least 50% of starts.

From D:\Medal\kgi-algo-2026\research:
    ..\tradesim\.venv\Scripts\python.exe risk_check.py <folder used by december_backtest.py>
"""
import os
import sys
from pathlib import Path

import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build
from param_check import run
from regime_study import LOOKBACK
from risk_up import ranked
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

CONTROL = "D Low beta 5 at 80%, +2%"


def main():
    folder = Path(sys.argv[1]).resolve()
    build(folder)
    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    os.chdir(folder)
    pd.set_option("display.width", 200)
    frames, index = mc.load()
    data = Data()
    market = Market(frames, index)
    book = sp.Rulebook(data, frames, costs)
    prices = data.prices
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            pos = ws - 1
            mode = plans(book, pos)[0]
            beta = book.beta(pos, 120)
            recent = (prices.iloc[pos] / prices.iloc[pos - 20] - 1).to_dict()
            window = data.returns.iloc[max(1, pos - 119): pos + 1]
            scores = {"Low beta": {s: -b for s, b in beta.items()}, "High beta": beta.to_dict(),
                      "Momentum": (prices.iloc[pos - 5] / prices.iloc[pos - LOOKBACK] - 1).to_dict(),
                      "Strong 20 days": recent, "Weak 20 days": {s: -r for s, r in recent.items()},
                      "Low volatility": {s: -window[s].std() for s in window if window[s].notna().sum() >= 100}}
            pick = {name: book.capped(ranked(book, pos, score), 5) for name, score in scores.items()}
            versions = {CONTROL: (make_plan(book, pos, pick["Low beta"], 0.80, mode), 2.0),
                        "Low beta 5 at 95%, +1%": (make_plan(book, pos, pick["Low beta"], 0.95, mode), 1.0)}
            for name in scores:
                versions[f"{name} 5 at 95%"] = (make_plan(book, pos, pick[name], 0.95, mode), 2.0)
            for name, (plan, goal) in versions.items():
                rows.append({**run(market, ws, mc.DAYS, plan, goal=goal, split=8), "Sample": sample, "Version": name,
                             "Mode": mode, "Year": data.dates[ws][:4], "Start": data.dates[ws]})
    t = pd.DataFrame(rows)
    t["prize"] = t["qualifies"] & (t["ret"] >= 0) & (t["ret"] - t["set50"] >= 2)
    t["big"] = t["ret"] - t["set50"] >= 2
    t.round(4).to_csv(mc.ROOT / "research" / "risk_check_contests.csv", index=False)
    pct = lambda x: x.mean() * 100
    out = t.groupby(["Sample", "Version"], sort=False).agg(Qualify=("qualifies", pct), Prize=("prize", pct), Beat2=("big", pct),
                                                            Median=("ret", "median"), Worst5=("ret", lambda r: r.quantile(.05)))
    print(out.round(1).to_string())
    print("\nPrize % by reading:\n" + t.groupby(["Sample", "Mode", "Version"], sort=False)["prize"].agg(pct).unstack("Mode").round(1).to_string())
    print("\nDecember years with a prize (of 16):\n" + t[t["Sample"] == "December"].groupby(["Version", "Year"], sort=False)["prize"].any()
          .groupby("Version", sort=False).sum().to_string())
    upgrades = [v for v in out.loc["December"].index if v != CONTROL and all(
        out.loc[(s, v), "Prize"] >= 1.5 * out.loc[(s, CONTROL), "Prize"] and out.loc[(s, v), "Qualify"] >= 50 for s in ("December", "All months"))]
    print("\nGATE:", f"RISK UPGRADE: {upgrades}" if upgrades else "no riskier version reaches 1.5 x D's prize rate in both samples")


if __name__ == "__main__":
    main()
