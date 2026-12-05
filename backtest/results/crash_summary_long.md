# Crash engine backtest (free data, Sensex/NIFTY 50, Jul 1998 to Dec 2026)

10%+ NIFTY falls in this period: 28 (16 in the first half, 12 in the second). On an average day the chance of a 10% fall within 3 months is 21%. Halves: 1998-2011 and 2012-2026.



Data (30-year run): Sensex from Jul 1997, NIFTY 50 from Sep 2007, US VIX and S&P 500 from 1990, emerging markets = Vanguard VEIEX before EEM (2003), rupee from Dec 2003 only (FRED unreachable), India VIX from 2008, NSE bhavcopy breadth from 1996 (built here; matches the 2013+ series at 0.99 correlation). The rebuilt sheet score needs India VIX, so it only means something from 2008. P/E, India bond yield and FII flows are not tested. Data: Yahoo (NIFTY 50 from 2007 with Sensex before, India VIX, INR, DXY, gold, silver, Brent, US 10y, US VIX, S&P 500, HYG, EEM) and NSE bhavcopy breadth (2013+). FRED and niftyindices P/E were blocked from GitHub, and no free FII history exists, so P/E, India bond yield and FII flows are not tested (the rebuilt sheet score uses P/E 22, FII 0 and India 10y 6.8 as neutral values).

## How well each score ranks risky days (AUC: 0.5 = coin toss, 1.0 = perfect)

| Score | 3-month fall, 1st half | 3-month fall, 2nd half | 1-month fall, 1st half | 1-month fall, 2nd half |
|---|---|---|---|---|
| NEW score | 0.60 | 0.58 | 0.66 | 0.72 |
| NEW score + breadth | 0.60 | 0.65 | 0.66 | 0.78 |
| Current sheet score (rebuilt) | 0.65 | 0.44 | 0.65 | 0.50 |

## Calibration: chance of a 10% fall in the next 3 months by NEW score level

| Level | Score | Days % | 1st half % | 2nd half % | All % |
|---|---|---|---|---|---|
| LOW | 0-49 | 68 | 31 | 9 | 19 |
| NORMAL | 50-64 | 18 | 39 | 12 | 23 |
| ELEVATED | 65-79 | 9 | 40 | 10 | 25 |
| HIGH | 80-100 | 6 | 44 | 7 | 35 |

## Warnings: hit rate, false alarms, lead time, flips

| Warning | Falls warned | Median lead (days before -10%) | Fall already at warning % | Warning days followed by 10% fall % | Other days % | Spells | False-alarm spells % | Time in warning % | Flips/yr | NIFTY, half to cash: CAGR % / max fall % |
|---|---|---|---|---|---|---|---|---|---|---|
| NEW score HIGH (on >= 75 for 3 days, off < 60 for 3 days) | 0/28 | nan | nan | 29.9 | 19.9 | 14 | 71.0 | 12.5 | 1.0 | 11.7 / -56.4 |
| NEW score ELEVATED+ (on >= 65, off < 55) | 2/28 | 6 | -7.0 | 27.0 | 19.8 | 22 | 73.0 | 18.5 | 1.6 | 12.0 / -54.5 |
| NEW + breadth HIGH (on >= 75, off < 60) | 0/28 | nan | nan | 29.9 | 19.9 | 14 | 71.0 | 12.5 | 1.0 | 11.7 / -56.4 |
| Current sheet: ELEVATED or worse (score >= 5.5) | 3/28 | 5 | -8.7 | 6.3 | 17.8 | 42 | 93.0 | 4.8 | 3.7 | 12.4 / -59.9 |
| Current sheet BUY/SELL: SELL in last 5 days | 18/28 | 66 | -3.5 | 19.5 | 13.7 | 289 | 83.0 | 47.1 | 30.5 | 12.9 / -56.2 |
| NIFTY below 200-day average | 13/28 | 7 | -8.5 | 27.6 | 18.5 | 100 | 81.0 | 31.1 | 7.2 | 12.6 / -44.0 |
| Early warning: NIFTY within 5% of 52w high and breadth < 50% (3 days) | 6/28 | 66 | -4.1 | 38.0 | 20.6 | 17 | 76.0 | 4.2 | 1.2 | 12.7 / -59.9 |
| Stay invested | | | | | | | | | | 12.7 / -59.9 |

## MID 10 (backtest NAV, already has its breadth->gold rule): extra switch of half the stocks to gold on warning

| Extra rule | CAGR % / max fall % / 2015-20 % / 2021-26 % |
|---|---|
| none (MID 10 today) | 27.0 / -26.4 / 20.8 / 33.4 |
| NEW score HIGH (on >= 75 for 3 days, off < 60 for 3 days) | 25.5 / -25.1 / 19.5 / 31.9 |
| NEW score ELEVATED+ (on >= 65, off < 55) | 28.3 / -24.9 / 23.1 / 33.8 |
| NEW + breadth HIGH (on >= 75, off < 60) | 25.5 / -25.1 / 19.5 / 31.8 |
| Current sheet: ELEVATED or worse (score >= 5.5) | 25.8 / -27.8 / 19.8 / 32.0 |

## Each input on its own (AUC)

