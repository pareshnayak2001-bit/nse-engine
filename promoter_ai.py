#!/usr/bin/env python3
"""Promoter-selling review for GROWTH new buys (6 Dec 2026, PARESH: "Gemini should analyse and score and then retain or throw").

The plain promoter filter (alerts.promoter_flags) skips a new buy when promoter holding fell >= 1 pt last quarter or promoters net
sold >= 1% in 90 days. That can't tell real selling from dilution, so each flagged stock goes through two steps:

 1. Share count (no AI). Shares in issue each quarter = quarterly net profit / EPS (Screener). If the company issued new shares
    (QIP, ESOP, merger, warrants) and the promoter's own share count did not fall, the % drop is dilution, not selling -> KEEP.
    Only for a holding-drop flag with no promoter sale disclosure.
 2. Gemini scores each condition 0-10 (10 = best for owning the stock) from the facts: why promoters sold (SAST / insider
    disclosures, filings), institutions (FII + DII change), shareholders (count change), growth, profitability, balance sheet,
    cash flow, valuation. Weighted score; KEEP if score >= keep_at and the 'reason' score >= reason_min, else SKIP.
 If anything fails (no key, Gemini down, no data) the plain rule stands: the stock is skipped.

Results (with every score) go to state/promoter_review.json for the app, Telegram and the signal lines. A verdict is reused for
10 days while the flag text is unchanged, so a run makes at most a couple of Gemini calls. Can't be backtested (no past Gemini).
"""
import os, re, json, time, datetime as dt, urllib.request
import pandas as pd
import core

OUT = core.paper_path('promoter_review.json')
W = {'reason': 30, 'institutions': 15, 'shareholders': 10, 'growth': 15, 'profitability': 10, 'balance_sheet': 10, 'cash_flow': 5, 'valuation': 5}
LABEL = {'reason': 'Why promoters sold', 'institutions': 'FII + DII', 'shareholders': 'Shareholders', 'growth': 'Growth',
         'profitability': 'Profitability', 'balance_sheet': 'Balance sheet', 'cash_flow': 'Cash flow', 'valuation': 'Valuation'}
KEYWORDS = re.compile(r'offer for sale|\bOFS\b|QIP|qualified institution|preferential|allot|ESOP|employee stock|pledge|encumbr|block deal|'
                      r'bulk deal|stake|merger|amalgamat|scheme of arrangement|warrant|minimum public|promoter|acquisition|SAST|disinvest', re.I)

def log(*a): core.log.info(' '.join(str(x) for x in a))

def _rows(html, sec):
    """{row name: [values aligned with heads]} and heads, from a Screener table (None where blank)."""
    import fund_app
    i = html.find(f'id="{sec}"')
    if i < 0: return {}, []
    j = html.find('<table', i); k = html.find('</table>', j); t = html[j:k]
    heads = [re.sub(r'<[^>]+>', '', h).strip() for h in re.findall(r'<th[^>]*>([\s\S]*?)</th>', t)][1:]
    out = {}
    for row in re.findall(r'<tr[^>]*>([\s\S]*?)</tr>', t):
        cells = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', x).replace('&nbsp;', ' ')).strip() for x in re.findall(r'<td[^>]*>([\s\S]*?)</td>', row)]
        if len(cells) >= 2: out[cells[0].replace('+', '').strip().lower()] = [fund_app._num(x) for x in cells[1:]]
    return out, heads

def _get(rows, *names):
    for n in names:
        for k, v in rows.items():
            if k.startswith(n): return v
    return []

