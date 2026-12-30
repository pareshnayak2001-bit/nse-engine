# Backtest on all NSE stocks, 2000 to 2026 (30 Dec 2026)

Question: does anything beat the live system when every NSE stock (delisted ones included) is tested over 26 years?

**Verdict: the live MID 10 rule holds up, one new rule did better, and luck is not ruled out for it. Real money stays as it is; the new rule runs on paper as POWER 8.**

All returns are per year, after costs (0.3% a side, 0.5% before 2013) and Indian capital-gains tax. Signal at one close, trade at the next.

| | MID 10 (live) | POWER 8 (paper) |
|---|---|---|
| 2000-2026, average of 10 start-day pairs | 24.9% | 29.1% |
| Range across start days | 24.0 to 26.7 | 27.1 to 32.0 |
| 2000-2012 | 20.7% | 22.7% |
| 2013-2026 | 28.8% | 35.4% |
| Worst fall | -37.7% | -34.6% |
| Costs doubled / tripled | 19.0 / 13.9 | 23.5 / 18.5 |
| Filled one day later | 23.5% | 27.7% |

2000-2012 was not used when MID 10 was designed, so that row is a fair test of it.

**POWER 8**: size rank 101-500, at least Rs 5 Cr a day, the usual trend filter, ranked by momentum percentile + percentile of (price / value-weighted average price of the last 252 days). Top 8, keep while in the top 24. Same weekly SuperTrend exit, breadth and crash rules, gold and 25% band as MID 10.

## Reasons for doubt
- 674 versions were tried. White's reality check gives p = 0.54: a best result this far ahead of MID 10 is what luck alone would often give.
- Switching each year to the recent best version lost to staying put (20.9 / 22.5 against 25.3 / 24.5).
- 2020 alone (+186%) drives part of the lead. POWER 8 was behind MID 10 in 2024 and 2026.
- Only stocks at Rs 10 Cr a day or more: 26.6%.
- It moves with MID 10 (daily correlation 0.93), so it does not spread risk.
- For it: ahead in all 4 eras and in 88% of 3-year windows; nearby settings (6 to 12 stocks) give a smooth 25.3 to 28.6; rules chosen on one era mostly beat MID 10 in the other.

## What did not help
Low volatility, low beta, seasonality, overnight or intraday momentum, low skew, illiquid stocks, nearness to the 52-week high, volatility-scaled exposure (22.5-24.4), NIFTY weekly SuperTrend to gold (12.9), residual momentum alone (22.6-23.6), large caps (14.9), 20 or 30 stocks (20.6 / 18.3), no market rule (23.0, worst fall -50%).

Not tested: GROWTH 10 (needs company results; free history is too short) and scaled turnover (no free share counts before 2024).

## Data limits
- Adjusted for splits and bonuses, not dividends. NSE lists these from 2010; before that they are inferred from the price jump.
- A delisted stock is sold at its last traded price.
- `ctx.py` uses `state/nifty_pe.csv` (copy it to the lab folder) and `backtest/crash_data/`.

## Run it
Set `LAB_DIR` to a folder with about 3 GB free, then `pip install -r requirements.txt` and run in this order:
`fetch.py`, `fetchbc.py`, `panel.py`, `feats.py`, `ctx.py`, `exp1.py`, `exp2.py`, `exp3.py`, `days20.py`, `luck.py`, `stress.py`.
- `export_lab.py <file>` writes `lab/history.bin.gz` for the app's Strategy Lab.
- `valid.py` compares the engine's POWER 8 list with the research list; `smoke_power8.py` runs the paper book in a temporary folder.
- `results/` holds every version tried.
