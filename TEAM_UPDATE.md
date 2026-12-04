# KGI Algo Trading: team update

**Start here.** This page says where we are and what to do next, in plain language.
Details live in `STATE.md`. Competition rules live in `RULES.md`.

Last updated: 2 Dec 2026

## Handoff: read this first (24 Nov)

Protocol is away for a while. All the latest work is now in `main`, so run `git switch main` and `git pull` to see it.

**The short version**
- **Best plan so far:** Defensive, which holds every liquid SET50 stock equally with 60% of the money, plus Harvest.
  Use Momentum 70% only if SET50 rose more than 5% over the 63 trading days before the start.
- **It should qualify, but it will not win as it stands.** On the real MU/CU/TU dates (2-23 Nov) it lost 1.86%
  while SET50 lost 2.99%. That is about 16th to 23rd of 35-38 qualifying teams, with no prize.
- **It depends on KGI's answer.** Harvest closes only winning trades. Without it, the plan fails the average-profit
  rule. KGI has not said whether this is allowed (question 9 in `ASK_KGI.md`).
- **The missing piece is return.** On the current board, the top teams are at about 0% or better in a falling market.
  Defensive is a way to qualify. We still need something that adds about 2 points.

**What failed, so do not repeat it:** rebound bets, removing the 10 highest-beta stocks, a high-beta Attack,
sector momentum, correlation-group momentum, market-adjusted momentum, and Momentum at 90%. Details are under Latest updates.

**What the team needs next**
1. Register both members on KGI's Competition tab by **16 Dec**. We have not confirmed this is done.
2. Confirm the strategy test date with KGI. It is probably 9-10 Dec.
3. Watch for KGI's reply on Harvest, AI tools and outside data. It goes to Protocol, so ask them if you need it.
4. Find KGI's data after 6 Nov. We need it to test the plan properly in TradeSim.
5. Research a way to add return in a falling market. Write the rules and pass marks **before** each run.

**Limits on these results**
- The 2-23 Nov test used public daily prices and an estimated SET50 path, not KGI's tick simulator.
  Its input prices are not in the repo, so `research/nov_contest.py` needs them downloaded again to re-run.
- KGI's board said SET50 was down 1.94% when the real 23 Nov close was down 2.99%, so the board's data date is unclear.
- `tradesim/strategy/Practice_bot.py` is **practice only**. Do not submit it or put it in KGI's official repo.
- No outside data in a submission, and no submission strategy until KGI answers on AI tools.

## Where we are

**We do not have a strategy ready to submit.** Defensive + Harvest is our best candidate. It qualified on the real
November dates in a daily-price test, but it lost money, would not win a prize, and KGI may not allow Harvest.

The hardest rule is **average profit per closed trade must be above 0**. Holding good stocks does not
pass it when the market falls, because selling at the end locks in losses.

**The decision we are waiting on:** can we close only our winning trades and keep the losers open?
It would help us pass that rule, but it may count as unfair. KGI has to answer (question 9 in `ASK_KGI.md`).

## What to do next

| # | Task | Who | By when | Status |
|---|---|---|---|---|
| 1 | Send `ASK_KGI.md` to ebs@kgi.co.th, then share KGI's reply here | Protocol | As soon as possible | **Sent 22 Nov, waiting for reply** |
| 2 | Submit KGI's Competition tab with both members | Both | **16 Dec** | Not confirmed |
| 3 | Agree on our prize goal. Proposed: Best Alpha, with Best Risk Control as backup | Both | This week | Waiting |
| 4 | Read this page and say if anything is unclear or wrong | Both | This week | Open |
| 5 | Combine our two research branches into `main` so everything is in one place | Protocol | 22 Nov | **Done** |
| 6 | Test what predicts a positive average trade | Protocol | 22 Nov | **Done: nothing reliable found** |
| 7 | Fix Harvest R2.1 so unfilled orders retry | Protocol | 22 Nov | **Done: passes on the practice month** |
| 7a | Compare Harvest with simply holding the same 46 stocks, and make sure its memory survives KGI's daily runs | Open | Before KGI's test date | Next research task |
| 8 | Send a test strategy through KGI's official repo | Open | Before about 9 Dec (confirm with KGI) | Waiting for KGI's repo invite |
| 9 | Ask our senior who won in 2024 what method they used | Protocol | Soon | Open |

## What we learned

1. **Trading too often kills returns.** One buy and sell costs about 1%. Trading the whole portfolio every
   day would cost about 20% over the contest. Weekly costs about 4%.
2. **Holding beat every exit rule we tried.** Stop-losses, profit targets and trailing stops all earned less,
   because they paid more costs and often sold just before a rebound.
3. **Low-risk stocks help in ordinary falling months, but are not a shield.** In the big 2024-25 fall they
   still dropped almost as far as the market.
4. **Holding less stock cuts drawdown, but does not fix average profit.** At 55% invested, 97% of past
   contests passed the drawdown rule. At 95% invested, 79% did.
5. **The market matters most.** Past contests qualified 57-75% of the time in bull markets and under 1% in
   bear markets.
6. **Today's market is the hard case.** Our rule currently labels it "Recession". Past contests that started
   with this label qualified only 17% of the time.
7. **Season did not give a reliable edge.** Tourism and food stocks changed direction from year to year.
8. **Daily tests look better than the real simulator.** Real orders can fill only partly, so a strategy must
   keep retrying until it reaches its target.
9. **We cannot tell beforehand when average profit will be positive.** We tested 9 market signals and 8 stock
   signals, and none held up. A typical SET50 stock made money after costs in only 44% of 20-day periods.
10. **Harvest passes the rules but does not make extra money.** Across 100 random contests it qualified 93-98
    times, but finished with a profit only 41-48 times. It trailed simply holding the same stocks about 95% of the time.

## What we tried

