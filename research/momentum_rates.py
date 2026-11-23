"""Success rates for Defensive and Momentum 70%, from momentum_70_contests.csv.

Success measures, fixed before running:
- Qualifies: meets KGI's rules.
- Makes money: return at least 0.
- Beats SET50.
- Qualifies and makes money.
- Alpha-eligible: qualifies, return at least 0, and at least SET50.

Contests overlap, so the 90% range resamples 20-day blocks of start days (5,000 times, fixed seed).

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\momentum_rates.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BLOCK = 20
DRAWS = 5000


def measures(frame):
    return {"Qualifies": frame["qualifies"].to_numpy(dtype=bool), "Makes money": (frame["ret"] >= 0).to_numpy(),
            "Beats SET50": frame["beat"].to_numpy(dtype=bool),
            "Qualifies + money": (frame["qualifies"] & (frame["ret"] >= 0)).to_numpy(),
            "Alpha-eligible": frame["alpha"].to_numpy(dtype=bool)}


def ranges(values, rng):
    size = len(values)
    blocks = int(np.ceil(size / BLOCK))
    starts = rng.integers(0, size, (DRAWS, blocks))
    picks = (starts[:, :, None] + np.arange(BLOCK)) % size
    means = values[picks.reshape(DRAWS, -1)[:, :size]].mean(axis=1) * 100
    return np.percentile(means, [5, 95])


def main():
    table = pd.read_csv(ROOT / "research" / "momentum_70_contests.csv").sort_values("Start")
    rng = np.random.default_rng(2026)
    rows = []
    for exit_style, label in (("A", "With Harvest"), ("B", "No Harvest")):
        for version in ("Defensive", "Momentum 70%"):
            part = table[(table["Exit"] == exit_style) & (table["Version"] == version)]
            for group, frame in (("All", part), ("Recession", part[part["Mode"] == "Recession"]),
                                 ("Normal", part[part["Mode"] == "Normal"]), ("Abundance", part[part["Mode"] == "Abundance"])):
                row = {"Exit": label, "Version": version, "Starts": group, "N": len(frame)}
                for name, values in measures(frame).items():
                    row[name] = round(values.mean() * 100, 1)
                    if group == "All":
                        low, high = ranges(values, rng)
                        row[name + " range"] = f"{low:.0f}-{high:.0f}"
                rows.append(row)
    result = pd.DataFrame(rows)
    result.to_csv(ROOT / "research" / "momentum_rates.csv", index=False)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    print(result[["Exit", "Version", "Starts", "N", "Qualifies", "Makes money", "Beats SET50", "Qualifies + money", "Alpha-eligible"]].to_string(index=False))
    print("\n90% ranges, all contests")
    columns = [c for c in result.columns if c.endswith(" range")]
    print(result[result["Starts"] == "All"][["Exit", "Version", *columns]].to_string(index=False))


if __name__ == "__main__":
    main()
