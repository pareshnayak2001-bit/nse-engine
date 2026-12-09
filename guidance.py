#!/usr/bin/env python3
"""🎙 Management guidance from the latest earnings-call transcript, for the top strong stocks (info only; MID 10 unchanged).

Stocks (up to GUIDANCE_STOCKS, default 150), in this order:
  1. MID 10 holdings (both halves), then GROWTH 10 / GROWTH 20 paper holdings
  1b. state/growth_list.csv rows with good_biz = 1 (all-NSE fast growers; bullish first, then by RS)
  2. Top 150 momentum stocks (state/watch150.csv, mid + small caps) that pass a "strong business" test in state/fund_app.csv:
     fast grower (EPS +30% vs a year ago and 3-year sales growth 20%+) or Strong + bullish (fundamentals and technicals both 65+)
  3. then the rest of the Top 150 by momentum rank, until the list is full

Transcript: the newest of
  - an NSE filing of the transcript seen by collector.py (collect/announcements, PDF on nsearchives.nseindia.com), or
  - the stock's NSE announcements over the last ~6 months (www.nseindia.com API, the same session alerts.py uses), or
  - the latest "Transcript" link in the Concalls box of the public Screener page (often a BSE PDF, fetched with a BSE
    Referer; a stock whose transcript cannot be read is skipped and retried next run).
  If a quarter has no transcript, its investor presentation (PPT) is used instead and the row says so.

Gemini (free tier, GEMINI_API_KEY) writes, from the transcript only: tone (positive / mixed / cautious), a one-line outlook,
the guidance numbers management gave (revenue / margin / capex / order book), one thing to watch,
and the industry numbers it is judged on (kpis: order book, capacity use, AUM, ARPU ...; read by the app's 🔍 Analyse peer table).
Older rows without kpis are read once more, GUIDANCE_REFILL (10) a run, without a Telegram message.
A stock is redone only when a newer transcript appears, so after the first fill each run needs only a few calls.
Output: state/guidance.csv (read by the live app: the stock's detail page shows a small 🎙 card)."""
import os, re, io, json, glob, time, html as H, datetime as dt, urllib.request
import pandas as pd
import core

OUT = core.paper_path('guidance.csv')
N_STOCKS = int(os.environ.get('GUIDANCE_STOCKS', '150'))
MAX_CALLS = int(os.environ.get('GUIDANCE_CALLS', '25'))
COLS = ['symbol', 'call', 'kind', 'tone', 'outlook', 'numbers', 'watch', 'kpis', 'source', 'via', 'model', 'at']
REFILL = int(os.environ.get('GUIDANCE_REFILL', '10'))   # per run: older summaries redone once to add the industry numbers (kpis)

def log(*a): core.log.info(' '.join(str(x) for x in a))

# ───────────── which stocks ─────────────
def holdings(pattern='holdings_mid10*.json'):
    out = []
    for p in sorted(glob.glob(os.path.join(core.HERE, 'state', pattern))):
        try:
            s = json.load(open(p)); out += list(s.get('units', {})) + list((s.get('pending') or {}).get('target', []))
        except Exception: pass
    return [x for x in dict.fromkeys(out) if x and x != 'GOLDBEES']

def stock_list():
    W = pd.read_csv(core.paper_path('watch150.csv')) if os.path.exists(core.paper_path('watch150.csv')) else pd.DataFrame(columns=['symbol'])
    F = pd.read_csv(core.paper_path('fund_app.csv')).set_index('symbol') if os.path.exists(core.paper_path('fund_app.csv')) else pd.DataFrame()
    strong = set()
    if len(F):
        g = lambda k: pd.to_numeric(F.get(k), errors='coerce')
        strong = set(F.index[((g('eps_g') >= 30) & (g('sg3') >= 20)) | ((g('fund') >= 65) & (g('tech') >= 65))])
    out = holdings() + holdings('holdings_growth*.json')
    gp = core.paper_path('growth_list.csv')       # all-NSE fast growers (growth_list.py); good businesses, bullish first, then RS
    if os.path.exists(gp):
        try:
            G = pd.read_csv(gp)
            G = G[pd.to_numeric(G['good_biz'], errors='coerce') == 1].assign(
                _b=lambda d: -pd.to_numeric(d.get('bullish', 0), errors='coerce').fillna(0),
                _r=lambda d: -pd.to_numeric(d.get('rs', 0), errors='coerce').fillna(0)).sort_values(['_b', '_r'])
            out += list(G['symbol'].astype(str)); strong |= set(G['symbol'].astype(str))
        except Exception as e:
            log('growth_list.csv unreadable:', e)
    out += [s for s in W['symbol'] if s in strong]
    out += list(W['symbol'])
    return list(dict.fromkeys(out))[:N_STOCKS], strong

