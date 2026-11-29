#!/usr/bin/env python3
"""Smart-money tracker (information only; it never changes the MID 10 rule).

What well-known investors (Kacholia, Kedia, Dolly Khanna, Mukul Agrawal, Damani, ...) and mutual funds hold and trade,
and where that overlaps with the paper portfolios (MID 10 first).

Free, official NSE sources (www.nseindia.com JSON API, cookies from a filings page, same as alerts.py):
  corporate-share-holdings-master       latest quarterly shareholding filing of every company (one call), plus date ranges
                                        for the previous quarter; each filing's XBRL lists every public holder above 1%
                                        by name and the category totals (mutual funds, FPIs, insurers, promoters ...)
  corporate-sast-reg29                  SAST disclosures (anyone crossing 5%, then every 2% move)
  historicalOR/bulk-block-short-deals   block deals (bulk deals come from collector.py's daily NSE bulk.csv: the API cuts at 70 rows)

Limits, said plainly: holdings below 1% are not disclosed, so "NEW" can mean "crossed 1%" and "EXIT" can mean "fell below 1%".
Shareholding is quarterly (filed up to 21 days after the quarter); deals and SAST fill in the months between.
Monthly scheme-by-scheme mutual-fund portfolios are not in one free file, so funds are tracked through the quarterly
mutual-fund total per stock, the named schemes above 1%, and bulk/block deals by funds.

  python smart_money.py                 refresh (new filings only, within SM_BUDGET_MIN minutes, default 60), summary, sheet tab, Telegram
  python smart_money.py --no-outputs    refresh + summary only
State (committed): state/smart_money/  filings.csv holders.csv cats.csv deals.csv sast.csv summary.json sent.txt"""
import os, re, io, sys, glob, json, html, time, argparse, datetime as dt
import pandas as pd
import core, outputs

DIR = os.path.join(core.HERE, 'state', 'smart_money')
TAB = '🧠 SMART MONEY'
F = lambda d: d.strftime('%d-%m-%Y')
MF_RX = r'MUTUAL\s*FUND|\bMF\b|\bA/C\b.*FUND|\bUTI\b'
# categories of the public shareholding section of the filing (everything else is the promoter side)
PUBLIC = ('MutualFundsOrUTI', 'VentureCapitalFunds', 'AlternativeInvestmentFunds', 'Banks', 'InsuranceCompanies', 'ProvidentFundsOrPensionFunds',
          'AssetReconstructionCompanies', 'SovereignWealthFundsDomestic', 'NBFCsRegisteredWithRBI', 'OtherFinancialInstitutions', 'OtherInstitutionsDomestic',
          'ForeignDirectInvestment', 'ForeignVentureCapitalInvestors', 'SovereignWealthFundsForeign', 'InstitutionsForeignPortfolioInvestorCategoryOne',
          'InstitutionsForeignPortfolioInvestorCategoryTwo', 'OverseasDepositories', 'OtherInstitutionsForeign', 'DirectorsAndDirectorsRelatives',
          'KeyManagerialPersonnel', 'RelativesOfPromotersOtherThanPromoterGroup', 'InvestorEducationAndProtectionFund',
          'ResidentIndividualShareholdersHoldingNominalShareCapitalUpToRsTwoLakh', 'ResidentIndividualShareholdersHoldingNominalShareCapitalInExcessOfRsTwoLakh',
          'NonResidentIndians', 'ForeignNationals', 'ForeignCompanies', 'BodiesCorporate', 'OtherNonInstitutions', 'AssociateCompaniesOrSubsidiaries')
CATS = {'promoter': 'ShareholdingOfPromoterAndPromoterGroup', 'mf': 'MutualFundsOrUTI', 'fpi': 'InstitutionsForeignPortfolioInvestorCategoryOne',
        'fpi2': 'InstitutionsForeignPortfolioInvestorCategoryTwo', 'insurance': 'InsuranceCompanies', 'aif': 'AlternativeInvestmentFunds',
        'dii': 'InstitutionsDomestic', 'fii': 'InstitutionsForeign', 'big_indiv': 'ResidentIndividualShareholdersHoldingNominalShareCapitalInExcessOfRsTwoLakh',
        'public': 'PublicShareholding'}

def p(name): os.makedirs(DIR, exist_ok=True); return os.path.join(DIR, name)
def load(name, **kw):
    f = p(name)
    return pd.read_csv(f, dtype=str, keep_default_na=False, **kw) if os.path.exists(f) else pd.DataFrame()
def pdate(s):
    try: return pd.to_datetime(str(s).strip()[:11], format='%d-%b-%Y').date()
    except Exception:
        try: return pd.to_datetime(str(s).strip()[:11], dayfirst=True).date()
        except Exception: return None

