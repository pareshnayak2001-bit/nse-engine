# 🏹 NITIN 9 swing book: backtest and fair tuning (after costs and tax)

Jan 2015 to 2026-12-08, NSE data incl. delisted stocks (2559 stocks), Rs 10 lakh, 0.2% costs per side, STCG tax. 52 versions tried. Run 09 Dec 2026.

Chosen on 2015-20 (score = %/yr + 0.25 x worst fall), checked on 2021-23 among the top 5, 2024-now is the untouched final test.

## Plain vs picked

| Version | 2015-20 %/yr | fall | 2021-23 %/yr | fall | 2024-now %/yr | fall | whole %/yr | worst fall | worst year | trades/yr | win | avg win / loss R | breakeven exits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTY 500 (price, no tax) | 9.2 | -38.3 | 19.1 | -18.5 | 7.8 | -18.8 | 11.3 | -38.3 | -3.4 | 0 | – | nan / nan | – |
| Plain Nitin-style: both/loose gap · sector≥0.6 · stop≤8% · risk 0.50% · max 9 · max 20%/stock · BE 1.0R · add 1.5R · exit ma20 · time 0 · cool 0 | -0.2 | -41.2 | 16.5 | -37.1 | -14.5 | -49.2 | -0.1 | -49.2 | -23.3 | 131 | 42.4 | 1.28 / -0.80 | 24.7 |
| ⭐ Picked: tight/loose gap · sector≥0 · stop≤8% · risk 0.75% · max 9 · max 30%/stock · BE 1.5R · add 1.5R · exit ma50 · time 20 · cool 10 | 31.3 | -30.6 | 26.2 | -33.2 | -8.1 | -44.7 | 19.3 | -44.7 | -16.1 | 61 | 42.8 | 2.75 / -0.90 | 22.8 |

For comparison (whole period, other test files): live MID 10 26.6%/yr, GROWTH 10 32.4%/yr, Tight (Manas) 19.5%/yr (-35% fall).

## Top 5 on 2015-20 (the pick is the best of these on 2021-23)

| Version | 2015-20 %/yr | fall | 2021-23 %/yr | fall | 2024-now %/yr | fall | whole %/yr | worst fall | worst year | trades/yr | win | avg win / loss R | breakeven exits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tight/loose gap · sector≥0 · stop≤8% · risk 0.75% · max 9 · max 30%/stock · BE 1.5R · add 1.5R · exit ma50 · time 20 · cool 10 | 31.3 | -30.6 | 26.2 | -33.2 | -8.1 | -44.7 | 19.3 | -44.7 | -16.1 | 61 | 42.8 | 2.75 / -0.90 | 22.8 |
| tight/strict gap · sector≥0 · stop≤8% · risk 0.75% · max 9 · max 30%/stock · BE 1.5R · add 1.5R · exit ma50 · time 20 · cool 10 | 31.3 | -30.6 | 26.2 | -33.2 | -8.1 | -44.7 | 19.3 | -44.7 | -16.1 | 61 | 42.8 | 2.75 / -0.90 | 22.8 |
| tight/loose gap · sector≥0 · stop≤12% · risk 0.75% · max 9 · max 30%/stock · BE 1.5R · add 1.5R · exit ma50 · time 20 · cool 10 | 31.3 | -30.6 | 26.2 | -33.2 | -8.1 | -44.7 | 19.3 | -44.7 | -16.1 | 61 | 42.8 | 2.75 / -0.90 | 22.8 |
| tight/loose gap · sector≥0 · stop≤8% · risk 0.75% · max 9 · max 30%/stock · BE 1.5R · add 1.5R · exit ma50 · time 20 · cool 30 | 30.9 | -29.5 | 25.7 | -32.5 | -10.5 | -46.5 | 18.2 | -46.5 | -21.5 | 59 | 42.1 | 3.05 / -0.90 | 22.2 |
| tight/loose gap · sector≥0 · stop≤8% · risk 1.00% · max 9 · max 30%/stock · BE 1.5R · add 1.5R · exit ma50 · time 20 · cool 10 | 30.5 | -29.0 | 12.3 | -36.3 | -7.6 | -47.3 | 15.6 | -47.3 | -20.3 | 56 | 42.9 | 2.46 / -0.90 | 24.6 |

