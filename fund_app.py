#!/usr/bin/env python3
"""📊 RATINGS for the live app (state/fund_app.csv). Info only: MID 10 rules are not touched.

Stocks: paper holdings, the Top 150 watch list, the Quality list and the whole all-stocks board (state/universe_board.csv,
~900 index stocks + IPOs; fills over ~2 weeks at FUND_FETCH pages per run). Also feeds the app's Screener-style screens.

Fundamentals come from the public Screener company page (no login; cached in data/screener, refreshed when older than
14 days, at most FUND_FETCH new pages per run, 8 s apart): price, market cap, P/E, book value, ROCE, ROE, TTM sales / profit /
EPS, 3-year profit growth, borrowings vs equity, promoter / FII / DII holding and their change over the last quarter.
Industry: Screener's peer breadcrumb (ind, ind_broad, ind_code) for the app's 👥 Peers card.
Derived: PEG = P/E / 3-year profit growth, Graham value = sqrt(22.5 x EPS x book value) ("IV"), price / sales, shares (Cr).

Rating (0-100, higher = better) = 50% fundamentals + 50% technicals, each a percentile within this list:
  fundamentals: ROCE 20, profit growth 3y 15, EPS growth (TTM vs a year ago) 15, PEG (low) 10, P/E (low) 5, debt/equity (low) 10,
                promoter holding 10, FII+DII change last quarter 10, price vs Graham value 5
  technicals:   the all-stocks board score (100/30/10-day returns, 200-day average, 52-week high, volume)
"""
import os, re, math, json, time, glob
import numpy as np, pandas as pd
import core

OUT = core.paper_path('fund_app.csv')

def _num(x):
    try: return float(str(x).replace(',', '').replace('%', '').replace('₹', '').strip())
    except Exception: return None

def _table(html, sec_id):
    i = html.find(f'id="{sec_id}"')
    if i < 0: return {}, []
    j = html.find('<table', i); k = html.find('</table>', j)
    t = html[j:k]
    heads = [re.sub(r'<[^>]+>', '', h).strip() for h in re.findall(r'<th[^>]*>([\s\S]*?)</th>', t)]
    rows = {}
    for row in re.findall(r'<tr[^>]*>([\s\S]*?)</tr>', t):
        cells = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', x).replace('&nbsp;', ' ')).strip() for x in re.findall(r'<td[^>]*>([\s\S]*?)</td>', row)]
        if len(cells) >= 2: rows[cells[0].replace('+', '').strip().lower()] = [_num(x) for x in cells[1:]]
    return rows, heads[1:]

def _row(rows, *names):
    for n in names:
        for k, v in rows.items():
            if k.startswith(n): return [x for x in v if x is not None]
    return []

