# More ways to catch winners (2 Jan 2027, research only)

Verdict: nothing earns clearly more than the live 50% MID 10 / 50% GROWTH 10. One new signal is real: **a strong share that jumps on its results day keeps rising for about three months**. As a third book it cut the worst fall from -28% to -21% for about half a point of yearly return. Live rules unchanged. Rules were fixed first in RULES.md; its pass mark for a book (beat MID 10 in both halves) was NOT met.

About 165 versions were tried: 33 event types, 4 pre-results trades, 10 monthly books and 26 neighbours, 54 results-jump books, 18 holding rules, 7 one-month-momentum books, 5 GROWTH 10 orders, 6 mixes. Chance alone would make a few look good.

## What worked
- Signal: the share is in the live top 50 (mid+small momentum, trend filter) and its two-day move around the results board meeting beats the average share by 3%+. 842 cases 2010-2026: 5.8 points ahead of the average share after 63 sessions and costs (t 5.4; 6.6 / 6.0 / 5.2 in 2010-15 / 2016-20 / 2021-26). Any top-50 share: 3.0. Top-50 share whose results fell 3%+: 0.6.
- Book: jump of 5%+, 10 places, bought next open, held 63 sessions or to the weekly SuperTrend exit, no buying and idle money in gold while the market rule is off. Jul 2010-2026 after costs and tax: 28.0%/yr, worst fall -25, about 21 trades a year, 66% winners. MID 10 in the same test 25.0, -33.
  By halves 24.3 / 31.9 against 15.9 / 34.8, so it is BEHIND MID 10 since 2018.
- Checks: costs doubled 26.5, bought a day later 27.2, three days later 26.9, 20 random orders 27.5-28.6. Controls: random top-50 shares on the same days 21.1 (16.4-24.7), any results 19.5, results that fell 15.6. The 5% jump is the best of the settings: 3% gives 26.6, 8% gives 20.8, 42 sessions 26.4, 126 sessions 24.7. Expect less than 28.
- Beside the live books, 2017-2026 after costs and tax, yearly reset (grow.py):

| mix | %/yr | worst fall | worst year |
|---|---|---|---|
| live 50 / 50 | 34.7 | -28.1 | -20.0 |
| 40 / 40 / 20 results-jump | 34.4 | -23.6 | -15.9 |
| a third each | 34.1 | -20.7 | -13.1 |
| a third in gold instead | 30.3 | -20.5 | -12.8 |
| a third in cash instead | 26.4 | -19.6 | -12.7 |

## What did not
- Buying before results day: +0.0% to the day before, -0.3% through the day.
- Orders, deals, fund raising, expansion, buyback, bonus, drug approvals, open offers: level or behind the average share. Auditor or chief leaving -2.2 (t -2.6). Rating upgrades +3.7 on 175 cases (t 1.9): not proven. Results fall of 5%+: -3.3 (t -6.3).
- Foreign holding up 1+ point in the latest quarter, counted 21 days after quarter end, 1,121 cases in 11 quarters: +1.0 over 63 sessions (t 1.2), and +0.4 for 2+ points. Foreign and domestic funds both up 0.5+: +2.2 (t 2.2, 10 quarters), not proven. Promoters down 1+ point: -1.4 (t -2.1), which agrees with the live promoter rule.
- One-month momentum in heavily traded shares: 7-18%/yr against 25.0.
- Results jump used to reorder MID 10 or GROWTH 10: within luck or worse (GROWTH 10 37.0, reordered 33.6-35.8).

## Limits
Foreign holding has only three years of free history and only shares still listed. Growth data missing for 17% of GROWTH 10 stock-days; that copy lacks the promoter review. Results day = announced board-meeting date; Mar-Dec 2022 was filled from NSE's board-meeting pages. Dividends left out. Costs 0.3% a side.

Run after the lab steps: `fetchpr.py`, `events.py`, `fillbm.py`, `test.py`, `book.py`, `near.py`, `evbook.py`, `evcheck.py`, `stm.py`, `fetchscr.py`, `fii.py`, `grow.py` (needs `../mlstop` from branch claude/project-thread-x9rvb0), `now.py`.

## Correction, 2 Jan 2027 (found while building the paper book, `../../results_book.py`)
The figures above let idle money enter gold on the same close that switched the market rule, without a cost. Done a day later with 0.3% a switch, as the paper book does it, the results-jump book makes **25.8%/yr (21.7 / 30.0), worst fall -25**, not 28.0. Beside the live books 2017-26: a third each 33.6%/yr, worst fall -22, worst year -13; 40 / 40 / 20 34.0, -24, -16 (live split 34.7, -28, -20). With idle cash earning nothing instead of 6% a year the 28.0 would be 25.8 as well. The live books' own test uses the same shortcut but rarely has idle money.
Replay of the paper book's own code with the live top-50 rule: Oct 2018-Sep 2022 29.5%/yr before tax (study's signals 35.3), Oct 2022-Jan 2027 about 32-34 (31.1). About one signal in ten differs at the edge of the top 50, which shows how much luck a 10-share book carries. Oct-Dec 2026 on NSE's own files: the same nine buys as the study, -0.8%.
