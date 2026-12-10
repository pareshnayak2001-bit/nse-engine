# Entry filters from the ChartsMaze screens vs live MID 10 and GROWTH 10 (2018-01-01 to 2026-12-09; live execution, after tax)

NIFTY 500: 11.2%/yr, worst fall -38.3%. Results dates for 889 stocks. Run took 11714s. PASS = beats its live version in BOTH halves and the average worst fall is not more than 1 point deeper.

| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 live rules | 29.2 | 28.0 | 22.5 | 32.5 | -26.2 / -26.5 | -16.8 | 1.36 | 48.6 | 500 |  |
| MID 10 + skip if up-day volume < down-day volume (50 days) | 27.4 | 26.4 | 22.1 | 30.0 | -27.6 / -28.8 | -19.7 | 1.29 | 48.0 | 542 | no |
| MID 10 + skip if up/down volume < 0.8 | 28.7 | 28.2 | 20.5 | 32.9 | -26.1 / -27.1 | -19.6 | 1.35 | 48.4 | 510 | no |
| MID 10 + biggest-volume-of-the-year up day in last month moves to the front of the top 20 | 26.2 | 25.4 | 14.1 | 32.6 | -27.4 / -29.2 | -18.4 | 1.24 | 47.6 | 524 | no |
| MID 10 + skip if results due within 3 trading days | 27.0 | 24.8 | 18.3 | 31.4 | -27.0 / -27.0 | -17.9 | 1.29 | 50.5 | 544 | no |
| MID 10 + volume skip (<1) AND results skip | 25.2 | 22.8 | 17.5 | 29.2 | -27.9 / -28.9 | -19.7 | 1.21 | 48.9 | 588 | no |
| GROWTH 10 live rules | 32.6 | 31.6 | 24.2 | 37.0 | -25.4 / -25.7 | -20.6 | 1.42 | 43.7 | 444 |  |
| GROWTH 10 + skip if up-day volume < down-day volume (50 days) | 30.4 | 30.1 | 24.1 | 33.7 | -26.7 / -27.1 | -23.0 | 1.34 | 44.4 | 494 | no |
| GROWTH 10 + skip if up/down volume < 0.8 | 32.2 | 31.9 | 22.4 | 37.3 | -27.0 / -27.3 | -23.3 | 1.40 | 43.9 | 462 | no |
| GROWTH 10 + biggest-volume-of-the-year up day in last month moves to the front of the top 20 | 29.5 | 28.2 | 23.6 | 32.5 | -32.9 / -36.7 | -20.0 | 1.28 | 42.4 | 463 | no |
| GROWTH 10 + skip if results due within 3 trading days | 31.3 | 29.9 | 22.6 | 35.8 | -24.9 / -25.5 | -19.8 | 1.39 | 47.2 | 506 | no |
| GROWTH 10 + volume skip (<1) AND results skip | 29.5 | 27.9 | 21.8 | 33.5 | -27.1 / -28.0 | -23.4 | 1.31 | 46.7 | 554 | no |

## How often each filter touched the picks (per rebalance, top 10)

- MID 10: volume < 1 on 0.7 of 10, < 0.8 on 0.3, results due on 0.55, big-volume day in top 20 on 3.4 (169 rebalances)
- GROWTH 10: volume < 1 on 0.7 of 10, < 0.8 on 0.3, results due on 0.65, big-volume day in top 20 on 3.3 (169 rebalances)

## Screen scorecard (every Friday 2015-now, next 1 and 3 months vs NIFTY 500, before costs)

"Edge" = 3-month excess return at least 1 point above the baseline AND beats NIFTY 500 more often than the baseline. Before costs; a screen with no edge here cannot have one after costs.

| Screen | stock-weeks | 1M vs NIFTY 500 | beat 1M | 3M vs NIFTY 500 | beat 3M | edge? |
|---|---|---|---|---|---|---|
| All liquid stocks (baseline) | 303996 | 0.2% | 46.0% | 0.9% | 45.4% |  |
| Inside bar (daily, uptrend) | 29166 | 0.6% | 46.2% | 1.7% | 46.9% | no |
| NR7 (narrowest of 7 days, uptrend) | 27582 | 0.5% | 46.2% | 1.5% | 46.1% | no |
| Volume surge (3x turnover, up 3%+) | 10169 | 0.3% | 45.3% | 1.1% | 43.9% | no |
| Gap-up (opened above yesterday high, up 4%+, 2x turnover) | 2292 | 0.4% | 46.0% | 2.0% | 44.5% | no |
| Gap filling (back near a gap of the last 20 days) | 26327 | 0.3% | 45.2% | 0.9% | 44.8% | no |
| Shakeout 200 EMA (below it in last 5 days, back above today) | 4899 | -0.2% | 44.5% | -0.2% | 43.7% | no |
| Biggest volume day of the year, up day, last month | 30287 | 0.5% | 45.9% | 1.3% | 45.1% | no |
| Accumulation (up-day volume 1.5x down-day, 50 days, above 200 DMA) | 111314 | 0.7% | 46.4% | 2.0% | 46.5% | yes |
| Near resistance (3+ touches of a 6-month ceiling, within 5% below) | 49383 | 0.8% | 49.0% | 2.4% | 49.6% | yes |
| Momentum top 100 (3-month return) | 60833 | 0.7% | 47.4% | 2.1% | 47.1% | yes |
| Weekly AND monthly RSI above 60 | 80042 | 1.0% | 48.2% | 2.8% | 48.6% | yes |
| Near 52-week high (within 5%, uptrend) | 65839 | 1.1% | 49.2% | 2.8% | 49.8% | yes |
| 3 weeks tight (weekly closes within 1.5%) | 11158 | 0.4% | 47.7% | 1.1% | 47.3% | no |