# ───────────── where is the latest transcript ─────────────
MON = {m: i for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}

def screener_concall(c, sym):
    """Newest concall in the Screener page's Concalls box: (month 'Nov 2026', transcript url, ppt url) or None."""
    page = core._screener_page(c, sym, max_age_days=10)
    i = page.find('documents concalls')
    if i < 0: return None
    block = page[i:page.find('</ul>', i)]
    for li in re.findall(r'<li[^>]*>([\s\S]*?)</li>', block):
        m = re.search(r'>\s*([A-Z][a-z]{2} \d{4})\s*<', li)
        if not m: continue
        links = re.findall(r'<a[^>]*href="([^"]+)"[^>]*>\s*([^<]+?)\s*</a>', li)
        tr = next((H.unescape(u) for u, t in links if t.lower().startswith('transcript')), '')
        ppt = next((H.unescape(u) for u, t in links if t.lower() == 'ppt'), '')
        if tr or ppt: return m.group(1), tr, ppt
    return None

def nse_transcripts():
    """{symbol: (date, pdf link)} newest transcript PDFs filed on NSE in the last few weeks (collector.py's announcement files)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(core.HERE, 'collect', 'announcements', '*.csv')))[-5:]:
        try: A = pd.read_csv(f, dtype=str).fillna('')
        except Exception: continue
        A = A[A['category'].str.contains('transcript') & A['link'].str.lower().str.endswith('.pdf') & (A['symbol'] != '')]
        for s, p, l in zip(A['symbol'], A['pub'], A['link']):
            d = pd.to_datetime(p, errors='coerce')
            if pd.notna(d) and (s not in out or d > out[s][0]): out[s] = (d, l)
    return out

_nse = None
def nse_api_transcript(sym, days=200):
    """Newest transcript PDF in the stock's NSE announcements (www.nseindia.com API, works from GitHub): (date, link) or None."""
    global _nse
    if _nse is None:
        try:
            from alerts import NSE
            _nse = NSE()
        except Exception as e:
            log('NSE session failed:', e); _nse = False
    if not _nse: return None
    F = lambda d: d.strftime('%d-%m-%Y'); today = dt.date.today()
    j = _nse.get('corporate-announcements', index='equities', symbol=sym, from_date=F(today - dt.timedelta(days=days)), to_date=F(today))
    best = None
    for r in (j if isinstance(j, list) else (j or {}).get('data', []) if isinstance(j, dict) else []):
        txt = f"{r.get('desc', '')} {r.get('attchmntText', '')}"
        link = str(r.get('attchmntFile') or '')
        if not re.search(r'transcript', txt, re.I) or not link.lower().endswith('.pdf'): continue
        if re.search(r'audio|recording|intimation of (schedule|meet)', txt, re.I) and not re.search(r'transcript of', txt, re.I): continue
        d = pd.to_datetime(r.get('an_dt') or r.get('sort_date') or r.get('dt'), errors='coerce', dayfirst=True)
        if pd.notna(d) and (best is None or d > best[0]): best = (d, link)
    return best

def month_of(label):
    try: mo, y = label.split(); return dt.date(int(y), MON[mo.lower()[:3]], 1)
    except Exception: return None

