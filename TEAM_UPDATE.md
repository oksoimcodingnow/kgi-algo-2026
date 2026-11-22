# KGI Algo Trading: team update

**Start here.** This page says where we are and what to do next, in plain language.
Details live in `STATE.md`. Competition rules live in `RULES.md`.

Last updated: 22 Nov 2026

## Where we are

**We do not have a strategy ready to submit.** We tested many ideas, and every one failed at least one
KGI rule when it ran in TradeSim.

The hardest rule is **average profit per closed trade must be above 0**. Holding good stocks does not
pass it when the market falls, because selling at the end locks in losses.

**The decision we are waiting on:** can we close only our winning trades and keep the losers open?
It would help us pass that rule, but it may count as unfair. KGI has to answer (question 9 in `ASK_KGI.md`).

## What to do next

| # | Task | Who | By when | Status |
|---|---|---|---|---|
| 1 | Send `ASK_KGI.md` to ebs@kgi.co.th. Fill in name and phone first | Protocol | As soon as possible | **Not sent** |
| 2 | Submit KGI's Competition tab with both members | Both | **16 Dec** | Not confirmed |
| 3 | Agree on our prize goal. Proposed: Best Alpha, with Best Risk Control as backup | Both | This week | Waiting |
| 4 | Read this page and say if anything is unclear or wrong | Both | This week | Open |
| 5 | Combine our two research branches into `main` so everything is in one place | Protocol | 22 Nov | **Done** |
| 6 | Test what predicts a positive average trade | Open | Before KGI's test date | Next research task |
| 7 | If KGI allows closing only winners, fix Harvest R2.1 so unfilled orders retry | Open | After KGI answers | Blocked |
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
| **Harvest R2.1** (hold most, sell small lots at a gain) | **Closest, but blocked** | Failed TradeSim on low exposure, and needs KGI's answer |
| Open interest | Not tested | Exists only for TFEX futures, and we do not know if outside data is allowed |

## Latest updates

Newest first. Keep each entry to a few short lines.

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
