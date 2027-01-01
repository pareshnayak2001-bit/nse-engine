# Combined methods test: rules fixed on 1 Jan 2027, before any result was seen

Question: do several stock selection methods score better together, by voting or by averaging their ranks, than the live rules?

Already known before this test (so not blind): on prices, momentum + holders in profit, and five larger price blends, are in `results/exp1.csv` and `exp3.py`; half model + half momentum is in the ranking model test (26.4% against 27.0% for momentum alone). New here: votes, all three together, and profit growth as a vote.

**Methods.** M = live momentum rank. H = holders in profit (price / 1-year value-weighted average price). R = the ranking model of 1 Jan 2027, retrained each January on finished outcomes only, settings unchanged. G (GROWTH part only) = average rank of yearly EPS and sales growth, missing = middle.
A method "votes" for a stock when it ranks it in the top 20% of that day's uptrend list. G votes when EPS grew 50%+ and sales 30%+ (the live GROWTH rule).

**Pass mark.** A candidate must beat its benchmark in BOTH halves, after costs and tax, with a worst fall no deeper than the benchmark's. Average of four start days, as before. A pass means paper first, never straight to real money.

**Part A, against MID 10.** All NSE stocks since 2000, delisted included, Jan 2006 to Dec 2026, halves split at Jul 2016. Everything else as live MID 10: 10 stocks, keep while in the top 20, 25% band, SuperTrend exit, breadth and crash rules, gold.
- A1: average rank of M, H, R on the mid+small list (size rank 101-500)
- A2: at least 2 of 3 votes, same list, ordered by votes then average rank; unfilled places stay in cash
- A3: all 3 votes, same list, same ordering
- A4: average rank of M, H, R on MID 10's own list (101-250)

**Part B, against GROWTH 10.** 2018 to now, halves 2018-20 and 2021 to now, with the live negative-cash-flow skip and crash rule for every version.
- B1: average rank of M, H, R, G on the mid+small list
- B2: at least 3 of 4 votes, ordered by votes then average rank; unfilled places stay in cash
- B3: GROWTH 10's rule (top 50, fast growers first) with the top 50 and its order taken from the average of M, H, R

**Checks, not able to pass.** M alone on the same list (does combining help, or only the wider list?); M + H; M with two random voters in place of H and R; MID 10 must reproduce its known result (about 26.1 with halves 21.6 / 30.8 for 2006-2026). For any pass: chance that the lead is luck (block bootstrap), and a count of the years it led.

Stocks where a dividend, demerger or crash looks like a split in the price data (AURUM, SUVEN, GFLLIMITED, MIRZAINT, KESORAMIND, FEL, YESBANK) are blocked around that date in Part A, for every version.

# Results, Part A (against MID 10), 1 Jan 2027

**By the fixed rules A1 and A4 pass, but neither pass holds up on all start days.** Both lead the first half by only 0.2 points on the four start days the rules named. On all 20 start days (10 pairs, run after seeing the first table) A1 and A4 are behind MID 10 in the first half (21.8 and 22.2 against 22.6), and only 2 of 10 pairs lead in both halves.

