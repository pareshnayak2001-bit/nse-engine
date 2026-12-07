#!/usr/bin/env python3
"""Morning news email (8:45 AM IST, every day): replaces the newspaper.

Part 1 - Markets: Zee Business, CNBC Awaaz (+ CNBC-TV18, ET, Business Standard, Mint), filtered to what matters to PARESH:
          his MID 10 portfolio + watch list (engine candidates, other paper portfolios), NSE Ltd + new IPOs, his mutual funds,
          macro (crude, rupee, FII/DII, RBI, Fed ...) and market-moving news. Plus overnight global cues (numbers) and
          NSE filings for his stocks since yesterday.
Part 2 - The day's important general news: India + world (Google News top stories, The Hindu, BBC).

Summaries are extractive (each source's own one-line description, trimmed): no API key needed.
  python news_email.py                  # send (once per day; a back-up run the same day does nothing)
  python news_email.py --preview f.html # only write the HTML
Needs GMAIL_USER / GMAIL_APP_PASSWORD (same secrets as the evening email); optional EMAIL_TO."""
import os, re, sys, json, html, time, smtplib, ssl, argparse, datetime as dt, email.utils, io
import urllib.request, urllib.error, xml.etree.ElementTree as ET
from email.message import EmailMessage
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'state')
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}
EDITIONS = {'morning': ((8, 45), '☀️ Morning brief', 18, 14), 'evening': ((18, 45), '🌆 Evening brief', 10, 10)}   # send time, title, market / general news look-back hours
def edition(now): return 'evening' if now.hour >= 14 else 'morning'
MAX_HTML = 95_000          # Gmail clips at ~102 KB
GN = 'https://news.google.com/rss'

# (label, url, kind) - kind: market | india | world
FEEDS = [
    ('Zee Business', 'https://www.zeebiz.com/latest.xml', 'market'),
    ('Zee Business', 'https://www.zeebiz.com/hindi/rss/latest.xml', 'market'),
    ('Zee Business', f'{GN}/search?q=site:zeebiz.com+when:1d&hl=en-IN&gl=IN&ceid=IN:en', 'market'),
    ('Zee Business', 'https://www.youtube.com/feeds/videos.xml?channel_id=UCkXopQ3ubd-rnXnStZqCl2w', 'market'),
    ('CNBC Awaaz', f'{GN}/search?q=site:hindi.cnbctv18.com+when:1d&hl=hi&gl=IN&ceid=IN:hi', 'market'),
    ('CNBC Awaaz', 'https://www.youtube.com/feeds/videos.xml?channel_id=UCQIycDaLsBpMKjOCeaKUYVg', 'market'),
    ('CNBC-TV18', 'https://www.cnbctv18.com/commonfeeds/v1/cne/rss/market.xml', 'market'),
    ('ET Markets', 'https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms', 'market'),
    ('Business Standard', 'https://www.business-standard.com/rss/markets-106.rss', 'market'),
    ('Mint', 'https://www.livemint.com/rss/markets', 'market'),
    ('Google News', f'{GN}/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en', 'market'),
    ('Google News', f'{GN}/headlines/section/topic/NATION?hl=en-IN&gl=IN&ceid=IN:en', 'india'),
    ('Google News', f'{GN}?hl=en-IN&gl=IN&ceid=IN:en', 'india'),
    ('The Hindu', 'https://www.thehindu.com/news/national/feeder/default.rss', 'india'),
    ('AIR News', f'{GN}/search?q=site:newsonair.gov.in+when:1d&hl=en-IN&gl=IN&ceid=IN:en', 'india'),   # All India Radio (NewsOnAir); its own feed times out from GitHub
    ('Google News', f'{GN}/headlines/section/topic/WORLD?hl=en-IN&gl=IN&ceid=IN:en', 'world'),
    ('BBC', 'https://feeds.bbci.co.uk/news/world/rss.xml', 'world'),
    ('Google News', f'{GN}/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en', 'other'),
    ('Google News', f'{GN}/headlines/section/topic/SCIENCE?hl=en-IN&gl=IN&ceid=IN:en', 'other'),
    ('Google News', f'{GN}/headlines/section/topic/HEALTH?hl=en-IN&gl=IN&ceid=IN:en', 'other'),
]
SRC_COLOR = {'Zee Business': '#ffd8a8', 'CNBC Awaaz': '#ffc9c9', 'CNBC-TV18': '#ffe3e3', 'ET Markets': '#d0ebff',
             'Business Standard': '#e5dbff', 'Mint': '#d3f9d8', 'NSE filing': '#c3fae8'}

MF = {  # PARESH's funds (project memory, 28 Nov 2026): fund-house phrase -> label
    r'invesco india (mid|small)': 'Invesco MF', r'bandhan small': 'Bandhan Small Cap', r'hdfc (flexi|mid ?cap|short duration)': 'HDFC MF',
    r'parag parikh|ppfas': 'Parag Parikh', r'icici pru\w* flexi': 'ICICI Flexi', r'motilal oswal s&p ?500|s&p 500 (fund|fof)': 'Motilal S&P 500',
    r'\bmutual funds?\b|\bsips?\b|\bamfi\b|\bnfo\b|\bamc\b|म्यूचुअल फंड|एसआईपी': 'Mutual funds'}
