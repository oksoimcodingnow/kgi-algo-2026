"""One-year test of four portfolio versions, by month and quarter, plus a sector season check.

Rules fixed BEFORE looking at results:
- Period: 1 Oct 2025 to 30 Sep 2026 (four full calendar quarters). Daily closes from KGI's data.
- A signal at one close trades at the NEXT close. Each baht traded pays half that stock's round-trip cost.
- Stocks are re-picked at each month-end, 10 stocks, equal weight. Exposure is checked weekly and only
  changes if the target is more than 10 points away.
- Liquid 10 = highest 60-day traded value.
- Versions:
    Always 95%  = Liquid 10 at 95%.
    Regime      = Momentum 10 in Abundance, else Liquid 10. Exposure 95 / 80 / 60% (Abundance / Normal / Recession).
    Volatility  = same picks. Exposure = 95% x usual SET50 vol / 20-day vol, kept within 60-95%.
    Low beta    = 10 lowest 120-day betas, at most 3 from BANK + FIN, at 95%.
- Brake (Regime and Volatility): if the month's drawdown passes both 1.2x SET50's and 1.5%, go to 60%.
- Contest check: every 20-day window in the year, charging an entry cost. KGI's average-profit rule
  needs individual trades, so this daily test does NOT check it.
- Season: sector minus SET50, complete quarters Q4 2023 to Q3 2026. Tourism high season = Nov-Feb, low = Jun-Sep.

Uses KGI's daily data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\year_test.py
"""
import os

import numpy as np
import pandas as pd

from regime_study import LOOKBACK, PICKS, ROOT, THRESHOLD, WORKSPACE, load_closes

START, END = "2025-10-01", "2026-09-30"
FULL, FLOOR, BAND = 0.95, 0.60, 0.10
BRAKE, MIN_BRAKE_DD = 1.2, 0.015
BETA_DAYS = 120
ENTRY_COST = 0.0049
VERSIONS = ["Always 95%", "Regime", "Volatility", "Low beta"]
TOURISM = ["MINT", "AOT", "THAI", "AWC"]


class Data:
    def __init__(self):
        self.prices, self.index = load_closes()
        self.marks = self.prices.ffill()
        self.returns = self.prices.pct_change(fill_method=None)
        self.market = self.index.pct_change(fill_method=None)
        volume = {s: pd.read_csv(os.path.join("marketInfo", "daily_history", f"{s}.csv")).set_index("Date")["Volume"]
                  for s in self.prices.columns}
        self.traded = pd.DataFrame(volume).reindex(self.prices.index) * self.prices
        info = pd.read_csv("marketInfo/symbolSET50/Symbol_SET50.csv")
        info.columns = info.columns.str.strip()
        self.sector = info.assign(Symbol=info["Symbol"].str.strip(), Sector=info["Sector"].str.strip()
                                  ).set_index("Symbol")["Sector"]
        costs = pd.read_csv(ROOT / "research" / "cost_table.csv").set_index("Symbol")["RoundTrip %"] / 200
        self.half_cost = costs.reindex(self.prices.columns).fillna(ENTRY_COST).to_dict()
        self.vol20 = self.market.rolling(20).std()
        self.dates = list(self.index.index)
        as_dates = pd.to_datetime(self.index.index)
        iso = as_dates.isocalendar()
        week = iso["year"].astype(str).values + "-" + iso["week"].astype(str).values
        self.week_end = [i == len(week) - 1 or week[i] != week[i + 1] for i in range(len(week))]
        self.month_end = [i == len(self.dates) - 1 or self.dates[i][:7] != self.dates[i + 1][:7]
                          for i in range(len(self.dates))]

    def regime(self, pos):
        change = self.index.iloc[pos] / self.index.iloc[pos - LOOKBACK] - 1
        return "Abundance" if change > THRESHOLD else "Recession" if change < -THRESHOLD else "Normal"

    def usable(self, pos):
        return (self.prices.iloc[: pos + 1].notna().sum() >= BETA_DAYS) & self.prices.iloc[pos].notna()

    def liquid(self, pos):
        value = self.traded.iloc[pos - 59 : pos + 1].mean()
        return list(value[self.usable(pos)].sort_values(ascending=False).index[:PICKS])

    def momentum(self, pos):
        score = self.prices.iloc[pos - 5] / self.prices.iloc[pos - LOOKBACK] - 1
        return list(score[self.usable(pos)].dropna().sort_values(ascending=False).index[:PICKS])

    def low_beta(self, pos):
        window = self.returns.iloc[pos - BETA_DAYS + 1 : pos + 1]
        market = self.market.iloc[pos - BETA_DAYS + 1 : pos + 1]
        betas = {s: window[s].cov(market) / market[window[s].notna()].var()
                 for s in self.usable(pos)[lambda x: x].index if window[s].notna().sum() >= 100}
        picks, financials = [], 0
        for symbol in pd.Series(betas).sort_values().index:
            is_financial = self.sector[symbol] in ("BANK", "FIN")
            if is_financial and financials >= 3:
                continue
            picks.append(symbol)
            financials += is_financial
            if len(picks) == PICKS:
                break
        return picks

    def choose(self, version, pos):
        if version == "Always 95%":
            return self.liquid(pos)
        if version == "Low beta":
            return self.low_beta(pos)
        return self.momentum(pos) if self.regime(pos) == "Abundance" else self.liquid(pos)

    def target(self, version, pos):
        if version == "Regime":
            return {"Abundance": 0.95, "Normal": 0.80, "Recession": 0.60}[self.regime(pos)]
        if version == "Volatility":
            usual = self.vol20.iloc[: pos + 1].median()
            return float(np.clip(FULL * usual / self.vol20.iloc[pos], FLOOR, FULL))
        return FULL