| Idea | Result | Why |
|---|---|---|
| Buy and hold 10 big stocks | Failed | Lost money in the practice month |
| Pick stocks by market mood (Switch) | **Best base so far, still failed** | Beat SET50 in longer tests, failed TradeSim in September |
| Low-risk stocks | Not enough | Safer in some falls, no lasting edge |
| "Star" stocks | Failed | Great in the bull year, poor before it |
| Stops, targets, breakouts, pullbacks | Failed | Lower return than simply holding |
| Selling only some stocks on the last day | Failed | Saved a little cost, did not change the outcome |
| Lower fixed exposure | Helps drawdown only | Average profit stays the same |
| Trend exit (Survival) | Failed | It only ever closed losing trades |
| TPO / value area | Failed | Moves were too small to cover costs |
| **Harvest R2.1** (hold most, sell small lots at a gain) | Failed | Only 38% invested in TradeSim, because unfilled buys were not retried |
| **Harvest with retries** | **Passed the practice month, waiting on KGI** | Lost 3.76% vs SET50's 4.10%. It passes by closing only winners |
| Simple hold (Switch) at 80% | Failed | Lost 5.42%. Drawdown passed, average trade lost money |
| Signals that predict a good contest (trend, volatility, breadth, momentum, beta, cost) | Failed | None held up in both earlier and later data |
| Hedging with negatively correlated stocks | Not possible | In 28 of 31 months, no SET50 stock had negative correlation |
| Buying dips on bullish RSI divergence | Failed | 346 trades, 38% wins, average −0.36% after costs |
| 10 least market-linked stocks at 55% | **Useful lead** | Lost less in Recession starts, but qualified only 26 of 100 times alone |
| Breakout + volume + ADX trigger | **Lead, not proven** | Small positive average trade, but no edge over holding all stocks |
| Stochastic oversold cross | Failed | 1,432 trades, 32% wins, −1.36% average |
| Star Portfolio v1 | Failed its gates | Better median than a basket, but qualified too rarely and beat SET50 under half the time |
| Breakout Rule v1 | Failed its gates | Lost a little less, but fired too rarely to reach enough profitable closed trades |
| Open interest | Not tested | Exists only for TFEX futures, and we do not know if outside data is allowed |
| Rebound bets, basket without top 10 beta, high-beta Attack | Failed | Did not pass the rules we set before testing |
| Sector momentum, correlation-group momentum | Failed | The signal did not hold up across earlier and later data |
| Market-adjusted momentum at 60% | Failed | Trailed Defensive from Oct 2025 and lost 3.66% on 2-23 Nov |
| Momentum 70% after a rising market | **Passed history with Harvest, lost in November** | Lost 4.28% on 2-23 Nov. Our rule would not have used it then |
| **Defensive + Harvest** | **Best candidate, not a winner** | Lost 1.86% vs SET50's 2.99% on 2-23 Nov and qualified. Fails without Harvest |

## Latest updates

Newest first. Keep each entry to a few short lines.

### 4 Dec 2026: SUBMISSION CHANGED: plan D + fast trading (Protocol)

**Did:** Put the chosen combo into `Randomly_protocol.py` and sent it to KGI's official repo.
**What it does:** same 5 low-beta stocks as before. The 2 with the cheapest tick are traded fast (sell a lot at +0.5%,
buy it back the same day); the other 3 keep the +2% rule. Only winning lots are ever sold.
**Found:** September ticks: −3.78% (SET50 −4.10%), 143 round trips, all winners, qualifies.
**Next:** Check KGI validate. Re-check picks and correlation after the 16 Dec close.

### 4 Dec 2026: Combining plan D with fast trading (Protocol, practice only)

**Did:** Built `Combo.py`: some core stocks trade fast (+0.5%, buy back the same day), the rest run plan D. Tried 7 settings on September ticks.
**Found:** Best by our rule: **2 fast stocks at +0.5%** (Combo_B): −3.78% (plan D −3.19%), **143 round trips, all winners**,
qualifies. That is above the 5th-busiest qualifying team on November's boards (CU 76, TU 90). More fast stocks give
more trips but cost more return.
**Next:** Protocol to decide whether to submit it. Before that it must count its trades from the portfolio (not memory).
**Where:** `tradesim/strategy/Combo*.py`, `research/fast_harvest_runs/run_Combo_*.txt`, `STATE.md`.

### 3 Dec 2026: Going for Most Active and Precision (Protocol, practice only)

**Did:** Tried two practice bots on KGI's September ticks: plan D plus a separate fast sleeve, and plan D with its own
stocks traded fast (+0.5%, buy back the same day, no limit).
**Found:** The separate sleeve made 0 extra trades (its stocks only fell). Trading the core fast made **336 round trips,
all winners**, qualified, but returned −4.36% against −3.19% for plan D (about 1.2 points worse). The busiest team on
November's board had 167 trips.
**Next:** Protocol to choose: chase Best Alpha (plan D) or the 10 Most Active / Precision prizes (fast core).
**Where:** `tradesim/strategy/Active_hybrid.py`, `Active_core.py`, `research/fast_harvest_runs/`.

### 3 Dec 2026: Momentum adjusted for beta (Protocol)

**Did:** Tested three ways to mix momentum with beta (`research/blend_check.py`).
**Found:** None beats our plan. Mixing in beta raises qualifying (up to 70% in December) but lowers the prize chance;
none wins calm Decembers in 4 of 7 years. Plan D stays.
**Where:** `research/blend_check.py`, `STATE.md`.

### 3 Dec 2026: Which plan wins calm Decembers? (Protocol)

**Did:** In past Decembers that started with low correlation (7 years), compared 7 plans (`research/calm_check.py`).
**Found:** Nothing passed. Momentum came closest: prize 23% of starts against our 2%, but only in 3 of 7 years and
it qualifies only 56% of the time. Defensive always qualifies but never wins. Plan D stays.
**Next:** Re-measure correlation at the 16 Dec close.
**Where:** `research/calm_check.py`, `STATE.md`.

### 3 Dec 2026: More stocks when correlation is low? (Protocol)

**Did:** Tested holding 6-8 stocks instead of 5 when SET50 stocks move apart (`research/corr_rule_check.py`).
**Found:** Failed. It helps qualifying in other months but not in December, and it lowers the prize chance.
Seen afterwards: in past Decembers that started with low correlation (like now, 0.195), our plan won a prize in only
1 of 52 starts (2%), against 22% in other Decembers. Qualifying stayed about 81%.
**Next:** Re-measure correlation at the 16 Dec close. If it is still low, our prize chance is small whatever we do with this plan.
**Where:** `research/corr_rule_check.py`, `STATE.md`.

### 3 Dec 2026: How much SET50 stocks move together (Protocol)

**Did:** Measured the average correlation between SET50 stocks since 2010 (`research/corr_check.py`).
**Found:** It jumps in crashes (May 2010, late 2011, Nov 2013, Mar 2020 at about 0.6) and is normally 0.2-0.3. It does
not warn of a fall in advance. It matters for us: when stocks move apart (low correlation), plan D qualifies only 63% of
the time against 82% when they move together, because SET50's own drawdown is small and the limit is tight.
**It is low now (0.195 on 17 Nov, 32nd percentile).** Prize chance is about the same in all three groups.
**Next:** Protocol to decide whether to test using more stocks when correlation is low.
**Where:** `research/corr_check.py`, `STATE.md`.

### 3 Dec 2026: Econometrics check (Protocol)

