# KGI Algo Trading 2026: where it stands

Plain-language summary and next steps: `TEAM_UPDATE.md` (read that first). This file holds the detail.
Full rules: `RULES.md`. Message for KGI: `ASK_KGI.md`.
Last updated: 21 Nov 2026.

## Status
- Protocol is entering **KM League** (KMITL + KMUTT + KMUTNB).
- Workshop form was filled in on 21 Nov. Confirm it was submitted.
- **Competition registration is a separate tab and is NOT confirmed done.**
- TradeSim 0.2.8 is installed in `tradesim/` (Python 3.13.17 in `tradesim/.venv`; PC default stays 3.11). KGI's notebook ran end to end on 21 Nov.
- No strategy yet. GitHub submission untested.
- **Research tools (21 Nov):** `research/run_days.py <strategy>` runs TradeSim over practice days and checks qualification; its returns and round trips matched KGI's notebook on all 7 sample days. `research/cost_table.py` writes `research/cost_table.csv`.
- **Cost findings:** round trip is 0.76% to 1.84%, median 0.98% (closes to 6 Nov, new tick table). Fully invested, turning over daily costs about 19.6% across 20 days; weekly about 3.9%. So aim for low turnover. A stock just under a tick band (e.g. TFG at 9.55) gets much more expensive if it crosses the band. 46 of 48 stocks can take a 2M position at under 5% of a day's fillable value (exceptions: MRDIYT, LH).
- **Teammate:** GitHub `helloimnewbie`, invited to the working repo with Write access on 21 Nov (acceptance pending). Must be a KMITL student and be listed on the Competition tab.
- **Two different repos.** `oksoimcodingnow/kgi-algo-2026` (private, created 21 Nov) is Protocol's working repo: notes, tools, strategy drafts. It has no KGI CI and **does not count as a submission**. The official team repo is created by KGI from `strategy-template` after registration; no invitation had arrived on 21 Nov. The final strategy must be pushed there.
- KGI's `Example_strategy` is an API demo, not a base: 7 days, 54,812 round trips, 0 wins, −88.85%.
- **Windows 10 trap:** `COM7.csv` is a reserved file name. Extract every KGI zip with `tradesim/.venv/Scripts/python.exe tools/extract_kgi_zip.py <zip> tradesim`, never Windows "Extract All". It saves `COM7__win.csv`, and `tools/kgi_win_compat.py` (auto-loaded by the venv) redirects reads. If the venv is rebuilt, recreate `kgi_win_compat.pth` in its site-packages with two lines: `D:\Medal\kgi-algo-2026\tools` and `import kgi_win_compat`.

## Dates
| Date | What | Confidence |
|---|---|---|
| ~9–10 Dec 2026 | Send a strategy for the system test (1 week before start) | Inferred from the CU workshop slides; confirm for KM League |
| 16 Dec 2026 | Competition registration closes | KGI site |
| 16 or 17 Dec 2026 | Competition starts | Slides say 16, site says 17 |
| 15 Jan 2027 | Competition ends | KGI site and slides |
| After that | Prize-eligible teams send report + video (max 10 min) | Date not published |
| TBA | KMITL workshop | Site says "รอประกาศ"; attendance is optional |

## Next steps
1. [ ] Send `ASK_KGI.md` to ebs@kgi.co.th or call 02-658-8777.
2. [ ] Submit the Competition tab with both team members (teammate must be from KMITL).
3. [x] Install Python 3.13 and TradeSim 0.2.8 in `tradesim/`. When KGI provides the team repo, extract the zip there too, and do not commit `.venv` or `COM7__win.csv`.
4. [x] Run the sample strategy in `TradingSimulation.ipynb`.
5. [ ] Work through `docs/WORKSHOP_CODE.md` (inside the zip) sections 3 to 9. Its order examples may predate the 0.2.7 fill rules; `RULES.md` has the current ones.
6. [ ] Write a first simple strategy that passes all 4 qualification rules on KGI's data.
7. [ ] Test the GitHub submission early, so the CI check is green well before ~9 Dec.
8. [ ] Ask the senior who won in 2024 what their method was (see Notes).
9. [ ] Find `tradeSim_ticks.zip` and `tradeSim_history.zip`. They were not in the Drive listing on 21 Nov; ask in the KGI group or porametk@kgi.co.th if they stay missing.