def simulate(data, version, first=START, last=END, choose=None, target=None, has_brake=None):
    start = int(np.searchsorted(data.dates, first)) - 1
    end = int(np.searchsorted(data.dates, last, side="right")) - 1
    choose = choose or (lambda pos, held: data.choose(version, pos))
    target = target or (lambda pos: data.target(version, pos))
    has_brake = version in ("Regime", "Volatility") if has_brake is None else has_brake
    cash, holdings, rows = 1.0, {}, []
    pending = ("rebalance", choose(start - 1, []), target(start - 1))
    total_cost, total_traded, peak, bench_peak, bench_dd = 0.0, 0.0, 1.0, 1.0, 0.0

    for t in range(start, end + 1):
        if t > start:
            for symbol in holdings:
                holdings[symbol] *= data.marks[symbol].iat[t] / data.marks[symbol].iat[t - 1]
        nav = cash + sum(holdings.values())

        if pending:
            kind, picks, goal = pending
            if kind == "rebalance":
                wanted = {s: nav * goal / len(picks) for s in picks}
            else:
                invested = sum(holdings.values())
                wanted = {s: v * nav * goal / invested for s, v in holdings.items()}
            traded = {s: abs(wanted.get(s, 0.0) - holdings.get(s, 0.0)) for s in set(wanted) | set(holdings)}
            cost = sum(v * data.half_cost[s] for s, v in traded.items())
            total_cost += cost
            total_traded += sum(traded.values())
            holdings = wanted
            nav -= cost
            cash = nav - sum(holdings.values())

        exposure = sum(holdings.values()) / nav
        rows.append({"Date": data.dates[t], "NAV": nav, "Exposure": exposure})

        if t == start or data.dates[t][:7] != data.dates[t - 1][:7]:
            peak, bench_peak, bench_dd = nav, data.index.iat[t], 0.0
        peak, bench_peak = max(peak, nav), max(bench_peak, data.index.iat[t])
        bench_dd = max(bench_dd, 1 - data.index.iat[t] / bench_peak)
        breach = has_brake and (1 - nav / peak) > max(BRAKE * bench_dd, MIN_BRAKE_DD)

        pending = None
        if t == end:
            break
        goal = FLOOR if breach else target(t)
        if data.month_end[t] and t != start:
            pending = ("rebalance", choose(t, list(holdings)), goal)
        elif breach and exposure > FLOOR + 0.02:
            pending = ("scale", None, FLOOR)
        elif data.week_end[t] and abs(goal - exposure) > BAND:
            pending = ("scale", None, goal)

    curve = pd.DataFrame(rows).set_index("Date")
    return curve, total_cost, total_traded