MACRO = [r'\bcrude\b|\bbrent\b|\boil prices?\b|कच्चा तेल|क्रूड', r'\brupee\b|\bdollar\b|\binr\b|रुपया|रुपये', r'\bf[pi]is?\b|\bdiis?\b|foreign (portfolio )?investors|विदेशी निवेशक',
         r'\brbi\b|repo rate|monetary policy|\bmpc\b|आरबीआई', r'\bfed\b|federal reserve|powell|us bond|treasury yield', r'\binflation\b|\bcpi\b|\bgdp\b|\biip\b|महंगाई|जीडीपी',
         r'\bgift nifty\b|गिफ्ट निफ्टी', r'\bsebi\b|सेबी', r'\btariffs?\b|trade deal|टैरिफ', r'\bgold\b|\bsilver\b|सोना|चांदी', r'\bbudget\b|\bgst\b|\btax\b',
         r'wall street|\bnasdaq\b|\bdow\b|s&p 500|us markets?|asian markets?|\bnikkei\b']
MARKET = r'\bnifty\b|\bsensex\b|निफ्टी|सेंसेक्स|stocks? to (watch|buy)|शेयर|stock|\bmid ?caps?\b|\bsmall ?caps?\b|\bipo\b|आईपीओ|q[1-4] results|results|नतीजे|order|ऑर्डर|block deal|bulk deal|target price|upgrade|downgrade|brokerage|\bbuy\b|rally|market'
JUNK = r'horoscope|rashifal|राशिफल|cricket|bollywood|recipe|lifestyle|smartphone|iphone|launch(ed)? in india|how to|kaise|कैसे|जानें|ठग|scam alert|weather|मौसम|gadget|car review|bike|celebrity|web series|ott|temple|मंदिर|चढ़ाया|bigg boss|live updates|market live|live tv|livestream'
# general news: PARESH wants only news that matters (policy, economy, big national / world events), not accidents or crime
GEN_SKIP = (r'accident|crash(es|ed)? (into|on)|collision|killed|kills|dead\b|dies\b|died|death toll|injured|murder|stabb|shot dead|rape|molest|'
            r'arrest|police|fir\b|kidnap|suicide|robbery|theft|gang|drown|fire breaks|blaze|stampede|bus fall|car (falls|plunges)|'
            r'actor|actress|film|movie|box office|star kid|wedding|divorce|dating|viral video|tiktok|instagram|influencer|ipl|cricket|'
            r'football|match|tournament|wins title|horoscope|astrology|zodiac|lottery|recipe|weather|rain alert|smartphone|price in india|'
            r'deal on|discount|sale\b|review:|unboxing|leak(ed|s)? (renders|images)|quiz|wordle|crossword|video:')
GEN_GOOD = (r'government|cabinet|parliament|lok sabha|rajya sabha|bill\b|\bact\b|policy|supreme court|high court|verdict|election|polls|vote|minister|'
            r'\bpm\b|modi|president|budget|tax|gst|economy|gdp|inflation|rbi|reserve bank|trade|tariff|export|import|defence|army|border|'
            r'china|pakistan|\bus\b|u\.s\.|america|russia|ukraine|israel|iran|gaza|nato|\bun\b|g20|summit|treaty|sanction|isro|space|'
            r'\bai\b|semiconductor|chip|vaccine|outbreak|pandemic|who\b|climate|monsoon|power|energy|oil|reform|scheme|delimitation|census')
DEV = re.compile('[\u0900-\u097F]')   # Devanagari (Hindi)
NSE_KEEP = {'results', 'order_win', 'bonus_split', 'buyback', 'acquisition', 'fund_raise', 'rating', 'insolvency', 'pledge', 'dividend', 'mgmt_change'}

def log(*a): print(dt.datetime.now(IST).strftime('%H:%M:%S'), *a, flush=True)
def esc(x): return html.escape(str(x), quote=True)
def clean(t): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t or ''))).strip()

def get(url, timeout=20):
    for a in range(2):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except Exception as e: err = e; time.sleep(2)
    raise err

def parse_date(s):
    if not s: return None
    s = s.strip()
    try: d = email.utils.parsedate_to_datetime(s)
    except Exception:
        try: d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
        except Exception: return None
    return d if d.tzinfo else d.replace(tzinfo=IST)

def first_sentence(t, words=30):
    t = clean(t)
    if not t: return ''
    s = re.split(r'(?<=[.!?।])\s', t)[0]
    w = s.split()
    return ' '.join(w[:words]) + ('…' if len(w) > words else '')

def fetch(feed):
    label, url, kind = feed
    try: raw = get(url)
    except Exception as e: return feed, [], f'{type(e).__name__}: {str(e)[:60]}'
    try: root = ET.fromstring(raw.strip())
    except Exception as e: return feed, [], f'bad XML: {e}'
    out = []
    ns = {'a': 'http://www.w3.org/2005/Atom', 'm': 'http://search.yahoo.com/mrss/'}
    items = root.findall('.//item') or root.findall('.//a:entry', ns)
    for rank, it in enumerate(items):
        g = lambda tag: (it.findtext(tag) or it.findtext('a:' + tag, namespaces=ns) or '')
        title = clean(g('title')); link = g('link').strip()
        if not link:
            le = it.find('a:link', ns); link = le.get('href') if le is not None else ''
        desc = g('description') or g('summary') or (it.findtext('.//m:description', namespaces=ns) or '')
        pub = parse_date(g('pubDate') or g('published') or g('updated'))
        src = label
        if label == 'Google News' or 'news.google' in url:
            m = re.match(r'(.*) - ([^-]+)$', title)
            if m: title, gsrc = m.group(1).strip(), m.group(2).strip()
            else: gsrc = ''
            desc = ''   # Google's description is just the same headline + related links
            if label == 'Google News': src = gsrc or 'Google News'
        if 'youtube.com' in url:
            desc = ''; src = label + ' (video)'
        if not title: continue
        out.append({'title': title, 'link': link, 'sum': first_sentence(desc), 'pub': pub, 'src': src, 'brand': label,
                    'kind': kind, 'rank': rank})
    return feed, out, None

