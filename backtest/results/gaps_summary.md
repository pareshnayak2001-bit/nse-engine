# Pro-practice gaps vs live MID 10 and GROWTH 10 (2018-01-01 to 2026-12-16; live execution, after tax)

NIFTY 500 (price): 11.0%/yr, worst fall -38.3%. Run took 12979s. PASS = beats the live version in BOTH halves (2018-20 and 2021-now) and the average worst fall is not more than 1 point deeper. Stock books use price data without dividends (about 0.5-1%/yr low).

| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 live rules | 28.9 | 27.7 | 22.3 | 32.2 | -26.4 / -27.1 | -17.0 | 1.35 | 48.5 | 500 |  |
| MID 10 + skip 2%/5% price-band stocks | 28.9 | 28.1 | 21.7 | 32.5 | -26.7 / -28.0 | -17.1 | 1.35 | 48.3 | 506 | no |
| MID 10 + skip if promoter pledge >= 25% | 28.6 | 27.4 | 22.3 | 31.7 | -26.4 / -27.1 | -17.0 | 1.34 | 48.5 | 501 | no |
| MID 10 + skip if pledge >= 25% or up 5+ pts in a quarter | 28.6 | 27.4 | 22.3 | 31.7 | -26.4 / -27.1 | -17.0 | 1.34 | 48.5 | 501 | no |
| MID 10 + fills at next morning open | 27.3 | 26.6 | 19.0 | 31.5 | -25.9 / -26.0 | -18.7 | 1.28 | 46.5 | 500 | no |
| MID 10 + fills at the day average (O+H+L+C)/4 | 28.0 | 27.1 | 20.5 | 31.7 | -25.1 / -26.3 | -18.0 | 1.31 | 47.0 | 500 | no |
| GROWTH 10 live rules | 32.9 | 31.6 | 26.4 | 36.3 | -31.8 / -33.3 | -20.4 | 1.43 | 44.8 | 451 |  |
| GROWTH 10 + skip 2%/5% price-band stocks | 32.5 | 32.4 | 27.1 | 35.2 | -30.7 / -33.9 | -20.5 | 1.42 | 45.3 | 456 | no |
| GROWTH 10 + skip if promoter pledge >= 25% | 32.6 | 31.4 | 26.4 | 35.8 | -31.8 / -33.3 | -20.4 | 1.42 | 44.8 | 452 | no |
| GROWTH 10 + skip if pledge >= 25% or up 5+ pts in a quarter | 32.6 | 31.4 | 26.4 | 35.8 | -31.8 / -33.3 | -20.4 | 1.42 | 44.8 | 452 | no |
| GROWTH 10 + fills at next morning open | 31.0 | 30.1 | 22.7 | 35.4 | -30.3 / -31.4 | -21.9 | 1.36 | 43.6 | 451 | no |
| GROWTH 10 + fills at the day average (O+H+L+C)/4 | 31.8 | 30.6 | 24.1 | 35.9 | -30.7 / -32.4 | -21.5 | 1.39 | 43.4 | 451 | no |
| GROWTH 10 + skip stocks MID 10 already holds | 23.4 | 22.9 | 16.4 | 27.0 | -31.4 / -31.6 | -23.0 | 1.10 | 46.6 | 620 | no |

## How often each rule touched the top 10 (per rebalance)

Pledge history for 789 of 1147 stocks; earliest quarter 2017-12-31; stocks with data by 2018: 1, by 2020: 1.

- MID 10: price-band stocks 0.33 of 10, pledge known 0.1, pledge >= 25% 0.01, pledge >= 25% or rising 0.01 (169 rebalances)
- GROWTH 10: price-band stocks 0.46 of 10, pledge known 0.1, pledge >= 25% 0.01, pledge >= 25% or rising 0.01 (169 rebalances)
- GROWTH 10 top 10 already held by MID 10: 4.4 stocks on average, most 10; at least one in 100% of rebalances

## Cheapest passive alternative: momentum index funds (0.3%/yr fee, 12.5% tax on the gain when sold at the end)

| Index | data | %/yr before exit tax | %/yr after exit tax | worst fall | 2018-20 | 2021-now |
|---|---|---|---|---|---|---|
| Rebuilt Midcap150 Momentum 50 rules (equal weight, NSE prices) | price | 17.1 | 15.8 | -40.4 | 6.7 | 23.0 |

## Household: 50% MID 10 + 50% GROWTH 10 (rebalanced daily, live rules)

- 31.2%/yr after tax, worst fall -27.3%, worst calendar year -18.7%, worst 12 months -18.9%, 12-month periods below 0: 17.0%
- With GROWTH 10 skipping MID 10's stocks: 26.5%/yr, worst fall -27.2%
- Monthly return correlation MID 10 vs GROWTH 10: 0.86

| fall started | bottom | depth | days to bottom | recovered | days to recover |
|---|---|---|---|---|---|
| 2018-01-10 | 2018-11-28 | -20.8% | 322 | 2020-04-13 | 502 |
| 2020-09-16 | 2020-09-24 | -10.3% | 8 | 2020-11-13 | 50 |
| 2021-10-18 | 2021-11-29 | -10.7% | 42 | 2021-12-28 | 29 |
| 2022-01-17 | 2022-06-30 | -27.3% | 164 | 2023-07-03 | 368 |
| 2024-02-08 | 2024-03-13 | -14.1% | 34 | 2024-06-11 | 90 |
| 2025-01-03 | 2025-04-08 | -20.9% | 95 | 2025-12-12 | 248 |
| 2026-01-01 | 2026-03-23 | -20.8% | 81 | 2026-05-25 | 63 |
| 2026-10-07 | 2026-10-23 | -10.7% | 16 | 2026-12-08 | 46 |

## Order size vs that day's traded value (share of buys above 1% of the day's turnover)

| Book | per-book money 10 L | 25 L | 50 L | 1 Cr | median order, % of day (10 L) |
|---|---|---|---|---|---|
| MID 10 | 0.0% | 0.6% | 4.0% | 17.1% | 0.04 |
| GROWTH 10 | 1.1% | 8.6% | 21.3% | 40.6% | 0.07 |
