# KGI Algo Trading Bootcamp & Competition 2026: rules

Compiled 21 Nov 2026 from KGI's site, award criteria, metric guide and the CU workshop slides.
KGI can change rules without notice (rule 11), so recheck the sources before relying on a detail.

## Links
- Site: https://www.kgieworld.co.th/ApiUniversity/algo-trading
- Rules: https://www.kgieworld.co.th/ApiUniversity/algo-trading/competition
- Q&A: https://www.kgieworld.co.th/ApiUniversity/algo-trading/qa
- Drive folder (TradeSim, formulas, slides, code): https://drive.google.com/drive/folders/1RxQXjytoXeEGf7ELfYb-_veFBBANMPcd
- Metric formulas: https://drive.google.com/file/d/1zCx5DKf4aPeX8234qtpD6y_77X9bAwGb/view
- Workshop slides (CU): https://drive.google.com/file/d/1Wvg8Dyv7Q_qHPWR6r2rg6yimoh8OMWTN/view
- Workshop code: https://drive.google.com/file/d/1fCccHZZVDqye67ZWx09ezcmJu6cLCJy5/view
- Award criteria: `sources/KGI_award_criteria.pdf`
- Contact: ebs@kgi.co.th, 02-658-8777

## Eligibility
- Bachelor's or master's student at a participating university, any faculty, age 35 or under.
- Never worked at a securities company, asset management company or bank.
  (The rules page says "not currently personnel"; the main page and slides say "never".)
- Team of 1 or 2 from the **same university**. Year and major can differ.
- Anyone who placed 1st, 2nd or 3rd in 2024 or 2025 cannot win a 2026 prize.

## League and schedule
- KM League: KMUTT + KMUTNB + KMITL.
- Registration: 1 Sep to 16 Dec 2026.
- Competition: 20 trading days, to 15 Jan 2027. Start is 17 Dec on the site, 16 Dec on the slides.
- Before the start: develop a `.py` strategy; it must pass KGI's test to enter the ranking.
  The slides say to send it **one week before the competition**.
- During: KGI sends the latest daily tick data each morning. Update the strategy before **09:00**
  on a market-open day, or KGI runs the latest version.
- After: prize-eligible teams submit a report and a video of at most 10 minutes.
- The competition is online. Workshop attendance is not required.

## Trading rules
- Universe: SET50 constituents.
- Capital: 10,000,000 baht. Cash Balance account. No short selling.
- At least 5 securities traded, counted at the end.
- Orders: Limit or Market-to-Limit, IOC only. Workshop code uses lots of 100.
- Commission 0.157% + VAT 7% of commission = about 0.168% per side, no minimum.
- Slippage: 1 tick on every fill.
- Round-trip cost with a flat price = 2 ticks + 0.336% fees.
  Examples: 62 baht (tick 0.25) = about 1.14%. 42 baht (tick 0.10) = about 0.81%.

### How orders fill (TradeSim 0.2.7+, from `docs/CHANGELOG.md` in the 0.2.8 zip)
- Each order matches **once**. Any unfilled part is cancelled. Nothing rests in the book.
- Buy fills at **last + 1 tick**, sell at **last − 1 tick**, for both limit and market orders.
- A limit at `bar["Close"]` never fills. Buy limit must be at least Close + 1 tick; sell limit at most Close − 1 tick.
- Fill size is capped by the tick's volume, rounded down to 100s, less what the team already used on that tick.
  Market orders are capped too. A daily volume ceiling also applies.
- **Auction ticks (`OPEN1_E`, `OPEN2_E`, `ATC`) never fill**, so buying or selling at ATC is impossible.
- Limit prices must be an exact multiple of the tick size, or the order is rejected.
- Each Buy order is one lot and counts as one round trip once fully sold, however many sells it takes.

### Tick sizes (SET table changed 16 Nov 2026; TradeSim uses the table for the simulated date)
| Price (baht) | Before 16 Nov | From 16 Nov (competition) |
|---|---|---|
| < 2 | 0.01 | 0.01 |
| 2 to < 5 | 0.02 | 0.02 |
| 5 to < 10 | 0.05 | **0.02** |
| 10 to < 25 | 0.10 | **0.05** |
| 25 to < 50 | 0.25 | **0.10** |
| 50 to < 100 | 0.25 | 0.25 |
| 100 to < 200 | 0.50 | 0.50 |
| 200 to < 400 | 1.00 | 1.00 |
| ≥ 400 | 2.00 | 2.00 |

- KGI's 0.2.7 announcement says 25–100 baht uses 0.25, with 42.25 as a valid price. That is the **old** table.
  From 16 Nov a 42-baht stock has tick 0.10, so 42.25 is rejected and 42.10 is valid.