# ───────────── text + Gemini ─────────────
def pdf_text(url, n=70000):
    try:
        hdr = {**core.UA, 'Referer': 'https://www.bseindia.com/'} if 'bseindia.com' in url else core.UA
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=40).read()
    except Exception as e:
        log(f'pdf fetch failed ({type(e).__name__} {str(e)[:80]}): {url}'); return ''
    if not raw or raw[:4] != b'%PDF': return ''
    try:
        from pypdf import PdfReader
        t = ''
        for pg in PdfReader(io.BytesIO(raw)).pages[:60]:
            t += (pg.extract_text() or '') + '\n'
            if len(t) > n: break
        return re.sub(r'[ \t]+', ' ', t)[:n]
    except Exception:
        return ''

PROMPT = ("You read an Indian listed company's latest earnings-call {what} for a retail investor. Using ONLY what management "
          "said in it (never outside knowledge), return JSON:\n"
          "{{\"call\": \"quarter the call covers, e.g. Q2 FY27\", \"tone\": \"positive|mixed|cautious\", "
          "\"outlook\": \"one plain sentence, max 28 words: what management expects next (demand, growth, margins)\", "
          "\"numbers\": \"guidance numbers management gave, max 4 short items joined by ' · ' (e.g. FY27 revenue growth 18-20% · "
          "EBITDA margin ~22% · capex Rs 400 Cr · order book Rs 3,200 Cr); empty string if they gave none\", "
          "\"watch\": \"one risk or open question management raised, max 14 words\", "
          "\"kpis\": \"the 2-4 operating numbers THIS industry is judged on, as stated in the {what}, each as 'name value (as of)', joined by ' · ' "
          "(e.g. capital goods/rail: Order book Rs 25,600 Cr (Sep-26) · Order inflow Rs 2,100 Cr (Q2) · Capacity use 80%; lenders: AUM · NIM · GNPA; "
          "telecom: ARPU; retail: same-store sales growth; FMCG: volume growth; pharma: US sales share); empty string if none were given\"}}\n"
          "tone: positive = raised or confident guidance; cautious = cut guidance, weak demand or big headwinds; else mixed.\n")

def _models(key):
    try:
        from news_email import gemini_models
        return gemini_models(key)
    except Exception:
        return ['gemini-flash-latest', 'gemini-flash-lite-latest']

def gemini(key, models, sym, url, text, kind):
    what = 'call transcript' if kind == 'transcript' else 'investor presentation'
    prompt = PROMPT.format(what=what) + f'\nCompany: {sym} (NSE)\n\n{what.upper()}:\n' + text
    body = {'contents': [{'parts': [{'text': prompt}]}],
            'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1, 'maxOutputTokens': 2048}}
    data = json.dumps(body).encode()
    for m in models:
        try:
            r = urllib.request.urlopen(urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',
                                       data=data, headers={'Content-Type': 'application/json', 'x-goog-api-key': key}), timeout=120)
            cand = json.loads(r.read())['candidates'][0]
            t = ''.join(p.get('text', '') for p in cand['content']['parts'])
            j = json.loads(re.search(r'\{[\s\S]*\}', t).group(0))
            clean = lambda k, n: re.sub(r'\s+', ' ', str(j.get(k, '') or '')).strip()[:n]
            tone = clean('tone', 10).lower(); tone = tone if tone in ('positive', 'mixed', 'cautious') else 'mixed'
            return {'call': clean('call', 20), 'tone': tone, 'outlook': clean('outlook', 260), 'numbers': clean('numbers', 260),
                    'watch': clean('watch', 140), 'kpis': clean('kpis', 260), 'model': m}
        except Exception as e:
            log(f'{sym}: Gemini via {m} failed: {type(e).__name__} {str(e)[:120]}')
            time.sleep(5)
    return None

