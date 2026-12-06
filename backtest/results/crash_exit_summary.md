# Crash exit + re-entry rules (after costs; NIFTY test also after tax)

Switch at the signal day close. Whipsaw = re-bought higher than sold. Missed = average % NIFTY rose between such an exit and re-entry.

## NIFTY, Jul 1998 to Dec 2026 (halves 1998-2011 / 2012-2026). Buy and hold: 12.1%/yr, max fall -59.9%

Top 15 by return, then the rest by max fall:

| exit                           | reentry                             |   cagr |   maxdd |   h1 |   h2 |   per_yr |   whipsaw_pct |   avg_missed |   out_pct | beats_bh_both_halves   |
|:-------------------------------|:------------------------------------|-------:|--------:|-----:|-----:|---------:|--------------:|-------------:|----------:|:-----------------------|
| 5-day fall >= 7%               | After 20 days                       |   12.6 |   -53.1 | 11.7 | 13.3 |      1.2 |            47 |          7   |        10 | False                  |
| 1-day fall >= 5%               | NIFTY above 20-DMA                  |   12.6 |   -53   | 14.5 | 10.8 |      0.7 |            37 |          4.8 |         5 | False                  |
| 1-day fall >= 5%               | After 20 days                       |   12.4 |   -49.3 | 14.6 | 10.3 |      0.7 |            47 |          6.9 |         5 | False                  |
| 5-day fall >= 7%               | Breadth thrust (+15 pts in 10 days) |   12.1 |   -34.8 | 13.6 | 10.9 |      0.5 |            60 |          8.5 |        29 | False                  |
| Buy and hold                   |                                     |   12.1 |   -59.9 | 12.8 | 11.3 |      0   |             0 |          0   |         0 | False                  |
| 1-day fall >= 4%               | NIFTY above 20-DMA                  |   12.1 |   -54.3 | 13.2 | 11   |      1.2 |            47 |          4   |         7 | False                  |
| 5-day fall >= 10%              | NIFTY above 20-DMA                  |   11.9 |   -60.5 | 12.4 | 11.3 |      0.5 |            43 |          5.9 |         4 | False                  |
| 5-day fall >= 7%               | NIFTY above 20-DMA                  |   11.8 |   -47.3 | 10.9 | 12.5 |      1.2 |            55 |          4.8 |         8 | False                  |
| 5-day fall >= 7%               | After 60 days                       |   11.6 |   -37.2 | 12.3 | 10.9 |      0.8 |            61 |         11.1 |        20 | False                  |
| 5-day fall >= 10%              | After 20 days                       |   11.6 |   -65   | 11.5 | 11.5 |      0.5 |            53 |          7.6 |         4 | False                  |
| Stress score >= 80             | Breadth thrust (+15 pts in 10 days) |   11.6 |   -45   | 16.1 |  7.8 |      0.3 |            56 |         15.5 |        22 | False                  |
| 1-day fall >= 5%               | After 60 days                       |   11.4 |   -48.4 | 12.7 | 10   |      0.5 |            62 |         10.9 |        11 | False                  |
| Breadth down 20 pts in 10 days | After 60 days                       |   11.2 |   -59.6 | 10.9 | 11.2 |      0.6 |            56 |          7.9 |        15 | False                  |
| 1-day fall >= 5%               | Breadth thrust (+15 pts in 10 days) |   10.9 |   -49.9 | 11.5 | 10.1 |      0.4 |            67 |         12.5 |        20 | False                  |
| 5-day fall >= 10%              | After 60 days                       |   10.8 |   -58.5 | 10.7 | 10.7 |      0.4 |            64 |         11.4 |         9 | False                  |

Lowest max fall:

| exit                       | reentry                             |   cagr |   maxdd |   h1 |   h2 |   per_yr |   whipsaw_pct |   avg_missed |   out_pct | beats_bh_both_halves   |
|:---------------------------|:------------------------------------|-------:|--------:|-----:|-----:|---------:|--------------:|-------------:|----------:|:-----------------------|
| 1-day fall >= 3%           | Breadth thrust (+15 pts in 10 days) |    9.1 |   -26.2 | 12.2 |  6.3 |      1   |            67 |         12.4 |        48 | False                  |
| 1-day >= 3% OR 5-day >= 7% | Breadth thrust (+15 pts in 10 days) |    9.4 |   -26.2 | 13   |  6.3 |      1   |            67 |         12   |        49 | False                  |
| 1-day fall >= 3%           | After 60 days                       |    9.3 |   -31.1 | 11   |  7.5 |      1.4 |            58 |         12.9 |        33 | False                  |
| 1-day fall >= 4%           | Breadth thrust (+15 pts in 10 days) |   10.6 |   -34.4 | 13.5 |  8.1 |      0.6 |            65 |         14.3 |        33 | False                  |
| 5-day fall >= 7%           | Breadth thrust (+15 pts in 10 days) |   12.1 |   -34.8 | 13.6 | 10.9 |      0.5 |            60 |          8.5 |        29 | False                  |
| 1-day >= 3% OR 5-day >= 7% | After 60 days                       |    8.1 |   -35   |  9.8 |  6.5 |      1.5 |            63 |         12.3 |        35 | False                  |
| Breadth < 30%              | After 60 days                       |    8.6 |   -36.2 | 10.8 |  6.6 |      1.2 |            62 |         10.7 |        29 | False                  |
| Breadth < 30%              | Breadth thrust (+15 pts in 10 days) |    9.6 |   -36.7 | 14.4 |  5.5 |      0.8 |            74 |          9.6 |        33 | False                  |
| 5-day fall >= 7%           | After 60 days                       |   11.6 |   -37.2 | 12.3 | 10.9 |      0.8 |            61 |         11.1 |        20 | False                  |
| Breadth < 30%              | NIFTY above 50-DMA                  |    9.1 |   -41.6 | 12   |  6.6 |      3   |            72 |          3   |        19 | False                  |

## MID 10, 2015 to Dec 2026, out = GOLDBEES, costs only (MID 10 gains are mostly short-term and taxed anyway). MID 10 now: 27.0%/yr, max fall -26.4%, 2015-20 20.8%, 2021-26 33.4%

| exit                                     | reentry                             |   cagr |   maxdd |   h1 |   h2 |   per_yr |   whipsaw_pct |   avg_missed |   out_pct | beats_both_halves   |
|:-----------------------------------------|:------------------------------------|-------:|--------:|-----:|-----:|---------:|--------------:|-------------:|----------:|:--------------------|
| 5-day fall >= 7%                         | After 20 days                       |   27.2 |   -28.1 | 21.2 | 33.4 |      0.2 |             0 |          0   |         1 | False               |
| Breadth down 20 pts in 10 days           | After 60 days                       |   27.2 |   -28.5 | 20.4 | 34.4 |      0.7 |            50 |          5.4 |        16 | False               |
| 5-day fall >= 7%                         | NIFTY above 20-DMA                  |   27.1 |   -28.6 | 21.1 | 33.4 |      0.2 |            50 |          1.3 |         1 | False               |
| MID 10 as it is (breadth -> gold switch) |                                     |   27   |   -26.4 | 20.8 | 33.4 |      0   |             0 |          0   |         0 | False               |
| 5-day fall >= 7%                         | Breadth thrust (+15 pts in 10 days) |   26.9 |   -26.4 | 20.6 | 33.4 |      0.2 |            50 |          0.4 |         8 | False               |
| Breadth down 20 pts in 10 days           | NIFTY above 50-DMA                  |   26.9 |   -28.5 | 22.2 | 31.7 |      0.8 |            67 |          2.7 |         9 | False               |
| 5-day fall >= 10%                        | After 20 days                       |   26.7 |   -26.4 | 20.3 | 33.4 |      0.1 |             0 |          0   |         1 | False               |
| 5-day fall >= 10%                        | NIFTY above 20-DMA                  |   26.7 |   -26.4 | 20.3 | 33.4 |      0.1 |             0 |          0   |         1 | False               |
| 5-day fall >= 10%                        | NIFTY above 50-DMA                  |   26.7 |   -26.4 | 20.3 | 33.4 |      0.1 |             0 |          0   |         1 | False               |
| 5-day fall >= 10%                        | After 60 days                       |   26.5 |   -26.4 | 19.9 | 33.4 |      0.1 |             0 |          0   |         2 | False               |
| 5-day fall >= 7%                         | NIFTY above 50-DMA                  |   26.5 |   -32.3 | 20   | 33.4 |      0.2 |            50 |          3.8 |         2 | False               |
| 5-day fall >= 7%                         | After 60 days                       |   26.1 |   -34.5 | 19.2 | 33.4 |      0.2 |             0 |          0   |         4 | False               |
| Breadth down 20 pts in 10 days           | Stress score < 65                   |   26.1 |   -27   | 19.7 | 32.9 |      0.8 |            89 |          3.3 |         9 | False               |
| India VIX 40% above its 50-day avg       | NIFTY above 20-DMA                  |   25.9 |   -28.5 | 20.2 | 31.8 |      1.1 |            62 |          2.9 |         5 | False               |
| Breadth down 20 pts in 10 days           | After 20 days                       |   25.8 |   -32.4 | 21.8 | 29.8 |      0.9 |            60 |          2.4 |         7 | False               |

Rules that beat MID 10 in both halves AND lower its max fall: 0 of 60

(none)