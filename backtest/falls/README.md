# Smaller worst falls for the live split (2 Jan 2027, research only, live rules unchanged)

Rules and pass mark were fixed first (`RULES.md`); 37 ideas were run. After costs and tax, delisted shares included.

**Verdict: one idea passes all four marks: give a third of the stock money to the results-jump book (already on paper).** Everything else either costs more than simply holding gold does, or did not hold in older years.

| 50/50 split 2017-2026 | %/yr | worst fall | 2017-20 fall | 2021-26 fall | worst year |
|---|---|---|---|---|---|
| Live | 34.3 | -30.6 | -28.7 | -30.6 | -20.6 |
| A third in results-jump | 33.1 | -25.0 | -21.0 | -25.0 | -13.3 |
| 20% results-jump | 33.6 | -27.2 | -24.1 | -27.2 | -16.2 |
| 20% results-jump + 15% gold | 31.6 | -23.3 | -20.2 | -23.3 | -13.1 |
| 15% gold | 32.4 | -26.8 | -25.1 | -26.8 | -17.5 |
| 25% gold | 31.0 | -24.1 | -22.9 | -24.1 | -15.4 |
| Half out while the midcap index is under its 200-day average | 35.4 | -25.0 | -25.0 | -21.6 | -17.2 |

- Price of one point of smaller fall: results-jump about 0.2 points of return a year, gold about 0.5.
- Results-jump beside MID 10 alone, 2010-16: 16.1%/yr and -29 against 14.5 and -34. Doubt: its 5% jump setting was the best of 54 (see `../moreways/README.md`), and it has no live record yet.
- Midcap rule: best on 2017-26, but it FAILS on MID 10 in 2000-08 (-43 against -39), cuts only 3 points in 2009-16, and the neighbouring 50 to 150-day averages give up 2 to 4 points of return. Not adopted.
- "Book under its own average": cut 3 to 8 points in 2017-26, no steady cut in 2000-08. Not adopted.
- Lost: 15 or 20 shares, other breadth steps, calmer or lower-beta shares, no overlap between the books, US shares. No effect: splitting into more start days, skipping look-alike shares, leaders' health under 30 or 40%.
- Worst falls of MID 10 alone: -38 (Jan-May 2004), -36 (Nov 2010-Feb 2011), -33 (2015-16).

**Traps found**
- `../lab/feats.py` keeps readings only for the live rule's own signal days, so a changed market rule silently traded up to a month late. `feats_daily.py` keeps every day. Use it for any market-rule test.
- Screener returns an empty list for `consolidated=false`; leave the parameter out. Fixed in `gfetch.py` here, which lifts GROWTH 10 coverage from 83% to 94% of places. The live split's worst fall is then -30.6, not the -28 quoted before.

Limits: GROWTH 10 cannot be tested before 2017. The results-day exit, promoter filter and tax hold are left out for every version. Gold has no price after 4 Dec 2026 in the data. In `results/mid26.csv`, NIFTY before Sep 2007 is SENSEX and the midcap index is the 500 most-traded shares.

Run: lab steps to `feats.py`, moreways steps to `test.py`, then `feats_daily.py` (LAB_DIR, DAILY_DIR), `gfetch.py`, `ev5.py`, and with LAB_DIR = the daily folder `mid26.py`, `own.py`, `midcap.py`, `split.py`, `final.py`, `early.py`. `../mlstop` is copied unchanged from branch claude/project-thread-x9rvb0.