def max_dd(path):
    values = np.asarray(path, dtype=float)
    peak = np.maximum.accumulate(values)
    return float(((peak - values) / peak).max())


def period_table(curves, labels):
    """Return and drawdown for each period, each starting from the previous period's last close."""
    out = {}
    for name, nav in curves.items():
        ret, dd = {}, {}
        for period in pd.unique(labels[1:]):
            where = np.flatnonzero(labels == period)
            path = nav.iloc[where[0] - 1 : where[-1] + 1]
            ret[period], dd[period] = path.iloc[-1] / path.iloc[0] - 1, max_dd(path)
        out[name], out[f"{name} DD"] = pd.Series(ret), pd.Series(dd)
    return pd.DataFrame(out) * 100


def contest_windows(nav, exposure, bench):
    rows = []
    for w in range(len(nav) - 20):
        path = nav.iloc[w : w + 21].to_numpy() / nav.iat[w]
        path[1:] *= 1 - exposure.iat[w] * ENTRY_COST
        market = bench.iloc[w : w + 21].to_numpy() / bench.iat[w]
        ret, excess = path[-1] - 1, path[-1] - market[-1]
        dd_ok = max_dd(path) < 1.5 * max_dd(market)
        rows.append({"excess": excess, "dd_ok": dd_ok, "beat": excess >= 0, "alpha": dd_ok and ret >= 0 and excess >= 0})
    return pd.DataFrame(rows)


def sector_groups(data):
    labels = data.sector.replace({"CONMAT": "Industrial", "PKG": "Industrial", "PETRO": "Industrial", "TRANS": "Industrial",
                                  "TOURISM": "Tourism-linked", "FOOD": "Food"})
    labels[TOURISM] = "Tourism-linked"
    return {name: data.returns[list(group.index)].mean(axis=1) for name, group in labels.groupby(labels)}


def excess_between(series, market, first, last):
    mask = (series.index >= first) & (series.index <= last)
    return (1 + series[mask].fillna(0)).prod() - (1 + market[mask].fillna(0)).prod()


