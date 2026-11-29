"""Does low beta beat SET50 only after a down year? Out-of-sample check. Research only.

The idea came from December starts (17 Dec, 2010-2025): low beta beat SET50 in 5 of 7 years when SET50's change
since 1 January was negative, and in 0 of 9 when it was positive. This tests it on the months that idea did NOT use.

RULES, fixed BEFORE this script was run. Do not tune them on these results.
- Data: research/low_beta_check_all_months.csv (a start every 5th trading day, 2010-2025, Harvest on), already saved.
- Use only starts from February to November (December made the idea; January's year so far is only a few days).
- Year so far = SET50's last close before the start / last close of the previous year - 1.
- Excess = contest return - SET50's return, in points.

GATES for "Low beta 5 at 90%", fixed first. The idea holds only if all pass:
1. Median excess with year so far negative is at least 1 point above the median with it positive.
2. Excess is above 0 in at least 50% of starts with year so far negative, and below 50% with it positive.
3. Prize rate is higher with year so far negative.
4. Gate 1 also holds in each half: 2010-2017 and 2018-2025.
Also shown, not gated: the same split for the Submitted rule and Defensive, and by 250-day change instead.

From D:\\Medal\\kgi-algo-2026\\research:
    ..\\tradesim\\.venv\\Scripts\\python.exe ytd_check.py <folder used by december_backtest.py>
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent


def main():
    index = pd.read_csv(Path(sys.argv[1]) / "marketInfo" / "daily_history" / "SET50.csv", index_col="Date")["Close"]
    dates = list(index.index)
    table = pd.read_csv(ROOT / "low_beta_check_all_months.csv")
    table = table[table["Start"].str[5:7].between("02", "11")].copy()

    def before(start, back=1):
        return index.iloc[dates.index(start) - back]

    table["ytd"] = [before(s) / index[index.index < s[:4]].iloc[-1] - 1 for s in table["Start"]]
    table["y250"] = [before(s) / before(s, 251) - 1 for s in table["Start"]]
    table["excess"] = table["ret"] - table["set50"]
    table["Half"] = table["Start"].str[:4].map(lambda y: "2010-2017" if y <= "2017" else "2018-2025")

    pd.set_option("display.width", 200)
    for split in ("ytd", "y250"):
        table["Down"] = table[split] < 0
        out = table.groupby(["Version", "Down"]).agg(N=("excess", "size"), MedianExcess=("excess", "median"),
                                                     BeatSET50=("excess", lambda e: (e > 0).mean() * 100),
                                                     Prize=("prize", lambda p: p.mean() * 100), Qualify=("qualifies", lambda q: q.mean() * 100))
        print(f"\nSPLIT BY {'YEAR SO FAR' if split == 'ytd' else '250-DAY CHANGE'} (Down = negative)\n" + out.round(2).to_string())
        halves = table[table["Version"] == "Low beta 5 at 90%"].groupby(["Half", "Down"])["excess"].median().unstack()
        print("Low beta median excess by half:\n" + halves.round(2).to_string())

    table["Down"] = table["ytd"] < 0
    lb = table[table["Version"] == "Low beta 5 at 90%"]
    down, up = lb[lb["Down"]], lb[~lb["Down"]]
    halves = lb.groupby(["Half", "Down"])["excess"].median().unstack()
    gates = {
        "1 median excess gap >= 1 point": down["excess"].median() - up["excess"].median() >= 1,
        "2 beats SET50 >= 50% when down, < 50% when up": (down["excess"] > 0).mean() >= 0.5 and (up["excess"] > 0).mean() < 0.5,
        "3 prize rate higher when down": down["prize"].mean() > up["prize"].mean(),
        "4 gap >= 1 point in both halves": all(halves.loc[h, True] - halves.loc[h, False] >= 1 for h in halves.index),
    }
    print("\nGATES (year so far, Low beta 5 at 90%)")
    for name, ok in gates.items():
        print(f"  {name}: {'PASS' if ok else 'FAIL'}")
    print("RESULT:", "the idea HOLDS outside December" if all(gates.values()) else "the idea does NOT hold outside December")


if __name__ == "__main__":
    main()
