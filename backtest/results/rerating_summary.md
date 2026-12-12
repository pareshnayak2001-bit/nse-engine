# 🔄 PE re-rating after EPS growth (2016-09-01 to 2026-12-11)

Chart TTM EPS for 710 stocks (each point used 60 days after its date). Run took 9402s.

## 1) Event study: each signal, forward return before costs (one event per stock per 3 months; "vs all" = minus the average of all liquid stocks with EPS data that day)

| Group | part | events | 1M | 3M | 6M | 6M median | 1M vs all | 3M vs all | 6M vs all | 6M beat all | 6M vs NIFTY 500 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 🔄 Re-rating, P/E +10% in a month | all | 2223 | 1.9 | 7.0 | 11.8 | 4.1 | 0.2 | 1.6 | 2.7 | 42.8 | 7.2 |
| 🔄 Re-rating, P/E +10% in a month | 2017-20 | 477 | 1.4 | 4.2 | 6.6 | -2.2 | 0.1 | 0.3 | 1.8 | 42.1 | 2.4 |
| 🔄 Re-rating, P/E +10% in a month | 2021-now | 1746 | 2.0 | 7.7 | 13.4 | 5.4 | 0.2 | 2.0 | 2.9 | 43.0 | 8.6 |
| 🔄 Re-rating, P/E +15% in a month | all | 1596 | 2.3 | 8.0 | 13.0 | 5.2 | 0.4 | 2.1 | 3.3 | 43.0 | 7.9 |
| 🔄 Re-rating, P/E +15% in a month | 2017-20 | 345 | 1.5 | 6.9 | 8.8 | 1.3 | -0.0 | 1.3 | 1.6 | 41.2 | 3.1 |
| 🔄 Re-rating, P/E +15% in a month | 2021-now | 1251 | 2.5 | 8.3 | 14.3 | 5.9 | 0.5 | 2.4 | 3.9 | 43.6 | 9.4 |
| 🔄 Re-rating, P/E +20% in a month | all | 1112 | 2.6 | 9.0 | 14.7 | 6.4 | 0.6 | 2.7 | 4.6 | 44.7 | 9.3 |
| 🔄 Re-rating, P/E +20% in a month | 2017-20 | 257 | 1.1 | 8.1 | 10.6 | 5.6 | -0.9 | 0.8 | 0.7 | 40.9 | 3.3 |
| 🔄 Re-rating, P/E +20% in a month | 2021-now | 855 | 3.0 | 9.3 | 16.1 | 6.8 | 1.0 | 3.3 | 5.9 | 45.9 | 11.2 |
| 🔄 Re-rating +15% AND above 200-day avg | all | 1335 | 2.5 | 8.1 | 14.0 | 5.3 | 0.6 | 2.6 | 4.3 | 44.7 | 9.0 |
| 🔄 Re-rating +15% AND above 200-day avg | 2017-20 | 246 | 1.0 | 5.9 | 11.1 | 3.8 | -0.3 | 1.4 | 3.5 | 44.3 | 5.3 |
| 🔄 Re-rating +15% AND above 200-day avg | 2021-now | 1089 | 2.8 | 8.7 | 14.8 | 5.8 | 0.8 | 2.9 | 4.4 | 44.8 | 9.9 |
| Control: price +15% in a month, any history | all | 8879 | 1.9 | 7.0 | 13.7 | 5.9 | 0.1 | 1.0 | 1.7 | 42.6 | 6.9 |
| Control: price +15% in a month, any history | 2017-20 | 2862 | 0.9 | 5.4 | 13.0 | 5.1 | -0.3 | 0.7 | 1.5 | 43.0 | 4.4 |
| Control: price +15% in a month, any history | 2021-now | 6017 | 2.4 | 7.7 | 14.1 | 6.3 | 0.3 | 1.2 | 1.8 | 42.4 | 8.2 |
| Control: price +15% in a month, EPS growing (no compression needed) | all | 5280 | 2.1 | 6.9 | 13.1 | 5.0 | 0.4 | 1.5 | 2.5 | 43.1 | 7.2 |
| Control: price +15% in a month, EPS growing (no compression needed) | 2017-20 | 1366 | 0.1 | 4.1 | 9.6 | 0.4 | -0.8 | 0.2 | 0.9 | 42.3 | 2.6 |
| Control: price +15% in a month, EPS growing (no compression needed) | 2021-now | 3914 | 2.8 | 8.0 | 14.5 | 6.4 | 0.8 | 2.0 | 3.1 | 43.4 | 9.0 |
| Compression only (EPS up, P/E down 6 months), no jump yet | all | 4135 | 1.4 | 5.2 | 10.2 | 2.6 | 0.3 | 0.9 | 1.2 | 41.4 | 5.3 |
| Compression only (EPS up, P/E down 6 months), no jump yet | 2017-20 | 872 | 0.7 | 2.7 | 4.2 | -3.3 | 0.2 | 0.1 | -0.3 | 40.7 | -0.3 |
| Compression only (EPS up, P/E down 6 months), no jump yet | 2021-now | 3263 | 1.6 | 5.9 | 11.9 | 3.7 | 0.3 | 1.1 | 1.6 | 41.6 | 7.0 |
| EPS up / P/E down list (app, 8 Dec idea) | all | 4126 | 1.4 | 4.7 | 10.8 | 3.4 | 0.1 | 0.3 | 0.8 | 42.1 | 5.4 |
| EPS up / P/E down list (app, 8 Dec idea) | 2017-20 | 772 | 0.9 | 3.3 | 8.9 | -0.7 | 0.5 | 0.6 | 1.1 | 43.8 | 2.5 |
| EPS up / P/E down list (app, 8 Dec idea) | 2021-now | 3354 | 1.6 | 5.0 | 11.3 | 4.3 | 0.0 | 0.2 | 0.7 | 41.6 | 6.1 |

