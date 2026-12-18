#!/usr/bin/env python3
"""↗ IMPROVING flag for the live app (state/improving.csv). Info only: MID 10 / GROWTH 10 rules are not touched.

PARESH 10 Dec 2026: "in my list stocks, if any stock is improving it should tell" + "make it everywhere else too, and get
some verdict with it". Every stock on the all-stocks board (~940: NIFTY Total Market + recent IPOs + the engine's lists)
is checked each evening against five signs that it is turning up:

  rs       RS rating 1-99 (same IBD-style formula as the board) up 8+ points in 5 sessions or 15+ in 20 sessions
  str      Strength 0-100 (the app's 💪 Daily score: RS 50 + trend 20 + near 52-week high 20 + 1-month move 10)
           up 8+ points in 5 sessions or 12+ in 20 sessions
  ma50     closed back above the 50-day average in the last 5 sessions (was below it in that window, above it now)
  ma200    closed back above the 200-day average in the last 10 sessions
  st       weekly SuperTrend(10,3) turned up in the last 2 completed weeks (the MID 10 exit line, now pointing up)

RS and Strength rising count as one sign (Strength contains RS), so there are four: momentum, 50-day, 200-day, SuperTrend.
level: STRONG = 3+ signs (↗↗), YES = 2 signs (↗), EARLY = 1 sign (shown only on the stock's own card).
A flag (YES / STRONG) also needs today's close above the 50-day average, and with fewer than 3 signs it is held back
while the stock is still falling (RS down 5+ in 5 sessions).

verdict (one short word + reason), built on the ⚖️ Verdicts screen (verdict.py, run just before this):
  BUY ZONE        verdict BUY at a buy point (tight setup / base pivot)
  BUY ON PIVOT    verdict BUY, not at a buy point yet
  WATCH           in an uptrend (above 50 and 200-day averages) but misses something for BUY (RS < 80, far from high, ...)
  EARLY           still below the 200-day average: an early turn, wait for the 200-day
  AVOID           a bounce in a weak stock (verdict AVOID: falling 200-day, weak RS, bad filing, falling EPS)
The app turns BUY/WATCH into HOLD for a stock you already own, and AVOID into "HOLD, CHECK EXIT".
The flag is a description of what changed, not a tested rule: it has not been backtested, so it is info only.
"""
import json, numpy as np, pandas as pd
import core

OUT = core.paper_path('improving.csv')
ST_OUT = core.paper_path('weekly_st.csv')   # every NSE stock's weekly SuperTrend line (for the 8:30 AM Kite holdings check)


def rs_at(c, i):
    """RS rating 1-99 on row i (negative index), IBD-style like patterns.board (recent IPOs use the return since listing)."""
    px = c.iloc[i]; n = len(c) + i + 1
    first = c.iloc[:n].apply(lambda x: x.first_valid_index()); age = c.iloc[:n].notna().sum()
    p0 = pd.Series({s: c.at[first[s], s] if pd.notna(first[s]) else np.nan for s in c.columns})
    since = px / p0 - 1
    def rk(k):
        r = px / c.iloc[i - k] - 1 if n > k else pd.Series(np.nan, index=c.columns)
        return r.where(r.notna() | (age < 40), since)
    rsr = .4 * rk(63) + .2 * rk(126) + .2 * rk(189) + .2 * rk(min(252, n - 2))
    return rsr.rank(pct=True) * 98 + 1


def strength_at(c, i, rs):
    """The app's Strength 0-100 (strengthOf in live-app index.html) on row i."""
    px = c.iloc[i]; n = len(c) + i + 1; cc = c.iloc[:n]
    ma = lambda k: cc.rolling(k, min_periods=int(k * .6)).mean()
    m50, m150, m200 = ma(50), ma(150), ma(200)
    tr = (px > m50.iloc[-1]).astype(int) + (px > m150.iloc[-1]).astype(int) + (px > m200.iloc[-1]).astype(int)
    if n > 22: tr = tr + (m200.iloc[-1] > m200.iloc[-22]).astype(int)
    hi = 100 * (px / cc.rolling(252, min_periods=60).max().iloc[-1] - 1)
    r30 = 100 * (px / cc.iloc[-31] - 1) if n > 31 else pd.Series(np.nan, index=c.columns)
    p_hi = (1 + hi.clip(upper=0) / 30).clip(lower=0).fillna(0) * 20
    p_m = ((r30.clip(-20, 30) + 20) / 50 * 10).fillna(0)
    s = rs / 99 * 50 + tr * 5 + p_hi + p_m
    return s.where(rs.notna())


