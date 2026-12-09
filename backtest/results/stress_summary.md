# Stress test of MID 10 and GROWTH 10 (2018-01-01 to 2026-12-08, MID 10 also from 2015; live execution, after tax)

NIFTY 500 (price only, no tax) from 2018: 11.1%/yr, worst fall -38.3%. Run took 5834s. Quarterly chart data for 414 of 1145 growth-list stocks.

## Checks 2-4: costs, delays, best trades, size

| Strategy | Test | %/yr | 2018-20 (or 2015-20) | 2021-now | worst fall | worst year | Sharpe |
|---|---|---|---|---|---|---|---|
| MID 10 | live rules (base) | 29.2 | 22.7 | 32.4 | -26.3 | -16.8 | 1.36 |
| MID 10 | costs x2 (0.6% per side) | 24.9 | 18.8 | 28.0 | -28.0 | -20.2 | 1.19 |
| MID 10 | costs x3 (0.9% per side) | 20.7 | 15.0 | 23.5 | -31.0 | -23.5 | 1.02 |
| MID 10 | 1 day late (buys, sells and SuperTrend exits) | 27.8 | 19.1 | 32.2 | -29.5 | -16.6 | 1.30 |
| MID 10 | 2 days late (buys, sells and SuperTrend exits) | 27.0 | 18.6 | 31.2 | -29.5 | -18.2 | 1.26 |
| MID 10 | 8 stocks instead of 10 | 28.4 | 21.0 | 32.3 | -27.4 | -18.1 | 1.29 |
| MID 10 | 12 stocks instead of 10 | 27.8 | 18.5 | 32.5 | -26.3 | -18.7 | 1.34 |
| MID 10 | without its best 1 trade (day 1+11 halves) | 29.9 | 24.7 | 32.4 | -26.6 | -14.1 | 1.38 |
| MID 10 | without its best 5 trades (day 1+11 halves) | 28.2 | 24.7 | 29.9 | -26.6 | -14.1 | 1.32 |
| MID 10 | without its best 10 trades (day 1+11 halves) | 25.9 | 24.7 | 26.4 | -26.6 | -14.1 | 1.24 |
| GROWTH 10 | live rules (base) | 30.8 | 29.1 | 31.7 | -30.0 | -17.4 | 1.37 |
| GROWTH 10 | costs x2 (0.6% per side) | 26.8 | 25.0 | 27.8 | -32.9 | -20.7 | 1.22 |
| GROWTH 10 | costs x3 (0.9% per side) | 22.9 | 21.0 | 23.8 | -35.8 | -23.9 | 1.07 |
| GROWTH 10 | 1 day late (buys, sells and SuperTrend exits) | 30.4 | 24.6 | 33.3 | -33.8 | -19.8 | 1.34 |
| GROWTH 10 | 2 days late (buys, sells and SuperTrend exits) | 29.9 | 23.4 | 33.3 | -32.4 | -18.7 | 1.31 |
| GROWTH 10 | 8 stocks instead of 10 | 29.7 | 30.7 | 29.2 | -31.6 | -19.4 | 1.30 |
| GROWTH 10 | 12 stocks instead of 10 | 31.1 | 32.2 | 30.5 | -27.9 | -16.1 | 1.41 |
| GROWTH 10 | without its best 1 trade (day 1+11 halves) | 31.7 | 28.0 | 33.6 | -28.1 | -16.9 | 1.39 |
| GROWTH 10 | without its best 5 trades (day 1+11 halves) | 29.6 | 28.0 | 30.3 | -28.1 | -16.9 | 1.31 |
| GROWTH 10 | without its best 10 trades (day 1+11 halves) | 27.8 | 28.0 | 27.6 | -28.8 | -16.9 | 1.25 |
| MID 10 (from 2015) | live rules (base) | 26.9 | 21.6 | 32.3 | -26.6 | -17.7 | 1.24 |

The "without best trades" rows use only the live day 1 + day 11 halves; compare them with: MID 10 30.4%/yr; GROWTH 10 31.9%/yr; MID 10 (from 2015) 26.6%/yr

MID 10: 1014 closed trades. Share of all net profit from the best 1/5/10/20 trades: 1: 6%, 5: 16%, 10: 28%, 20: 46%. Best 5 (stock, bought, sold, gain Rs lakh on a Rs 10 lakh start): WELCORP 2026-05-05→2026-09-02 9.0; WELCORP 2026-05-19→2026-09-17 5.1; SYRMA 2026-06-02→2026-10-05 4.3; KALYANKJIL 2024-07-02→2024-10-03 3.9; MTARTECH 2026-01-19→2026-05-19 3.9
GROWTH 10: 900 closed trades. Share of all net profit from the best 1/5/10/20 trades: 1: 4%, 5: 19%, 10: 36%, 20: 62%. Best 5 (stock, bought, sold, gain Rs lakh on a Rs 10 lakh start): TDPOWERSYS 2026-03-05→2026-08-18 5.7; PGEL 2024-08-19→2024-12-17 5.5; DIACABS 2026-06-02→2026-08-04 5.2; MTARTECH 2026-01-29→2026-05-19 4.8; CUPID 2025-10-17→2026-01-19 4.7

