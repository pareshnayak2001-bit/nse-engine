# Crash engine backtest (free data, NIFTY 50, Oct 2007 to Dec 2026)

10%+ NIFTY falls in this period: 17 (9 in the first half, 8 in the second). On an average day the chance of a 10% fall within 3 months is 17%. Halves: 2007-2016 and 2017-2026.

**Verdict (5 Dec 2026):** no free input predicts a 10% fall in advance reliably. Every score mostly lights up once a fall is already about 8-11% under way. The current sheet score is worse than a coin toss since 2017 (AUC 0.36) and its BUY/SELL flips ~30 times a year with 83% false alarms. The NEW 5-input stress score ranks 1-month risk well in both halves (AUC 0.77 / 0.73) and changes level ~1.5 times a year, so it is kept as an info gauge. On MID 10 it helps only at one threshold (65/55: +1.2 pts/yr) and not at its neighbours (60/50: -0.5, 70/55: -0.1, 75/60: -0.1), so MID 10 is unchanged. The only input that came BEFORE falls is breadth divergence (NIFTY near its high while under half of stocks are above their 200-DMA): 4 of 10 falls since 2014, ~3 months ahead, but 70-80% false-alarm spells; shown as an early-warning flag.

Data: Yahoo (NIFTY 50 from 2007 with Sensex before, India VIX, INR, DXY, gold, silver, Brent, US 10y, US VIX, S&P 500, HYG, EEM) and NSE bhavcopy breadth (2013+). FRED and niftyindices P/E were blocked from GitHub, and no free FII history exists, so P/E, India bond yield and FII flows are not tested (the rebuilt sheet score uses P/E 22, FII 0 and India 10y 6.8 as neutral values).

## How well each score ranks risky days (AUC: 0.5 = coin toss, 1.0 = perfect)

| Score | 3-month fall, 1st half | 3-month fall, 2nd half | 1-month fall, 1st half | 1-month fall, 2nd half |
|---|---|---|---|---|
| NEW score | 0.70 | 0.54 | 0.77 | 0.73 |
| NEW score + breadth | 0.70 | 0.63 | 0.77 | 0.78 |
| Current sheet score (rebuilt) | 0.65 | 0.36 | 0.68 | 0.49 |

## Calibration: chance of a 10% fall in the next 3 months by NEW score level

| Level | Score | Days % | 1st half % | 2nd half % | All % |
|---|---|---|---|---|---|
| LOW | 0-49 | 55 | 15 | 9 | 12 |
| NORMAL | 50-64 | 24 | 28 | 8 | 19 |
| ELEVATED | 65-79 | 11 | 13 | 14 | 13 |
| HIGH | 80-100 | 11 | 55 | 8 | 41 |

## Warnings: hit rate, false alarms, lead time, flips

| Warning | Falls warned | Median lead (days before -10%) | Fall already at warning % | Warning days followed by 10% fall % | Other days % | Spells | False-alarm spells % | Time in warning % | Flips/yr | NIFTY, half to cash: CAGR % / max fall % |
|---|---|---|---|---|---|---|---|---|---|---|
| NEW score HIGH (on >= 75 for 3 days, off < 60 for 3 days) | 1/17 | 0 | -11.1 | 31.9 | 13.3 | 11 | 82.0 | 17.8 | 1.2 | 9.0 / -41.0 |
| NEW score ELEVATED+ (on >= 65, off < 55) | 6/17 | 6 | -8.5 | 24.8 | 13.4 | 14 | 86.0 | 28.1 | 1.5 | 9.2 / -39.9 |
| NEW + breadth HIGH (on >= 75, off < 60) | 1/17 | 0 | -11.1 | 30.9 | 13.4 | 10 | 80.0 | 18.4 | 1.1 | 9.2 / -41.0 |
| Current sheet: ELEVATED or worse (score >= 5.5) | 3/17 | 5 | -8.7 | 6.3 | 17.1 | 42 | 93.0 | 5.8 | 4.5 | 8.7 / -59.9 |
| Current sheet BUY/SELL: SELL in last 5 days | 17/17 | 66 | -3.3 | 19.6 | 14.0 | 285 | 83.0 | 47.0 | 30.6 | 9.4 / -39.0 |
| NIFTY below 200-day average | 11/17 | 4 | -8.5 | 23.0 | 14.0 | 75 | 91.0 | 29.4 | 8.0 | 9.0 / -44.0 |
| Early warning: NIFTY within 5% of 52w high and breadth < 50% (3 days) | 4/17 | 66 | -4.1 | 38.0 | 7.7 | 11 | 82.0 | 6.4 | 1.7 | 8.8 / -59.9 |
| Stay invested | | | | | | | | | | 9.1 / -59.9 |

## MID 10 (backtest NAV, already has its breadth->gold rule): extra switch of half the stocks to gold on warning

| Extra rule | CAGR % / max fall % / 2015-20 % / 2021-26 % |
|---|---|
| none (MID 10 today) | 27.0 / -26.4 / 20.8 / 33.4 |
| NEW score HIGH (on >= 75 for 3 days, off < 60 for 3 days) | 26.9 / -24.9 / 21.3 / 32.8 |
| NEW score ELEVATED+ (on >= 65, off < 55) | 28.2 / -24.9 / 21.7 / 35.0 |
| NEW + breadth HIGH (on >= 75, off < 60) | 26.6 / -24.9 / 21.3 / 32.1 |
| Current sheet: ELEVATED or worse (score >= 5.5) | 25.8 / -27.8 / 19.8 / 32.0 |

