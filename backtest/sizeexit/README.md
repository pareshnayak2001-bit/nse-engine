# A separate exit for each category of company (2 Jan 2027, research only)

**Verdict: stricter exits for smaller companies lose money and do not cut the falls. No live change.** The same exits rank in the same order for mid and smaller shares. Costs, tax and delisted shares included; rules fixed first in RULES.md.

Books holding only one category, 2000-2026 (`results/step1.txt`), a year / worst fall since 2013:

| exit | mid 101-250 | smaller 251-400 |
|---|---|---|
| live weekly SuperTrend 10,3 | 23.5 / -33 | 11.8 / -35 |
| tighter 10,2 | 22.0 / -31 | 11.0 / -37 |
| tightest 10,1.5 | 20.7 / -30 | 10.4 / -40 |
| trailing 15%, every day | 22.2 / -31 | 9.9 / -40 |
| trailing 10%, every day | 18.6 / -29 | 9.4 / -37 |
| live line + 10% loss stop | 22.4 / -31 | 10.4 / -37 |
| live line + 10% one-day fall | 23.3 / -32 | 11.5 / -35 |
| no exit between rebalances | 23.8 / -34 | 12.3 / -35 |

50/50 split 2017-2026, MID 10 to size 400 with a Rs 20 minimum, mid keeps the live exit, smaller as named (`results/step2.txt`): live 35.1 / -32.3; 10,2 34.6 / -31.6; trailing 15% daily 33.0 / -33.4; trailing 10% daily 32.2 / -32.5; 10% loss stop 33.8 / -32.9; 10% one-day fall 35.5 / -32.2. Today's split 32.8 / -31.2. GROWTH 10 alone, smaller shares: every stricter exit but the 20% Friday trail lost (one-day fall 33.8 against 34.8).

- Only candidate: an extra "sell after a 10% one-day fall" for the smaller shares of MID 10 to 400. 20 start days: 26.7%/yr against 26.3, ahead on 17 of 20, fall the same (`results/step3.txt`). Not proven: no gain at size 300, a loss in GROWTH 10, 8% loses.
- Why strict exits fail: after closing 15% under its 3-month high a smaller share was on average 4.4% higher 63 sessions later; 17% fell another 15%, 26% rose 15% (mid 15% and 28%). The live line already adapts: it needs a 23% fall on smaller shares, 21% on mid (middle values).
- Categories by yearly swing instead of size: same picture.
- Extra, added after the results: half the money in each smaller share 34.9 / -31.9; at most 3 or 2 smaller shares 33.6 / -31.6. The worst falls come from the whole market, not from single shares.

Limits: as ../micro/README.md. In 2000-12 few shares past rank 250 traded enough, so the evidence on smaller shares is nearly all after 2013. Freed money waits for the next rebalance, as live.

Run after ../micro: `step1.py`, `step2.py`, `step4.py` (LAB_DIR), `step3.py` (daily folder).

## Paper book (2 Jan 2027)
`mid400` (MID 10 WIDE) in config.yaml trades the near miss on paper. The engine sells at closes, so the 10% one-day-fall sale happens at the next day's close, not the next open.
`nextclose.py`, MID 10 to rank 400 from ₹20, 2000-2026, average of 4 start days: next open 26.1% a year, next close 25.8%, same exit for all 25.7%; worst fall -39.6% in all three. So the separate exit adds almost nothing; the paper book is there to see it live.
The engine's list equals the test's list: same top 20 on 8 signal days, Nov 2026 to 1 Jan 2027. The scripts here need the shared simulator on branch `claude/project-thread-vtkzen` (backtest/falls, backtest/mlstop).