FOREIGN = set()
def investors(c):
    sm = c.get('smart_money') or {}
    inv = dict(sm.get('investors') or {})
    for k, v in (sm.get('foreign') or {}).items(): FOREIGN.add(k); inv[k] = v
    return {k: re.compile(v, re.I) for k, v in inv.items()}
def no_alert(c, client):
    rx = (c.get('smart_money') or {}).get('no_deal_alerts')
    return bool(rx and re.search(rx, str(client), re.I))
def who(name, INV):
    for k, rx in INV.items():
        if rx.search(str(name)): return k
    return ''

def portfolios(c):
    """{symbol: [tab, ...]} for the stocks each paper portfolio holds (MID 10's pending buy list before its first fill)."""
    out = {}
    for pf in c.get('portfolios', []):
        hp = core.paper_path(core.paper_file(pf, 'holdings.json'))
        if not os.path.exists(hp): continue
        st = json.load(open(hp))
        syms = list(st.get('units', {})) or list((st.get('pending') or {}).get('target', []))
        if not syms:   # restarted portfolio: the last signal's buy list until the next fill
            sp = os.path.join(core.HERE, core.paper_file(pf, 'latest_signal.txt'))
            if os.path.exists(sp):
                m = re.search(r'^BUY \(\d+\): (.+)$', open(sp).read(), re.M)
                syms = [x.strip() for x in m.group(1).split(',') if x.strip() and x.strip() != '—'] if m else []
        for s in syms: out.setdefault(s, []).append(pf.get('sheet_tab', pf['id']).replace('🚀 ', ''))
    return out

# ───────────────────────── shareholding filings ─────────────────────────
def is_qtr_end(d): return d is not None and (d.month, d.day) in ((3, 31), (6, 30), (9, 30), (12, 31))

def rec(r):
    d = pdate(r.get('date'))
    if not is_qtr_end(d) or not r.get('xbrl') or not r.get('symbol'): return None
    return {'symbol': r['symbol'].strip(), 'qtr': d.isoformat(), 'recordId': str(r.get('recordId', '')), 'xbrl': r['xbrl'],
            'filed': str(pdate(r.get('broadcastDate') or r.get('submissionDate')) or ''), 'name': r.get('name', '')}

def prev_qtr(q):
    d = dt.date.fromisoformat(q)
    return (dt.date(d.year, d.month - 2, 1) - dt.timedelta(days=1)).isoformat()   # day before the quarter's first day

def listings(n, meta):
    """Index of filings: the latest of every company (one call) + the previous quarter (date-range calls, once per quarter)."""
    rows = [x for x in map(rec, n.get('corporate-share-holdings-master', index='equities') or []) if x]
    if not rows: raise RuntimeError('NSE shareholding list empty (session blocked?)')
    q_now = pd.Series([r['qtr'] for r in rows]).mode()[0]
    done = set(meta.get('windows', []))
    for q in [q_now, prev_qtr(q_now)]:
        if q in done: continue
        a = dt.date.fromisoformat(q) + dt.timedelta(days=1); end = min(a + dt.timedelta(days=80), dt.date.today())
        while a <= end:
            b = min(a + dt.timedelta(days=6), end)
            got = [x for x in map(rec, n.get('corporate-share-holdings-master', index='equities', from_date=F(a), to_date=F(b)) or []) if x]
            rows += got; core.log.info('filings %s..%s: %d', a, b, len(got)); a = b + dt.timedelta(days=1)
        if q != q_now: done.add(q)      # the current quarter is re-listed each run until it is the previous one
    meta['windows'] = sorted(done); meta['q_now'] = q_now
    return pd.DataFrame(rows).astype(str)

def parse(raw):
    x = raw.decode('utf-8', 'replace')
    facts = lambda tag: dict(re.findall(rf'<[\w-]+:{tag} contextRef="([^"]+)"[^>]*>([^<]*)<', x))   # any namespace prefix (older filings)
    pct, names = facts('ShareholdingAsAPercentageOfTotalNumberOfShares'), facts('NameOfTheShareholder')
    f = lambda v: round(float(v) * 100, 2) if v not in (None, '') else ''
    cats = {k: f(pct.get(f'{v}_ContextI')) for k, v in CATS.items()}
    hold = []
    for ctx, nm in names.items():
        k = ctx[2:] if ctx.startswith('D_') else ctx; cat = k.split('_Context')[0]
        if cat.startswith('DetailsOfSharesHeldBy'): cat = cat[len('DetailsOfSharesHeldBy'):]   # most public categories are written this way
        cat = {'InstitutionsForeignPortfolioInvestorOne': 'InstitutionsForeignPortfolioInvestorCategoryOne',
               'InstitutionsForeignPortfolioInvestorTwo': 'InstitutionsForeignPortfolioInvestorCategoryTwo'}.get(cat, cat)
        v = pct.get(k)
        if cat not in PUBLIC or cat == 'InvestorEducationAndProtectionFund' or v in (None, ''): continue
        v = f(v)
        if v and v > 0: hold.append({'cat': cat, 'holder': html.unescape(nm).strip()[:90], 'pct': v})
    return cats, hold