## Decisions still open
- Target award (**proposed 21 Nov, awaiting Protocol and teammate's OK**): Best Alpha, with Best Risk Control as backup. Most Active and Precision are Additional Awards, offered only with more than 40 ranked teams.
  - Working targets: finish above 0 and above SET50; max DD under 1.2x SET50's; 60%+ average exposure; 5+ stocks; 10+ closed trades with positive average profit; rebalance about weekly.
  - Evidence (`research/window_stats.py`, real SET50 index, 738 past 20-day windows): up in 51%; 1.5x DD limit median 4.84%, 10th percentile 2.32%.
- How much AI help to use: depends on KGI's answer. Whatever is used, Protocol must be able to explain every line, because winners submit a video explaining the code.

## Strategy research (Protocol's ideas, 21 Nov)
- **Baseline** (`tradesim/strategy/Baseline_hold.py`, practice only): 10 stocks, 9–30 Sep: −5.14% vs SET50 −4.10%, max DD 5.50%. Does not qualify (negative expected payoff). Remove it from `strategy/` in KGI's official repo.
- **Idea 1, monthly regime + screen** (`research/regime_study.py`, rules fixed before results, 34 months, price-based labels): no proven edge. Best lead: Momentum in Abundance beat the basket by 2.04%/month after cost, 8 of 11 months, t = 1.89. Momentum lagged in Normal (−1.05%, t = −1.87). No screen beat the basket in Recession. Latest regime (6 Nov): **Recession**, SET50 −7.37% over 63 days. Recheck just before the start.
- **Idea 2, season:** only 3 past 17 Dec–15 Jan windows (SET50 −0.52%, −2.10%, +1.69%; max DD 2.7–3.8%). Context only, too few to trade on.
- **Idea 3, quarterly firm trend/revenue:** not tested. Needs outside data, so wait for KGI's answer (`ASK_KGI.md` Q5). Q3 results should already be out and Q4 normally lands after 15 Jan, so this would be one screen before the start, stored in a `.json` companion file.
- **Idea 4, low beta + low correlation** (`research/low_beta_study.py`, list in `research/low_beta_list.csv`, 31 months, past data only): a risk reducer, not an edge. 10 lowest 120-day-beta stocks kept a next-month beta near 0.57. In the 16 months SET50 fell they lost 1.75% vs 3.14%; in the 15 it rose they made 3.23% vs 4.99%; overall 0.66% vs 0.79%/month. Adding the correlation filter was worse (0.28%/month). Picking in months labeled Recession did not help (7 months, −0.16% vs +0.03%). Low in both Recession and last 120 days (top 15): TISCO, BH, PTT, TU, BJC. 8 of the top 10 by Recession rank are financials, so cap the sector.
- **One-year test** (`research/year_test.py`, Oct 2025-Sep 2026, SET50 +25.83%, no month labeled Recession): Always 95% +21.25%, Regime +24.19%, Volatility +19.75%, Low beta +22.99%. None beat SET50. Regime and Volatility paid 8-9% in costs vs 1.6% for Always 95%, so drop frequent exposure changes.
- **Low beta correction:** in Apr 2024-Sep 2025 it lost 11.97% vs SET50 −2.25%, with max DD 26.9% vs 28.5%. It does not carry only 55-60% of market risk in a big fall.
- **13 combinations + stars** (`research/combo_test.py`, results `research/combo_results.csv`, two periods): none passed the fixed rule (positive median contest excess and 90%+ DD pass in both periods). Best in the rising year (Stars quarterly, +6.00 vs SET50) lost to SET50 by 13.49 in the earlier period. MRDIYT is excluded from picks (30% one-day spike on 30 Jun 2026).
- **Stars in TradeSim** (`tradesim/strategy/Star_hold.py`, practice only, picked with data to 8 Sep): −6.34% vs SET50 −4.10%, max DD 6.34% vs limit 6.15%, expected payoff −3,322 baht. Does not qualify.
- **Stock by stock** (`research/stock_profiles.csv`): best up/down capture TFG, KKP, PTTGC; KKP beat SET50 in 10 of 12 months. Watchlist only, chosen with hindsight.
- **Season:** no reliable sector pattern for Tourism-linked or Food. BANK and Food beat SET50 in all 3 contest windows, and 5 of 43 stocks did, about what luck would produce. A past-only season filter hurt (+11.33% vs +23.25%). A 50-day trend filter beat holding in only 16 of 43 stocks.
- **Entry/exit rules** (`research/exit_rules_test.py`, results `research/exit_rules_results.csv`, Switch picks, daily Apr 2024-Sep 2025, daily Oct 2025-Sep 2026, 60m Jul-Nov 2026): none passed the fixed rule. Plain Hold had the best return in all three samples (+1.74 vs SET50 −2.25; +32.43 vs +25.83; −0.90 vs −3.97), but passed all contest rules in only 31%, 44% and 15% of 20-day windows. Stops, targets, trailing stops, breakouts and pullbacks all returned less. Core 6 + pullback 4 passed more windows on daily bars (38%, 50%) but far fewer on 60m (4%).
- **Switch in TradeSim** (`tradesim/strategy/Switch_hold.py`, practice only, picks from 31 Aug): −6.44% vs SET50 −4.10%, max DD 6.44% vs limit 6.15%, expected payoff −3,791 baht. Does not qualify. Selling everything on the last day costs roughly 0.5%, more than the 0.29-point DD miss.
- **Switch picks at 6 Nov (Recession label):** PTTEP, BH, TISCO, TU, PTT, HMPRO, OSP, OR, BJC, MINT. Candidates only.
- **Open interest:** stocks have none. TFEX publishes it for SET50 and single stock futures, but KGI's data has no TFEX, short-sale or NVDR data, so it is untested. Added to `ASK_KGI.md` Q5. SET's statistics page says its data is for educational use, so check terms before relying on it.
- **Last-day selling** (`research/final_day_test.py`, results `research/final_day_results.csv`, fresh 20-day windows in three samples): not the fix. Qualifying windows: Sell all 28%, 51%, 31%; Close 5 chosen without looking at profit 29%, 47%, 34%. Keeping all open saves about 0.5% but has no closed trades, so it fails. In TradeSim (`tradesim/strategy/Switch_close5.py`, practice only), closing 5 moved −6.44% to −6.34%; max DD 6.34% still above the 6.15% limit, expected payoff −5,397 baht.
- **Fair play:** KGI's docs count open positions in NAV and state no forced sale, but "improper gain" and "inappropriate trading behavior" are undefined. Do not use rules that close only winners unless KGI confirms (`ASK_KGI.md` Q9). They also cut Alpha-eligible windows (Take profit 3%: 6%, 15%, 21% vs Sell all 16%, 38%, 30%).
- **Main blockers for honest hold portfolios:** average trade profit was positive in only 37%, 66% and 40% of windows, and the drawdown rule failed in 19-27%.
- **Fixed exposure** (`research/exposure_test.py`, 608 windows, Apr 2024-Nov 2026, Switch picks, sell all on last day; 29% Bull, 53% Flat, 18% Bear by SET50 ±3%). DD pass / qualifies / Alpha-eligible: 55% = 97 / 43 / 17; 80% = 85 / 37 / 21; 95% = 79 / 35 / 23. Average profit was positive in 45% at every level, so exposure does not fix it. Bear windows qualified 0.9%; Bull 57-75%.
- **By label known at the start:** Abundance at 80% = DD pass 81, Alpha-eligible 36 (95% = 71, 36). Normal at 80% = 85, 12. Recession = qualifies 17, Alpha-eligible 5 at every level, and loses less at 55% (−1.52%) than 95% (−2.63%).
- **Periods:** Apr 2024-Sep 2025 was the hard one (SET50 −2.25%, max DD 28.52%); Oct 2025-Sep 2026 was bull (+25.83%, 7% bear windows); Jul-Nov 2026 mostly flat (−3.97%). Worst window (13 Feb-13 Mar 2025, SET50 −12.68%, picks −1.89% at 95%) checked from raw closes; TFG +39% drove it.
- **Working proposal (Protocol wants the best-opportunity bet, DD pass of 75%+ accepted):** set exposure once at the start: 80% in Abundance or Normal, 60% in Recession. Chosen after seeing these results, so not independently tested.
- **Next test:** find what predicts positive average trade profit at the start, since that is the main blocker.

## Notes
- Protocol's senior won in 2024 and is barred from winning in 2026, so use them as a mentor, not a teammate.
  They mentioned a method they found. Protocol says it was not rule-breaking; details unknown.
  Check any such method against the fair-play clause in `RULES.md` before using it.
- Do not use outside historical data until KGI confirms it is allowed (see `RULES.md`, Data).
- Never `git push` without Protocol's OK in that session. This applies to the competition repo too.
