# Ranking model test: rules fixed on 1 Jan 2027, before any result was seen

Question: does a learning-to-rank model (LambdaMART) pick better stocks than the live rules?

**Pass mark.** The main version must earn more per year than MID 10 in BOTH halves of the test, after costs and tax. Anything else is a fail.

- Main version: the model re-orders MID 10's own uptrend list (size rank 101-250). Everything else is identical: 10 stocks, keep while in the top 20, 25% band, weekly SuperTrend exit, breadth and crash rules, gold, four start days, next-close fills.
- Data: every NSE stock since 2000, delisted ones included, prices and volumes only. Test 2006-01 to 2026-12. Halves: 2006-01 to 2016-06, 2016-07 to 2026-12.
- Model: LightGBM lambdarank, 300 trees, learning rate 0.03, 15 leaves, at least 200 rows a leaf, 70% of rows and columns per tree, L2 1, average of 5 seeds. These settings are not tuned on the results.
- Learns from the mid+small uptrend list (101-500) on 4 days a month. Each feature is turned into a rank within that day's list. Target: fifth of the list by return over the next 63 sessions.
- Retrained every January, only on rows whose 63 sessions had fully ended before that January.
- Checks: MID 10 must reproduce its known result; a model taught on shuffled answers must not beat the real one; no training row may reach into the test year.
- Side versions, reported but NOT able to pass: model picks freely from 101-500; half model, half momentum (both lists); the same model as plain return prediction.
- GROWTH 10: same model with profit and sales growth added, in the harness used on 19 Dec 2026 (2018 to now, halves 2018-20 and 2021 to now). Same mark against GROWTH 10. Its earlier baseline was 32.1% a year.

# Results, 1 Jan 2027: FAILED against MID 10

The main version lost in both halves (14.0 against 21.6, and 25.6 against 30.8). The rules above were pushed in commit ff7edb7 before any result existed.

| version | %/yr | 2006 to Jun 2016 | Jul 2016 to 2026 | 2018 to 2026 | worst fall | worst year |
|---|---|---|---|---|---|---|
| MID 10 (live rule) | 26.1 | 21.6 | 30.8 | 29.8 | -33.4 | -20.8 |
| RANK MAIN: model orders the MID 10 list | 19.6 | 14.0 | 25.6 | 26.0 | -36.1 | -21.8 |
| side: model picks freely 101-500 | 22.6 | 14.6 | 31.1 | 30.7 | -33.3 | -19.6 |
| side: momentum picks 101-500 | 27.0 | 21.6 | 32.7 | 31.7 | -33.7 | -19.9 |
| side: half model half momentum, MID 10 list | 24.1 | 18.2 | 30.3 | 28.9 | -36.5 | -21.9 |
| side: half and half, 101-500 | 26.4 | 18.1 | 35.3 | 34.1 | -34.9 | -19.0 |
| side: plain return prediction, MID 10 list | 17.9 | 14.9 | 21.1 | 22.7 | -34.3 | -23.8 |
| check: shuffled answers, MID 10 list | 9.2 | 10.4 | 8.0 | 6.9 | -32.4 | -21.0 |

Each pair: {"MID 10 (live rule)": [[25.4, 19.6, 31.5], [26.7, 23.5, 30.0]], "RANK MAIN: model orders the MID 10 list": [[19.7, 13.2, 26.6], [19.6, 14.8, 24.6]], "side: model picks freely 101-500": [[21.9, 13.7, 30.8], [23.3, 15.6, 31.5]], "side: momentum picks 101-500": [[25.8, 19.6, 32.3], [28.2, 23.5, 33.0]], "side: half model half momentum, MID 10 list": [[23.3, 16.5, 30.6], [24.9, 20.0, 29.9]], "side: half and half, 101-500": [[25.6, 16.9, 35.0], [27.3, 19.3, 35.7]], "side: plain return prediction, MID 10 list": [[18.7, 14.8, 22.6], [17.2, 14.9, 19.5]], "check: shuffled answers, MID 10 list": [[8.6, 10.0, 7.3], [9.8, 10.8, 8.7]]}

| order | match with next 63-day order | top 10 beat the list by, % |
|---|---|---|
| momentum | 0.069 | 3.53 |
| rank | 0.041 | 1.82 |
| reg | 0.057 | 0.97 |
| shuf | -0.019 | -0.78 |

Training rows 7714 to 101661. Most used: skew 6%, mom 5%, clen252 5%, illiq 5%, on252 4%, upv 3%, corr 3%, pos 3%, vol 3%, mdd 3%

- MID 10 reproduced: 25.9% a year for 2000-2026 on these two start-day pairs (README: 24.0 to 26.7 across start days).
- Wiping every price answer from late 2011 on left the 2012 predictions unchanged, so no future data leaks in. Shuffled answers fell to 9.2% a year.
- Side version "half and half, 101-500" led in the second half only (35.3 against 30.8; momentum alone on the same list made 32.7) and lost the first. It could not pass by the rules, and it is one of several side versions tried.
- Before 17 Sep 2007 the NIFTY crash rule uses the Sensex (5-day moves correlate 0.99), for every version alike.
- Not applied here: the live promoter check, as there is no free history back to 2006. The same for every version.

## GROWTH 10: FAILED too

2018 to 2026, after costs and tax, run by `backtest/rank_bt.py` (full table in `backtest/results/rank_summary.md`).

| | %/yr | 2018-20 | 2021 to now | worst fall |
|---|---|---|---|---|
| GROWTH 10 | 31.5 | 26.0 | 34.1 | -25.9 |
| Model orders the same top 50 | 21.8 | 17.1 | 24.0 | -34.7 |
| MID 10 | 28.0 | 22.5 | 30.7 | -26.5 |
| Model orders the MID 10 list | 23.4 | 11.5 | 29.6 | -30.4 |

- The live rows are close to the 19 Dec 2026 run (GROWTH 10 32.1, MID 10 28.9).
- Gap: the company-results download hit its time limit after about 1,000 of 1,147 stocks, in alphabetical order. The rest had no profit or sales growth, for GROWTH 10 and the model alike. Not rerun.
- Uses today's Screener figures with a 7-day results lag, which flatters anything built on growth, GROWTH 10 included.
