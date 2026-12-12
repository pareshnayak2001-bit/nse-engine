#!/usr/bin/env python3
"""🔄 RE-RATING tag for the live app (info only; real money still follows MID 10 / GROWTH 10).

12 Dec 2026, PARESH (Caplin Point chart): "if EPS is increasing and PE is decreasing, and suddenly PE increases by some percentage,
there is a very good chance the stock will jump". Backtest: backtest/rerating_bt.py -> backtest/results/rerating_summary.md.
Result: after a +15% signal stocks beat all stocks by about 3.3% over 6 months (both halves, but only 43% beat: a few big winners);
a plain "price +15% in a month with EPS growing" gives about 2.5%, and as a portfolio it loses to MID 10 / GROWTH 10. So: a tag.

Same rule as the backtest, from Screener's quarterly EPS (fund_app 'qeps' + 'q_date'); each TTM EPS counts from quarter end + 60 days
(the newest one from no later than today, as it is already published). P/E = close / TTM EPS known that day.
  COMPRESSION (the 6 months before last month, t-7m .. t-1m): TTM EPS up 10%+ and rising at each step (t-7m <= t-4m <= t-1m),
  P/E down 10%+ and not rising over the last 3 of those months.
  SIGNAL at t: P/E 15%+ above a month ago, EPS not lower than a month ago and above a year ago. Shown for 42 sessions (2 months).
  SETUP: compression now, no jump yet (backtest: a small edge only; a watch list for the next signal).
Output state/rerating.csv: symbol, status (SIGNAL / SETUP), signal_date, pe_jump, pe_before, pe_7m, eps_6m, pe_now, since,
above200, strong (SIGNAL with P/E +20% or above the 200-day average: the best groups in the test), verdict.
"""
import datetime as dt, numpy as np, pandas as pd
import core

OUT = core.paper_path('rerating.csv')
LAG = pd.Timedelta(days=60)
MON = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}


def ttm_points(qeps, qdate, today):
    """[(date from which known, TTM EPS)], oldest first."""
    try:
        q = [float(x) for x in str(qeps).split(';') if x != '']
        s = str(qdate).strip()[:8]; qe = pd.Timestamp(int(s[-4:]), MON[s[:3]], 1) + pd.offsets.MonthEnd(0)
    except Exception: return []
    out = []
    for k in range(len(q) - 3):              # k quarters before the newest
        end = len(q) - k
        known = min(qe - pd.DateOffset(months=3 * k) + pd.offsets.MonthEnd(0) + LAG, today)
        out.append((known, sum(q[end - 4:end])))
    return out[::-1]


def eps_at(pts, t):
    v, last = np.nan, None
    for d, e in pts:
        if d <= t: v, last = e, d
        else: break
    return np.nan if last is None or t - last > pd.Timedelta(days=200) else v


def scan(C, F, today, window=42, jump=0.15):
    D = C.index; n = len(D); rows = []
    if n < 150 + window: return pd.DataFrame()
    m200 = C.rolling(200, min_periods=120).mean()
    for s, f in F.iterrows():
        if s not in C.columns: continue
        pts = ttm_points(f.get('qeps'), f.get('q_date'), today)
        if len(pts) < 6: continue
        c = C[s].to_numpy()
        def state(i):
            """(compression, eps ok, pe now, pe 1m, pe 7m, eps growth 6m) at row i"""
            if i - 147 < 0: return None
            t = D[i]; e0, e1, e4, e7 = (eps_at(pts, D[i - k]) for k in (0, 21, 84, 147))
            e12 = eps_at(pts, t - pd.Timedelta(days=365))
            px = [c[i], c[i - 21], c[i - 84], c[i - 147]]
            if not all(np.isfinite([e0, e1, e4, e7, e12] + px)) or min(e0, e1, e7, e12) <= 0 or e4 <= 0: return None
            p0, p1, p4, p7 = px[0] / e0, px[1] / e1, px[2] / e4, px[3] / e7
            comp = e1 >= 1.10 * e7 and e1 >= e4 >= e7 and p1 <= 0.90 * p7 and p1 <= p4 * 1.02
            return comp, (e0 >= e1 and e0 > e12), p0, p1, p7, e1 / e7 - 1
        hit = None
        for i in range(n - 1, n - 1 - window, -1):
            st = state(i)
            if st and st[0] and st[1] and st[2] >= (1 + jump) * st[3]: hit = (i, st); break
        now = state(n - 1); pe_now = c[-1] / eps_at(pts, D[-1]) if eps_at(pts, D[-1]) > 0 else np.nan
        a200 = int(c[-1] > m200[s].iloc[-1]) if np.isfinite(m200[s].iloc[-1]) else ''
        r = lambda v, k=1: round(float(v), k) if v is not None and np.isfinite(v) else ''
        if hit:
            i, st = hit; pj = st[2] / st[3] - 1
            rows.append(dict(symbol=s, status='SIGNAL', signal_date=str(D[i].date()), pe_jump=r(100 * pj), pe_before=r(st[3]), pe_7m=r(st[4]),
                             eps_6m=r(100 * st[5]), pe_now=r(pe_now), since=r(100 * (c[-1] / c[i] - 1)), above200=a200,
                             strong=int(pj >= 0.20 or a200 == 1)))
        elif now and now[0] and now[1]:
            rows.append(dict(symbol=s, status='SETUP', signal_date='', pe_jump=r(100 * (now[2] / now[3] - 1)), pe_before=r(now[3]), pe_7m=r(now[4]),
                             eps_6m=r(100 * now[5]), pe_now=r(pe_now), since='', above200=a200, strong=0))
    return pd.DataFrame(rows)


def main():
    c = core.cfg(); core.setup_logging(c, 'rerating')
    try: F = pd.read_csv(core.paper_path('fund_app.csv')).drop_duplicates('symbol').set_index('symbol')
    except Exception: core.log.warning('rerating: no fund_app.csv'); return
    O = core.build_ohlv(c, cal_days=max(400, int(c['data'].get('history_days', 600))))
    C = O['Close'].ffill(limit=5)
    today = pd.Timestamp(C.index[-1]) if len(C) else pd.Timestamp(dt.date.today())
    S = scan(C, F, today)
    cols = ['symbol', 'status', 'signal_date', 'pe_jump', 'pe_before', 'pe_7m', 'eps_6m', 'pe_now', 'since', 'above200', 'strong', 'verdict', 'date']
    if S.empty: pd.DataFrame(columns=cols).to_csv(OUT, index=False); core.log.info('rerating: none'); return
    try: V = pd.read_csv(core.paper_path('verdicts.csv')).drop_duplicates('symbol').set_index('symbol')['verdict'].to_dict()
    except Exception: V = {}
    S['verdict'] = S['symbol'].map(V).fillna(''); S['date'] = str(today.date())
    S['o'] = S['status'].map({'SIGNAL': 0, 'SETUP': 1})
    S = S.sort_values(['o', 'strong', 'signal_date'], ascending=[True, False, False]).drop(columns='o')
    S[cols].to_csv(OUT, index=False)
    core.log.info('rerating %s: %s', today.date(), S['status'].value_counts().to_dict())


if __name__ == '__main__':
    main()
