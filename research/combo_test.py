"""Stock-by-stock profiles, 13 portfolio combinations, and a "star" portfolio.

Rules fixed BEFORE looking at results:
- Two separate periods: Apr 2024-Sep 2025 and Oct 2025-Sep 2026. Same engine and costs as year_test.py.
  All combinations stay 95% invested, re-pick at month-end, trade at the next close.
- MRDIYT is excluded from picks (one-day 30% spike on 30 Jun 2026 that mostly reversed).
- BANK + FIN together are capped at 3 of 10 stocks.
- Star score, using only data up to the decision date (last 250 days):
    up capture = stock's mean return on SET50 up days / SET50's. Down capture = same on down days.
    Spread = up capture - down capture. Must have beta below 1.1 and round-trip cost at or below 1.3%.
    Take the 10 best spreads, at most 2 per sector (3 for BANK + FIN).
- A combination is "interesting" only if, in BOTH periods, 20-day contest windows have a positive median
  excess over SET50 and at least 90% pass the drawdown rule.
- KGI's average-profit rule needs individual trades and is NOT checked here.

Uses KGI's daily data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\combo_test.py
"""
import os

import numpy as np
import pandas as pd

from regime_study import LOOKBACK, PICKS, ROOT, WORKSPACE
from year_test import FULL, Data, contest_windows, max_dd, simulate

PERIODS = {"Apr24-Sep25": ("2024-04-01", "2025-09-30"), "Oct25-Sep26": ("2025-10-01", "2026-09-30")}
EXCLUDE = {"MRDIYT"}
BETA_DAYS = 120
CAPTURE_DAYS = 250
QUARTERS = {1: ("01-01", "03-31"), 2: ("04-01", "06-30"), 3: ("07-01", "09-30"), 4: ("10-01", "12-31")}


