#!/usr/bin/env python3
"""💎 STRONG SHARES for the live app (state/strong_list.csv + state/strong_notes.json). Info only: no portfolio rule uses it.

PARESH 7 Dec 2026: "how can I make Gemini give me only strong shares". The numbers come from fund_app.csv (Screener pages,
~900 stocks) and quality_app.csv (P/E 5-year median); Gemini only writes a short "why strong / main risk" note for the top 15.

A stock is STRONG only if all 8 tests pass (a test with no data counts as a fail, except where noted):
 1 ROCE >= 20% and 3-year average ROCE >= 18% (if known)     banks/finance: ROE >= 15%
 2 Debt/equity <= 0.5                                        banks/finance: skipped
 3 Profit growth >= 20%/yr over 3 years and 5 years (5y if known)
 4 TTM EPS +20% vs a year ago and the latest quarter's profit not below the same quarter last year
 5 Operating cash flow >= 70% of profit over 3 years          banks/finance: skipped
 6 Promoter holding not cut by more than 1 point last quarter (passes if unknown)
 7 Price above the 200-day average
 8 P/E positive and at most 2x its own 5-year median (if known), else PEG <= 2.5
🏛 LEADER (L&T-type big steady companies, PARESH 7 Dec): market cap >= Rs 50,000 Cr, ROCE or ROE >= 15%, profit growth >= 10%/yr
over 3 years, TTM EPS not falling, cash flow >= 60% of profit (finance skipped), debt/equity <= 1.5 (group finance arms carry debt),
promoter not cut by 1+ pt, price above the 200-day average.
7-of-8 stocks are kept as "near miss".
💤 UNDER = "Strong business but underperformer" (PARESH 7 Dec, after AJAXENGG): not STRONG/LEADER/NEAR, but the business tests pass
(ROCE 20%+ with 3-yr avg 18%+, or only 3-yr avg 20%+ known; finance ROE 15%+; debt/equity <= 0.5; cash flow >= 70% of profit; promoter
not cut by 1+ pt). 'failed' shows what lags: growth, EPS, trend, valuation, or RS below 70. A watch list for a turn, info only.
Order "best first" = score 0-100: 50% business (percentiles among ~900 stocks: ROCE/ROE 30, profit growth 3y 25, EPS growth 20,
cash flow 10, low debt 15) + 50% performance (RS rating = price strength vs all stocks). Returns 1M / 100D shown for the app.
"""
import os, re, json, time, datetime as dt, urllib.request
import numpy as np, pandas as pd
import core

OUT = core.paper_path('strong_list.csv'); NOTES = core.paper_path('strong_notes.json')
NOTE_TOP, NOTE_DAYS = 15, 7

def num(r, k):
    v = r.get(k)
    try: v = float(v)
    except Exception: return None
    return None if np.isnan(v) else v

def trend(r):
    """% above the 200-day average; a young listing without one (17 Dec 2026) uses its average since listing instead."""
    v = num(r, 'vs200')
    if v is None and num(r, 'vs_list') is not None: return num(r, 'vs_list'), 'vs average since listing (new listing)'
    return v, 'vs 200-day'

def leader(r):
    fin = bool(r.get('fin'))
    mc, roce, roe, pg3, eps_g = num(r, 'mcap'), num(r, 'roce'), num(r, 'roe'), num(r, 'pg3'), num(r, 'eps_g')
    de, cfo, prom, vs200 = num(r, 'de'), num(r, 'cfo_np'), num(r, 'prom_chg'), trend(r)[0]
    return (mc is not None and mc >= 50000 and max(roce or 0, roe or 0) >= 15 and pg3 is not None and pg3 >= 10 and eps_g is not None and eps_g >= 0
            and (fin or (cfo is not None and cfo >= .6)) and (fin or de is None or de <= 1.5) and (prom is None or prom >= -1) and vs200 is not None and vs200 > 0)

def business_ok(r):
    fin = bool(r.get('fin'))
    roce, roce3, roe, de, cfo, prom = num(r, 'roce'), num(r, 'roce3'), num(r, 'roe'), num(r, 'de'), num(r, 'cfo_np'), num(r, 'prom_chg')
    if prom is not None and prom < -1: return False
    if fin: return roe is not None and roe >= 15
    q = (roce is not None and roce >= 20 and (roce3 is None or roce3 >= 18)) or (roce is None and roce3 is not None and roce3 >= 20)
    return q and de is not None and de <= .5 and cfo is not None and cfo >= .7