def facts(c, sym, flag, sast_rows=None, anns=None):
    """Plain-text fact sheet for one stock + the share-count check. Returns (text, dilution dict or None)."""
    import fund_app
    html = core._screener_page(c, sym, max_age_days=14)
    if not html: return None, None
    f = fund_app.parse(html)
    sh, sh_h = _rows(html, 'quarterly-shp'); q, q_h = _rows(html, 'quarters'); pl, pl_h = _rows(html, 'profit-loss')
    L = [f'### {sym}', f'Flag: {flag}']
    n = min(6, len(sh_h))
    if n:
        L.append('Shareholding % by quarter (' + ', '.join(sh_h[-n:]) + '):')
        for k in ('promoters', 'fiis', 'diis', 'government', 'public', 'no. of shareholders'):
            v = _get(sh, k)
            if v: L.append(f'  {k}: ' + ', '.join('-' if x is None else f'{x:,.2f}'.rstrip('0').rstrip('.') for x in v[-n:]))
    m = min(8, len(q_h))
    if m:
        L.append('Quarterly results, Rs Cr (' + ', '.join(q_h[-m:]) + '):')
        for k, lab in (('sales', 'sales'), ('revenue', 'revenue'), ('opm', 'OPM %'), ('net profit', 'net profit'), ('eps in rs', 'EPS Rs')):
            v = _get(q, k)
            if v: L.append(f'  {lab}: ' + ', '.join('-' if x is None else f'{x:,.2f}' for x in v[-m:]))
    a = min(5, len(pl_h))
    if a:
        L.append('Annual, Rs Cr (' + ', '.join(pl_h[-a:]) + '):')
        for k, lab in (('sales', 'sales'), ('revenue', 'revenue'), ('net profit', 'net profit')):
            v = _get(pl, k)
            if v: L.append(f'  {lab}: ' + ', '.join('-' if x is None else f'{x:,.0f}' for x in v[-a:]))
    g = lambda k, fm='.1f': '-' if f.get(k) is None else format(f[k], fm)
    L.append(f"Ratios: mcap Rs {g('mcap', ',.0f')} Cr, P/E {g('pe')}, PEG {g('peg', '.2f')}, ROCE {g('roce')}%, ROE {g('roe')}%, "
             f"debt/equity {g('de', '.2f')}, 3y operating cash flow / profit {g('cfo_np', '.2f')}, profit growth 3y {g('pg3')}% 5y {g('pg5')}%, "
             f"sales growth 3y {g('sg3')}% 5y {g('sg5')}%, TTM EPS growth {g('eps_g', '.0f')}%")
    # 1. share count: shares in issue = net profit / EPS for the shareholding quarters
    dil = None
    try:
        prom, npq, epsq = _get(sh, 'promoters'), _get(q, 'net profit'), _get(q, 'eps in rs')
        idx = {h: i for i, h in enumerate(q_h)}
        def shares(h):
            i = idx.get(h)
            if i is None or i >= len(npq) or i >= len(epsq): return None
            p_, e_ = npq[i], epsq[i]
            return p_ / e_ if p_ and e_ and p_ > 0 and abs(e_) > 0.05 else None
        if len(sh_h) >= 2 and len(prom) >= 2 and prom[-1] is not None and prom[-2] is not None:
            s1, s0 = shares(sh_h[-1]), shares(sh_h[-2])
            if s1 and s0:
                grow = s1 / s0 - 1; pchg = (prom[-1] * s1) / (prom[-2] * s0) - 1
                e1 = epsq[idx[sh_h[-1]]]; e0 = epsq[idx[sh_h[-2]]]
                dil = {'shares_chg_%': round(100 * grow, 1), 'promoter_shares_chg_%': round(100 * pchg, 1),
                       'noise_%': round(300 * (0.005 / abs(e1) + 0.005 / abs(e0)), 1)}
                L.append(f"Share count (net profit / EPS): total shares {100 * grow:+.1f}% last quarter, promoter's own shares {100 * pchg:+.1f}%")
    except Exception as e: log('share count', sym, e)
    for r in (sast_rows or [])[:8]:
        L.append(f"Disclosure {r.get('date')}: {r.get('who')} {'SOLD' if r.get('sale') else 'bought'} {r.get('pct')}% "
                 f"({'promoter' if r.get('promoter') else 'other'}; mode: {r.get('mode') or '-'})")
    for d, s in (anns or [])[:12]: L.append(f'Filing {d}: {s[:160]}')
    return '\n'.join(L), dil

PROMPT = """You check Indian stocks that a momentum portfolio (mid + small caps, strong growers) wants to BUY, but whose promoter holding fell
or whose promoters sold shares. For EACH stock, score these conditions 0-10 (10 = best for owning the stock now) using ONLY the facts given:
- reason: why promoter holding fell. High (8-10): new shares issued (QIP, ESOP, merger, warrants, preferential to others) with promoter share
  count unchanged; offer-for-sale to meet the 25% minimum-public-shareholding rule; one-off sale to a strategic / large institutional investor;
  promoter-family restructuring. Middle (4-7): small one-off sale with no stated reason. Low (0-3): repeated open-market selling across quarters,
  large sale, pledge / encumbrance, promoter exiting, selling while business is weakening.
- institutions: FII + DII holding trend (rising = high, falling = low), especially in the quarter promoters sold.
- shareholders: change in number of shareholders. Count rising fast while promoters sell = shares moving to retail = low; flat or falling count
  with institutions buying = high.
- growth: sales and profit trend in the quarterly and annual numbers (accelerating = high).
- profitability: ROCE, ROE, operating margin trend.
- balance_sheet: debt/equity (low debt = high).
- cash_flow: operating cash flow vs profit (>= 0.8 = high, negative = low).
- valuation: P/E and PEG for this growth (PEG < 1.5 = high, P/E > 80 with slowing growth = low).
Use 5 for a condition with no data. Also give "why": one plain-English sentence (max 25 words) on what the promoter selling most likely means
and whether to keep the stock, naming the key numbers.
Return JSON {"<SYMBOL>": {"reason": n, "institutions": n, "shareholders": n, "growth": n, "profitability": n, "balance_sheet": n,
"cash_flow": n, "valuation": n, "why": "..."}} for every stock.

"""