Main signal (+15%), 3M excess vs all by year: 2017: 0.8% (31), 2018: 2.7% (65), 2019: 0.1% (115), 2020: 1.7% (134), 2021: 3.9% (157), 2022: 2.8% (238), 2023: 2.8% (176), 2024: 1.3% (190), 2025: 2.1% (222), 2026: 1.8% (202)

## 2) Portfolios with the live MID 10 machinery (2017-01-01 to 2026-12-11, after tax; "2017-20" column = start to 2020)

NIFTY 500: 13.3%/yr, worst fall -38.3%.

| Variant | %/yr | worst start | 2017-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | avg stocks available at signal |
|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 live (mid caps) | 33.0 | 32.8 | 34.2 | 32.0 | -26.6 / -26.9 | -16.3 | 1.50 | 50.4 | 552 | 10.0 |
| GROWTH 10 live (top 50 mid+small, growers first) | 36.2 | 35.0 | 36.8 | 35.8 | -32.4 / -33.7 | -19.1 | 1.55 | 46.6 | 496 | 10.0 |
| Mid+small top 10, ONLY stocks with Screener EPS data (survivorship control) | 29.9 | 29.8 | 35.4 | 26.2 | -27.8 / -28.0 | -20.3 | 1.35 | 46.4 | 462 | 10.0 |
| 🔄 Re-rating (+15%, last 2 months) only, mid+small uptrend list, momentum order | 19.4 | 18.7 | 11.3 | 25.2 | -22.3 / -23.4 | -5.1 | 1.07 | 49.8 | 453 | 6.2 |
| 🔄 Re-rating (+10%) only, mid+small uptrend list | 21.5 | 21.4 | 13.6 | 27.2 | -23.9 / -25.6 | -8.0 | 1.14 | 49.0 | 493 | 7.0 |
| 🔄 Re-rating only, wider uptrend list (rank 101-750, Rs 3 Cr/day) | 20.8 | 19.7 | 12.2 | 26.9 | -23.5 / -24.9 | -3.7 | 1.10 | 47.2 | 466 | 6.6 |
| 🔄 Re-rating only, any trend (Rs 5 Cr/day, best 6M return/volatility) | 17.9 | 17.8 | 11.7 | 22.2 | -25.6 / -26.2 | -9.9 | 0.92 | 46.1 | 571 | 8.6 |
| Top 50 mid+small, re-rating first, rest fills | 31.5 | 30.0 | 36.8 | 27.9 | -28.4 / -30.3 | -15.3 | 1.38 | 47.5 | 541 | 10.0 |
| GROWTH 10 with re-rating as extra priority (growers+re-rating, growers, re-rating, rest) | 36.8 | 35.1 | 38.9 | 35.3 | -28.7 / -30.1 | -16.6 | 1.54 | 47.5 | 518 | 10.0 |
| GROWTH 10 WITHOUT re-rating stocks (does the signal already help?) | 32.6 | 31.5 | 35.4 | 30.7 | -32.8 / -33.1 | -22.8 | 1.44 | 46.9 | 520 | 10.0 |
| 🔄 Re-rating only, mid+small uptrend, top 20 | 14.5 | 14.5 | 10.8 | 17.0 | -21.7 / -21.8 | -4.8 | 1.01 | 48.9 | 656 | 8.3 |