## What each setting did (one change from the pick, whole period)

| Setting | value | whole %/yr | worst fall | 2015-20 | 2021-23 | 2024-now |
|---|---|---|---|---|---|---|
| setups | both | 9.0 | -45.6 | 11.6 | 17.4 | -4.6 |
| setups | tight ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| setups | ep | 6.2 | -48.5 | -1.2 | 27.1 | 2.1 |
| ep | loose ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| ep | strict | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| sector | 0 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| sector | 0.5 | 15.2 | -54.9 | 27.0 | 26.0 | -14.2 |
| sector | 0.7 | 10.4 | -52.5 | 20.2 | 21.8 | -16.2 |
| stopmax | 0.05 | 11.7 | -40.2 | 15.5 | 25.2 | -7.6 |
| stopmax | 0.08 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| stopmax | 0.12 | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| risk | 0.0025 | 11.1 | -24.1 | 12.0 | 21.2 | -0.2 |
| risk | 0.005 | 17.4 | -40.2 | 23.0 | 32.4 | -6.1 |
| risk | 0.0075 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| risk | 0.01 | 15.6 | -47.3 | 30.5 | 12.3 | -7.6 |
| maxpos | 5 | 18.7 | -38.4 | 28.5 | 18.7 | -0.1 |
| maxpos | 7 | 18.0 | -40.5 | 29.5 | 20.7 | -5.4 |
| maxpos | 9 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| mw | 0.15 | 16.6 | -37.8 | 21.2 | 30.5 | -4.5 |
| mw | 0.2 | 17.5 | -40.4 | 25.0 | 26.8 | -5.0 |
| mw | 0.3 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| be | 0 | 15.8 | -44.2 | 27.3 | 20.8 | -9.5 |
| be | 1.0 | 16.5 | -57.8 | 27.5 | 29.6 | -13.3 |
| be | 1.5 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| be | 2.0 | 15.6 | -36.9 | 26.3 | 19.3 | -7.3 |
| pyr | 0 | 17.9 | -37.0 | 23.5 | 30.2 | -3.7 |
| pyr | 1.5 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| pyr | 2.5 | 16.6 | -42.4 | 27.2 | 21.2 | -6.9 |
| exit | ma20 | 13.7 | -44.2 | 20.6 | 30.6 | -12.5 |
| exit | e21 | 16.1 | -43.5 | 22.5 | 30.9 | -7.9 |
| exit | e10 | 8.1 | -41.8 | 12.9 | 20.7 | -11.7 |
| exit | ma50 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| tstop | 0 | 18.0 | -45.6 | 28.8 | 26.0 | -8.3 |
| tstop | 10 | 16.9 | -35.1 | 26.4 | 20.1 | -3.7 |
| tstop | 20 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| cool | 0 | 19.4 | -40.9 | 30.2 | 26.4 | -6.3 |
| cool | 10 ⭐ | 19.3 | -44.7 | 31.3 | 26.2 | -8.1 |
| cool | 30 | 18.2 | -46.5 | 30.9 | 25.7 | -10.5 |

## Picked version by year

| Year | picked | plain | NIFTY 500 |
|---|---|---|---|
| 2015 | 23.3 | 8.9 | -0.9 |
| 2016 | 2.6 | -18.5 | 3.8 |
| 2017 | 186.9 | 9.9 | 35.9 |
| 2018 | -8.9 | -8.8 | -3.4 |
| 2019 | 1.3 | -14.0 | 7.7 |
| 2020 | 52.7 | 28.7 | 16.7 |
| 2021 | 65.1 | 24.3 | 30.2 |
| 2022 | -15.9 | -11.9 | 3.0 |
| 2023 | 45.8 | 43.9 | 25.8 |
| 2024 | -11.2 | -21.6 | 15.2 |
| 2025 | -16.1 | -23.3 | 6.7 |
| 2026 | 6.4 | 6.0 | 1.5 |

## Picked version: trades by set-up type

| Type | trades | win | avg R |
|---|---|---|---|
| TIGHT | 727 | 43% | 0.66 |

Versions tried in total (incl. the one-change table): 52.
