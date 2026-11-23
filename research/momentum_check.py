"""Run the two-mode plan (Momentum 70% after a rising market) through TradeSim on the 16 practice days.

Rules fixed BEFORE running:
- The bot reads the market at the 8 Sep close and picks its mode by itself. No settings are changed after seeing results.
- Versions: Harvest, and sold on the last day.
- Pass for the Harvest version: qualifies on KGI's rules, no non-Harvest core stock sold, and a daily-restart run matches within 1 baht.
- This is one month. It checks mechanics and fills and does not prove an edge.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\momentum_check.py
"""
import json

import pandas as pd

import bot_check as bot
from basket_check import lot_summary

VERSIONS = {"Two-mode + Harvest": (True, False, False), "Two-mode, sold last day": (False, False, True)}


def configure(harvest, bets, sell_last):
    bot.write_config(harvest, bets, sell_last)
    settings = json.loads(bot.CONFIG.read_text(encoding="utf-8"))
    settings["two_mode"] = True
    bot.CONFIG.write_text(json.dumps(settings, indent=1), encoding="utf-8")


def main():
    print("Code check:", bot.code_problems() or "PASS", flush=True)
    report, normal = {}, None
    for name, flags in VERSIONS.items():
        configure(*flags)
        output = bot.run()
        table = bot.parse(output)
        summary = output[output.find("Excess return"):]
        print(f"\n=== {name}\n{summary}", flush=True)
        print(f"Final NAV {table['NAV'].iat[-1]:.2f}, return {table['Return'].iat[-1]:.2f}%, SET50 {table['Bench'].iat[-1]:.2f}%, "
              f"max DD {table['DD'].iat[-1]:.2f}%, slowest day {table['Sec'].max():.1f}s", flush=True)
        report[name] = {"table": table.to_dict("records"), "summary": summary}
        if name == "Two-mode + Harvest":
            normal = table
            plan = bot.core_and_sleeve()
            log = bot.transactions()
            sold = set(log.loc[log["Side"].str.lower() == "sell", "Symbol"])
            bad = sorted((sold & plan["core"]) - plan["sleeve"])
            lots = lot_summary()
            print(f"Mode {plan['mode']}. Stocks {len(plan['core'])}: {' '.join(sorted(plan['core']))}", flush=True)
            print(f"Harvest stocks: {' '.join(sorted(plan['sleeve']))}", flush=True)
            print("Core stocks sold outside Harvest:", bad or "none", flush=True)
            print("Closed lots:", lots, flush=True)
            report["plan"] = {"mode": plan["mode"], "core": sorted(plan["core"]), "sleeve": sorted(plan["sleeve"]), "bad": bad, "lots": lots}

    configure(*VERSIONS["Two-mode + Harvest"])
    rows = []
    for index, date in enumerate(normal["Date"]):
        output = bot.run("--start", date, "--end", date, *([] if index == 0 else ["--keep"]))
        rows.append(bot.parse(output).iloc[-1])
    restarted = pd.DataFrame(rows).reset_index(drop=True)
    gap = (restarted["NAV"] - normal["NAV"]).abs()
    print(f"\nRestart: {'PASS' if gap.max() <= 1 else 'FAIL'}, largest NAV gap {gap.max():.2f} baht", flush=True)
    report["restart_max_gap"] = float(gap.max())
    (bot.ROOT / "research" / "momentum_check.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
