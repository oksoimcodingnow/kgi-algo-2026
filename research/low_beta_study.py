"""Protocol's idea: hold stocks with low beta in Recession and low correlation to SET50.

Rules fixed BEFORE looking at results:
- Recession day = SET50's 63-day change was below -5% at the previous close.
- Today's list: beta and correlation to SET50 on all Recession days so far.
- Test: at each month-end, using past data only, pick 10 stocks and hold one month, equal weight:
    Low beta = lowest 120-day beta.
    Low beta + corr = best combined rank of 120-day beta and correlation.
    Recession beta = lowest beta on past Recession days (needs 40 or more such days).
- Cost: 0.98% for each position replaced. First month pays half.
- Judge against SET50 and the equal-weight basket, overall, in Recession months and in months SET50 fell.

Uses KGI's daily data only. From D:\\Medal\\kgi-algo-2026:
    tradesim\\.venv\\Scripts\\python.exe research\\low_beta_study.py
"""
import os

import numpy as np
import pandas as pd

from regime_study import LOOKBACK, PICKS, ROOT, ROUND_TRIP, THRESHOLD, WORKSPACE, load_closes, t_stat

BETA_DAYS = 120
MIN_RECESSION_DAYS = 40


def beta_corr(returns, market):
    """Beta and correlation of each stock to the market, on days both have data."""
    rows = {}
    for symbol in returns.columns:
        pair = pd.concat([returns[symbol], market], axis=1, keys=["s", "m"]).dropna()
        if len(pair) < MIN_RECESSION_DAYS or pair["m"].var() == 0:
            continue
        rows[symbol] = {"Beta": pair["s"].cov(pair["m"]) / pair["m"].var(), "Corr": pair["s"].corr(pair["m"]),
                        "Days": len(pair)}
    return pd.DataFrame(rows).T


def recession_days(index):
    change = index / index.shift(LOOKBACK) - 1
    return (change < -THRESHOLD).shift(1, fill_value=False)


def current_list(returns, market, is_recession):
    table = beta_corr(returns[is_recession], market[is_recession])
    table["Rank"] = table["Beta"].rank() + table["Corr"].rank()
    recent = beta_corr(returns.iloc[-BETA_DAYS:], market.iloc[-BETA_DAYS:])
    table["Beta 120d"] = recent["Beta"]
    table["Corr 120d"] = recent["Corr"]
    costs = pd.read_csv(ROOT / "research" / "cost_table.csv")
    symbol_col = next(c for c in costs.columns if c.lower() in ("symbol", "sharecode", "stock"))
    cost_col = next((c for c in costs.columns if "rt" in c.lower() or "round" in c.lower()), None)
    if cost_col:
        table["RT cost"] = costs.set_index(symbol_col)[cost_col]
    return table.sort_values("Rank")


def monthly_rows(prices, index, returns, market, is_recession):
    dates = index.index.to_series()
    month_ends = dates.groupby(dates.str[:7]).last().tolist()[:-1]
    positions = [index.index.get_loc(d) for d in month_ends]
    held, rows = {}, []
    for pos, next_pos in zip(positions, positions[1:]):
        if pos < max(LOOKBACK, BETA_DAYS):
            continue
        past_r, past_m = returns.iloc[pos - BETA_DAYS + 1 : pos + 1], market.iloc[pos - BETA_DAYS + 1 : pos + 1]
        trailing = beta_corr(past_r, past_m)
        usable = prices.iloc[pos].notna() & prices.iloc[next_pos].notna()
        trailing = trailing[trailing.index.isin(usable[usable].index)]
        change = index.iloc[pos] / index.iloc[pos - LOOKBACK] - 1
        forward = prices.iloc[next_pos] / prices.iloc[pos] - 1
        screens = {
            "Low beta": trailing["Beta"].sort_values().index[:PICKS],
            "Low beta + corr": (trailing["Beta"].rank() + trailing["Corr"].rank()).sort_values().index[:PICKS],
        }
        mask = is_recession.iloc[: pos + 1]
        if mask.sum() >= MIN_RECESSION_DAYS:
            past = beta_corr(returns.iloc[: pos + 1][mask], market.iloc[: pos + 1][mask])
            past = past[past.index.isin(trailing.index)]
            screens["Recession beta"] = past["Beta"].sort_values().index[:PICKS]

        next_r, next_m = returns.iloc[pos + 1 : next_pos + 1], market.iloc[pos + 1 : next_pos + 1]
        row = {"Month end": index.index[pos],
               "Regime": "Abundance" if change > THRESHOLD else "Recession" if change < -THRESHOLD else "Normal",
               "SET50 next": index.iloc[next_pos] / index.iloc[pos] - 1,
               "Basket next": forward[trailing.index].mean()}
        for name, picks in screens.items():
            picks = set(picks)
            cost = ROUND_TRIP / 2 if name not in held else ROUND_TRIP * len(picks - held[name]) / PICKS
            held[name] = picks
            row[name] = forward[list(picks)].mean() - cost
            book = next_r[list(picks)].mean(axis=1)
            row[f"{name} beta"] = book.cov(next_m) / next_m.var()
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    os.chdir(WORKSPACE)
    pd.set_option("display.width", 220)
    prices, index = load_closes()
    returns = prices.pct_change(fill_method=None)
    market = index.pct_change(fill_method=None)
    is_recession = recession_days(index)
    print(f"Data {index.index[0]} to {index.index[-1]}; Recession days {int(is_recession.sum())}")

    table = current_list(returns, market, is_recession)
    table.round(4).to_csv(ROOT / "research" / "low_beta_list.csv", index_label="Symbol")
    print("\nLowest combined beta + correlation on Recession days:")
    print(table.head(15).drop(columns="Rank").round(3).to_string())
    print(f"\nAll stocks, median Recession beta {table['Beta'].median():.2f}, corr {table['Corr'].median():.2f}")
    print(f"Rank agreement, Recession beta vs last 120-day beta: {table['Beta'].rank().corr(table['Beta 120d'].rank()):.2f}")

    months = monthly_rows(prices, index, returns, market, is_recession)
    months.round(5).to_csv(ROOT / "research" / "low_beta_study.csv", index=False)
    print(f"\n{len(months)} monthly decisions, {months['Month end'].iloc[0]} to {months['Month end'].iloc[-1]}")
    groups = {"All": months, "Recession": months[months["Regime"] == "Recession"],
              "SET50 fell": months[months["SET50 next"] < 0], "SET50 rose": months[months["SET50 next"] > 0]}
    rows = []
    for label, part in groups.items():
        for name in ("Low beta", "Low beta + corr", "Recession beta"):
            valid = part.dropna(subset=[name])
            if len(valid) == 0:
                continue
            edge = valid[name] - valid["Basket next"]
            rows.append({"Months": label, "Screen": name, "N": len(valid),
                         "Net %": round(valid[name].mean() * 100, 2),
                         "SET50 %": round(valid["SET50 next"].mean() * 100, 2),
                         "Basket %": round(valid["Basket next"].mean() * 100, 2),
                         "vs SET50": round((valid[name] - valid["SET50 next"]).mean() * 100, 2),
                         "vs basket": round(edge.mean() * 100, 2),
                         "Beat SET50": f"{(valid[name] > valid['SET50 next']).mean():.0%}",
                         "t basket": round(t_stat(edge), 2),
                         "Next beta": round(valid[f"{name} beta"].mean(), 2)})
    print("\nScreens after cost (monthly):")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