Re-rating stocks (+15% in the last 2 months) at month-ends: in top 50 mid+small avg 3.5, in the whole mid+small uptrend list 10.6, any liquid stock 35.8.

## Caplin Point (CAPLIPOINT)

- Triggers at +10%: 2017-06-06, 2018-07-04, 2019-06-03, 2020-02-05, 2020-05-13, 2022-06-06, 2023-05-15, 2026-05-07
- Triggers at +15%: 2017-06-06, 2018-08-03, 2019-06-03, 2020-02-06, 2020-06-12, 2022-06-09, 2023-06-08, 2026-05-07
- P/E by quarter-end (close / TTM EPS known then): Mar22 19, Jun22 19, Sep22 19, Dec22 17, Mar23 14, Jun23 17, Sep23 21, Dec23 26, Mar24 24, Jun24 26, Sep24 32, Dec24 40, Mar25 31, Jun25 31, Sep25 28, Dec25 25, Mar26 19, Jun26 33, Sep26 32, Dec26 24
- TTM EPS by quarter-end: Mar22 37, Jun22 38, Sep22 40, Dec22 41, Mar23 44, Jun23 47, Sep23 50, Dec23 52, Mar24 55, Jun24 58, Sep24 60, Dec24 63, Mar25 65, Jun25 68, Sep25 71, Dec25 74, Mar26 77, Jun26 81, Sep26 84, Dec26 88

## Today: re-rating signal (+15%) in the last 2 months (64)

