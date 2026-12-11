#!/usr/bin/env python3
"""⭐ CHEAP GROWERS (Skipper-type) for the live app (state/cheap_growers.csv). Info only: MID 10 / GROWTH 10 are not touched.

PARESH 10 Dec 2026 (Skipper: EPS 3 -> 21, P/E 60 -> 26, FII 4% -> 10%, price basing): "all these quality stocks ... I want to build".
He chose (11 Dec card) "List + breakout level, no alerts".

Backtest (backtest/breakout_bt.py, results/breakout_summary.md; 2018 to mid-2025, before tax, survivor-leaning EPS data):
  Skipper-type stocks near their highs beat NIFTY 500 by +9.5% over 6 months and +20.7% over 12 months (53% beat it).
  Waiting for a breakout added nothing (+7.4% / +9.0%, 23% fell back into the base; 2018-21 only 33% beat the index).
  So the list is the useful part; the base high is shown as a level to watch, not a buy signal.

Tests (same as the backtest), from Screener quarterly EPS (fund_app 'qeps') and the all-stocks board:
  EPS     TTM EPS up 20%+ on a year, and rising two years in a row (now > 1 year ago > 2 years ago > 0)
  CHEAP   P/E (price / TTM EPS) between 0 and 45, and either 15%+ lower than a year ago (de-rated) or PEG <= 1
  HIGHS   above the 200-day average and within 25% of the 52-week high
  LIQUID  >= Rs 3 Cr a day
PASS = all four. NEAR = EPS + CHEAP + LIQUID but not near highs yet (watch for the trend to return).
Extra info, not tested point in time (shown as tags): FII + DII change last quarter, promoter change, ROCE, D/E,
P/E vs the median of its Screener industry peers, the order-book line from the last earnings call (guidance.csv).
Base: the highest high of the 120 sessions before today (the backtest's 6-month base), its depth, and whether the stock closed
above it in the last 10 sessions on 1.5x+ average traded value (🚀), sits within 10% under it (📦) or further below (🧗).
"""
import os, re, numpy as np, pandas as pd
import core

OUT = core.paper_path('cheap_growers.csv')


def rd(name):
    p = core.paper_path(name)
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()


def ttm(qeps, k):
    try: q = [float(x) for x in str(qeps).split(';') if x != '']
    except Exception: return np.nan
    if len(q) < 4 + k: return np.nan
    return sum(q[len(q) - 4 - k:len(q) - k])


def num(x):
    try: v = float(x); return v if v == v else None
    except Exception: return None


def bases(c, syms):
    """Base high (prior 120-session high), depth, recent breakout per symbol from NSE daily prices."""
    out = {}
    try: X = core.build_ohlv(c, cal_days=260)
    except Exception as e:
        core.log.warning('cheap growers: no price history (%s)', e); return out
    C = X['Close'].ffill(limit=5); H = X.get('High', C).reindex_like(C).ffill(limit=5).fillna(C)
    L = X.get('Low', C).reindex_like(C).ffill(limit=5).fillna(C)
    V = X.get('Volume', pd.DataFrame(index=C.index, columns=C.columns)).reindex_like(C)
    TV = C * V; n = len(C)
    if n < 140: return out
    for s in syms:
        if s not in C: continue
        h, l, cl, tv = H[s].to_numpy(), L[s].to_numpy(), C[s].to_numpy(), TV[s].to_numpy()
        if np.isnan(cl[-1]): continue
        piv = np.nanmax(h[-121:-1]); lo = np.nanmin(l[-121:-1])
        o = dict(base_high=round(float(piv), 2), base_depth=round(100 * (1 - lo / piv), 1) if piv else None,
                 to_base=round(100 * (piv / cl[-1] - 1), 1))
        for k in range(1, 11):   # newest breakout first: close crosses the then-120-day high on 1.5x+ the 50-day average traded value
            i = n - k
            if i < 172: break
            pv = np.nanmax(h[i - 120:i]); pv0 = np.nanmax(h[i - 121:i - 1])
            va = np.nanmean(tv[i - 50:i])
            if cl[i] > pv and cl[i - 1] <= pv0 and va and tv[i] >= 1.5 * va:
                o.update(bo_date=str(C.index[i].date()), bo_level=round(float(pv), 2), bo_vol=round(float(tv[i] / va), 1),
                         bo_held=bool(cl[-1] >= .95 * pv))
                break
        out[s] = o
    return out


