# Very small and low-priced shares like NELCAST and SYNCOMF (2 Jan 2027, research only)

**Verdict: no live change.** No version met the pass mark fixed in RULES.md, and neither share would have reached a top 10 with every limit loosened. All figures after costs and tax, delisted shares included.

## Why they were not picked (1 and 15 Dec 2026, 1 Jan 2027)
- NELCAST: traded Rs 4.5 Cr a day on 1 Dec (floor 5) at size rank 951 (MID 10 ends at 250, GROWTH 10 at 500). By 1 Jan it traded Rs 22 Cr, rank 456, but failed the "skip the wildest 10%" rule on every date (yearly swing 0.58 to 0.63 against a limit of 0.53 to 0.54). With that rule off and every other limit loosened it was still number 308, 133, 77.
- SYNCOMF: price Rs 28 to 31 against the Rs 50 minimum; its trading size fitted (rank 216 to 432). With the minimum at Rs 20 it was number 36, then 28 in GROWTH 10's pool on momentum (not checked for the growers-first order; its EPS growth of 49% is just under the 50% bar), then dropped out for swinging too much. In MID 10 never in.
- With a Rs 20 minimum, under 1% of MID 10's places went to shares under Rs 50 in most years since 2004 (most: 6%, 2014). So the small gain below is mainly other shares moving in size rank, not cheap winners.

## MID 10 alone, 2000-2026, 20 start days, fair costs (`results/days20.txt`)
| version | a year | 2000-12 | 2013-26 | worst fall | start days ahead |
|---|---|---|---|---|---|
| live: size 101-250, Rs 50 | 24.2 | 21.9 | 26.5 | -40.7 | |
| Rs 20 minimum | 25.0 | 22.1 | 27.8 | -40.8 | 17 of 20 |
| size to 300 | 25.5 | 21.8 | 29.1 | -40.6 | 17 |
| size to 400, Rs 20 | 26.3 | 22.1 | 30.5 | -40.8 | 20 |
| size to 500, Rs 1 Cr a day | 26.4 | 27.8 | 25.2 | -40.2 | 16 (6 since 2013) |
| size to 750, Rs 1 Cr a day | 25.0 | 27.8 | 22.5 | -48.2 | 14 (2 since 2013) |
| size to 1000, Rs 1 Cr a day | 27.0 | 27.8 | 26.3 | -41.0 | 16 (10 since 2013) |

Only the small shares (`results/mid.csv`, 0.3% a side): size 251-500 12.7%/yr, 501-1000 9.1, 501-1000 from Rs 1 Cr a day 14.9; live 24.6 there. Before 2013 these books had few shares to buy.

## GROWTH 10, 2017-2026, fair costs (`results/growth.csv`)
Live 34.8 (38.1 / 32.7, fall -36.5). Rs 20 minimum 35.5. Size to 600 / 750 / 1000: 33.7 / 32.8 / 33.9, behind since 2021. Rs 1 Cr a day to size 1000: 34.9. 50/50 split: live 32.8, both books at Rs 20 33.2.

## Near miss
MID 10 reaching size 300 or 400 inside the split: 35.1 / 34.2 against 32.8, worst fall about 1 point deeper (`results/split_mid.txt`). Not adopted: level in 2000-12, gone at size 500 since 2021, one of 30 versions tried, GROWTH 10 already buys that size.

## How often such a share runs (`results/groups.csv`)
Size 501-1000 from Rs 1 Cr a day, passing the trend rules: in the next 21 sessions 1.7% rose 40%+ and 2.0% fell 20%+; the average rose 2.4%, the middle one 0.1%.

## Against the pass mark
Mark 2 as written charged 0.5% a side on every share of the changed book and 0.3% on live; all Rs 20-type versions fail it. That is harsh for a book where few shares change, so a fairer version was added after seeing it: +0.2% a side for shares under Rs 50 or past size 250, +0.5% under Rs 5 Cr a day. The verdict is the same: the floor's gain is inside luck (90% range -0.2 to +1.7 points a year).

Limits: promoter filter, debt and cash rule, tax hold and results-day exit are left out for every version; the six-month new-listing rule too. Gold has no price after 4 Dec 2026. 1 to 2.6% of GROWTH places lack results history.

Run: lab steps up to `feats.py` (`fetchbc.py` and `nifty.py` before `panel.py`), then `prep.py`, `why.py`, `groups.py`, `mid.py`, `check.py`, `blockers.py`, `gfetch.py`, `growth.py`. `days20.py` needs `../falls/feats_daily.py` first and `prep.py` run again with LAB_DIR = the daily folder.