def parse(html):
    o = {}
    top = html[html.find('id="top-ratios"'):]; top = top[:top.find('</ul>')]
    for name, val in re.findall(r'<span class="name">\s*([\s\S]*?)\s*</span>[\s\S]*?<span class="nowrap value">([\s\S]*?)</span>\s*</li>', top):
        n = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', name)).strip().lower()
        nums = [_num(x) for x in re.findall(r'<span class="number">([^<]*)</span>', val)]
        v = nums[0] if nums else None
        if n.startswith('market cap'): o['mcap'] = v
        elif n.startswith('current price'): o['price'] = v
        elif n.startswith('stock p/e'): o['pe'] = v
        elif n.startswith('book value'): o['bv'] = v
        elif n == 'roce': o['roce'] = v
        elif n == 'roe': o['roe'] = v
        elif n.startswith('dividend yield'): o['dy'] = v
    m = re.search(r'class="[^"]*\babout\b[^"]*"[^>]*>([\s\S]{20,3000}?)</div>', html)
    if m:   # what the company does (Screener's 'About' box), first sentence or two, for the app's 🌱 Growth list
        t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', m.group(1))).replace('&amp;', '&').replace('&#39;', "'").strip()
        t = re.sub(r'\[\d+\]', '', t).strip()
        out_ = ''
        for sent in re.split(r'(?<=[.!?])\s+', t):
            if len(out_) + len(sent) > 220 and out_: break
            out_ += (' ' if out_ else '') + sent
        o['about'] = out_[:240]
    pl, _ = _table(html, 'profit-loss')
    sales = _row(pl, 'sales', 'revenue'); np_ = _row(pl, 'net profit'); eps = _row(pl, 'eps in rs')
    if sales: o['sales'] = sales[-1]
    if np_: o['profit'] = np_[-1]
    if eps:
        o['eps'] = eps[-1]
        if len(eps) >= 3 and eps[-3] and eps[-3] > 0: o['eps_g'] = 100 * (eps[-1] / eps[-3] - 1)   # TTM vs last full year before
    q, _ = _table(html, 'quarters')
    qe = _row(q, 'eps in rs')
    if len(qe) >= 8:
        a, b = sum(qe[-4:]), sum(qe[-8:-4])
        if b > 0: o['eps_g'] = 100 * (a / b - 1)          # TTM EPS vs the 4 quarters a year earlier (better than annual)
    if qe: o['qeps'] = ';'.join(f'{x:g}' for x in qe[-13:])   # quarterly EPS, oldest first (for the 📈 EPS up, P/E down list)
    qs, qp = _row(q, 'sales', 'revenue'), _row(q, 'net profit')
    yoy = lambda v, i: 100 * (v[i] / v[i - 4] - 1) if len(v) >= 4 - i and v[i - 4] and v[i - 4] > 0 and v[i] is not None else None
    if len(qs) >= 5: o['qs_g'] = yoy(qs, -1)                       # latest quarter vs same quarter a year ago (CANSLIM 'C')
    if len(qp) >= 5: o['qp_g'] = yoy(qp, -1)
    if len(qp) >= 6: o['qp_prev'] = yoy(qp, -2)                     # the quarter before, to see acceleration
    for key, lab in [('pg', 'Compounded Profit Growth'), ('sg', 'Compounded Sales Growth')]:
        for yrs in (3, 5):
            m = re.search(lab + r'[\s\S]*?' + str(yrs) + r' Years:\s*</td>\s*<td>\s*(-?[\d.,]+)\s*%', html)
            if m: o[f'{key}{yrs}'] = _num(m.group(1))
    cf, _ = _table(html, 'cash-flow')
    cfo = _row(cf, 'cash from operating')
    if cfo:
        o['cfo'] = cfo[-1]
        if np_ and len(np_) >= 4 and len(cfo) >= 3 and sum(np_[-4:-1]) > 0: o['cfo_np'] = sum(cfo[-3:]) / sum(np_[-4:-1])   # 3-yr operating cash flow vs profit
    ra, _ = _table(html, 'ratios')
    rc = _row(ra, 'roce')
    if len(rc) >= 3: o['roce3'] = sum(rc[-3:]) / 3                  # 3-year average ROCE (for the 💎 Strong list)
    if rc and o.get('roce') is None: o['roce'] = rc[-1]                # top box missing on some pages (~1 in 10): last year's ROCE
    bs, _ = _table(html, 'balance-sheet')
    eq, res, bor = _row(bs, 'equity capital'), _row(bs, 'reserves'), _row(bs, 'borrowings')
    if eq and res and bor and (eq[-1] + res[-1]) > 0: o['de'] = bor[-1] / (eq[-1] + res[-1])
    sh, _ = _table(html, 'quarterly-shp')
    for key, lab in [('prom', 'promoters'), ('fii', 'fiis'), ('dii', 'diis')]:
        v = _row(sh, lab)
        if v:
            o[key] = v[-1]
            if len(v) > 1: o[key + '_chg'] = v[-1] - v[-2]
    # Screener's own industry (the peer-comparison breadcrumb, e.g. Electrical Equipment > Heavy Electrical Equipment): links to
    # /market/IN07/IN0701/IN070101/IN070101002/ ; the deepest code is the industry the Peers table groups by (app 👥 Peers card)
    mk = {}
    for code, name in re.findall(r'<a[^>]*href="/market/((?:IN\d+/)*IN\d+)/?"[^>]*>\s*([^<]{2,80}?)\s*</a>', html):
        mk.setdefault(code, re.sub(r'\s+', ' ', name).replace('&amp;', '&').strip())
    if mk:
        deep = sorted(mk, key=lambda k: k.count('IN'))
        o['ind'] = mk[deep[-1]]; o['ind_code'] = deep[-1].split('/')[-1]
        if len(deep) > 1: o['ind_broad'] = mk[deep[-2]]
    if o.get('pe') is None and o.get('price') and o.get('eps') and o['eps'] > 0: o['pe'] = round(o['price'] / o['eps'], 1)   # same gap: price / TTM EPS
    if o.get('price') and o.get('mcap'): o['shares_cr'] = o['mcap'] / o['price']
    if o.get('mcap') and o.get('sales'): o['ps'] = o['mcap'] / o['sales']
    if o.get('eps') and o.get('bv') and o['eps'] > 0 and o['bv'] > 0: o['iv'] = math.sqrt(22.5 * o['eps'] * o['bv'])
    if o.get('pe') and o.get('pg3') and o['pg3'] > 0: o['peg'] = o['pe'] / o['pg3']
    return o

def excellent(o):
    """1 if the company passes the strict RPEL-like bar (see main), else 0. o = parse() output or a fund_app row."""
    v = lambda k: (lambda x: None if x is None or (isinstance(x, float) and math.isnan(x)) else x)(o.get(k))
    ge = lambda k, lo: v(k) is not None and v(k) >= lo
    pg5 = v('pg5') if v('pg5') is not None else v('pg3')
    return int(ge('roce', 25) and ge('roce3', 20) and v('de') is not None and v('de') <= 0.3 and ge('pg3', 20)
               and pg5 is not None and pg5 >= 20 and ge('eps_g', 25) and ge('profit', 1e-9))