# ───────────── what is "relevant to me" ─────────────
def norm(s): return re.sub(r'[^a-z0-9]', '', re.sub(r'\b(limited|ltd)\b\.?', '', str(s).lower()))
GENERIC = {'india', 'indian', 'the', 'new', 'national', 'bharat', 'hindustan', 'tata', 'bajaj', 'adani', 'reliance', 'mahindra', 'birla',
           'state', 'bank', 'power', 'capital', 'finance', 'global', 'united', 'jsw', 'hdfc', 'icici', 'sbi', 'kotak', 'aditya', 'shree', 'sri',
           # ordinary English words that start company names and would match unrelated headlines
           'central', 'federal', 'south', 'north', 'east', 'west', 'action', 'asset', 'first', 'union', 'future', 'market', 'gold', 'golden',
           'silver', 'energy', 'steel', 'paper', 'solar', 'life', 'health', 'home', 'digital', 'great', 'royal', 'prime', 'super', 'smart',
           'green', 'metro', 'ocean', 'pacific', 'asian', 'world', 'modern', 'standard', 'general', 'premier', 'supreme', 'trust', 'value',
           'credit', 'money', 'equity', 'housing', 'infra', 'motor', 'motors', 'chemical', 'chemicals', 'pharma', 'foods', 'sugar', 'cement',
           'textiles', 'agro', 'oil', 'gas', 'coal', 'water', 'house', 'media', 'network', 'systems', 'technologies', 'tech', 'software',
           'precision', 'quality', 'focus', 'vision', 'alpha', 'delta', 'omega', 'star', 'sun', 'sunrise', 'crown', 'diamond', 'pearl', 'jewel',
           'orient', 'oriental', 'western', 'eastern', 'southern', 'northern', 'continental', 'international', 'universal', 'gujarat', 'punjab',
           'kerala', 'bombay', 'delhi', 'mumbai', 'madras', 'bengal', 'rajasthan', 'maharashtra', 'karnataka', 'andhra', 'apollo', 'indo',
           'jain', 'shah', 'patel', 'gupta', 'agarwal', 'mehta', 'shiva', 'ganesh', 'laxmi', 'lakshmi', 'om', 'jai', 'ram', 'krishna', 'swan',
           'cosmo', 'fine', 'clean', 'happy', 'bright', 'swift', 'rapid', 'best', 'top', 'big', 'all', 'one', 'max', 'ace', 'aim', 'key', 'core', 'deep', 'ever', 'pure', 'safe', 'true'}
STOP = {'of', 'and', '&', 'the', 'co', 'co.', '(india)', 'pvt', 'private'}

def my_universe():
    """symbol -> (tier label, colour). tier: MID 10 > other paper portfolios > watch list > IPO / NSE Ltd."""
    U = {}
    def add(syms, label, col):
        for s in syms:
            s = str(s).strip().upper()
            if s and s not in U: U[s] = (label, col)
    def hold(f):
        p = os.path.join(STATE, f)
        if not os.path.exists(p): return []
        s = json.load(open(p)); return list(s.get('units', {})) + list((s.get('pending') or {}).get('target', []))
    add(hold('holdings_mid10.json'), 'MID 10', '#b2f2bb')
    add(['NSE'], 'NSE Ltd', '#c5f6fa')
    for f in ['holdings_q10.json', 'holdings_mid.json', 'holdings_midsmall.json', 'holdings.json']: add(hold(f), 'Paper', '#d0ebff')
    try:
        import csv
        with open(os.path.join(STATE, 'candidates.csv')) as fh: add([r['symbol'] for r in csv.DictReader(fh)], 'Watch', '#fff3bf')
        with open(os.path.join(STATE, 'ipo_tracker.csv')) as fh: add([r['symbol'] for r in csv.DictReader(fh)], 'New IPO', '#e5dbff')
    except Exception as e: log('universe:', e)
    return U

def name_aliases(U):
    """Regex per symbol from the official NSE company list (EQUITY_L.csv) + the symbol itself."""
    names = {}
    try:
        import csv
        raw = get('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv', 30).decode('utf-8', 'ignore')
        for r in csv.DictReader(io.StringIO(raw)):
            r = {k.strip(): v for k, v in r.items()}
            names[r['SYMBOL'].strip()] = r['NAME OF COMPANY'].strip()
    except Exception as e: log('EQUITY_L not reachable:', e)
    names.setdefault('NSE', 'National Stock Exchange')
    extra = {'PVRINOX': ['PVR INOX', 'PVR'], 'SONACOMS': ['Sona BLW', 'Sona Comstar'], 'NSE': ['NSE IPO', 'NSE share', 'NSE listing', 'NSE के शेयर', 'एनएसई'],
             'TFCILTD': ['Tourism Finance'], 'WELSPUNLIV': ['Welspun Living'], 'SAILIFE': ['Sai Life'], 'GLAND': ['Gland Pharma'],
             'AEGISLOG': ['Aegis Logistics'], 'ACUTAAS': ['Acutaas'], 'SBC': ['SBC Exports']}
    out = {}
    for s in U:
        pats = list(extra.get(s, []))
        nm = [w for w in re.sub(r'\b(limited|ltd\.?|ltd|india|industries|company|corporation|enterprises)\b|[(),.]', ' ', names.get(s, ''), flags=re.I).split()
              if w.lower() not in STOP]
        rx = []
        if len(nm) >= 2: rx.append(re.escape(nm[0]) + r'\W+(?:(?:of|and|&)\W+)?' + re.escape(nm[1]))      # "Navin Fluorine", "Bank of Maharashtra"
        if nm and nm[0].lower() not in GENERIC and len(nm[0]) >= 6: rx.append('(?-i:' + re.escape(nm[0][0].upper() + nm[0][1:].lower()) + ')')   # distinctive single word, capitalised: "Sansera"
        rx += [re.escape(p) for p in pats]
        if len(s) >= 4 and s != 'NSE': rx.append(r'(?-i:' + re.escape(s) + r')')   # the NSE symbol, only in capitals ("SANSERA")
        if rx: out[s] = re.compile(r'(?<![A-Za-z])(' + '|'.join(dict.fromkeys(rx)) + r')(?![A-Za-z])', re.I)
    return out, names

