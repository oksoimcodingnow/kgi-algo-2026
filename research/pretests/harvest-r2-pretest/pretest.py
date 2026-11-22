"""Execute the frozen Harvest-R2 daily proxy against local TradeSim data."""
import argparse
import hashlib
import json
import math
import sys
from collections import deque
from pathlib import Path
from statistics import median

import pandas as pd


INITIAL = 10_000_000
R2_HASH = "368d2f43bf771db797ef11db8d20bf981962d5f7b84d517d922eaf110a1c2dc8"
Costs = None


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid(price):
    return math.isfinite(price) and price > 0


def drawdown(values):
    peak = values[0]
    worst = 0.0
    for value in values:
        peak = max(peak, value)
        worst = max(worst, 1 - value / peak)
    return 100 * worst


def select_sleeve(ranking, _history):
    return [row[0] for row in ranking[:8]], {}


def simulate(dates, frames, names, sleeve):
    cash = INITIAL
    sleeve_cash = 0.0
    costs = 0.0
    budget = .8 * INITIAL / len(names) if names else 0
    quotes = {name: list(frames[name].loc[dates, ["Open", "High", "Close"]].itertuples(index=False, name=None))
              for name in names}
    lots = {name: deque() for name in names}
    pending, marks, fills, profits, navs, exposures = {}, {}, [], [], [INITIAL], []
    rebuy_deltas, shortfalls = [], []

    def buy(name, price, date, allocation, requested=None, sale_proceeds=None):
        nonlocal cash, costs, sleeve_cash
        fill = Costs.market_fill_price(price, "Buy", date)
        unit = Costs.cal_unit_cost(100, fill, "Buy")
        affordable = max(0, int((min(cash, allocation) + 1e-8) / (100 * unit)) * 100)
        shares = affordable if requested is None else min(affordable, requested)
        total = shares * unit
        if requested is not None:
            rebuy_deltas.append(dict(symbol=name, date=str(date), requested=requested, bought=shares,
                                     sale_proceeds_less_rebuy_cost_thb=sale_proceeds - total))
            if shares < requested:
                shortfalls.append(dict(symbol=name, date=str(date), shares=requested - shares))
        if shares:
            cash -= total
            costs += shares * (unit - price)
            if name in sleeve:
                sleeve_cash -= total
            lots[name].append((shares, fill, unit))
            marks.setdefault(name, price)
            fills.append(dict(date=str(date), symbol=name, side="buy", shares=shares, price=fill, cash_thb=cash))

    for i, timestamp in enumerate(dates):
        date = timestamp.date()
        for name in names:
            price, _, _ = quotes[name][i]
            if not valid(price):
                continue
            if i == 0:
                orders = 4 if name in sleeve else 1
                for _ in range(orders):
                    buy(name, price, date, budget / orders)
            if name in pending:
                shares, proceeds = pending.pop(name)
                buy(name, price, date, cash, shares, proceeds)

        # Across stocks, daily bars cannot resolve the order of intraday hits.
        # Opening fills precede intraday fills. Within each group use symbol.
        hits = []
        if len(profits) < 20:
            for name in sorted(sleeve):
                if not lots[name] or name in pending:
                    continue
                price, high, _ = quotes[name][i]
                shares, entry_fill, unit = lots[name][0]
                raw_target = entry_fill * 1.01
                step = Costs._get_slippage(raw_target, date)
                limit = round(math.ceil(raw_target / step - 1e-9) * step, 2)
                assert limit + 1e-9 >= raw_target and Costs.is_valid_tick_price(limit, date)
                trigger = Costs.market_fill_price(limit, "Buy", date)
                gap = valid(price) and price >= trigger
                if gap or (valid(high) and high >= trigger):
                    reference = price if gap else trigger
                    fill = Costs.market_fill_price(price, "Sell", date) if gap else limit
                    assert fill >= limit
                    hits.append((not gap, name, shares, unit, reference, fill))

        for _, name, shares, unit, reference, fill in sorted(hits)[:20 - len(profits)]:
            net_unit = Costs.cal_unit_cost(shares, fill, "Sell")
            profit = shares * (net_unit - unit)
            if profit <= 0:
                raise RuntimeError(f"Nonpositive round trip: {name}, {date}, {profit:.4f}")
            proceeds = shares * net_unit
            lots[name].popleft()
            cash += proceeds
            sleeve_cash += proceeds
            costs += shares * (reference - net_unit)
            pending[name] = (shares, proceeds)
            profits.append(profit)
            fills.append(dict(date=str(date), symbol=name, side="sell", shares=shares, price=fill,
                              cash_thb=cash, net_payoff_thb=profit))

        for name in names:
            close = quotes[name][i][2]
            if valid(close):
                marks[name] = close
        equity = sum(sum(lot[0] for lot in queue) * marks[name] for name, queue in lots.items() if queue)
        navs.append(cash + equity)
        exposures.append(100 * equity / navs[-1])

    sleeve_equity = sum(sum(lot[0] for lot in lots[name]) * marks[name] for name in sleeve if lots[name])
    return dict(return_pct=100 * (navs[-1] / INITIAL - 1), drawdown_pct=drawdown(navs),
                closed=len(profits), harvests=len(profits), lowest_payoff_thb=min(profits, default=None),
                mean_payoff_thb=sum(profits) / len(profits) if profits else None,
                exposure_pct=sum(exposures) / len(exposures), cost_drag_thb=costs,
                sleeve_return_pct=100 * (sleeve_cash + sleeve_equity) / (budget * len(sleeve)) if sleeve else None,
                fills=fills, rebuys=rebuy_deltas, rebuy_shortfalls=shortfalls,
                unreinvested_sales=pending)


