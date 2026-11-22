"""Confirm R2.1 with the bundled TradeSim tick engine, without notebook cleanup."""
import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from uuid import uuid4

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tradeSim.TradeSim import tradeSim
from tradeSim.CommissionService import commissionService as Costs
from tradeSim.RoundTrip import build_tables


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    os.chdir(ROOT)
    daily_path = HERE / "results.json"
    daily = json.loads(daily_path.read_text(encoding="utf-8"))
    assert daily["verdict"] == "DAILY GATES PASS"
    assert daily["plan_sha256"] == sha(HERE / "PRETEST.md")
    assert daily["script_sha256"] == sha(HERE / "pretest.py")
    assert daily["commission_service_sha256"] == sha(ROOT / "tradeSim/CommissionService.py")
    assert daily["tick_table_sha256"] == sha(ROOT / "tradeSim/tick_size.json")
    output = HERE / "tick_confirmation.json"
    if output.exists():
        raise FileExistsError(output)
    start = daily["out_of_sample"][0]
    names, sleeve = start["eligible"], set(start["sleeve"])
    sessions = sorted(path for path in (ROOT / "marketInfo/ticks").glob("*.csv")
                      if "2026-09-09" <= path.stem <= "2026-09-30")
    assert len(sessions) == 16 and sessions[0].stem == "2026-09-09" and sessions[-1].stem == "2026-09-30"
    team = "harvest_r21_" + uuid4().hex[:10]
    result_dir = ROOT / "result" / team
    if result_dir.exists():
        raise FileExistsError(result_dir)

    # IOC remainders cancel in TradeSim. Each planned entry or rebuy order
    # is submitted once at its first continuous tick with a valid day cap.
    # Extra orders to complete a cancelled entry would create extra FIFO lots.
    pending = {}
    reserved_lots = set()
    closed_lots = set()
    orders, days, entries, rebuy_checks = [], [], {}, []
    input_hashes = {}
    for day_index, path in enumerate(sessions):
        input_hashes[path.name] = sha(path)
        frame = pd.read_csv(path, parse_dates=["TradeDateTime"])
        assert set(names) <= set(frame.ShareCode)
        frame = frame[frame.ShareCode.isin(names)]
        engine = tradeSim(team, load_existing=day_index > 0,
                          current_date=pd.Timestamp(path.stem).date())
        budget = 8_000_000 / len(names)
        entered, rebought = set(), set()
        selected_lot, sold_today = {}, defaultdict(int)
        entry_day_missing = {}

        def submit(row, requested, side, kind):
            before = engine.portfolio.get_total_stock_volume_by_symbol(row["ShareCode"])
            sell_cap, buy_cap = engine.day_volume_left(row["ShareCode"])
            cap = sell_cap if side == "Buy" else buy_cap
            tick_left = engine.execution._tick_lots_left(row)
            result = engine.create_order_at_market(requested, side, row["ShareCode"],
                                                   sell_cap, buy_cap, row)
            after = engine.portfolio.get_total_stock_volume_by_symbol(row["ShareCode"])
            filled = after - before if side == "Buy" else before - after
            if filled < requested:
                assert filled == max(0, min(requested, int(cap) // 100 * 100, tick_left)), result
            orders.append(dict(date=path.stem, timestamp=str(row["TradeDateTime"]),
                               symbol=row["ShareCode"], kind=kind, side=side, requested=requested,
                               filled=filled, day_cap=cap, tick_available=tick_left,
                               cancelled=requested - filled, response=str(result)))
            return filled

        # Preserve the bundled notebook's per-symbol round-robin replay.
        grouped = [group.to_dict("records") for _, group in frame.groupby("ShareCode", sort=True)]
        for index in range(max(map(len, grouped))):
            for rows in grouped:
                if index >= len(rows):
                    continue
                row = rows[index]
                symbol, price = row["ShareCode"], row["LastPrice"]
                engine.record_tick(row)
                continuous = row["Flag"] in ("Buy", "Sell")
                sell_cap, buy_cap = engine.day_volume_left(symbol)
                can_buy = continuous and sell_cap >= 100 and row["Volume"] >= 100
                if day_index == 0 and symbol not in entered and can_buy:
                    fill = Costs.market_fill_price(price, "Buy", row["TradeDateTime"])
                    unit = Costs.cal_unit_cost(100, fill, "Buy")
                    blocks = int((min(budget, engine.portfolio.get_cash_balance()) + 1e-8) / (100 * unit))
                    count = min(4, blocks) if symbol in sleeve else min(1, blocks)
                    quantities = [100 * (blocks // count + (lot < blocks % count))
                                  for lot in range(count)]
                    acquired = sum(submit(row, amount, "Buy", "entry") for amount in quantities)
                    entries[symbol] = dict(target_shares=blocks * 100, filled_shares=acquired,
                                           intended_lot_shares=quantities)
                    entry_day_missing[symbol] = blocks * 100 - acquired
                    entered.add(symbol)
                elif symbol in pending and symbol not in rebought and can_buy:
                    desired = pending[symbol]
                    unit = Costs.cal_unit_cost(100, Costs.market_fill_price(
                        price, "Buy", row["TradeDateTime"]), "Buy")
                    affordable = int(engine.portfolio.get_cash_balance() / (100 * unit)) * 100
                    requested = min(desired, affordable)
                    filled = submit(row, requested, "Buy", "rebuy") if requested else 0
                    rebuy_checks.append(dict(date=path.stem, symbol=symbol, sold_shares=desired,
                                             requested=requested, rebought_shares=filled,
                                             matches=filled == desired))
                    rebought.add(symbol)

                if symbol in sleeve and continuous and buy_cap >= 100:
                    lots = [lot for lot in engine.portfolio.get_stock_by_symbol(symbol)
                            if lot.get_actual_vol() > 0]
                    if lots:
                        oldest = lots[0]
                        lot_id = oldest.get_order_opened_at()
                        if symbol not in selected_lot:
                            selected_lot[symbol] = lot_id
                        if (selected_lot[symbol] == lot_id
                                and (lot_id in reserved_lots or len(reserved_lots) < 20)):
                            # Stored buy_price includes entry commission. Recover the actual fill.
                            entry_fill = oldest.get_buy_price() / (1 + Costs.comm * (1 + Costs.vat))
                            raw = entry_fill * 1.01
                            tick = Costs._get_slippage(raw, row["TradeDateTime"])
                            target = round(math.ceil(raw / tick - 1e-9) * tick, 2)
                            possible_fill = Costs.market_fill_price(price, "Sell", row["TradeDateTime"])
                            if possible_fill + 1e-9 >= target:
                                qty = oldest.get_actual_vol()
                                fill_qty = submit(row, qty, "Sell", "harvest")
                                if fill_qty:
                                    reserved_lots.add(lot_id)
                                    sold_today[symbol] += fill_qty
                                    if oldest.get_actual_vol() == 0:
                                        closed_lots.add(lot_id)
                engine.update_market_prices({symbol: price})

        pending = dict(sold_today)
        engine.flushTransactionLog()
        engine.flushErrorLogger()
        engine.create_transaction_summarize(team)
        engine.save_summary_csv(pd.Timestamp(path.stem).date(), university_start_date="2026-09-09")
        engine.save_portfolio()
        build_tables(str(result_dir), team)
        info = engine.portfolio.get_portfolio_info()
        days.append(dict(date=path.stem, summary=info, pending_rebuy=pending,
                         unfilled_entry=entry_day_missing))
        with (result_dir / "execution_audit.json").open("w", encoding="utf-8") as file:
            json.dump(dict(days=days, orders=orders, entries=entries,
                           rebuy_checks=rebuy_checks, closed_lots=sorted(closed_lots)),
                      file, indent=2, allow_nan=False)
        print(path.stem, "NAV", info["Net Asset Value"], "round trips",
              info["Round-Trip Count"], "exposure", info["Average Exposure"], flush=True)

    with (result_dir / "round_trips" / f"{team}_rt_check.csv").open(newline="") as file:
        reconciliation = {row["Check"]: row["Value"] for row in csv.DictReader(file)}
    summary = days[-1]["summary"]
    log = pd.read_csv(result_dir / f"{team}_transaction_log.csv")
    assert set(log.loc[log.Side == "Sell", "Symbol"]) <= sleeve
    assert reconciliation["Result"] == "MATCH"
    # RoundTrip's Days counts transaction days. Snapshots count all replayed sessions.
    assert len(engine.portfolio.daily_snapshots) == 16
    assert [day["date"] for day in days] == [path.stem for path in sessions]
    assert summary["Round-Trip Count"] == len(closed_lots) <= 20
    gates = {
        "drawdown": summary["Max Drawdown (%)"] < 1.5 * summary["Benchmark Max DD"],
        "round_trips": summary["Round-Trip Count"] >= 5,
        "exposure": summary["Average Exposure"] >= .50,
        "payoff": summary["Expected Payoff"] > 0,
        "win_rate": summary["Win Rate"] == 100,
        "reconciliation": reconciliation["Result"] == "MATCH",
        "sleeve_only_sells": set(log.loc[log.Side == "Sell", "Symbol"]) <= sleeve,
        "rebuy_share_counts": all(item["matches"] for item in rebuy_checks),
    }
    report = dict(verdict="PASS" if all(gates.values()) else "STOP", team=team,
                  gates=gates, summary=summary, sleeve=sorted(sleeve), days=days,
                  entries=entries, orders=orders, rebuy_checks=rebuy_checks,
                  reconciliation=reconciliation, inputs=input_hashes,
                  daily_results_sha256=sha(daily_path), plan_sha256=sha(HERE / "PRETEST.md"),
                  runner_sha256=sha(Path(__file__)),
                  tick_table_sha256=sha(ROOT / "tradeSim/tick_size.json"),
                  commission_service_sha256=sha(ROOT / "tradeSim/CommissionService.py"),
                  execution_note="First executable continuous tick; IOC remainders cancelled; no entry top-ups.",
                  partial_order_count=sum(0 < item["filled"] < item["requested"] for item in orders),
                  rejected_order_count=sum(item["filled"] == 0 for item in orders))
    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
    print("TradeSim", report["verdict"], gates, flush=True)


if __name__ == "__main__":
    main()