| Stock | signal day | P/E jump that month % | P/E now |
|---|---|---|---|
| AGIIL | 2026-12-11 | 16.7 | 42.4 |
| ARFIN | 2026-12-11 | 26.0 | 109.0 |
| ARIS | 2026-12-11 | 40.3 | 25.0 |
| EMUDHRA | 2026-12-11 | 53.7 | 40.2 |
| GREAVESCOT | 2026-12-11 | 55.2 | 80.0 |
| MTARTECH | 2026-12-11 | 23.3 | 160.8 |
| POLICYBZR | 2026-12-11 | 26.2 | 76.1 |
| AEGISVOPAK | 2026-12-10 | 22.9 | 113.1 |
| BANKINDIA | 2026-12-10 | 23.1 | 6.9 |
| FORCEMOT | 2026-12-10 | 28.6 | 29.5 |
| INDIGOPNTS | 2026-12-10 | 19.3 | 31.7 |
| ANGELONE | 2026-12-09 | 17.5 | 34.2 |
| ASAHIINDIA | 2026-12-09 | 18.1 | 69.8 |
| BANKBARODA | 2026-12-09 | 17.7 | 7.0 |
| GESHIP | 2026-12-09 | 20.8 | 6.0 |
| HONASA | 2026-12-09 | 18.4 | 67.9 |
| KMEW | 2026-12-08 | 15.2 | 66.2 |
| MAHABANK | 2026-12-08 | 17.6 | 10.9 |
| NAVINFLUOR | 2026-12-08 | 29.0 | 73.5 |
| BAJAJHLDNG | 2026-12-04 | 16.0 | 15.3 |
| CONFIPET | 2026-12-04 | 16.0 | 15.4 |
| DYNAMATECH | 2026-12-04 | 20.7 | 154.6 |
| ICICILIFE | 2026-12-04 | 15.5 | 41.3 |
| OBEROIRLTY | 2026-12-04 | 15.3 | 25.9 |
| PNB | 2026-12-04 | 23.3 | 7.9 |
| AJMERA | 2026-12-03 | 16.3 | 17.8 |
| BSE | 2026-12-03 | 16.9 | 58.7 |
| GLENMARK | 2026-12-03 | 23.1 | 27.3 |
| AVTNPL | 2026-12-02 | 18.6 | 19.1 |
| BHEL | 2026-12-02 | 15.2 | 62.1 |
| DIXON | 2026-12-02 | 19.9 | 40.2 |
| IXIGO | 2026-12-02 | 18.7 | 78.5 |
| KRBL | 2026-12-02 | 19.6 | 11.9 |
| MINDACORP | 2026-12-02 | 15.4 | 42.9 |
| CHOLAFIN | 2026-11-30 | 16.8 | 26.3 |
| GUJENERGY | 2026-11-30 | 15.9 | 8.8 |
| MCX | 2026-11-30 | 28.9 | 67.9 |
| PETRONET | 2026-11-30 | 17.6 | 12.3 |
| PHOENIXLTD | 2026-11-30 | 22.8 | 63.3 |
| APOLLOHOSP | 2026-11-27 | 17.2 | 63.5 |
| EXIDEIND | 2026-11-27 | 18.0 | 35.2 |
| LUMAXTECH | 2026-11-27 | 21.8 | 49.3 |
| PATANJALI | 2026-11-27 | 15.1 | 16.7 |
| APLLTD | 2026-11-26 | 32.9 | 27.0 |
| ENDURANCE | 2026-11-26 | 20.7 | 39.4 |
| ERIS | 2026-11-26 | 17.9 | 26.1 |
| KFINTECH | 2026-11-26 | 20.0 | 48.6 |
| LTF | 2026-11-26 | 17.4 | 21.0 |
| MANKIND | 2026-11-26 | 16.1 | 53.1 |
| ABCAPITAL | 2026-11-25 | 21.5 | 26.7 |
| ADANIENSOL | 2026-11-25 | 15.4 | 54.5 |
| ADANIGREEN | 2026-11-25 | 15.1 | 98.4 |
| ITCHOTELS | 2026-11-25 | 19.4 | 45.9 |
| LODHA | 2026-11-25 | 24.8 | 29.2 |
| NESTLEIND | 2026-11-25 | 15.6 | 67.0 |
| IGIL | 2026-11-23 | 22.1 | 33.6 |
| BANCOINDIA | 2026-11-13 | 15.3 | 23.7 |
| FIEMIND | 2026-11-13 | 23.4 | 21.1 |
| BSOFT | 2026-11-12 | 20.1 | 13.5 |
| JSWSTEEL | 2026-11-12 | 15.3 | 26.5 |
| FDC | 2026-11-11 | 19.1 | 18.3 |
| ACUTAAS | 2026-11-02 | 18.7 | 90.1 |
| HFCL | 2026-10-29 | 18.2 | 48.4 |
| GANDHAR | 2026-10-27 | 19.9 | 8.0 |