def window_results(calendar, frames, eligible, benchmark, selector):
    rows = []
    for offset in range(0, len(calendar) - 19, 20):
        dates = calendar[offset:offset + 20]
        before = benchmark.index.get_loc(dates[0]) - 1
        prior_date = benchmark.index[before].date()
        names = sorted(name for name in frames if eligible[name].at[dates[0]])
        ranking = []
        for name in names:
            lookback = frames[name].iloc[before - 19:before + 1]
            last = lookback.Close.iloc[-1]
            ranking.append((name, Costs._get_slippage(last, prior_date) / last,
                            float((lookback.Close * lookback.Volume).mean())))
        ranking.sort(key=lambda row: (row[1], -row[2], row[0]))
        assert len(ranking) >= 8, f"Fewer than 8 eligible symbols on {dates[0]}"
        history = {name: frames[name].iloc[before - 19:before + 1] for name, *_ in ranking[:16]}
        chosen, selection = selector(ranking, history)
        assert len(set(chosen)) == 8 and set(chosen) <= set(names)
        candidate = simulate(dates, frames, names, set(chosen))
        control = simulate(dates, frames, names, set())
        assert all(f["symbol"] in chosen for f in candidate["fills"] if f["side"] == "sell")
        index = [benchmark.at[dates[0], "Open"], *benchmark.loc[dates, "Close"].tolist()]
        index_dd = drawdown(index)
        failed = []
        if candidate["closed"] < 5:
            failed.append("round_trips")
        if (candidate["mean_payoff_thb"] or 0) <= 0:
            failed.append("payoff")
        if candidate["exposure_pct"] < 55:
            failed.append("exposure")
        if candidate["drawdown_pct"] >= 1.40 * index_dd:
            failed.append("drawdown")
        shortfall = control["return_pct"] - candidate["return_pct"]
        incremental_cost = candidate["cost_drag_thb"] - control["cost_drag_thb"]
        forward = {}
        for name in history:
            first = frames[name].at[dates[0], "Open"]
            last = frames[name].at[dates[-1], "Close"]
            if valid(first) and valid(last):
                forward[name] = 100 * (last / first - 1)
        rows.append(dict(start=str(dates[0].date()), end=str(dates[-1].date()), eligible=names, sleeve=chosen,
                         selection=selection, forward_returns_pct=forward,
                         **candidate, control=control, set50_drawdown_pct=index_dd,
                         set50_return_pct=100 * (index[-1] / index[0] - 1), shortfall_pp=shortfall,
                         incremental_cost_pp=100 * incremental_cost / INITIAL,
                         residual_shortfall_pp=shortfall - 100 * incremental_cost / INITIAL,
                         exposure_gap_pp=control["exposure_pct"] - candidate["exposure_pct"], failed=failed))
    return rows