def refresh(n, c, budget_min):
    meta = json.load(open(p('meta.json'))) if os.path.exists(p('meta.json')) else {}
    L = listings(n, meta)
    old = load('filings.csv')
    allf = pd.concat([old, L], ignore_index=True) if len(old) else L
    allf['rid'] = pd.to_numeric(allf['recordId'], errors='coerce').fillna(0)
    allf['parsed'] = allf.get('parsed', '').replace('', 'n') if 'parsed' in allf else 'n'
    allf['parsed'] = allf['parsed'].fillna('n')
    # a revision replaces the earlier filing of the same quarter; keep each company's 2 newest quarters
    allf = allf.sort_values(['parsed', 'rid']).drop_duplicates(['symbol', 'qtr', 'recordId'], keep='last')
    allf = allf.sort_values('rid').drop_duplicates(['symbol', 'qtr'], keep='last')
    allf = allf.sort_values(['symbol', 'qtr']).groupby('symbol').tail(2)
    H, Cc = load('holders.csv'), load('cats.csv')
    todo = allf[allf['parsed'] != 'y'].copy()
    prio = set(portfolios(c))
    try: prio |= set(pd.read_csv(core.paper_path('candidates.csv'))['symbol'])
    except Exception: pass
    todo['prio'] = (~todo['symbol'].isin(prio)).astype(int)
    todo = todo.sort_values(['prio', 'qtr'], ascending=[True, False])
    t0, hrows, crows, ok = time.time(), [], [], set()
    core.log.info('smart money: %d filings indexed, %d to read (budget %d min)', len(allf), len(todo), budget_min)
    for i, r in enumerate(todo.itertuples()):
        if time.time() - t0 > budget_min * 60: core.log.info('time budget reached; %d filings left for the next run', len(todo) - i); break
        try: raw = core.http_get(r.xbrl, tries=2, backoff=3)
        except Exception as e: core.log.info('xbrl %s %s: %s', r.symbol, r.qtr, e); continue
        if not raw: ok.add(r.Index); continue
        try: cats, hold = parse(raw)
        except Exception as e: core.log.info('parse %s: %s', r.symbol, e); continue
        crows.append({'symbol': r.symbol, 'qtr': r.qtr, **cats})
        hrows += [{'symbol': r.symbol, 'qtr': r.qtr, **h} for h in hold]
        ok.add(r.Index); time.sleep(0.3)
        if i % 200 == 0: core.log.info('  read %d / %d', i, len(todo))
    allf.loc[list(ok), 'parsed'] = 'y'
    keep = set(zip(allf['symbol'], allf['qtr']))
    def merge(old, new):
        D = pd.concat([old, pd.DataFrame(new).astype(str)], ignore_index=True) if len(old) else pd.DataFrame(new).astype(str)
        if D.empty: return D
        D = D[[k in keep for k in zip(D['symbol'], D['qtr'])]]
        return D
    if crows:   # a re-read filing replaces its old rows
        newk = {(r['symbol'], r['qtr']) for r in crows}
        if len(H): H = H[[k not in newk for k in zip(H['symbol'], H['qtr'])]]
        if len(Cc): Cc = Cc[[k not in newk for k in zip(Cc['symbol'], Cc['qtr'])]]
    H, Cc = merge(H, hrows), merge(Cc, crows)
    H.to_csv(p('holders.csv'), index=False); Cc.drop_duplicates(['symbol', 'qtr'], keep='last').to_csv(p('cats.csv'), index=False)
    allf.drop(columns=['rid', 'prio'], errors='ignore').to_csv(p('filings.csv'), index=False)
    meta['updated'] = dt.datetime.now().isoformat(timespec='minutes'); meta['left'] = int((allf['parsed'] != 'y').sum())
    json.dump(meta, open(p('meta.json'), 'w'), indent=1)
    return meta