def gemini(blocks, deadline):
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: log('promoter review: no GEMINI_API_KEY'); return {}
    try:
        from news_email import gemini_models
        models = gemini_models(key)
    except Exception: models = ['gemini-flash-latest', 'gemini-flash-lite-latest']
    models = [m for m in models if 'lite' in m] + [m for m in models if 'lite' not in m]   # 6 Dec run: big Flash models timed out, Flash-Lite answered in seconds
    body = json.dumps({'contents': [{'parts': [{'text': PROMPT + '\n\n'.join(blocks)}]}],
                       'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1, 'maxOutputTokens': 8192}}).encode()
    for rnd in range(2):
        for m in models:
            if time.time() > deadline: return {}
            try:
                r = urllib.request.urlopen(urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', data=body,
                                                                  headers={'Content-Type': 'application/json', 'x-goog-api-key': key}), timeout=75)
                t = json.loads(r.read())['candidates'][0]['content']['parts'][0]['text']
                j = json.loads(re.sub(r'^```(json)?|```$', '', t.strip()))
                return {str(k).upper(): dict(v, model=m) for k, v in j.items() if isinstance(v, dict)}
            except Exception as e: log(f'promoter review via {m} failed: {type(e).__name__} {str(e)[:100]}')
        time.sleep(15)
    return {}

def _anns(sym, days=150):
    import glob
    fs = sorted(glob.glob(os.path.join(core.HERE, 'collect', 'announcements', '*.csv')))[-6:]
    if not fs: return []
    a = pd.concat([pd.read_csv(f, dtype=str) for f in fs], ignore_index=True).fillna('')
    a = a[(a['symbol'] == sym) & a['subject'].str.contains(KEYWORDS)].drop_duplicates('subject')
    d = pd.to_datetime(a['pub'].str[:11], format='%d-%b-%Y', errors='coerce')
    a = a.assign(d=d)[d >= pd.Timestamp.now() - pd.Timedelta(days=days)].sort_values('d', ascending=False)
    return [(r.d.strftime('%d %b %Y'), re.sub(r'\s+', ' ', r.subject)) for r in a.itertuples()]

def review(c, flags, cfg=None, budget_s=300):
    """flags {sym: plain-rule reason} -> {sym: verdict dict with 'keep'}. A stock missing from the result stays skipped."""
    cfg = cfg or {}
    keep_at, reason_min = float(cfg.get('keep_at', 6.5)), float(cfg.get('reason_min', 5))
    deadline = time.time() + budget_s
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    today = dt.date.today()
    fresh = lambda v, w: v.get('flag') == w and (today - dt.date.fromisoformat(v.get('date', '2000-01-01'))).days <= 10
    out, todo, blocks = {}, [], []
    X = None
    try:
        import alerts
        nse = alerts.NSE()
        if nse.ok: X = alerts.sast(nse, set(flags), today, days=180)
    except Exception as e: log('promoter review: SAST fetch failed', e)
    for s, w in flags.items():
        if s in old and fresh(old[s], w): out[s] = old[s]; continue
        sr = X[X['symbol'] == s].sort_values('date', ascending=False).to_dict('records') if X is not None and len(X) else []
        try: txt, dil = facts(c, s, w, sr, _anns(s))
        except Exception as e: log('promoter review facts', s, e); continue
        if not txt: continue
        sold = 'net sold' in w or any(r.get('promoter') and r.get('sale') for r in sr)
        # EPS is rounded to 2 decimals, so small share changes are noise: need >= 2% more shares (more for tiny EPS)
        if dil and not sold and dil['shares_chg_%'] >= max(2.0, dil.get('noise_%', 0)) and dil['promoter_shares_chg_%'] >= -0.5:
            out[s] = {'keep': True, 'step': 'dilution', 'score': None, 'flag': w, 'date': str(today), **dil,
                      'why': f"New shares issued (+{dil['shares_chg_%']:.1f}%), promoter's own shares {dil['promoter_shares_chg_%']:+.1f}%: dilution, not selling."}
            continue
        todo.append(s); blocks.append(txt + (f"\nShare-count check: {dil}" if dil else ''))
    for i in range(0, len(todo), 8):
        G = gemini(blocks[i:i + 8], deadline)
        for s in todo[i:i + 8]:
            v = G.get(s)
            if not v: continue
            sc = {}
            for k in W:
                try: sc[k] = max(0.0, min(10.0, float(v.get(k, 5))))
                except Exception: sc[k] = 5.0
            tot = round(sum(sc[k] * W[k] for k in W) / sum(W.values()), 1)
            out[s] = {'keep': tot >= keep_at and sc['reason'] >= reason_min, 'step': 'gemini', 'score': tot, 'scores': sc, 'flag': flags[s],
                      'date': str(today), 'why': re.sub(r'\s+', ' ', str(v.get('why', ''))).strip()[:240], 'model': v.get('model')}
    keep = {k: v for k, v in old.items() if k not in flags and (today - dt.date.fromisoformat(v.get('date', '2000-01-01'))).days <= 60}
    keep.update(out)
    json.dump(keep, open(OUT, 'w'), indent=1, ensure_ascii=False)
    log('promoter review: %d flagged, %d reviewed, kept %s' % (len(flags), len(out), [s for s, v in out.items() if v['keep']]))
    return out

def line(s, v):
    if v.get('step') == 'dilution': return f"{s} KEPT (dilution check): {v['why']}"
    return f"{s} {'KEPT' if v['keep'] else 'SKIPPED'} (Gemini {v['score']}/10, reason {v['scores']['reason']:.0f}): {v['why']}"
