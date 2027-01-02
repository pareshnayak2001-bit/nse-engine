# Copying star investors (2 Jan 2027, research only, live rules unchanged)

Rules were fixed first (`RULES.md`). Data: 60,831 NSE shareholding filings, March 2018 to September 2026, each used only from the day it became public. Aug 2018 to 1 Jan 2027, after costs and tax.

**Verdict: nothing passed the pass mark. Copying the 18 makes less than MID 10 with deeper falls.**

| | % a year | to 2022 | from 2023 | worst fall |
|---|---|---|---|---|
| MID 10 live | 31.1 | 37.5 | 24.5 | -28.5 |
| GROWTH 10 live | 37.8 | 34.7 | 41.2 | -35.1 |
| Akash Bhanshali, all holdings | 27.8 | 25.4 | 30.4 | -46.7 |
| Mukul Agrawal, all holdings | 22.7 | 21.7 | 23.9 | -44.2 |
| All 18, 50 biggest stakes | 13.3 | 9.9 | 17.0 | -54.2 |
| All 18, 20 newest buys | 7.9 | 10.1 | 5.6 | -59.8 |
| Star-held, top 10 by momentum, live exits + gold | 23.1 | 24.0 | 22.1 | -31.4 |
| MID 10, star-held in the top 20 first | 29.3 | 37.1 | 21.3 | -29.5 |
| MID 10, skip if a star cut or left | 31.4 | 37.1 | 25.5 | -27.5 |
| GROWTH 10, star-held in the top 20 first | 32.7 | 33.1 | 32.3 | -31.6 |
| NIFTY 500 / Smallcap 250 (no dividends) | 11.2 / 13.8 | | | |

- Events: 413 new names beat similar shares by 3.9 points over 6 months after costs, t 1.0; 48% of them won. Shares gained 10.9 points against similar shares in the quarter of the purchase and 2.2 more before publication.
- Luck check (`luck.py`, holdings swapped for random similar shares 200 times): only Akash Bhanshali (0%) and Mukul Agrawal (1%) did better than chance. Two of 18 picked afterwards, so still some hindsight.
- No hindsight, Aug 2020 on: best 5 holders of the past two years 26.4, average share 24.2 (before costs), MID 10 36.2. Past rank barely predicts the next year (rank correlation -0.21 to 0.49, 7 to 21 people).
- Mukul Agrawal's published holdings, weighted by stake, no delay or costs: 23% a year from March 2018, 42% from March 2020, 56% for March 2020 to June 2025, 4% from September 2024.

Limits: only stakes of 1%+ are published; shares under Rs 1 Cr a day skipped; machine-readable filings start March 2018 and fewer companies had one then (932 against 2,222 now); Sanjay Dangi has no published personal stake under his pattern; books with under 5 names keep the rest in cash; some demergers count as plain falls.

Run: lab steps to `feats.py` with prices from 2016, `index.py`, `liq.py`, `getshp.py` (85 minutes), then `copy_test.py`, `events.py`, `blend.py`, `luck.py`.