# ───────────────────────── deals + SAST ─────────────────────────
def refresh_deals(n, c, INV, days=400):
    since = dt.date.today() - dt.timedelta(days=days)
    rows = []
    for f in sorted(glob.glob(os.path.join(core.HERE, 'collect', 'deals', '*.csv'))):
        d = pd.read_csv(f, dtype=str, keep_default_na=False)
        d.columns = [x.strip() for x in d.columns]
        for r in d.to_dict('records'):
            rows.append({'date': str(pdate(r.get('Date', '').title())), 'symbol': r.get('Symbol', '').strip(), 'client': r.get('Client Name', '').strip(),
                         'side': r.get('Buy/Sell', '').strip().upper(), 'qty': r.get('Quantity Traded', ''), 'price': r.get('Trade Price / Wght. Avg. Price', ''),
                         'kind': r.get('kind', 'bulk')})
    a = dt.date.today() - dt.timedelta(days=35)
    while a <= dt.date.today():     # block deals from the API (a handful a day; bulk comes from the collector's full daily file)
        b = min(a + dt.timedelta(days=6), dt.date.today())
        for r in ((n.get('historicalOR/bulk-block-short-deals', optionType='block_deals', **{'from': F(a), 'to': F(b)}) or {}).get('data') or []):
            rows.append({'date': str(pdate(r.get('BD_DT_DATE'))), 'symbol': r.get('BD_SYMBOL', ''), 'client': r.get('BD_CLIENT_NAME', ''),
                         'side': r.get('BD_BUY_SELL', ''), 'qty': r.get('BD_QTY_TRD', ''), 'price': r.get('BD_TP_WATP', ''), 'kind': 'block'})
        a = b + dt.timedelta(days=1)
    D = pd.DataFrame(rows).astype(str)
    old = load('deals.csv')
    if len(old): D = pd.concat([old, D], ignore_index=True)
    if D.empty: return D
    D['who'] = D['client'].map(lambda x: who(x, INV) or ('Mutual fund' if re.search(MF_RX, x, re.I) else ''))
    D = D[(D['who'] != '') & (D['date'] >= str(since))]
    D = D.drop_duplicates(['date', 'symbol', 'client', 'side', 'qty', 'price'])
    D.sort_values(['date', 'symbol']).to_csv(p('deals.csv'), index=False); return D

def refresh_sast(n, INV, days=200):
    rows, end = [], dt.date.today(); a = end - dt.timedelta(days=days)
    while a <= end:
        b = min(a + dt.timedelta(days=29), end)
        for r in ((n.get('corporate-sast-reg29', index='equities', from_date=F(a), to_date=F(b)) or {}).get('data') or []):
            w = who(r.get('acquirerName', ''), INV)
            if not w: continue
            sale = (r.get('acqSaleType') or '').lower().startswith('sale')
            rows.append({'date': str(pdate(r.get('timestamp') or r.get('sysTime'))), 'symbol': (r.get('symbol') or '').strip(), 'who': w,
                         'acquirer': (r.get('acquirerName') or '')[:80], 'side': 'SELL' if sale else 'BUY',
                         'pct': r.get('totSaleShare') if sale else r.get('totAcqShare'), 'after': r.get('totAftShare'), 'mode': r.get('acquisitionMode') or '',
                         'app': str(r.get('application_no'))})
        a = b + dt.timedelta(days=1)
    S = pd.DataFrame(rows).astype(str)
    old = load('sast.csv')
    if len(old): S = pd.concat([old, S], ignore_index=True)
    if len(S): S = S.drop_duplicates(['app', 'acquirer']).sort_values('date'); S.to_csv(p('sast.csv'), index=False)
    return S

# ───────────────────────── summary ─────────────────────────
def num(x):
    try: return float(x)
    except Exception: return None