| version | %/yr | 2006 to Jun 2016 | Jul 2016 to 2026 | 2018 to 2026 | worst fall | worst year | stocks held | luck p vs MID 10 | years ahead |
|---|---|---|---|---|---|---|---|---|---|
| MID 10 (live rule) | 25.5 | 21.6 | 29.6 | 28.4 | -33.4 | -20.8 | 9.6 | 1.00 | 0 of 21 |
| A1 average rank of 3 | 28.3 | 21.8 | 35.2 | 33.3 | -32.7 | -17.7 | 9.6 | 0.11 | 10 of 21 |
| A2 at least 2 of 3 votes | 27.5 | 21.2 | 34.3 | 32.4 | -28.7 | -16.6 | 8.1 | 0.22 | 11 of 21 |
| A3 all 3 votes | 23.2 | 14.5 | 32.7 | 30.6 | -27.2 | -11.6 | 5.6 | 0.72 | 8 of 21 |
| A4 average rank of 3, MID 10 list | 26.3 | 21.8 | 31.1 | 28.9 | -31.8 | -24.7 | 9.6 | 0.30 | 10 of 21 |
| check: momentum alone, 101-500 | 26.0 | 21.6 | 30.6 | 29.3 | -33.7 | -19.9 | 9.6 | 0.42 | 8 of 21 |
| check: momentum + holders, 101-500 | 27.9 | 22.1 | 33.9 | 30.9 | -34.5 | -24.9 | 9.6 | 0.17 | 10 of 21 |
| check: average, 2 random voters | 20.0 | 16.6 | 23.4 | 22.9 | -32.6 | -23.4 | 9.6 | 0.99 | 5 of 21 |
| check: 2 of 3 votes, 2 random voters | 17.1 | 12.1 | 22.3 | 21.6 | -29.3 | -19.6 | 6.9 | 1.00 | 6 of 21 |

Each start-day pair (all, half 1, half 2, worst fall): {"MID 10 (live rule)": [[25.0, 19.6, 30.7, -35.5], [26.0, 23.5, 28.6, -31.4]], "A1 average rank of 3": [[27.1, 20.9, 33.7, -32.9], [29.6, 22.7, 36.8, -32.5]], "A2 at least 2 of 3 votes": [[26.9, 20.6, 33.4, -28.8], [28.2, 21.7, 35.1, -28.6]], "A3 all 3 votes": [[22.2, 14.4, 30.5, -27.4], [24.3, 14.5, 34.9, -27.0]], "A4 average rank of 3, MID 10 list": [[26.5, 20.8, 32.3, -31.6], [26.2, 22.7, 29.8, -32.1]], "check: momentum alone, 101-500": [[24.9, 19.6, 30.5, -35.9], [27.1, 23.5, 30.8, -31.5]], "check: momentum + holders, 101-500": [[27.2, 21.3, 33.4, -35.2], [28.6, 23.0, 34.4, -33.9]], "check: average, 2 random voters": [[19.2, 16.1, 22.3, -33.0], [20.8, 17.1, 24.5, -32.2]], "check: 2 of 3 votes, 2 random voters": [[16.2, 9.4, 23.4, -30.2], [17.9, 14.8, 21.1, -28.3]]}

## Robustness, all 20 start days (`agree_check.py`; not fixed in advance)

**base**

| version | all | lowest-highest | half 1 | half 2 | without 2020 | 2022-26 | worst fall | pairs ahead: all / half 1 / half 2 / both |
|---|---|---|---|---|---|---|---|---|
| MID 10 | 26.1 | 24.5-28.0 | 22.6 | 29.8 | 23.3 | 18.2 | -32.9 | 0 / 0 / 0 / 0 |
| A1 | 29.3 | 27.8-30.9 | 21.8 | 37.2 | 24.7 | 22.1 | -34.0 | 10 / 2 / 10 / 2 |
| A2 | 28.5 | 26.6-30.0 | 22.1 | 35.3 | 24.0 | 20.2 | -30.2 | 10 / 3 / 10 / 3 |
| A4 | 26.1 | 25.1-27.1 | 22.2 | 30.2 | 23.0 | 17.2 | -33.2 | 4 / 2 / 8 / 2 |
| momentum 101-500 | 26.0 | 23.1-28.1 | 22.5 | 29.5 | 21.8 | 16.9 | -33.1 | 3 / 5 / 3 / 1 |
| momentum + holders | 28.3 | 26.7-30.6 | 23.4 | 33.5 | 23.9 | 18.6 | -32.9 | 10 / 8 / 10 / 8 |

**costs x2**