class Pickers:
    def __init__(self, data):
        self.d = data
        self.ma50 = data.marks.rolling(50).mean()
        self.beta_cache = {}
        self.groups = data.sector.replace({"BANK": "FINANCIAL", "FIN": "FINANCIAL"})

    def names(self, pos):
        usable = self.d.usable(pos)
        return [s for s in usable[usable].index if s not in EXCLUDE]

    def betas(self, pos):
        if pos not in self.beta_cache:
            window = self.d.returns.iloc[pos - BETA_DAYS + 1 : pos + 1]
            market = self.d.market.iloc[pos - BETA_DAYS + 1 : pos + 1]
            self.beta_cache[pos] = pd.Series({s: window[s].cov(market) / market[window[s].notna()].var()
                                              for s in self.names(pos) if window[s].notna().sum() >= 100}).sort_values()
        return self.beta_cache[pos]

    def momentum(self, pos):
        score = self.d.prices.iloc[pos - 5] / self.d.prices.iloc[pos - LOOKBACK] - 1
        return score[self.names(pos)].dropna().sort_values(ascending=False)

    def capped(self, ranked, n=PICKS, sector_cap=None):
        picks, counts = [], {}
        for symbol in ranked:
            group = self.groups[symbol]
            cap = 3 if group == "FINANCIAL" else sector_cap
            if cap is not None and counts.get(group, 0) >= cap:
                continue
            picks.append(symbol)
            counts[group] = counts.get(group, 0) + 1
            if len(picks) == n:
                break
        return picks

    def low_beta(self, pos, held):
        return self.capped(self.betas(pos).index)

    def winners(self, pos, held):
        low = self.betas(pos).index[:20]
        return self.capped(self.momentum(pos).reindex(low).sort_values(ascending=False).index)

    def low_beta_trend(self, pos, held):
        order = self.betas(pos).index
        above = [s for s in order if self.d.marks[s].iat[pos] > self.ma50[s].iat[pos]]
        return self.capped(above + [s for s in order if s not in above])

    def barbell(self, pos, held):
        core = self.capped(self.betas(pos).index, n=7)
        return core + [s for s in self.momentum(pos).index if s not in core][:3]

    def switch(self, pos, held):
        if self.d.regime(pos) == "Abundance":
            return self.capped(self.momentum(pos).index)
        return self.low_beta(pos, held)

    def two_per_sector(self, pos, held):
        return self.capped(self.betas(pos).index, sector_cap=2)

    def slow_low_beta(self, pos, held):
        order = list(self.betas(pos).index)
        keep = [s for s in order[:20] if s in held]
        return self.capped(keep + [s for s in order if s not in keep])

    def slow_winners(self, pos, held):
        low = self.betas(pos).index[:25]
        keep = [s for s in low if s in held]
        ranked = self.momentum(pos).reindex(low).sort_values(ascending=False).index
        return self.capped(keep + [s for s in ranked if s not in keep])

    def cheap_low_beta(self, pos, held):
        return self.capped([s for s in self.betas(pos).index if self.d.half_cost[s] * 2 <= 0.011])

    def lagging_groups(self, pos):
        """Sector groups that lagged SET50 in the coming quarter in every past year (2 or more)."""
        next_date = self.d.dates[min(pos + 1, len(self.d.dates) - 1)]
        year, quarter = int(next_date[:4]), (int(next_date[5:7]) - 1) // 3 + 1
        out = set()
        for group, members in self.groups.groupby(self.groups):
            series = self.d.returns[list(members.index)].mean(axis=1)
            gaps = []
            for y in range(2023, year + 1):
                first, last = f"{y}-{QUARTERS[quarter][0]}", f"{y}-{QUARTERS[quarter][1]}"
                if first < self.d.dates[0] or last >= self.d.dates[pos]:
                    continue
                mask = (series.index >= first) & (series.index <= last)
                gaps.append((1 + series[mask].fillna(0)).prod() - (1 + self.d.market[mask].fillna(0)).prod())
            if len(gaps) >= 2 and all(g < 0 for g in gaps):
                out.add(group)
        return out

    def season_low_beta(self, pos, held):
        avoid = self.lagging_groups(pos)
        return self.capped([s for s in self.betas(pos).index if self.groups[s] not in avoid])

    def capture(self, pos):
        window = self.d.returns.iloc[max(1, pos - CAPTURE_DAYS + 1) : pos + 1]
        market = self.d.market.iloc[max(1, pos - CAPTURE_DAYS + 1) : pos + 1]
        rows = {}
        for symbol in self.names(pos):
            pair = pd.concat([window[symbol], market], axis=1, keys=["s", "m"]).dropna()
            if len(pair) < 100:
                continue
            up, down = pair[pair["m"] > 0], pair[pair["m"] < 0]
            up_capture = up["s"].mean() / up["m"].mean()
            down_capture = down["s"].mean() / down["m"].mean()
            rows[symbol] = {"Up": up_capture, "Down": down_capture, "Spread": up_capture - down_capture,
                            "Beta": pair["s"].cov(pair["m"]) / pair["m"].var()}
        return pd.DataFrame(rows).T

    def stars(self, pos):
        table = self.capture(pos)
        cost = pd.Series(self.d.half_cost) * 2
        good = table[(table["Beta"] < 1.1) & (cost.reindex(table.index) <= 0.013)]
        return self.capped(good.sort_values("Spread", ascending=False).index, sector_cap=2)

    def stars_quarterly(self, pos, held):
        if held and int(self.d.dates[pos][5:7]) % 3 != 0:
            return held
        return self.stars(pos)

    def frozen_stars(self):
        picks = []

        def choose(pos, held):
            if not picks:
                picks.extend(self.stars(pos))
            return list(picks)
        return choose