| input                | start      |   auc63_2008_16 |   auc63_2017_26 |   auc21_2008_16 |   auc21_2017_26 |   top20pct_hit63 |   base63 |
|:---------------------|:-----------|----------------:|----------------:|----------------:|----------------:|-----------------:|---------:|
| current_sheet_score  | 2003-12-01 |           0.736 |           0.438 |           0.715 |           0.512 |             27   |     21.4 |
| sp500_below_200dma   | 1998-04-28 |           0.646 |           0.498 |           0.679 |           0.584 |             38.4 |     21.4 |
| breadth200_weak      | 1997-07-01 |           0.628 |           0.644 |           0.647 |           0.706 |             35.5 |     21.4 |
| off_52w_high         | 1998-07-14 |           0.617 |           0.456 |           0.658 |           0.553 |             45.7 |     21.4 |
| brent_level          | 2007-07-30 |           0.616 |           0.41  |           0.42  |           0.329 |             25.3 |     21.4 |
| distribution_days_25 | 2007-04-26 |           0.615 |           0.445 |           0.656 |           0.483 |             18.5 |     21.4 |
| new_lows_pct         | 1997-07-01 |           0.614 |           0.614 |           0.637 |           0.801 |             29.2 |     21.4 |
| em_below_200dma      | 1998-04-28 |           0.6   |           0.599 |           0.649 |           0.636 |             29.5 |     21.4 |
| sp500_1m_fall        | 1997-07-30 |           0.596 |           0.491 |           0.636 |           0.621 |             30.3 |     21.4 |
| india_vix_low_calm   | 2008-03-03 |           0.592 |           0.533 |           0.605 |           0.415 |             15   |     21.4 |
| realised_vol_20d     | 1997-07-29 |           0.587 |           0.499 |           0.634 |           0.701 |             40.5 |     21.4 |
| rupee_weak_3m        | 2004-03-04 |           0.585 |           0.577 |           0.714 |           0.687 |             22.8 |     21.4 |
| gold_up_3m           | 2000-11-30 |           0.572 |           0.501 |           0.45  |           0.594 |             26.1 |     21.4 |
| below_200dma         | 1998-04-28 |           0.569 |           0.576 |           0.613 |           0.692 |             28.3 |     21.4 |
| junk_bonds_1m_fall   | 2007-05-14 |           0.556 |           0.566 |           0.544 |           0.655 |             22.9 |     21.4 |
| ma50_under_200       | 1998-04-28 |           0.551 |           0.602 |           0.577 |           0.592 |             28.5 |     21.4 |
| us_vix_jump          | 1997-08-11 |           0.548 |           0.491 |           0.611 |           0.695 |             23.3 |     21.4 |
| rupee_vs_50dma       | 2004-02-12 |           0.547 |           0.567 |           0.601 |           0.724 |             19.5 |     21.4 |
| sheet_sell_signal    | 2007-05-25 |           0.544 |           0.47  |           0.555 |           0.574 |             19.5 |     21.4 |
| breadth_divergence   | 1999-05-13 |           0.541 |           0.826 |           0.474 |           0.826 |             28.1 |     21.4 |
| us_vix               | 1997-07-01 |           0.533 |           0.469 |           0.59  |           0.598 |             25   |     21.4 |
| ret_1m_fall          | 1997-07-30 |           0.528 |           0.492 |           0.557 |           0.624 |             24.5 |     21.4 |
| us10y_up_3m          | 2000-04-03 |           0.503 |           0.549 |           0.509 |           0.346 |             19.9 |     21.4 |
| dollar_up_3m         | 2000-04-03 |           0.47  |           0.56  |           0.571 |           0.491 |             15.3 |     21.4 |
| brent_vs_50dma       | 2007-10-09 |           0.453 |           0.451 |           0.369 |           0.341 |              8.8 |     21.4 |
| us10y_level          | 2000-01-03 |           0.449 |           0.467 |           0.44  |           0.347 |              0.5 |     21.4 |
| stretch_50dma        | 1997-09-11 |           0.448 |           0.493 |           0.413 |           0.318 |             19.1 |     21.4 |
| brent_up_3m          | 2007-10-29 |           0.446 |           0.446 |           0.364 |           0.364 |              7.9 |     21.4 |
| ret_6m_hot           | 1998-01-05 |           0.435 |           0.417 |           0.404 |           0.404 |             27.2 |     21.4 |
| ret_12m_hot          | 1998-07-15 |           0.431 |           0.531 |           0.427 |           0.459 |             29   |     21.4 |
| india_vix            | 2008-03-03 |           0.408 |           0.467 |           0.395 |           0.584 |              7   |     21.4 |
| gold_silver_ratio    | 2000-08-30 |           0.378 |           0.549 |           0.431 |           0.677 |             13.1 |     21.4 |
| india_vix_jump       | 2008-04-17 |           0.36  |           0.487 |           0.308 |           0.708 |              8.6 |     21.4 |
| breadth50_weak       | 2013-10-21 |         nan     |           0.497 |         nan     |           0.597 |              4.1 |     21.4 |
| mcclellan_weak       | 2013-10-21 |         nan     |           0.416 |         nan     |           0.661 |              8.5 |     21.4 |