def summarise(c, INV):
    H, Cc, Fl = load('holders.csv'), load('cats.csv'), load('filings.csv')
    D, S = load('deals.csv'), load('sast.csv')
    held = portfolios(c)
    meta = json.load(open(p('meta.json'))) if os.path.exists(p('meta.json')) else {}
    q_now = meta.get('q_now') or (Fl['qtr'].mode()[0] if len(Fl) else '')
    try: sec = pd.read_csv(core.paper_path('sectors.csv')).set_index('symbol')['sector'].to_dict()
    except Exception: sec = {}
    # each company's newest and previous parsed quarter
    qs = Cc.sort_values('qtr').groupby('symbol')['qtr'].apply(list).to_dict() if len(Cc) else {}
    newest = {s: (q[-1], q[-2] if len(q) > 1 else None) for s, q in qs.items()}
    # 1) named investors: stake per (investor, stock, quarter)
    if len(H):
        H['who'] = H['holder'].map(lambda x: who(x, INV)); H['pct'] = H['pct'].astype(float)
        I = H[H['who'] != ''].groupby(['who', 'symbol', 'qtr'])['pct'].sum().reset_index()
    else: I = pd.DataFrame(columns=['who', 'symbol', 'qtr', 'pct'])
    moves = []
    for (w, s), g in I.groupby(['who', 'symbol']):
        if s not in newest: continue
        qn, qp = newest[s]; v = dict(zip(g['qtr'], g['pct']))
        now, prev = v.get(qn, 0.0), (v.get(qp, 0.0) if qp else None)
        if now == 0 and (prev or 0) == 0: continue
        if prev is None: st = 'HOLD'
        elif prev == 0: st = 'NEW'
        elif now == 0: st = 'EXIT'
        elif now - prev >= 0.1: st = 'ADD'
        elif prev - now >= 0.1: st = 'CUT'
        else: st = 'HOLD'
        moves.append({'who': w, 'foreign': w in FOREIGN, 'symbol': s, 'qtr': qn, 'now': round(now, 2), 'prev': None if prev is None else round(prev, 2), 'status': st,
                      'sector': sec.get(s, ''), 'in': ', '.join(held.get(s, []))})
    order = {'NEW': 0, 'ADD': 1, 'EXIT': 2, 'CUT': 3, 'HOLD': 4}
    moves.sort(key=lambda m: (m['in'] == '', order[m['status']], -(m['now'] or m['prev'] or 0)))
    # 2) category totals: mutual funds / FPIs, change vs previous quarter
    cat = {}
    if len(Cc):
        for col in ['promoter', 'mf', 'fpi', 'fii', 'dii']: Cc[col] = pd.to_numeric(Cc.get(col), errors='coerce')
        Ck = Cc.set_index(['symbol', 'qtr'])
        for s, (qn, qp) in newest.items():
            a = Ck.loc[(s, qn)]; b = Ck.loc[(s, qp)] if qp else None
            d = lambda k: None if b is None or pd.isna(a[k]) or pd.isna(b[k]) else round(a[k] - b[k], 2)
            cat[s] = {'qtr': qn, 'mf': a['mf'], 'mf_chg': d('mf'), 'fii': a['fii'], 'fii_chg': d('fii'), 'promoter': a['promoter'], 'promoter_chg': d('promoter')}
    # MF schemes named (>1%) now vs before
    schemes = {}
    if len(H):
        M = H[H['cat'] == 'MutualFundsOrUTI']
        for s, (qn, qp) in newest.items():
            g = M[M['symbol'] == s]
            schemes[s] = (int((g['qtr'] == qn).sum()), int((g['qtr'] == qp).sum()) if qp else None)
    mf_up = sorted([dict(symbol=s, sector=sec.get(s, ''), **v, schemes=schemes.get(s, (0, 0))[0], **{'in': ', '.join(held.get(s, []))})
                    for s, v in cat.items() if s in sec and v['mf_chg'] is not None], key=lambda r: -r['mf_chg'])
    # 3) deals + SAST in the last 35 days by tracked investors / funds
    cut = str(dt.date.today() - dt.timedelta(days=35))
    deals = []
    for r in (D[D['date'] >= cut].itertuples() if len(D) else []):
        q, px = num(r.qty), num(r.price)
        deals.append({'date': r.date, 'symbol': r.symbol, 'who': r.who, 'client': r.client[:50], 'side': r.side, 'kind': r.kind, 'broker': no_alert(c, r.client),
                      'cr': round(q * px / 1e7, 2) if q and px else None, 'price': px, 'in': ', '.join(held.get(r.symbol, []))})
    for r in (S[S['date'] >= cut].itertuples() if len(S) else []):
        deals.append({'date': r.date, 'symbol': r.symbol, 'who': r.who, 'broker': False, 'client': r.acquirer[:50], 'side': r.side, 'kind': f'SAST {r.pct}% → {r.after}%',
                      'cr': None, 'price': None, 'in': ', '.join(held.get(r.symbol, []))})
    deals.sort(key=lambda d: (d['in'] == '', d['who'] == 'Mutual fund', d['date']), reverse=False)
    deals = sorted(deals, key=lambda d: d['date'], reverse=True); deals.sort(key=lambda d: (d['in'] == '', d['who'] == 'Mutual fund'))
    # 4) the paper-portfolio stocks, one row each
    over = []
    for s, tabs in sorted(held.items(), key=lambda kv: ('MID 10' not in kv[1], kv[0])):
        k = cat.get(s, {})
        big = [f"{'🌍 ' if m['foreign'] else ''}{m['who']} {m['now']:.1f}% {m['status']}" if m['now'] else f"{'🌍 ' if m['foreign'] else ''}{m['who']} {m['status']}" for m in moves if m['symbol'] == s]
        dl = [f"{d['who']} {d['side']}" for d in deals if d['symbol'] == s]
        over.append({'symbol': s, 'in': ', '.join(tabs), 'qtr': k.get('qtr'), 'mf': k.get('mf'), 'mf_chg': k.get('mf_chg'), 'fii': k.get('fii'), 'fii_chg': k.get('fii_chg'),
                     'promoter_chg': k.get('promoter_chg'), 'schemes': schemes.get(s, (None, None)), 'big': '; '.join(big), 'deals': '; '.join(dict.fromkeys(dl))})
    clean = lambda o: json.loads(pd.Series([o]).to_json(orient='records'))[0]
    out = {'date': str(dt.date.today()), 'q_now': q_now, 'filings': int(len(Fl)), 'parsed': int((Fl.get('parsed', pd.Series(dtype=str)) == 'y').sum()) if len(Fl) else 0,
           'left': meta.get('left'), 'investors': list(INV), 'moves': moves, 'mf_up': mf_up[:25], 'mf_down': mf_up[::-1][:10], 'deals': deals[:60], 'overlap': over}
    json.dump(clean(out), open(p('summary.json'), 'w'), indent=1, default=str)
    return out

