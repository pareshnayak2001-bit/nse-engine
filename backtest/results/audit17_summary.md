# App-audit ideas backtest (17 Dec 2026)

2017-01-01 to 2026-12-17, after tax, live machinery, avg of 2 start-day pairs unless said. Screener data: charts 716, annual 807, industry 727.

## 5) Forensic flags: forward 6M vs all liquid stocks with annual data (monthly, before costs)

| group | part | obs | 6M vs all % | beat % |
|---|---|---|---|---|
| Clean (0 flags) | all | 22815 | -0.5 | 41 |
| Clean (0 flags) | 2017-20 | 6329 | 0.9 | 45 |
| Clean (0 flags) | 2021-now | 16486 | -1.6 | 39 |
| 1+ flags | all | 21024 | 0.5 | 43 |
| 1+ flags | 2017-20 | 5417 | -1.1 | 41 |
| 1+ flags | 2021-now | 15607 | 1.7 | 43 |
| 2+ flags | all | 6545 | 0.9 | 43 |
| 2+ flags | 2017-20 | 1862 | -0.8 | 40 |
| 2+ flags | 2021-now | 4683 | 2.3 | 43 |
| Cash < 50% of operating profit | all | 7210 | -0.8 | 41 |
| Cash < 50% of operating profit | 2017-20 | 1528 | -3.8 | 36 |
| Cash < 50% of operating profit | 2021-now | 5682 | 1.5 | 43 |
| Debtor days rising | all | 3418 | 10.0 | 43 |
| Debtor days rising | 2017-20 | 766 | 21.5 | 42 |
| Debtor days rising | 2021-now | 2652 | 1.4 | 44 |
| Other income > 30% of PBT | all | 9704 | 0.6 | 42 |
| Other income > 30% of PBT | 2017-20 | 2834 | -0.7 | 42 |
| Other income > 30% of PBT | 2021-now | 6870 | 1.7 | 42 |
| Odd tax rate | all | 8459 | 1.0 | 44 |
| Odd tax rate | 2017-20 | 2465 | -0.7 | 43 |
| Odd tax rate | 2021-now | 5994 | 2.3 | 45 |

## Portfolios

| variant | %/yr | worst start | to 2020 | 2021-now | worst fall avg / worst | worst year |
|---|---|---|---|---|---|---|
| MID 10 live | 32.9 | 32.9 | 33.9 | 32.1 | -26.8 / -26.9 | -16.5 |
| GROWTH 10 (as tested so far = two halves day 1 + 11) | 36.1 | 35.3 | 36.8 | 35.6 | -31.2 / -32.9 | -18.2 |
| QUALITY 30 (paper rules) | 24.0 | 23.8 | 22.9 | 24.6 | -28.6 / -30.4 | -14.9 |
| MID 10, smooth breadth ramp (25% steps) | 25.9 | 25.7 | 23.6 | 27.3 | -32.6 / -33.5 | -21.9 |
| MID 10, smooth breadth ramp (20% steps) | 25.8 | 25.7 | 21.5 | 28.5 | -36.2 / -36.9 | -18.8 |
| GROWTH 10, smooth breadth ramp (25% steps) | 31.3 | 30.3 | 30.7 | 31.7 | -38.3 / -40.0 | -24.5 |
| GROWTH 10, smooth breadth ramp (20% steps) | 30.4 | 29.1 | 28.1 | 31.9 | -34.3 / -36.6 | -19.6 |
| QUALITY 30, sector-aware quality | 24.8 | 24.7 | 22.7 | 25.9 | -27.5 / -28.7 | -14.9 |
| QUALITY 10 rules, market-wide quality | 25.6 | 25.3 | 26.2 | 24.9 | -29.6 / -33.4 | -20.0 |
| QUALITY 10 rules, sector-aware quality | 26.7 | 26.4 | 26.7 | 26.3 | -29.9 / -32.5 | -18.0 |
| Sleeve: LOW-VOL 20 | 9.9 | 9.8 | 13.0 | 7.8 | -19.2 / -19.7 | -5.8 |
| Sleeve: QUALITY-VALUE 20 | 19.2 | 18.8 | 21.4 | 17.5 | -22.9 / -23.2 | -15.8 |
| MID 10, skip buys with 1+ forensic flags | 28.5 | 28.3 | 34.3 | 24.7 | -35.7 / -36.6 | -17.3 |
| MID 10, skip buys with 2+ forensic flags | 29.5 | 28.8 | 29.8 | 29.2 | -31.4 / -32.2 | -16.8 |
| GROWTH 10, skip buys with 1+ forensic flags | 28.5 | 27.1 | 36.3 | 23.4 | -41.7 / -42.6 | -24.1 |
| GROWTH 10, skip buys with 2+ forensic flags | 33.4 | 32.7 | 35.1 | 32.2 | -32.7 / -33.0 | -19.8 |
| QUALITY 30, skip buys with 1+ forensic flags | 22.0 | 21.9 | 22.1 | 21.8 | -28.0 / -28.2 | -13.8 |
| QUALITY 30, skip buys with 2+ forensic flags | 24.1 | 24.1 | 22.0 | 25.3 | -29.7 / -30.2 | -13.9 |

## 1) GROWTH 10: one portfolio (each start day alone) vs two staggered halves

| version | %/yr avg | worst start | worst fall avg / worst | worst year avg |
|---|---|---|---|---|
| GROWTH 10 one portfolio | 36.0 | 33.6 | -31.2 / -35.0 | -18.8 |
| GROWTH 10 two halves | 36.1 | 35.3 | -31.2 / -32.9 | -18.2 |
| MID 10 live one portfolio | 32.8 | 30.0 | -28.3 / -32.6 | -18.1 |
| MID 10 live two halves | 32.9 | 32.9 | -26.8 / -26.9 | -16.5 |

## 3) Third sleeve (buy-and-hold thirds, no re-balancing between sleeves)

| mix | %/yr | to 2020 | 2021-now | worst fall | worst year |
|---|---|---|---|---|---|
| LIVE 50/50 MID 10 / GROWTH 10 | 35.0 | 34.6 | 35.2 | -27.4 | -16.7 |
| Thirds with LOW-VOL 20 | 30.5 | 28.6 | 31.6 | -26.2 | -12.5 |
| Thirds with QUALITY-VALUE 20 | 31.4 | 30.5 | 31.8 | -25.9 | -16.1 |
| Thirds with QUALITY 30 (paper rules) | 32.3 | 31.2 | 32.8 | -26.3 | -16.3 |

Monthly return correlations:

                  MID 10  GROWTH 10  LOW-VOL 20  QUALITY-VALUE 20  QUALITY 30
MID 10              1.00       0.86        0.59              0.77        0.89
GROWTH 10           0.86       1.00        0.47              0.71        0.84
LOW-VOL 20          0.59       0.47        1.00              0.64        0.64
QUALITY-VALUE 20    0.77       0.71        0.64              1.00        0.86
QUALITY 30          0.89       0.84        0.64              0.86        1.00

Run took 377s.