- Practice days before 16 Nov overstate trading costs for stocks priced 5 to 50 baht.

## Data
- "Develop and test strategies using the program and market data KGI provides **only**."
- `get_historical_data` stops at the previous day.
- Each stock gets its own strategy instance, so state is not automatically shared between symbols.
- Not stated: whether outside data may be used for research, and how dividends are treated in NAV.

## Metrics
| Metric | Definition |
|---|---|
| Benchmark | SET50 Price Index (no dividends), official daily close |
| Benchmark return | Index end ÷ index start − 1 |
| Benchmark max DD | Worst peak-to-trough fall in daily closes |
| Total return | NAV end ÷ NAV start − 1. NAV = holdings at close + cash |
| Portfolio max DD | Worst peak-to-trough fall in daily closing NAV; intraday moves ignored. Since 0.2.8 the first peak is the 10,000,000 start, so a day-one loss counts |
| Excess return | Total return − benchmark return |
| Calmar | Total return ÷ max DD, cumulative, not annualized |
| Round trip | Each bought lot fully sold, FIFO, per symbol. Overnight holds count once closed |
| Exposure | Average over days of (holdings value at close ÷ NAV at close) |
| Win rate | Profitable closed round trips after fees ÷ total closed round trips. Zero-profit trips are excluded |
| Expected payoff | (Win rate × avg gain) − (loss rate × avg loss), in baht per round trip |

Open positions at the end count toward NAV, but **not** toward round trips, win rate or expected payoff.

## Qualification (all four)
1. Portfolio max DD < 1.5 × benchmark max DD
2. At least 5 round trips
3. Average exposure ≥ 50%
4. Expected payoff > 0

Traps:
- Ending every day in cash gives 0% exposure and fails rule 3.
- In a calm market the drawdown limit is tight: if SET50 falls 2%, the limit is 3%.

## Awards
| Award | Count | Prize (baht) | Extra rule | Ranked by |
|---|---|---|---|---|
| Best Alpha | 3 | 40k / 30k / 20k | Total return ≥ 0 and excess return ≥ 0 | Excess return, Calmar, total return |
| Best Risk Control | 1 | 10k | | Calmar, excess return, lowest max DD |
| Most Active Trader | 5 | 5k each | | Most round trips |
| Precision Trader | 5 | 5k each | | Highest win rate |

Number of awards depends on teams in the ranking:
- Under 20: KGI may reduce the number and value.
- 20 to 40: up to 4 main awards (award PDF). The metric guide says "under 40".
- Over 40: up to 14 awards (award PDF). The metric guide says "40 or more".

Scoring: 90% returns and statistics, 10% investment idea. The report covers Stock Selection,
Portfolio Management and Risk Management. The video summarizes performance and explains the Python code.

## Fair play
KGI can disqualify a team or take back a prize, during or after the competition, for fraud,
improper gain ("การแสวงหาประโยชน์โดยมิชอบ"), false information, or anything against the rules.
Inappropriate trading behavior also leads to disqualification (rule 12).

## Setup and submission
- **Python 3.13 only**, VS Code with Python + Jupyter extensions, Git + GitHub.
- TradeSim: `tradeSim0.2.8.zip` (latest in the Drive folder on 21 Nov; replaces 0.2.7), notebook `TradingSimulation.ipynb`.
- Docs are inside the zip under `docs/`, including `WORKSHOP_CODE.md`, `competitor_guide.md` and `CHANGELOG.md`.
- Practice data: the 0.2.8 zip includes 16 tick days, 9 to 30 Sep 2026, all on the old tick table.
  The docs point to `tradeSim_ticks.zip` (ticks from 1 Oct 2026) and `tradeSim_history.zip` in the Drive
  folder, but neither appeared in the folder listing on 21 Nov.
- Put one team strategy file in `strategy/`. Class name must match the filename.
  Replace `"MyTeam"` with the registered team name.
- Submit with `git add`, `git commit`, `git push` to `main`, then check the Actions tab.
- CI green: saved as a new version. CI red: rejected, previous version keeps running.
- Error or over **15 minutes** on a day's data: not usable. The system tries only 1 earlier version.
- If several pushes land in one day, only the code on `main` when the system pulls counts.
- CI does **not** test historical-data logic (`get_historical_data` returns `[]`), so also test in the notebook.
- Tell KGI when submitting if the strategy uses extra libraries.

## Not stated anywhere yet
- AI coding tool policy
- Outside data policy
- Exact KM League test-strategy deadline
- Whether KM League has its own full prize table
- Dividend handling in NAV
- Position limits, session rules, end-of-competition liquidation
- Report and video deadline, award date
