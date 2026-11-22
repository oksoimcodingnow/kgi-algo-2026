"""Run Harvest-R1 v1's frozen daily-bar gates."""
import hashlib
import json
import math
import sys
from collections import deque
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from tradeSim.CommissionService import commissionService as Costs

INITIAL = 10_000_000
PLAN = HERE / "PRETEST.md"
PLAN_HASH = "768b0ce6455b51ad6b8e26d189f55adc8dcf33f52e748d8e392a5ae572c8b3be"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid(price):
    return pd.notna(price) and price > 0


def max_drawdown(navs):
    peak, worst = navs[0], 0
    for nav in navs:
        peak = max(peak, nav)
        worst = max(worst, 1 - nav / peak)
    return 100 * worst


def target_price(fill, date):
    raw = fill * 1.02
    step = Costs._get_slippage(raw, date)
    target = round(math.ceil(raw / step - 1e-9) * step, 2)
    assert target + 1e-9 >= raw and Costs.is_valid_tick_price(target, date)
    return target


def simulate(dates, bars, names, harvest):
    cash, costs = INITIAL, 0.0
    lots = {name: deque() for name in names}
    pending, marks, profits = {}, {}, []
    navs, exposures = [INITIAL], []
    budget = .8 * INITIAL / len(names) / 4 if names else 0

    def buy(name, amount, open_price, date):
        nonlocal cash, costs
        fill = Costs.market_fill_price(open_price, "Buy", date)
        unit = Costs.cal_unit_cost(100, fill, "Buy")
        shares = int(min(cash, amount) / (100 * unit)) * 100
        if shares:
            cash -= shares * unit
            costs += shares * (unit - open_price)
            lots[name].append((shares, fill, unit))
            marks.setdefault(name, open_price)

    for i, date in enumerate(dates):
        ds = date.date()
        for name in names:
            open_price, high, close = bars[name].loc[date]
            if valid(open_price):
                if i == 0:
                    for _ in range(4):
                        buy(name, budget, open_price, ds)
                if name in pending:
                    buy(name, pending.pop(name), open_price, ds)
            if harvest and lots[name] and name not in pending and valid(high):
                shares, entry_fill, unit_cost = lots[name][0]
                limit = target_price(entry_fill, ds)
                trigger = Costs.market_fill_price(limit, "Buy", ds)
                if high >= trigger:
                    gap = valid(open_price) and open_price >= trigger
                    reference = open_price if gap else trigger
                    fill = Costs.market_fill_price(open_price, "Sell", ds) if gap else limit
                    assert fill >= limit
                    unit_proceeds = Costs.cal_unit_cost(shares, fill, "Sell")
                    proceeds = shares * unit_proceeds
                    profit = shares * (unit_proceeds - unit_cost)
                    if profit <= 0:
                        raise RuntimeError(f"Nonpositive round trip: {name} {ds} {profit:.4f}")
                    lots[name].popleft()
                    cash += proceeds
                    pending[name] = proceeds
                    costs += shares * (reference - unit_proceeds)
                    profits.append(profit)
            if valid(close):
                marks[name] = close
        equity = sum(sum(lot[0] for lot in queue) * marks[name] for name, queue in lots.items() if queue)
        navs.append(cash + equity)
        exposures.append(100 * equity / navs[-1])
    return dict(return_pct=100 * (navs[-1] / INITIAL - 1), drawdown_pct=max_drawdown(navs),
                closed=len(profits), harvests=len(profits), lowest_payoff_thb=min(profits, default=None),
                mean_payoff_thb=sum(profits) / len(profits) if profits else None,
                exposure_pct=sum(exposures) / len(exposures), cost_drag_thb=costs)


