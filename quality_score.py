#!/usr/bin/env python3
"""🏅 Business quality score 0-100 for every stock in the app (state/quality_score.csv). Info only.

PARESH 14 Dec 2026 saw ifintok's 25-point "Investment Quality" checklist and asked for a better one in his own app,
"why only 25, use as many as may be best". So this is ~40 checks in 7 groups, scored out of 100:

  📈 Profitability (20)  ROCE, 3-yr ROCE, ROE, profit every year, margin vs industry, margin holding up
  🌱 Growth (18)         sales/profit 3 + 5 yr, steady yearly sales, latest quarter sales + profit
  💵 Cash quality (16)   cash flow vs profit, free cash flow years, operating cash every year, debtor days, cash cycle
  🧱 Balance sheet (14)  debt/equity, debt not rising, no dilution, debt vs cash flow
  👥 Ownership (12)      promoter stake, promoter stake trend, pledge, institutions, institutions trend
  🏰 Business (20, AI)   moat, pricing power, runway (market 5-10x sales / unorganised share), technology risk, governance, related parties, customer concentration,
                         regulation, commodity cycle, capital allocation  (Gemini, free key, cached 120 days)
  🏦 Lender health (AI)  banks / NBFCs / insurers only: asset quality, capital, funding (their ROCE, debt and
                         cash-flow checks don't apply and are marked n/a)

Each check: pass = full points, half = half points, fail = 0. A check with no data is left out (never guessed) and the
score is earned / possible x 100, so "cov" says how many checks had data. The numbers come from Screener fundamentals
already in state/fund_app.csv (fund_app.py), pledge from state/pledge.csv, guidance tone from state/guidance.csv.
Gemini only answers the judgement checks, ~15 stocks per call, a few calls a night (QUALITY_AI_BATCHES), holdings
and list stocks first, so the whole board is covered within a few weeks and then refreshed every 120 days.

Quality says nothing about price: a 90/100 business can be expensive. Not a trading rule; MID 10 / GROWTH 10 untouched.
"""
import csv, datetime as dt, json, os, re, time, urllib.request
import pandas as pd
import core

OUT = core.paper_path('quality_score.csv')
CACHE = core.paper_path('quality_ai.json')
LENDER = {'Banks', 'Finance', 'Insurance'}
AI_DAYS = 120
BATCH = 15
AI_SECONDS = 420   # stop asking after 7 minutes so the step never runs into its timeout
DEADLINE = [0.0]
MODELS = []   # model list for this run; the one that answered moves to the front (Flash is often busy at night: 503 / timeouts)

