# Combined check: crash rule + negative-cash-flow skip on the live 50/50 mix (17 Dec 2026)

2017-01-01 to 2026-12-17, after tax, live machinery. Mix = MID 10 half A 25% + half B 25% + GROWTH 10 50% (no re-balancing between books); avg over start-day sets 0/10/0 and 5/15/5. Crash rule: NIFTY 50 5-day fall >= 7% -> both books all in gold for 20 trading days. Cash-flow rule: GROWTH 10 does not BUY a stock whose latest annual operating cash flow is negative.

| version | GROWTH 10 earnings lag | mix %/yr | to 2020 | 2021-now | worst fall | worst year | 2020 | 2022 | MID 10 %/yr | GROWTH 10 %/yr |
|---|---|---|---|---|---|---|---|---|---|---|
| LIVE (neither rule) | 7 days | 35.2 | 35.8 | 34.7 | -28.1 | -17.7 | 111.9 | -12.3 | 32.9 | 36.1 |
| + cash-flow skip only | 7 days | 37.0 | 38.7 | 35.7 | -27.9 | -16.2 | 120.4 | -12.4 | 32.9 | 38.2 |
| + crash rule only | 7 days | 35.8 | 37.4 | 34.6 | -28.1 | -17.7 | 121.8 | -12.3 | 33.5 | 36.7 |
| + BOTH rules | 7 days | 37.8 | 40.8 | 35.7 | -28.0 | -16.2 | 133.4 | -12.4 | 33.5 | 39.1 |
| LIVE (neither rule) | 60 days | 33.4 | 35.2 | 32.1 | -29.2 | -16.8 | 111.1 | -11.9 | 32.9 | 33.6 |
| + cash-flow skip only | 60 days | 35.2 | 38.5 | 32.8 | -29.5 | -16.5 | 122.1 | -14.0 | 32.9 | 36.5 |
| + crash rule only | 60 days | 33.9 | 36.6 | 32.1 | -29.2 | -16.8 | 119.7 | -11.9 | 33.5 | 34.3 |
| + BOTH rules | 60 days | 35.8 | 40.2 | 32.8 | -29.5 | -16.5 | 133.1 | -14.0 | 33.5 | 37.2 |

Crash-rule days since 2017-01-01: 37. Run took 366s.
