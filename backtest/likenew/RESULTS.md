# Result (1 Jan 2027): the rule FAILED, no live change
452 IPOs from Mar 2016 to Dec 2026 that traded Rs 10 Cr a day or more (INDOMIM and NSE Ltd left out).
- Test 1 FAIL: strong price + good business led NIFTY 500 by 5.6 points after 6 months, t 1.6 (needed 2), and by less than strong price alone (8.4, t 3.0).
  After 12 months, of 102 shares: 11 doubled, 51 lost money, 20 fell 30% or more.
- Test 2 FAIL: 50/50 split 33.2% a year here; with up to four 5% slices 32.4% (strong price 32.6, good business 31.9). Lower in both halves for the main rule.
  Not more than 1 of 16 reruns with 15% of shares left out beat the split.
- The live books already get such shares after 126 trading days: SHADOWFAX (MID 10), CPPLUS (both), RUBICON (GROWTH 10) on 1 Jan 2027.
Notes: accounts used 90 days after year end (stricter than the prospectus wording in RULES.md, so nothing is known early). NSE's list of past issues starts
in 2016, so 2015 is not covered. 3 issues that reached NSE late or had no usable match left out. Split series = crashtest_nav.csv, one start date, tax simplified.
Run: backtest/lab fetch.py + fetchbc.py (into ~/lab), ipos.py (NSE past issues JSON saved as /tmp/w/past_issues.json), pages.py, prep.py, test.py, money.py, today.py.
scr.py = Screener page reader from the project's stock-research/tools.

    IPOs seen 452 with no usable accounts 2 2016-03-23 2026-12-16
    
    All, first look (1 month+) shares 452
       63d n=398 avg    3.8 median   -0.9 | lead avg    1.3 (t  0.7) median   -4.0 ahead  42% | to2020    8.4 (n61) 2021+   -0.0 (n337) | up50   7% down30   6%
      126d n=381 avg    9.9 median    1.5 | lead avg    5.3 (t  2.0) median   -3.4 ahead  45% | to2020   15.4 (n61) 2021+    3.4 (n320) | up50  14% down30  13%
      250d n=345 avg   15.2 median   -1.7 | lead avg    4.3 (t  1.2) median   -8.9 ahead  41% | to2020   23.2 (n61) 2021+    0.2 (n284) | up50  19% down30  22%
    
    All, at 2 months shares 388
       63d n=346 avg    5.0 median    0.2 | lead avg    2.6 (t  1.6) median   -1.6 ahead  45% | to2020   10.1 (n49) 2021+    1.4 (n297) | up50   6% down30   6%
      126d n=336 avg    9.1 median   -0.5 | lead avg    4.3 (t  1.7) median   -4.5 ahead  42% | to2020   14.2 (n49) 2021+    2.6 (n287) | up50  13% down30  11%
      250d n=296 avg   13.8 median   -6.7 | lead avg    3.6 (t  1.0) median  -12.2 ahead  39% | to2020   19.6 (n49) 2021+    0.4 (n247) | up50  19% down30  19%
    
    STRENGTH shares 243
       63d n=221 avg    7.6 median    4.2 | lead avg    4.9 (t  2.8) median    1.2 ahead  51% | to2020    7.9 (n35) 2021+    4.3 (n186) | up50   7% down30   4%
      126d n=211 avg   12.8 median    2.5 | lead avg    8.4 (t  3.0) median   -1.1 ahead  49% | to2020   16.1 (n35) 2021+    6.8 (n176) | up50  18% down30   9%
      250d n=185 avg   22.2 median    4.5 | lead avg   11.1 (t  2.7) median   -4.7 ahead  49% | to2020   21.8 (n35) 2021+    8.7 (n150) | up50  25% down30  19%
    
    GOOD BUSINESS shares 245
       63d n=218 avg    6.6 median    1.7 | lead avg    3.7 (t  1.5) median   -3.0 ahead  46% | to2020   10.6 (n34) 2021+    2.4 (n184) | up50   9% down30   5%
      126d n=209 avg   12.4 median    3.5 | lead avg    7.3 (t  2.3) median   -2.7 ahead  46% | to2020   21.5 (n34) 2021+    4.5 (n175) | up50  15% down30  11%
      250d n=193 avg   19.3 median    2.5 | lead avg    7.7 (t  1.8) median   -5.0 ahead  45% | to2020   28.7 (n34) 2021+    3.3 (n159) | up50  21% down30  19%
    
    BOTH shares 132
       63d n=122 avg    7.7 median    4.5 | lead avg    4.6 (t  2.0) median    1.3 ahead  53% | to2020    7.4 (n20) 2021+    4.1 (n102) | up50   7% down30   3%
      126d n=117 avg   10.2 median   -2.4 | lead avg    5.6 (t  1.6) median   -3.2 ahead  45% | to2020    9.7 (n20) 2021+    4.8 (n97) | up50  15% down30   7%
      250d n=102 avg   18.9 median   -0.4 | lead avg    6.8 (t  1.1) median  -10.8 ahead  44% | to2020   12.3 (n20) 2021+    5.5 (n82) | up50  24% down30  20%
    
    STRENGTH, not good business shares 136
       63d n=124 avg    7.9 median    4.4 | lead avg    5.5 (t  2.6) median   -0.1 ahead  49% | to2020    9.2 (n16) 2021+    4.9 (n108) | up50   8% down30   4%
      126d n=115 avg   13.3 median    4.7 | lead avg    9.1 (t  2.7) median    0.4 ahead  51% | to2020   23.6 (n16) 2021+    6.7 (n99) | up50  19% down30  10%
      250d n=104 avg   21.4 median    5.1 | lead avg   11.0 (t  1.8) median    0.8 ahead  51% | to2020   36.1 (n16) 2021+    6.4 (n88) | up50  23% down30  19%
    50/50 split         [33.2, 30.3, 35.4, -27.6] (a year, to 2020, 2021 on, worst fall)
    + BOTH             [32.4, 29.7, 34.4, -28.0] trades 64 win 53% avg 14.0% held 2.9 | without CPPLUS: [31.9, 29.7, 33.5, -28.0]
    + STRENGTH         [32.6, 28.7, 35.5, -30.7] trades 75 win 57% avg 17.5% held 3.4 | without RUBICON: [32.5, 28.7, 35.3, -30.7]
    + GOOD BUSINESS    [31.9, 28.3, 34.6, -27.3] trades 75 win 55% avg 16.4% held 3.5 | without RUBICON: [31.3, 28.3, 33.5, -27.3]
    BOTH, 15% of shares left out x16: mean [ 32.4  29.9  34.1 -28.1] ahead of split 1 both halves 0
    BOTH bought 5 days later [32.4, 30.0, 34.2, -27.5] double cost [32.1, 29.5, 34.1, -28.0]
                 s      r      v
    63    UTLSOLAR -0.368 -0.320
    56    EPACKPEB -0.455 -0.308
    48    GALAPREC -0.372 -0.246
    58  SHRINGARMS -0.303 -0.198
    57  EUROPRATIK -0.261 -0.177
    22  STOVEKRAFT -0.426 -0.145 
                  s      r      v
    42      NETWEB  0.412  0.232
    51   INTERARCH  0.368  0.243
    61  ATLANTAELE  0.526  0.317
    55      QPOWER  0.556  0.340
    17  HAPPSTMNDS  1.619  0.340
    37      KAYNES  1.565  0.467
    62     RUBICON  1.106  0.734
    60      CPPLUS  1.410  0.961
    no shares = split? [33.2, 30.3, 35.4, -27.6]
    BOTH 12m done 102 doubled 11 up50 24 down 51 down30 20 behind NIFTY500 57
                   s       date  f250
    2676  OSWALPUMPS 2025-08-22 -0.65
    4762    JNKINDIA 2024-06-21 -0.58
    6151  UTKARSHBNK 2024-01-12 -0.51
    4851       MUKKA 2024-07-26 -0.45
    9428    CAPACITE 2017-12-01 -0.44
    9779         DBL 2017-05-19  1.36
    6438    KFINTECH 2023-08-25  1.37
    2880      QPOWER 2025-05-30  1.40
    2370      CPPLUS 2025-09-05  1.82
    6180       SENCO 2023-09-15  2.06
    6548      KAYNES 2023-02-24  2.67
    STRENGTH 12m 185 doubled 21 down 86
    today 2027-01-01
    MKJEWELS    days  39 since d5    21% off high   0.0% Cr/day    16 price 207 {'ok': 1.0, 'np': 52.0, 'g': 178.3, 'roe': 31.0} <-- BOTH 
    TONBO       days  47 since d5    36% off high  -6.2% Cr/day   109 price 1780 {'ok': 0.0, 'np': 51.0, 'g': 55.2, 'roe': 9.2}  
    ZETWERK     days  47 since d5    49% off high  -2.5% Cr/day    67 price 244 {'ok': 0.0, 'np': -1606.0, 'g': 11.6, 'roe': nan}  
    SMT         days  47 since d5    46% off high   0.0% Cr/day    25 price 678 {'ok': 0.0, 'np': 69.0, 'g': 15.1, 'roe': 9.9}  
    RENTOMOJO   days  71 since d5    32% off high  -2.7% Cr/day    48 price 660 {'ok': 1.0, 'np': 104.0, 'g': 47.3, 'roe': 35.3} <-- BOTH 
    SYMBIOTEC   days  82 since d5    67% off high   0.0% Cr/day    53 price 1826 {'ok': 0.0, 'np': 110.0, 'g': 15.3, 'roe': 9.6}  
    MILKYMIST   days  92 since d5    65% off high  -8.6% Cr/day    32 price 334 {'ok': 1.0, 'np': 127.0, 'g': 31.0, 'roe': 27.4} <-- BOTH 
    MOLBIO      days  93 since d5    21% off high  -7.5% Cr/day    27 price 1456 {'ok': 0.0, 'np': 164.0, 'g': 64.1, 'roe': 14.0}  
    DHOOTTRANS  days  93 since d5    30% off high  -3.1% Cr/day    65 price 1879 {'ok': 1.0, 'np': 397.0, 'g': 30.8, 'roe': 16.3} <-- BOTH 
    INDOMIM     days 105 since d5    82% off high  -0.8% Cr/day    95 price 1596 {'ok': 1.0, 'np': 534.0, 'g': 15.1, 'roe': 18.9} <-- BOTH 
    SEDEMAC     days 199 since d5   141% off high  -3.8% Cr/day    29 price 3687 {'ok': 1.0, 'np': 104.0, 'g': 35.7, 'roe': 23.2} <-- BOTH 
    SHADOWFAX   days 228 since d5   170% off high  -6.3% Cr/day    63 price 314 {'ok': 0.0, 'np': 112.0, 'g': 43.7, 'roe': 6.4}  
    AMAGI       days 232 since d5    68% off high  -9.5% Cr/day    17 price 611 {'ok': 0.0, 'np': 72.0, 'g': 30.3, 'roe': 4.1}  