| version | all | lowest-highest | half 1 | half 2 | without 2020 | 2022-26 | worst fall | pairs ahead: all / half 1 / half 2 / both |
|---|---|---|---|---|---|---|---|---|
| MID 10 | 21.3 | 19.8-23.2 | 17.0 | 25.8 | 18.4 | 14.1 | -36.6 | 0 / 0 / 0 / 0 |
| A1 | 24.5 | 23.0-26.0 | 16.4 | 33.2 | 20.0 | 18.0 | -37.4 | 10 / 3 / 10 / 3 |
| A2 | 24.1 | 22.4-25.6 | 17.6 | 31.0 | 19.6 | 16.0 | -32.8 | 10 / 7 / 10 / 7 |
| A4 | 21.3 | 20.3-22.2 | 16.8 | 26.1 | 18.2 | 13.0 | -37.0 | 4 / 2 / 8 / 2 |
| momentum 101-500 | 21.3 | 18.5-23.4 | 17.0 | 25.8 | 17.1 | 13.0 | -36.7 | 5 / 5 / 3 / 1 |
| momentum + holders | 23.4 | 21.9-25.6 | 17.8 | 29.3 | 19.0 | 14.4 | -37.0 | 10 / 7 / 10 / 7 |

**one day late**

| version | all | lowest-highest | half 1 | half 2 | without 2020 | 2022-26 | worst fall | pairs ahead: all / half 1 / half 2 / both |
|---|---|---|---|---|---|---|---|---|
| MID 10 | 24.7 | 23.2-26.2 | 20.0 | 29.5 | 21.7 | 18.3 | -34.3 | 0 / 0 / 0 / 0 |
| A1 | 28.0 | 25.9-29.7 | 19.8 | 36.7 | 23.4 | 21.3 | -36.2 | 10 / 2 / 10 / 2 |
| A2 | 27.2 | 25.3-28.8 | 20.1 | 34.8 | 22.6 | 19.4 | -32.8 | 9 / 4 / 10 / 4 |
| A4 | 25.0 | 24.0-25.8 | 20.1 | 30.1 | 21.7 | 17.8 | -34.8 | 6 / 3 / 7 / 3 |
| momentum 101-500 | 24.4 | 21.2-26.3 | 19.9 | 29.1 | 20.2 | 16.2 | -35.6 | 3 / 4 / 4 / 1 |
| momentum + holders | 27.0 | 25.5-28.9 | 21.4 | 32.9 | 22.4 | 16.8 | -34.1 | 10 / 10 / 10 / 10 |

- Most of the gain is "holders in profit", already on paper as POWER 8: momentum + holders makes 28.3, adding the model 29.3. 2020 is a large part of the lead (without it 24.7 against 23.3).
- A1 leads in the second half on all 10 pairs, but the ranking model and POWER 8 were both seen to do well there before this test.
- Random voters make 20.0, so the votes do carry information.
- MID 10 reproduces: 21.6 in the first half as before, 25.5 overall against 26.1. The blocked stocks are the only rule difference; the split between that and the rebuilt data was not traced.
- Run: `agree_lab.py`; for the robustness table set LAB_DIR to a second folder whose feats.npz came from `feats.py` with `range(20)` start days, then `agree_check.py`.

## Paper book VOTE 10 (PARESH asked, 1 Jan 2027)
A1 as a paper book: `vote3.py`, config id `vote10`. The engine keeps about 410 days and no opening prices, so the ranking model there leaves out three overnight / intraday readings and the same-month seasonality, and ranks inside the 101-500 uptrend list only. Tested before use, 20 start days: 29.3% a year (22.2 / 36.8), worst fall -30.7, against 26.1 (22.6 / 29.8), -32.9 for MID 10.
`lab/vote3.py check`: the engine's top 20 matched the lab's on 19 to 20 names on four days. VOTE 20 (keep while top 40) and VOTE 30 (keep while top 60), same test: 26.2% a year (19.9 / 32.7), worst fall -29.6, and 23.6% (17.6 / 29.9), -27.7. Paper only, PARESH asked 1 Jan 2027.
Started from the 31 Dec 2026 close, bought at that same close; the test buys one close later. The model learned only from outcomes finished by that day. Re-make the model each January with `lab/vote3.py train`.