def tests(r):
    fin = bool(r.get('fin'))
    roce, roce3, roe = num(r, 'roce'), num(r, 'roce3'), num(r, 'roe')
    pg3, pg5, eps_g, qp_g = num(r, 'pg3'), num(r, 'pg5'), num(r, 'eps_g'), num(r, 'qp_g')
    de, cfo, prom, vs200, pe, med, peg = num(r, 'de'), num(r, 'cfo_np'), num(r, 'prom_chg'), num(r, 'vs200'), num(r, 'pe'), num(r, 'pe_med'), num(r, 'peg')
    f = lambda x, d=0: '?' if x is None else f'{x:.{d}f}'
    T = []
    if fin: T.append(('ROE', roe is not None and roe >= 15, f'ROE {f(roe)}%'))
    else: T.append(('ROCE', roce is not None and roce >= 20 and (roce3 is None or roce3 >= 18), f'ROCE {f(roce)}% (3y {f(roce3)}%)'))
    T.append(('Debt', True if fin else (de is not None and de <= .5), 'finance' if fin else f'D/E {f(de, 2)}'))
    T.append(('Profit growth', pg3 is not None and pg3 >= 20 and (pg5 is None or pg5 >= 20), f'profit 3y {f(pg3)}% 5y {f(pg5)}%'))
    T.append(('EPS', eps_g is not None and eps_g >= 20 and (qp_g is None or qp_g >= 0), f'EPS {f(eps_g)}%, last qtr profit {f(qp_g)}%'))
    T.append(('Cash flow', True if fin else (cfo is not None and cfo >= .7), 'finance' if fin else f'cash/profit {f(cfo, 2)}'))
    T.append(('Promoter', prom is None or prom >= -1, f'promoter {f(prom, 1)} pt'))
    vs200, tl = trend(r)
    T.append(('Trend', vs200 is not None and vs200 > 0, f'{f(vs200)}% {tl}'))
    if med and med > 0: T.append(('Valuation', pe is not None and 0 < pe <= 2 * med, f'P/E {f(pe)} vs median {f(med)}'))
    else: T.append(('Valuation', pe is not None and pe > 0 and peg is not None and peg <= 2.5, f'P/E {f(pe)}, PEG {f(peg, 1)}'))
    return T

PROMPT = """You are a strict Indian equity analyst. Each stock below passed strict tests (high return on capital, controlled debt, profit growth,
EPS not falling, cash flow backs profit, promoter steady, price above its 200-day average). For each, write in plain simple English:
 "why": one line, the main reason this business is strong (use the numbers and what the company does),
 "risk": one line, the biggest thing that could go wrong (valuation, cyclicality, concentration, competition, etc.).
Use ONLY the data given; do not invent numbers. Reply as JSON: {"SYMBOL": {"why": "...", "risk": "..."}, ...}

"""

