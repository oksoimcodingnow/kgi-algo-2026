"""Replay five consecutive TradeSim sessions with the TPO smoke-test rule."""
import csv
import json
from pathlib import Path
from types import SimpleNamespace

from run_tpo import ROOT, RUN_NAME, SYMBOLS, TICKS, TpoSmoke, profile_levels, read_ticks


class TpoCarry(TpoSmoke):
    def on_data(self, bar):
        # A symbol carried in from yesterday can exit, but cannot add to its lot.
        if self.minute is None and self.handler.check_port_has_stock(bar["ShareCode"], 100):
            self.tried_entry = True
        super().on_data(bar)


def main():
    dates = sorted(path.stem for path in TICKS.glob("*.csv"))
    start = dates.index("2026-09-10")
    sessions = dates[start:start + 5]
    assert sessions == ["2026-09-10", "2026-09-11", "2026-09-14", "2026-09-15", "2026-09-16"]
    run_dir = ROOT / "result" / RUN_NAME
    if run_dir.exists():
        raise RuntimeError(f"Result directory already exists: {run_dir}")
    notebook = json.loads((ROOT / "TradingSimulation.ipynb").read_text(encoding="utf-8"))
    cells = ["".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"]
    ns = {"__name__": "__main__"}
    exec(cells[0], ns)
    prior = read_ticks(dates[start - 1])
    days = []
    for day_index, date in enumerate(sessions):
        continuous = prior[prior.Flag.isin(["Buy", "Sell"])]
        TpoCarry.levels = {symbol: profile_levels(group) for symbol, group in continuous.groupby("ShareCode")}
        TpoCarry.signals = []
        day = read_ticks(date)
        if set(TpoCarry.levels) != set(SYMBOLS) or set(day.ShareCode) != set(SYMBOLS):
            raise ValueError(f"Missing tick history for {date}")
        engine = ns["TradeSim"].tradeSim(RUN_NAME, load_existing=day_index > 0,
                                         current_date=day.TradeDateTime.dt.date.iloc[0])
        ns.update(df=day, ticks_by_symbol={s: g.to_dict("records") for s, g in day.groupby("ShareCode")},
                  team_name=RUN_NAME, strategy_class=TpoCarry, strategy_module=SimpleNamespace(__file__=__file__),
                  trading_Sim=engine, strategy_runner=engine.get_strategy_runner(), with_visual=False)
        exec(cells[5], ns)
        with (run_dir / f"{RUN_NAME}_portfolio_summary.csv").open(newline="") as file:
            summary = next(row for row in csv.DictReader(file) if row["Daily Ticks Time"].split()[0] == date)
        days.append({"date": date, "profile_date": dates[start + day_index - 1],
                     "levels": TpoCarry.levels, "signals": TpoCarry.signals, "summary": summary})
        prior = day
    with (run_dir / "daily_report.json").open("x", encoding="utf-8") as file:
        json.dump(days, file, indent=2)
    check_path = run_dir / "round_trips" / f"{RUN_NAME}_rt_check.csv"
    with check_path.open(newline="") as file:
        check = {row["Check"]: row["Value"] for row in csv.DictReader(file)}
    assert check["Result"] == "MATCH" and check["Days"] == "5", check
    print("Run:", RUN_NAME)
    for item in days:
        s = item["summary"]
        print(item["date"], s["Buy Order Count"], s["Sell Order Count"],
              s["Total Round-Trip"], s["Net Asset Value"], s["Realized P&L"], s["Unrealized P&L"])
    print(check)


if __name__ == "__main__":
    main()
