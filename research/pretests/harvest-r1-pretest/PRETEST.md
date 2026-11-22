# Harvest-R1 pre-test v1 (pre-registered, not yet run)

**Goal:** Test whether a fully invested, lot-split portfolio that closes lots only at a fixed net gain can meet all four Common Criteria in most 20-session windows, at low cost relative to buy-and-hold. This tests whether the portfolio structure qualifies. It does not test for alpha.

## Why this differs from the failed versions

- **Survival-R1** failed payoff in 12 of 12 windows and exposure in 10 of 12. Its only exit was a trend-break sell, so every closed position was a loser (median THB -5,969 per exit). It never re-entered, so median exposure was 45%. Drawdown was not the problem. The median was 1.59%, against 1.92% for the control.
- **M-Trader TPO** closed 5 of 5 round trips at a loss (THB -1,374.85) with 0.36% exposure. Each trade bought at +1 tick and sold at -1 tick on 100-share lots, so the small moves it targeted did not cover the spread plus commission.
- **Harvest-R1** reverses the exit logic. It never sells at a loss, only at a gain above cost. It re-enters the next session, so exposure stays near 80%. Positive payoff therefore comes from the rules, not from evidence of edge. The real tests are trade count in falling windows, exposure, drawdown, and how much return the churning costs compared with buy-and-hold.

## Rules (frozen; no parameter search)

- **Universe and eligibility:** Same as Survival-R1. Use the 48 bundled stocks that are eligible on the prior close (21 valid closes, and 20-session average close times volume of at least THB 100 million).
- **Entry:** At the first open of each window, put 80% of NAV in equal THB amounts per eligible stock. Split each stock's amount into **4 separate buy orders** (4 FIFO lots), rounded down to 100-share lots after costs. The 80% figure is kept from Survival-R1, not tuned.
- **Harvest exit:** For each stock, track the cost per share of its **oldest open lot**, including fill slippage. Set target L to that cost × 1.020, rounded up to the price band's tick. Sell exactly that lot when the IOC sell would fill at L or better. At most one harvest per stock per session.
- **Re-entry:** At the next session open after a harvest, buy one new lot of that stock for the THB amount the harvest released. This lot becomes the newest in FIFO order.
- **No other exits:** No stop-loss, time stop, or forced liquidation. Open lots are marked to the final close of the window.

## Costs and fill model (daily-bar proxy)

- Commission is 0.157% plus 7% VAT, or **0.16799% per side**, matching `tradeSim/CommissionService.py`.
- Slippage is **1 tick per side** (buy = price + 1 tick, sell = price − 1 tick), using the date-correct band from `tradeSim/tick_size.json`. Entries and re-entries fill at the open + 1 tick.
- A harvest fills at L when the day's High ≥ L + 1 tick. If the Open ≥ L + 1 tick, it fills at the Open − 1 tick instead. A day that only touches L does not fill.
- Net P&L per harvested lot is about 2.0% − 0.34% = **1.66% of lot value**. Each harvest-and-rebuy cycle costs about 0.34% plus 2 ticks of lot value, which reduces return but not payoff.

## Data split

| Use | Period | Notes |
|---|---|---|
| Warm-up | Before 2025-09-01 | Liquidity filter lookback only |
| **Validation** | 2025-09-01 to 2026-09-08 | The same 12 windows as Survival-R1, for a direct comparison |
| Out-of-sample (daily proxy) | 2026-09-09 to 2026-11-06 | Full 20-session windows only, used for go/no-go only |
| TradeSim tick confirmation | 2026-09-09 to 2026-09-30 (16 sessions) | One run with a new team name. Verify that `result/<name>/` does not exist first |
| Holdout | After 2026-11-16 | Untouched. New tick table. Separate step |

Before validation, the Survival-R1 control results were already seen. Window 1's control drawdown was 1.41 × SET50. It is kept as-is.

## Pass/fail

**Per window (all four required):**
1. At least 5 closed round trips
2. Mean net THB P&L per closed round trip > 0
3. Average exposure ≥ 55% (5 points above the 50% criterion)
4. Max drawdown < 1.40 × SET50 max drawdown (stricter than the 1.5× criterion)

**Validation PASS requires all of the following:**
- At least 9 of 12 windows pass all four criteria.
- The median per-window return shortfall against the control is ≤ 0.50 percentage points. The control is the same 80% equal-weight portfolio, bought and held.
- Every closed round trip has net P&L > 0. A single losing round trip is a bug, so stop and fix it. It is not a pass.

**Out-of-sample:** Every full window passes all four per-window criteria.

**TradeSim confirmation:** At the end of the run, TradeSim's own summary must show MaxDD < 1.5× benchmark, at least 5 round trips, Average Exposure ≥ 50%, and Expected Payoff > 0. The `rt_check` result must be MATCH and Win Rate must be 100%. Every partial IOC fill must be explained by the tick or daily volume cap.

**STOP:** If any gate fails, report each window with the reason it failed. Do not retune the 2.0% target, the 4-lot split, or the 80% exposure on these windows.

## Reporting

Report the following for each window: return, control return, SET50 return, the three drawdowns, round-trip count, mean payoff, exposure, number of harvests, and total cost drag. Record the SHA-256 of this plan, the script, and the inputs. Keep the work out of `tradeSim0.2.8` and `phase2b_work`.
