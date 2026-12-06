# Crash exit + re-entry rules (after costs; NIFTY test also after tax)

Switch one day after the signal. Whipsaw = re-bought higher than sold. Missed = average % NIFTY rose between such an exit and re-entry.

## NIFTY, Jul 1998 to Dec 2026 (halves 1998-2011 / 2012-2026). Buy and hold: 12.1%/yr, max fall -59.9%

Top 15 by return, then the rest by max fall:

| exit                               | reentry                             |   cagr |   maxdd |   h1 |   h2 |   per_yr |   whipsaw_pct |   avg_missed |   out_pct | beats_bh_both_halves   |
|:-----------------------------------|:------------------------------------|-------:|--------:|-----:|-----:|---------:|--------------:|-------------:|----------:|:-----------------------|
| 1-day fall >= 5%                   | After 20 days                       |   12.2 |   -57   | 13.7 | 10.6 |      0.7 |            47 |          6.8 |         5 | False                  |
| Buy and hold                       |                                     |   12.1 |   -59.9 | 12.8 | 11.3 |      0   |             0 |          0   |         0 | False                  |
| 1-day fall >= 5%                   | NIFTY above 20-DMA                  |   12.1 |   -51.2 | 12.9 | 11.3 |      0.7 |            47 |          2.8 |         5 | False                  |
| Stress score >= 80                 | Breadth thrust (+15 pts in 10 days) |   11.9 |   -44.1 | 15.9 |  8.4 |      0.3 |            56 |         17.5 |        22 | False                  |
| 5-day fall >= 7%                   | Breadth thrust (+15 pts in 10 days) |   11.8 |   -33.4 | 12.7 | 11   |      0.5 |            47 |         10.6 |        29 | False                  |
| 5-day fall >= 7%                   | After 20 days                       |   11.8 |   -50.2 | 10.3 | 13   |      1.2 |            47 |          6.2 |        10 | False                  |
| 1-day fall >= 4%                   | NIFTY above 20-DMA                  |   11.6 |   -54.5 | 11.3 | 11.7 |      1.2 |            59 |          3.9 |         7 | False                  |
| 5-day fall >= 10%                  | After 20 days                       |   11.5 |   -66.2 | 11   | 11.7 |      0.5 |            47 |          8.6 |         4 | False                  |
| 5-day fall >= 10%                  | NIFTY above 20-DMA                  |   11.4 |   -60.6 | 10.8 | 11.7 |      0.5 |            43 |          4.7 |         4 | False                  |
| 1-day fall >= 5%                   | After 60 days                       |   11.2 |   -49.5 | 11.7 | 10.7 |      0.5 |            62 |         10.7 |        11 | False                  |
| India VIX 40% above its 50-day avg | After 60 days                       |   11.2 |   -56.2 | 13.2 |  9.1 |      0.5 |            53 |          9   |        13 | False                  |
| 5-day fall >= 7%                   | NIFTY above 20-DMA                  |   11   |   -47.8 |  9.1 | 12.6 |      1.2 |            55 |          4.3 |         8 | False                  |
| Stress score >= 80                 | After 20 days                       |   10.9 |   -59.9 | 11.8 |  9.8 |      1   |            70 |          6   |         8 | False                  |
| 1-day fall >= 5%                   | Breadth thrust (+15 pts in 10 days) |   10.8 |   -51.9 | 10.6 | 10.8 |      0.4 |            58 |         14.1 |        20 | False                  |
| Breadth down 20 pts in 10 days     | After 60 days                       |   10.8 |   -61.7 | 10.3 | 11.1 |      0.6 |            56 |          7.7 |        15 | False                  |

Lowest max fall:

| exit                       | reentry                             |   cagr |   maxdd |   h1 |   h2 |   per_yr |   whipsaw_pct |   avg_missed |   out_pct | beats_bh_both_halves   |
|:---------------------------|:------------------------------------|-------:|--------:|-----:|-----:|---------:|--------------:|-------------:|----------:|:-----------------------|
| 1-day fall >= 3%           | Breadth thrust (+15 pts in 10 days) |    9.6 |   -26.8 | 12.9 |  6.7 |      1   |            59 |         14.1 |        48 | False                  |
| 1-day >= 3% OR 5-day >= 7% | Breadth thrust (+15 pts in 10 days) |    9.9 |   -26.8 | 13.5 |  6.7 |      1   |            56 |         14.2 |        49 | False                  |
| 1-day fall >= 3%           | After 60 days                       |    9.1 |   -31.3 | 10.6 |  7.6 |      1.4 |            58 |         12.9 |        33 | False                  |
| 5-day fall >= 7%           | Breadth thrust (+15 pts in 10 days) |   11.8 |   -33.4 | 12.7 | 11   |      0.5 |            47 |         10.6 |        29 | False                  |
| 1-day fall >= 4%           | Breadth thrust (+15 pts in 10 days) |   10.6 |   -34.3 | 13.2 |  8.4 |      0.6 |            65 |         16.1 |        33 | False                  |
| 1-day >= 3% OR 5-day >= 7% | After 60 days                       |    8   |   -35.6 |  9.5 |  6.7 |      1.5 |            61 |         12.8 |        35 | False                  |
| Breadth < 30%              | Breadth thrust (+15 pts in 10 days) |   10.1 |   -35.8 | 14.8 |  6.1 |      0.8 |            74 |          9.4 |        33 | False                  |
| Breadth < 30%              | After 60 days                       |    8.6 |   -38.6 | 10.4 |  7.1 |      1.2 |            71 |          9.3 |        29 | False                  |
| 5-day fall >= 7%           | After 60 days                       |   10.4 |   -40.9 |  9.9 | 11   |      0.8 |            57 |         10.3 |        20 | False                  |
| 1-day fall >= 3%           | After 20 days                       |    8.5 |   -42.2 |  9.3 |  7.6 |      2.2 |            63 |          6.7 |        18 | False                  |

## MID 10, 2015 to Dec 2026, out = GOLDBEES, costs only (MID 10 gains are mostly short-term and taxed anyway). MID 10 now: 27.0%/yr, max fall -26.4%, 2015-20 20.8%, 2021-26 33.4%

| exit                                     | reentry                             |   cagr |   maxdd |   h1 |   h2 |   per_yr |   whipsaw_pct |   avg_missed |   out_pct | beats_both_halves   |
|:-----------------------------------------|:------------------------------------|-------:|--------:|-----:|-----:|---------:|--------------:|-------------:|----------:|:--------------------|
| 5-day fall >= 7%                         | NIFTY above 20-DMA                  |   27.3 |   -28   | 21.4 | 33.4 |      0.2 |            50 |          2.4 |         1 | False               |
| 5-day fall >= 7%                         | Breadth thrust (+15 pts in 10 days) |   27.2 |   -26.4 | 21.3 | 33.4 |      0.2 |             0 |          0   |         8 | False               |
| 5-day fall >= 7%                         | After 20 days                       |   27.2 |   -28.5 | 21.2 | 33.4 |      0.2 |            50 |          1   |         1 | False               |
| MID 10 as it is (breadth -> gold switch) |                                     |   27   |   -26.4 | 20.8 | 33.4 |      0   |             0 |          0   |         0 | False               |
| 5-day fall >= 10%                        | NIFTY above 50-DMA                  |   26.9 |   -26.4 | 20.8 | 33.4 |      0.1 |           100 |          0.1 |         1 | False               |
| 5-day fall >= 10%                        | NIFTY above 20-DMA                  |   26.9 |   -26.4 | 20.8 | 33.4 |      0.1 |             0 |          0   |         1 | False               |
| 5-day fall >= 10%                        | After 20 days                       |   26.9 |   -26.4 | 20.8 | 33.4 |      0.1 |           100 |          0.8 |         1 | False               |
| 5-day fall >= 7%                         | NIFTY above 50-DMA                  |   26.8 |   -31.1 | 20.5 | 33.4 |      0.2 |            50 |          4.3 |         2 | False               |
| 5-day fall >= 10%                        | After 60 days                       |   26.7 |   -26.4 | 20.4 | 33.4 |      0.1 |           100 |          7.8 |         2 | False               |
| India VIX 40% above its 50-day avg       | NIFTY above 20-DMA                  |   26.4 |   -28.2 | 20.3 | 32.8 |      1.1 |            62 |          4   |         5 | False               |
| 5-day fall >= 7%                         | After 60 days                       |   26.2 |   -33.9 | 19.4 | 33.4 |      0.2 |            50 |          1.2 |         4 | False               |
| India VIX 40% above its 50-day avg       | After 60 days                       |   26   |   -34.1 | 23   | 28.9 |      0.8 |            56 |          7.9 |        18 | False               |
| 5-day fall >= 7%                         | Stress score < 65                   |   26   |   -29.5 | 19.1 | 33.4 |      0.2 |            50 |          4.5 |         4 | False               |
| 1-day fall >= 4%                         | NIFTY above 20-DMA                  |   25.9 |   -28   | 20.1 | 31.8 |      0.4 |            80 |          1.8 |         2 | False               |
| 5-day fall >= 10%                        | Stress score < 65                   |   25.9 |   -26.4 | 18.9 | 33.4 |      0.1 |           100 |         17   |         3 | False               |

Rules that beat MID 10 in both halves AND lower its max fall: 0 of 60

(none)