def combos(data, p):
    return {
        "Always 95% (liquid)": lambda: (lambda pos, held: data.liquid(pos)),
        "Low beta": lambda: p.low_beta,
        "Low beta + winners": lambda: p.winners,
        "Low beta + trend": lambda: p.low_beta_trend,
        "Barbell 7 beta + 3 mom": lambda: p.barbell,
        "Switch mom/low beta": lambda: p.switch,
        "Low beta, 2 per sector": lambda: p.two_per_sector,
        "Slow low beta": lambda: p.slow_low_beta,
        "Slow winners": lambda: p.slow_winners,
        "Cheap low beta": lambda: p.cheap_low_beta,
        "Season-filter low beta": lambda: p.season_low_beta,
        "Stars, quarterly": lambda: p.stars_quarterly,
        "Stars, frozen at start": p.frozen_stars,
    }


def monthly_returns(nav):
    last = nav.groupby(nav.index.str[:7]).last()
    return last.pct_change().dropna()


def run_combos(data, p):
    rows, recession = [], {}
    for period, (first, last) in PERIODS.items():
        for name, factory in combos(data, p).items():
            curve, cost, traded = simulate(data, name, first, last, choose=factory(), target=lambda pos: FULL, has_brake=False)
            bench = data.index.reindex(curve.index)
            windows = contest_windows(curve["NAV"], curve["Exposure"], bench)
            total = curve["NAV"].iat[-1] / curve["NAV"].iat[0] - 1
            market = bench.iat[-1] / bench.iat[0] - 1
            dd = max_dd(curve["NAV"])
            rows.append({"Period": period, "Combo": name, "Ret %": total * 100, "SET50 %": market * 100,
                         "Excess": (total - market) * 100, "Max DD %": dd * 100,
                         "SET50 DD": max_dd(bench) * 100, "Calmar": total / dd, "Cost %": cost * 100,
                         "DD pass %": windows["dd_ok"].mean() * 100, "Beat %": windows["beat"].mean() * 100,
                         "Alpha-ok %": windows["alpha"].mean() * 100, "Med excess": windows["excess"].median() * 100})
            months = monthly_returns(curve["NAV"])
            bench_months = monthly_returns(bench)
            for month in months.index:
                before = int(np.searchsorted(data.dates, f"{month}-01")) - 1
                if data.regime(before) == "Recession":
                    recession.setdefault(name, []).append((months[month], bench_months[month]))
    return pd.DataFrame(rows), recession


def trend_gain(data, p, symbol, first="2024-04-01", last="2026-09-30"):
    a, b = int(np.searchsorted(data.dates, first)) - 1, int(np.searchsorted(data.dates, last, side="right")) - 1
    close, ma = data.marks[symbol], p.ma50[symbol]
    if pd.isna(data.prices[symbol].iat[a]) or pd.isna(ma.iat[a]):
        return np.nan
    nav, invested, pending = 1.0, bool(close.iat[a] > ma.iat[a]), None
    nav *= 1 - data.half_cost[symbol] if invested else 1
    for t in range(a + 1, b + 1):
        if invested:
            nav *= close.iat[t] / close.iat[t - 1]
        if pending is not None and pending != invested:
            nav *= 1 - data.half_cost[symbol]
            invested = pending
        pending = None
        if data.week_end[t]:
            pending = bool(close.iat[t] > ma.iat[t])
    hold = (close.iat[b] / close.iat[a]) * (1 - data.half_cost[symbol])
    return (nav - hold) * 100


