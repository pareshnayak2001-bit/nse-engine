# MID 10 free order-flow test (F&O OI, FII positions, PCR) (2015-01-01 to 2026-12-04; two-half MID 10 + 25% band, SuperTrend exit, two-step gold; after tax, delisted included, 2 pairs of halves)

NIFTY 500 index: 11.2%/yr, worst fall -38.3%. Run took 1337s.

| Variant | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | SuperTrend exits | tax paid Rs (on 10 L) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 live (two halves + 25% band) | 26.6 | 26.4 | 21.5 | 31.7 | -26.6 / -26.9 | -17.7 | 1.23 | 48.2 | 675 | 84 | 1,752,799 |
| Skip short build-up (price down, futures OI up >10%) | 26.9 | 26.3 | 22.0 | 31.9 | -27.5 / -27.6 | -18.0 | 1.24 | 48.1 | 688 | 79 | 1,805,487 |
| Skip short-covering rallies (price up, OI down >10%) | 26.9 | 25.8 | 21.0 | 32.9 | -26.8 / -27.2 | -19.2 | 1.24 | 48.3 | 699 | 82 | 1,723,356 |
| Long build-up first (price up, OI up >10%, within top 20) | 26.3 | 26.2 | 20.7 | 32.0 | -27.6 / -27.7 | -20.1 | 1.24 | 48.3 | 692 | 82 | 1,794,600 |
| Breadth rule + FII index-futures long share <30% -> half gold | 27.1 | 26.5 | 22.6 | 31.6 | -26.7 / -27.6 | -19.3 | 1.27 | 46.3 | 690 | 82 | 1,618,250 |
| Breadth rule + NIFTY put/call OI ratio <0.8 -> half gold | 25.1 | 24.6 | 20.0 | 30.5 | -30.8 / -31.4 | -17.0 | 1.19 | 46.6 | 723 | 82 | 1,427,860 |

Skip short build-up (price down, futures OI up >10%): 0.10 of the top 10 differ on an average signal day
Skip short-covering rallies (price up, OI down >10%): 0.37 of the top 10 differ on an average signal day
Long build-up first (price up, OI up >10%, within top 20): 0.65 of the top 10 differ on an average signal day

## What happened next (info)

MID 10 top-10 picks by 20-day OI state, next 21 trading days:

                count   mean  median  <lambda_0>
cat                                             
flat_oi           173  0.011   0.009       0.549
long_buildup       77  0.007  -0.003       0.494
long_unwinding     28  0.024   0.022       0.607
not F&O          1824  0.026   0.013       0.541
short_buildup      30  0.010  -0.001       0.500
short_covering     81  0.017   0.022       0.667

FII index-futures long share (5-day avg, 3000 days) -> NIFTY next 21 days: lowest 0.07-0.26: +0.3% avg, up 60%; low 0.26-0.47: +1.2% avg, up 62%; mid 0.47-0.57: +1.3% avg, up 64%; high 0.57-0.68: +1.0% avg, up 60%; highest 0.68-0.92: +0.8% avg, up 61%
NIFTY put/call OI ratio (5-day avg, 3000 days) -> NIFTY next 21 days: lowest 0.71-0.92: +0.7% avg, up 54%; low 0.92-1.02: +0.2% avg, up 54%; mid 1.02-1.13: +1.2% avg, up 66%; high 1.13-1.34: +1.2% avg, up 68%; highest 1.34-1.85: +1.2% avg, up 66%

Today's top 10: MID 10 live (two halves + 25% band): SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX; Skip short build-up (price down, futures OI up >10%): SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX; Skip short-covering rallies (price up, OI down >10%): SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX; Long build-up first (price up, OI up >10%, within top 20): BOSCHLTD, NYKAA, MAHABANK, SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS; Breadth rule + FII index-futures long share <30% -> half gold: SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX; Breadth rule + NIFTY put/call OI ratio <0.8 -> half gold: SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX
