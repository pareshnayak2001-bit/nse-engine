# Hedge test: NIFTY puts / short NIFTY futures vs the breadth -> gold rule

Puts priced with Black-Scholes from India VIX + skew (no free option price history). Hedge P&L before tax; share portfolios after tax. Avg of 2 start-day pairs. "hedge cost %/yr" = average yearly hedge profit (negative = cost) as % of starting wealth.

## 50/50 real-money mix (2017-01-01 to 2026-12-17)

| version | %/yr | worst fall | worst year | 2020 | fall H1 2020 | 2022 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| LIVE: breadth rule, outside money in gold | 34.6 | -27.5 | -17.3 | 116.3 | -17.5 | -11.4 | |
| Always invested, no hedge | 32.6 | -33.2 | -18.4 | 83.0 | -28.1 | -6.0 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 30.4 | -29.3 | -18.2 | 96.0 | -7.6 | -6.0 | -12.8 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 33.2 | -29.7 | -18.9 | 103.0 | -9.4 | -6.5 | -2.3 |
| Always: short NIFTY futures, 30% of wealth | 30.3 | -27.8 | -17.5 | 78.0 | -19.9 | -5.6 | -7.2 |
| Breadth < 40%: short NIFTY futures, 50% of wealth | 31.2 | -29.5 | -20.5 | 84.4 | -19.5 | -8.1 | -6.0 |
| Breadth < 40%: short NIFTY futures, 100% of wealth | 29.5 | -31.7 | -22.7 | 84.3 | -12.4 | -10.3 | -11.4 |
| Breadth < 40%: 5% OTM puts, 100% of wealth | 31.5 | -28.8 | -16.9 | 83.5 | -16.2 | -9.8 | -5.3 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 32.7 | -30.0 | -18.4 | 101.5 | -9.7 | -8.8 | -3.9 |
| India VIX > 25 (off < 20): short futures, 100% | 27.6 | -31.3 | -18.4 | 58.7 | -13.1 | -11.4 | -14.8 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 32.6 | -31.0 | -18.1 | 87.3 | -25.0 | -6.1 | -0.4 |
| NIFTY below 200-day avg: short futures, 50% | 30.5 | -31.9 | -21.7 | 89.7 | -15.7 | -11.7 | -8.6 |

## MID 10 (2017-01-01 to 2026-12-17)

| version | %/yr | worst fall | worst year | 2020 | fall H1 2020 | 2022 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| LIVE: breadth rule, outside money in gold | 32.9 | -26.8 | -16.5 | 103.4 | -17.8 | -7.4 | |
| Always invested, no hedge | 31.6 | -32.0 | -16.7 | 73.6 | -28.0 | -1.6 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 29.5 | -28.9 | -16.5 | 86.2 | -7.3 | -1.5 | -12.7 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 32.2 | -29.3 | -17.3 | 92.8 | -9.4 | -2.1 | -2.2 |
| Always: short NIFTY futures, 30% of wealth | 29.3 | -27.2 | -15.8 | 68.9 | -19.7 | -1.2 | -7.3 |
| Breadth < 40%: short NIFTY futures, 50% of wealth | 30.2 | -29.1 | -18.8 | 75.0 | -19.4 | -3.8 | -5.9 |
| Breadth < 40%: short NIFTY futures, 100% of wealth | 28.6 | -29.8 | -21.1 | 75.0 | -12.8 | -6.0 | -11.2 |
| Breadth < 40%: 5% OTM puts, 100% of wealth | 30.5 | -28.4 | -15.2 | 74.0 | -16.3 | -5.6 | -5.3 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 31.7 | -29.6 | -16.7 | 91.3 | -9.7 | -4.5 | -3.8 |
| India VIX > 25 (off < 20): short futures, 100% | 26.7 | -30.6 | -16.7 | 50.9 | -13.0 | -7.3 | -14.8 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 31.6 | -30.8 | -16.5 | 77.7 | -24.8 | -1.6 | -0.4 |
| NIFTY below 200-day avg: short futures, 50% | 29.6 | -29.8 | -20.1 | 80.3 | -15.5 | -7.5 | -8.8 |

## GROWTH 10 (2017-01-01 to 2026-12-17)

| version | %/yr | worst fall | worst year | 2020 | fall H1 2020 | 2022 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| LIVE: breadth rule, outside money in gold | 36.1 | -31.2 | -18.2 | 129.7 | -17.3 | -15.7 | |
| Always invested, no hedge | 33.5 | -35.4 | -20.1 | 93.9 | -28.2 | -11.2 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 31.3 | -31.9 | -19.9 | 107.3 | -8.2 | -11.2 | -13.0 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 34.0 | -31.8 | -20.6 | 114.8 | -9.6 | -11.7 | -2.3 |
| Always: short NIFTY futures, 30% of wealth | 31.1 | -29.4 | -19.2 | 88.5 | -20.0 | -10.8 | -7.0 |
| Breadth < 40%: short NIFTY futures, 50% of wealth | 32.0 | -31.8 | -22.1 | 95.3 | -19.6 | -13.2 | -6.1 |
| Breadth < 40%: short NIFTY futures, 100% of wealth | 30.4 | -34.6 | -24.3 | 95.0 | -12.3 | -15.3 | -11.7 |
| Breadth < 40%: 5% OTM puts, 100% of wealth | 32.4 | -31.4 | -18.6 | 94.5 | -16.1 | -14.8 | -5.4 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 33.6 | -31.7 | -20.1 | 113.2 | -9.7 | -13.8 | -3.9 |
| India VIX > 25 (off < 20): short futures, 100% | 28.5 | -32.9 | -20.1 | 67.6 | -13.3 | -16.3 | -14.9 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 33.5 | -33.1 | -19.8 | 98.3 | -25.1 | -11.2 | -0.4 |
| NIFTY below 200-day avg: short futures, 50% | 31.4 | -34.2 | -23.3 | 100.6 | -15.9 | -16.6 | -8.3 |

## NIFTY 50 alone, Jan 2008 to now (price index, before tax), so 2008 and 2020 are inside

| version | %/yr | worst fall | fall Oct07-Jun09 | 2008 | 2020 | fall H1 2020 | hedge P&L %/yr |
|---|---|---|---|---|---|---|---|
| NIFTY 50, no hedge | 7.8 | -59.9 | -59.9 | -51.8 | 14.9 | -38.4 | |
| Always: 1-month puts 5% out of the money, 100% of wealth | 6.3 | -42.8 | -42.8 | -34.0 | 47.4 | -8.6 | -3.3 |
| Always: 1-month puts 10% out of the money, 100% of wealth | 8.3 | -52.8 | -52.8 | -44.8 | 52.2 | -11.9 | -0.1 |
| Always: short NIFTY futures, 30% of wealth | 7.6 | -46.0 | -46.0 | -37.8 | 12.3 | -28.7 | -2.3 |
| India VIX > 25 (off < 20): 5% OTM puts, 100% | 6.8 | -42.8 | -42.8 | -34.0 | 29.7 | -16.9 | -1.6 |
| India VIX > 25 (off < 20): short futures, 100% | 5.6 | -27.8 | -4.7 | 6.0 | 3.9 | -13.4 | -5.7 |
| NIFTY P/E >= 25: 10% OTM puts, 100% | 7.8 | -59.4 | -59.4 | -51.9 | 18.4 | -35.3 | -0.1 |
| NIFTY below 200-day avg: short futures, 50% | 7.2 | -46.3 | -46.3 | -38.9 | 21.1 | -24.4 | -2.8 |

Run took 380s.