# ───────────────────────── outputs ─────────────────────────
def f1(v, d=1, sign=False):
    if v is None or (isinstance(v, float) and pd.isna(v)): return ''
    return f'{v:+.{d}f}' if sign else f'{v:.{d}f}'

def write_sheet(c, S):
    if not (os.environ.get('GOOGLE_SA_JSON') and os.environ.get('SHEET_ID')): core.log.info('sheet off'); return
    import gspread
    link = lambda s: f'=HYPERLINK("https://www.tradingview.com/chart/?symbol=NSE:{s}","{s}")'
    scr = lambda s: f'=HYPERLINK("https://www.screener.in/company/{s}/","🔍")'
    rows = [[f'{TAB} · updated {S["date"]} · latest quarter {S["q_now"]} · {S["parsed"]} filings read'],
            ['Information only: it does not change MID 10. Holdings under 1% are not disclosed, so NEW can mean "crossed 1%" and EXIT "fell below 1%".'], [],
            ['YOUR PORTFOLIO STOCKS'], ['Stock', '🔍', 'Portfolios', 'Quarter', 'MF %', 'MF chg', 'MF schemes >1%', 'FII %', 'FII chg', 'Promoter chg', 'Big investors', 'Deals (35 days)']]
    for o in S['overlap']:
        rows.append([link(o['symbol']), scr(o['symbol']), o['in'], o['qtr'] or '', f1(o['mf']), f1(o['mf_chg'], 2, True), str((o['schemes'] or [''])[0] or ''),
                     f1(o['fii']), f1(o['fii_chg'], 2, True), f1(o['promoter_chg'], 2, True), o['big'], o['deals']])
    rows += [[], ['BIG INVESTORS: LATEST QUARTER vs PREVIOUS (🌍 = foreign)'], ['Investor', 'Stock', '🔍', 'Sector', 'Quarter', 'Stake %', 'Before %', 'Move', 'In your portfolios']]
    for m in S['moves']:
        rows.append([('🌍 ' if m.get('foreign') else '') + m['who'], link(m['symbol']), scr(m['symbol']), m['sector'], m['qtr'], f1(m['now'], 2), f1(m['prev'], 2), m['status'], m['in']])
    rows += [[], ['DEALS + SAST (last 35 days, tracked investors and mutual funds)'], ['Date', 'Stock', 'Who', 'Client name', 'Buy/Sell', 'Type', '₹ Cr', 'Price', 'In your portfolios']]
    for d in S['deals']:
        rows.append([d['date'], link(d['symbol']), d['who'], d['client'], d['side'], d['kind'], f1(d['cr'], 2), f1(d['price'], 2), d['in']])
    rows += [[], ['MUTUAL FUNDS: BIGGEST INCREASES LAST QUARTER (NIFTY Total Market)'], ['Stock', '🔍', 'Sector', 'Quarter', 'MF %', 'MF chg', 'MF schemes >1%', 'FII chg', 'In your portfolios']]
    for r in S['mf_up']:
        rows.append([link(r['symbol']), scr(r['symbol']), r['sector'], r['qtr'], f1(r['mf']), f1(r['mf_chg'], 2, True), str(r['schemes']), f1(r['fii_chg'], 2, True), r['in']])
    sh = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON']).open_by_key(os.environ['SHEET_ID'])
    try: ws = sh.worksheet(TAB)
    except gspread.WorksheetNotFound: ws = sh.add_worksheet(TAB, rows=len(rows) + 50, cols=14)
    ws.clear()
    if ws.row_count < len(rows) + 5: ws.resize(rows=len(rows) + 50)
    ws.update(rows, 'A1', value_input_option='USER_ENTERED')
    # colour: headers grey, moves / changes green-red
    fm = [{'range': f'A{i + 1}:L{i + 1}', 'format': {'backgroundColor': {'red': .9, 'green': .9, 'blue': .9}, 'textFormat': {'bold': True}}}
          for i, r in enumerate(rows) if r and r[0] in ('Stock', 'Investor', 'Date')]
    green, red, amber = {'red': .48, 'green': .83, 'blue': .54}, {'red': .97, 'green': .52, 'blue': .48}, {'red': 1, 'green': .88, 'blue': .54}
    sec = None
    for i, r in enumerate(rows):
        if len(r) == 1 and r[0].isupper(): sec = r[0]
        if not r or r[0] in ('Stock', 'Investor', 'Date') or len(r) < 5: continue
        if sec and sec.startswith('BIG'):
            col = {'NEW': green, 'ADD': green, 'EXIT': red, 'CUT': red}.get(r[7])
            if col: fm.append({'range': f'H{i + 1}', 'format': {'backgroundColor': col}})
        if sec and sec.startswith('DEALS'):
            fm.append({'range': f'E{i + 1}', 'format': {'backgroundColor': green if r[4] == 'BUY' else red}})
        cols = {'YOUR': ['F', 'I', 'J'], 'MUTUAL': ['F', 'H']}.get((sec or '').split()[0], [])
        for L in cols:
            v = num(r['ABCDEFGHIJKL'.index(L)])
            if v is not None and abs(v) >= 0.1: fm.append({'range': f'{L}{i + 1}', 'format': {'backgroundColor': green if v > 0 else red}})
        if sec and not sec.startswith('YOUR') and len(r) > 8 and r[8]:
            fm.append({'range': f'I{i + 1}', 'format': {'backgroundColor': amber}})
    for k in range(0, len(fm), 400): ws.batch_format(fm[k:k + 400])
    core.log.info('sheet tab %s: %d rows', TAB, len(rows))
    try: outputs.mirror_tabs(c, [TAB])
    except Exception as e: core.log.warning('mirror failed: %s', e)