def main():
    c = core.cfg(); core.setup_logging(c, 'cheap_growers')
    F, B, G = rd('fund_app.csv'), rd('universe_board.csv'), rd('guidance.csv')
    if F.empty or 'qeps' not in F: core.log.info('cheap growers: waiting for fund_app.csv'); return
    F = F.drop_duplicates('symbol').set_index('symbol')
    B = B.drop_duplicates('symbol').set_index('symbol') if not B.empty else pd.DataFrame()
    G = G.drop_duplicates('symbol').set_index('symbol') if not G.empty else pd.DataFrame()
    # industry peer median P/E (Screener industry from fund_app 'ind', 3+ peers with a sane P/E)
    peer = {}
    if 'ind' in F:
        pe_ok = pd.to_numeric(F['pe'], errors='coerce').where(lambda x: (x > 0) & (x < 200))
        grp = pe_ok.groupby(F['ind']); med, cnt = grp.median(), grp.count()
        peer = {s: med[i] for s, i in F['ind'].items() if pd.notna(i) and cnt.get(i, 0) >= 3}
    rows = []
    for s, f in F.iterrows():
        e0, e4, e8 = ttm(f.get('qeps'), 0), ttm(f.get('qeps'), 4), ttm(f.get('qeps'), 8)
        if not all(pd.notna(x) for x in (e0, e4, e8)) or e0 <= 0 or e4 <= 0: continue
        g1 = e0 / e4 - 1
        eps_ok = g1 >= .20 and e0 > e4 > e8 > 0
        if not eps_ok: continue
        b = B.loc[s] if s in B.index else None
        px = num(b['close']) if b is not None else None
        px = px or num(f.get('price'))
        if not px: continue
        p1 = num(b.get('p1y')) if b is not None else None
        pe = px / e0; pe1 = p1 / e4 if p1 else None
        der = pe / pe1 - 1 if pe1 else None
        peg = pe / (100 * g1)
        cheap = 0 < pe <= 45 and ((der is not None and der <= -.15) or peg <= 1)
        if not cheap: continue
        vs200 = num(b.get('vs200')) if b is not None else num(f.get('vs200'))
        off = num(b.get('off_high')) if b is not None else num(f.get('off_high'))
        crd = num(b.get('cr_day')) if b is not None else None
        if crd is not None and crd < 3: continue
        highs = vs200 is not None and vs200 > 0 and off is not None and off >= -25
        fl = (num(f.get('fii_chg')) or 0) + (num(f.get('dii_chg')) or 0)
        ob = ''
        if s in G.index:
            ob = ' · '.join(x.strip() for x in str(G.loc[s].get('numbers', '')).split('·') if re.search(r'order|backlog|book', x, re.I))[:160]
        pm = peer.get(s)
        rows.append(dict(symbol=s, status='PASS' if highs else 'NEAR', price=round(px, 2), eps_ttm=round(e0, 2), eps_1y=round(e4, 2), eps_2y=round(e8, 2),
                         eps_yoy=round(100 * g1, 1), pe=round(pe, 1), pe_1y=round(pe1, 1) if pe1 else '', pe_chg=round(100 * der, 1) if der is not None else '',
                         peg=round(peg, 2), peer_pe=round(pm, 1) if pm else '', ind=f.get('ind', '') if pd.notna(f.get('ind', '')) else '',
                         vs200=vs200 if vs200 is not None else '', off_high=off if off is not None else '', rs=b.get('rs', '') if b is not None else '',
                         cr_day=crd if crd is not None else '', roce=f.get('roce', ''), de=f.get('de', ''), mcap=f.get('mcap', ''),
                         fii=f.get('fii', ''), fii_chg=f.get('fii_chg', ''), dii_chg=f.get('dii_chg', ''), inst=round(fl, 2),
                         prom_chg=f.get('prom_chg', ''), order_book=ob, about=str(f.get('about', ''))[:200]))
    D = pd.DataFrame(rows)
    if D.empty: D.to_csv(OUT, index=False); core.log.info('cheap growers: none'); return
    BS = bases(c, list(D['symbol']))
    for k in ('base_high', 'base_depth', 'to_base', 'bo_date', 'bo_level', 'bo_vol', 'bo_held'):
        D[k] = D['symbol'].map(lambda s: BS.get(s, {}).get(k, ''))
    def stage(r):
        if r['bo_date'] != '' and r['bo_held'] is True: return 'BROKE OUT'
        t = num(r['to_base'])
        if t is None: return ''
        return 'AT BASE' if t <= 3 else 'IN BASE' if t <= 10 else 'BELOW BASE'
    D['stage'] = D.apply(stage, axis=1)
    D['date'] = str(B['date'].iloc[0]) if 'date' in B and len(B) else ''
    D['o'] = D['status'].map({'PASS': 0, 'NEAR': 1})
    D['k'] = pd.to_numeric(D['to_base'], errors='coerce').fillna(99)
    D = D.sort_values(['o', 'k']).drop(columns=['o', 'k'])
    D.to_csv(OUT, index=False)
    core.log.info('cheap growers: %s; stages %s', D['status'].value_counts().to_dict(), D['stage'].value_counts().to_dict())


if __name__ == '__main__':
    main()