def season_tables(data):
    groups = sector_groups(data)
    quarters = [(y, q) for y in (2023, 2024, 2025, 2026) for q in (1, 2, 3, 4)
                if (2023, 4) <= (y, q) <= (2026, 3)]
    bounds = {1: ("01-01", "03-31"), 2: ("04-01", "06-30"), 3: ("07-01", "09-30"), 4: ("10-01", "12-31")}
    quarter_rows = {}
    for name, series in groups.items():
        cells = {}
        for q in (1, 2, 3, 4):
            values = [excess_between(series, data.market, f"{y}-{bounds[q][0]}", f"{y}-{bounds[q][1]}")
                      for y, qq in quarters if qq == q]
            cells[f"Q{q}"] = f"{np.mean(values) * 100:+.1f} ({sum(v > 0 for v in values)}/{len(values)})"
        quarter_rows[name] = cells

    window_rows = {}
    for name, series in groups.items():
        window_rows[name] = {f"{y}/{str(y + 1)[2:]}": round(excess_between(series, data.market, f"{y}-12-17", f"{y + 1}-01-15") * 100, 2)
                             for y in (2023, 2024, 2025)}

    tourism_rows = {}
    for name in ("Tourism-linked", "Food"):
        for y in (2023, 2024, 2025):
            tourism_rows[(name, f"High Nov {y}-Feb {y + 1}")] = excess_between(groups[name], data.market, f"{y}-11-01", f"{y + 1}-02-28")
        for y in (2024, 2025, 2026):
            tourism_rows[(name, f"Low Jun-Sep {y}")] = excess_between(groups[name], data.market, f"{y}-06-01", f"{y}-09-30")
    return pd.DataFrame(quarter_rows).T, pd.DataFrame(window_rows).T, pd.Series(tourism_rows) * 100


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)
    data = Data()
    curves, exposures, costs = {}, {}, {}
    for version in VERSIONS:
        curve, cost, traded = simulate(data, version)
        curves[version], exposures[version], costs[version] = curve["NAV"], curve["Exposure"], (cost, traded)

    dates = curves[VERSIONS[0]].index
    bench = data.index.reindex(dates)
    all_curves = {"SET50": bench / bench.iat[0], **curves}
    months = np.array([d[:7] for d in dates])
    quarters = np.array([f"{d[:4]} Q{(int(d[5:7]) - 1) // 3 + 1}" for d in dates])

    monthly = period_table(all_curves, months)
    quarterly = period_table(all_curves, quarters)
    return_cols = ["SET50", *VERSIONS]
    regimes = {}
    for m in monthly.index:
        last_before = np.searchsorted(data.dates, f"{m}-01") - 1
        regimes[m] = data.regime(last_before)
    shown = monthly[return_cols].round(2)
    shown.insert(0, "Market label", pd.Series(regimes))
    print(f"Period {dates[1]} to {dates[-1]} ({len(dates) - 1} trading days)\n\nMONTHLY RETURN %")
    print(shown.to_string())
    print("\nQUARTERLY RETURN %")
    print(quarterly[return_cols].round(2).to_string())
    print("\nQUARTERLY MAX DD %")
    print(quarterly[[f"{c} DD" for c in return_cols]].round(2).to_string())
    monthly.round(3).to_csv(ROOT / "research" / "year_test_monthly.csv", index_label="Month")
    quarterly.round(3).to_csv(ROOT / "research" / "year_test_quarterly.csv", index_label="Quarter")

    rows = []
    for name in return_cols:
        nav = all_curves[name]
        row = {"Version": name, "Return %": (nav.iat[-1] / nav.iat[0] - 1) * 100, "Max DD %": max_dd(nav) * 100}
        row["Calmar"] = row["Return %"] / row["Max DD %"]
        row["Months beat"] = "" if name == "SET50" else f"{(monthly[name] > monthly['SET50']).sum()}/12"
        if name != "SET50":
            cost, traded = costs[name]
            row.update({"Avg exp %": exposures[name].mean() * 100, "Cost %": cost * 100, "Turnover x": traded})
            windows = contest_windows(nav, exposures[name], bench)
            row.update({"Windows": len(windows), "DD pass %": windows["dd_ok"].mean() * 100,
                        "Beat SET50 %": windows["beat"].mean() * 100, "Alpha-eligible %": windows["alpha"].mean() * 100,
                        "Median excess %": windows["excess"].median() * 100})
        rows.append(row)
    print("\nFULL YEAR AND 20-DAY CONTEST WINDOWS (average-profit rule not checked)")
    print(pd.DataFrame(rows).round(2).fillna("").to_string(index=False))

    by_quarter, windows, seasons = season_tables(data)
    print("\nSECTOR MINUS SET50 BY QUARTER, mean % (years ahead of SET50 / years)")
    print(by_quarter.to_string())
    print("\nSECTOR MINUS SET50 IN THE CONTEST WINDOW (17 Dec-15 Jan), %")
    print(windows.to_string())
    print("\nFOOD AND TOURISM-LINKED, SEASON MINUS SET50, %")
    print(seasons.round(2).to_string())
    by_quarter.to_csv(ROOT / "research" / "year_test_sector_quarters.csv", index_label="Sector")


if __name__ == "__main__":
    main()