# ───────────── main ─────────────
def run(c):
    t0 = time.time(); budget = int(os.environ.get('GUIDANCE_BUDGET_S', '1500'))
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: log('guidance: no GEMINI_API_KEY, skipped'); return
    syms, strong = stock_list()
    old = pd.read_csv(OUT, dtype=str).fillna('') if os.path.exists(OUT) else pd.DataFrame(columns=COLS)
    old = old.reindex(columns=COLS, fill_value='')
    nokpi = set(old.loc[old['kpis'] == '', 'symbol'])
    have = dict(zip(old['symbol'], old['source']))
    NSE = nse_transcripts(); models = _models(key)
    todo, refill = [], set()
    for s in syms:
        if time.time() - t0 > budget * 0.4: break
        try: sc = screener_concall(c, s)
        except Exception as e: sc = None; log(f'{s}: screener failed {e}')
        src = None
        if sc and sc[1]: src = (month_of(sc[0]), sc[1], 'transcript', sc[0])
        n = NSE.get(s) or nse_api_transcript(s)
        if n and (src is None or src[0] is None or n[0].date() >= src[0] - dt.timedelta(days=31)):
            src = (n[0].date(), n[1], 'transcript', n[0].strftime('%b %Y'))   # the NSE copy opens from GitHub; prefer it
        if src is None and sc and sc[2]: src = (month_of(sc[0]), sc[2], 'presentation', sc[0])
        if src is None: continue
        if src[0] and src[0] < dt.date.today() - dt.timedelta(days=270): continue   # no call in 9 months: nothing current to say
        if have.get(s) == src[1]:
            if s in nokpi and len(refill) < REFILL: refill.add(s); todo.append((s, src))   # same call, read once more for the industry numbers
            continue
        todo.append((s, src))
    log(f'guidance: {len(syms)} stocks ({len(strong & set(syms))} strong businesses), {len(todo)} with a new transcript, up to {MAX_CALLS} calls this run')
    rows, calls = [], 0
    for s, (d, url, kind, label) in todo:
        if calls >= MAX_CALLS or time.time() - t0 > budget: break
        text = pdf_text(url)
        if len(text) < 1500: log(f'{s}: transcript not readable, skipped'); continue
        r = gemini(key, models, s, url, text, kind); calls += 1
        if r:
            if not r['call']: r['call'] = label
            rows.append({'symbol': s, 'kind': kind, 'source': url, 'via': 'nse' if 'nseindia' in url else 'bse' if 'bseindia' in url else 'web',
                         'at': dt.datetime.now().isoformat(timespec='minutes'), **r})
            log(f"{s}: {r['tone']} · {r['outlook'][:90]}")
        time.sleep(7)    # free tier: stay well under the per-minute limit
    N = pd.concat([old[~old['symbol'].isin([r['symbol'] for r in rows])], pd.DataFrame(rows, columns=COLS)], ignore_index=True)[COLS]
    N.sort_values('symbol').to_csv(OUT, index=False)
    log(f'guidance: {len(rows)} new summaries ({calls} Gemini calls) in {time.time() - t0:.0f}s; {len(N)} stocks on file')
    news = [r for r in rows if r['symbol'] not in refill]   # a refill is not new guidance: no Telegram for it
    if news:    # news bot only (never the portfolio bot): one message with the new summaries
        H = set(holdings() + holdings('holdings_growth*.json')); news.sort(key=lambda r: r['symbol'] not in H)
        icon = {'positive': '🟢', 'mixed': '🟡', 'cautious': '🔴'}
        L = [f'🎙 New earnings-call guidance ({len(news)} stocks)']
        for r in news[:25]:
            L.append(f"{icon.get(str(r.get('tone', '')).lower(), '⚪')} {r['symbol']}{' ★' if r['symbol'] in H else ''} ({r.get('call', '')}): {str(r.get('outlook', ''))[:220]}")
        L.append('★ = in your portfolios. Info only. Full notes in the app (🎙).')
        try:
            import outputs; outputs.telegram(c, '\n'.join(L), bot='news', fallback=False)
        except Exception as e:
            log(f'guidance telegram failed: {e}')

if __name__ == '__main__':
    c = core.cfg(); core.setup_logging(c, 'guidance'); run(c)
