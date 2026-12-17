#!/usr/bin/env python3
"""Live-vs-backtest drift check (info only) for the live app's Risk tab: writes state/drift.json every weekday evening.

For each real-money book (MID 10 half A, MID 10 half B, GROWTH 10) it takes the live paper return and NIFTY 500's return since
the book started, and places the gap (excess return) and the book's worst fall so far inside the backtest's spread for a holding
period of the same length (state/drift_ref.json, built by backtest/crashtest_bt.py from the same live rules, 2015-now, after tax).

  in line        : between the backtest's 10th and 90th percentile
  weaker / better: outside 10-90 (happens 1 period in 5 by chance)
  off track      : below the 2nd percentile, or a worst fall deeper than 98% of backtest periods of that length
Fewer than 21 trading days live = "too early". Nothing here changes what the books hold."""
import os, json, datetime as dt
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BOOKS = [('mid10', 'MID 10 (half A)', 'paper_nav_mid10.csv', 'mid10'), ('mid10b', 'MID 10 (half B)', 'paper_nav_mid10b.csv', 'mid10'),
         ('growth10', 'GROWTH 10', 'paper_nav_growth10.csv', 'growth10')]
MIN_DAYS = 21


def pct_rank(x, qs, vals):
    """where x sits inside the percentile points (qs -> vals), 0-100, linear between points, clipped to 1..99 outside."""
    vals = np.asarray(vals, float)
    if x <= vals[0]: return 1.0 if x < vals[0] else float(qs[0])
    if x >= vals[-1]: return 99.0 if x > vals[-1] else float(qs[-1])
    return float(np.interp(x, vals, qs))


def ref_at(ref, book, n):
    """percentile rows for a holding period of n trading days: interpolate between the stored horizons."""
    H = ref['horizons']; R = ref['books'][book]
    n = min(max(n, H[0]), H[-1])
    i = int(np.searchsorted(H, n))
    if H[i] == n: return {k: list(v) for k, v in R[str(n)].items()}
    a, b = H[i - 1], H[i]; w = (n - a) / (b - a)
    return {k: [(1 - w) * x + w * y for x, y in zip(R[str(a)][k], R[str(b)][k])] for k in R[str(a)]}


def check(ref, key, name, path, book):
    p = os.path.join(HERE, path)
    if not os.path.exists(p): return None
    d = pd.read_csv(p)
    if d.empty: return None
    n = len(d)                         # one row per trading day since the start
    live = float(d['paper_return_%'].iloc[-1]) / 100; bench = float(d['nifty500_return_%'].iloc[-1]) / 100
    v = d['paper_value_rs'].astype(float); fall = float((v / v.cummax() - 1).min())
    out = {'key': key, 'name': name, 'start': str(d['date'].iloc[0]), 'days': n, 'ret': round(live, 4), 'nifty500': round(bench, 4),
           'excess': round(live - bench, 4), 'fall': round(fall, 4)}
    if n < MIN_DAYS:
        out.update(status='early', text=f'Too early: {n} trading days live, the check starts after {MIN_DAYS} (about a month).')
        return out
    R = ref_at(ref, book, n); Q = ref['pcts']
    ex_p = pct_rank(live - bench, Q, R['excess'])
    fall_p = pct_rank(fall, Q, R['worst_fall'])     # low percentile = deeper fall than usual
    med = R['excess'][Q.index(50)]
    out.update(excess_pct=round(ex_p), fall_pct=round(fall_p), bt_median_excess=round(med, 4),
               bt_band=[round(R['excess'][Q.index(10)], 4), round(R['excess'][Q.index(90)], 4)], bt_fall_p10=round(R['worst_fall'][Q.index(10)], 4))
    if ex_p < 2 or fall_p < 2:
        st, why = 'off', 'worse than 98% of backtest periods of this length'
    elif ex_p < 10 or fall_p < 10:
        st, why = 'weak', 'weaker than 90% of backtest periods of this length (happens about 1 time in 10)'
    elif ex_p > 90:
        st, why = 'strong', 'better than 90% of backtest periods of this length (likely some luck)'
    else:
        st, why = 'ok', 'in line with the backtest'
    sign = lambda x: f'{x*100:+.1f}%'
    out.update(status=st, text=f'{sign(live - bench)} vs NIFTY 500 in {n} trading days, {why}. Backtest middle {sign(med)}; '
                               f'normal range {sign(out["bt_band"][0])} to {sign(out["bt_band"][1])}. Worst fall so far {fall*100:.1f}%.')
    return out


def main():
    rp = os.path.join(HERE, 'state', 'drift_ref.json')
    if not os.path.exists(rp): print('drift: no state/drift_ref.json yet'); return
    ref = json.load(open(rp))
    rows = [r for r in (check(ref, *b) for b in BOOKS) if r]
    order = {'off': 0, 'weak': 1, 'early': 3, 'strong': 2, 'ok': 2}
    worst = min(rows, key=lambda r: order[r['status']])['status'] if rows else 'early'
    head = {'off': 'Off track: a real-money book is doing worse than 98% of backtest periods. Check that trades follow the rules; '
                   'if it stays off track for 3 months, review the system.',
            'weak': 'Weaker than usual. This happens about 1 period in 10 in the backtest; no action, keep following the rules.',
            'ok': 'Live books are in line with the backtest.', 'strong': 'Live books are in line with or ahead of the backtest.',
            'early': 'Too early to judge: the live books are less than a month old.'}[worst]
    out = {'date': str(dt.date.today()), 'status': worst, 'head': head, 'books': rows,
           'ref': f"backtest {ref['from']} to {ref['to']}, same rules, after tax",
           'note': 'Info only. Compares live paper returns with the backtest over the same number of days; it does not change any holding.'}
    json.dump(out, open(os.path.join(HERE, 'state', 'drift.json'), 'w'), indent=1)
    print('drift:', worst, [(r['key'], r['status']) for r in rows])


if __name__ == '__main__':
    main()
