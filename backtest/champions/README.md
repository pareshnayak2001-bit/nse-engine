# US Investing Championship methods on NSE shares (31 Dec 2026)
Fixed-rule copies of Minervini, David Ryan, Oliver Kell, J Law and Martin Luk, 2006 to 2026, delisted shares included, after costs (0.3% a side, 0.5% before 2013) and Indian tax. Rules were written before any result was seen. Research only: no live rule changed.

Run: lab data first (`backtest/lab`: fetch.py, fetchbc.py, panel.py, and feats.py for mid10.py), then `setups.py`, `base.py`, `era.py`, `robust.py`, `contest.py 500`, `NOBAD=1 mid10.py`, `bench.py`, `summary.py`. Tables are in `results/`.
bench.py and summary.py also need `idx_m.csv` (month-end NIFTY 500 and Midcap 100 closes from NSE's ind_close_all files).

Limits: daily prices only (Luk's intraday stops cannot be copied; if a day's low touches the stop on the entry day it counts as stopped), no company results before 2018 so Ryan and Kell are price rules only, no short selling, borrowed money at 15% a year.
Seven shares around demergers, one Rs 974 dividend and the Yes Bank crash are left out, because the split cleaning would show gains nobody could have earned.