## Check 1: random picks (200 runs each, day 1 + 11 halves, same exits / gold / tax / costs)

| Strategy (its own %/yr) | Random baseline | runs | random median %/yr | random 5th-95th | best random | strategy beats % of random runs | random median worst fall |
|---|---|---|---|---|---|---|---|
| MID 10 (30.4) | random 10 from the same MID uptrend list (tests the ranking) | 200 | 10.5 | 7.2 to 14.3 | 16.0 | 100.0 | -29.5 |
| MID 10 (30.4) | random 10 from ALL mid caps, no trend filter (tests filter + ranking) | 200 | 4.7 | 1.6 to 8.3 | 10.3 | 100.0 | -37.7 |
| MID 10 (from 2015) (26.6) | random 10 from the same MID uptrend list (tests the ranking) | 200 | 9.3 | 6.6 to 12.5 | 15.1 | 100.0 | -30.6 |
| GROWTH 10 (31.9) | random 10 from the same top 50 (tests the growers-first order) | 200 | 18.3 | 14.3 to 23.4 | 26.3 | 100.0 | -33.2 |
| GROWTH 10 (31.9) | random 10 from the whole mid+small uptrend list | 200 | 10.2 | 6.3 to 13.9 | 16.9 | 100.0 | -34.1 |
| GROWTH 10 (31.9) | random 10 from ALL mid+small caps, no trend filter | 200 | 4.8 | 1.1 to 8.4 | 10.3 | 100.0 | -40.5 |

## Check 5: market regimes (monthly, day 1 + 11 halves)

| Strategy | Split by | Regime | months | strategy avg/month | NIFTY 500 avg/month | months strategy beat NIFTY |
|---|---|---|---|---|---|---|
| MID 10 | trend at start of month | falling | 17 | 4.0 | 4.6 | 41% |
| MID 10 | trend at start of month | sideways | 26 | 2.4 | -0.3 | 62% |
| MID 10 | trend at start of month | uptrend | 64 | 2.1 | 0.6 | 55% |
| MID 10 | the month itself | NIFTY month down >3% | 19 | -4.0 | -6.3 | 63% |
| MID 10 | the month itself | NIFTY month flat (-3 to +3%) | 50 | 1.6 | -0.0 | 54% |
| MID 10 | the month itself | NIFTY month up >3% | 38 | 6.8 | 6.0 | 50% |
| GROWTH 10 | trend at start of month | falling | 17 | 4.2 | 4.6 | 47% |
| GROWTH 10 | trend at start of month | sideways | 26 | 3.4 | -0.3 | 73% |
| GROWTH 10 | trend at start of month | uptrend | 64 | 1.9 | 0.6 | 56% |
| GROWTH 10 | the month itself | NIFTY month down >3% | 19 | -4.1 | -6.3 | 58% |
| GROWTH 10 | the month itself | NIFTY month flat (-3 to +3%) | 50 | 1.8 | -0.0 | 62% |
| GROWTH 10 | the month itself | NIFTY month up >3% | 38 | 7.2 | 6.0 | 55% |

Calendar years (%):

| Year | MID 10 | GROWTH 10 | NIFTY 500 |
|---|---|---|---|
| 2018 | -14.1 | -16.9 | -2.8 |
| 2019 | 6.8 | 7.4 | 7.7 |
| 2020 | 111.2 | 135.0 | 16.7 |
| 2021 | 130.7 | 84.9 | 30.2 |
| 2022 | -9.0 | -14.1 | 3.0 |
| 2023 | 49.0 | 92.3 | 25.8 |
| 2024 | 37.7 | 22.1 | 15.2 |
| 2025 | -0.8 | 15.7 | 6.7 |
| 2026 | 29.2 | 31.4 | 1.5 |

## Check 6: multiple testing (1425 earlier backtest variants found in results/; their Sharpe spread sets the luck bar)

| Strategy | Sharpe | return over NIFTY 500: info ratio | t | chance it is luck (1 test) | after 40 tests | after 100 tests | deflated Sharpe prob (40 / 100 / all trials) | luck bar Sharpe (40 / all) | bootstrap: share of resamples beating NIFTY 500 |
|---|---|---|---|---|---|---|---|---|---|
| MID 10 | 1.40 | 0.93 | 2.7 | 0.0031 | 0.124 | 0.311 | 0.997 / 0.994 / 0.980 | 0.44 / 0.68 | 100% |
| GROWTH 10 | 1.39 | 0.94 | 2.8 | 0.0027 | 0.106 | 0.266 | 0.996 / 0.994 / 0.979 | 0.44 / 0.68 | 99% |
| MID 10 (from 2015) | 1.23 | 0.79 | 2.7 | 0.0035 | 0.142 | 0.355 | 0.995 / 0.991 / 0.965 | 0.44 / 0.68 | 99% |
