#!/usr/bin/env python3
"""Forward data collector for later research (news / corporate-action / earnings / transcript momentum).
History for these is not freely available, so we start recording now and test once a few months exist.

  python collector.py            # announcements, corporate actions, board meetings, bulk/block deals
  python collector.py --news     # also: GDELT news count + tone for the current momentum candidates (once a day)

Sources (official / public, polite rates):
  NSE RSS feeds on nsearchives.nseindia.com (announcements incl. earnings-call transcripts, corporate actions, board meetings)
  NSE bulk.csv / block.csv (today's deals)          GDELT DOC 2.0 API (news articles + tone; 1 request / 6 s)
Everything is appended to monthly CSV files in collect/, de-duplicated, and committed by the workflow."""
import os, re, io, sys, time, json, argparse, datetime as dt, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
import pandas as pd
import core

HERE = core.HERE; OUT = os.path.join(HERE, 'collect')
FEEDS = ['Online_announcements', 'Corporate_action', 'Board_Meetings', 'Financial_Results']
KEYS = [('transcript', r'transcript'), ('earnings_call', r'analyst|institutional investor|con\. ?call|earnings call|schedule of meet'),
        ('results', r'financial result|outcome of board meeting|results'), ('order_win', r'bagging|receiving of orders|order|contract|letter of award'),
        ('bonus_split', r'bonus|split|sub-division'), ('buyback', r'buy ?back'), ('dividend', r'dividend'), ('rating', r'credit rating'),
        ('acquisition', r'acquisition|amalgamation|merger|scheme of arrangement'), ('fund_raise', r'preferential|qip|rights issue|allotment'),
        ('insolvency', r'insolvency|default|cirp'), ('mgmt_change', r'resignation|change in directors|kmp'),
        ('presentation', r'investor presentation'), ('pledge', r'pledge|encumbrance')]

def month_file(kind): os.makedirs(os.path.join(OUT, kind), exist_ok=True); return os.path.join(OUT, kind, f'{dt.date.today():%Y-%m}.csv')

def append(kind, df, key):
    if df is None or df.empty: return 0
    p = month_file(kind)
    old = pd.read_csv(p, dtype=str) if os.path.exists(p) else pd.DataFrame(columns=df.columns)
    new = df.astype(str)[~df.astype(str)[key].isin(old[key])] if len(old) else df.astype(str)
    if len(new): pd.concat([old, new], ignore_index=True).to_csv(p, index=False)
    return len(new)

_names = None
def name_to_symbol(name):
    global _names
    if _names is None:
        try:
            raw = core.http_get('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv')
            e = pd.read_csv(io.BytesIO(raw)); e.columns = [c.strip() for c in e.columns]
            _names = {norm(n): s.strip() for n, s in zip(e['NAME OF COMPANY'], e['SYMBOL'])}
        except Exception: _names = {}
    return _names.get(norm(name), '')
def norm(s): return re.sub(r'[^a-z0-9]', '', re.sub(r'\b(limited|ltd)\b\.?', '', str(s).lower()))

def classify(text):
    t = text.lower(); return ','.join(k for k, rx in KEYS if re.search(rx, t)) or 'other'

def candidates():
    p = core.paper_path('candidates.csv')
    c = list(pd.read_csv(p)['symbol']) if os.path.exists(p) else []
    hp = core.paper_path('holdings.json')
    if os.path.exists(hp):
        s = json.load(open(hp)); c += list(s.get('units', {})) + list((s.get('pending') or {}).get('target', []))
    return list(dict.fromkeys(c))

def xbrl_fields(url):
    raw = core.http_get(url, tries=2); time.sleep(0.5)
    if not raw: return {}
    x = raw.decode('utf-8', 'replace')
    return {k: v.strip() for k, v in re.findall(r'<in-capmkt:([A-Za-z]+)[^>]*>([^<]{1,300})</in-capmkt:', x)}

def collect_feeds():
    rows, cand = [], set(candidates())
    for f in FEEDS:
        raw = core.http_get(f'https://nsearchives.nseindia.com/content/RSS/{f}.xml'); time.sleep(1)
        if not raw: continue
        for it in ET.fromstring(raw).iter('item'):
            g = lambda k: (it.findtext(k) or '').strip()
            desc = g('description'); cat = classify(desc)
            r = {'feed': f, 'pub': g('pubDate'), 'company': g('title'), 'symbol': name_to_symbol(g('title')), 'category': cat,
                 'subject': re.sub(r'\s+', ' ', desc)[:400], 'link': g('link'), 'collected': dt.datetime.now().isoformat(timespec='minutes')}
            # for transcripts / calls / orders of momentum candidates, read the structured XBRL for exact symbol + details
            if r['link'].endswith('.xml') and (('transcript' in cat or 'order_win' in cat) and (not r['symbol'] or r['symbol'] in cand)):
                x = xbrl_fields(r['link'])
                r['symbol'] = x.get('NSESymbol', r['symbol'])
                r['detail'] = json.dumps({k: v for k, v in x.items() if k not in ('NameOfTheCompany', 'ISIN', 'ScripCode', 'MSEISymbol')})[:1500]
            rows.append(r)
    n = append('announcements', pd.DataFrame(rows), 'link')
    core.log.info('announcements: %d new (of %d in feeds)', n, len(rows))

