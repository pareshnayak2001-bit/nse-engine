#!/usr/bin/env python3
"""AI check of new NSE company filings (info only; MID 10 rules are not touched).

Universe (PARESH, 5 Dec): every stock in the NSE indices (NIFTY Total Market = NIFTY 500 + Microcap 250) plus recent IPOs
from state/ipo_tracker.csv and the stocks in the engine's own lists/holdings. Refreshed once a day into collect/universe.csv.
BSE: BSE's API refuses GitHub runners (403), so BSE-only filings are not covered; companies listed on both file the same
documents on NSE, so those are covered.

Steps, each run (called from collector.py after the NSE feeds are read):
  1. new announcements (collect/announcements) for universe stocks, last 3 days, not yet checked
  2. routine filings (trading window, newspaper ads, share-certificate losses, meet schedules, ...) skipped by a keyword filter
  3. the rest: first ~2,500 characters of the attached PDF (or the XBRL) + headline, 25 filings per Gemini call (free tier)
  4. result -> collect/ai_filings.csv (rolling 30 days): symbol, verdict good/bad/neutral, severity 1-3, one plain line
  5. Telegram: bad filings (severity >= 2) on paper holdings, and severity-3 bad ones (fraud, auditor quits, default ...) anywhere
The live app reads collect/ai_filings.csv and shows the line on the stock, in the news card and as a badge."""
import os, re, io, json, glob, time, datetime as dt, urllib.request, urllib.error
import pandas as pd
import core

HERE = core.HERE; OUT = os.path.join(HERE, 'collect')
AI_FILE = os.path.join(OUT, 'ai_filings.csv'); UNI_FILE = os.path.join(OUT, 'universe.csv')
BATCH, MAX_CALLS = 25, int(os.environ.get('FILINGS_AI_CALLS', '8'))
ROUTINE = re.compile(
    r'trading window|newspaper|publication|loss of (share|certificate)|duplicate (share )?certificate|issue of duplicate|share certificate|'
    r'schedule of (analyst|meet)|analysts? or institutional investors? meet|analysts?/institutional investor meet|investor meet para|'
    r'audio recording|recording of|transcript|certificate under reg|compliance certificate|reg(ulation)?\.? ?74 ?\(5\)|74\(5\)|'
    r'record date|book closure|interest payment|payment of interest|redemption|\besop|\besos|employee stock|'
    r'registrar|\brta\b|kyc|e-?voting|scrutini[sz]er|postal ballot notice|notice of (the )?(agm|egm|annual general)|annual report|'
    r'business responsibility|secretarial|reg(ulation)? ?7\(3\)|reg(ulation)? ?40\(9\)|reg(ulation)? ?40\(10\)|'
    r'intimation of board meeting|board meeting intimation|prior intimation|change in (the )?(email|website|address|contact)|'
    r'credit rating.{0,40}reaffirm|reaffirm|statement of investor complaints|investor complaints|disclosure of related party|'
    r'certificate of (interest|payment)|clarification.{0,20}volume|price movement|postal ballot|voting results|esg rating|investor presentation', re.I)

def log(*a): core.log.info(' '.join(str(x) for x in a))

# ───────────── universe ─────────────
INDEX_URLS = ['https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv',
              'https://niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv',
              'https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv',
              'https://nsearchives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv']

def universe():
    """{symbol: why} — NSE index stocks + recent IPOs + engine lists. Cached a day."""
    if os.path.exists(UNI_FILE) and time.time() - os.path.getmtime(UNI_FILE) < 20 * 3600:
        u = pd.read_csv(UNI_FILE, dtype=str).fillna(''); return dict(zip(u['symbol'], u['why']))
    U = {}
    got_total = False
    for url in INDEX_URLS:
        if got_total and 'totalmarket' not in url and '500list' in url: continue
        try:
            raw = core.http_get(url, tries=2)
            d = pd.read_csv(io.BytesIO(raw)); d.columns = [c.strip() for c in d.columns]
            for s in d['Symbol'].astype(str).str.strip(): U.setdefault(s, 'index')
            if 'totalmarket' in url: got_total = True
            log('universe: %s -> %d' % (url.rsplit('/', 1)[-1], len(d)))
            if got_total and len(U) > 600: break
        except Exception as e:
            log('universe: %s failed (%s)' % (url.rsplit('/', 1)[-1], e))
    for f, why in [('ipo_tracker.csv', 'ipo'), ('watch150.csv', 'top150'), ('quality_app.csv', 'quality'), ('quality_list.csv', 'quality'),
                   ('live_ref.csv', 'index'), ('candidates.csv', 'engine')]:
        p = core.paper_path(f)
        if os.path.exists(p):
            try:
                for s in pd.read_csv(p, dtype=str)['symbol'].dropna().astype(str).str.strip(): U.setdefault(s, why)
            except Exception: pass
    for s in holdings(): U[s] = 'holding'
    if len(U) < 100 and os.path.exists(UNI_FILE):      # download failed: keep yesterday's list
        u = pd.read_csv(UNI_FILE, dtype=str).fillna(''); return dict(zip(u['symbol'], u['why']))
    os.makedirs(OUT, exist_ok=True)
    pd.DataFrame({'symbol': list(U), 'why': list(U.values())}).to_csv(UNI_FILE, index=False)
    log('universe: %d stocks' % len(U)); return U

