# Pre-registered pre-tests (archive)

These are the frozen research runs from the local TradeSim working copy (`KGI-TradeSim-Work`). Each folder holds its plan (`PRETEST.md`, written before the run), the script, and the saved results. **None of these is a submission candidate.** The Harvest line (R1–R2.1) is research only. Its only sell rule realizes a gain, so it waits on KGI's answer to `ASK_KGI.md` Q9 and the team's fair-play rule in `STATE.md`.

Scripts expect the `KGI-TradeSim-Work` layout (`marketInfo/`, `tradeSim/`, and the plan file next to the script) and check the plan hashes before running. To reproduce, copy a folder back into a TradeSim working copy. Do not run it from here.

## Summary

| Test | Idea | Verdict | Why it stopped |
|---|---|---|---|
| `survival-r1-pretest` | 80% equal-weight basket, sold after 3 closes below SMA20, no re-entry | STOP, 0/12 windows | Mean payoff negative in every window, because the exit realized only losers. Median exposure 45% |
| `mtrader-tpo-smoke` | M-Trader TPO long-only (one day's value area) on 5 stocks, Sept 10–16 in TradeSim | 5/5 round trips lost, THB −1,374.85 | The value area was about 1 tick wide, so costs swallowed the move. Exposure 0.36% |
| `harvest-r1-pretest` | All 48 stocks in 4 lots, sell the oldest lot at +2%, rebuy next open | STOP | 12/12 windows passed the per-window checks, but the median shortfall against buy-and-hold was 1.34 pp (limit 0.50). 68–347 harvests per window |
| `harvest-r2-pretest` | 40-stock hold core plus an 8-stock sleeve (cheapest tick), +1% harvest, cap of 20 | STOP | 20/22 windows passed and shortfall was 0.06 pp. The exposure gap was 2.25 pp (limit 1.0), 1.84 pp of it from rounding each of the 4 entry lots down to 100 shares |
| `harvest-r3-pretest` | R2 with a Volume Profile P-shape sleeve selector (20 daily bars) | STOP | 4 wins, 7 losses, 11 ties against R2 (16 wins needed). 6 windows had no qualifiers |
| `harvest-r2.1-pretest` | R2 with fixed entry sizing | Daily gates passed. **TradeSim STOP** | Daily: 20/22 windows passed, shortfall 0.103 pp, exposure gap 0.435 pp, and both OOS windows passed (each lost money: −2.45%, −2.06%). TradeSim (Sept 9–30): exposure 37.77%, 3 rebuys short of shares. Each entry was tried once at the first executable tick, with no top-ups. 36 orders partially filled, 9 were rejected |

Validation windows are 20 sessions long, matching the competition length. Survival-R1 and Harvest-R1 used 12 windows from 2025-09-01 to 2026-09-08. R2, R3, and R2.1 used 22 windows from 2023-10-24 to 2025-08-18, which overlap Precision-R1's training period (labelled in each plan). Costs were the KGI commission and one tick per side, on the **pre–Nov 16 tick table**, which overstates costs for 5–50 THB stocks. The post–Nov 16 holdout has not been touched.

## Lessons for the next test

1. **Every honest exit rule tried so far has failed the positive-payoff check.** Survival-R1 lost on every window. Harvest got around it only by closing winners only, which is the Q9 problem. The team's Defensive Basket R1 and exit-rule studies hit the same wall.
2. **Turnover is the main cost.** Harvest-R1's shortfall was almost entirely fees and slippage, and capping trades (R2) fixed it.
3. **Daily-bar results overstate what TradeSim fills.** IOC orders fill against one tick. A strategy has to keep ordering the shortfall on later bars, as `Switch_hold` does, and the plan should say how fast it must reach its target.
4. **Size whole positions first, then split into lots**, or exposure leaks through rounding (R2 to R2.1).

## Known issue for Codex

`harvest-r2.1-pretest/tick_confirmation.json` has 16 days (NAV THB 9,801,672.11 on Sept 30), but its embedded `rt_check` reconciliation reports 12 days with the last day Sept 25. The round-trip count stayed at 13 from Sept 24 on, so MATCH probably still holds. The check should still be refreshed for Sept 28–30.