def collect_deals():
    for kind in ['bulk', 'block']:
        raw = core.http_get(f'https://nsearchives.nseindia.com/content/equities/{kind}.csv'); time.sleep(1)
        if not raw: continue
        d = pd.read_csv(io.BytesIO(raw)); d.columns = [c.strip() for c in d.columns]
        if d.empty: continue
        d['kind'] = kind; d['key'] = d.astype(str).agg('|'.join, axis=1)
        core.log.info('%s deals: %d new', kind, append('deals', d, 'key'))

def gdelt(url):
    """GDELT asks for <= 1 request / 5 s and answers rate-limited calls with plain text; back off and retry."""
    for wait in (6, 30, 90):
        time.sleep(wait)
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=core.UA), timeout=60).read().decode('utf-8', 'replace')
            if r.strip().startswith('{'): return json.loads(r)
            if not r.strip(): return {}
        except Exception as e:
            core.log.info('gdelt retry (%s)', e)
    return None

def collect_news(budget_s=900):
    """GDELT: number of articles and average tone (-10..+10) in the last 24h for each candidate company."""
    raw = core.http_get('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv')
    e = pd.read_csv(io.BytesIO(raw)); e.columns = [c.strip() for c in e.columns]
    names = dict(zip(e['SYMBOL'].str.strip(), e['NAME OF COMPANY'].str.strip()))
    rows = []; t_end = time.time() + budget_s
    for s in candidates()[:60]:
        if time.time() > t_end: core.log.info('news: time budget reached'); break
        nm = re.sub(r'\b(Limited|Ltd\.?)\b', '', names.get(s, s)).strip()
        q = urllib.parse.quote(f'"{nm}"')
        n, tone, titles = None, None, ''
        j = gdelt(f'https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=artlist&maxrecords=75&format=json&timespan=24h')
        if j is not None:
            arts = j.get('articles', []); n = len(arts); titles = ' | '.join(a.get('title', '')[:120] for a in arts[:5])
            if n:
                tj = gdelt(f'https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=timelinetone&format=json&timespan=24h') or {}
                vals = [p['value'] for ser in tj.get('timeline', []) for p in ser.get('data', []) if p.get('value') not in (None, 0)]
                tone = round(sum(vals) / len(vals), 3) if vals else None
        else:
            core.log.warning('gdelt gave no answer for %s', s)
        rows.append({'date': str(dt.date.today()), 'symbol': s, 'query': nm, 'articles_24h': n, 'avg_tone': tone, 'top_titles': titles, 'key': f'{dt.date.today()}|{s}'})
    core.log.info('news: %d new rows', append('news', pd.DataFrame(rows), 'key'))

NEG = re.compile(r'fraud|raid|probe|arrest|forensic|whistle.?blower|default|insolven|NCLT|auditor.{0,20}resign|SEBI|\bED\b|\bCBI\b|income.?tax (search|survey)|'
                 r'resign|downgrad|penalt|\bfined?\b|\bban\b|plunge|crash|slump|tumble|\bsinks?\b|\btanks?\b|lower circuit|52-week low|'
                 r'loss widens|net loss|profit (falls|drops|declines|slumps|plunges)|misses? (estimates|expectations)|weak (quarter|q[1-4])|'
                 r'\bfire\b|blast|accident|on strike|workers.{0,15}strike|shut ?down|recall|lawsuit|litigation|tax demand|show.?cause|pledge|promoters? (sell|offload)|stake sale|warning', re.I)
SEVERE = re.compile(r'fraud|raid|probe|arrest|forensic|whistle.?blower|default|insolven|NCLT|auditor.{0,20}resign|SEBI.{0,30}(ban|order|bar)|\bED\b|\bCBI\b|income.?tax (search|survey)', re.I)

GENERIC = {'the', 'india', 'indian', 'industries', 'limited', 'ltd', 'company', 'corporation', 'enterprises', 'international', 'global',
           'national', 'bharat', 'hindustan', 'new', 'first', 'united', 'general', 'capital', 'finance', 'financial', 'bank', 'and'}