def weekly_st_up(C, H, L, period=10, mult=3.0):
    """Weekly SuperTrend(10,3) direction for every completed week (same method as core.weekly_supertrend)."""
    d = C.index; wk = d.to_period('W-FRI'); last = pd.Series(d, index=d).groupby(wk).max()
    Wc, Wh, Wl = C.groupby(wk).last(), H.groupby(wk).max(), L.groupby(wk).min()
    if d[-1].weekday() != 4: Wc, Wh, Wl, last = Wc.iloc[:-1], Wh.iloc[:-1], Wl.iloc[:-1], last.iloc[:-1]
    pc = Wc.shift(1)
    tr = np.fmax(np.fmax((Wh - Wl).to_numpy(), (Wh - pc).abs().to_numpy()), (Wl - pc).abs().to_numpy())
    atr = pd.DataFrame(tr, index=Wc.index, columns=Wc.columns).ewm(alpha=1 / period, adjust=False, min_periods=period).mean().to_numpy()
    hl2 = ((Wh + Wl) / 2).to_numpy(); wc = Wc.to_numpy(); ub0, lb0 = hl2 + mult * atr, hl2 - mult * atr
    n, m = wc.shape; fu, fl = ub0[0].copy(), lb0[0].copy(); up = np.ones(m, bool); hist = np.zeros((n, m), bool); ok = np.zeros((n, m), bool)
    hist[0] = up
    for w in range(1, n):
        pcw = wc[w - 1]
        fu = np.where(np.isnan(fu) | (ub0[w] < fu) | (pcw > fu), ub0[w], fu)
        fl = np.where(np.isnan(fl) | (lb0[w] > fl) | (pcw < fl), lb0[w], fl)
        nu = np.where(up, ~(wc[w] < fl), wc[w] > fu)
        up = np.where(np.isnan(wc[w]) | np.isnan(atr[w]), up, nu)
        hist[w] = up; ok[w] = ~np.isnan(atr[w])
    return pd.DataFrame(hist, index=last.values, columns=Wc.columns), pd.DataFrame(ok, index=last.values, columns=Wc.columns)


def signals(C, H, L, syms):
    """One row per stock with any sign of turning up (pure function of prices; see the module notes)."""
    Cf = C.ffill(limit=5); c = Cf[syms]
    H = H.reindex_like(C).fillna(C).ffill(limit=5)[syms]; L = L.reindex_like(C).fillna(C).ffill(limit=5)[syms]
    rs0, rs5, rs20 = rs_at(c, -1), rs_at(c, -6), rs_at(c, -21)
    st0, st5, st20 = strength_at(c, -1, rs0), strength_at(c, -6, rs5), strength_at(c, -21, rs20)
    m50 = c.rolling(50, min_periods=40).mean(); m200 = c.rolling(200, min_periods=120).mean()
    a50, a200 = c > m50, c > m200
    W, Wok = weekly_st_up(C[syms], H, L)
    days = c.index
    out = []
    for s in syms:
        px = c[s].iloc[-1]
        if pd.isna(px) or c[s].iloc[-60:].notna().sum() < 40: continue
        sig, why = [], []
        r0, r5_, r20_ = rs0.get(s), rs5.get(s), rs20.get(s)
        if pd.notna(r0) and ((pd.notna(r5_) and r0 - r5_ >= 8) or (pd.notna(r20_) and r0 - r20_ >= 15)):
            base, lab = (r5_, '5') if pd.notna(r5_) and r0 - r5_ >= 8 else (r20_, '20')
            sig.append('rs'); why.append(f'RS {base:.0f}→{r0:.0f} in {lab} sessions')
        g0, g5, g20 = st0.get(s), st5.get(s), st20.get(s)
        if pd.notna(g0) and ((pd.notna(g5) and g0 - g5 >= 8) or (pd.notna(g20) and g0 - g20 >= 12)):
            base, lab = (g5, '5') if pd.notna(g5) and g0 - g5 >= 8 else (g20, '20')
            sig.append('str'); why.append(f'Strength {base:.0f}→{g0:.0f} in {lab} sessions')
        def reclaim(A, k):
            a = A[s].iloc[-k - 1:]
            if not bool(a.iloc[-1]) or a.iloc[:-1].all(): return None
            below = np.where(~a.iloc[:-1].to_numpy())[0]; j = below[-1] + 1      # first close back above after the last close below
            return days[-k - 1 + j]
        d50 = reclaim(a50, 5) if pd.notna(m50[s].iloc[-1]) else None
        if d50 is not None: sig.append('ma50'); why.append(f'back above the 50-day average ({d50:%d %b})')
        d200 = reclaim(a200, 10) if pd.notna(m200[s].iloc[-1]) else None
        if d200 is not None: sig.append('ma200'); why.append(f'back above the 200-day average ({d200:%d %b})')
        if s in W.columns and len(W) >= 3 and W[s].iloc[-1] and Wok[s].iloc[-1]:
            w = W[s].iloc[-3:].to_numpy()
            if not w[:-1].all():
                k = 1 if not w[-2] else 2
                sig.append('st'); why.append(f'weekly SuperTrend turned up (week to {W.index[-k]:%d %b})')
        if not sig: continue
        falling = (pd.notna(r0) and pd.notna(r5_) and r0 - r5_ <= -5) or \
                  (not a50[s].iloc[-1] and pd.notna(m50[s].iloc[-1]) and pd.notna(m50[s].iloc[-6]) and m50[s].iloc[-1] < m50[s].iloc[-6])
        n = ns = len({'mom' if x in ('rs', 'str') else x for x in sig})      # RS and Strength rising count as one sign (Strength contains RS)
        if (falling and n < 3) or not a50[s].iloc[-1]: n = min(n, 1)      # a flag needs a close above the 50-day average
        lvl = 'STRONG' if n >= 3 else 'YES' if n == 2 else 'EARLY'
        f = lambda v: '' if v is None or pd.isna(v) else round(float(v), 0)
        out.append(dict(symbol=s, level=lvl, signs=ns, sig=' '.join(sig), why=' · '.join(why),
                        rs=f(r0), rs5=f(r5_), rs20=f(r20_), str=f(g0), str5=f(g5), str20=f(g20),
                        above50=int(bool(a50[s].iloc[-1])), above200=int(bool(a200[s].iloc[-1])) if pd.notna(m200[s].iloc[-1]) else ''))
    return pd.DataFrame(out)


