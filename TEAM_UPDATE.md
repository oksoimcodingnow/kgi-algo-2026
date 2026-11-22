# KGI Algo Trading: team update

**Start here.** This page says where we are and what to do next, in plain language.
Details live in `STATE.md`. Competition rules live in `RULES.md`.

Last updated: 22 Nov 2026

## Where we are

**We do not have a strategy ready to submit.** Harvest with retries is the first to pass every KGI rule in
TradeSim, but only on one practice month, it still lost money, and KGI may not allow it.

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

## Latest updates

Newest first. Keep each entry to a few short lines.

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