def names_company(title, sym, name):
    """17 Dec 2026: Google's search also matches the article body, so a market-wide story ("Sebi bars intermediaries from
    sharing IPO grey market premiums") was tagged to four stocks. Keep a headline only if its TITLE names the company:
    the symbol, or the first distinctive word of the company name."""
    t = title.lower()
    if re.search(r'\b' + re.escape(sym.lower()) + r'\b', t): return True
    words = [w for w in re.findall(r"[a-z0-9&]+", re.sub(r'\b(limited|ltd\.?)\b', '', name.lower())) if len(w) >= 3 and w not in GENERIC]
    return bool(words) and re.search(r'\b' + re.escape(words[0]) + r'\b', t) is not None

def collect_headlines(wide=False, budget_s=600):
    """Google News RSS headlines (last 2 days) for the stocks the app shows; keeps only worrying ones (NEG words).
    Rolling 14-day file collect/headlines.csv, read by the live app to flag bad news on the user's stocks. Info only."""
    raw = core.http_get('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv')
    e = pd.read_csv(io.BytesIO(raw)); e.columns = [c.strip() for c in e.columns]
    names = dict(zip(e['SYMBOL'].str.strip(), e['NAME OF COMPANY'].str.strip()))
    syms = []          # paper holdings first (most important if the time budget runs out), then candidates
    for f in ['holdings_mid10.json', 'holdings_mid10b.json', 'holdings.json']:
        p = core.paper_path(f)
        if os.path.exists(p): syms += list(json.load(open(p)).get('units', {}))
    syms += candidates()
    if wide:
        for f, col in [('live_ref.csv', 'symbol'), ('ipo_tracker.csv', 'symbol'), ('watch150.csv', 'symbol'), ('quality_app.csv', 'symbol')]:
            p = core.paper_path(f)
            if os.path.exists(p):
                try: syms += list(pd.read_csv(p)[col].astype(str))
                except Exception: pass
    syms = [s for s in dict.fromkeys(syms) if s in names]
    rows = []; t_end = time.time() + budget_s
    for s in syms:
        if time.time() > t_end: core.log.info('headlines: time budget reached after some stocks'); break
        nm = re.sub(r'\b(Limited|Ltd\.?)\b', '', names[s]).strip()
        url = 'https://news.google.com/rss/search?q=' + urllib.parse.quote(f'"{nm}" when:2d') + '&hl=en-IN&gl=IN&ceid=IN:en'
        try:
            x = urllib.request.urlopen(urllib.request.Request(url, headers=core.UA), timeout=30).read()
            for it in ET.fromstring(x).iter('item'):
                t = (it.findtext('title') or '').strip()
                if not NEG.search(t) or not names_company(t, s, names[s]): continue
                src = (it.find('source').text if it.find('source') is not None else '') or ''
                rows.append({'symbol': s, 'pub': it.findtext('pubDate') or '', 'title': t[:240], 'source': src[:60], 'link': it.findtext('link') or '',
                             'lvl': 'red' if SEVERE.search(t) else 'amber'})
        except Exception as ex:
            core.log.info('headlines %s: %s', s, ex)
        time.sleep(1.2)
    p = os.path.join(OUT, 'headlines.csv'); old = pd.read_csv(p, dtype=str) if os.path.exists(p) else pd.DataFrame()
    N = pd.concat([old, pd.DataFrame(rows, dtype=str)], ignore_index=True).drop_duplicates(['symbol', 'title'], keep='first')
    if len(N):
        d = pd.to_datetime(N['pub'], errors='coerce', utc=True)
        N = N[d >= pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=14)]
        N = N[[names_company(str(t), str(sy), names.get(str(sy), str(sy))) for t, sy in zip(N['title'], N['symbol'])]]   # drop older mis-tags too
    os.makedirs(OUT, exist_ok=True); N.to_csv(p, index=False)
    core.log.info('headlines: %d stocks checked, %d new worrying, %d kept', len(syms), len(rows), len(N))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--news', action='store_true')
    ap.add_argument('--fast', action='store_true', help='market-hours run: NSE filings + AI check only'); a = ap.parse_args()
    c = core.cfg(); core.setup_logging(c, 'collector')
    T0 = time.time()
    steps = (collect_feeds,) if a.fast else (collect_feeds, collect_deals)
    for step in steps:
        try: step()
        except Exception as e: core.log.error('%s failed: %s', step.__name__, e)
    try:
        import filings_ai; filings_ai.run(c, budget_s=420 if a.fast else 600)
    except Exception as e: core.log.error('filings AI failed: %s', e)
    if a.fast: sys.exit(0)
    try: collect_headlines(wide=a.news, budget_s=600 if a.news else 300)
    except Exception as e: core.log.error('headlines failed: %s', e)
    if a.news:
        try: collect_news(budget_s=max(120, 32 * 60 - (time.time() - T0)))
        except Exception as e: core.log.error('news failed: %s', e)