def verdict_for(row, v):
    """Short verdict for a flagged stock, from the ⚖️ Verdicts row (v: dict or None)."""
    vv = (v or {}).get('verdict', ''); tm = str((v or {}).get('timing', '') or '')
    vwhy = str((v or {}).get('why', '') or ''); miss = str((v or {}).get('missing', '') or '')
    first = lambda t: t.split(' · ')[0] if t and t != 'nan' else ''
    if vv == 'AVOID': return 'AVOID', 'bounce in a weak stock: ' + first(vwhy)
    if vv == 'BUY': return ('BUY ZONE', 'at a buy point') if tm.startswith('at a buy point') else ('BUY ON PIVOT', 'strong; wait for a tight setup or pivot')
    if row.get('above200') == 0: return 'EARLY', 'still below the 200-day average: wait for it'
    if row.get('above50') == 1: return 'WATCH', 'turning up; still ' + (first(miss) or 'short of a BUY')
    return 'EARLY', 'below the 50-day average: wait for it'


def write_weekly_st(C, H, L):
    """state/weekly_st.csv: weekly SuperTrend(10,3) direction + line, last close and 200-day average (rising or not) for EVERY
    NSE stock with enough history. Public market data only; the 8:30 AM Kite morning check reads it for PARESH's own holdings."""
    st = core.weekly_supertrend_frames(C, H.reindex_like(C), L.reindex_like(C))
    Cf = C.ffill(limit=5); m200 = Cf.rolling(200, min_periods=120).mean(); last = Cf.iloc[-1]
    rows = []
    for s, v in st.items():
        px = last.get(s)
        if pd.isna(px): continue
        a, a20 = m200[s].iloc[-1], m200[s].iloc[-21] if len(m200) > 21 else np.nan
        rows.append(dict(symbol=s, st_up=int(v['up']), st_level=round(v['level'], 2), week_end=str(v['week_end']),
                         close=round(float(px), 2), ma200=round(float(a), 2) if pd.notna(a) else '',
                         ma200_rising=int(a > a20) if pd.notna(a) and pd.notna(a20) else '', date=str(C.index[-1].date())))
    pd.DataFrame(rows).to_csv(ST_OUT, index=False)
    core.log.info('weekly_st: %d stocks', len(rows))


def main():
    c = core.cfg(); core.setup_logging(c, 'improving')
    try: B = pd.read_csv(core.paper_path('universe_board.csv'))
    except Exception: core.log.warning('improving: no universe board'); return
    O = core.build_ohlv(c, cal_days=int(c['data'].get('history_days', 600)))
    C, H, L = O['Close'], O['High'], O['Low']
    if len(C) < 210: core.log.warning('improving: only %d days of data', len(C)); return
    syms = [s for s in B['symbol'].astype(str) if s in C.columns]
    try: write_weekly_st(C, H, L)
    except Exception as e: core.log.warning('improving: weekly_st.csv failed: %s', e)
    S = signals(C, H, L, syms)
    if S.empty: S = pd.DataFrame(columns=['symbol', 'level', 'signs', 'sig', 'why', 'rs', 'rs5', 'rs20', 'str', 'str5', 'str20', 'above50', 'above200'])
    try: V = pd.read_csv(core.paper_path('verdicts.csv')).drop_duplicates('symbol').set_index('symbol').to_dict('index')
    except Exception: V = {}
    vs = [verdict_for(r, V.get(r['symbol'])) for r in S.to_dict('records')]
    S['verdict'] = [x[0] for x in vs]; S['verdict_why'] = [x[1] for x in vs]
    # 💤 strong business, lagging, now turning up (strong_list.csv status UNDER)
    try: U = set(pd.read_csv(core.paper_path('strong_list.csv')).query("status == 'UNDER'")['symbol'])
    except Exception: U = set()
    S['under'] = S['symbol'].isin(U).astype(int)
    S['date'] = str(C.index[-1].date())
    S['lv'] = S['level'].map({'STRONG': 0, 'YES': 1, 'EARLY': 2})
    S = S.sort_values(['lv', 'signs', 'str'], ascending=[True, False, False]).drop(columns='lv')
    S.to_csv(OUT, index=False)
    core.log.info('improving %s: %s', C.index[-1].date(), S['level'].value_counts().to_dict())


if __name__ == '__main__':
    main()