def score(it, U, AL):
    text = it['title'] + ' ' + it['sum']; low = text.lower()
    it['tags'] = []; sc = 0
    for s, rx in AL.items():
        if rx.search(text):
            it['tags'].append(s); sc += {'MID 10': 12, 'NSE Ltd': 8, 'New IPO': 7, 'Paper': 6, 'Watch': 6}[U[s][0]]
    it['mf'] = sorted({lab for rx, lab in MF.items() if re.search(rx, low)})
    if it['mf']: sc += 6 if it['mf'] != ['Mutual funds'] else 3
    it['macro'] = sum(bool(re.search(rx, low)) for rx in MACRO); sc += min(6, 3 * it['macro'])
    if re.search(MARKET, low): sc += 2
    if re.search(JUNK, low) and not it['tags']: sc -= 8
    if it['brand'] in ('Zee Business', 'CNBC Awaaz'): sc += 1      # the two channels PARESH asked for
    it['score'] = sc
    return it

def toks(t): return {w for w in re.findall(r'\w+', t.lower()) if len(w) > 2}
def dedupe(items):
    keep = []
    for it in items:
        tk = toks(it['title'])
        if any(len(tk & k['_tk']) / max(1, min(len(tk), len(k['_tk']))) > .6 for k in keep): continue
        it['_tk'] = tk; keep.append(it)
    return keep

def nse_filings(U, since):
    """NSE announcements (from the collector) for MID 10 / watch / IPO stocks since yesterday morning."""
    import glob, csv
    rows = []
    for f in sorted(glob.glob(os.path.join(HERE, 'collect', 'announcements', '*.csv')))[-2:]:
        with open(f) as fh:
            for r in csv.DictReader(fh):
                s = (r.get('symbol') or '').strip().upper()
                if s not in U: continue
                cats = set((r.get('category') or '').split(','))
                if not (cats & NSE_KEEP): continue
                try: p = dt.datetime.strptime(r['pub'], '%d-%b-%Y %H:%M:%S').replace(tzinfo=IST)
                except Exception: continue
                if p < since: continue
                subj = re.sub(r'^.*?has informed the Exchange (about|regarding)\s*', '', r.get('subject', ''), flags=re.I).split('|')[0].strip()
                rows.append({'sym': s, 'pub': p, 'subj': subj[:140], 'cat': ', '.join(sorted(cats & NSE_KEEP)).replace('_', ' '), 'link': r.get('link', '')})
    rows.sort(key=lambda r: ({'MID 10': 0, 'NSE Ltd': 1, 'Paper': 2, 'New IPO': 3, 'Watch': 4}[U[r['sym']][0]], -r['pub'].timestamp()))
    return rows[:12]

# ───────────── overnight global cues (numbers) ─────────────
CUES = [('S&P 500', '^GSPC'), ('Nasdaq', '^IXIC'), ('Dow', '^DJI'), ('Nikkei', '^N225'), ('Hang Seng', '^HSI'), ('Brent $', 'BZ=F'),
        ('USD/INR', 'INR=X'), ('Gold $', 'GC=F'), ('US 10Y %', '^TNX'), ('Dollar idx', 'DX-Y.NYB'), ('NIFTY 50', '^NSEI'), ('India VIX', '^INDIAVIX')]
BAD_UP = {'Brent $', 'USD/INR', 'US 10Y %', 'Dollar idx', 'India VIX'}   # rising = bad for Indian stocks -> show red

def cues():
    try:
        import yfinance as yf
        d = yf.download([t for _, t in CUES], period='10d', interval='1d', auto_adjust=False, progress=False, threads=True)['Close']
    except Exception as e: log('cues:', e); return []
    out = []
    for lab, t in CUES:
        try:
            s = d[t].dropna()
            if len(s) < 2: continue
            out.append((lab, float(s.iloc[-1]), (s.iloc[-1] / s.iloc[-2] - 1) * 100, s.index[-1].strftime('%d %b')))
        except Exception: pass
    return out

def tint(chg, invert=False):
    v = -chg if invert else chg
    if v >= 1: return '#8ce99a'
    if v >= .25: return '#d3f9d8'
    if v > -.25: return '#f1f3f5'
    if v > -1: return '#ffe3e3'
    return '#ffa8a8'