def windows(calendar, bars, eligible, benchmark):
    results = []
    for offset in range(0, len(calendar) - 19, 20):
        dates = calendar[offset:offset + 20]
        names = [name for name in bars if eligible[name].at[dates[0]]]
        candidate = simulate(dates, bars, names, True)
        control = simulate(dates, bars, names, False)
        index = [benchmark.at[dates[0], "Open"], *benchmark.loc[dates, "Close"].tolist()]
        index_dd = max_drawdown(index)
        failed = []
        if candidate["closed"] < 5:
            failed.append("round_trips")
        if (candidate["mean_payoff_thb"] or 0) <= 0:
            failed.append("payoff")
        if candidate["exposure_pct"] < 55:
            failed.append("exposure")
        if candidate["drawdown_pct"] >= 1.40 * index_dd:
            failed.append("drawdown")
        results.append(dict(start=str(dates[0].date()), end=str(dates[-1].date()),
                            **candidate, control=control, set50_drawdown_pct=index_dd,
                            set50_return_pct=100 * (index[-1] / index[0] - 1),
                            shortfall_pp=control["return_pct"] - candidate["return_pct"],
                            incremental_cost_drag_thb=candidate["cost_drag_thb"] - control["cost_drag_thb"],
                            failed=failed))
    return results


def main():
    if sha(PLAN) != PLAN_HASH:
        raise RuntimeError("Frozen plan hash mismatch")
    output = HERE / "results.json"
    if output.exists():
        raise FileExistsError(output)
    paths = sorted((ROOT / "marketInfo" / "daily_history").glob("*.csv"))
    data = {p.stem: pd.read_csv(p, parse_dates=["Date"]).set_index("Date").sort_index()
            for p in paths}
    benchmark = data.pop("SET50").loc[:"2026-11-06"]
    calendar = benchmark.index
    assert len(data) == 48 and calendar.is_unique
    bars, eligible = {}, {}
    for name, raw in data.items():
        frame = raw.reindex(calendar)
        close = frame.Close.where(frame.Close > 0)
        eligible[name] = ((close.rolling(21).count() == 21)
                          & ((close * frame.Volume).rolling(20).mean() >= 100_000_000)).shift(1, fill_value=False)
        bars[name] = frame[["Open", "High", "Close"]]
    validation_dates = calendar[(calendar >= "2025-09-01") & (calendar <= "2026-09-08")]
    validation = windows(validation_dates, bars, eligible, benchmark)
    assert len(validation) == 12
    baseline = json.loads((ROOT / "survival-r1-pretest" / "results.json").read_text(encoding="utf-8"))
    assert [(w["start"], w["end"]) for w in validation] == [(w["start"], w["end"]) for w in baseline["windows"]]
    passed = sum(not row["failed"] for row in validation)
    shortfall = float(pd.Series(w["shortfall_pp"] for w in validation).median())
    validation_ok = passed >= 9 and shortfall <= .50
    oos = None
    if validation_ok:
        oos = windows(calendar[calendar >= "2026-09-09"], bars, eligible, benchmark)
        assert oos
    verdict = "DAILY GATES PASS" if validation_ok and all(not w["failed"] for w in oos) else "STOP"
    report = dict(verdict=verdict, validation_pass_count=passed, median_shortfall_pp=shortfall,
                  validation=validation, out_of_sample=oos, plan_sha256=sha(PLAN),
                  script_sha256=sha(Path(__file__)), inputs={p.name: sha(p) for p in paths},
                  tick_table_sha256=sha(ROOT / "tradeSim" / "tick_size.json"),
                  commission_service_sha256=sha(ROOT / "tradeSim" / "CommissionService.py"))
    payload = json.dumps(report, indent=2, allow_nan=False)
    with output.open("x", encoding="utf-8") as file:
        file.write(payload)
    print(verdict, f"validation {passed}/12", f"median shortfall {shortfall:.4f} pp")
    for label, runs in (("Validation", validation), ("Out of sample", oos or [])):
        for w in runs:
            print(label, w["start"], w["end"], w["closed"], f'{w["exposure_pct"]:.2f}',
                  f'{w["drawdown_pct"] / w["set50_drawdown_pct"]:.3f}',
                  ",".join(w["failed"]) or "PASS")


if __name__ == "__main__":
    main()
