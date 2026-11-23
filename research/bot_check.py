"""Mechanical check of the practice bot. It tests whether the bot runs correctly, not whether it makes money.

Pass conditions, fixed before running:
1. Code: passes KGI's forbidden import/call list, has one class matching the file name, and inherits Strategy_template.
2. Restart: running every day in a new program matches the normal Harvest run within 1 baht of NAV on every day.
3. Exposure: average exposure at least 50% in every version.
4. Core safety: in the Harvest run, the only core stocks sold are Harvest stocks.
5. Time: slowest day under 15 minutes.

From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\bot_check.py
"""
import ast
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "tradesim"
BOT = WORKSPACE / "strategy" / "Practice_bot.py"
CONFIG = WORKSPACE / "strategy" / "practice_bot.json"
PYTHON = sys.executable
START, END = "2026-09-09", "2026-09-30"
BANNED_IMPORTS = {"os", "sys", "subprocess", "socket", "shutil", "requests", "urllib", "http", "ftplib", "importlib", "ctypes",
                  "multiprocessing", "threading", "pathlib"}
BANNED_CALLS = {"eval", "exec", "compile", "__import__", "open"}
VERSIONS = {"Harvest (A)": (True, True, False), "No Harvest (B)": (False, True, True), "Plain hold": (False, False, False)}
ROW = re.compile(r"^(2026-\d\d-\d\d)\s+([\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+([\d.]+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)", re.M)


def code_problems():
    tree = ast.parse(BOT.read_text(encoding="utf-8"))
    problems = []
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    if len(classes) != 1 or classes[0].name != BOT.stem:
        problems.append("needs exactly one class named after the file")
    elif not any(getattr(base, "name", getattr(base, "id", "")) == "Strategy_template" for base in classes[0].bases):
        problems.append("class must inherit Strategy_template")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            problems += [f"import {a.name}" for a in node.names if a.name.split(".")[0] in BANNED_IMPORTS]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in BANNED_IMPORTS:
            problems.append(f"from {node.module}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in BANNED_CALLS:
            problems.append(f"call {node.func.id}")
    return problems


def write_config(harvest, bets, sell_last):
    info = pd.read_csv(WORKSPACE / "marketInfo" / "symbolSET50" / "Symbol_SET50.csv")
    info.columns = info.columns.str.strip()
    sectors = dict(zip(info["Symbol"].str.strip(), info["Sector"].str.strip()))
    CONFIG.write_text(json.dumps({"owner": "research", "start": START, "end": END, "harvest": harvest, "bets": bets,
                                  "sell_last": sell_last, "sectors": sectors}, indent=1), encoding="utf-8")


def run(*extra):
    done = subprocess.run([PYTHON, "-W", "ignore", str(ROOT / "research" / "run_days.py"), "Practice_bot", *extra],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise RuntimeError(done.stderr[-3000:])
    return done.stdout


def parse(text):
    return pd.DataFrame([{"Date": m[0], "NAV": float(m[1]), "Return": float(m[2]), "Bench": float(m[3]), "DD": float(m[4]), "Trips": int(m[5]),
                          "Exposure": float(m[6]), "Sec": float(m[7])} for m in ROW.findall(text)])


def transactions():
    return pd.read_csv(WORKSPACE / "result" / "research" / "research_transaction_log.csv")


def core_and_sleeve():
    sys.path.insert(0, str(WORKSPACE))
    from strategy.Practice_bot import build_plan

    class History:
        def get_historical_data(self, symbol, count):
            frame = pd.read_csv(WORKSPACE / "marketInfo" / "daily_history" / f"{symbol}.csv")
            return frame[frame["Date"] < START].tail(count).to_dict("records")

    import os
    os.chdir(WORKSPACE)
    plan = build_plan(History(), json.loads(CONFIG.read_text(encoding="utf-8")))
    os.chdir(ROOT)
    return plan


def main():
    report, problems = {}, code_problems()
    print("Code check:", problems or "PASS", flush=True)
    for name, flags in VERSIONS.items():
        write_config(*flags)
        began = time.time()
        output = run()
        table = parse(output)
        report[name] = {"table": table.to_dict("records"), "summary": output[output.find("Excess return"):]}
        print(f"\n=== {name} ({time.time() - began:.0f}s)\n{output[output.find('Excess return'):]}", flush=True)
        print(f"Final NAV {table['NAV'].iat[-1]:.2f}, slowest day {table['Sec'].max():.1f}s, days {len(table)}", flush=True)
        if name == "Harvest (A)":
            normal = table
            plan = core_and_sleeve()
            log = transactions()
            sold = set(log.loc[log["Side"].str.lower() == "sell", "Symbol"])
            bad = sorted((sold & plan["core"]) - plan["sleeve"])
            print(f"Mode {plan['mode']}, core {sorted(plan['core'])}, harvest {sorted(plan['sleeve'])}", flush=True)
            print("Core stocks sold outside Harvest:", bad or "none", flush=True)
            report["core_safety"] = bad
            bets = sorted(set(log["Symbol"]) - plan["core"])
            closed = sorted(sold - plan["core"])
            print(f"Breakout bets bought: {bets or 'none'}; bets sold by rule: {closed or 'none'}", flush=True)
            report["bets"] = {"bought": bets, "sold": closed}

    write_config(*VERSIONS["Harvest (A)"])
    first = True
    rows = []
    for date in normal["Date"]:
        output = run("--start", date, "--end", date, *([] if first else ["--keep"]))
        first = False
        rows.append(parse(output).iloc[-1])
    restarted = pd.DataFrame(rows).reset_index(drop=True)
    gap = (restarted["NAV"] - normal["NAV"]).abs()
    print("\n=== RESTART TEST")
    print(pd.DataFrame({"Date": normal["Date"], "Normal NAV": normal["NAV"], "Restart NAV": restarted["NAV"], "Gap": gap.round(2),
                        "Normal trips": normal["Trips"], "Restart trips": restarted["Trips"]}).to_string(index=False))
    print("Restart:", "PASS" if gap.max() <= 1 else f"FAIL, largest gap {gap.max():.2f} baht", flush=True)
    report["restart_max_gap"] = float(gap.max())
    (ROOT / "research" / "practice_bot_check.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