def pick():
    S = {}
    for p in glob.glob(os.path.join(core.HERE, 'state', 'holdings*.json')):
        try:
            h = json.load(open(p))
            for s in list(h.get('units', {})) + list((h.get('pending') or {}).get('target', [])): S.setdefault(s, 'holding')
        except Exception: pass
    for f, why, n in [('watch150.csv', 'top150', 150), ('quality_app.csv', 'quality', 250), ('quality_list.csv', 'quality', 250), ('universe_board.csv', 'board', 1000)]:
        p = core.paper_path(f)
        if os.path.exists(p):
            try:
                d = pd.read_csv(p, dtype=str)
                if f == 'quality_list.csv' and 'list' in d: d = d[d['list'].isin(['STRICT', 'BROAD'])]
                for s in d['symbol'].dropna().head(n): S.setdefault(s.strip(), why)
            except Exception: pass
    S.pop('GOLDBEES', None)
    return S

def pct(x, good_high=True):
    r = x.rank(pct=True)
    return (r if good_high else 1 - r + 1 / max(1, x.notna().sum()))

def main():
    c = core.cfg(); core.setup_logging(c, 'fund_app')
    S = pick(); budget = int(os.environ.get('FUND_FETCH', '100')); gap = c['data'].get('screener_gap_seconds', 8)
    os.makedirs(os.path.join(c['data']['path'], 'screener'), exist_ok=True)
    rows, fetched = [], 0
    for s, why in S.items():
        p = core.screener_path(c, s)
        fresh = os.path.exists(p) and time.time() - os.path.getmtime(p) < 14 * 86400
        if not fresh and fetched < budget:
            if os.path.exists(p): os.utime(p, (0, 0))      # force _screener_page to refetch
            core._screener_page(c, s, max_age_days=14); fetched += 1
        if not os.path.exists(p): continue
        try: o = parse(open(p, encoding='utf-8', errors='replace').read())
        except Exception as e: core.log.warning('fund parse %s: %s', s, e); continue
        if o: rows.append({'symbol': s, 'why': why, **o})
    if not rows: core.log.warning('fund_app: no pages'); return
    D = pd.DataFrame(rows).set_index('symbol')
    B = pd.read_csv(core.paper_path('universe_board.csv')).set_index('symbol') if os.path.exists(core.paper_path('universe_board.csv')) else pd.DataFrame()
    for k in ['score', 'r5', 'r30', 'close', 'bigvol', 'rs', 'vs50', 'vs150', 'vs200', 'up200', 'off_high', 'from_low', 'dry']:
        if k in B: D['tech' if k == 'score' else k] = B[k].reindex(D.index)
    if 'close' in D: D['price'] = D['close'].fillna(D['price']); D = D.drop(columns='close')
    g = lambda k: D[k] if k in D else pd.Series(np.nan, index=D.index)
    D['val_iv'] = g('iv') / g('price')
    flow = g('fii_chg').fillna(0) + g('dii_chg').fillna(0)
    W = [(pct(g('roce')), 20), (pct(g('pg3')), 15), (pct(g('eps_g')), 15), (pct(g('peg'), False), 10), (pct(g('pe').where(g('pe') > 0), False), 5),
         (pct(g('de'), False), 10), (pct(g('prom')), 10), (pct(flow.where(g('fii').notna() | g('dii').notna())), 10), (pct(g('val_iv')), 5)]
    num = sum(w * x.fillna(.5) for x, w in W); D['fund'] = (100 * num / sum(w for _, w in W)).round(0)
    D['tech'] = g('tech').fillna(50)
    D['rating'] = (.5 * D['fund'] + .5 * D['tech']).round(0)
    # 🏆 Excellent business (PARESH 7 Dec, RPEL-like; backtest/excellent_bt.py): ROCE 25%+ (3-yr avg 20%+), debt/equity <= 0.3,
    # profit growth 20%+/yr over 3 AND 5 years (3 if 5 not shown), TTM EPS +25%. Info only: as a portfolio rule it did not beat GROWTH 10.
    D['excel'] = [excellent(r) for r in D.to_dict('records')]
    D = D.sort_values('rating', ascending=False); D['rank'] = range(1, len(D) + 1)
    for k in D.columns:
        if D[k].dtype.kind == 'f': D[k] = D[k].round(2)
    D.reset_index().to_csv(OUT, index=False)
    core.log.info('fund_app: %d stocks rated (%d pages fetched now); top: %s', len(D), fetched, ', '.join(D.index[:6]))

if __name__ == '__main__':
    main()
