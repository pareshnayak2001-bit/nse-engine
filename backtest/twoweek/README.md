# Two-week winners, 2005-2026 (1-2 Jan 2027, research only)

Verdict: the winners can be listed afterwards but not picked beforehand better than the live rule does. Live rules unchanged. Rules were fixed first in RULES.md.

- 542 back-to-back windows. Top 20 shares gained 18% on average, the median share 0.1%. Only 9% of winners repeat in the next window (5% by chance).
- Readings that mark winners (jumpy, far above the low, strong year) mark the 20 worst shares as often: top fifth by volatility holds 1.64x its share of winners and 1.85x of losers.
- 250 winners of the last year: 67% had no price-moving NSE filing before the close of their biggest day, 22% results or an investor call. 42-45% of the gain came in one day.
- Turning points (18 patterns, every signal): none beat an average share after costs over 2 weeks or 1 month. V recovery trails by 1.0% in two weeks. VCP breakout leads only after 3 months (+1.1%, t 2.2). Best 10-share book 9.6%/yr.
- Ranking rules (15, two sizes, with and without the market rule): last winners 0.9-4.3%/yr, learning model 9-11%, MID 10 26.0% (25.2 / 26.8, worst fall -33).
- One rule passed the mark on paper: live momentum score on all sizes, top 20, renewed 2-weekly, 26.9% (25.9 / 27.9, -32). The 90% range of its lead is -2.0 to +3.5 points, it is ahead in about half the years, level since 2017 (32.4 against 32.7), and it is the best of 60 versions. Treated as luck.
- MID 10 shares become top-20 winners 10.2% of the time against 6.6% by chance (and bottom-20 7.0%): that modest tilt, held for months, is the whole edge.

Limits: dividends left out; MID 10 copy lacks the promoter, tax-hold and weak-cash rules; GROWTH 10 not rerun; shares need a year of history, so new listings are out; news check covers company filings only, not press reports.

Run after the lab steps (`../lab/README.md`, `LAB_CODE` = that folder): `winners.py`, `turns.py`, `money.py`, `robust.py`, `patbook.py`, `why.py` (needs saved NSE files), `sheet.py <file>`.