def holdings():
    out = []
    for p in glob.glob(os.path.join(HERE, 'state', 'holdings*.json')):
        try:
            s = json.load(open(p)); out += list(s.get('units', {})) + list((s.get('pending') or {}).get('target', []))
        except Exception: pass
    return [x for x in dict.fromkeys(out) if x and x != 'GOLDBEES']

# ───────────── filing text ─────────────
def sym_from_link(link):
    m = re.search(r'/corporate/([A-Z0-9&\-]+)_\d{8}', str(link)); return m.group(1) if m else ''

def doc_text(link, n=2500):
    """First ~n characters of the filing's PDF (or XBRL fields). Empty if not readable."""
    try:
        raw = core.http_get(link, timeout=25, tries=2)
    except Exception:
        return ''
    if not raw: return ''
    if link.endswith('.xml'):
        x = raw.decode('utf-8', 'replace')
        kv = re.findall(r'<in-capmkt:([A-Za-z]+)[^>]*>([^<]{1,400})</in-capmkt:', x)
        return '; '.join(f'{k}: {v.strip()}' for k, v in kv if k not in ('ISIN', 'ScripCode', 'MSEISymbol'))[:n]
    if raw[:4] != b'%PDF': return ''
    try:
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(raw)); t = ''
        for pg in r.pages[:4]:
            t += (pg.extract_text() or '') + '\n'
            if len(t) > n * 2: break
        t = re.sub(r'\s+', ' ', t)
        # skip the letterhead / "To, The Manager, Listing Department ..." boilerplate
        m = re.search(r'(sub(ject)?\s*[:\-]|dear sir|dear madam)', t, re.I)
        if m and m.start() < 1200: t = t[m.start():]
        return t[:n]
    except Exception:
        return ''

# ───────────── Gemini ─────────────
PROMPT = ("You check Indian listed-company stock-exchange filings for a retail investor who holds mid/small-cap momentum stocks. "
          "For each numbered filing decide the likely effect on the share price and on trust in the company.\n"
          "verdict: \"bad\" (negative for the stock or a governance red flag), \"good\" (clearly positive: big order, strong results, "
          "upgrade, buyback, capacity win...), or \"neutral\" (routine / no real effect).\n"
          "severity: 3 = serious (fraud, forensic audit, auditor or CFO/CEO quits suddenly, default, insolvency, SEBI/ED/CBI/tax action, "
          "promoter pledge jump, big loss or profit collapse, major plant shutdown) or very strong good news (large order vs company size, "
          "results far above normal); 2 = notable; 1 = minor.\n"
          "line: one plain-English sentence, max 18 words, saying what happened and why it matters, using numbers from the text. "
          "Do not invent facts; if the text is only a headline, say only what it says.\n"
          "Return JSON {\"<id>\": {\"v\": \"good|bad|neutral\", \"s\": 1|2|3, \"line\": \"...\"}} covering every id.\n\nFilings:\n")

