#!/usr/bin/env python3
"""🌱 GROWTH list for the live app and the sheet (state/growth_list.csv, tab '🌱 GROWTH LIST'). Info only.

PARESH 6 Dec 2026: "another tab where we get these growth stocks with what they do ... from all stocks available".
Universe: every NSE stock trading at least Rs 1 Cr a day (20-day median) at a price of Rs 20 or more (~1,500 stocks),
so tiny illiquid names stay out. Fundamentals from the public Screener company page (cached; refetched when older than
30 days; GROWTH_MIN minutes of new pages per run, so the full list fills over the first ~2 weeks).
A stock is listed when TTM EPS is up 30%+ on a year ago, sales grow fast (3-yr sales growth 20%+ OR the latest quarter's
sales 25%+ above the same quarter last year) and TTM profit is positive. Each row carries what the company does
(Screener's About box), its growth numbers, valuation, whether the chart is bullish (above its 200-day average) and
good_biz = a sound business: ROCE 15%+, debt/equity 0.5 or less, 3-yr operating cash flow at least half of profit.
excel = 🏆 excellent business (strict RPEL-like bar, fund_app.excellent). Info only.
"""
import os, json, time
import numpy as np, pandas as pd
import core, fund_app

OUT = core.paper_path('growth_list.csv')

def main():
    c = core.cfg(); core.setup_logging(c, 'growth_list')
    O = core.build_ohlv(c, cal_days=420)
    C, V = O['Close'], O['Volume'].reindex_like(O['Close'])
    Cf = C.ffill(limit=5); px = Cf.iloc[-1]; t = C.index[-1]
    adv = (C * V).iloc[-20:].median()
    s200 = Cf.rolling(200, min_periods=120).mean().iloc[-1]
    r_ = lambda k: px / Cf.iloc[-1 - k] - 1 if len(Cf) > k else pd.Series(np.nan, index=px.index)
    rs = (.4 * r_(63) + .2 * r_(126) + .2 * r_(189) + .2 * r_(min(252, len(Cf) - 2))).rank(pct=True) * 98 + 1
    U = adv[(adv >= 1e7) & (px >= 20)].sort_values(ascending=False).index.tolist()
    U = [s for s in U if s not in ('GOLDBEES',)]
    budget = time.time() + 60 * float(os.environ.get('GROWTH_MIN', '15')); fetched = 0
    os.makedirs(os.path.join(c['data']['path'], 'screener'), exist_ok=True)
    held = {}
    for pid in ('growth10', 'growth20', 'growth30'):
        P = {p['id']: p for p in c.get('portfolios', [])}.get(pid)
        hp = core.paper_path(core.paper_file(P, 'holdings.json')) if P else None
        if hp and os.path.exists(hp):
            for s in (json.load(open(hp)).get('units') or {}): held.setdefault(s, []).append(pid.upper().replace('GROWTH', 'GROWTH '))
    rows = []
    for s in U:
        p = core.screener_path(c, s)
        stale = not os.path.exists(p) or time.time() - os.path.getmtime(p) > 30 * 86400
        if stale and time.time() < budget:
            core._screener_page(c, s, max_age_days=30); fetched += 1
        if not os.path.exists(p): continue
        try: o = fund_app.parse(open(p, encoding='utf-8', errors='replace').read())
        except Exception as e: core.log.warning('growth_list parse %s: %s', s, e); continue
        g = lambda k: o.get(k) if o.get(k) is not None and not (isinstance(o.get(k), float) and np.isnan(o.get(k))) else None
        eps_g, sg3, qs = g('eps_g'), g('sg3'), g('qs_g')
        if eps_g is None or eps_g < 30 or not (g('profit') or 0) > 0: continue
        if not ((sg3 is not None and sg3 >= 20) or (qs is not None and qs >= 25)): continue
        vs200 = 100 * (px[s] / s200[s] - 1) if pd.notna(s200.get(s)) else None
        rows.append({'symbol': s, 'about': o.get('about', ''), 'mcap': g('mcap'), 'price': round(float(px[s]), 2), 'pe': g('pe'),
                     'eps_g': eps_g, 'qs_g': qs, 'qp_g': g('qp_g'), 'sg3': sg3, 'pg3': g('pg3'), 'roce': g('roce'), 'de': g('de'),
                     'cr_day': round(adv[s] / 1e7, 1), 'vs200': None if vs200 is None else round(vs200, 1), 'rs': round(float(rs.get(s, np.nan)), 0) if pd.notna(rs.get(s)) else None,
                     'r6': round(100 * float(r_(126).get(s)), 1) if pd.notna(r_(126).get(s)) else None, 'bullish': int(vs200 is not None and vs200 > 0),
                     'cfo_np': g('cfo_np'), 'good_biz': int((g('roce') or 0) >= 15 and g('de') is not None and g('de') <= 0.5 and (g('cfo_np') or 0) >= 0.5),
                     'excel': fund_app.excellent(o), 'held': ' + '.join(held.get(s, [])), 'date': str(t.date())})
    if not rows: core.log.warning('growth_list: no stocks (pages fetched %d)', fetched); return
    D = pd.DataFrame(rows)
    D = D.sort_values(['good_biz', 'bullish', 'rs'], ascending=[False, False, False])
    for k in D.columns:
        if D[k].dtype.kind == 'f': D[k] = D[k].round(2)
    D.to_csv(OUT, index=False)
    have = sum(os.path.exists(core.screener_path(c, s)) for s in U)
    core.log.info('growth_list: %d growth stocks (%d bullish) from %d of %d stocks with Screener data; %d pages fetched now',
                  len(D), int(D['bullish'].sum()), have, len(U), fetched)
    try:
        import outputs
        hdr = ['Stock', 'What it does', 'EPS growth %', 'Qtr sales %', 'Qtr profit %', 'Sales 3y %', 'ROCE %', 'P/E', 'M.cap Cr', 'Rs Cr/day', 'vs 200-day %', 'RS', 'In paper']
        R = [[f'=HYPERLINK("https://www.screener.in/company/{r.symbol}/consolidated/","{r.symbol}")', r.about, r.eps_g, r.qs_g, r.qp_g, r.sg3, r.roce, r.pe, r.mcap, r.cr_day, r.vs200, r.rs, r.held]
             for r in D.fillna('').itertuples()]
        outputs.sheet(c, hdr, R, [f'🌱 GROWTH LIST — {t.date()} — {len(D)} stocks with TTM EPS +30% and fast sales growth (all NSE stocks >= Rs 1 Cr/day; '
                                  f'{have} of {len(U)} checked so far). Bullish (above 200-day average) first. Info only.'], tab='🌱 GROWTH LIST')
    except Exception as e: core.log.warning('growth_list sheet: %s', e)

if __name__ == '__main__':
    main()