# id: (group, points, label)   the app has the same labels (QS_LABEL in app.js)
CHECKS = {
    'roce':   ('prof', 4, 'ROCE ≥ 20% (half ≥ 15%)'),
    'roce3':  ('prof', 4, '3-yr average ROCE ≥ 20% (half ≥ 15%)'),
    'roe':    ('prof', 3, 'ROE ≥ 18% (half ≥ 14%)'),
    'rocetr': ('prof', 2, 'Returns not slipping (ROCE vs its 3-yr average)'),
    'pyrs':   ('prof', 4, 'Profit in each of the last 6 years'),
    'opmind': ('prof', 3, 'Operating margin ≥ industry median'),
    'opmq':   ('prof', 2, 'Margin holding up (last quarter vs a year ago)'),
    'sg3':    ('grow', 3, 'Sales growth 3 yr ≥ 12%/yr'),
    'pg3':    ('grow', 3, 'Profit growth 3 yr ≥ 15%/yr'),
    'sg5':    ('grow', 3, 'Sales growth 5 yr ≥ 12%/yr'),
    'pg5':    ('grow', 3, 'Profit growth 5 yr ≥ 15%/yr'),
    'sstd':   ('grow', 3, 'Sales rose in at least 4 of the last 5 years'),
    'lastq':  ('grow', 3, 'Last quarter sales and profit up vs a year ago'),
    'cfonp':  ('cash', 5, 'Operating cash flow ≥ 90% of profit (3 yr)'),
    'fcf':    ('cash', 4, 'Free cash flow positive in 3+ of 5 years'),
    'cfoall': ('cash', 3, 'Operating cash flow positive every year'),
    'debtor': ('cash', 2, 'Debtor days ≤ 90 and not rising'),
    'ccc':    ('cash', 2, 'Cash cycle not getting longer'),
    'de':     ('bs',   5, 'Debt / equity ≤ 0.3 (half ≤ 0.7)'),
    'debtup': ('bs',   3, 'Debt not rising fast (≤ 25% a year)'),
    'dilute': ('bs',   4, 'No big share dilution (≤ 5% in 2 years)'),
    'debtcf': ('bs',   2, 'Debt ≤ 3 years of operating cash flow'),
    'prom':   ('own',  3, 'Promoter holding ≥ 50% (half ≥ 35%)'),
    'promchg': ('own', 3, 'Promoter stake not falling'),
    'pledge': ('own',  2, 'Promoter pledge < 5% (NSE pledge disclosures)'),
    'inst':   ('own',  2, 'FII + DII hold ≥ 10%'),
    'instchg': ('own', 2, 'Institutions not selling (last quarter)'),
    'moat':   ('biz',  3, 'Lasting moat (brand, cost, network, licence, switching cost)'),
    'pricing': ('biz', 3, 'Pricing power'),
    'runway': ('biz',  3, 'Long runway (market 5-10x its sales, or a big unorganised share to win)'),
    'tech':   ('biz',  2, 'Not at risk of being replaced by new technology'),
    'gov':    ('biz',  3, 'No governance, audit or accounting red flags'),
    'rpt':    ('biz',  1, 'Clean related-party dealings'),
    'conc':   ('biz',  2, 'Not dependent on a few customers or suppliers'),
    'reg':    ('biz',  1, 'Low regulatory risk'),
    'cycle':  ('biz',  1, 'Not tied to one commodity cycle'),
    'capal':  ('biz',  1, 'Sensible use of capital (no wild acquisitions)'),
    'guide':  ('biz',  0, 'Latest earnings call tone (info)'),
    'asset':  ('lend', 4, 'Asset quality (bad loans / claims) under control'),
    'capad':  ('lend', 3, 'Comfortable capital adequacy / solvency'),
    'fund':   ('lend', 3, 'Stable, low-cost funding (deposits / ratings)'),
}
AI_KEYS = ['moat', 'pricing', 'runway', 'tech', 'gov', 'rpt', 'conc', 'reg', 'cycle', 'capal']
LEND_KEYS = ['asset', 'capad', 'fund']
NOT_LENDER = {'roce', 'roce3', 'rocetr', 'opmind', 'opmq', 'cfonp', 'fcf', 'cfoall', 'debtor', 'ccc', 'de', 'debtup', 'debtcf'}


def num(x):
    try:
        v = float(x); return None if v != v else v
    except (TypeError, ValueError): return None


def hist(s):
    """'Mar 2022:249;Mar 2023:133' -> [249.0, 133.0]"""
    out = []
    for p in str(s or '').split(';'):
        if ':' in p:
            v = num(p.rsplit(':', 1)[1])
            if v is not None: out.append(v)
    return out


def tier(v, full, half=None, high=True):
    """1 = pass, 0.5 = half, 0 = fail, None = no data."""
    if v is None: return None
    ok = (lambda a, b: a >= b) if high else (lambda a, b: a <= b)
    if ok(v, full): return 1
    if half is not None and ok(v, half): return 0.5
    return 0


def fmt(v, unit='%', nd=0):
    return '' if v is None else f'{v:.{nd}f}{unit}'


