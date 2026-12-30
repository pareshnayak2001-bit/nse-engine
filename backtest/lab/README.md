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

# When to leave stocks and funds (30 Dec 2026)

**Verdict: no exit rule and no quant sizing method beat holding a fixed mix. More gold, held all the time, cut the falls at no cost in return. Only the stock books should switch to gold, and they already do.**

Whole portfolio 2000-2026, today's tax on every sale (first in, first out), 1% exit load on funds inside a year, trades at the next close. Rule settings come from published work or the live book; none was tuned here.

| Stocks / funds / US / gold | A year | Worst fall | Worst year | Gold earns 4 pts less | Stock book earns 8 pts less |
|---|---|---|---|---|---|
| 40 / 35 / 10 / 15 (plan until 30 Dec 2026) | 18.2% | -37% | -25% | 17.5% | 14.1% |
| 40 / 25 / 10 / 25 (plan from 30 Dec 2026) | 18.4% | -31% | -17% | 17.3% | 14.3% |
| 40 / 15 / 10 / 35 | 18.5% | -25% | -8% | 16.9% | 14.4% |
| Best of 27 single-rule exits (half out when P/B is high) | 17.8% | -36% | -17% | | |
| Live breadth rule used on funds, to cash | 16.8% | -27% | -15% | | |
| Best of 8 quant methods (best 2 assets by 12-month return) | 16.4% | -27% | -12% | | |

- In 5-year windows, 40/25/10/25 had a smaller worst fall than the plan in 100% of them and a higher return in 47%. So the extra gold is protection, not extra return.
- Without any tax or cost the exit rules still only tie at best (16.9 to 19.0 against 18.7). Tax is not the main reason they fail; missed rebounds are.
- The same 7 exit rules on 16 countries' indexes since 1990 (`world.py`): the best one beat holding in 4 of 16. They do cut falls, by paying about 1 to 2 points a year.
- Sending only new money to gold when a rule says leave: no difference (19.0 either way).
- The live "half the gold into equity at NIFTY -20%" rule: 18.3% against 18.2%, but a worst fall of -40% against -37%. Its good 2015-2026 result rested on two events.

## Is the stock idea luck?
`fm.py` tests the ranking on every stock each month (Fama-MacBeth, Newey-West t), so nothing depends on which few were bought. The strict pass mark for a published factor is t = 3.
- Momentum, size rank 101-500: t = 3.1 (2000-12: 1.2, 2013-26: 4.2). Passes, though it was weak early.
- Holders in profit: 2.9 alone, 2.3 once momentum is counted. Not passed, so POWER 8 stays on paper.

## Limits
- The stock part is MID 10 alone; GROWTH 10 cannot be tested before about 2018.
- Funds = 40% NIFTY 50 + 60% NIFTY midcap index less fees (before Oct 2007: the 500 most-traded stocks, equal weight). Correlation with three real funds 2014-26: 0.96; those funds, picked with hindsight, earned more (21.5 against 15.9).
- Gold did unusually well in 2000-2026, hence the "gold earns 4 points less" column.

Run: `whole.py check`, `alloc.py`, `alloc2.py`, `world.py`, `epis.py`; `export_where.py <file>` writes the app's `where/data.js`.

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
