# Hedge test: NIFTY puts / short NIFTY futures vs the breadth -> gold rule

Puts priced with Black-Scholes from India VIX + skew (no free option price history). Hedge P&L before tax; share portfolios after tax. Avg of 2 start-day pairs. "hedge cost %/yr" = average yearly hedge profit (negative = cost) as % of starting wealth.

## 50/50 real-money mix (2017-01-01 to 2026-12-16)

| version | %/yr | worst fall | worst year | 2020 | fall H1 2020 | 2022 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| LIVE: breadth rule, outside money in gold | 32.0 | -28.6 | -16.2 | 120.2 | -18.0 | -11.8 | |
| Always invested, no hedge | 30.7 | -32.4 | -17.2 | 90.7 | -27.5 | -6.5 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 28.6 | -28.7 | -17.0 | 104.2 | -7.1 | -6.3 | -12.6 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 31.3 | -28.9 | -17.8 | 111.5 | -8.8 | -7.0 | -2.2 |
| Always: short NIFTY futures, 30% of wealth | 28.5 | -26.8 | -16.3 | 85.6 | -19.3 | -6.1 | -7.9 |
| Breadth < 40%: short NIFTY futures, 50% of wealth | 29.3 | -29.1 | -19.3 | 92.2 | -18.9 | -8.6 | -5.8 |
| Breadth < 40%: short NIFTY futures, 100% of wealth | 27.7 | -30.8 | -21.6 | 92.1 | -12.2 | -10.7 | -11.0 |
| Breadth < 40%: 5% OTM puts, 100% of wealth | 29.6 | -29.0 | -15.7 | 90.9 | -15.8 | -10.3 | -5.1 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 30.9 | -30.6 | -17.2 | 109.8 | -9.1 | -9.3 | -3.8 |
| India VIX > 25 (off < 20): short futures, 100% | 25.9 | -32.6 | -17.2 | 65.8 | -13.1 | -11.9 | -14.8 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 30.8 | -30.2 | -16.9 | 95.1 | -24.4 | -6.6 | -0.4 |
| NIFTY below 200-day avg: short futures, 50% | 28.8 | -31.2 | -20.6 | 97.9 | -15.0 | -12.1 | -8.6 |

## MID 10 (2017-01-01 to 2026-12-16)

| version | %/yr | worst fall | worst year | 2020 | fall H1 2020 | 2022 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| LIVE: breadth rule, outside money in gold | 32.8 | -26.9 | -16.6 | 103.8 | -17.5 | -7.4 | |
| Always invested, no hedge | 31.3 | -32.3 | -17.2 | 75.4 | -27.6 | -0.8 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 29.2 | -29.0 | -17.0 | 88.0 | -7.1 | -0.7 | -12.8 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 31.9 | -29.6 | -17.8 | 94.6 | -8.9 | -1.3 | -2.2 |
| Always: short NIFTY futures, 30% of wealth | 29.1 | -27.5 | -16.3 | 70.6 | -19.4 | -0.3 | -7.4 |
| Breadth < 40%: short NIFTY futures, 50% of wealth | 29.9 | -29.4 | -19.3 | 76.8 | -19.0 | -2.9 | -5.9 |
| Breadth < 40%: short NIFTY futures, 100% of wealth | 28.3 | -30.1 | -21.6 | 76.7 | -12.7 | -5.2 | -11.3 |
| Breadth < 40%: 5% OTM puts, 100% of wealth | 30.2 | -28.6 | -15.7 | 75.7 | -15.9 | -4.8 | -5.3 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 31.5 | -30.0 | -17.2 | 93.1 | -9.2 | -3.7 | -3.9 |
| India VIX > 25 (off < 20): short futures, 100% | 26.5 | -31.0 | -17.2 | 52.4 | -13.1 | -6.5 | -14.9 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 31.4 | -31.1 | -17.0 | 79.5 | -24.5 | -0.8 | -0.4 |
| NIFTY below 200-day avg: short futures, 50% | 29.3 | -30.3 | -20.6 | 82.1 | -15.1 | -6.7 | -9.0 |

## GROWTH 10 (2017-01-01 to 2026-12-16)

| version | %/yr | worst fall | worst year | 2020 | fall H1 2020 | 2022 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| LIVE: breadth rule, outside money in gold | 31.1 | -32.9 | -16.6 | 135.8 | -18.4 | -16.6 | |
| Always invested, no hedge | 30.1 | -34.7 | -17.1 | 105.7 | -27.5 | -12.9 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 28.0 | -34.6 | -16.9 | 120.2 | -7.3 | -12.5 | -12.5 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 30.7 | -33.8 | -17.6 | 128.1 | -8.7 | -13.3 | -2.1 |
| Always: short NIFTY futures, 30% of wealth | 27.9 | -32.2 | -16.1 | 100.5 | -19.2 | -12.3 | -8.3 |
| Breadth < 40%: short NIFTY futures, 50% of wealth | 28.7 | -33.5 | -19.2 | 107.3 | -18.8 | -14.8 | -5.6 |
| Breadth < 40%: short NIFTY futures, 100% of wealth | 27.1 | -35.2 | -21.5 | 107.2 | -11.8 | -16.8 | -10.8 |
| Breadth < 40%: 5% OTM puts, 100% of wealth | 29.0 | -34.1 | -17.5 | 106.0 | -15.7 | -16.4 | -4.9 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 30.2 | -34.5 | -17.8 | 126.2 | -9.1 | -15.5 | -3.7 |
| India VIX > 25 (off < 20): short futures, 100% | 25.3 | -36.1 | -19.0 | 78.9 | -13.2 | -17.9 | -14.6 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 30.1 | -34.0 | -16.8 | 110.6 | -24.3 | -12.9 | -0.5 |
| NIFTY below 200-day avg: short futures, 50% | 28.2 | -35.1 | -20.7 | 113.6 | -14.9 | -18.0 | -8.2 |

## NIFTY 50 alone, Jan 2008 to now (price index, before tax), so 2008 and 2020 are inside

| version | %/yr | worst fall | fall Oct07-Jun09 | 2008 | 2020 | fall H1 2020 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| NIFTY 50, no hedge | 7.8 | -59.9 | -59.9 | -51.8 | 14.9 | -38.4 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 6.3 | -42.8 | -42.8 | -34.0 | 47.4 | -8.6 | -3.3 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 8.3 | -52.8 | -52.8 | -44.8 | 52.2 | -11.9 | -0.1 |
| Always: short NIFTY futures, 30% of wealth | 7.6 | -46.0 | -46.0 | -37.8 | 12.3 | -28.7 | -2.3 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 6.8 | -42.8 | -42.8 | -34.0 | 29.7 | -16.9 | -1.6 |
| India VIX > 25 (off < 20): short futures, 100% | 5.6 | -27.8 | -4.7 | 6.0 | 3.9 | -13.4 | -5.8 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 7.8 | -59.4 | -59.4 | -51.9 | 18.4 | -35.3 | -0.1 |
| NIFTY below 200-day avg: short futures, 50% | 7.2 | -46.3 | -46.3 | -38.9 | 21.1 | -24.4 | -2.8 |

Run took 339s.
