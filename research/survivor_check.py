"""Does low beta still work when past big stocks that left SET50 are added back? Research only.

Our long history uses today's SET50 list, so it leaves out stocks that fell out of the index or were delisted.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Add the stocks in EXTRA: large Thai stocks that were in SET50 or near it at some point in 2010-2025 and are not in
  today's list (from memory, so approximate; delisted ones may have no public data and are reported).
- Public Yahoo daily prices, research only, saved in the scratch folder. Same liquidity and cost filter on each date,
  so a stock only counts while it was liquid. Unknown trading costs use the default.
- Versions: Defensive and Low beta 5 at 80%, Harvest on. Samples: every start 10-24 December 2010-2025, and every
  5th start in all months.
- Prize = qualifies, return at least 0, and at least 2 points above SET50.

GATE, fixed first. Survivorship is not a big problem if, in BOTH samples, low beta's prize rate with the extra stocks
is no more than 3 points below the rate without them, and at least twice Defensive's.

From D:\\Medal\\kgi-algo-2026\\research:
    ..\\tradesim\\.venv\\Scripts\\python.exe survivor_check.py <folder used by december_backtest.py> <new empty folder>
"""
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import monte_carlo as mc
import star_portfolio as sp
from december_backtest import build, chart
from risk_up import ranked
from staircase_grid import Market
from two_mode import make_plan, plans
from year_test import Data

EXTRA = dict(pair.split(":") for pair in (
    "BEC:MEDIA CENTEL:TOURISM DTAC:ICT GLOBAL:COMM HANA:ETRON INTUCH:ICT IRPC:PETRO JAS:ICT KCE:ETRON KTB:BANK "
    "BTS:TRANS BGRIM:ENERG EA:ENERG SAWAD:FIN STA:AGRI STEC:CONS TTW:ENERG TPIPP:ENERG BLA:INSUR CK:CONS "
    "DOHOME:COMM ESSO:ENERG GLOW:ENERG ITD:CONS JMART:COMM JMT:FIN PLANB:MEDIA QH:PROP SPALI:PROP STGT:AGRI "
    "TASCO:CONMAT TOA:CONMAT TQM:INSUR VGI:MEDIA BAM:FIN CBG:FOOD BIGC:COMM MAKRO:COMM AMATA:PROP BCH:HELTH "
    "CHG:HELTH PSH:PROP SIRI:PROP THAI:TRANS").split())


def contests(book, market, data, empty, index):
    starts = [ws for ws in range(260, len(index) - mc.DAYS + 1) if "2010" <= data.dates[ws][:4] <= "2025"]
    december = [ws for ws in starts if "12-10" <= data.dates[ws][5:] <= "12-24"]
    rows = []
    for sample, chosen in (("December", december), ("All months", starts[::5])):
        for ws in chosen:
            mode, defensive, _ = plans(book, ws - 1)
            score = {s: -b for s, b in book.beta(ws - 1, 120).items()}
            low = make_plan(book, ws - 1, book.capped(ranked(book, ws - 1, score), 5), 0.80, mode)
            for name, plan in (("Defensive", defensive), ("Low beta 5 at 80%", low)):
                result, _ = sp.run(market, empty, empty, empty, ws, mc.DAYS, plan, "A", use_bets=False)
                rows.append({**result, "Sample": sample, "Version": name, "Start": data.dates[ws], "Picks": " ".join(sorted(plan["core"])) if name != "Defensive" else ""})
    return pd.DataFrame(rows)


def main():
    base, folder = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    raw = folder / "raw"
    if not raw.exists():
        shutil.copytree(base / "raw", raw)
        for symbol in EXTRA:
            if (raw / f"{symbol}.csv").exists():
                continue
            try:
                frame = chart(symbol + ".BK")
                frame.to_csv(raw / f"{symbol}.csv", index=False)
                print(f"  {symbol}: {len(frame)} days from {frame['Date'].iloc[0]} to {frame['Date'].iloc[-1]}")
            except Exception as error:
                print(f"  {symbol}: no data ({str(error)[:50]})")
            time.sleep(0.15)
    build(folder)
    listing = folder / "marketInfo" / "symbolSET50" / "Symbol_SET50.csv"
    info = pd.read_csv(listing)
    info.columns = info.columns.str.strip()
    have = [s for s in EXTRA if (folder / "marketInfo" / "daily_history" / f"{s}.csv").exists() and s not in set(info["Symbol"].str.strip())]
    extra = pd.DataFrame({"Symbol": have, "Market": "SET", "Sector": [EXTRA[s] for s in have], "Security Type": "Common Shares"})
    pd.concat([info, extra]).to_csv(listing, index=False)
    print(f"Added {len(have)} of {len(EXTRA)} extra stocks: {' '.join(have)}")

    sys.path.insert(0, str(mc.WORKSPACE))
    from tradeSim.CommissionService import commissionService as costs
    pd.set_option("display.width", 220)
    results = {}
    for label, where in (("Today's list", base), ("With extra stocks", folder)):
        os.chdir(where)
        frames, index = mc.load()
        data = Data()
        results[label] = contests(sp.Rulebook(data, frames, costs), Market(frames, index), data,
                                  {s: np.zeros(len(index), dtype=bool) for s in frames}, index)
        results[label]["prize"] = results[label]["qualifies"] & (results[label]["ret"] >= 0) & (results[label]["ret"] - results[label]["set50"] >= 2)
    table = pd.concat(results, names=["List"]).reset_index(level=0)
    table.round(4).to_csv(mc.ROOT / "research" / "survivor_check_contests.csv", index=False)

    out = table.groupby(["Sample", "Version", "List"], sort=False).agg(N=("ret", "size"), Qualify=("qualifies", "mean"),
                                                                       Prize=("prize", "mean"), Median=("ret", "median"))
    out[["Qualify", "Prize"]] *= 100
    print("\n" + out.round(2).to_string())
    low = table[(table["Version"] == "Low beta 5 at 80%") & (table["List"] == "With extra stocks")]
    used = pd.Series(" ".join(low["Picks"]).split()).value_counts()
    print("\nExtra stocks picked by low beta (contests):", used[used.index.isin(have)].to_dict())

    ok = True
    for sample in ("December", "All months"):
        old, new = out.loc[(sample, "Low beta 5 at 80%", "Today's list"), "Prize"], out.loc[(sample, "Low beta 5 at 80%", "With extra stocks"), "Prize"]
        control = out.loc[(sample, "Defensive", "With extra stocks"), "Prize"]
        ok &= old - new <= 3 and new >= 2 * control
        print(f"  {sample}: low beta prize {old:.1f}% -> {new:.1f}% with extra stocks (Defensive {control:.1f}%)")
    print("GATE:", "PASS, survivorship is not a big problem" if ok else "FAIL, survivorship matters")


if __name__ == "__main__":
    main()
