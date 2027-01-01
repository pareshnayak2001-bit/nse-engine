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
