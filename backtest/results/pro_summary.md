# Pro checks + GROWTH 10 hardening (2018-01-01 to 2026-12-16; live execution, after tax)

NIFTY 500: 11.0%/yr, worst fall -38.3%. Run took 11259s. Shareholding history for 1136 of 1147 stocks, SAST promoter rows 13002, quarterly EPS tables 790, industry known for 751 stocks.
4-quarter check: of 5674 grower slots, 870 had 8 known quarters (Screener shows 13, so only the last ~1.5 years), 14 dropped. Promoter flags in the top 40 lists: 4984 stock-days over 1210 rank days.
Not modelled here: GROWTH 10 results-day 5% fall exit, the Gemini promoter override (can't be replayed), circuit-day fills. "tax" = tax paid / starting capital.

## A GROWTH 10 checks

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GROWTH 10, no 4Q check, no promoter filter | 32.6 | 31.4 | 26.1 | 35.9 | 27.1 | 39.6 | -31.8 / -33.2 | -20.4 | 1.42 | 44.5 | 451 | 108.6 |  |
| + promoter filter only | 31.6 | 30.0 | 25.5 | 34.7 | 27.4 | 36.8 | -29.1 / -29.8 | -21.1 | 1.39 | 44.6 | 452 | 100.9 | no |
| + 4-quarter EPS check only | 32.6 | 31.4 | 26.1 | 36.0 | 27.1 | 39.7 | -31.8 / -33.2 | -20.4 | 1.42 | 44.5 | 451 | 108.6 | no |
| + both (live, without the Gemini override) | 31.6 | 30.0 | 25.5 | 34.7 | 27.4 | 36.8 | -29.1 / -29.8 | -21.1 | 1.39 | 44.6 | 452 | 100.9 | no |

## A MID 10 promoter

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 without promoter filter | 28.9 | 27.7 | 22.3 | 32.2 | 30.5 | 27.0 | -26.4 / -27.1 | -17.0 | 1.35 | 48.5 | 500 | 92.9 |  |

## B MID 10

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 live | 30.0 | 29.8 | 22.2 | 33.8 | 32.1 | 27.4 | -26.5 / -27.0 | -17.0 | 1.39 | 49.0 | 495 | 106.0 |  |
| + costs 0.6%/side | 25.7 | 25.6 | 18.2 | 29.4 | 27.9 | 23.1 | -28.2 / -28.8 | -20.3 | 1.23 | 45.8 | 495 | 75.2 | no |
| + costs by liquidity (0.35-0.8%/side) | 28.4 | 28.2 | 19.5 | 32.9 | 29.9 | 26.6 | -27.0 / -27.5 | -18.7 | 1.33 | 47.9 | 495 | 93.6 | no |
| quarterly rebalance (after tax) | 27.5 | 26.1 | 26.1 | 28.0 | 27.6 | 27.6 | -30.8 / -31.7 | -20.2 | 1.33 | 47.2 | 322 | 97.1 | no |
| tax hold: rank exit within 30 days of 12 months waits for LTCG | 30.1 | 29.8 | 22.2 | 34.0 | 32.3 | 27.4 | -26.4 / -27.0 | -17.0 | 1.39 | 49.1 | 494 | 105.8 | YES |
| tax hold: rank exit within 60 days of 12 months waits for LTCG | 30.3 | 30.0 | 22.2 | 34.4 | 32.5 | 27.7 | -25.8 / -25.9 | -17.0 | 1.40 | 49.2 | 492 | 106.5 | YES |
| volatility sizing (inverse vol, max 2x) | 29.1 | 28.9 | 23.2 | 31.9 | 32.2 | 25.3 | -26.2 / -26.3 | -14.0 | 1.40 | 49.0 | 495 | 100.2 | no |
| sector cap: max 3 of 10 (30%) | 29.4 | 29.3 | 21.7 | 33.1 | 31.9 | 26.1 | -26.3 / -26.6 | -15.5 | 1.37 | 48.9 | 503 | 103.5 | no |
| sector cap: max 2 of 10 (20%) | 26.0 | 25.8 | 18.7 | 29.6 | 27.2 | 24.7 | -26.6 / -26.9 | -18.9 | 1.25 | 48.1 | 514 | 76.3 | no |

## H MID 10

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| top 8, keep while top 12 | 28.1 | 27.8 | 20.4 | 31.9 | 31.6 | 23.9 | -28.1 / -28.2 | -17.6 | 1.26 | 47.1 | 465 | 97.8 |  |
| top 8, keep while top 16 | 28.8 | 27.2 | 21.7 | 32.5 | 30.7 | 26.6 | -26.3 / -26.3 | -17.5 | 1.30 | 47.9 | 407 | 96.4 | YES |
| top 8, keep while top 24 | 31.9 | 31.7 | 22.8 | 36.6 | 32.1 | 31.5 | -26.3 / -27.7 | -16.4 | 1.43 | 48.4 | 358 | 117.1 | YES |
| top 10, keep while top 15 | 28.0 | 27.9 | 20.3 | 31.8 | 30.8 | 24.5 | -26.6 / -27.9 | -16.9 | 1.30 | 47.6 | 554 | 88.2 | no |
| top 10, keep while top 20 | 30.0 | 29.8 | 22.2 | 33.8 | 32.1 | 27.4 | -26.5 / -27.0 | -17.0 | 1.39 | 49.0 | 495 | 106.0 | YES |
| top 10, keep while top 30 | 30.2 | 29.8 | 21.6 | 34.6 | 30.9 | 29.2 | -26.0 / -27.0 | -19.2 | 1.41 | 49.0 | 445 | 103.7 | YES |
| top 12, keep while top 18 | 28.5 | 28.2 | 18.9 | 33.3 | 29.6 | 27.0 | -26.3 / -27.1 | -17.3 | 1.35 | 48.0 | 652 | 94.8 | no |
| top 12, keep while top 24 | 29.5 | 28.8 | 19.3 | 34.8 | 30.9 | 27.8 | -26.7 / -27.6 | -18.8 | 1.40 | 48.9 | 580 | 103.6 | no |
| top 12, keep while top 36 | 29.9 | 29.8 | 20.5 | 34.7 | 30.8 | 28.7 | -25.9 / -27.1 | -16.6 | 1.44 | 49.2 | 525 | 101.0 | YES |

Holdout: best on 2018-22 = **top 8, keep while top 24** (32.1%) → 2023-now 31.5%. Live (top 10 / keep 20) 2023-now 27.4%, #5 of 9; grid median 2023-now 27.4%.

## B GROWTH 10

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GROWTH 10 live | 31.6 | 30.0 | 25.5 | 34.7 | 27.4 | 36.8 | -29.1 / -29.8 | -21.1 | 1.39 | 44.6 | 452 | 100.9 |  |
| + costs 0.6%/side | 27.6 | 26.1 | 21.5 | 30.8 | 23.6 | 32.7 | -31.9 / -32.5 | -24.5 | 1.24 | 42.8 | 452 | 74.7 | no |
| + costs by liquidity (0.35-0.8%/side) | 29.1 | 27.5 | 21.9 | 32.7 | 24.2 | 35.3 | -31.5 / -32.1 | -24.2 | 1.30 | 43.6 | 452 | 82.4 | no |
| quarterly rebalance (after tax) | 30.7 | 30.6 | 26.7 | 32.6 | 26.3 | 36.3 | -28.7 / -29.2 | -19.5 | 1.39 | 42.4 | 313 | 102.6 | no |
| tax hold: rank exit within 30 days of 12 months waits for LTCG | 31.6 | 30.0 | 25.6 | 34.7 | 27.4 | 36.8 | -29.1 / -29.8 | -21.1 | 1.39 | 44.6 | 452 | 100.8 | YES |
| tax hold: rank exit within 60 days of 12 months waits for LTCG | 31.8 | 30.0 | 25.6 | 34.9 | 27.4 | 37.2 | -29.1 / -29.8 | -21.1 | 1.39 | 44.6 | 451 | 100.8 | YES |
| volatility sizing (inverse vol, max 2x) | 31.3 | 29.7 | 26.2 | 34.0 | 28.2 | 35.1 | -27.5 / -28.7 | -19.9 | 1.41 | 44.7 | 452 | 98.6 | no |
| sector cap: max 3 of 10 (30%) | 31.1 | 29.5 | 26.4 | 33.5 | 28.0 | 34.9 | -28.2 / -28.4 | -20.4 | 1.38 | 44.2 | 456 | 101.5 | no |
| sector cap: max 2 of 10 (20%) | 31.7 | 31.7 | 25.3 | 34.9 | 28.0 | 36.4 | -27.4 / -28.1 | -22.4 | 1.40 | 44.7 | 464 | 106.2 | no |

## H GROWTH 10

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| top 8, keep while top 12 | 31.2 | 30.0 | 22.8 | 35.5 | 25.2 | 38.9 | -26.8 / -26.9 | -21.9 | 1.34 | 44.5 | 411 | 104.5 |  |
| top 8, keep while top 16 | 32.9 | 30.5 | 24.5 | 37.2 | 27.5 | 39.8 | -26.1 / -26.7 | -21.2 | 1.39 | 43.7 | 360 | 113.1 | YES |
| top 8, keep while top 24 | 34.0 | 31.2 | 26.2 | 38.0 | 28.5 | 40.9 | -27.6 / -28.2 | -20.6 | 1.42 | 42.3 | 332 | 121.1 | YES |
| top 10, keep while top 15 | 31.2 | 30.1 | 26.8 | 33.3 | 26.9 | 36.5 | -28.9 / -29.9 | -19.9 | 1.38 | 44.5 | 499 | 101.6 | no |
| top 10, keep while top 20 | 31.6 | 30.0 | 25.5 | 34.7 | 27.4 | 36.8 | -29.1 / -29.8 | -21.1 | 1.39 | 44.6 | 452 | 100.9 | no |
| top 10, keep while top 30 | 31.5 | 29.6 | 25.0 | 34.8 | 28.4 | 35.1 | -27.7 / -27.8 | -21.5 | 1.39 | 42.7 | 405 | 102.2 | no |
| top 12, keep while top 18 | 31.5 | 31.4 | 26.6 | 33.8 | 28.0 | 35.8 | -27.4 / -28.1 | -19.2 | 1.41 | 44.9 | 593 | 105.5 | no |
| top 12, keep while top 24 | 31.6 | 30.1 | 28.3 | 33.2 | 29.7 | 33.8 | -27.9 / -30.1 | -19.8 | 1.42 | 44.0 | 541 | 105.8 | no |
| top 12, keep while top 36 | 31.7 | 29.5 | 25.2 | 35.0 | 29.3 | 34.7 | -27.4 / -29.8 | -20.5 | 1.43 | 42.5 | 488 | 105.5 | no |

Holdout: best on 2018-22 = **top 12, keep while top 24** (29.7%) → 2023-now 33.8%. Live (top 10 / keep 20) 2023-now 36.8%, #4 of 9; grid median 2023-now 36.5%.

## C MID 10

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| monthly, keep while top 20 (live) | 30.0 | 29.8 | 22.2 | 33.8 | 32.1 | 27.4 | -26.5 / -27.0 | -17.0 | 1.39 | 49.0 | 495 | 106.0 |  |
| weekly swap (keep while top 10) | 19.5 | 19.5 | 6.4 | 26.4 | 19.2 | 19.5 | -42.6 / -42.6 | -19.5 | 0.94 | 41.7 | 1399 | 42.6 | no |
| weekly check, keep while top 20 | 27.0 | 27.0 | 17.3 | 31.8 | 28.5 | 25.0 | -27.4 / -27.4 | -12.7 | 1.25 | 46.0 | 785 | 78.2 | no |

## C MID 30

| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| monthly, keep while top 45 | 22.8 | 22.7 | 16.5 | 25.9 | 22.1 | 23.4 | -24.0 / -25.0 | -15.2 | 1.25 | 44.4 | 1437 | 59.1 |  |
| monthly, keep while top 60 | 22.6 | 22.5 | 15.3 | 26.2 | 21.7 | 23.5 | -24.8 / -25.9 | -15.2 | 1.25 | 44.6 | 1351 | 56.0 | no |
| weekly swap (keep while top 30) | 16.6 | 16.6 | 10.8 | 19.5 | 15.3 | 18.0 | -27.0 / -27.0 | -17.2 | 0.93 | 41.2 | 3395 | 31.1 | no |
| weekly check, keep while top 45 | 19.6 | 19.6 | 12.5 | 23.2 | 17.6 | 22.0 | -26.7 / -26.7 | -15.4 | 1.08 | 42.9 | 2391 | 42.8 | no |

