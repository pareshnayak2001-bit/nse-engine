#!/usr/bin/env python3
"""📊 RATINGS for the live app (state/fund_app.csv). Info only: MID 10 rules are not touched.

Stocks: paper holdings, the Top 150 watch list, the Quality list and the whole all-stocks board (state/universe_board.csv,
~900 index stocks + IPOs; fills over ~2 weeks at FUND_FETCH pages per run). Also feeds the app's Screener-style screens.

Fundamentals come from the public Screener company page (no login; cached in data/screener, refreshed when older than
14 days, at most FUND_FETCH new pages per run, 8 s apart): price, market cap, P/E, book value, ROCE, ROE, TTM sales / profit /
EPS, 3-year profit growth, borrowings vs equity, promoter / FII / DII holding and their change over the last quarter.
Deep-verdict checks (deep_checks()): debt and its change, free cash flow by year, working-capital days, margins, share count growth.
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
    heads = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', h)).strip() for h in re.findall(r'<th[^>]*>([\s\S]*?)</th>', t)]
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
        i = html.find(lab)
        if i < 0: continue
        seg = html[i:html.find('</table>', i) if html.find('</table>', i) > 0 else i + 3000]   # only this small table: a blank
        for yrs in (3, 5):                                                                    # value must not pick up the next table's
            m = re.search(str(yrs) + r' Years:\s*</td>\s*<td>\s*(-?[\d.,]+)\s*%', seg)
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
    o.update(deep_checks(html))
    for k in ('sg3', 'pg3'):      # Screener's 3-year box blank: use the growth worked out from its yearly table (k + '_alt')
        if o.get(k) is None and o.get(k + '_alt') is not None: o[k] = o[k + '_alt']; o[k + '_calc'] = o.get(k + '_alt_yrs', 3)
    if o.get('pe') is None and o.get('price') and o.get('eps') and o['eps'] > 0: o['pe'] = round(o['price'] / o['eps'], 1)   # same gap: price / TTM EPS
    if o.get('price') and o.get('mcap'): o['shares_cr'] = o['mcap'] / o['price']
    if o.get('mcap') and o.get('sales'): o['ps'] = o['mcap'] / o['sales']
    if o.get('eps') and o.get('bv') and o['eps'] > 0 and o['bv'] > 0: o['iv'] = math.sqrt(22.5 * o['eps'] * o['bv'])
    if o.get('pe') and o.get('pg3') and o['pg3'] > 0: o['peg'] = o['pe'] / o['pg3']
    return o

def _ser(rows, heads, *names):
    """[(period, value)] for the first row whose name starts with one of names, periods aligned to the table header."""
    for n in names:
        for k, v in rows.items():
            if k.startswith(n): return [(h, x) for h, x in zip(heads[-len(v):] if len(heads) >= len(v) else heads, v)]
    return []

def deep_checks(html):
    """🔍 Deep-verdict checks (11 Dec 2026, for the app's Analyse card): the things a headline hides. All from the same
    cached Screener page: debt and its change, free cash flow (operating + investing cash) by year, working-capital /
    debtor / inventory days, operating margin (year and latest quarter vs a year ago), share count growth (equity raises,
    warrants, also bonus/split), and the latest periods so the app can show the data date."""
    o = {}
    pl, ph = _table(html, 'profit-loss'); q, qh = _table(html, 'quarters'); bs, bh = _table(html, 'balance-sheet')
    cf, ch = _table(html, 'cash-flow'); ra, rh = _table(html, 'ratios')
    last = lambda S: [(h, x) for h, x in S if x is not None]
    bor = last(_ser(bs, bh, 'borrowings'))
    if bor:
        o['debt'] = bor[-1][1]; o['bs_date'] = bor[-1][0]
        if len(bor) > 1: o['debt_prev'] = bor[-2][1]
    eqc = last(_ser(bs, bh, 'equity capital'))
    if len(eqc) >= 3: o['eqcap_raises'] = sum(1 for i in range(max(1, len(eqc) - 5), len(eqc)) if eqc[i][1] > eqc[i - 1][1] * 1.005)   # years the share capital grew (equity raise, warrants, bonus)
    cfo, cfi = dict(last(_ser(cf, ch, 'cash from operating'))), dict(last(_ser(cf, ch, 'cash from investing')))
    yrs = [h for h in cfo if h in cfi][-5:]
    if yrs:
        f = [cfo[h] + cfi[h] for h in yrs]
        o['fcf'] = round(f[-1], 2); o['fcf_neg'] = sum(1 for x in f if x < 0); o['fcf_yrs'] = len(f); o['cf_date'] = yrs[-1]
        o['fcf_hist'] = ';'.join(f'{h}:{x:g}' for h, x in zip(yrs, (round(v, 1) for v in f)))
        o['cfo_hist'] = ';'.join(f'{h}:{cfo[h]:g}' for h in yrs)
    for key, names in [('wc_days', ('working capital days',)), ('debtor_days', ('debtor days',)), ('inv_days', ('inventory days',)), ('ccc', ('cash conversion cycle',))]:
        S = last(_ser(ra, rh, *names))
        if S:
            o[key] = S[-1][1]
            if len(S) >= 3: o[key + '_prev'] = S[-3][1]      # two years earlier
    opm = last(_ser(pl, ph, 'opm', 'financing margin'))
    if opm: o['opm'] = opm[-1][1]
    half = len(qh) >= 2 and _months_apart(qh[-2], qh[-1]) == 6     # SME companies report half-years: a year ago = 2 columns back
    o['half'] = int(half); k = 3 if half else 5
    qo = last(_ser(q, qh, 'opm', 'financing margin'))
    if qo:
        o['opm_q'] = qo[-1][1]; o['q_date'] = qo[-1][0]
        if len(qo) >= k: o['opm_q_prev'] = qo[-k][1]
    qs, qp = last(_ser(q, qh, 'sales', 'revenue')), last(_ser(q, qh, 'net profit'))
    yoy = lambda S: round(100 * (S[-1][1] / S[-k][1] - 1), 1) if len(S) >= k and S[-k][1] and S[-k][1] > 0 else None
    if qs: o['q_date'] = qs[-1][0]; o['qs_hist'] = ';'.join(f'{h}:{x:g}' for h, x in qs[-8:]); o['qs_yoy'] = yoy(qs)
    if qp: o['qp_hist'] = ';'.join(f'{h}:{x:g}' for h, x in qp[-8:]); o['qp_yoy'] = yoy(qp)
    an_s, an_p = last(_ser(pl, ph, 'sales', 'revenue')), last(_ser(pl, ph, 'net profit'))
    if an_s: o['s_hist'] = ';'.join(f'{h}:{x:g}' for h, x in an_s[-6:])
    if an_p: o['p_hist'] = ';'.join(f'{h}:{x:g}' for h, x in an_p[-6:])
    # 3-year growth worked out from the yearly figures (used only when Screener leaves its own 3-year box blank, which it does when
    # the consolidated table has a gap in years): latest full year vs 3 years before; if that year is missing, 4 or 2 years before
    for key, S in (('sg3_alt', an_s), ('pg3_alt', an_p)):
        yv = {}
        for h, x in S:
            m = re.search(r'(?:Mar|Jun|Sep|Dec)\s+(\d{4})', str(h))
            if m and 'TTM' not in str(h).upper(): yv[int(m.group(1))] = x
        if not yv: continue
        y1 = max(yv); v1 = yv[y1]
        for n in (3, 4, 2):
            v0 = yv.get(y1 - n)
            if v0 and v0 > 0 and v1 and v1 > 0:
                o[key] = round(100 * ((v1 / v0) ** (1 / n) - 1), 1); o[key + '_yrs'] = n; break
    # share count = profit / EPS, per year (Screener EPS is per share); growth over ~2 years = dilution from equity raises / warrants (bonus/split also show)
    eps = dict(last(_ser(pl, ph, 'eps in rs'))); npd = dict(an_p)
    sh = [(h, npd[h] / eps[h]) for h in eps if h in npd and eps[h] and npd[h] and eps[h] > 0 and npd[h] > 0]
    if len(sh) >= 3 and sh[-3][1] > 0: o['sh_g2'] = round(100 * (sh[-1][1] / sh[-3][1] - 1), 1)
    return o

_MON = {m: i for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}
def _months_apart(a, b):
    try:
        (ma, ya), (mb, yb) = [(_MON[x.split()[0][:3].lower()], int(x.split()[-1])) for x in (a, b)]
        return (yb - ya) * 12 + mb - ma
    except Exception: return None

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
    dw = os.path.join(core.HERE, 'state', 'deep_watch.txt')     # stocks PARESH analysed in the app (deep.py): kept fresh too
    if os.path.exists(dw):
        for s in open(dw).read().split()[:300]: S.setdefault(s.strip(), 'deep')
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
