# Harvest-R2 pre-test v1 (pre-registered, not yet run)

**Goal:** Test whether a buy-and-hold core plus a small harvest sleeve on separate symbols can meet all four Common Criteria in most 20-session windows at a **median cost of no more than 0.20 percentage points (pp) against buy-and-hold**. This is still a test of the portfolio structure, not of alpha. If it passes, alpha signals are added to it as a later step.

## What changed from Harvest-R1 and why

Harvest-R1 stopped with 12 of 12 windows passing the per-window checks, but a median shortfall of 1.34 pp against a 0.50 pp limit. Its shortfall was almost all trading cost (median 1.26 pp; residual median 0.00 pp), because it made 68–347 harvests per window. Codex's audit split the 8.17 pp exposure gap into 4.09 pp from cash waiting overnight, 3.88 pp from 100-share rounding on rebuys, 0.59 pp from rebuy prices and fees, and −0.39 pp from the NAV denominator.

| Problem in R1 | R2 rule |
|---|---|
| All 48 symbols harvested, every lot cycling | Only 8 sleeve symbols harvest. The 40 core symbols are bought once and never sold |
| A core lot and a sleeve lot in the same symbol would collide under FIFO | Core and sleeve symbols never overlap within a window |
| Rebuying with sale proceeds lost shares to rounding | Rebuy exactly the number of shares sold (already whole 100-share lots) |
| Unlimited harvests | At most 20 harvests per window. After that, the sleeve holds |
| High tick cost on cheap stocks | Choose sleeve symbols by lowest one-tick cost |

These changes were designed after seeing Harvest-R1's validation windows. That is why R2 is validated on earlier dates that neither Harvest-R1 nor Survival-R1 used.

## Rules (frozen; no parameter search)

- **Eligibility:** Same as R1. A stock is eligible if it has 21 valid closes and a prior 20-session average close × volume of at least THB 100 million, measured on the close before the window starts.
- **Sleeve selection (fixed for the window):** Rank eligible stocks by one-tick cost, meaning the tick size (from the date-correct `tradeSim/tick_size.json` table) divided by the prior close. The **8 lowest** form the sleeve. Break ties by higher 20-session traded value, then by symbol. The rest form the core.
- **Entry:** At the window's first open, invest 80% of NAV in equal THB amounts per eligible stock, matching the control's weights.
  - **Core symbols:** one buy order each, so one lot.
  - **Sleeve symbols:** the allocation is split into **4 buy orders** (4 lots).
  - All volumes are rounded down to 100 shares after costs.
- **Harvest:** For a sleeve symbol, L = cost per share of its oldest open lot (including slippage) × **1.010**, rounded up to the tick. Sell exactly that lot when the IOC sell would fill at L or better.
  - At most one harvest per symbol per session.
  - Stop harvesting once the window has **20 harvests**.
- **Rebuy:** At the next open, buy **the same share count** that was sold, as one new lot (newest in FIFO order). If cash is short, buy the largest whole 100-share lot that fits and record the shortfall.
- **No other trades.** No stops, no forced exits. Mark open lots to the final close.
- **Cash record:** Log the cash balance after every fill. For each rebuy, also log the THB difference between sale proceeds and rebuy cost.

## Costs and fill model (daily-bar proxy, as in R1)

- Commission is 0.16799% per side (0.157% plus 7% VAT). Slippage is one tick per side, using the date-correct tick table.
- **Entries and rebuys** fill at the open + 1 tick.
- **Harvests** fill at L if the day's High ≥ L + 1 tick, or at the Open − 1 tick if the Open ≥ L + 1 tick. A touch alone does not fill.
- **Hypotheses to test, not assumptions:**
  - A harvested lot nets about 1.0% − 0.34% ≈ 0.66% of lot value.
  - Each harvest-and-rebuy costs about 0.34% plus 2 ticks.
  - With a lot of about THB 42k and at most 20 cycles, projected incremental cost drag is about 0.1 pp.

## Data split (labels are exact)

| Use | Period | Prior use |
|---|---|---|
| Warm-up | 2023-09-21 to 2023-10-23 | 21 sessions for the eligibility filter |
| **Validation (gating)** | 22 windows, 2023-10-24 to 2025-08-18 | Not used by Survival-R1 or Harvest-R1. **Precision-R1 used 2024-05-27 to 2025-08-29 as training and the earlier part as indicator warm-up.** Its rules, which were a different hypothesis, are not reused here |
| Unused gap | 2025-08-19 to 2025-08-29 | Partial window, skipped |
| Seen (informational only) | 12 R1 windows, 2025-09-01 to 2026-09-08 | Survival-R1 and Harvest-R1 validation, and Precision-R1 validation. R2's design was informed by R1's results there. Reported but not gating |
| Out-of-sample (gating, daily proxy) | 2 windows, 2026-09-09 to 2026-11-06 | Not used by any pre-test. Sept 9 is the bundled example baseline. **Sept 10–16 was used for the 5-stock TPO smoke run** |
| TradeSim tick confirmation | 2026-09-09 to 2026-09-30 (16 sessions) | Same days as the first OOS window. Tests fills and FIFO, not new evidence |
| **Final holdout** | After 2026-11-16 | Untouched. Uses the new tick table. Final check only |

## Pass/fail

**Per window (all four required):** at least 5 closed round trips, mean net THB per closed round trip > 0, average exposure ≥ 55%, and max drawdown < 1.40 × SET50 max drawdown.

**Validation PASS requires all of the following:**
1. At least **17 of 22** windows pass all four per-window checks (75%, rounded up).
2. The median shortfall against the control is **≤ 0.20 pp**, and no window's shortfall exceeds **0.50 pp**. The control is the same 80% equal-weight portfolio across all eligible symbols, held as one lot per symbol.
3. The median exposure gap against the control is **≤ 1.0 pp**. This tests the rounding fix.
4. Every closed round trip nets > 0, and no core symbol is ever sold. A violation is a bug, so stop and fix it rather than count a pass.

**OOS PASS:** Both windows pass all four per-window checks, and each window's shortfall is ≤ 0.50 pp.

**TradeSim PASS:** TradeSim's end-of-run summary shows MaxDD < 1.5 × benchmark, at least 5 round trips, Average Exposure ≥ 50%, and Expected Payoff > 0. In addition:
- `rt_check` is MATCH and Win Rate is 100%.
- Every sell is matched to a sleeve lot, never a core lot.
- Every partial fill is explained by the tick or daily volume cap.
- Rebuy share counts match the harvested share counts, or the cash shortfall is recorded.

**STOP:** Stop at the first failing stage. Report every window and the reason it failed. Do not retune the 8 symbols, the 4 lots, the 1.0% target, the cap of 20, or the 80% entry.

## Reporting

For each window, report:
- return for the strategy, the control, and SET50, plus the shortfall split into incremental cost and residual;
- the three drawdowns;
- round trips, harvests, mean payoff, and lowest payoff;
- exposure for the strategy and the control, and the exposure gap;
- the sleeve symbols;
- the cash difference on rebuys, and any rebuy shortfall.

Record the SHA-256 of this plan, the script, the inputs, `tick_size.json`, and `CommissionService.py`. Use a new folder `harvest-r2-pretest/`. Do not modify `harvest-r1-pretest/`, `tradeSim0.2.8`, or `phase2b_work`.