def stock_profiles(data, p):
    last_pos = len(data.dates) - 1
    capture = p.capture(last_pos)
    start, end = int(np.searchsorted(data.dates, "2025-10-01")) - 1, int(np.searchsorted(data.dates, "2026-09-30", side="right")) - 1
    market_year = data.index.iat[end] / data.index.iat[start] - 1
    index_months = monthly_returns(data.index.iloc[start : end + 1])
    rows = {}
    for symbol in data.prices.columns:
        series = data.prices[symbol]
        row = {"Sector": data.sector[symbol], "RT %": data.half_cost[symbol] * 200}
        if symbol in capture.index:
            row.update({k: capture.at[symbol, k] for k in ("Beta", "Up", "Down", "Spread")})
        if pd.notna(series.iat[start]):
            path = series.iloc[start : end + 1]
            row["1Y %"] = (path.iat[-1] / path.iat[0] - 1) * 100
            row["vs SET50"] = row["1Y %"] - market_year * 100
            row["1Y DD %"] = max_dd(path) * 100
            row["Mths beat"] = int((monthly_returns(path) > index_months).sum())
        strong, weak = [], []
        for q, (a, b) in QUARTERS.items():
            gaps = []
            for y in (2023, 2024, 2025, 2026):
                first, last = f"{y}-{a}", f"{y}-{b}"
                if first < data.dates[0] or last > "2026-09-30":
                    continue
                mask = (series.index >= first) & (series.index <= last)
                if series[mask].notna().sum() < 40:
                    continue
                gaps.append((1 + data.returns[symbol][mask].fillna(0)).prod() - (1 + data.market[mask].fillna(0)).prod())
            if len(gaps) == 3 and all(g > 0 for g in gaps):
                strong.append(f"Q{q}")
            if len(gaps) == 3 and all(g < 0 for g in gaps):
                weak.append(f"Q{q}")
        row["Strong Q"], row["Weak Q"] = " ".join(strong), " ".join(weak)
        wins, count = 0, 0
        for y in (2023, 2024, 2025):
            mask = (series.index >= f"{y}-12-17") & (series.index <= f"{y + 1}-01-15")
            if series[mask].notna().sum() >= 10:
                count += 1
                wins += (1 + data.returns[symbol][mask].fillna(0)).prod() > (1 + data.market[mask].fillna(0)).prod()
        row["Contest win"] = f"{wins}/{count}" if count else ""
        row["Trend-hold"] = trend_gain(data, p, symbol)
        rows[symbol] = row
    return pd.DataFrame(rows).T


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_rows", 120)
    data = Data()
    p = Pickers(data)

    profiles = stock_profiles(data, p)
    profiles.to_csv(ROOT / "research" / "stock_profiles.csv", index_label="Symbol")
    numeric = ["RT %", "Beta", "Up", "Down", "Spread", "1Y %", "vs SET50", "1Y DD %", "Trend-hold"]
    shown = profiles.copy()
    shown[numeric] = shown[numeric].astype(float).round(2)
    print("STOCK PROFILES, best capture spread first (capture and beta use last 250 days to 6 Nov 2026)")
    print(shown.sort_values("Spread", ascending=False).to_string())
    trend = pd.to_numeric(profiles["Trend-hold"], errors="coerce").dropna()
    print(f"\nWeekly 50-day trend filter beat holding in {(trend > 0).sum()} of {len(trend)} stocks, median {trend.median():+.1f} points")

    results, recession = run_combos(data, p)
    results.round(3).to_csv(ROOT / "research" / "combo_results.csv", index=False)
    for period in PERIODS:
        print(f"\nCOMBINATIONS {period}")
        print(results[results["Period"] == period].drop(columns="Period").round(2).to_string(index=False))

    wide = results.pivot(index="Combo", columns="Period", values=["Med excess", "DD pass %"])
    passed = [c for c in wide.index if all(wide.loc[c, ("Med excess", x)] > 0 and wide.loc[c, ("DD pass %", x)] >= 90 for x in PERIODS)]
    print("\nInteresting by the fixed rule:", passed or "none")

    print("\nMonths labeled Recession (both periods):")
    for name, pairs in recession.items():
        ours, theirs = np.mean([a for a, _ in pairs]) * 100, np.mean([b for _, b in pairs]) * 100
        print(f"  {name:26s} n={len(pairs)}  {ours:+.2f}% vs SET50 {theirs:+.2f}%")

    star_date = int(np.searchsorted(data.dates, "2025-10-01")) - 2
    print(f"\nStars chosen with data to {data.dates[star_date]}:", " ".join(p.stars(star_date)))
    latest = p.stars(len(data.dates) - 1)
    print(f"Stars chosen with data to {data.dates[-1]}:", " ".join(latest))
    print(p.capture(len(data.dates) - 1).loc[latest].round(2).to_string())


if __name__ == "__main__":
    main()