def number_checks(r, ind_opm, pledge):
    """{id: (result, value text)} for the checks the numbers answer."""
    g = lambda k: num(r.get(k))
    c = {}
    c['roce'] = (tier(g('roce'), 20, 15), fmt(g('roce')))
    c['roce3'] = (tier(g('roce3'), 20, 15), fmt(g('roce3')))
    c['roe'] = (tier(g('roe'), 18, 14), fmt(g('roe')))
    rc, r3 = g('roce'), g('roce3')
    c['rocetr'] = ((None, '') if rc is None or r3 is None else (1 if rc >= r3 - 2 else 0.5 if rc >= r3 * 0.8 else 0, f'{rc:.0f}% vs {r3:.0f}%'))
    p = hist(r.get('p_hist'))
    if len(p) >= 4:
        neg = sum(1 for x in p if x <= 0)
        c['pyrs'] = (1 if neg == 0 else 0.5 if neg == 1 and p[-1] > 0 else 0, f'{len(p) - neg} of {len(p)} yrs')
    else: c['pyrs'] = (None, '')
    med = ind_opm.get(r.get('ind_broad'))
    opm = g('opm')
    c['opmind'] = ((None if opm is None or med is None else 1 if opm >= med else 0.5 if opm >= med - 3 else 0),
                   '' if opm is None or med is None else f'{opm:.0f}% vs {med:.0f}%')
    oq, op = g('opm_q'), g('opm_q_prev')
    c['opmq'] = ((None if oq is None or op is None else 1 if oq >= op - 1 else 0.5 if oq >= op - 3 else 0),
                 '' if oq is None or op is None else f'{oq:.0f}% vs {op:.0f}%')
    c['sg3'] = (tier(g('sg3'), 12, 8), fmt(g('sg3')))
    c['pg3'] = (tier(g('pg3'), 15, 8), fmt(g('pg3')))
    c['sg5'] = (tier(g('sg5'), 12, 8), fmt(g('sg5')))
    c['pg5'] = (tier(g('pg5'), 15, 8), fmt(g('pg5')))
    s = hist(r.get('s_hist'))
    if len(s) >= 4:
        ups = sum(1 for a, b in zip(s, s[1:]) if b > a); n = len(s) - 1
        need = n - 1   # 4 of 5 rises with 6 years of data
        c['sstd'] = (1 if ups >= need else 0.5 if ups >= need - 1 else 0, f'{ups} of {n} yrs up')
    else: c['sstd'] = (None, '')
    qs, qp = g('qs_yoy'), g('qp_yoy')
    if qs is None and qp is None: c['lastq'] = (None, '')
    else:
        ok = [x is not None and x > 0 for x in (qs, qp)]
        txt = ', '.join(t for t in ['' if qs is None else f'sales {qs:+.0f}%', '' if qp is None else f'profit {qp:+.0f}%'] if t)
        c['lastq'] = (1 if all(ok) else 0.5 if any(ok) else 0, txt)
    cf = g('cfo_np')
    c['cfonp'] = (tier(cf, 0.9, 0.6), '' if cf is None else f'{cf:.2f}x')
    f = hist(r.get('fcf_hist'))[-5:]
    c['fcf'] = ((None, '') if len(f) < 3 else (1 if sum(x > 0 for x in f) >= 3 else 0.5 if sum(x > 0 for x in f) == 2 else 0, f'{sum(x > 0 for x in f)} of {len(f)} yrs'))
    o = hist(r.get('cfo_hist'))
    c['cfoall'] = ((None, '') if len(o) < 3 else (1 if all(x > 0 for x in o) else 0.5 if sum(x <= 0 for x in o) == 1 else 0, f'{sum(x > 0 for x in o)} of {len(o)} yrs'))
    dd, dp = g('debtor_days'), g('debtor_days_prev')
    c['debtor'] = ((None, '') if dd is None else (1 if dd <= 90 and (dp is None or dd <= dp + 15) else 0.5 if dd <= 120 else 0,
                                                    f'{dd:.0f} days' + ('' if dp is None else f' (was {dp:.0f})')))
    cc, cp = g('ccc'), g('ccc_prev')
    c['ccc'] = ((None, '') if cc is None or cp is None else (1 if cc <= cp + 10 else 0.5 if cc <= cp + 30 else 0, f'{cc:.0f} days (was {cp:.0f})'))
    de = g('de')
    c['de'] = (tier(de, 0.3, 0.7, high=False), '' if de is None else f'{de:.2f}')
    d, d0 = g('debt'), g('debt_prev')
    if d is None or d0 is None: c['debtup'] = (None, '')
    elif (de is not None and de <= 0.1) or d <= max(d0 * 1.25, d0 + 10): c['debtup'] = (1, f'₹{d0:,.0f} → ₹{d:,.0f} Cr')
    else: c['debtup'] = (0.5 if d <= d0 * 1.6 else 0, f'₹{d0:,.0f} → ₹{d:,.0f} Cr')
    sh = g('sh_g2')
    c['dilute'] = (tier(sh, 5, 10, high=False), '' if sh is None else f'{sh:+.1f}% shares')
    cfo = g('cfo')
    if d is None or cfo is None: c['debtcf'] = (None, '')
    elif d <= 10 or (cfo > 0 and d <= 3 * cfo): c['debtcf'] = (1, f'{d / cfo:.1f} yrs' if cfo > 0 else 'no debt')
    else: c['debtcf'] = (0.5 if cfo > 0 and d <= 5 * cfo else 0, f'{d / cfo:.1f} yrs' if cfo > 0 else 'cash flow negative')
    pr, pc = g('prom'), g('prom_chg')
    fi, di = g('fii'), g('dii')
    inst = None if fi is None and di is None else (fi or 0) + (di or 0)
    if pr is None and inst is not None and inst >= 40:   # no promoter at all (HDFC Bank, MCX ...): widely held, not a missing number
        c['prom'] = ('na', 'no promoter, widely held'); c['promchg'] = ('na', '')
    else:
        c['prom'] = (tier(pr, 50, 35), fmt(pr, nd=1))
        c['promchg'] = (tier(pc, -1, -3), '' if pc is None else f'{pc:+.1f} pts')
    pl = pledge.get(r['symbol'])
    # 17 Dec 2026: the NSE feed works (dated quarters since 14 Dec); only a dated answer is loaded above, so below 5% now passes
    c['pledge'] = (None, '') if pl is None else ((0, f'{pl:.1f}% pledged') if pl >= 5 else (1, f'{pl:.1f}% pledged' if pl > 0 else 'none pledged'))
    c['inst'] = (tier(inst, 10, 5), fmt(inst, nd=1))
    fc, dc = g('fii_chg'), g('dii_chg')
    ic = None if fc is None and dc is None else (fc or 0) + (dc or 0)
    c['instchg'] = (tier(ic, -1, -2.5), '' if ic is None else f'{ic:+.1f} pts')
    return c