def gemini_models(key):
    """Free-tier Flash models this key can use, best first (model names change every few months, so ask the API)."""
    pref = [os.environ.get('GEMINI_MODEL', '')]
    try:
        r = urllib.request.urlopen(urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200', headers={'x-goog-api-key': key}), timeout=30)
        ms = [m['name'].split('/')[-1] for m in json.loads(r.read()).get('models', []) if 'generateContent' in m.get('supportedGenerationMethods', [])]
        fl = [m for m in ms if 'flash' in m and not re.search(r'lite|image|tts|live|audio|thinking|exp|preview|8b', m)]
        def ver(m):
            v = re.search(r'(\d+(?:\.\d+)?)', m); return float(v.group(1)) if v else 0
        lite = [m for m in ms if 'flash-lite' in m and not re.search(r'image|tts|live|audio|preview|exp', m)]
        # newest Flash first, then the lighter Flash-Lite models (less busy when Flash returns 503)
        pref += sorted(fl, key=lambda m: (-ver(m), m.endswith('latest')))[:4] + sorted(lite, key=lambda m: -ver(m))[:2] + ['gemini-flash-latest']
        log('Gemini models available (flash):', ', '.join(fl[:8]))
    except Exception as e:
        log('Gemini model list failed:', e); pref += ['gemini-flash-latest', 'gemini-2.5-flash']
    return [m for m in dict.fromkeys(pref) if m and m != 'gemini-2.5-flash'][:7]

# ───────────── optional AI summaries (Google Gemini free tier; secret GEMINI_API_KEY) ─────────────
AI_DEADLINE = None   # epoch seconds; set by build()
def ai_summaries(groups, cue):
    """One Gemini call: a crisp English line per story (also for Hindi headlines) + '5 things to know today'.
    Returns (brief list, {id: line}); empty when no key or on any error, and the email falls back to the sources' own first lines."""
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: return [], {}
    items = [it for g in groups for it in g]
    for n, it in enumerate(items): it['id'] = n
    lines = [f'{it["id"]}. [{it["src"]}]' + (f' (about: {", ".join(it.get("tags", []))})' if it.get('tags') else '') + f' {it["title"]} :: {it["sum"]}' for it in items]
    cues_txt = '; '.join(f'{lab} {v:,.2f} ({c:+.2f}%)' for lab, v, c, d in cue)
    prompt = ("You write a morning news brief for an Indian retail investor (momentum stock portfolio of mid caps, mutual fund SIPs, "
              "watches NIFTY, crude, rupee, FII/DII, RBI, Fed). Below are numbered news items (some headlines in Hindi) and overnight market numbers.\n"
              "Return JSON: {\"brief\": [5 short bullet strings: the 5 most important things to know today, market-relevant first, "
              "each max 22 words, plain English, include numbers when given], \"items\": {\"<id>\": \"one crisp English sentence, max 20 words, "
              "saying what happened and why it matters; no hype, do not invent facts beyond the item\"}, \"titles\": {\"<id>\": \"English translation of the headline, "
              "ONLY for items whose headline is in Hindi\"}}. Cover every id. Everything must be in English. For market moves use the overnight numbers exactly as given; a number from a headline must stay attached to what the headline says (e.g. a monthly fall is not an overnight fall).\n\n"
              f"Overnight numbers: {cues_txt}\n\nItems:\n" + '\n'.join(lines))
    def call(model, think):
        gc = {'responseMimeType': 'application/json', 'temperature': 0.2, 'maxOutputTokens': 8192}
        if think: gc['thinkingConfig'] = {'thinkingLevel': 'low'}   # plain summaries need little reasoning; much faster
        body = json.dumps({'contents': [{'parts': [{'text': prompt}]}], 'generationConfig': gc}).encode()
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
        return urllib.request.urlopen(urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json', 'x-goog-api-key': key}), timeout=max(20, min(150, (AI_DEADLINE or time.time() + 150) - time.time())))
    # Gemini is often busy (503), mostly in the Indian evening; keep cycling through the models until the deadline
    # (a few minutes after the send time - the email waits for :45 anyway), with a pause between rounds.
    models = gemini_models(key); deadline = AI_DEADLINE or time.time() + 9 * 60
    tries = []
    for rnd in range(8):
        tries += [(m, rnd % 2 == 0, rnd) for m in models]
    last_rnd = 0
    for model, think, rnd in tries:
        if time.time() > deadline: log('AI summaries: deadline reached, sending without AI'); break
        if rnd != last_rnd: last_rnd = rnd; time.sleep(min(40, max(0, deadline - time.time())))
        try:
            try: r = call(model, think)
            except urllib.error.HTTPError as e:
                if e.code != 400 or not think: raise
                r = call(model, False)      # model without thinking levels
            txt = json.loads(r.read())['candidates'][0]['content']['parts'][0]['text']
            j = json.loads(re.sub(r'^```(json)?|```$', '', txt.strip()))
            got = {int(k): clean(v) for k, v in (j.get('items') or {}).items() if str(k).isdigit()}
            for k, v in (j.get('titles') or {}).items():
                if str(k).isdigit() and int(k) < len(items) and v and not DEV.search(v): items[int(k)]['title_en'] = clean(v)
            log(f'AI summaries: {model}, {len(got)}/{len(items)} items')
            return [clean(b) for b in (j.get('brief') or [])][:5], got
        except Exception as e:
            log(f'AI summaries via {model} (thinking low={think}) failed: {type(e).__name__} {str(e)[:120]}')
    return [], {}

# ───────────── HTML ─────────────
def chip(t, bg): return f'<span style="background:{bg};padding:0 4px;border-radius:3px;font-size:11px;white-space:nowrap">{esc(t)}</span>'
def ago(p, now):
    if not p: return ''
    h = (now - p).total_seconds() / 3600
    return f'{max(1, int(h * 60))}m ago' if h < 1 else f'{int(h)}h ago'

def item_html(it, U, now, show_src=True):
    chips = ''.join(chip(s, U[s][1]) + ' ' for s in it.get('tags', [])[:3])
    chips += ''.join(chip('MF: ' + m, '#fcc2d7') + ' ' for m in it.get('mf', [])[:1] if m != 'Mutual funds')
    src = chip(it['src'], SRC_COLOR.get(it['brand'], '#e9ecef')) if show_src else esc(it['src'])
    line = it.get('ai') or it['sum']
    s = f'<div style="color:#444;font-size:12px">{"🧠 " if it.get("ai") else ""}{esc(line)}</div>' if line and line.lower()[:40] != it['title'].lower()[:40] else ''
    return (f'<tr><td style="padding:5px 4px;border-bottom:1px solid #eee">{chips}<a href="{esc(it["link"])}" style="color:#1c1c1c;text-decoration:none;font-weight:bold">{esc(it["title"])}</a>'
            f'{s}<div style="font-size:11px;color:#888">{src} · {ago(it["pub"], now)}</div></td></tr>')

def section(title, color, rows_html, note=''):
    if not rows_html: return ''
    n = f'<div style="font-size:11px;color:#666;padding:2px 6px">{note}</div>' if note else ''
    return (f'<h3 style="margin:16px 0 4px;padding:6px 8px;background:{color};border-radius:4px;font-size:15px">{title}</h3>{n}'
            f'<table width="100%" cellpadding="0" cellspacing="0" style="font-size:13px">{"".join(rows_html)}</table>')

FOLLOWUP = False   # True: an 'AI summaries' follow-up of an edition that went out without AI
TG = {}   # filled by build(): what the news Telegram bot gets after the email goes out

def telegram_digest(ed, now):
    """Short version of the edition for the NEWS bot only (never the portfolio bot): 5 things + your stocks/funds + macro."""
    try:
        import outputs
        tok, chat = outputs.tg_target('news', fallback=False)
        if not (tok and chat): log('news bot not set up: no Telegram digest'); return
        L = [f"{EDITIONS[ed][1]} · {now:%d %b}"]
        if TG.get('brief'): L += ['', '🧠 5 things to know'] + [f'{n}. {b}' for n, b in enumerate(TG['brief'], 1)]
        for head, items in (('⭐ Your stocks & funds', TG.get('mine', [])[:8]), ('🏦 Macro', TG.get('macro', [])[:5])):
            if items:
                L += ['', head]
                for it in items:
                    tags = ', '.join(it.get('tags', [])[:3])
                    L.append(f"• {('[' + tags + '] ') if tags else ''}{it['title']}" + (f"\n  {it['ai']}" if it.get('ai') else '') + f"\n  {it['link']}")
        L += ['', 'Full brief with FII/DII and filings is in your email.']
        outputs.telegram(None, '\n'.join(L), bot='news', fallback=False, wa=True); log('news Telegram digest sent')
    except Exception as e:
        log('news Telegram digest failed:', e)

def build(now, preview=False):
    ed = edition(now); _, TITLE, H_MKT, H_GEN = EDITIONS[ed]
    since_mkt = now - dt.timedelta(hours=H_MKT)   # morning: since ~2:45 PM yesterday; evening: since ~8:45 AM
    since_gen = now - dt.timedelta(hours=H_GEN)
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(fetch, FEEDS))
    status = []
    allit = []
    for (lab, url, kind), items, err in res:
        status.append((lab, kind, len(items), err))
        allit += items
    if not os.environ.get('GEMINI_API_KEY', '').strip():   # PARESH wants English only: without AI translation, drop Hindi stories
        allit = [i for i in allit if not DEV.search(i['title'])]
    log('feeds:', ', '.join(f'{l}/{k}={n}' + (f' ERR {e}' if e else '') for l, k, n, e in status))
    U = my_universe(); AL, names = name_aliases(U)

    mkt = [score(it, U, AL) for it in allit if it['kind'] == 'market' and (it['pub'] is None or it['pub'] >= since_mkt)]
    mkt.sort(key=lambda i: (-i['score'], -(i['pub'].timestamp() if i['pub'] else 0)))
    mkt = dedupe(mkt)
    mine = [i for i in mkt if i['tags'] or (i['mf'] and i['mf'] != ['Mutual funds'])][:10]
    used = {id(i) for i in mine}
    macro = [i for i in mkt if id(i) not in used and i['macro'] and i['score'] >= 4][:7]
    used |= {id(i) for i in macro}
    # make sure both channels PARESH asked for are always represented
    rest = [i for i in mkt if id(i) not in used and i['score'] >= 3]
    top = []
    for b in ('Zee Business', 'CNBC Awaaz'):
        top += [i for i in rest if i['brand'] == b][:4]
    top += [i for i in rest if i not in top][:max(0, 14 - len(top))]
    top.sort(key=lambda i: -i['score'])
    mf_gen = [i for i in mkt if id(i) not in used and i not in top and i['mf'] == ['Mutual funds'] and i['score'] >= 4][:3]

    def gen(kind, n):
        g = [it for it in allit if it['kind'] == kind and (it['pub'] is None or it['pub'] >= since_gen)
             and not re.search(JUNK, it['title'].lower()) and not re.search(GEN_SKIP, it['title'].lower())]
        # important topics first (policy, economy, big events), then Google's own top-story order
        g.sort(key=lambda i: (not re.search(GEN_GOOD, (i['title'] + ' ' + i['sum']).lower()), i['brand'] != 'Google News', i['rank']))
        return dedupe(g)[:n]
    india = gen('india', 6)
    air = [i for i in gen('india', 40) if i['brand'] == 'AIR News' and i not in india][:3]   # PARESH asked for NewsOnAir (AIR) too
    india = india + air
    it_tk = [i['_tk'] for i in india]
    world = [w for w in gen('world', 9) if not any(len(w['_tk'] & k) / max(1, min(len(w['_tk']), len(k))) > .6 for k in it_tk)][:5]
    seen_tk = [i['_tk'] for i in india + world]
    other = [o for o in gen('other', 12) if re.search(GEN_GOOD, (o['title'] + ' ' + o['sum']).lower())
             and not any(len(o['_tk'] & k) / max(1, min(len(o['_tk']), len(k))) > .6 for k in seen_tk)][:3]
    filings = [] if FOLLOWUP else nse_filings(U, now - dt.timedelta(hours=24))
    cue = cues()
    global AI_DEADLINE
    send_t = now.replace(hour=EDITIONS[ed][0][0], minute=EDITIONS[ed][0][1], second=0)
    AI_DEADLINE = max(time.time() + 6 * 60, send_t.timestamp() + 3 * 60)
    brief, ai = ai_summaries([mine, macro, top, mf_gen, india, world, other], cue)
    for g in (mine, macro, top, mf_gen, india, world, other):
        for it in g:
            it['ai'] = ai.get(it.get('id'))
            if it['ai'] and DEV.search(it['ai']): it['ai'] = None
            if DEV.search(it['title']) and it.get('title_en'): it['title'] = it['title_en']
            if DEV.search(it['sum']): it['sum'] = ''
    # English only: anything still in Hindi (AI off or failed) is left out
    mine, macro, top, mf_gen, india, world, other = [[i for i in g if not DEV.search(i['title'])] for g in (mine, macro, top, mf_gen, india, world, other)]
    TG['brief'], TG['mine'], TG['macro'] = brief, mine, macro

    day = now.strftime('%a %d %b %Y')
    P = [f'<div style="font-family:Arial,sans-serif;max-width:720px;color:#1c1c1c">',
         f'<div style="background:#1864ab;color:#fff;padding:10px 12px;border-radius:6px"><b style="font-size:18px">{TITLE} · {day}{" · 🧠 AI summaries" if FOLLOWUP else ""}</b>'
         f'<div style="font-size:12px;opacity:.9">Markets for your portfolio first, then India and world. Chips: '
         f'{chip("MID 10", "#b2f2bb")} {chip("Paper", "#d0ebff")} {chip("Watch", "#fff3bf")} {chip("New IPO", "#e5dbff")} {chip("NSE Ltd", "#c5f6fa")}</div></div>']
    if cue and not FOLLOWUP:
        cells = ''.join(f'<td bgcolor="{tint(c, lab in BAD_UP)}" align="center" style="padding:4px;font-size:11px;border:1px solid #fff">'
                        f'{esc(lab)}<br><b style="font-size:13px">{v:,.2f}</b><br>{c:+.2f}%</td>' + ('</tr><tr>' if k == 5 else '')
                        for k, (lab, v, c, d) in enumerate(cue))
        P.append(f'<h3 style="margin:14px 0 4px;font-size:15px">🌏 {"Overnight cues" if ed == "morning" else "Market snapshot"} <span style="font-size:11px;color:#777;font-weight:normal">'
                 f'last close vs previous; red = bad for Indian stocks (for crude, rupee, yields, VIX a rise is red)</span></h3>'
                 f'<table width="100%" cellspacing="0" cellpadding="0"><tr>{cells}</tr></table>')
    if brief:
        P.append('<div style="margin-top:12px;background:#fff9db;border-left:5px solid #fab005;padding:6px 10px;border-radius:4px">'
                 '<b style="font-size:15px">🧠 5 things to know today</b><ol style="margin:4px 0 2px 18px;padding:0;font-size:13px">'
                 + ''.join(f'<li style="margin:2px 0">{esc(b)}</li>' for b in brief) + '</ol></div>')
    P.append('<div style="margin-top:14px;font-size:17px;font-weight:bold;border-bottom:3px solid #1864ab">PART 1 · Markets</div>')
    if FOLLOWUP:
        P.append('<div style="font-size:12px;color:#555;margin-top:6px">Gemini was busy when this edition went out, so here are the same stories with AI summaries. '
                 'Numbers, FII/DII and filings are in the earlier email.</div>')
    else:
      try:
        import fii_dii
        fh, fc = fii_dii.html(esc); P.append(fh); log('FII/DII:', fc)
      except Exception as e: log('FII/DII section failed:', e)
    P.append(section('⭐ Your stocks & funds in the news', '#d3f9d8', [item_html(i, U, now) for i in mine],
                     '' if mine else ''))
    if filings:
        fr = [f'<tr><td style="padding:4px;border-bottom:1px solid #eee">{chip(r["sym"], U[r["sym"]][1])} {chip(r["cat"], "#c3fae8")} '
              f'<a href="{esc(r["link"])}" style="color:#1c1c1c;text-decoration:none">{esc(r["subj"])}</a> '
              f'<span style="font-size:11px;color:#888">{r["pub"]:%d %b %H:%M}</span></td></tr>' for r in filings]
        P.append(section('🗂 NSE filings for your stocks (last 24h)', '#c3fae8', fr))
    P.append(section('🛢 Macro: RBI, Fed, crude, rupee, FII/DII', '#ffec99', [item_html(i, U, now) for i in macro]))
    P.append(section('📈 Market news (Zee Business, CNBC Awaaz and others)', '#ffd8a8', [item_html(i, U, now) for i in top]))
    P.append(section('💰 Mutual funds', '#fcc2d7', [item_html(i, U, now) for i in mf_gen]))
    P.append('<div style="margin-top:18px;font-size:17px;font-weight:bold;border-bottom:3px solid #495057">PART 2 · Today\'s important news</div>')
    P.append(section('🇮🇳 India', '#e7f5ff', [item_html(i, U, now, False) for i in india]))
    P.append(section('🌍 World', '#f3f0ff', [item_html(i, U, now, False) for i in world]))
    P.append(section('🔬 Science, tech & health', '#e6fcf5', [item_html(i, U, now, False) for i in other]))
    bad = [f'{l} ({k})' for l, k, n, e in status if e]
    P.append('<div style="font-size:10px;color:#999;margin-top:14px">Sources: Zee Business (site, Hindi site, YouTube), CNBC Awaaz (Hindi stories appear only when AI translation is on), '
             'CNBC-TV18, ET Markets, Business Standard, Mint, Google News, The Hindu, AIR NewsOnAir, BBC; NSE filings; prices from Yahoo Finance. ' + ('🧠 lines are AI summaries (Google Gemini); check the source before acting. ' if ai else '') +
             'RedboxGlobal is not included: it publishes on X / a paid app, no free feed.'
             + (f' Not reachable today: {esc(", ".join(bad))}.' if bad else '') + '</div></div>')
    body = ''.join(P)
    counts = dict(mine=len(mine), filings=len(filings), macro=len(macro), market=len(top), mf=len(mf_gen), india=len(india), world=len(world), other=len(other), cues=len(cue), ai=len(ai))
    return body, counts

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--preview'); ap.add_argument('--force', action='store_true'); a = ap.parse_args()
    now = dt.datetime.now(IST); today = now.strftime('%Y-%m-%d')
    ed = edition(now); SEND_AT, TITLE = EDITIONS[ed][0], EDITIONS[ed][1]
    sent = os.path.join(STATE, 'news_sent.txt' if ed == 'morning' else 'news_sent_evening.txt')
    force = a.force or os.environ.get('FORCE_NEWS') == 'true'
    pend = os.path.join(STATE, 'news_ai_pending.txt')
    if not a.preview:
        if os.path.exists(sent) and open(sent).read().strip() == today and not force:
            return ai_followup(pend, now)
        user, pw = os.environ.get('GMAIL_USER'), os.environ.get('GMAIL_APP_PASSWORD')
        if not user or not pw: log('GMAIL_USER / GMAIL_APP_PASSWORD not set'); return
    if not a.preview and not force and now < now.replace(hour=SEND_AT[0], minute=SEND_AT[1]) - dt.timedelta(minutes=24):
        log(f'too early (GitHub ran this schedule on time); a later run sends at {SEND_AT[0]}:{SEND_AT[1]:02d}'); return
    body, counts = build(now)
    if len(body.encode()) > MAX_HTML: log('WARNING: email is %.0f KB' % (len(body.encode()) / 1024))
    log(ed + ' email: %.0f KB, %s' % (len(body.encode()) / 1024, counts))
    if a.preview:
        open(a.preview, 'w').write('<!doctype html><meta charset="utf-8"><body style="margin:0;padding:12px;background:#fff">' + body + '</body>'); return
    if not force:   # an early (on-time) run waits for 8:45 so the email lands at the same time every day
        t = now.replace(hour=SEND_AT[0], minute=SEND_AT[1], second=0)
        w = (t - dt.datetime.now(IST)).total_seconds()
        if 0 < w < 20 * 60: log(f'waiting {w / 60:.0f} min until {SEND_AT[0]}:{SEND_AT[1]:02d}'); time.sleep(w)
    to = os.environ.get('EMAIL_TO') or user
    msg = EmailMessage(); msg['From'] = user; msg['To'] = to
    msg['Subject'] = f"{TITLE} {now:%d %b}: {counts['mine']} on your stocks · {counts['macro']} macro · {counts['india'] + counts['world']} India/world"
    msg.set_content('Open this email in HTML view.'); msg.add_alternative(body, subtype='html')
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context()) as s:
        s.login(user, pw); s.send_message(msg)
    os.makedirs(STATE, exist_ok=True); open(sent, 'w').write(today); log(ed + ' email sent to', to)
    telegram_digest(ed, now)
    if counts.get('ai', 0) == 0 and os.environ.get('GEMINI_API_KEY', '').strip():
        open(pend, 'w').write(json.dumps({'edition': ed, 'at': now.isoformat()})); log('AI summaries missing: follow-up runs will retry Gemini')
    elif os.path.exists(pend): os.remove(pend)

