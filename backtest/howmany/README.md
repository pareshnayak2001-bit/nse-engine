# How many shares to hold (2 Jan 2027, research only, live rules unchanged)

Rules and pass mark were written first (`RULES.md`, with the additions marked). 38 versions. After costs and tax, delisted shares included; company results found for 98% of GROWTH places.

**Verdict: the number of shares makes no proven difference to return between 10 and 20, but fewer shares mean deeper falls. Keep the live two books of 10.**

Two books together, 2017-2026, kept while in the top 2x:

| | shares held, average (most) | %/yr | 2017-20 | 2021-26 | worst fall | changes a year | ahead of live in 100 luck reruns |
|---|---|---|---|---|---|---|---|
| Two books of 6 | 9 (12) | 34.1 | 34.3 | 34.0 | -34.3 | 123 | 85% |
| Two books of 8 | 12 (16) | 33.7 | 34.3 | 33.4 | -32.7 | 154 | 72% |
| **Two books of 10 (live)** | 15 (20) | 34.5 | 35.7 | 33.8 | -30.7 | 184 | |
| Two books of 12 | 17 (23) | 33.6 | 35.1 | 32.6 | -28.3 | 214 | 4% |
| Joined list of 10, no repeats | 9 (10) | 36.6 | 36.6 | 36.7 | -33.9 | 118 | 85% |
| Joined list of 12 | 11 (12) | 35.4 | 36.5 | 34.6 | -33.6 | 139 | 50% |
| Joined list of 14 | 13 (14) | 33.6 | 33.8 | 33.5 | -32.1 | 159 | 28% |
| Joined list of 16 | 15 (16) | 32.6 | 32.3 | 32.8 | -31.1 | 178 | 31% |
| Joined list of 20 | 18 (20) | 33.4 | 33.3 | 33.5 | -28.3 | 215 | 3% |

Shares held and changes (names in + names out) are with one start day a book, as the app's list is held. Returns average 4 start-day pairs.

- The joined list of 10 returned most of the small lists, but its worst fall was 3 points deeper (4 to 5 with "keep 3x"), so it fails the mark. 12 is a coin toss against live.
- Fewer shares also widen the luck: joined 10 with a random fifth of shares missing gave 28 to 39% a year.
- Earlier "top 8, keep 24 is best" (`../results/pro_summary.md`) does not carry over: two books of 8 kept to 24 made 33.7%, fall -33.0.
- MID alone 2000-2016: 7 to 9 shares 22.5-23.4%, 10 shares 20.8-21.5%, similar falls (`results/mid26.md`). A mild point for fewer, not seen in the two books together.
- GROWTH alone with 12 shares, keep 2x (36.8%, fall -30.8) meets the marks as written, but it is the best-placed of 38, slips on the fall with keep 3x (-32.2) or one start day (-32.0), and cannot be tested before 2017. Not proposed.

Limits: as in `../falls/README.md` (promoter, cash-flow/debt and results-day rules partly left out for every version). NIFTY before Sep 2007 is SENSEX.

Run: the steps of `../falls/README.md` up to `gfetch.py`, then `mid26.py`, `sizes.py` with LAB_DIR = the daily folder. `../falls` and `../mlstop` are copied unchanged from branch claude/project-thread-vtkzen.