# ───────────── Gemini judgement checks (free key; cached) ─────────────
PROMPT = """You are a careful Indian equity analyst. For each NSE-listed company below, judge business quality from what
you know (annual reports, news, filings up to your knowledge). Answer each check with one letter:
Y = yes / clearly good, P = partly, N = no / a known problem, U = unsure or you don't know this company well.
Prefer U over guessing. Checks:
moat = lasting competitive advantage (brand, scale/cost, network, licence, switching cost)
pricing = can raise prices without losing customers
runway = long room to grow (10+ years): the market it can serve is at least 5-10x its current sales, or a large unorganised / untapped share it can win
tech = NOT at risk of being replaced or made obsolete by a new technology or business model (N if it is, e.g. a product that EVs, AI or digital tools are replacing)
gov = no governance, auditor, accounting or regulator red flags (N if there were any in recent years)
rpt = related-party dealings clean and small
conc = not dependent on a few customers, suppliers or one government buyer
reg = low regulatory / policy risk
cycle = earnings not tied to one commodity or price cycle
capal = sensible capital allocation (no wild diversification, overpriced acquisitions or cash hoarding at the expense of holders)
For banks, NBFCs and insurers (marked LENDER) also answer:
asset = asset quality (gross/net NPA or claims) under control and not worsening
capad = comfortable capital adequacy / solvency
fund = stable, low-cost funding (deposits, strong credit rating)
Also give "why": one plain-English line (max 25 words) naming the main strength and the main worry.
Reply with JSON only: {"SYMBOL": {"moat":"Y","pricing":"P",...,"why":"..."}, ...}

Companies (symbol | industry | market cap ₹ Cr | what it does):
"""