def send(subject, body):
    user, pw = os.environ['GMAIL_USER'], os.environ['GMAIL_APP_PASSWORD']; to = os.environ.get('EMAIL_TO') or user
    msg = EmailMessage(); msg['From'] = user; msg['To'] = to; msg['Subject'] = subject
    msg.set_content('Open this email in HTML view.'); msg.add_alternative(body, subtype='html')
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context()) as s:
        s.login(user, pw); s.send_message(msg)

def ai_followup(pend, now):
    """The edition went out without AI (Gemini busy): retry Gemini; when it answers, send the same stories with AI summaries once."""
    global FOLLOWUP
    if not os.path.exists(pend): log(edition(now) + ' email already sent today'); return
    try: P_ = json.loads(open(pend).read()); at = dt.datetime.fromisoformat(P_['at'])
    except Exception: os.remove(pend); return
    if P_['edition'] != edition(now) or at.date() != now.date(): log('AI follow-up: pending one is for another edition'); return
    if now - at > dt.timedelta(hours=3): os.remove(pend); log('AI follow-up: gave up (3 h passed)'); return
    if not os.environ.get('GMAIL_USER') or not os.environ.get('GMAIL_APP_PASSWORD'): return
    FOLLOWUP = True
    body, counts = build(at)
    if counts.get('ai', 0) == 0: log('AI follow-up: Gemini still busy, next run retries'); return
    ed = P_['edition']; title = EDITIONS[ed][1]
    send(f"🧠 {title} {at:%d %b}: AI summaries ({counts['ai']} stories)", body)
    os.remove(pend); log('AI follow-up sent: %.0f KB, %s' % (len(body.encode()) / 1024, counts))

if __name__ == '__main__':
    main()
