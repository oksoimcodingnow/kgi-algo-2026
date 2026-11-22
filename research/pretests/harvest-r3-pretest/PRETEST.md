# Harvest-R3 pre-test v1: Volume Profile sleeve selection (pre-registered, not yet run)

**Goal:** Test whether a multi-day Volume Profile "P-shape" (from the M-Trader VP Anatomies EA) picks better sleeve stocks than Harvest-R2's rule, which ranks stocks by lowest tick cost only. **This is the only change from R2.** Everything else uses R2's frozen rules and costs, as written in `harvest-r2-pretest/PRETEST.md`.

## Why a multi-day profile, and why from daily bars

- **TPO smoke run (Sept 2026):** built its profile from one day's ticks. ADVANC's value area was 354–356, about one tick wide, so each trade's 2 ticks of slippage plus 0.34% commission was as large as the move. A 20-session profile spans several percent, which a +1% harvest target fits.
- **Why daily bars:** intraday history starts too late for the 2023–2025 validation windows. 10-minute bars start 2026-09-14, 60-minute 2026-07-01, and 240-minute 2025-09-30. The profile is therefore built from **daily bars**, the same way in the backtest and in the live strategy, using `get_historical_data(symbol, 20, "1D")`.

## Profile definition (frozen; the EA manual's defaults where they apply)

On the close before each window starts, take the last **20 sessions** per stock:
- Range: lo = lowest Low, hi = highest High. Split [lo, hi] into **30 equal rows** (manual default `rowsIn = 30`).
- **Volume profile:** spread each day's Volume evenly across the rows its [Low, High] overlaps, in proportion to the overlap. A day with High = Low puts all its volume in one row.
- **POC** = the midpoint of the highest-volume row. Ties go to the row closer to the last close.
- **Value area:** the manual's 70% rule. Starting from the POC, add whichever neighbouring row has more volume until the total reaches 70%. **VAL** and **VAH** are the outer edges of the value area.
- **POC position** = (POC − lo) / (hi − lo).
- **P-shape** = POC position > **0.66** (manual `posHi`). Use the classification only; the manual's smoothing and double-zone logic are not used.

## Sleeve selection rule (the change under test)

1. Start with R2's eligible stocks. Rank them by one-tick cost (tick ÷ prior close, using the date-correct tick table) and keep the **16 lowest** as candidates.
2. A candidate **qualifies** if it is P-shaped **and** its prior close ≥ POC. This is the manual's rule of buying the P-shape while price holds above the POC.
3. **Sleeve:** up to 8 qualifying candidates, ranked by POC position (highest first), then by lowest tick cost, then by symbol.
4. If fewer than 8 qualify, fill the remaining slots with the lowest-tick-cost non-qualifying candidates. This keeps the sleeve at 8 symbols, so only the selection differs from R2.
5. All other eligible stocks are the core. Core and sleeve never share a symbol.

The rest is identical to R2: 80% equal-weight entry, 4 lots per sleeve symbol, 1 lot per core symbol, a +1.0% harvest on the oldest lot, at most 20 harvests per window, rebuys of the same share count, no other exits, and R2's costs, fill model, control, and exposure and cash logging.

## Data split

R3 uses the same split and labels as R2: 22 gating validation windows from 2023-10-24 to 2025-08-18, the 12 Harvest-R1 windows as information only, 2 OOS windows from 2026-09-09 to 2026-11-06, TradeSim tick confirmation from Sept 9 to 30, and the holdout after Nov 16 kept for the final check. **Run R3 only after R2's result is recorded,** and never modify R2's files.

## Pass/fail

**A. Absolute (the same gates as R2's validation):** at least 17 of 22 windows pass all four per-window checks. The median shortfall against the control is ≤ 0.20 pp, with no window above 0.50 pp. The median exposure gap is ≤ 1.0 pp. Every round trip nets > 0, and no core symbol is ever sold.

**B. Relative to R2, on the same 22 windows:**
1. **Sleeve beats R2.** Sleeve return is the marked P&L of the 8 sleeve symbols, including unrealized gains and costs, divided by their starting allocation. R3's sleeve return exceeds R2's in **at least 16 of 22** windows. That is a one-sided sign test at p ≈ 0.026; a weaker split like 13 of 22 could easily be chance.
2. **No weaker on trade count:** R3 has no more windows failing the "at least 5 round trips" check than R2.
3. **Larger median sleeve return:** the median of (R3 sleeve return − R2 sleeve return) is > 0.

**Verdicts:**
- **R3 PASS** = A and B both pass. Only then run OOS and TradeSim with R2's stage gates.
- **SIGNAL ONLY** = B passes but A fails. The profile helps, but the R2 chassis doesn't qualify. Record the result and do not proceed.
- **STOP** = B fails. The P-shape adds nothing over tick-cost ranking.

Do not retune the 20 sessions, 30 rows, 70% value area, 0.66 threshold, or 16-candidate pool.

## Information only (not gating)

For each window, report how many candidates qualified and how many fill slots were used. Also report the 20-session forward return of qualifying versus non-qualifying candidates. Report the same comparison with a **TPO variant**: one count per day across the rows its range covers (time at price, not volume), using the same POC, value area, and P-shape rules. If the TPO variant looks better, it becomes a separate pre-registered test. It is not swapped in after seeing the results.

## Implementation notes

- Implement R3 as a copy of R2's script that changes only the sleeve-selection function, plus a profile module, so that Codex can review a diff of the selection change alone. Record the SHA-256 of this plan, the script, the inputs, `tick_size.json`, and `CommissionService.py`.
- For the TradeSim strategy, compute the profile once per session from the 20 prior daily bars. Do not use intraday bars, so that live matches the backtest. Keep the profile code free of forbidden imports (`os`, `sys`).
