"""Run the exact 60% broad basket through TradeSim on the 16 practice days.

Rules fixed BEFORE running:
- Basket: every stock passing the bot's liquidity and cost screen at the 8 Sep close, equal weight, 60% in total, no breakout bets.
- Versions: Harvest (8 cheapest stocks, +1%, at most 20 closed trades), sold on the last day, and plain hold.
- Pass for the Harvest version: qualifies on KGI's rules, no non-Harvest core stock sold, and a daily-restart run matches within 1 baht.
- This is one falling month. It checks mechanics and fills and does not prove an edge.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\basket_check.py
"""
import json

import pandas as pd

import bot_check as bot

VERSIONS = {"Basket + Harvest": (True, False, False), "Basket, sold last day": (False, False, True), "Basket, plain hold": (False, False, False)}


def configure(harvest, bets, sell_last):
    bot.write_config(harvest, bets, sell_last)
    settings = json.loads(bot.CONFIG.read_text(encoding="utf-8"))
    settings["basket"] = True
    bot.CONFIG.write_text(json.dumps(settings, indent=1), encoding="utf-8")


def lot_summary():
    lots = pd.read_csv(bot.WORKSPACE / "result" / "research" / "round_trips" / "research_rt_lot_summary.csv")
    closed = lots[lots["Round-Trip"] == 1]
    return {"closed": len(closed), "wins": int((closed["Lot P&L"] > 0).sum()), "total": round(float(closed["Lot P&L"].sum()), 2),
            "median_shares": float(closed["Initial volume"].median()) if len(closed) else 0}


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
        if name == "Basket + Harvest":
            normal = table
            plan = bot.core_and_sleeve()
            log = bot.transactions()
            sold = set(log.loc[log["Side"].str.lower() == "sell", "Symbol"])
            bad = sorted((sold & plan["core"]) - plan["sleeve"])
            lots = lot_summary()
            print(f"Stocks {len(plan['core'])}: {' '.join(sorted(plan['core']))}", flush=True)
            print(f"Harvest stocks: {' '.join(sorted(plan['sleeve']))}", flush=True)
            print("Core stocks sold outside Harvest:", bad or "none", flush=True)
            print("Closed lots:", lots, flush=True)
            report["plan"] = {"core": sorted(plan["core"]), "sleeve": sorted(plan["sleeve"]), "bad": bad, "lots": lots}

    configure(*VERSIONS["Basket + Harvest"])
    rows = []
    for index, date in enumerate(normal["Date"]):
        output = bot.run("--start", date, "--end", date, *([] if index == 0 else ["--keep"]))
        rows.append(bot.parse(output).iloc[-1])
    restarted = pd.DataFrame(rows).reset_index(drop=True)
    gap = (restarted["NAV"] - normal["NAV"]).abs()
    print(f"\nRestart: {'PASS' if gap.max() <= 1 else 'FAIL'}, largest NAV gap {gap.max():.2f} baht", flush=True)
    report["restart_max_gap"] = float(gap.max())
    (bot.ROOT / "research" / "basket_check.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
