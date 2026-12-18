# Fast growers + uptrend vs live MID 10 (2018-01-01 to 2026-12-18; two half-portfolios, 25% band, SuperTrend exit, two-step gold; after tax)
Exit timing audit: results price window starts on the first session after the report date; new fundamental/results exits execute at the next close. Existing SuperTrend/trailing fills retain the simulator convention.

NIFTY 500 index: 11.0%/yr, worst fall -38.3%. Growth data for 816 of 1148 stocks; on a typical day 60% of the mid+small uptrend list had growth data. Sales growth used: True. Run took 686s.

| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | avg losing trade | worst single trade | trades | avg stocks held at signal | exits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 live · no extra exit | 28.9 | 27.7 | 22.3 | 32.2 | -26.3 / -26.9 | -17.1 | 1.35 | 48.5 | -9.2 |  | 500 | 10.0 | 65 |
| MID 10 live · sell on a 7%+ fall within 3 days of results | 28.6 | 27.5 | 22.0 | 31.9 | -26.3 / -26.9 | -17.1 | 1.35 | 48.4 | -9.1 |  | 504 | 10.0 | 82 |
| MID 10 live · EPS falls OR 7% results fall | 26.7 | 25.6 | 18.2 | 31.0 | -26.4 / -26.8 | -16.4 | 1.29 | 48.5 | -8.8 |  | 532 | 10.0 | 130 |
| MID 10 live · SuperTrend + 15% trailing stop | 25.2 | 24.3 | 21.2 | 27.2 | -25.8 / -27.2 | -18.1 | 1.29 | 45.0 | -8.8 |  | 584 | 10.0 | 252 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · no extra exit | 33.1 | 32.5 | 25.2 | 37.1 | -29.0 / -29.6 | -20.8 | 1.44 | 44.1 | -10.0 |  | 447 | 10.0 | 72 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · sell when EPS growth drops below +20% | 32.3 | 31.9 | 25.4 | 35.9 | -29.2 / -30.3 | -20.0 | 1.42 | 45.0 | -9.9 |  | 456 | 10.0 | 91 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · sell when EPS growth turns negative | 33.0 | 32.3 | 25.8 | 36.7 | -29.0 / -29.6 | -20.0 | 1.44 | 45.0 | -10.0 |  | 450 | 10.0 | 84 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · sell when TTM EPS falls vs last quarter | 32.5 | 32.2 | 23.3 | 37.3 | -28.3 / -29.2 | -20.0 | 1.43 | 46.2 | -9.7 |  | 469 | 10.0 | 120 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · sell on a 7%+ fall within 3 days of results | 33.3 | 33.0 | 24.9 | 37.7 | -27.5 / -28.9 | -20.8 | 1.46 | 43.8 | -9.9 |  | 454 | 10.0 | 95 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · sell on a 5%+ fall within 3 days of results | 33.4 | 33.1 | 24.8 | 37.9 | -27.2 / -29.3 | -20.2 | 1.47 | 44.4 | -9.7 |  | 464 | 10.0 | 117 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · EPS growth < +20% OR 7% results fall | 32.3 | 32.3 | 25.1 | 36.1 | -27.9 / -29.5 | -20.0 | 1.43 | 44.6 | -9.9 |  | 463 | 10.0 | 111 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · EPS falls OR 7% results fall | 32.6 | 32.5 | 23.0 | 37.6 | -27.2 / -28.4 | -20.0 | 1.45 | 45.7 | -9.7 |  | 477 | 10.0 | 141 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · SuperTrend + 10% trailing stop | 23.8 | 23.1 | 20.3 | 25.6 | -23.9 / -24.3 | -16.1 | 1.31 | 39.8 | -7.8 |  | 697 | 10.0 | 523 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · SuperTrend + 12% trailing stop | 26.3 | 25.3 | 21.7 | 28.6 | -24.5 / -25.8 | -18.1 | 1.36 | 41.5 | -8.4 |  | 622 | 10.0 | 410 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · SuperTrend + 15% trailing stop | 29.1 | 28.6 | 22.8 | 32.4 | -27.1 / -27.3 | -19.6 | 1.41 | 43.9 | -9.2 |  | 552 | 10.0 | 298 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · SuperTrend + 20% trailing stop | 31.6 | 31.2 | 25.6 | 34.7 | -30.6 / -31.1 | -21.7 | 1.44 | 43.2 | -9.7 |  | 483 | 10.0 | 170 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · 15% trailing stop INSTEAD of SuperTrend | 28.9 | 28.4 | 23.3 | 31.8 | -26.4 / -26.7 | -20.4 | 1.40 | 43.8 | -9.6 |  | 536 | 10.0 | 268 |
| GROWTH 10 (top 50, EPS +50%, sales +30%) · 20% trailing stop INSTEAD of SuperTrend | 31.7 | 31.2 | 26.3 | 34.4 | -29.5 / -30.4 | -22.2 | 1.44 | 43.4 | -10.1 |  | 466 | 10.0 | 134 |
| Growth top 50 (EPS +30%, sales +20%) · no extra exit | 31.0 | 30.2 | 22.3 | 35.5 | -29.1 / -29.8 | -19.2 | 1.36 | 44.0 | -9.7 |  | 452 | 10.0 | 79 |
| Growth top 50 (EPS +30%, sales +20%) · sell when EPS growth drops below +20% | 30.7 | 29.9 | 22.7 | 34.8 | -28.9 / -30.0 | -17.9 | 1.36 | 44.8 | -9.6 |  | 460 | 10.0 | 97 |
| Growth top 50 (EPS +30%, sales +20%) · sell when EPS growth turns negative | 31.0 | 30.3 | 23.0 | 35.1 | -29.5 / -30.7 | -18.4 | 1.37 | 44.4 | -9.6 |  | 454 | 10.0 | 88 |
| Growth top 50 (EPS +30%, sales +20%) · sell when TTM EPS falls vs last quarter | 29.7 | 29.4 | 21.0 | 34.2 | -28.2 / -29.1 | -17.7 | 1.34 | 45.8 | -9.5 |  | 477 | 10.0 | 133 |
| Growth top 50 (EPS +30%, sales +20%) · sell on a 7%+ fall within 3 days of results | 31.3 | 30.6 | 22.0 | 36.2 | -28.3 / -28.8 | -19.2 | 1.39 | 44.1 | -9.7 |  | 456 | 10.0 | 96 |
| Growth top 50 (EPS +30%, sales +20%) · sell on a 5%+ fall within 3 days of results | 31.1 | 30.5 | 21.9 | 35.9 | -28.0 / -28.1 | -18.0 | 1.39 | 44.5 | -9.5 |  | 466 | 10.0 | 120 |
| Growth top 50 (EPS +30%, sales +20%) · EPS growth < +20% OR 7% results fall | 31.1 | 30.4 | 22.5 | 35.6 | -27.7 / -28.1 | -17.9 | 1.38 | 44.9 | -9.6 |  | 464 | 10.0 | 114 |
| Growth top 50 (EPS +30%, sales +20%) · EPS falls OR 7% results fall | 29.8 | 29.4 | 20.8 | 34.5 | -27.9 / -28.7 | -17.7 | 1.35 | 45.6 | -9.5 |  | 482 | 10.0 | 149 |
| Growth top 50 (EPS +30%, sales +20%) · SuperTrend + 10% trailing stop | 22.2 | 19.1 | 17.7 | 24.5 | -23.8 / -26.3 | -15.5 | 1.25 | 40.5 | -7.7 |  | 707 | 10.0 | 526 |
| Growth top 50 (EPS +30%, sales +20%) · SuperTrend + 12% trailing stop | 23.8 | 22.0 | 20.9 | 25.2 | -28.8 / -30.8 | -18.2 | 1.25 | 40.7 | -8.2 |  | 635 | 10.0 | 417 |
| Growth top 50 (EPS +30%, sales +20%) · SuperTrend + 15% trailing stop | 26.8 | 25.6 | 22.2 | 29.1 | -27.4 / -28.3 | -17.3 | 1.32 | 43.2 | -9.0 |  | 563 | 10.0 | 304 |
| Growth top 50 (EPS +30%, sales +20%) · SuperTrend + 20% trailing stop | 28.3 | 28.3 | 23.0 | 31.0 | -31.3 / -33.7 | -18.8 | 1.31 | 42.1 | -9.3 |  | 488 | 10.0 | 180 |
| Growth top 50 (EPS +30%, sales +20%) · 15% trailing stop INSTEAD of SuperTrend | 27.2 | 26.0 | 23.1 | 29.2 | -27.1 / -27.7 | -18.1 | 1.32 | 43.4 | -9.5 |  | 537 | 10.0 | 264 |
| Growth top 50 (EPS +30%, sales +20%) · 20% trailing stop INSTEAD of SuperTrend | 28.8 | 28.7 | 23.4 | 31.5 | -30.5 / -32.5 | -20.4 | 1.33 | 42.6 | -9.9 |  | 464 | 10.0 | 136 |

## How many of the top momentum stocks have a strong business (EPS +30%, sales +20% over a year), month-ends

Top 50 mid+small: on average 9.3 strong growers (min 1, max 22). Top 100: on average 15.4 (min 1, max 37). Latest (2026-12-18): 18 in top 50, 29 in top 100.

## Ups and falls after the month-end pick (top 100 mid+small, each stock, before costs)

| Group | horizon | stock-months | avg return | median return | % that rose | avg biggest fall from peak | avg lowest point vs buy | % fell 20%+ from buy |
|---|---|---|---|---|---|---|---|---|
| Strong growers | 3m | 1565 | 6.8% | 4.2% | 57.1% | -19.5% | -12.2% | 21.3% |
| Strong growers | 6m | 1485 | 14.0% | 6.3% | 58.9% | -26.6% | -16.5% | 34.7% |
| Others (growth data known) | 3m | 4014 | 7.7% | 4.3% | 58.4% | -17.5% | -10.8% | 16.5% |
| Others (growth data known) | 6m | 3884 | 16.6% | 9.6% | 61.9% | -23.9% | -14.5% | 28.7% |
