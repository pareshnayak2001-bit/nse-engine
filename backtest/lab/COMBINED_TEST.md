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
