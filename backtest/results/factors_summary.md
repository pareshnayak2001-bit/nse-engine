
NIFTY 500 index: 11.2%/yr, worst fall -38.3%. Run took 827s.

| Variant | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | SuperTrend exits | tax paid Rs (on 10 L) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MID 10 live (two halves + 25% band) | 26.6 | 26.4 | 21.5 | 31.7 | -26.6 / -26.9 | -17.7 | 1.23 | 48.2 | 675 | 84 | 1,752,799 |
| Volume expansion filter (50d avg value >= 200d) | 25.4 | 24.9 | 20.2 | 30.8 | -28.8 / -29.3 | -16.8 | 1.18 | 48.9 | 759 | 83 | 1,565,299 |
| Volume expansion blend (+0.5 z of 20d/120d value) | 25.0 | 25.0 | 21.4 | 28.8 | -28.3 / -28.8 | -16.0 | 1.12 | 47.2 | 792 | 63 | 1,537,747 |
| Delivery % rising filter (20d >= 120d) | 17.7 | 16.9 | 11.1 | 24.6 | -31.8 / -32.2 | -21.5 | 0.97 | 48.3 | 922 | 134 | 717,679 |
| Delivery % rising blend (+0.5 z of 20d-120d) | 24.3 | 24.1 | 17.7 | 31.0 | -29.0 / -30.8 | -20.4 | 1.21 | 48.1 | 712 | 105 | 1,401,734 |
| High delivery % blend (+0.5 z of 20d level) | 26.4 | 25.8 | 20.5 | 32.4 | -27.4 / -28.3 | -15.5 | 1.33 | 48.4 | 641 | 75 | 1,724,683 |
| Split/bonus in last 6 months first | 23.4 | 22.1 | 19.3 | 27.5 | -29.5 / -30.8 | -23.4 | 1.15 | 47.6 | 686 | 97 | 1,263,034 |

Volume expansion filter (50d avg value >= 200d): 1.3 of the top 10 differ on an average signal day
Volume expansion blend (+0.5 z of 20d/120d value): 2.9 of the top 10 differ on an average signal day
Delivery % rising filter (20d >= 120d): 5.4 of the top 10 differ on an average signal day
Delivery % rising blend (+0.5 z of 20d-120d): 3.0 of the top 10 differ on an average signal day
High delivery % blend (+0.5 z of 20d level): 2.8 of the top 10 differ on an average signal day
Split/bonus in last 6 months first: 1.5 of the top 10 differ on an average signal day

Today's top 10: MID 10 live (two halves + 25% band): SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX; Volume expansion filter (50d avg value >= 200d): SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX; Volume expansion blend (+0.5 z of 20d/120d value): SBC, WELSPUNLIV, GREAVESCOT, TFCILTD, PVRINOX, SAILIFE, SANSERA, GLENMARK, SONACOMS, SHADOWFAX; Delivery % rising filter (20d >= 120d): TFCILTD, SANSERA, WELCORP, SONACOMS, GLAND, PVRINOX, SHADOWFAX, AEGISLOG, SOUTHBANK, PPLPHARMA; Delivery % rising blend (+0.5 z of 20d-120d): SBC, SANSERA, TFCILTD, SONACOMS, WELCORP, PVRINOX, AEGISLOG, GLAND, SHADOWFAX, SOUTHBANK; High delivery % blend (+0.5 z of 20d level): SBC, SANSERA, TFCILTD, GLAND, SONACOMS, PVRINOX, WELCORP, CPPLUS, SHADOWFAX, TORNTPHARM; Split/bonus in last 6 months first: SBC, TFCILTD, SANSERA, WELCORP, SAILIFE, WELSPUNLIV, SONACOMS, CPPLUS, GLAND, PVRINOX
##[group]Run if ls backtest/results/factors_summary.md; then cat backtest/results/factors_summary.md >> "$GITHUB_STEP_SUMMARY"; fi
[36;1mif ls backtest/results/factors_summary.md; then cat backtest/results/factors_summary.md >> "$GITHUB_STEP_SUMMARY"; fi[0m
shell: /usr/bin/bash -e {0}
