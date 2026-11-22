"""Run Harvest-R3's sleeve selector on the verified Harvest-R2 daily engine."""
import importlib.util
import math
from pathlib import Path
from statistics import mean, median

from profile import profile


HERE = Path(__file__).resolve().parent
R3_HASH = "467341eaebc6cf70d48b5bf90168e080dd5f8fe68803b86e32414824250105b7"
spec = importlib.util.spec_from_file_location("harvest_r2", HERE.parent / "harvest-r2-pretest/pretest.py")
baseline_runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline_runner)


def select_sleeve(ranking, history):
    candidates = ranking[:16]
    volume = {name: profile(history[name]) for name, *_ in candidates}
    tpo = {name: profile(history[name], time_at_price=True) for name, *_ in candidates}
    qualified = sorted(
        (row for row in candidates if volume[row[0]]["qualifies"]),
        key=lambda row: (-volume[row[0]]["poc_position"], row[1], row[0]),
    )
    chosen = [row[0] for row in qualified[:8]]
    fallback = [name for name, *_ in candidates if not volume[name]["qualifies"]][:8 - len(chosen)]
    return chosen + fallback, dict(volume_qualified=len(qualified), fallback=fallback, volume=volume, tpo=tpo)


def forward_by_qualification(row, mode):
    profiles = row["selection"][mode]
    groups = {True: [], False: []}
    for name, price_return in row["forward_returns_pct"].items():
        groups[profiles[name]["qualifies"]].append(price_return)
    return {label: dict(count=len(groups[qualified]),
                        mean_return_pct=mean(groups[qualified]) if groups[qualified] else None)
            for qualified, label in ((True, "qualifying"), (False, "nonqualifying"))}


def compare(rows, baseline):
    paired = []
    for row, r2 in zip(rows, baseline, strict=True):
        assert (row["start"], row["end"], row["eligible"]) == (r2["start"], r2["end"], r2["eligible"])
        assert row["control"] == r2["control"] and row["set50_return_pct"] == r2["set50_return_pct"]
        delta = row["sleeve_return_pct"] - r2["sleeve_return_pct"]
        if math.isclose(delta, 0, rel_tol=0, abs_tol=1e-10):
            delta = 0.0
        paired.append(dict(start=row["start"], end=row["end"], r2_sleeve_return_pct=r2["sleeve_return_pct"],
                           r3_sleeve_return_pct=row["sleeve_return_pct"], delta_pp=delta,
                           r2_round_trips=r2["closed"], r3_round_trips=row["closed"],
                           volume_forward=forward_by_qualification(row, "volume"),
                           tpo_forward=forward_by_qualification(row, "tpo")))
    wins = sum(pair["delta_pp"] > 0 for pair in paired)
    ties = sum(pair["delta_pp"] == 0 for pair in paired)
    r2_fails = sum(pair["r2_round_trips"] < 5 for pair in paired)
    r3_fails = sum(pair["r3_round_trips"] < 5 for pair in paired)
    median_delta = median(pair["delta_pp"] for pair in paired)
    return dict(wins=wins, ties=ties, losses=len(paired) - wins - ties, r2_trade_count_fails=r2_fails,
                r3_trade_count_fails=r3_fails, median_sleeve_delta_pp=median_delta,
                passed_all=wins >= 16 and r3_fails <= r2_fails and median_delta > 0, paired=paired)


if __name__ == "__main__":
    baseline_runner.main(select_sleeve, "r3", R3_HASH, compare, (Path(__file__), HERE / "profile.py"))
