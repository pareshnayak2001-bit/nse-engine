# David Trullas Vila's method on NSE (2 Jan 2027)
**Verdict: no edge on NSE. No live change.** Rules (RULES.md) were written from his own talk before any result was seen.

- NIFTY / NIFTY Bank inside the day, 2022-2026, 1/5/15 min: about zero before costs, a loss of 0.063 to 0.073% a trade after futures costs (0.065% a round trip). Every version loses in both halves. On 1 minute the average leg is 0.12%, so a full win (42% of it, 0.05%) does not pay the cost.
- Daily shares, 2006-2026, 37,386 long trades: -0.32% before costs, -0.99% after. Upper limit, with every unclear entry day judged his way: +0.11% before, -0.57% after. More divergences did not help (3 of them: -1.10%). Shorts lose too.
- Weekly bars: upper limit -0.07% before costs, -0.75% after.
- His 6/70/200 average method: best version (weekly, out under the 70) 12.4%/yr after costs and tax, worst fall -59%. MID 10 made about 25%/yr in earlier tests on the same data. As taught (6 for entry and exit) -15.9% daily, 6.2% weekly.

Limits: he trades by eye and also reads order flow, which cannot be copied. The 6/70/200 details come from a course outline, so the exact entry and exit are our reading. NIFTY index prices stand in for futures; the index has no volume, so that check is missing inside the day. 60-minute rows hold overnight.
Inside the day, 5/15/60-minute signals are filled on 1-minute bars. Daily and weekly bars do not show the order of events, hence the strict and kind versions.

Run: lab data first (`../lab`: fetch.py, fetchbc.py, panel.py), then daily.py, weekly.py, averages.py; fetch_intraday.py (Upstox public history, no token), then intraday.py. Tables in `results/`.