**Did:** Regressions on 15 years of SET50 prices (`research/econ_check.py`).
**Found:** (1) Low-beta stocks did earn more over 20 days (t −2.3), so our plan's idea is real, but weaker since 2018.
(2) A rising SET50 over the last 63 days slightly predicts our plan beating SET50, but a switch rule built on it
cut the December prize chance from 15.6% to 5.2%. Not applied. (3) In December, a more volatile SET50 went with our plan
beating SET50 by more (t 5.0); noted only, not a rule.
**Next:** Nothing to change. Check SET50's 20-day volatility at the 16 Dec close as extra context.
**Where:** `research/econ_check.py`, `STATE.md`.

### 3 Dec 2026: At most 1 oil stock (Protocol)

**Did:** Tested allowing only 1 oil-linked stock instead of 2 (`research/oil_cap_check.py`). Passed, so `Randomly_protocol.py` now uses it.
**Found:** On past prices it changes the picks in only about 7% of starts and is never worse (December prize 14.3% -> 14.9%).
November contest dates: −3.39% instead of −4.87%, rank 33 of 38 instead of last, and it no longer fails drawdown on 19 Nov.
KGI's September ticks: −3.19% instead of −2.11%, still qualifies. Single months go both ways.
**Next:** Push to KGI's official repo after Protocol's OK.
**Where:** `research/oil_cap_check.py`, `STATE.md`, `research/fast_harvest_runs/run_Randomly_protocol_oil1.txt`.

### 3 Dec 2026: Our current plan on the real November contest (Protocol)

**Did:** Ran the submitted plan (low beta 5, 16 lots, +2%) on the MU/CU/TU contest dates, 2-23 Nov, against KGI's board.
**Found:** It would have come **last**: −4.87% (SET50 −2.99%), rank 38 of 38 teams that passed. PTTEP, PTT and BH
fell 10-13%. At 19 Nov it even failed the drawdown rule. The old Defensive plan made −1.86% (about 16th-23rd).
One month only, but it shows the plan's risk: 5 stocks, and two of them can be oil.
**Next:** Protocol to decide whether to keep it, cap oil at 1, or use more stocks.
**Where:** `STATE.md` (3 Dec entry).

### 2 Dec 2026: Fallback goal for too few trades (Protocol)

**Did:** Tested lowering the Harvest goal late in the contest if we have fewer than 5 round trips (`research/fallback_check.py`).
**Found:** It does not help in December: those bad starts have 0-1 trades because the stocks fall all month, so even
+0.5% is never reached. It helps a little in other months (qualify 72.5% -> 75.3%). Failed our test, not applied.
Most December failures come from drawdown, not from too few trades. KGI's engine sells the oldest lot first, so
"buy cheap extra lots and sell those" is not possible.
**Next:** Nothing to change. Push the 16-lot file after Protocol's OK.
**Where:** `research/fallback_check.py`, `STATE.md`.

### 2 Dec 2026: Second settings check, and 16 lots (Protocol)

**Did:** Tried more settings around our plan (`research/param_check2.py`): lots, goal, trade cap, share of money.
**Found:** Nothing passed the strict test. More lots keep helping a little: 16 lots at +2% gives about 14% prize
chance per start against 13%, qualifies about the same, and is never worse in any period. Protocol chose to use it.
On KGI's September ticks: −2.11% while SET50 fell 4.10% (+1.99 points), 12 trips, qualifies.
**Next:** Push to KGI's official repo after Protocol's OK and check KGI validate is green.
**Where:** `tradesim/strategy/Randomly_protocol.py` (`target / 1600`), `STATE.md`, `research/fast_harvest_runs/run_Randomly_protocol_16lots.txt`.

### 29 Nov 2026: New submission plan (low beta 5) and a fundamentals check (Protocol)

**Did:** Changed `tradesim/strategy/Randomly_protocol.py` in our repo to plan D. Tested whether profit, profit
growth or debt (from Settrade's public statements) help pick stocks.

**Found:**
- **The new plan:** buy the 5 calmest liquid SET50 stocks (lowest beta over 120 days, sector limits), with 80% of
  the money. Harvest runs in 8 lots at +2%. Past prices: about 13% prize chance per start, qualifies about 72-83%.
- On KGI's September ticks it made −2.13% while SET50 fell 4.10%: +1.97 points, and it qualifies.
- **P/E did not help either.** Cheap stocks (low P/E) did worse than dear ones over 20 days, and keeping only
  the cheaper half halved the prize chance (13% down to 6-7%).
- **Financial statements did not help over 20 days.** None of the three measures picked better stocks, and
  filtering the low-beta picks by them lowered the prize chance. In December, high-profit stocks did worse.
- KGI's official repo still has the old file. It changes only when Protocol says to push.

**Next:** Push the new file to KGI's official repo (needs Protocol's OK), then check that KGI's test passes.

**Where:** `tradesim/strategy/Randomly_protocol.py`, `research/fund_check.py`, `research/pe_check.py`, `STATE.md`.

### 29 Nov 2026: More risk and a sleeve of signal trades did not help (Protocol)

**Did:** Tested riskier 5-stock versions at 95% of the money, and Protocol's idea of extra small trades from four
signals (breakout, dip, strong day, pullback), each sold only at a profit, on top of low beta 5 at 80%.
Pass marks were fixed first.

**Found:**
- **More risk does not raise the prize chance.** No version beat SET50 by 2+ points in more than about 25% of
  starts, even ignoring qualification. Riskier picks just fail to qualify more often.
- **The signal trades lowered the December prize chance in every version** (13.0% down to 7-12%). Most trades that
  never reached their goal were still open, and losing, at the end.
- **Best so far is still D:** low beta 5 at 80%, 8 lots, +2% goal. Prize chance about 13% per start. In falling
  Decembers it was 33%, but that comes from only 6 years.

**Next:** Choose B (low beta only after a fall) or D (always low beta) for the submission. Test fundamentals
(P/E, earnings) as research only, until KGI answers on outside data.

**Where:** `research/risk_check.py`, `research/swing_check.py`, and their `_contests.csv` files; numbers in `STATE.md`.

### 29 Nov 2026: Testing other settings: 8 smaller Harvest lots look a little better (Protocol)

**Did:** Tried 28 other settings for Low beta 5 at 80% on past prices (2010-2025): the Harvest goal (0.5% to 3%),
the number of lots per stock (2, 4, 8), the trade cap (10, 20, 40), 5 to 7 stocks, 70% to 85% of the money, and
sector limits. Rules and pass marks were fixed first. To count, a setting had to beat ours in December and in all
months, in both 2010-2017 and 2018-2025.

