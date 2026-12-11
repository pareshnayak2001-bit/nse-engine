# Quality breakout check (2013-01-01 data, events 2018-01-01 to 2025-07-24)

Event study, research only. Returns from the close the day AFTER the breakout, before tax and costs; "vs N500" = stock return minus NIFTY 500 over the same days.
Prices: NSE bhavcopies (delisted included). EPS/P/E history found for 458 of 1465 stocks. Base = prior L-day high, base no deeper than 40%, close above 200-day average, >= Rs 3 Cr/day.

## All variants
| group | n | 3m vs N500 | 6m vs N500 | 6m median vs N500 | 6m beat % | 12m vs N500 | 12m beat % | failed % | best gain in 6m (median) |
|---|---|---|---|---|---|---|---|---|---|
| All breakouts · 60-day base, 1.5x volume | 7996 | 1.9 | 4.2 | -1.9 | 47 | 10.1 | 48 | 33.0 | 19.8 |
|   with EPS data · 60-day base, 1.5x volume | 2644 | 2.9 | 5.3 | -1.1 | 48 | 12.3 | 49 | 31.0 | 20.9 |
|   EPS +20% · 60-day base, 1.5x volume | 1045 | 3.5 | 6.6 | -0.4 | 49 | 14.3 | 49 | 30.0 | 21.8 |
|   ⭐ Skipper-type (EPS +20%, 2 yrs rising, P/E de-rated or PEG<=1) · 60-day base, 1.5x volume | 392 | 3.8 | 9.5 | 1.3 | 51 | 17.6 | 51 | 30.0 | 23.4 |
|   EPS +20% but not cheap · 60-day base, 1.5x volume | 653 | 3.3 | 4.8 | -1.6 | 48 | 12.2 | 48 | 30.0 | 20.8 |
| All breakouts · 60-day base, 2.0x volume | 7370 | 2.0 | 4.2 | -2.0 | 47 | 10.4 | 48 | 33.0 | 20.0 |
|   with EPS data · 60-day base, 2.0x volume | 2428 | 3.0 | 5.5 | -0.6 | 49 | 13.2 | 50 | 31.0 | 21.6 |
|   EPS +20% · 60-day base, 2.0x volume | 968 | 3.5 | 6.7 | 0.3 | 51 | 15.1 | 49 | 30.0 | 22.5 |
|   ⭐ Skipper-type (EPS +20%, 2 yrs rising, P/E de-rated or PEG<=1) · 60-day base, 2.0x volume | 367 | 4.4 | 10.1 | 1.8 | 52 | 18.9 | 51 | 29.0 | 24.2 |
|   EPS +20% but not cheap · 60-day base, 2.0x volume | 601 | 2.9 | 4.6 | -0.5 | 50 | 12.7 | 47 | 30.0 | 20.7 |
| All breakouts · 120-day base, 1.5x volume | 5002 | 2.3 | 4.5 | -1.2 | 48 | 9.4 | 48 | 30.0 | 19.7 |
|   with EPS data · 120-day base, 1.5x volume | 1680 | 2.6 | 4.6 | -0.9 | 49 | 9.9 | 49 | 28.0 | 19.8 |
|   EPS +20% · 120-day base, 1.5x volume | 677 | 3.6 | 5.6 | -1.1 | 49 | 10.8 | 47 | 28.0 | 20.8 |
|   ⭐ Skipper-type (EPS +20%, 2 yrs rising, P/E de-rated or PEG<=1) · 120-day base, 1.5x volume | 256 | 4.5 | 7.4 | -1.7 | 48 | 9.0 | 47 | 23.0 | 23.6 |
|   EPS +20% but not cheap · 120-day base, 1.5x volume | 421 | 3.1 | 4.4 | -0.5 | 50 | 11.9 | 47 | 30.0 | 19.4 |
| All breakouts · 120-day base, 2.0x volume | 4641 | 2.4 | 4.6 | -1.1 | 49 | 9.6 | 48 | 30.0 | 20.0 |
|   with EPS data · 120-day base, 2.0x volume | 1538 | 2.8 | 4.7 | 0.1 | 50 | 10.2 | 49 | 28.0 | 20.4 |
|   EPS +20% · 120-day base, 2.0x volume | 623 | 4.0 | 5.5 | 0.2 | 50 | 10.7 | 48 | 26.0 | 21.8 |
|   ⭐ Skipper-type (EPS +20%, 2 yrs rising, P/E de-rated or PEG<=1) · 120-day base, 2.0x volume | 234 | 5.9 | 8.1 | -0.9 | 50 | 9.7 | 49 | 22.0 | 25.7 |
|   EPS +20% but not cheap · 120-day base, 2.0x volume | 389 | 2.9 | 3.9 | 0.4 | 51 | 11.3 | 47 | 29.0 | 19.8 |
| All breakouts · 250-day base, 1.5x volume | 1731 | 0.9 | 2.3 | -2.0 | 46 | 8.0 | 49 | 27.0 | 16.5 |
|   with EPS data · 250-day base, 1.5x volume | 593 | 1.5 | 1.9 | -1.6 | 48 | 6.5 | 51 | 27.0 | 17.6 |
|   EPS +20% · 250-day base, 1.5x volume | 216 | 2.0 | 2.8 | -2.0 | 47 | 8.7 | 48 | 27.0 | 17.4 |
|   ⭐ Skipper-type (EPS +20%, 2 yrs rising, P/E de-rated or PEG<=1) · 250-day base, 1.5x volume | 83 | 3.2 | 5.7 | -0.9 | 49 | 9.0 | 47 | 25.0 | 19.9 |
|   EPS +20% but not cheap · 250-day base, 1.5x volume | 133 | 1.2 | 0.8 | -3.4 | 46 | 8.5 | 49 | 27.0 | 15.5 |
| All breakouts · 250-day base, 2.0x volume | 1590 | 0.9 | 2.3 | -2.0 | 46 | 8.1 | 49 | 27.0 | 17.0 |
|   with EPS data · 250-day base, 2.0x volume | 531 | 1.7 | 1.8 | -1.6 | 48 | 6.7 | 51 | 27.0 | 17.7 |
|   EPS +20% · 250-day base, 2.0x volume | 200 | 3.2 | 3.2 | -1.8 | 48 | 9.3 | 48 | 24.0 | 18.2 |
|   ⭐ Skipper-type (EPS +20%, 2 yrs rising, P/E de-rated or PEG<=1) · 250-day base, 2.0x volume | 77 | 5.8 | 7.8 | 1.1 | 53 | 11.3 | 50 | 23.0 | 21.6 |
|   EPS +20% but not cheap · 250-day base, 2.0x volume | 123 | 1.5 | 0.2 | -3.4 | 46 | 7.9 | 47 | 25.0 | 15.8 |
| CONTROL monthly: all base-near-high stocks (no breakout needed) | 11076 | 2.4 | 5.0 | -0.8 | 48 | 11.9 | 49 |  |  |
| CONTROL monthly: EPS +20%, near highs | 4949 | 3.0 | 6.0 | -1.4 | 48 | 14.5 | 49 |  |  |
| CONTROL monthly: ⭐ Skipper-type, near highs (no breakout needed) | 1702 | 4.7 | 9.5 | 0.8 | 50 | 20.7 | 53 |  |  |