def gemini(items, deadline):
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: log('filings AI: no GEMINI_API_KEY, skipped'); return {}
    try:
        from news_email import gemini_models
        models = gemini_models(key)
    except Exception as e:
        log('filings AI: model list failed (%s)' % e); models = ['gemini-flash-latest', 'gemini-flash-lite-latest']
    txt = '\n'.join(f'{i}. [{it["symbol"]}] {it["head"]}' + (f' :: {it["text"]}' if it['text'] else '') for i, it in enumerate(items))
    body = json.dumps({'contents': [{'parts': [{'text': PROMPT + txt}]}],
                       'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1, 'maxOutputTokens': 8192}}).encode()
    for rnd in range(3):
        for m in models:
            if time.time() > deadline: return {}
            try:
                url = f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent'
                r = urllib.request.urlopen(urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json', 'x-goog-api-key': key}), timeout=120)
                t = json.loads(r.read())['candidates'][0]['content']['parts'][0]['text']
                j = json.loads(re.sub(r'^```(json)?|```$', '', t.strip()))
                out = {}
                for k, v in j.items():
                    if str(k).isdigit() and int(k) < len(items) and isinstance(v, dict):
                        vv = str(v.get('v', 'neutral')).lower(); vv = vv if vv in ('good', 'bad', 'neutral') else 'neutral'
                        try: s = max(1, min(3, int(v.get('s', 1))))
                        except Exception: s = 1
                        out[int(k)] = (vv, s, re.sub(r'\s+', ' ', str(v.get('line', ''))).strip()[:200], m)
                return out
            except Exception as e:
                log(f'filings AI via {m} failed: {type(e).__name__} {str(e)[:100]}')
        time.sleep(20)
    return {}

# ───────────── main step ─────────────
def run(c=None, budget_s=600):
    t0 = time.time(); deadline = t0 + budget_s
    U = universe()
    files = sorted(glob.glob(os.path.join(OUT, 'announcements', '*.csv')))[-2:]
    if not files: return
    A = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True).fillna('')
    A['symbol'] = [s or sym_from_link(l) for s, l in zip(A['symbol'], A['link'])]
    A = A[A['symbol'].isin(U.keys())]
    pub = pd.to_datetime(A['pub'], errors='coerce', utc=True)
    A = A[pub >= pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=3)].drop_duplicates('link')
    old = pd.read_csv(AI_FILE, dtype=str).fillna('') if os.path.exists(AI_FILE) else pd.DataFrame(columns=['link'])
    A = A[~A['link'].isin(old['link'])]
    head = A['subject'].str.replace(r'\s+', ' ', regex=True)
    routine = head.str.contains(re.sub(r'\((?!\?)', '(?:', ROUTINE.pattern), flags=re.I, regex=True) if len(head) else head.astype(bool)
    skip = A[routine]; A = A[~routine]
    # holdings and IPOs first, then the rest; newest first inside each
    pri = A['symbol'].map(lambda s: {'holding': 0, 'ipo': 1}.get(U.get(s), 2))
    A = A.assign(_p=pri, _t=pd.to_datetime(A['pub'], errors='coerce', utc=True)).sort_values(['_p', '_t'], ascending=[True, False])
    A = A.head(BATCH * MAX_CALLS)
    log('filings AI: %d new for the %d-stock list, %d routine skipped, %d to check' % (len(A) + len(skip), len(U), len(skip), len(A)))
    rows = [{'link': l, 'symbol': s, 'pub': p, 'subject': h[:200], 'verdict': 'routine', 'sev': '0', 'line': '', 'model': '',
             'at': dt.datetime.now().isoformat(timespec='minutes')} for l, s, p, h in zip(skip['link'], skip['symbol'], skip['pub'], skip['subject'])]
    items = []
    for r in A.itertuples():
        h = re.sub(r'\s+', ' ', r.subject)
        h = re.sub(r'^.*?has informed the Exchange (about|regarding)\s*', '', h, flags=re.I)[:300]
        items.append({'link': r.link, 'symbol': r.symbol, 'pub': r.pub, 'head': h,
                      'text': doc_text(r.link) if time.time() < deadline - 120 else ''})
        time.sleep(0.3)
    done = []
    for i in range(0, len(items), BATCH):
        chunk = items[i:i + BATCH]
        res = gemini(chunk, deadline)
        if not res: log('filings AI: batch %d got no answer; will retry next run' % (i // BATCH)); continue
        for k, it in enumerate(chunk):
            if k in res:
                v, s, line, m = res[k]
                rows.append({'link': it['link'], 'symbol': it['symbol'], 'pub': it['pub'], 'subject': it['head'][:200], 'verdict': v, 'sev': str(s),
                             'line': line, 'model': m, 'at': dt.datetime.now().isoformat(timespec='minutes')}); done.append(rows[-1])
    N = pd.concat([old, pd.DataFrame(rows, dtype=str)], ignore_index=True).drop_duplicates('link', keep='last')
    d = pd.to_datetime(N['pub'], errors='coerce', utc=True)
    N = N[(d >= pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=30)) | d.isna()]
    os.makedirs(OUT, exist_ok=True); N.to_csv(AI_FILE, index=False)
    nb = sum(r['verdict'] == 'bad' for r in done); ng = sum(r['verdict'] == 'good' for r in done)
    log('filings AI: %d checked (%d bad, %d good) in %ds' % (len(done), nb, ng, time.time() - t0))
    alert(c, done, U)

def alert(c, done, U):
    if c is None: return
    H = set(holdings())
    bad = [r for r in done if r['verdict'] == 'bad' and ((r['symbol'] in H and int(r['sev']) >= 2) or int(r['sev']) >= 3)]
    if not bad: return
    bad.sort(key=lambda r: (r['symbol'] not in H, -int(r['sev'])))
    lines = ['🚨 Filings AI: bad news' + (' (your paper holdings first)' if any(r['symbol'] in H for r in bad) else '')]
    for r in bad[:15]:
        lines.append(f"{'🔴' if r['sev'] == '3' else '🟠'} {r['symbol']}{' ★' if r['symbol'] in H else ''}: {r['line']}\n{r['link']}")
    lines.append('Info only. MID 10 rules unchanged. Read the filing before acting.')
    try:
        import outputs; outputs.telegram(c, '\n'.join(lines))
    except Exception as e:
        log('filings AI telegram failed: %s' % e)

if __name__ == '__main__':
    c = core.cfg(); core.setup_logging(c, 'filings_ai'); run(c)