def validation_gates(rows):
    passed = sum(not row["failed"] for row in rows)
    med = median(row["shortfall_pp"] for row in rows)
    worst = max(row["shortfall_pp"] for row in rows)
    exposure = median(row["exposure_gap_pp"] for row in rows)
    return dict(passed=passed, median_shortfall_pp=med, max_shortfall_pp=worst,
                median_exposure_gap_pp=exposure,
                passed_all=passed >= 17 and med <= .20 and worst <= .50 and exposure <= 1.0)


def main(selector=select_sleeve, variant="r2", plan_hash=R2_HASH, comparison=None, extra_files=()):
    global Costs
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    root = args.simulator.resolve()
    sys.path.insert(0, str(root))
    from tradeSim.CommissionService import commissionService
    Costs = commissionService
    plan = root / f"harvest-{variant}-pretest" / "PRETEST.md"
    if sha(plan) != plan_hash or sha(root / "harvest-r2-pretest/PRETEST.md") != R2_HASH:
        raise RuntimeError("Frozen plan hash mismatch")
    if args.output.exists():
        raise FileExistsError(args.output)

    paths = sorted((root / "marketInfo/daily_history").glob("*.csv"))
    hashes = {path.name: sha(path) for path in paths}
    data = {p.stem: pd.read_csv(p, parse_dates=["Date"]).set_index("Date").sort_index() for p in paths}
    benchmark = data.pop("SET50").loc[:"2026-11-06"]
    calendar = benchmark.index
    assert len(data) == 48 and calendar.is_unique
    frames = {name: frame.reindex(calendar) for name, frame in data.items()}
    eligible = {}
    for name, frame in frames.items():
        close = frame.Close.where(frame.Close > 0)
        eligible[name] = ((close.rolling(21).count() == 21)
                          & ((close * frame.Volume).rolling(20).mean() >= 100_000_000)).shift(1, fill_value=False)

    def run(start, end, count, last_window_end=None):
        days = calendar[(calendar >= start) & (calendar <= end)]
        rows = window_results(days, frames, eligible, benchmark, selector)
        assert len(rows) == count and rows[0]["start"] == start
        assert rows[-1]["end"] == (last_window_end or end)
        return rows

    validation = run("2023-10-24", "2025-08-18", 22)
    gates = validation_gates(validation)
    tick_hash = sha(root / "tradeSim/tick_size.json")
    commission_hash = sha(root / "tradeSim/CommissionService.py")
    relative = None
    if comparison:
        if args.baseline is None:
            parser.error("--baseline is required for the paired comparison")
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        assert baseline["variant"] == "r2" and baseline["plan_sha256"] == R2_HASH
        assert baseline["script_sha256"] == sha(Path(__file__))
        assert baseline["inputs"] == hashes
        assert baseline["tick_table_sha256"] == tick_hash and baseline["commission_service_sha256"] == commission_hash
        relative = comparison(validation, baseline["validation"])
    validation_ok = gates["passed_all"] and (relative is None or relative["passed_all"])
    seen = run("2025-09-01", "2026-09-08", 12, last_window_end="2026-08-27")
    oos = run("2026-09-09", "2026-11-06", 2) if validation_ok else None
    oos_ok = oos is not None and all(not w["failed"] and w["shortfall_pp"] <= .50 for w in oos)
    verdict = "STOP"
    if oos_ok:
        verdict = "DAILY GATES PASS"
    elif relative and relative["passed_all"] and not gates["passed_all"]:
        verdict = "SIGNAL ONLY"
    report = dict(variant=variant, verdict=verdict, validation_gates=gates, relative_gates=relative,
                  validation=validation, seen=seen, out_of_sample=oos, plan_sha256=sha(plan),
                  script_sha256=sha(Path(__file__)), implementation_sha256={Path(p).name: sha(Path(p)) for p in extra_files},
                  baseline_sha256=sha(args.baseline) if args.baseline else None, inputs=hashes,
                  tick_table_sha256=tick_hash, commission_service_sha256=commission_hash)
    payload = json.dumps(report, indent=2, allow_nan=False)
    with args.output.open("x", encoding="utf-8") as file:
        file.write(payload)
    print(variant.upper(), verdict, gates, relative)


if __name__ == "__main__":
    main()
