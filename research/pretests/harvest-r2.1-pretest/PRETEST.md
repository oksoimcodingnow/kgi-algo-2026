# Harvest-R2.1 pre-test v1: entry-sizing fix (pre-registered, not yet run)

**Goal:** Fix the sleeve's entry rounding error, which made Harvest-R2 fail its exposure gate. Then check whether the core-plus-sleeve structure meets every frozen gate. **This is a structural test.** Passing would not show any return advantage over buy-and-hold. That needs a separate, later test.

## What R2 and R3 showed

- **R2 STOP.** 20 of 22 windows passed the per-window checks. The median shortfall was 0.06 pp against a 0.20 pp limit, and the worst window was 0.27 pp against 0.50 pp. **The median exposure gap was 2.25 pp against a 1.0 pp limit.**
- **The cause was entry rounding.** R2 rounded each of a sleeve stock's 4 lots down to 100 shares separately, which lost most on high-priced stocks. For example, BH at THB 262 got 400 shares against the control's 700. **This accounts for 1.84 pp of the 2.25 pp median gap.** Overnight cash and rebuys account for the rest.
- **R3 (Volume Profile P-shape) STOP.** It had 4 wins, 7 losses, and 11 ties against the 16 wins required. Six windows had no P-shape qualifiers. In five more, every qualifier was already in R2's sleeve, so 11 windows had the same sleeve. **R3's selector is not carried forward.**

## The only change from R2: sleeve entry sizing

Everything else is unchanged from `harvest-r2-pretest/PRETEST.md`, including:
- the tick-cost sleeve selection (not R3's profile selector);
- separate core and sleeve symbols;
- 80% equal-weight entry and one lot per core symbol;
- the +1.0% harvest on the oldest lot, with at most 20 harvests per window;
- rebuys of the same share count;
- costs, fill model, control, and logging.

For each sleeve symbol at the window's first open:

1. **Total shares first.** Compute S, the share count the control buys for that symbol, using the control's own sizing function. S is the allocation (80% of NAV ÷ eligible count) divided by (open + 1 tick) × (1 + commission), rounded down to 100 shares. Let B = S / 100 be the number of 100-share blocks.
2. **Split the blocks.**
   - **B ≥ 4:** buy 4 lots in order. Lot *i* (*i* = 1..4) gets ⌊B/4⌋ blocks, plus one more if *i* ≤ (B mod 4). The lots then differ by at most 100 shares, and they total exactly S.
   - **1 ≤ B < 4:** buy B lots of 100 shares each. The symbol stays in the sleeve with fewer lots. Selection is not changed.
   - **B = 0:** buy nothing. The control buys nothing either. The symbol stays listed as a sleeve member with no lots.
3. **Leftover cash.** Record the allocation minus the actual cost for every symbol, for both strategy and control. These must be identical at entry.

Report the number of sleeve symbols with B < 4 and with B = 0 in each window. This rule only regroups the control's own shares, so the strategy holds exactly the control's shares at entry.

## Data split and labels

| Stage | Period | Label |
|---|---|---|
| **1. Validation (gating)** | R2's 22 windows, 2023-10-24 to 2025-08-18 | **Mechanical verification on previously examined data.** R2 and R3 have already run on these windows. Passing confirms the fix and that the structure qualifies. It is not new evidence |
| 2. Out-of-sample (gating) | 2 windows, 2026-09-09 to 2026-11-06 | **Run only if stage 1 passes.** No pre-test has used these windows. Sept 10–16 was the 5-stock TPO smoke run |
| 3. TradeSim tick confirmation | 2026-09-09 to 2026-09-30 | Run only if stage 2 passes. Use a new team name, and verify the result folder doesn't exist first |
| Final holdout | After 2026-11-16 | Untouched. Uses the new tick table |

## Pass/fail (R2's gates, unchanged)

**Per window (all four required):** at least 5 closed round trips, mean net THB per round trip > 0, average exposure ≥ 55%, and max drawdown < 1.40 × SET50 max drawdown.

**Stage 1 PASS requires all of the following:**
1. At least 17 of 22 windows pass all four per-window checks.
2. The median shortfall against the control is ≤ 0.20 pp, and no window is above 0.50 pp.
3. The median exposure gap against the control is ≤ 1.0 pp.
4. **Bug checks** (a violation is a bug, not a pass):
   - every round trip nets > 0;
   - no core symbol is ever sold;
   - immediately after entry and before any harvest, strategy and control hold the same share count in every symbol. At the first close, reconcile each symbol to entry shares minus entry-day harvested shares. Entry-day harvests remain permitted.

**Stage 2 PASS:** Both OOS windows pass all four per-window checks, and each window's shortfall is ≤ 0.50 pp.

**Stage 3 PASS:** R2's TradeSim criteria, unchanged:
- TradeSim's end-of-run summary shows MaxDD < 1.5 × benchmark, at least 5 round trips, Average Exposure ≥ 50%, and Expected Payoff > 0.
- `rt_check` is MATCH and Win Rate is 100%.
- Every sell is matched to a sleeve lot.
- Every partial fill is explained by a volume cap, and every rebuy share count matches the harvested count.

**STOP:** Stop at the first failing stage. Do not retune any R2 setting or this sizing rule. If the exposure gap still exceeds 1.0 pp, report each source of the gap the way Codex's R1 audit did, and stop.

**Expected but not assumed:** larger sleeve lots should raise sleeve notional by about the 1.84 pp that was lost to rounding. Cost drag should therefore rise slightly from R2's 0.06 pp but stay under 0.20 pp.

## Implementation and reporting

- Implement R2.1 as a copy of R2's `pretest.py` that changes only the sleeve entry-sizing function, so that Codex can review that diff alone.
- Report every field R2 reports, plus: the entry share check per symbol, B for each sleeve symbol, leftover entry cash for strategy and control, and the exposure gap split into entry, overnight cash, and rebuys.
- Record the SHA-256 of this plan, the script, the inputs, `tick_size.json`, and `CommissionService.py`. Do not modify `harvest-r2-pretest/` or `harvest-r3-pretest/`.

## Authorized checkpoint clarification

The user approved this clarification on 2026-11-21 before R2.1 ran. The original plan SHA-256 was 2df8b0be4d0489ee9f30a16c8bdb450e654076fe278c83f0435d86c1459d51f2. The share-equality checkpoint is immediately after entry. First-close holdings are reconciled to entry-day harvests. Trading rules and stage gates are unchanged.
