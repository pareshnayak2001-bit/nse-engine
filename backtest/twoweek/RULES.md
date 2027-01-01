# Two-week winners (PARESH, 1-2 Jan 2027). Rules fixed before any result was seen.

Ask: split the market into back-to-back two-week periods, see which shares gained most, and whether a rule using only what was known beforehand
(or a buy at the turning point: VCP, V recovery, others) could have earned it.

- Shares: all NSE shares incl. delisted, 20-day median turnover Rs 5 Cr/day+ (scaled down before 2013 as in lab/run.py), price Rs 20+, 250 days of history. 2005-2026.
- Window: 10 trading days. Seen at a close, bought at the NEXT OPEN, sold at the close 10 sessions after the signal day. Winner = top 20 of the window.
- Part A: for every window compare winners (and the 20 worst) beforehand with everyone: about 20 readings. Lift = share of winners in the best fifth / 20%.
- Part B: turning points. About 15 patterns, EVERY signal counted. Score = return over the next 10 and 21 sessions less the average eligible share on the same days,
  after 0.6% round-trip cost. Also how many winners had the signal within 3 days of their low (recall) and how many signals became 20%+ winners (precision).
- Part C: money. Rank rules renewed every 10 sessions, top 10 and top 20, 0.3% a side, tax on short-term gains, averaged over 5 start days; with and without the live market rule.
  One learning model (gradient boosting, all readings, trained only on earlier years) aimed directly at two-week winners. Best turning-point patterns as a 10-slot book.
- Choice is made on 2005-2015, judged on 2016-2026. Pass mark: beats MID 10 in the same test in BOTH halves with no deeper worst fall.
