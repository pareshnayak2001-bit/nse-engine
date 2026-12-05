# Whole-wealth allocation backtest (2013-12-31 data, trading Jan 2015 to 2026-12-31, monthly, after tax at today's rules)

Lump sum Rs 10 L; end value after selling everything and paying tax. Max fall is month-end (daily falls are deeper).

| Strategy | %/yr after tax | 2015-20 | 2021-now | worst fall | worst year | vol | worst 5-yr start | median 5-yr | SIP XIRR | SIP end Rs Cr | turnover x/yr |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A NIFTY 50 index fund only | 9.5 | 8.1 | 10.4 | -29.4 | -9.0 | 16.3 | 5.5 | 12.1 | 10.7 | 3.86 | 0.36 |
| B Your SIP fund plan (static, yearly rebalance) | 15.1 | 10.7 | 18.5 | -25.3 | -5.2 | 14.8 | 7.3 | 16.1 | 16.6 | 5.53 | 0.62 |
| O 40% MID 10 / 35% funds / 10% US / 15% gold | 20.0 | 14.9 | 23.9 | -14.8 | -7.8 | 14.4 | 8.8 | 25.9 | 23.5 | 8.50 | 1.06 |
| DP0 Plan O checked monthly (5-pt band), for comparison | 19.9 | 15.1 | 23.8 | -14.4 | -7.3 | 14.2 | 9.0 | 25.4 | 23.0 | 8.25 | 1.15 |
| DP1 10% reserve, deploy at NIFTY -10/-20/-30% | 18.9 | 14.9 | 22.2 | -12.8 | -5.5 | 13.1 | 9.1 | 24.0 | 21.8 | 7.63 | 1.46 |
| DP2 15% reserve, deploy at NIFTY -10/-20/-30% | 18.6 | 14.9 | 21.5 | -12.1 | -5.0 | 12.5 | 9.0 | 23.3 | 21.1 | 7.31 | 1.65 |
| DP3 20% reserve, deploy at NIFTY -10/-20/-30% | 18.0 | 14.8 | 20.6 | -11.2 | -4.4 | 12.0 | 8.9 | 22.4 | 20.5 | 7.03 | 1.69 |
| DP4 15% reserve, deploy all at NIFTY -20% | 18.8 | 15.6 | 21.2 | -11.9 | -4.6 | 12.5 | 9.2 | 23.5 | 21.2 | 7.35 | 1.41 |
| DP5 15% reserve, deploy at NIFTY -5/-10/-15% | 18.8 | 15.1 | 21.8 | -12.3 | -5.7 | 13.0 | 8.9 | 23.4 | 21.7 | 7.58 | 2.18 |
| DP6 No cash; half the gold into equity at NIFTY -20% | 20.3 | 15.8 | 24.0 | -14.2 | -7.4 | 14.3 | 9.2 | 26.0 | 23.5 | 8.49 | 1.43 |
| STRESS (MID 10 -8 pts/yr) O 40% MID 10 / 35% funds / 10% US / 15% gold | 16.0 | 11.3 | 19.9 | -16.4 | -10.7 | 14.2 | 5.7 | 21.5 | 19.6 | 6.65 | 0.74 |

## Assets (pre-tax, Jan 2015 to now)

| asset | from | %/yr | worst monthly fall | vol |
|---|---|---|---|---|
| N50 | 2014-12-31 | 10.9 | -29.4 | 16.3 |
| MID | 2014-12-31 | 17.6 | -28.0 | 18.1 |
| SMALL | 2014-12-31 | 19.4 | -41.6 | 21.3 |
| FLEXI | 2014-12-31 | 15.3 | -26.5 | 14.7 |
| US | 2014-12-31 | 15.9 | -17.2 | 14.4 |
| GOLD | 2015-01-31 | 12.4 | -22.2 | 15.2 |
| SILVER | 2014-12-31 | 12.5 | -52.9 | 29.7 |
| DEBT | 2014-12-31 | 7.3 | -0.1 | 0.9 |
| LIQ | 2014-12-31 | 6.3 | 0.0 | 0.5 |
| ARB | 2014-12-31 | 6.6 | -0.3 | 0.7 |
| MID10 | 2015-01-31 | 26.1 | -23.7 | 22.4 |
| MID10H | 2015-01-31 | 16.5 | -29.5 | 22.2 |

## Monthly return correlations

```
         N50   MID  SMALL  FLEXI    US  GOLD  SILVER  DEBT   LIQ   ARB  MID10  MID10H
N50     1.00  0.87   0.79   0.94  0.36 -0.12    0.06  0.11 -0.06 -0.13   0.52    0.52
MID     0.87  1.00   0.95   0.91  0.28 -0.15    0.03  0.14 -0.06 -0.13   0.67    0.67
SMALL   0.79  0.95   1.00   0.87  0.27 -0.15    0.03  0.08 -0.12 -0.19   0.68    0.68
FLEXI   0.94  0.91   0.87   1.00  0.44 -0.11    0.08  0.11 -0.09 -0.14   0.59    0.59
US      0.36  0.28   0.27   0.44  1.00  0.10    0.23 -0.06 -0.05 -0.20   0.20    0.20
GOLD   -0.12 -0.15  -0.15  -0.11  0.10  1.00    0.64 -0.08 -0.01 -0.12  -0.10   -0.10
SILVER  0.06  0.03   0.03   0.08  0.23  0.64    1.00  0.10 -0.04 -0.10   0.07    0.07
DEBT    0.11  0.14   0.08   0.11 -0.06 -0.08    0.10  1.00  0.45  0.33   0.02    0.01
LIQ    -0.06 -0.06  -0.12  -0.09 -0.05 -0.01   -0.04  0.45  1.00  0.60  -0.22   -0.22
ARB    -0.13 -0.13  -0.19  -0.14 -0.20 -0.12   -0.10  0.33  0.60  1.00  -0.23   -0.24
MID10   0.52  0.67   0.68   0.59  0.20 -0.10    0.07  0.02 -0.22 -0.23   1.00    1.00
MID10H  0.52  0.67   0.68   0.59  0.20 -0.10    0.07  0.01 -0.22 -0.24   1.00    1.00
```

## Sources

```
{
 "nifty50": "UTI Nifty 50 Index Fund - Direct Plan - Growth (120716, from 2013-01-02)",
 "hdfc_mid": "HDFC Mid Cap Fund - Direct Plan - Growth Option (118989, from 2013-01-01)",
 "inv_mid": "Invesco India Mid Cap Fund - Direct Plan - Growth (120403, from 2013-01-02)",
 "small": "Nippon India Small Cap Fund - Direct Plan - Growth Option (118778, from 2013-01-02)",
 "hdfc_flexi": "HDFC Flexi Cap Fund - Direct Plan - Growth Option (118955, from 2013-01-01)",
 "ppfas": "Parag Parikh Flexi Cap Fund - Direct Plan - Growth (122639, from 2013-05-28)",
 "debt": "HDFC Ultra Short to Short Term Fund - Direct Plan - Growth Option (118942, from 2013-01-01)",
 "goldfund": "HDFC Gold ETF Fund of Fund - Direct Plan - Growth Option (119132, from 2013-01-01)",
 "liquid": "HDFC Liquid Fund - Direct Plan - Growth Option (119091, from 2012-12-31)",
 "arb": "Kotak Arbitrage Fund - Direct Plan - Growth (119771, from 2013-01-07)",
 "spy": "SPY",
 "silver_usd": "SI=F",
 "goldbees": "GOLDBEES.NS",
 "gold_usd": "GC=F"
}
```