# Results, Part B (against GROWTH 10), 1 Jan 2027: all three FAILED
B1 and B3 lead since 2021 but trail in 2018-20, and every candidate has a deeper worst fall than GROWTH 10. Random voters do far worse, so the votes carry information, but not enough to beat the live rule. Profit and sales data covered 877 of 1,147 stocks; the live promoter and results-day rules were not in the test, for any version.

| version | %/yr | 2018-20 | 2021-now | worst fall | worst year | stocks found | shared with GROWTH 10 | luck p | years ahead |
|---|---|---|---|---|---|---|---|---|---|
| GROWTH 10 (live rule) | 33.3 | 31.0 | 34.2 | -25.1 | -18.4 | 10.0 | 10.0 | 1.00 | 0 of 9 |
| B1 average rank of 4 | 35.3 | 30.3 | 37.7 | -27.8 | -22.2 | 10.0 | 5.8 | 0.25 | 6 of 9 |
| B2 at least 3 of 4 votes | 29.2 | 26.6 | 30.3 | -29.4 | -18.0 | 7.7 | 4.6 | 0.91 | 4 of 9 |
| B3 GROWTH rule on the 3-method top 50 | 33.8 | 29.1 | 35.8 | -28.9 | -23.0 | 10.0 | 7.5 | 0.50 | 5 of 9 |
| check: momentum alone, same list | 26.0 | 32.3 | 22.9 | -34.4 | -18.9 | 10.0 | 6.7 | 1.00 | 3 of 9 |
| check: B1 with 2 random voters | 23.2 | 23.3 | 22.9 | -29.0 | -25.9 | 10.0 | 3.8 | 1.00 | 3 of 9 |
| check: B2 with 2 random voters | 14.2 | 13.4 | 14.6 | -24.9 | -3.8 | 2.6 | 1.5 | 0.97 | 4 of 9 |
| check: B3 with 2 random voters | 20.9 | 21.0 | 20.6 | -30.3 | -23.2 | 10.0 | 4.8 | 1.00 | 1 of 9 |
| for reference: MID 10 | 28.7 | 24.6 | 30.6 | -26.5 | -16.9 | 10.0 | 4.3 | 0.86 | 5 of 9 |

Each start-day pair (all, 2018-20, 2021-now, worst fall): {"GROWTH 10 (live rule)": [[34.7, 33.0, 35.3, -26.0], [31.9, 29.1, 33.1, -24.1]], "B1 average rank of 4": [[34.9, 28.6, 37.9, -28.4], [35.7, 32.0, 37.4, -27.2]], "B2 at least 3 of 4 votes": [[28.7, 26.4, 29.5, -28.2], [29.7, 26.8, 31.0, -30.5]], "B3 GROWTH rule on the 3-method top 50": [[35.2, 27.9, 38.6, -29.6], [32.4, 30.4, 33.1, -28.2]], "check: momentum alone, same list": [[25.7, 31.0, 23.1, -34.3], [26.2, 33.6, 22.7, -34.5]], "check: B1 with 2 random voters": [[23.9, 22.6, 24.3, -28.5], [22.5, 24.1, 21.4, -29.6]], "check: B2 with 2 random voters": [[12.0, 12.0, 12.0, -25.8], [16.4, 14.9, 17.2, -24.0]], "check: B3 with 2 random voters": [[21.5, 23.8, 20.1, -26.9], [20.2, 18.2, 21.1, -33.7]], "for reference: MID 10": [[29.7, 26.9, 31.0, -27.1], [27.7, 22.3, 30.3, -25.9]]}