def gemini(lines):
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key or not lines: return {}
    if not MODELS:
        try:
            from news_email import gemini_models
            ms = gemini_models(key)
        except Exception: ms = ['gemini-flash-latest', 'gemini-flash-lite-latest']
        MODELS.extend([m for m in ms if 'lite' not in m] + [m for m in ms if 'lite' in m])
    ms = list(MODELS)
    body = json.dumps({'contents': [{'parts': [{'text': PROMPT + '\n'.join(lines)}]}],
                       'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1, 'maxOutputTokens': 8192}}).encode()
    for m in ms:
        if DEADLINE[0] and time.time() > DEADLINE[0]: break
        try:
            r = urllib.request.urlopen(urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', data=body,
                                       headers={'Content-Type': 'application/json', 'x-goog-api-key': key}), timeout=60)
            out = parse(json.loads(r.read())['candidates'][0]['content']['parts'][0]['text'])
            for v in out.values(): v['model'] = m
            if out: MODELS.remove(m); MODELS.insert(0, m)
            return out
        except Exception as e: print(f'quality AI via {m} failed: {type(e).__name__} {str(e)[:120]}', flush=True)
    return {}


def parse(t):
    j = json.loads(re.sub(r'^```(json)?|```$', '', t.strip()))
    out = {}
    for k, v in j.items():
        if not isinstance(v, dict): continue
        o = {a: str(v.get(a, 'U')).strip().upper()[:1] for a in AI_KEYS + LEND_KEYS}
        o = {a: (x if x in 'YPNU' and x else 'U') for a, x in o.items()}
        o['why'] = re.sub(r'\s+', ' ', str(v.get('why') or ''))[:200]
        out[str(k).upper().strip()] = o
    return out


def ai_refresh(f, ask=gemini, batches=None):
    cache = json.load(open(CACHE, encoding='utf-8')) if os.path.exists(CACHE) else {}
    batches = int(os.environ.get('QUALITY_AI_BATCHES', '4')) if batches is None else batches
    cut = str(dt.date.today() - dt.timedelta(days=AI_DAYS))
    pri = {'holding': 0, 'top150': 1, 'quality': 2}
    # stale after 120 days, or asked before a check was added (15 Dec: 'tech')
    todo = f[[cache.get(s, {}).get('at', '') < cut or 'tech' not in cache.get(s, {}) for s in f.symbol]].copy()
    todo['p'] = todo.why.map(pri).fillna(3)
    todo = todo.sort_values(['p', 'rank'])
    asked = 0; DEADLINE[0] = time.time() + AI_SECONDS
    for i in range(0, min(len(todo), batches * BATCH), BATCH):
        if time.time() > DEADLINE[0]: break
        part = todo.iloc[i:i + BATCH]
        lines = [f"{r.symbol} | {r.ind if isinstance(r.ind, str) else r.ind_broad} | {num(r.mcap) or 0:,.0f} | "
                 f"{re.sub(r'\s+', ' ', str(r.about))[:220]}" + (' | LENDER' if r.ind_broad in LENDER else '') for r in part.itertuples()]
        got = ask(lines)
        if not got: break
        today = str(dt.date.today())
        for s in part.symbol:
            if s in got: cache[s] = {**got[s], 'at': today}; asked += 1
    if asked:
        json.dump(cache, open(CACHE, 'w', encoding='utf-8'), indent=0, ensure_ascii=False, sort_keys=True)
    print(f'quality AI: {asked} stocks asked this run, {len(cache)} cached, {sum(1 for s in f.symbol if s not in cache)} still waiting', flush=True)
    return cache


AIV = {'Y': 1, 'P': 0.5, 'N': 0}
AIT = {'Y': 'yes', 'P': 'partly', 'N': 'no', 'U': 'unsure'}


def score(r, nc, ai, tone):
    lender = r.get('ind_broad') in LENDER
    res = dict(nc)
    a = ai.get(r['symbol'])
    for k in AI_KEYS + LEND_KEYS:
        x = (a or {}).get(k)
        res[k] = (AIV.get(x), ('AI: ' + AIT[x]) if x else '')
    res['guide'] = (None, tone or '')
    groups, earned, possible, applicable, used = {}, 0.0, 0, 0, 0
    parts = []
    for k, (grp, pts, _) in CHECKS.items():
        if lender and k in NOT_LENDER: parts.append(f'{k}|n|'); continue
        if not lender and grp == 'lend': continue
        v, txt = res.get(k, (None, ''))
        txt = str(txt).replace('|', '/').replace(';', ',')
        if v == 'na': parts.append(f'{k}|n|{txt}'); continue
        if pts: applicable += 1
        if v is None: parts.append(f'{k}|-|{txt}'); continue
        if pts:
            used += 1; earned += v * pts; possible += pts
            ge = groups.setdefault(grp, [0.0, 0]); ge[0] += v * pts; ge[1] += pts
        parts.append(f"{k}|{ {1: '1', 0.5: 'h', 0: '0'}[v] }|{txt}")
    sc = round(100 * earned / possible) if possible else None
    band = '' if sc is None else 'excellent' if sc >= 80 else 'good' if sc >= 65 else 'average' if sc >= 50 else 'weak'
    # provisional until Gemini has answered the judgement checks, or when under 60% of the checks had data
    prov = int(not a or used < 0.6 * applicable)
    out = {'symbol': r['symbol'], 'score': sc, 'band': band, 'prov': prov, 'used': used, 'applicable': applicable,
           'lender': int(lender), 'ai': int(bool(a)), 'ai_date': (a or {}).get('at', ''), 'ai_why': (a or {}).get('why', ''),
           'checks': ';'.join(parts)}
    for grp in ['prof', 'grow', 'cash', 'bs', 'own', 'biz', 'lend']:
        e = groups.get(grp)
        out[grp] = '' if not e else f'{e[0]:g}/{e[1]}'
    return out


def main():
    f = pd.read_csv(core.paper_path('fund_app.csv'))
    f = f.drop_duplicates('symbol')
    ind = f[~f.ind_broad.isin(LENDER)].groupby('ind_broad').opm.agg(['median', 'count'])
    ind_opm = {k: float(v['median']) for k, v in ind.iterrows() if v['count'] >= 5}
    pledge = {}
    if os.path.exists(core.paper_path('pledge.csv')):
        for r in csv.DictReader(open(core.paper_path('pledge.csv'), encoding='utf-8')):
            v = num(r.get('pledge'))
            if v is not None and (v > 0 or str(r.get('shp') or '') not in ('', 'nan', 'None')):   # an undated 0 = no real answer yet
                pledge[r['symbol']] = v
    tone = {}
    if os.path.exists(core.paper_path('guidance.csv')):
        for r in csv.DictReader(open(core.paper_path('guidance.csv'), encoding='utf-8')):
            if r.get('tone'): tone[r['symbol']] = f"{r['tone']} ({r.get('call', '')})".replace(' ()', '')
    ai = ai_refresh(f)
    rows = []
    for r in f.to_dict('records'):
        rows.append(score(r, number_checks(r, ind_opm, pledge), ai, tone.get(r['symbol'])))
    out = pd.DataFrame(rows)
    out['date'] = str(dt.date.today())
    out.to_csv(OUT, index=False)
    s = out.score.dropna()
    print(f"quality score: {len(s)} stocks, median {s.median():.0f}, excellent {(out.band == 'excellent').sum()}, good {(out.band == 'good').sum()}, "
          f"average {(out.band == 'average').sum()}, weak {(out.band == 'weak').sum()}, provisional {int(out.prov.sum())}", flush=True)


if __name__ == '__main__':
    main()