def gemini(blocks):
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key or not blocks: return {}
    try:
        from news_email import gemini_models
        ms = gemini_models(key)
    except Exception: ms = ['gemini-flash-latest', 'gemini-flash-lite-latest']
    ms = [m for m in ms if 'lite' in m] + [m for m in ms if 'lite' not in m]
    body = json.dumps({'contents': [{'parts': [{'text': PROMPT + '\n\n'.join(blocks)}]}],
                       'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.2, 'maxOutputTokens': 8192}}).encode()
    for m in ms:
        try:
            r = urllib.request.urlopen(urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', data=body,
                                       headers={'Content-Type': 'application/json', 'x-goog-api-key': key}), timeout=90)
            t = json.loads(r.read())['candidates'][0]['content']['parts'][0]['text']
            j = json.loads(re.sub(r'^```(json)?|```$', '', t.strip()))
            return {str(k).upper(): v for k, v in j.items() if isinstance(v, dict)}
        except Exception as e: core.log.warning('strong notes via %s failed: %s %s', m, type(e).__name__, str(e)[:100])
    return {}

def build():
    F = pd.read_csv(core.paper_path('fund_app.csv'))
    Q = core.paper_path('quality_app.csv')
    if os.path.exists(Q):
        q = pd.read_csv(Q).drop_duplicates('symbol').set_index('symbol')
        for k in ['pe_med', 'fin']:
            if k in q: F[k] = F['symbol'].map(q[k])
    S = core.paper_path('sectors.csv')
    sec = pd.read_csv(S).drop_duplicates('symbol').set_index('symbol')['sector'] if os.path.exists(S) else pd.Series(dtype=str)
    F['sector'] = F['symbol'].map(sec)
    finq = F['fin'].astype(str).str.lower().isin(['true', '1']) if 'fin' in F else False
    F['fin'] = finq | F['sector'].fillna('').str.contains('Financial') | (F['de'].isna() & F['roce'].isna() & F['roe'].notna())
    P = lambda k, hi=True: F[k].rank(pct=True, ascending=hi).fillna(.5) if k in F else pd.Series(.5, index=F.index)
    q = F['roce'].where(~F['fin'], F['roe']).fillna(F['roe'])
    biz = (30 * q.rank(pct=True).fillna(.5) + 25 * P('pg3') + 20 * P('eps_g') + 10 * P('cfo_np') + 15 * P('de', False).where(~F['fin'], .5)) / 100
    F['score'] = (50 * biz + 50 * F['rs'].rank(pct=True).fillna(.5)).round(0) if 'rs' in F else (100 * biz).round(0)
    B = core.paper_path('universe_board.csv')
    if os.path.exists(B):
        b = pd.read_csv(B).drop_duplicates('symbol').set_index('symbol')
        for k in ['r30', 'r100', 'vs_list']:
            if k in b: F[k] = F['symbol'].map(b[k])
    rows = []
    for r in F.to_dict('records'):
        T = tests(r); n = sum(ok for _, ok, _ in T)
        st = 'STRONG' if n == 8 else 'LEADER' if leader(r) else 'NEAR' if n == 7 else 'UNDER' if business_ok(r) else None
        if not st: continue
        fl = [f'{k}: {d}' for k, ok, d in T if not ok and not (st == 'UNDER' and k in ('ROCE', 'ROE', 'Debt', 'Cash flow', 'Promoter'))]
        rs_ = num(r, 'rs')
        if st == 'UNDER' and (rs_ is None or rs_ < 70): fl.append(f"RS {'?' if rs_ is None else f'{rs_:.0f}'}")
        rows.append({'symbol': r['symbol'], 'status': st, 'passed': n, 'score': r['score'],
                     'failed': '; '.join(fl),
                     'detail': ' | '.join(d for _, _, d in T), 'about': r.get('about') or '', 'sector': r.get('sector') or '',
                     **{k: r.get(k) for k in ['price', 'mcap', 'pe', 'roce', 'roce3', 'roe', 'de', 'pg3', 'pg5', 'eps_g', 'qp_g', 'cfo_np', 'prom', 'prom_chg',
                                              'vs200', 'rs', 'tech', 'r30', 'r100', 'off_high', 'rating']}})
    D = pd.DataFrame(rows)
    if D.empty: return D
    D['order'] = D['status'].map({'STRONG': 3, 'LEADER': 2, 'NEAR': 1, 'UNDER': 0})
    D = D.sort_values(['order', 'score', 'rs'], ascending=False, na_position='last').drop(columns='order').reset_index(drop=True)
    D['date'] = dt.date.today().isoformat()
    return D

def main():
    c = core.cfg(); core.setup_logging(c, 'strong_list')
    D = build()
    if D.empty: core.log.warning('strong_list: none'); return
    old = json.load(open(NOTES)) if os.path.exists(NOTES) else {}
    today = dt.date.today()
    top = list(D.loc[D['status'] == 'STRONG', 'symbol'][:NOTE_TOP]) + list(D.loc[D['status'] == 'LEADER', 'symbol'][:10])
    todo = [s for s in top if s not in old or (today - dt.date.fromisoformat(old[s].get('date', '2000-01-01'))).days > NOTE_DAYS]
    if todo:
        R = D.set_index('symbol')
        blocks = [f"{s} ({R.at[s, 'sector']}): {R.at[s, 'about']}\n{R.at[s, 'detail']} | market cap Rs {R.at[s, 'mcap']} Cr | RS {R.at[s, 'rs']}" for s in todo]
        got = gemini(blocks)
        for s, v in got.items():
            if s in todo: old[s] = {'why': str(v.get('why', ''))[:300], 'risk': str(v.get('risk', ''))[:300], 'date': today.isoformat()}
        core.log.info('strong_list: Gemini notes %d/%d', len([s for s in todo if s in got]), len(todo))
    old = {s: v for s, v in old.items() if s in set(D['symbol'])}
    json.dump(old, open(NOTES, 'w'), indent=1, ensure_ascii=False)
    D['why'] = D['symbol'].map(lambda s: old.get(s, {}).get('why', '')); D['risk'] = D['symbol'].map(lambda s: old.get(s, {}).get('risk', ''))
    for k in D.columns:
        if D[k].dtype.kind == 'f': D[k] = D[k].round(2)
    D.to_csv(OUT, index=False)
    core.log.info('strong_list: %d STRONG, %d LEADER, %d near miss, %d strong-but-underperformer; top: %s', (D['status'] == 'STRONG').sum(), (D['status'] == 'LEADER').sum(), (D['status'] == 'NEAR').sum(), (D['status'] == 'UNDER').sum(),
                  ', '.join(D.loc[D['status'] == 'STRONG', 'symbol'][:10]))

if __name__ == '__main__':
    main()
