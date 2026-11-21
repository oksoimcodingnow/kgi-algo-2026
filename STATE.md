# KGI Algo Trading 2026: where it stands

Read this first in a fresh session. Full rules: `RULES.md`. Message for KGI: `ASK_KGI.md`.
Last updated: 21 Nov 2026.

## Status
- Protocol is entering **KM League** (KMITL + KMUTT + KMUTNB).
- Workshop form was filled in on 21 Nov. Confirm it was submitted.
- **Competition registration is a separate tab and is NOT confirmed done.**
- TradeSim 0.2.8 is installed in `tradesim/` (Python 3.13.17 in `tradesim/.venv`; PC default stays 3.11). KGI's notebook ran end to end on 21 Nov.
- No strategy yet. No teammate chosen yet. GitHub submission untested.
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
2. [ ] Submit the Competition tab (or decide on a teammate first; must be from KMITL).
3. [x] Install Python 3.13 and TradeSim 0.2.8 in `tradesim/`. When KGI provides the team repo, extract the zip there too, and do not commit `.venv` or `COM7__win.csv`.
4. [x] Run the sample strategy in `TradingSimulation.ipynb`.
5. [ ] Work through `docs/WORKSHOP_CODE.md` (inside the zip) sections 3 to 9. Its order examples may predate the 0.2.7 fill rules; `RULES.md` has the current ones.
6. [ ] Write a first simple strategy that passes all 4 qualification rules on KGI's data.
7. [ ] Test the GitHub submission early, so the CI check is green well before ~9 Dec.
8. [ ] Ask the senior who won in 2024 what their method was (see Notes).
9. [ ] Find `tradeSim_ticks.zip` and `tradeSim_history.zip`. They were not in the Drive listing on 21 Nov; ask in the KGI group or porametk@kgi.co.th if they stay missing.

## Decisions still open
- Team: solo or with a KMITL partner who codes well.
- Target award: Best Alpha, Best Risk Control, or a realistic fallback (Most Active / Precision).
- How much AI help to use: depends on KGI's answer. Whatever is used, Protocol must be able to explain every line, because winners submit a video explaining the code.

## Notes
- Protocol's senior won in 2024 and is barred from winning in 2026, so use them as a mentor, not a teammate.
  They mentioned a method they found. Protocol says it was not rule-breaking; details unknown.
  Check any such method against the fair-play clause in `RULES.md` before using it.
- Do not use outside historical data until KGI confirms it is allowed (see `RULES.md`, Data).
- Never `git push` without Protocol's OK in that session. This applies to the competition repo too.