**Found:**
- **Splitting each stock into 8 lots instead of 4 helps a little at every goal.** Prize chance in all months is
  13.1% against 10.1%. December stays the same at +1%, and rises to 13.0% at +2%. 2 lots is clearly worse (about 6%).
- Only "8 lots, +2% goal" passed the strict test. "8 lots, +1%" qualifies more often (76% against 72%).
- The other ideas did not help: more stocks, more or less money, a bigger trade cap, or different sector limits.
- On KGI's September ticks, 8 lots gives the same result as 4: −2.19% (+1%) and −2.13% (+2%) against −2.14%.
  All qualify. A falling month leaves Harvest little to do, so this window cannot separate them.

**Then (same day): 8 lots also suits our submitted rule, so `Randomly_protocol.py` now uses 8 lots** (team repo
only, not yet in KGI's official repo). Past prices, submitted rule, 4 lots -> 8 lots: December prize 5.2% -> 5.8%,
qualify 95.5% -> 94.8%; all months prize 5.5% -> 6.6%, qualify 92.1% both. The pass mark was set first, and it passed.
KGI's September ticks: −4.45% against −4.39% with 4 lots, 20 trips, qualifies. That is the same within noise.

**Next:** Push the 8-lot file to KGI's official repo once Protocol says OK, and check that KGI's test passes.

**Where:** `research/param_check.py`, `research/param_check_contests.csv`, `research/sub_lots_check.py`; runs in
`research/fast_harvest_runs/run_Candidate_lb8*.txt`.

### 29 Nov 2026: Why December, a drawdown brake, survivorship, and low beta in TradeSim (Protocol)
- **Did:** four checks on Low beta 5 at 80%, rules fixed first (`research/why_december.py`, `brake_check.py`, `survivor_check.py`, `tradesim/strategy/Candidate*.py`).
- **Found:**
  - Why December: a small real effect. High-beta stocks tend to lag in December (low-beta third beats high-beta third by +1.2 points in December, about 0 in other months, 10 of 16 years). It is not that SET50 fell more, and not one or two lucky stocks.
  - Drawdown brake: both versions fail. Stopping buy-backs breaks the 50% exposure rule; cutting to 55% sells losers and can make the average trade negative.
  - Survivorship: adding 36 past big stocks did not hurt. Prize chance went up a little (December 11.7% to 14.9%, all months 10.1% to 12.3%), qualifying went down (about 71%).
  - TradeSim on real September ticks: low beta 5 at 80% made −2.14% while SET50 made −4.10% (+1.96 points), qualified, 100% win rate. One window only.
- **Next:** team decision on adding the falling-market switch to the submission. Plan for about 10-15% prize chance and about 1 in 4 failing to qualify.
- **Where:** STATE.md has every number.

### 29 Nov 2026: Is the 120-day beta pick lucky? Partly (Protocol)
- **Did:** same contests, 5 stocks at 80%, but picked by 60-day beta, 250-day beta or lowest volatility instead (`research/pick_check.py`). Also tried a Harvest cap of 30 in TradeSim.
- **Found:** in December, 120-day beta stands alone (prize 11.7% of starts); the others get 3-7%. So part of the December number is luck. Across all months, 120-day and 250-day beta both win about 10% of starts (Defensive 2%), so beta picking is real; low volatility is not (3%). Expect about 10%, not 12-33%. Cap 30 changed nothing (22 trades, same return).
- **Next:** keep 120-day beta and Harvest cap 20. Use about 10% as the honest prize chance when the team decides.
- **Where:** `research/pick_check.py`, STATE.md.

### 29 Nov 2026: Best plan so far, and a faster Harvest test (Protocol)
- **Did:** pulled the December tests together into one plan, and tested Harvest with more trades in TradeSim (9-30 Sep, practice only, `tradesim/strategy/Fast_*.py`).
- **Found:** best plan so far, chosen from the reading after the 16 Dec close, Harvest always on:
  - **Falling** (SET50 down more than 5% over 63 days, today's reading): **Low beta 5 at 80%**, the 5 lowest-beta liquid stocks, 1.6M baht each. December 2010-2025: qualifies 82%, prize in 11.7% of starts and 5 of 16 years (Defensive 1.3%, 1 year), worst year −9.1%. Picks on the 18 Nov close: PTTEP, BH, TU, OSP, HMPRO.
  - **Rising:** Momentum 10 at 70% (already in our file). **Flat:** Defensive 60% (already in our file).
  - "Prize" means about a top-3 Best Alpha place (other leagues' top 3 are +2.0 to +2.8 points above SET50), not 1st.
  - Faster Harvest: removing the 20-trade cap only gave 24 trades (sell at +0.5%: 26) in a falling September and cost a little return. Many teams already have a 100% win rate, so Precision Trader depends on KGI's unknown tie-break.
- **Next:** team OK on the plan, then add the falling-market switch to `Randomly_protocol.py`, test it, and push to KGI's main before 17 Dec 09:30. Ask KGI about outside data and the Precision Trader tie-break. Recheck picks and news after the 16 Dec close. Fast C, buying back the same day: 347 trades at 100%, but 1.1 points worse than our bot, so it only makes sense if KGI breaks Precision Trader ties by number of trades.
- **Where:** `research/december_backtest.py`, `research/low_beta_check.py`, `research/ytd_check.py`, `research/fast_harvest_runs/`, STATE.md.

### 29 Nov 2026: Does low beta only work after a down year? No (Protocol)
- **Did:** in December, low beta beat SET50 in 5 of 7 years when SET50 was down for the year, and in 0 of 9 when it was up. 2026 is up about 21%, so this looked like a warning. We tested the idea on February to November starts, with the rules fixed first (`research/ytd_check.py`).
- **Found:** it fails all 4 checks. Outside December it even goes the other way: low beta wins a prize in 15.0% of starts after an up year and 5.0% after a down year. So the December split was most likely luck, and 2026 being an up year is not a reason to drop low beta.
- **Next:** decide on the low beta switch with the 16 Dec reading, as planned.
- **Where:** `research/ytd_check.py`; data `research/low_beta_check_all_months.csv`.

### 29 Nov 2026: Is low beta real, or a December fluke? (Protocol)
- **Did:** two tests with rules fixed first (`research/low_beta_check.py`). A: low beta against Defensive in every month, 2010-2025 (a start every 5th day). B: nearby settings in December (3, 5 or 8 stocks at 80, 90 or 95%).
- **Found:** low beta raises the prize chance in every kind of market, but only to about 8-17% of starts (Defensive 1-5%), and it qualifies only 65-75% of the time. Outside December, Recession starts win just 5.8%. In December they win 36.4%, but that is only 11 starts. 5 stocks is the sweet spot: 8 stocks wins less often. 3 stocks breaks KGI's "at least 5 stocks" rule (our simulator does not check it). Money level (80/90/95%) barely matters.
- **Next:** decide with the team. If we switch, use exactly 5 stocks, and maybe 80% (same prize chance, slightly fewer failures).
- **Where:** `research/low_beta_check.py`, `research/low_beta_check_all_months.csv`.

### 29 Nov 2026: News behind the low-beta picks' big December moves (Protocol)
- **Did:** listed the 5 low-beta picks for every 17 Dec start from 2010 to 2025, and searched news for moves of 7+ points against SET50. Also checked news for today's picks.
- **Found:** the big losses came from **government policy on regulated businesses**: in 2024, Thaksin's electricity tariff pledge (GPSC −22%), and likely the debt relief and lending rules (MTC −12%). The big gains came from company or sector events: DELTA's index additions in 2020 (+68%), and pork prices during swine fever for CPF in 2022 (+10%). Other years had no clear news. Today's picks are PTTEP, BH, TU, OSP and HMPRO. None is a power producer or a lender, but TU was downgraded by JPMorgan on tuna costs, BH depends on Middle East patients, and PTTEP follows oil.
- **Next:** recheck the picks and their news after the 16 Dec close, since the stocks can change. Agree whether we may leave out a stock by hand for policy risk.
- **Where:** news links are in Protocol's chat notes. Picks come from `research/december_backtest.py` data.

### 29 Nov 2026: December starts over 16 years, with a 50% qualifying bar (Protocol)
- **Did:** at Protocol's request, accepted qualifying only half the time and tested December-start contests from 2010 to 2025 on public prices. A first run had a date bug, so it was fixed and rerun with the same pass marks.
- **Found:** two riskier versions passed. **5 low-beta stocks at 90%** won a prize in 5 of 16 years (Defensive: 1) and qualified 78% of the time, but lost 10% in Dec 2024. **10 momentum stocks at 90%** won in 4 years and qualified 62%. Low beta did best after a falling market (2015 and 2023, both prizes), and won nothing in the 11 Decembers after a flat market. It also lost 5.89% on 2-23 Nov 2026, which started flat.
- **Next:** SET50 is right on the line between flat and falling (−5.65% over 63 days on 18 Nov). Decide whether to switch the submission to low beta when the reading is falling. Only 2 such Decembers exist, so it is a gamble, not a proven edge.
- **Where:** `research/december_backtest.py`, `research/december_backtest_contests.csv`. Today's SET50 list only, TDEX stands in for SET50, and outside prices are for research only.

### 29 Nov 2026: Taking more risk for a prize (Protocol)
- **Did:** scored our versions by prize chance: qualify, finish at 0% or better, and beat SET50 by 2+ points. Then tested 4 riskier versions on contests that start after a flat or falling market, which is likely for 17 Dec.
- **Found:** Defensive almost never wins a prize (0 of 351 such contests). Riskier versions win sometimes (1-8%) but fail to qualify far more often (qualifying 25-90%), and **none passed** the pass marks we set first. On the real 2-23 Nov dates, three of the four lost 5-6% and failed to qualify. Only "5 stocks strongest over 20 days at 90%" held up there (−1.44%, qualified), but it qualifies in only 42% of contests since Oct 2025.
- **Next:** decide together how much qualifying chance we will give up for a small prize chance. Bigger positions alone do not create an edge in a falling market.
- **Where:** `research/risk_up.py`, `research/risk_up_contests.csv`. The submitted file on the official `main` (green on 29 Nov) is unchanged.

### 29 Nov 2026: First submission file (Protocol)
- **Did:** read KGI's official repo rules and wrote `tradesim/strategy/Randomly_protocol.py`: Defensive + Harvest, switching to Momentum 70% only after a rising market. It starts on 17 Dec, or on 9 Sep for KGI's trial run.
- **Found:** it matches the tested practice bot to the baht on 9-30 Sep (−4.39%, 20 closed trades, qualifies), gives the same result when restarted every day, and passes KGI's banned-code checks.
- **Next:** push it to `main` of the official repo, `KMITL-Randomly_protocol`, and check that KGI's check turns green. Only one strategy file is allowed on `main`, so the test file `Harvest_restart.py` must stay off it. KGI uses whatever is on `main` at 09:30 on 17 Dec. A team with no passing file by then is out for the whole contest.
- **Where:** `tradesim/strategy/Randomly_protocol.py`. KGI's rules: `README.md` and `docs/competitor_guide.md` in the official repo.

### 29 Nov 2026: KGI's reply and the official repo invite (Protocol)
- **Did:** read KGI's 24 Nov email reply. KGI also invited Protocol to our official repo, `KGI-ALGO-trading-2026/KMITL-Randomly_protocol`, on 27 Nov.
- **Found:** the KMITL seminar is 11 Dec, 09:00-12:00, room E12-704 (floor 7, Engineering building 12), with no live stream. The e-learning can be done before it. The contest runs 17 Dec-15 Jan, and our strategy must pass KGI's test **before** it starts. KM League counts all three universities together; with more than 40 teams there are 14 prizes worth up to 150,000 baht. NAV does not include dividends. Stocks still held are marked to market, so there is no forced sale at the end. **KGI did not answer whether closing only winners is allowed**, and did not answer about AI tools or outside data.
- **Later on 29 Nov:** Protocol accepted the repo invite. When asked again, KGI said that if a strategy is sent and it works, it works. We read this as: closing only winners is allowed if the strategy passes KGI's system. It is a spoken answer, not a written rule, so keep a copy of the message.
- **AI tools:** team decision, we use AI help like the other teams. We must still be able to explain every line in the winners' video.
- **Next:** build the real strategy on Defensive + Harvest. It needs no outside data, which KGI has still not allowed.
- **Where:** KGI's email reply and the GitHub invite.

### 24 Nov 2026: December check over 2008-2024 (Protocol)
- **Did:** repeated the December stock check over 17 years. The years 2008-2015 gave a fair test of the stocks we found on 2016-2025.
- **Found:** most of the earlier pattern faded. Buying past December winners gave no reliable edge. Consumer stocks led in 2008-2015 but trailed in 2016-2024, so the bonus idea is not stable. IVL failed the fair test. **TISCO is the one lead left:** on 17-30 Dec it rose in 14 of 17 years and beat the average stock in 12, including 6 of the 8 fair-test years. With 45 stocks, one such result could still be luck.
- **Next:** do not build a strategy on this yet. If we continue, test TISCO on the real 17 Dec-15 Jan dates with costs and KGI's rules.
- **Where:** `research/december_long.py`, `research/december_long.csv`. Public prices, no dividends, and today's SET50 list, which leaves out past losers.

### 24 Nov 2026: Which stocks rise from 11 to 30 December (Protocol)
- **Did:** checked 48 of today's SET50 stocks over the last 10 Decembers using public daily prices, to test whether year-end bonuses lift consumer stocks.
- **Found:** the bonus idea did **not** show up. Consumer stocks trailed the others in 7 of 10 years. The steadiest stocks were GPSC (up 9 of 10 years), IVL, TISCO and SCC, but only IVL passed our bar for 11-30 Dec and only SCC for 17-30 Dec, so this may be luck. Buying past December winners helped by 1.67 points on 11-30 Dec, but only 0.44 on 17-30 Dec, the part inside our contest.
- **Next:** treat this as a lead only. Do not put it in a strategy unless KGI allows outside data, and test it on the contest's real 17 Dec-15 Jan dates first.
- **Where:** `research/december_stocks.py`, `research/december_stocks.csv`. Today's SET50 list leaves out past losers, so results look better than they really were.

### 24 Nov 2026: Market-adjusted momentum (Protocol)
- **Did:** tested the 10 stocks that most beat what their beta predicted, at 60% with Harvest, against Defensive over 618 past contests and on 2-23 Nov. The pass marks were written first.
- **Found:** it **failed**. It improved the older period (median −0.62% vs −1.03%), but trailed Defensive from Oct 2025 (+0.44% vs +0.57%). On 2-23 Nov it lost 3.66% against Defensive's 1.86%. It picked the same 10 stocks as plain momentum, so the adjustment did not avoid November's losers.
- **Next:** keep Defensive. Stop looking for better stock picks and test a small active trading slice of about 5-10% of the money.
- **Where:** `research/residual_momentum.py`, `research/residual_momentum_contests.csv`.

### 23 Nov 2026: Our plan on the real MU/CU/TU dates (Protocol)
- **Did:** ran our frozen plans from 2 to 23 Nov, choosing stocks from the 30 Oct close. This uses public daily prices, not KGI's tick simulator, and an estimated SET50 path after 6 Nov.
- **Found:** the market read Normal, so our rule chose Defensive. With Harvest it lost 1.86% against SET50's 2.99%, with a 1.99% drawdown, and it qualified. Without Harvest it failed. Momentum 70% lost 4.28%. Against the live board, Defensive ranks about 16th to 23rd by return, and would win no prize today: Best Alpha needs a return of at least 0, and its Calmar ranks about 28th.
- **Next:** keep Defensive as the way to qualify, and look for extra return. KGI's board shows SET50 at −1.94%, which does not match the 23 Nov close, so its data date needs checking.
- **Where:** `research/nov_contest.py`, `research/nov_contest_days.csv`. Outside prices were used for this check only and must not go into a submission.

### 23 Nov 2026: How MU, CU and TU teams are doing (Protocol)
- **Did:** read KGI's live ranking at 20:51 on 23 Nov, mid-contest, for 143 teams. SET50 is down 1.94% since the first close.
- **Found:** only 40 teams currently meet the four rules we can check (exposure, 5+ trades, positive payoff, 5+ stocks), and only 4 of those have made money, all in CU. The best is +0.61% with a 1.28% drawdown. Our Defensive plan would likely qualify but land mid-table, around 22nd of 41 in a similar market. To reach the top 5 here, a team needs about 0% or better.
- **Next:** Defensive is a safe way to qualify, not a way to win. We need a source of return that can stay near 0% or above in a falling market. 28 of the 40 teams have a 100% win rate, so closing only winners looks common, but KGI still has not confirmed it is allowed.
- **Where:** KGI competition page, ranking section. KGI's drawdown limit needs SET50's drawdown, which the page does not show.

### 23 Nov 2026: Momentum 70% in TradeSim (Protocol)
- **Did:** added the plan to the practice bot and ran it on 9-30 Sep. The market had been rising, so the bot chose Momentum 70% by itself.
- **Found:** the bot works and qualified with Harvest, but SET50 then fell. It lost 4.39% with a 4.39% drawdown, against SET50's −4.10%. Defensive lost only 2.79% in the same month. Without Harvest it failed the average-profit rule.
- **Success rates over 618 past contests, with Harvest:** qualifies 96.0%, makes money 51.5%, beats SET50 43.4%, could win Best Alpha 17.5%.
- **Next:** test on data after 6 Nov before trusting it. Wait for KGI's answer on Harvest.
- **Where:** `research/momentum_check.py`, `research/momentum_rates.py`, `tradesim/strategy/Practice_bot.py`. Practice only.

### 23 Nov 2026: Momentum at 70%, sector and correlation groups (Protocol)
- **Did:** tested momentum Attack with 70% invested, used only after a rising market. Also tested whether strong sectors, or groups of stocks that move together, keep leading for the next 20 days.
- **Found:** momentum at 70% is the first Attack to pass our test with Harvest: it qualifies 96.0% of contests, has a 17.5% Best Alpha chance (Defensive: 9.6%), and a median of +0.08%. Without Harvest it fails. Sector and correlation groups both failed, so we cannot use them to see what leads next.
- **Next:** run this plan through TradeSim, then test it on data after 6 Nov. We picked 70% after 90% failed, so this is a lead and not proof. The latest market reading is Recession, so the plan would run Defensive for now.
- **Where:** `research/momentum_70.py`, `research/sector_momentum.py`, `research/corr_group_momentum.py`. Research only.

### 23 Nov 2026: High-beta Attack after a rising market (Protocol)
- **Did:** used the 10 highest-beta stocks at about 72% invested, only after SET50 rose over 5% in 63 days, and stayed Defensive otherwise. Compared it with the momentum Attack in the same contests.
- **Found:** it failed. After a rising market it qualified only 58.4% of the time, because these stocks swing more than SET50 even with less money in them. Momentum did better there: 70.8% qualified, 32.2% Best Alpha chance, median +1.21%.
- **Next:** high beta is not our Attack. Momentum after a rising market is the best Attack lead, but it still breaks the drawdown limit too often. Defensive stays the main plan.
- **Where:** `research/high_beta_attack.py`, `research/high_beta_attack_contests.csv`. Research only.

### 23 Nov 2026: Basket without the 10 highest-beta stocks (Protocol)
- **Did:** tested the 60% Defensive basket with its 10 highest-beta stocks removed, over all 618 past contests.
- **Found:** it failed our test. In Recession the typical loss was smaller (−1.89% vs −2.24%), but only because a few downturns improved: it did worse in 7 of 10, and finished at 0 or better less often (16 vs 26 of 100). Over all contests the median was slightly worse (−0.44% vs −0.33%).
- **Next:** keep the full Defensive basket. Stop adding rules until KGI answers and we can test on data after 6 Nov.
- **Where:** `research/low_beta_basket.py`, `research/low_beta_basket_contests.csv`. Research only.

### 23 Nov 2026: Rebound bets inside a Recession (Protocol)
- **Did:** kept the Defensive base and added small bets on high-beta stocks when SET50 showed a bounce. Tested 3 bounce signals over 100 past Recession contests.
- **Found:** all 3 failed. Each improved fewer than half of the 10 separate downturns, and the signals fired only 2 to 6 times in 109 Recession days, too few to trust. The small gains may come from leaving the 10 highest-beta stocks out of the base, not from the bounce signal.
- **Next:** do not use rebound bets. Test "Defensive without the 10 highest-beta stocks" on its own later, on data after 6 Nov.
- **Where:** `research/rebound_test.py`, `research/rebound_contests.csv`. Research only.

### 23 Nov 2026: Defensive and Attack versions (Protocol)
- **Did:** tested two versions over 618 past contests. Defensive holds every liquid stock at 60%. Attack holds the 10 strongest momentum stocks at 90%. Two-mode picks Defensive after a falling market and Attack otherwise.
- **Found:** Two-mode failed our test. It has about twice the chance of Best Alpha (18.6% vs 9.6%), but qualifies only 80.6% of the time vs 99.4%, because Attack often falls too far. Attack looked best after a rising market, but still qualified only 70.8% there.
- **Correction:** the "60% basket" in earlier results used 75% outside Recession. A true 60% basket with Harvest qualifies 99.4%, beats SET50 38.0%, and has a 9.6% Best Alpha chance.
- **Next:** keep Defensive as the main plan. Do not use Attack yet.
- **Where:** `research/two_mode.py`, `research/two_mode_contests.csv`. Research only.

### 23 Nov 2026: 60% basket in TradeSim and KGI's drawdown rule (Protocol)
- **Did:** ran the 60% broad basket with Harvest through TradeSim, and corrected our daily tests to measure SET50 from its first close, as KGI does.
- **Found:** it qualified on 9-30 Sep at −2.79% with a 2.79% drawdown, while SET50 lost 4.10%. The correction barely changed the older results: the basket with Harvest still qualifies about 98% of past contests, and 100 of 100 Recession starts.
- **Next:** wait for KGI's answer on Harvest, then test this plan on data after 6 Nov.
- **Where:** `research/basket_check.py`, `tradesim/strategy/Practice_bot.py`. Practice only.

### 23 Nov 2026: Practice bot and risk simulator (Protocol)
- **Did:** built a practice bot that rebuilds its plan each day, and a simulator that estimates contest risk.
- **Found:** the bot works mechanically: KGI's code rules, exact restart match, exposure, core safety and speed all passed. Its strategy failed on 9-30 Sep. Two losing breakout bets were split by partial fills into 23 losing trades, which outweighed 19 winning Harvest trades.
- **Next:** test the bot without breakout bets, or find a way to stop one bet becoming many small trades.
- **Where:** `tradesim/strategy/Practice_bot.py`, `research/bot_check.py`, `research/risk_sim.py`. Practice only.

### 22 Nov 2026: Balance sheet vs price (Protocol)
- **Did:** tried to get company financials for all SET50 stocks.
- **Found:** **not tested.** Our SET tool gives only yearly, parent-company numbers, which can mislead (OSP's profit includes dividends from its own subsidiaries). SET's site refused direct downloads, and we did not try to get around that.
- **Next:** get consolidated quarterly data with report dates from an allowed source, and wait for KGI's answer on outside data.
- **Where:** plan is under "What we could discover next".

### 22 Nov 2026: More indicators on Breakout + Volume (Protocol)
- **Did:** added 15 indicators one at a time, including Stochastic, RSI, MACD, Bollinger, MFI, OBV and ATR, plus 6 pairs. Chose the best on older data, then checked newer data.
- **Found:** none passed. The best older-data filter (ATR) went from +1.24 ahead of the basket to −0.93 behind it. MACD gave the only small improvement in both periods, but still trailed the basket.
- **Next:** stop adding indicators. Write one simple rulebook and test it on data after 6 Nov.
- **Where:** `research/indicator_filters.py`.

### 22 Nov 2026: Star Portfolio and Breakout Rule (Protocol)
- **Did:** froze two rulebooks before testing: a Star Portfolio (low-risk or momentum core, breakout bets) and a breakout-led portfolio.
- **Found:** both failed their pass/fail gates. Breakout trades cut losses a little, but fire too rarely and qualified only 19-28% of the time. Star had the best Best Alpha chance outside a Recession.
- **Next:** stop adding rules until KGI answers. Candidate plan: Recession = all-liquid basket at 60%; Normal or Abundance = Star at 75%. Test it on data after 6 Nov.
- **Where:** `research/star_portfolio.py`, `research/breakout_rule.py`.

### 22 Nov 2026: Trigger applied to our 7 stocks (Protocol)
- **Did:** added the breakout + volume + ADX trigger to our 7-stock portfolio, on past contests and in TradeSim for 9-30 Sep.
- **Found:** TradeSim lost 2.46% vs SET50's 4.10%, with a 2.46% drawdown, but failed because all 16 closed trades lost money. In past contests the trigger fired too rarely, so it lowered how often we qualified.
- **Next:** test holding TISCO, TU, BDMS and OR, buying OSP, THAI and DELTA only on the trigger, and adding Harvest if KGI allows it.
- **Where:** `research/our_stocks_test.py`, `tradesim/strategy/Our_core_sleeve.py`. The 7 stocks were picked with today's knowledge, so results are flattered.

### 22 Nov 2026: Breakout, volume, Stochastic and ADX triggers (Protocol)
- **Did:** tested 12 entry triggers on all SET50 stocks after costs, holding up to 10 days.
- **Found:** none passed our bar. Breakout + volume + ADX is the best simple lead: 335 trades, 47% wins, +0.30% average, profitable in both halves of the data, but it did not beat simply holding all stocks. Buying Stochastic oversold crosses lost the most.
- **Next:** test 55% core held open plus this trigger on a small sleeve. It could pass the average-profit rule without closing only winners.
- **Where:** `research/trigger_test.py`.

### 22 Nov 2026: Protocol's technical picks (idea, not final)
- **Did:** checked OSP (breakout), OR (low beta), THAI (weekly divergence bet) and DELTA (2% bet) on KGI's data to 6 Nov.
- **Found:** four stocks break KGI's 5-stock rule. OSP was just under its high, not a confirmed breakout. THAI showed no bullish divergence, and 10% in it would be a third of the portfolio's risk.
- **Next:** agree exact entry and exit rules. Draft mix: OSP 12, OR 10, TISCO 11, TU 10, BDMS 7, THAI 3, DELTA 2 (55% total).
- **Where:** not coded yet. Signals must be rechecked just before the contest.

### 22 Nov 2026: Staircase weights and best combination (Protocol)
- **Did:** tested 54 mixes of stock list, staircase shape, total size and exit style on 100 past Recession contests.
- **Found:** exactly 50% almost never qualifies, so 55% is the minimum. Best if KGI allows Harvest: low-beta 10 without PTT/OR, staircase 10% down to 1%, typical result −1.78%. Best if KGI says no: 10 least-linked stocks, equal 5.5%, qualifies only 22 of 100.
- **Next:** check the winner in TradeSim and limit PTTEP, because the staircase makes it the biggest position and adds oil risk.
- **Where:** `research/staircase_grid.py`. Staircase was not consistently better than equal weight.

### 22 Nov 2026: Hedge stocks and buying dips on divergence (Protocol)
- **Did:** looked for SET50 stocks that move against the market, and tested bullish RSI divergence as a dip-buying signal.
- **Found:** true hedge stocks almost never exist here. Divergence lost money after costs and made the portfolio worse. Holding the 10 least market-linked stocks at 55% did help a little.
- **Next:** test Harvest on those 10 least-linked stocks.
- **Where:** `research/hedge_divergence.py`.

### 22 Nov 2026: Bear, base and bull cases (Protocol)
- **Did:** sorted past contests by how SET50 finished: bear (below −3%), base (−3% to +3%), bull (above +3%).
- **Found:** after a Recession label, 50% were bear, 29% base and 21% bull. Harvest at 55% typically made −3.35%, −1.55% and +2.35%. It protects in a fall, but badly lags a rally.
- **Next:** keep 55% for a Recession start, and decide the final setting from the label in mid-December.
- **Where:** `research/scenario_cases.py`.

### 22 Nov 2026: Recession MVP, "just don't go negative" (Protocol)
- **Did:** tested Harvest and plain hold at 55%, 70% and 80% invested on 100 past contests that started in a Recession.
- **Found:** no setup finished at 0 or better more than 24 times in 100. Harvest at 55% lost least (typical −2.30%) and qualified 99 times, but almost never could win Best Alpha.
- **Next:** if the market is still labeled Recession in mid-December, aim for Best Risk Control. Ask KGI how negative Calmar is ranked.
- **Where:** `research/recession_mvp.py`. 87 of the 100 contests come from one period (Jan-May 2025).

### 22 Nov 2026: Monte Carlo, 100 contests (Protocol)
- **Did:** ran Harvest and a plain hold through 100 real past 20-day periods and 100 simulated ones.
- **Found:** Harvest qualified 93-98 times, made a profit 41-48 times, and could win Best Alpha 11-15 times. Plain hold qualified 33-41 times.
- **Next:** wait for KGI. If Harvest is allowed, use it to qualify, then look for better stock picks to actually beat SET50.
- **Where:** `research/monte_carlo.py`. It uses daily data, so real fills may be worse.

### 22 Nov 2026: Simple hold vs Harvest in TradeSim (Protocol)
- **Did:** ran both on the 16 practice days. Harvest kept helloimnewbie's rules and added retries for unfilled buys.
- **Found:** Harvest passed every rule and lost 3.76%. Simple hold at 80% failed and lost 5.42%. SET50 lost 4.10%.
- **Next:** wait for KGI's answer, compare Harvest with holding the same 46 stocks, and test its daily-run memory.
- **Where:** `tradesim/strategy/Harvest_retry.py` and `tradesim/strategy/Switch_80.py`. Practice only.

### 22 Nov 2026: What predicts a positive average trade? (Protocol)
- **Did:** tested 9 market signals and 8 stock signals, using only what we would know before a contest.
- **Found:** none held up, so we cannot pick a "good" start or a safer set of stocks this way.
- **Next:** send KGI's questions, then test whether retrying orders fixes Harvest R2.1.
- **Where:** `research/payoff_drivers.py`.

### 22 Nov 2026: Protocol's research
- **Did:** tested market mood, low-risk stocks, stars, exit rules and fixed exposure.
- **Found:** Switch is the best base, and exposure controls drawdown but not average profit.
- **Next:** find what predicts a positive average trade.
- **Where:** branch `research/strategy-tests`, folder `research/`.

### 22 Nov 2026: helloimnewbie's research
- **Did:** ran six pre-planned tests, including the Harvest family.
- **Found:** Harvest R2.1 is the closest, but only 37.77% of the portfolio was invested in TradeSim, below KGI's 50%.
- **Next:** decide what to do after KGI answers question 9.
- **Where:** branch `research/pretests`, folder `research/pretests/`.

## What we could discover next

In order of value:

1. **KGI's answers.** Question 9 decides whether Harvest is usable. Question 5 decides whether outside data is allowed.
2. **Fresh data after 6 Nov.** Test the frozen candidate plan on days it has never seen. This is the most honest test we can run.
3. **Is Harvest better than simply holding the same 46 stocks in TradeSim?** Also make sure its memory survives if KGI restarts the program each day.
4. **Balance sheets.** With consolidated quarterly data and report dates, test whether stronger companies beat weaker ones over the next 20 days. Treat banks separately.
5. **Market positioning data.** If allowed, test TFEX open interest, short sales, NVDR and foreign flows.
6. **How KGI ranks negative Calmar.** Ask this before aiming for Best Risk Control in a falling market.
7. **More real tick data.** We only have 16 practice days. Find `tradeSim_ticks.zip` and `tradeSim_history.zip`.

**What not to do:** keep adding indicators to the same three years of data. We have tried well over 100 variations, so a new "winner" is more likely luck than an edge.

## Words we use

- **SET50:** the index of 50 big Thai stocks. It is the market we must beat.
- **Drawdown (DD):** the biggest fall from a high point. Ours must stay under 1.5 times SET50's.
- **Round trip:** one buy that has been fully sold.
- **Average profit (expected payoff):** the average baht made per round trip. It must be above 0.
- **Exposure:** how much of our money is in stocks. It must average at least 50%.
- **Beta:** how much a stock tends to move when the market moves. Below 1 means it moves less.
- **Window:** a past 20-day period that we treat as a practice contest.
- **TradeSim:** KGI's simulator. It is the test that matters most.

## How we keep this page useful

After any work session that changes results, plans or next steps:

1. Add a short entry under **Latest updates**: what you did, what you found, what comes next, and where it is.
2. Update **Where we are** and **What to do next** if they changed.
3. Commit this page together with the work.

If you use an AI tool, it should do this automatically by following `AGENTS.md`.