def telegram(c, S):
    """Once per event: a tracked investor's NEW / ADD / CUT / EXIT, deal or SAST in a stock a paper portfolio holds."""
    sent = set(open(p('sent.txt')).read().split('\n')) if os.path.exists(p('sent.txt')) else set()
    msgs, keys = [], []
    for m in S['moves']:
        if m['in'] and m['status'] != 'HOLD':
            k = f"m|{m['who']}|{m['symbol']}|{m['qtr']}|{m['status']}"
            if k not in sent:
                ch = f"{m['prev'] or 0:.2f}% → {m['now']:.2f}%"
                msgs.append(f"🧠 {'🌍 ' if m.get('foreign') else ''}{m['who']} {m['status']} in {m['symbol']} ({ch}, quarter {m['qtr']}) · you hold it in {m['in']}"); keys.append(k)
    for d in S['deals']:
        if d['in'] and d['who'] != 'Mutual fund' and not d.get('broker'):
            k = f"d|{d['date']}|{d['symbol']}|{d['client']}|{d['side']}|{d['kind']}"
            if k not in sent:
                msgs.append(f"🧠 {d['who']} {d['side']} {d['symbol']} ({d['kind']}{', ₹%.1f Cr' % d['cr'] if d['cr'] else ''}, {d['date']}) · in {d['in']}"); keys.append(k)
    if not msgs: core.log.info('telegram: nothing new'); return
    text = '🧠 Smart money in your portfolio stocks (info only, MID 10 rule unchanged)\n' + '\n'.join(msgs[:25])
    if os.environ.get('SM_DRY_RUN') == 'true': core.log.info('dry run, not sent:\n%s', text); return
    if outputs.telegram(c, text): open(p('sent.txt'), 'a').write('\n'.join(keys) + '\n')

