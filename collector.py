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

def collect_news():
    """GDELT: number of articles and average tone (-10..+10) in the last 24h for each candidate company."""
    raw = core.http_get('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv')
    e = pd.read_csv(io.BytesIO(raw)); e.columns = [c.strip() for c in e.columns]
    names = dict(zip(e['SYMBOL'].str.strip(), e['NAME OF COMPANY'].str.strip()))
    rows = []
    for s in candidates()[:60]:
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

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--news', action='store_true'); a = ap.parse_args()
    c = core.cfg(); core.setup_logging(c, 'collector')
    for step in (collect_feeds, collect_deals):
        try: step()
        except Exception as e: core.log.error('%s failed: %s', step.__name__, e)
    if a.news:
        try: collect_news()
        except Exception as e: core.log.error('news failed: %s', e)