## Halves (120-day base, 1.5x volume)
| group | n | 3m vs N500 | 6m vs N500 | 6m median vs N500 | 6m beat % | 12m vs N500 | 12m beat % | failed % | best gain in 6m (median) |
|---|---|---|---|---|---|---|---|---|---|
| 2018-21 · All breakouts | 572 | 2.4 | 3.0 | -3.0 | 45 | 6.0 | 45 | 30.0 | 17.8 |
| 2018-21 · EPS +20% | 190 | 3.2 | 2.4 | -4.4 | 42 | 4.8 | 39 | 30.0 | 17.6 |
| 2018-21 · Skipper-type | 64 | 4.1 | 3.4 | -7.6 | 33 | -1.1 | 30 | 22.0 | 21.3 |
| 2018-21 · CONTROL Skipper-type (no breakout) | 499 | 4.9 | 9.0 | -2.3 | 47 | 17.8 | 47 |  |  |
| 2022-now · All breakouts | 1108 | 2.7 | 5.4 | 0.5 | 51 | 12.4 | 51 | 28.0 | 20.9 |
| 2022-now · EPS +20% | 487 | 3.8 | 6.9 | 1.1 | 52 | 13.6 | 51 | 27.0 | 22.6 |
| 2022-now · Skipper-type | 192 | 4.6 | 8.8 | 2.9 | 53 | 12.8 | 54 | 23.0 | 25.4 |
| 2022-now · CONTROL Skipper-type (no breakout) | 1203 | 4.6 | 9.7 | 1.3 | 52 | 22.2 | 56 |  |  |

## By year (120-day base, 1.5x volume, 6 months vs NIFTY 500)
| year | all | eps20 | skipper |
|---|---|---|---|
| 2018 | -6.9 | -8.4 | -28.8 |
| 2019 | 0.9 | 0.2 | 2.3 |
| 2020 | 11.7 | 11.6 | 13.8 |
| 2021 | 3.0 | 1.4 | 1.6 |
| 2022 | 3.9 | 6.7 | 6.7 |
| 2023 | 9.5 | 11.6 | 13.8 |
| 2024 | 2.5 | 2.4 | 1.7 |
| 2025 | -13.8 | -13.7 | -6.9 |

Caveats: Screener P/E points may switch to new EPS at quarter end rather than publish date (small look-ahead in the P/E test). 
Stocks Screener no longer lists have no EPS data, so quality groups lean toward survivors (compare with the "with EPS data" rows). 
Overlapping events in the same months are not independent, so treat differences under ~3 points as noise.
Runtime 10595s