## Each input on its own (AUC)

| input                | start      |   auc63_2008_16 |   auc63_2017_26 |   auc21_2008_16 |   auc21_2017_26 |   top20pct_hit63 |   base63 |
|:---------------------|:-----------|----------------:|----------------:|----------------:|----------------:|-----------------:|---------:|
| off_52w_high         | 2006-01-05 |           0.707 |           0.393 |           0.745 |           0.572 |             35.9 |     16.6 |
| current_sheet_score  | 2005-01-03 |           0.707 |           0.363 |           0.738 |           0.506 |             23.8 |     16.6 |
| sp500_below_200dma   | 2005-10-19 |           0.702 |           0.485 |           0.763 |           0.613 |             33.6 |     16.6 |
| us_vix               | 2005-01-03 |           0.701 |           0.462 |           0.785 |           0.658 |             29.8 |     16.6 |
| realised_vol_20d     | 2005-02-02 |           0.7   |           0.512 |           0.75  |           0.722 |             44.4 |     16.6 |
| em_below_200dma      | 2005-10-19 |           0.665 |           0.548 |           0.721 |           0.601 |             31.9 |     16.6 |
| ma50_under_200       | 2005-10-19 |           0.665 |           0.527 |           0.672 |           0.556 |             29.5 |     16.6 |
| below_200dma         | 2005-10-19 |           0.657 |           0.536 |           0.701 |           0.7   |             28.7 |     16.6 |
| rupee_weak_3m        | 2005-04-05 |           0.583 |           0.597 |           0.724 |           0.689 |             24.8 |     16.6 |
| breadth_divergence   | 2013-10-21 |           0.581 |           0.823 |         nan     |           0.796 |             34.9 |     16.6 |
| junk_bonds_1m_fall   | 2007-05-14 |           0.559 |           0.522 |           0.52  |           0.692 |             22.9 |     16.6 |
| sheet_sell_signal    | 2007-05-25 |           0.551 |           0.477 |           0.601 |           0.563 |             19.6 |     16.6 |
| india_vix_low_calm   | 2008-03-03 |           0.542 |           0.547 |           0.573 |           0.392 |             15   |     16.6 |
| distribution_days_25 | 2007-04-26 |           0.539 |           0.513 |           0.668 |           0.477 |             18.5 |     16.6 |
| brent_level          | 2007-07-30 |           0.532 |           0.447 |           0.457 |           0.283 |             25.3 |     16.6 |
| sp500_1m_fall        | 2005-02-03 |           0.528 |           0.523 |           0.577 |           0.685 |             21.2 |     16.6 |
| gold_up_3m           | 2005-04-05 |           0.527 |           0.59  |           0.434 |           0.694 |             20.6 |     16.6 |
| new_lows_pct         | 2013-10-21 |           0.511 |           0.63  |         nan     |           0.822 |             13.4 |     16.6 |
| ret_1m_fall          | 2005-02-03 |           0.509 |           0.531 |           0.578 |           0.7   |             19.7 |     16.6 |
| rupee_vs_50dma       | 2005-03-15 |           0.504 |           0.604 |           0.576 |           0.733 |             19.5 |     16.6 |
| breadth200_weak      | 2013-10-21 |           0.492 |           0.666 |         nan     |           0.719 |             10.3 |     16.6 |
| us_vix_jump          | 2005-02-15 |           0.476 |           0.54  |           0.521 |           0.801 |             17.8 |     16.6 |
| dollar_up_3m         | 2005-04-05 |           0.474 |           0.56  |           0.582 |           0.507 |             17.4 |     16.6 |
| us10y_level          | 2005-01-03 |           0.464 |           0.409 |           0.419 |           0.256 |              4.1 |     16.6 |
| us10y_up_3m          | 2005-04-05 |           0.461 |           0.499 |           0.437 |           0.244 |             14.4 |     16.6 |
| stretch_50dma        | 2005-03-15 |           0.459 |           0.455 |           0.393 |           0.262 |             11.5 |     16.6 |
| india_vix            | 2008-03-03 |           0.458 |           0.453 |           0.427 |           0.608 |              7   |     16.6 |
| brent_vs_50dma       | 2007-10-09 |           0.446 |           0.48  |           0.401 |           0.329 |              8.8 |     16.6 |
| brent_up_3m          | 2007-10-29 |           0.436 |           0.486 |           0.415 |           0.341 |              7.9 |     16.6 |
| gold_silver_ratio    | 2005-01-03 |           0.391 |           0.525 |           0.478 |           0.712 |             12.1 |     16.6 |
| mcclellan_weak       | 2013-01-02 |           0.389 |           0.435 |         nan     |           0.674 |              7   |     16.6 |
| india_vix_jump       | 2008-04-17 |           0.377 |           0.54  |           0.348 |           0.778 |              8.6 |     16.6 |
| ret_6m_hot           | 2005-07-04 |           0.363 |           0.461 |           0.334 |           0.453 |             18.8 |     16.6 |
| ret_12m_hot          | 2006-01-06 |           0.337 |           0.56  |           0.276 |           0.419 |              7.5 |     16.6 |
| breadth50_weak       | 2013-10-21 |           0.27  |           0.558 |         nan     |           0.658 |              4.1 |     16.6 |