# ───────────────────────── email section (called by daily_email.py on the first trading day of the month) ─────────────────────────
def email_section(E, max_rows=12):
    """E = the daily_email module (table, badge, esc, tint). Compact, coloured, ~10 KB."""
    f = p('summary.json')
    if not os.path.exists(f): return []
    S = json.load(open(f)); esc, badge, table = E.esc, E.badge, E.table
    green, red, amber, grey = '#7bd389', '#f8857a', '#ffe08a', '#eeeeee'
    chg = lambda v, lo=.5: '' if v is None else badge(f'{v:+.2f}', green if v >= .1 else red if v <= -.1 else grey)
    mv = {'NEW': green, 'ADD': green, 'EXIT': red, 'CUT': red, 'HOLD': grey}
    inb = lambda s: badge(esc(s), amber) if s else ''
    tv = lambda s: f'<a href="https://www.tradingview.com/chart/?symbol=NSE:{esc(s)}">{esc(s)}</a>'
    qlab = dt.date.fromisoformat(S['q_now']).strftime('%b %Y') if S.get('q_now') else ''
    dd = lambda d: dt.date.fromisoformat(d).strftime('%d %b') if d and d != 'None' else ''
    out = [f'<h3 style="margin:16px 0 4px">🧠 Smart money · {esc(qlab)} quarter (big investors, mutual funds, deals)</h3>',
           '<p style="margin:2px 0;font-size:12px;color:#555">Information only, MID 10 rule unchanged. From NSE shareholding filings (holders above 1%), '
           'SAST and bulk/block deals. NEW can mean "crossed 1%", EXIT "fell below 1%". Full lists: tab 🧠 SMART MONEY.</p>']
    rows = [[tv(o['symbol']), esc(', '.join(x for x in o['in'].split(', ') if x != 'MID 10')), esc(f1(o['mf'])), chg(o['mf_chg']), esc(f1(o['fii'])), chg(o['fii_chg']), chg(o['promoter_chg']),
             badge(esc(o['big']), green if any(x in o['big'] for x in ('NEW', 'ADD')) else red if any(x in o['big'] for x in ('EXIT', 'CUT')) else amber) if o['big'] else '',
             esc(o['deals'])] for o in S['overlap'] if 'MID 10' in o['in']]
    if rows: out += ['<p style="margin:6px 0 2px"><b>Your MID 10 stocks</b></p>',
                     table(['Stock', 'Also in', 'MF %', 'MF chg', 'FII %', 'FII chg', 'Promoter chg', 'Big investors', 'Deals 35d'], rows)]
    big_move = lambda m: m['status'] in ('NEW', 'EXIT') or abs((m['now'] or 0) - (m['prev'] or 0)) >= 0.3   # small trims stay in the sheet
    ov = [m for m in S['moves'] if m['in'] and m['status'] != 'HOLD' and big_move(m)][:6]
    rest = [m for m in S['moves'] if not m['in'] and m['status'] in ('NEW', 'ADD')]
    ri, rf = [m for m in rest if not m.get('foreign')], [m for m in rest if m.get('foreign')]
    rest = [m for pair in zip(ri, rf) for m in pair] + ri[len(rf):] + rf[len(ri):]   # Indian and foreign names alternate
    sel = (ov + rest)[:max_rows + 2]
    if sel: out += ['<p style="margin:6px 0 2px"><b>Big investors (Indian and 🌍 foreign): new and added stakes last quarter</b> (your portfolio stocks first)</p>',
                    table(['Investor', 'Stock', 'Sector', 'Stake', 'Before', 'Move', 'In your portfolios'],
                          [[('🌍 ' if m.get('foreign') else '') + esc(m['who']), tv(m['symbol']), esc(m['sector'][:22]), esc(f1(m['now'], 2)), esc(f1(m['prev'], 2)), badge(m['status'], mv[m['status']]), inb(m['in'])] for m in sel])]
    dl = [d for d in S['deals'] if (d['in'] or d['who'] != 'Mutual fund') and not d.get('broker')][:max_rows - 4] + [d for d in S['deals'] if not d['in'] and d['who'] == 'Mutual fund'][:4]
    if dl: out += ['<p style="margin:6px 0 2px"><b>Deals by tracked investors and funds (last 35 days)</b></p>',
                   table(['Date', 'Stock', 'Who', 'Side', 'Type', '₹ Cr', 'In your portfolios'],
                         [[esc(dd(d['date'])), tv(d['symbol']), esc(d['who'] if d['who'] != 'Mutual fund' else d['client'][:28]), badge(d['side'], green if d['side'] == 'BUY' else red),
                           esc(d['kind']), esc(f1(d['cr'])), inb(d['in'])] for d in dl])]
    mu = S['mf_up'][:8]
    if mu: out += ['<p style="margin:6px 0 2px"><b>Mutual funds: biggest increases last quarter</b> (NIFTY Total Market)</p>',
                   table(['Stock', 'Sector', 'MF %', 'MF chg (pts)', 'Schemes >1%', 'FII chg', 'In your portfolios'],
                         [[tv(r['symbol']), esc(r['sector'][:22]), esc(f1(r['mf'])), chg(r['mf_chg']), esc(r['schemes']), chg(r['fii_chg']), inb(r['in'])] for r in mu])]
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--no-outputs', action='store_true'); a = ap.parse_args()
    c = core.cfg(); core.setup_logging(c, 'smart_money'); INV = investors(c)
    import alerts
    n = alerts.NSE()
    if not n.ok: core.log.error('NSE session failed'); sys.exit(1)
    meta = refresh(n, c, int(os.environ.get('SM_BUDGET_MIN', '60')))
    for step, fn in [('deals', lambda: refresh_deals(n, c, INV)), ('sast', lambda: refresh_sast(n, INV))]:
        try: fn()
        except Exception as e: core.log.warning('%s failed: %s', step, e)
    S = summarise(c, INV)
    core.log.info('summary: quarter %s, %d investor positions, %d deals, %d filings still to read', S['q_now'], len(S['moves']), len(S['deals']), meta.get('left', 0))
    if a.no_outputs: return
    for step, fn in [('sheet', lambda: write_sheet(c, S)), ('telegram', lambda: telegram(c, S))]:
        try: fn()
        except Exception as e: core.log.warning('%s failed: %s', step, e)

if __name__ == '__main__':
    main()
