#!/usr/bin/env python3
"""Live NSE prices server (Dec 2026, PARESH asked: "live market data like the Zerodha app").

Runs all day on a small always-on server (Google Cloud e2-micro, or any Linux box / Mac). During market hours
(weekdays 9:00 to 15:40 IST) it keeps one Upstox market-data websocket open (Upstox Analytics Token: free, read-only,
valid 1 year, no daily login) and:
  * shows a private web page (Mac + phone): key indices, live market breadth, MID 10 holdings vs their weekly
    SuperTrend exit level, and today's top candidates;
  * sends Telegram alerts for important live events (a MID 10 stock at / near its exit level, a 12% one-day fall,
    a big NIFTY or VIX move, breadth crossing the 40% / 25% lines of the MID 10 market rule, the feed going down).

Info only: it never trades and never changes the MID 10 rules. The evening GitHub run still makes every decision
(the weekly SuperTrend exit is judged on Friday's close; the breadth rule on the first trading day of the month).

Inputs, all from this repo (the server runs `git pull` each morning): state/holdings_mid10.json, state/candidates.csv,
state/live_ref.csv (written by run_monthly.py each evening).
Secrets come only from the environment (/etc/nse-live.env on a server, or `fly secrets` on Fly.io): UPSTOX_TOKEN,
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, PAGE_KEY. Optional: PORT (default 8080), GIT_PULL (1 = pull the repo each morning),
GH_TOKEN (read-only GitHub token: fetch the state files through the API instead of git, for Fly.io), PUBLIC_URL.

Only extra package: websocket-client. The Upstox feed is protobuf; the few fields used are decoded by hand below, so
no protobuf package or generated code is needed. Uses about 40-60 MB of memory."""
import os, sys, re, json, gzip, csv, io, time, struct, uuid, hmac, threading, logging, subprocess, datetime as dt
import urllib.request, urllib.parse, urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

import websocket  # pip install websocket-client

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE)
STATE = os.path.join(REPO, 'state'); DATA = os.path.join(HERE, 'data'); os.makedirs(DATA, exist_ok=True)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s', stream=sys.stdout)
log = logging.getLogger('live')

TOKEN = os.environ.get('UPSTOX_TOKEN', '').strip()
TG_TOKEN, TG_CHAT = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip(), os.environ.get('TELEGRAM_CHAT_ID', '').strip()
PAGE_KEY = os.environ.get('PAGE_KEY', '').strip()
PORT = int(os.environ.get('PORT', '8080'))
GIT_PULL = os.environ.get('GIT_PULL', '1') == '1'
GH_TOKEN = os.environ.get('GH_TOKEN', '').strip()
GH_REPO = os.environ.get('GH_REPO', 'pareshnayak2001-bit/nse-engine')

# Alert thresholds (same 12% one-day fall as intraday.py / alerts.py; the rest are info alerts)
CRASH_1D = 0.12          # a MID 10 stock down >= 12% on the day
NEAR_EXIT = 0.02         # within 2% above its exit level
NIFTY_MOVE = 0.02        # NIFTY 50 down >= 2% on the day
VIX_JUMP = 0.15          # India VIX up >= 15% on the day
BREADTH_LINES = (40, 25) # MID 10 market rule lines (% of the 500 most-traded stocks above their 200-day average)
OPEN, CLOSE = dt.time(9, 0), dt.time(15, 40)   # websocket window (market 9:15-15:30)
PULL_AT = dt.time(8, 40)                        # morning git pull + reload

# Indices to show: label -> accepted names (lower case, letters and digits only) as Upstox spells them
INDICES = [('NIFTY 50', ['nifty50']), ('BANK NIFTY', ['niftybank']), ('NIFTY 500', ['nifty500']),
           ('MIDCAP 150', ['niftymidcap150']), ('SMALLCAP 250', ['niftysmlcap250', 'niftysmallcap250']),
           ('INDIA VIX', ['indiavix'])]
DEFAULT_INDEX_KEYS = {'NIFTY 50': 'NSE_INDEX|Nifty 50', 'BANK NIFTY': 'NSE_INDEX|Nifty Bank', 'INDIA VIX': 'NSE_INDEX|India VIX'}
EXTRA = ['GOLDBEES']     # gold ETF used by the MID 10 market rule

def now(): return dt.datetime.now(IST)
def norm(x): return ''.join(ch for ch in str(x).lower() if ch.isalnum())
def market_window(t=None):
    t = t or now(); return t.weekday() < 5 and OPEN <= t.time() <= CLOSE

# ───────────────────────── tiny protobuf reader (Upstox MarketDataFeed v3) ─────────────────────────
def _varint(b, i):
    r = s = 0
    while True:
        x = b[i]; i += 1; r |= (x & 0x7F) << s; s += 7
        if x < 0x80: return r, i

def pb(b):
    """Decode one protobuf message into {field number: [values]}. Wire type 1 is read as a double (every 64-bit fixed
    field in this feed is a double); wire type 2 stays bytes for the caller to decode further."""
    out, i, n = {}, 0, len(b)
    while i < n:
        k, i = _varint(b, i); f, wt = k >> 3, k & 7
        if wt == 0: v, i = _varint(b, i)
        elif wt == 1: v = struct.unpack_from('<d', b, i)[0]; i += 8
        elif wt == 2: ln, i = _varint(b, i); v = bytes(b[i:i + ln]); i += ln
        elif wt == 5: v = struct.unpack_from('<f', b, i)[0]; i += 4
        else: raise ValueError(f'wire type {wt}')
        out.setdefault(f, []).append(v)
    return out

def _one(m, f, d=None): v = m.get(f); return v[-1] if v else d

def parse_ltpc(b):
    m = pb(b); return {'ltp': _one(m, 1), 'ltt': _one(m, 2), 'cp': _one(m, 4)}

def parse_ohlc_day(b):
    """MarketOHLC -> the '1d' bar (open/high/low/close/volume) if present."""
    for raw in pb(b).get(1, []):
        o = pb(raw)
        if (_one(o, 1, b'') or b'').decode() == '1d':
            return {'o': _one(o, 2), 'h': _one(o, 3), 'l': _one(o, 4), 'vol': _one(o, 6)}
    return {}

def parse_feed(b):
    """Feed -> dict with ltp / cp (/ day o,h,l,vol in full mode)."""
    m = pb(b); out = {}
    if 1 in m: out.update(parse_ltpc(m[1][-1]))
    if 2 in m:                                   # FullFeed: 1 = marketFF, 2 = indexFF
        ff = pb(m[2][-1])
        if 1 in ff:
            mf = pb(ff[1][-1])
            if 1 in mf: out.update(parse_ltpc(mf[1][-1]))
            if 4 in mf: out.update(parse_ohlc_day(mf[4][-1]))
            if 6 in mf: out['vol'] = mf[6][-1]
        if 2 in ff:
            xf = pb(ff[2][-1])
            if 1 in xf: out.update(parse_ltpc(xf[1][-1]))
            if 2 in xf: out.update({k: v for k, v in parse_ohlc_day(xf[2][-1]).items() if k != 'vol'})
    if 3 in m:
        fl = pb(m[3][-1])
        if 1 in fl: out.update(parse_ltpc(fl[1][-1]))
    return {k: v for k, v in out.items() if v is not None}

SEG_STATUS = ['PRE_OPEN_START', 'PRE_OPEN_END', 'NORMAL_OPEN', 'NORMAL_CLOSE', 'CLOSING_START', 'CLOSING_END']

def parse_response(b):
    """FeedResponse -> (feeds {key: {...}}, segment status {segment: text} or None)."""
    m = pb(b); feeds, status = {}, None
    for entry in m.get(2, []):
        e = pb(entry); k = (_one(e, 1, b'') or b'').decode()
        if k and 2 in e: feeds[k] = parse_feed(e[2][-1])
    if 4 in m:
        status = {}
        for entry in pb(m[4][-1]).get(1, []):
            e = pb(entry); seg = (_one(e, 1, b'') or b'').decode(); v = _one(e, 2, 0)
            status[seg] = SEG_STATUS[v] if 0 <= v < len(SEG_STATUS) else str(v)
    return feeds, status

# ───────────────────────── Telegram ─────────────────────────
def telegram(text):
    if not (TG_TOKEN and TG_CHAT): log.info('telegram off; message was: %s', text); return False
    try:
        data = urllib.parse.urlencode({'chat_id': TG_CHAT, 'text': text, 'disable_web_page_preview': 'true'}).encode()
        urllib.request.urlopen(f'https://api.telegram.org/bot{TG_TOKEN}/sendMessage', data=data, timeout=20).read(); return True
    except Exception as e:
        log.warning('telegram failed: %s', e); return False

# ───────────────────────── reference data (repo files + Upstox instrument list) ─────────────────────────
STATE_FILES = ('holdings_mid10.json', 'candidates.csv', 'live_ref.csv')
def git_pull():
    """Get the latest state files: with GH_TOKEN (a read-only GitHub token, used on Fly.io) through the GitHub API,
    otherwise `git pull` of this clone (Google Cloud / Mac)."""
    if GH_TOKEN:
        os.makedirs(STATE, exist_ok=True)
        for f in STATE_FILES:
            try:
                req = urllib.request.Request(f'https://api.github.com/repos/{GH_REPO}/contents/state/{f}',
                                             headers={'Authorization': f'Bearer {GH_TOKEN}', 'Accept': 'application/vnd.github.raw+json',
                                                      'User-Agent': 'nse-live'})
                body = urllib.request.urlopen(req, timeout=60).read()
                open(os.path.join(STATE, f), 'wb').write(body)
            except Exception as e: log.warning('GitHub fetch %s failed: %s', f, e)
        log.info('state files fetched from GitHub'); return
    if not GIT_PULL: return
    try:
        r = subprocess.run(['git', '-C', REPO, 'pull', '--ff-only', '-q'], capture_output=True, text=True, timeout=120)
        log.info('git pull: %s', (r.stdout + r.stderr).strip() or 'ok')
    except Exception as e: log.warning('git pull failed: %s', e)

def load_instruments():
    """{trading symbol: instrument key} for NSE stocks + {normalised index name: key}. Cached for the day."""
    cache = os.path.join(DATA, 'instruments.json'); today = str(now().date())
    if os.path.exists(cache):
        j = json.load(open(cache))
        if j.get('date') == today: return j['eq'], j['idx']
    eq, idx = {}, {}
    def get(url):
        return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read()
    # NSE-only list (JSON, ~2 MB zipped, ~89k rows incl. bonds/F&O). Read object by object with a regex instead of
    # json.loads on the whole file, so memory stays low (fits a 256 MB server).
    try:
        txt = gzip.decompress(get('https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz')).decode('utf-8', 'replace')
        for mt in re.finditer(r'\{[^{}]*"segment"\s*:\s*"NSE_(?:EQ|INDEX)"[^{}]*\}', txt):
            r = json.loads(mt.group(0)); seg, key = r.get('segment'), r.get('instrument_key', '')
            if seg == 'NSE_EQ' and r.get('instrument_type') in ('EQ', 'BE', 'BZ', 'SM', 'ST'):
                eq.setdefault(r.get('trading_symbol'), key)
            elif seg == 'NSE_INDEX':
                for nm in (r.get('trading_symbol'), r.get('name'), key.split('|', 1)[-1]): idx[norm(nm)] = key
        del txt
    except Exception as e:
        log.warning('Upstox instrument list failed: %s', e)
    if eq: json.dump({'date': today, 'eq': eq, 'idx': idx}, open(cache, 'w'))
    elif os.path.exists(cache):
        j = json.load(open(cache)); eq, idx = j['eq'], j['idx']; log.warning('using an older instrument list')
    log.info('instruments: %d NSE stocks, %d index names', len(eq), len(idx))
    return eq, idx

def read_json(p, d=None):
    try: return json.load(open(p))
    except Exception: return d

def read_csv(p):
    try: return list(csv.DictReader(open(p)))
    except Exception: return []

class Ref:
    """Everything the live page needs that changes at most once a day."""
    def __init__(self):
        self.loaded = None; self.holdings = {}; self.exit = {}; self.units = {}; self.cands = []; self.refs = {}
        self.sym_key = {}; self.idx_keys = {}; self.full_keys = []; self.ltpc_keys = []; self.ref_date = ''; self.cash = 0.0
        self.gold_units = 0.0; self.exposure = 1.0

    def load(self):
        st = read_json(os.path.join(STATE, 'holdings_mid10.json'), {}) or {}
        self.units = {k: float(v) for k, v in (st.get('units') or {}).items()}
        self.exit = {k: float(v) for k, v in (st.get('exit_level') or {}).items()}
        self.cash = float(st.get('cash') or 0); self.gold_units = float(st.get('gold_units') or 0)
        self.exposure = float(st.get('exposure') or 1)
        self.cands = [r['symbol'] for r in read_csv(os.path.join(STATE, 'candidates.csv'))][:25]
        rows = read_csv(os.path.join(STATE, 'live_ref.csv'))
        def f(x):
            try: return float(x)
            except Exception: return None
        self.refs = {r['symbol']: {'close': f(r['close']), 's199': f(r['s199']), 's49': f(r['s49']), 's19': f(r['s19']),
                                   'hi20': f(r['hi20']), 'top500': r.get('top500') == '1'} for r in rows}
        self.ref_date = rows[0]['date'] if rows else ''
        eq, idx = load_instruments()
        want = list(self.units) + self.cands + EXTRA + sorted(self.refs)
        self.sym_key = {}
        for s in want:
            if s in eq and s not in self.sym_key: self.sym_key[s] = eq[s]
        missing = [s for s in list(self.units) + self.cands if s not in eq]
        if missing: log.warning('no Upstox key for: %s', ', '.join(missing))
        self.idx_keys = {}
        for label, names in INDICES:
            k = next((idx[n] for n in names if n in idx), None) or DEFAULT_INDEX_KEYS.get(label)
            if k: self.idx_keys[label] = k
        full = set(self.idx_keys.values()) | {self.sym_key[s] for s in list(self.units) + EXTRA if s in self.sym_key}
        allk = set(self.sym_key.values()) | set(self.idx_keys.values())
        # Upstox limits per account: LTPC up to 2,000 keys and Full up to 1,500 when modes are mixed
        self.full_keys = sorted(full)[:100]; self.ltpc_keys = sorted(allk - set(self.full_keys))[:1800]
        self.loaded = now()
        log.info('ref loaded (%s): %d holdings, %d candidates, %d breadth stocks, %d indices, %d full + %d ltpc keys',
                 self.ref_date, len(self.units), len(self.cands), sum(r['top500'] for r in self.refs.values()),
                 len(self.idx_keys), len(self.full_keys), len(self.ltpc_keys))

REF = Ref()
PRICES = {}            # instrument key -> {'ltp','cp','o','h','l','vol','t'}
LOCK = threading.Lock()
FEED = {'connected': False, 'last_tick': None, 'segment': {}, 'error': '', 'down_since': None, 'started': now()}

# ───────────────────────── Upstox websocket ─────────────────────────
def authorized_url():
    req = urllib.request.Request('https://api.upstox.com/v3/feed/market-data-feed/authorize',
                                 headers={'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/json'})
    j = json.loads(urllib.request.urlopen(req, timeout=30).read())
    d = j.get('data') or {}
    return d.get('authorized_redirect_uri') or d.get('authorizedRedirectUri')

def sub_msg(keys, mode):
    return json.dumps({'guid': uuid.uuid4().hex[:20], 'method': 'sub', 'data': {'mode': mode, 'instrumentKeys': keys}}).encode()

def on_open(ws):
    FEED.update(connected=True, error='', down_since=None); log.info('websocket open; subscribing')
    for mode, keys in (('full', REF.full_keys), ('ltpc', REF.ltpc_keys)):
        for i in range(0, len(keys), 100):
            ws.send(sub_msg(keys[i:i + 100], mode), opcode=websocket.ABNF.OPCODE_BINARY)

def on_message(ws, msg):
    if isinstance(msg, str): log.info('text message: %s', msg[:200]); return
    try: feeds, status = parse_response(msg)
    except Exception as e: log.warning('decode failed: %s', e); return
    t = time.time()
    with LOCK:
        for k, v in feeds.items():
            p = PRICES.setdefault(k, {}); p.update(v); p['t'] = t
        if status: FEED['segment'] = status
    if feeds: FEED['last_tick'] = t

def on_error(ws, err): FEED['error'] = str(err)[:200]; log.warning('websocket error: %s', err)
def on_close(ws, code, reason): FEED['connected'] = False; log.info('websocket closed %s %s', code, reason)

WS = {'app': None}

CAF = {'p': None}
def keep_awake():
    """On a Mac, stop it from idle-sleeping until 15:40 on market days (macOS 'caffeinate'; a closed lid on battery still sleeps)."""
    if sys.platform != 'darwin' or (CAF['p'] and CAF['p'].poll() is None): return
    t = now(); secs = int((dt.datetime.combine(t.date(), CLOSE, IST) - t).total_seconds())
    if secs > 60:
        try: CAF['p'] = subprocess.Popen(['caffeinate', '-i', '-s', '-t', str(secs)]); log.info('Mac kept awake for %d min', secs // 60)
        except Exception as e: log.warning('caffeinate failed: %s', e)

def feed_loop():
    backoff = 5
    while True:
        if market_window(): keep_awake()
        if not market_window():
            if WS['app']: WS['app'].close(); WS['app'] = None
            FEED.update(connected=False, down_since=None); time.sleep(20); continue
        if not TOKEN:
            FEED['error'] = 'UPSTOX_TOKEN is not set in /etc/nse-live.env'; mark_down(); time.sleep(60); continue
        try:
            url = authorized_url()
            if not url: raise RuntimeError('no websocket URL from Upstox')
            app = websocket.WebSocketApp(url, on_open=on_open, on_message=on_message, on_error=on_error, on_close=on_close)
            WS['app'] = app; t0 = time.time()
            app.run_forever(ping_interval=20, ping_timeout=10)
            if time.time() - t0 > 120: backoff = 5
        except urllib.error.HTTPError as e:
            body = ''
            try: body = e.read().decode()[:200]
            except Exception: pass
            FEED['error'] = f'Upstox said HTTP {e.code} {body}'; log.warning(FEED['error'])
            if e.code in (401, 403): FEED['error'] += ' - the token may be wrong or expired (make a new Analytics Token)'
        except Exception as e:
            FEED['error'] = str(e)[:200]; log.warning('feed: %s', e)
        FEED['connected'] = False; WS['app'] = None; mark_down()
        time.sleep(backoff); backoff = min(backoff * 2, 120)

def mark_down():
    if market_window() and not FEED['down_since']: FEED['down_since'] = time.time()

# ───────────────────────── snapshot for the page ─────────────────────────
def px(key):
    p = PRICES.get(key) or {}; return p.get('ltp'), p.get('cp')

def chg(l, c): return round(100 * (l / c - 1), 2) if l and c else None

def snapshot():
    with LOCK:
        idx = []
        for label, _ in INDICES:
            k = REF.idx_keys.get(label); l, c = px(k) if k else (None, None)
            idx.append({'name': label, 'ltp': l, 'chg': chg(l, c)})
        # live breadth over the 500 most-traded stocks (same set as the MID 10 market rule)
        n = a200 = a50 = a20 = adv = dec = up4 = dn4 = hi20 = live = 0
        for s, r in REF.refs.items():
            if not r['top500']: continue
            k = REF.sym_key.get(s); l, c = px(k) if k else (None, None)
            if l: live += 1
            l = l or r['close']; c = c or r['close']
            if not l: continue
            n += 1
            if r['s199'] and l > r['s199'] / 199: a200 += 1
            if r['s49'] and l > r['s49'] / 49: a50 += 1
            if r['s19'] and l > r['s19'] / 19: a20 += 1
            if c:
                d = l / c - 1; adv += d > 0; dec += d < 0; up4 += d >= 0.04; dn4 += d <= -0.04
            if r['hi20'] and l > r['hi20']: hi20 += 1
        pct = lambda x: round(100 * x / n, 1) if n else None
        br = {'n': n, 'live': live, 'above200': pct(a200), 'above50': pct(a50), 'above20': pct(a20), 'adv': adv, 'dec': dec,
              'up4': up4, 'dn4': dn4, 'hi20': hi20}
        hold, value, prev_value = [], REF.cash, REF.cash
        for s, u in sorted(REF.units.items()):
            k = REF.sym_key.get(s); p = PRICES.get(k) or {}; l, c = p.get('ltp'), p.get('cp')
            ref_close = (REF.refs.get(s) or {}).get('close'); c = c or ref_close; lv = l or c
            lvl = REF.exit.get(s)
            gap = round(100 * (lv / lvl - 1), 2) if lv and lvl else None
            if lv: value += u * lv
            if c: prev_value += u * c
            hold.append({'sym': s, 'ltp': l, 'chg': chg(l, c), 'exit': lvl, 'gap': gap, 'h': p.get('h'), 'l': p.get('l'),
                         'vol': p.get('vol'), 'value': round(u * lv) if lv else None})
        gk = REF.sym_key.get('GOLDBEES'); gl, gc = px(gk) if gk else (None, None)
        if REF.gold_units and (gl or gc): value += REF.gold_units * (gl or gc); prev_value += REF.gold_units * (gc or gl)
        hold.sort(key=lambda h: (h['gap'] is None, h['gap'] if h['gap'] is not None else 0))
        cands = []
        for i, s in enumerate(REF.cands[:20], 1):
            k = REF.sym_key.get(s); l, c = px(k) if k else (None, None); r = REF.refs.get(s) or {}
            lv = l or r.get('close')
            cands.append({'rank': i, 'sym': s, 'held': s in REF.units, 'ltp': l, 'chg': chg(l, c or r.get('close')),
                          'a50': (lv > r['s49'] / 49) if lv and r.get('s49') else None,
                          'hi20': (lv > r['hi20']) if lv and r.get('hi20') else None})
        lt = FEED['last_tick']
    return {'time': now().strftime('%a %d %b %Y, %H:%M:%S'), 'market_window': market_window(),
            'connected': FEED['connected'], 'segment': FEED['segment'].get('NSE_EQ', ''), 'error': FEED['error'],
            'last_tick': dt.datetime.fromtimestamp(lt, IST).strftime('%H:%M:%S') if lt else None,
            'ref_date': REF.ref_date, 'indices': idx, 'breadth': br, 'gold': {'ltp': gl, 'chg': chg(gl, gc)},
            'mid10': {'rows': hold, 'value': round(value), 'day_chg': chg(value, prev_value), 'exposure': REF.exposure},
            'cands': cands}

# ───────────────────────── alerts ─────────────────────────
SENT_P = os.path.join(DATA, 'alerts_sent.json')
def alert_loop():
    sent = read_json(SENT_P, {}) or {}
    while True:
        time.sleep(30)
        try:
            t = now(); today = str(t.date())
            sent = {k: v for k, v in sent.items() if v >= str((t - dt.timedelta(days=7)).date())}
            out = []
            def once(key, text):
                if key not in sent: sent[key] = today; out.append(text)
            if FEED['down_since'] and market_window() and t.time() >= dt.time(9, 20) and time.time() - FEED['down_since'] > 600:
                once(f'down|{today}', f"⚠️ Live feed is down for 10+ minutes: {FEED['error'] or 'no connection'}. "
                     "Live page and alerts are paused; the evening run is not affected.")
            if not (market_window(t) and FEED['connected'] and FEED['last_tick'] and dt.time(9, 16) <= t.time() <= dt.time(15, 30)):
                continue
            S = snapshot(); friday_close = t.weekday() == 4 and t.time() >= dt.time(14, 45)
            for h in S['mid10']['rows']:
                s, l, lvl = h['sym'], h['ltp'], h['exit']
                if not l: continue
                if lvl and l <= lvl:
                    if not friday_close: once(f'below|{s}|{today}', f"🛑 {s} ₹{l:,.2f} is BELOW its weekly SuperTrend exit level ₹{lvl:,.2f} (live). "
                         "Not a sell by itself: MID 10 sells only if the week closes with SuperTrend turned down (Friday's close).")
                    if friday_close:
                        once(f'friday|{s}|{today}', f"⏰ Friday, {t:%H:%M}: {s} is at ₹{l:,.2f}, below its exit level ₹{lvl:,.2f}. "
                             "If it closes below it today, the weekly SuperTrend likely turns down and the rule sells it at today's close. "
                             "Tonight's run will confirm.")
                elif lvl and l <= lvl * (1 + NEAR_EXIT):
                    once(f'near|{s}|{today}', f"🟠 {s} ₹{l:,.2f} is within {100 * (l / lvl - 1):.1f}% of its exit level ₹{lvl:,.2f} (live).")
                if h['chg'] is not None and h['chg'] <= -100 * CRASH_1D:
                    once(f'crash|{s}|{today}', f"🚨 {s} is down {h['chg']:.1f}% today (₹{l:,.2f}, live). Check the news. "
                         "Sell only for serious news; a plain dip waits for the Friday rule.")
            for i in S['indices']:
                if i['name'] == 'NIFTY 50' and i['chg'] is not None and i['chg'] <= -100 * NIFTY_MOVE:
                    once(f'nifty|{today}', f"📉 NIFTY 50 is down {i['chg']:.1f}% today ({i['ltp']:,.0f}, live).")
                if i['name'] == 'INDIA VIX' and i['chg'] is not None and i['chg'] >= 100 * VIX_JUMP:
                    once(f'vix|{today}', f"⚡ India VIX is up {i['chg']:.1f}% today ({i['ltp']:.2f}, live): fear is rising.")
            b = S['breadth']
            if b['above200'] is not None and b['live'] >= 0.8 * b['n'] and t.time() >= dt.time(10, 0):
                for line in BREADTH_LINES:
                    if b['above200'] < line:
                        once(f'br{line}|{today}', f"🌡 Live breadth: {b['above200']:.0f}% of the 500 most-traded stocks are above their "
                             f"200-day average (under {line}%). Info only: MID 10's market rule is applied on the month's first trading day.")
            for m in out: telegram(m)
            if out: json.dump(sent, open(SENT_P, 'w'))
        except Exception as e:
            log.exception('alert loop: %s', e)

# ───────────────────────── morning refresh ─────────────────────────
def refresh_loop():
    last = None
    while True:
        time.sleep(30)
        t = now()
        if t.weekday() < 5 and t.time() >= PULL_AT and last != t.date():
            last = t.date()
            try:
                git_pull(); old = (REF.full_keys, REF.ltpc_keys); REF.load()
                with LOCK: PRICES.clear()
                if (REF.full_keys, REF.ltpc_keys) != old and WS['app']: WS['app'].close()   # reconnect with the new list
            except Exception as e: log.exception('refresh failed: %s', e)

# ───────────────────────── web page ─────────────────────────
PAGE = os.path.join(HERE, 'page.html')
ICONS = {'icon-192.png', 'icon-512.png', 'icon-maskable-512.png', 'apple-touch-icon.png'}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _authed(self, q):
        k = (q.get('k') or [''])[0]
        if not k:
            for part in (self.headers.get('Cookie') or '').split(';'):
                if part.strip().startswith('k='): k = part.strip()[2:]
        return bool(PAGE_KEY) and hmac.compare_digest(k.encode(), PAGE_KEY.encode()), k
    def _send(self, code, body, ctype, extra=()):
        gz = 'gzip' in (self.headers.get('Accept-Encoding') or '') and len(body) > 500
        if gz: body = gzip.compress(body)
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Cache-Control', 'no-store')
        if gz: self.send_header('Content-Encoding', 'gzip')
        for k, v in extra: self.send_header(k, v)
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query); ok, k = self._authed(q)
        # app files hold no data and must load without the key (installing as an app on iPhone / Android / Mac)
        if u.path == '/sw.js':
            return self._send(200, open(os.path.join(HERE, 'sw.js'), 'rb').read(), 'application/javascript')
        if u.path.startswith('/icons/') and os.path.basename(u.path) in ICONS:
            return self._send(200, open(os.path.join(HERE, 'icons', os.path.basename(u.path)), 'rb').read(), 'image/png',
                              [('Cache-Control', 'max-age=604800')])
        if not ok: return self._send(404, b'not found', 'text/plain')
        if u.path == '/manifest.webmanifest':   # start_url carries the key: an installed iPhone app keeps no Safari cookies
            m = {'name': 'Live market', 'short_name': 'Live market', 'start_url': f'/?k={k}', 'scope': '/', 'display': 'standalone',
                 'background_color': '#0f1216', 'theme_color': '#0f1216',
                 'icons': [{'src': '/icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png'},
                           {'src': '/icons/icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
                           {'src': '/icons/icon-maskable-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}]}
            return self._send(200, json.dumps(m).encode(), 'application/manifest+json')
        if u.path == '/api':
            return self._send(200, json.dumps(snapshot()).encode(), 'application/json')
        if u.path in ('/', '/index.html'):
            return self._send(200, open(PAGE, 'rb').read().replace(b'__K__', urllib.parse.quote(k).encode()), 'text/html; charset=utf-8',
                              [('Set-Cookie', f'k={k}; Max-Age=31536000; Path=/; HttpOnly; SameSite=Strict')])
        return self._send(404, b'not found', 'text/plain')

def public_ip():
    try:
        req = urllib.request.Request('http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0/access-configs/0/external-ip',
                                     headers={'Metadata-Flavor': 'Google'})
        return urllib.request.urlopen(req, timeout=3).read().decode().strip()
    except Exception: pass
    try: return urllib.request.urlopen('https://api.ipify.org', timeout=10).read().decode().strip()
    except Exception: return None

def main():
    if not PAGE_KEY: log.error('PAGE_KEY is not set: the web page stays locked')
    git_pull(); REF.load()
    for fn in (feed_loop, alert_loop, refresh_loop): threading.Thread(target=fn, daemon=True).start()
    base = os.environ.get('PUBLIC_URL') or (f"https://{os.environ['FLY_APP_NAME']}.fly.dev" if os.environ.get('FLY_APP_NAME') else None)
    if not base: ip = public_ip(); base = f"http://{ip}" + ('' if PORT == 80 else f':{PORT}')
    if '--quiet' not in sys.argv:
        telegram(f"✅ Live market server started ({len(REF.units)} MID 10 stocks, {len(REF.ltpc_keys) + len(REF.full_keys)} live prices "
                 f"from 9:00 to 15:40 IST on weekdays).\nYour private page: {base}/?k={PAGE_KEY}\n"
                 "Open it once on your Mac and phone and bookmark it. Don't share this link.")
    log.info('web page on port %d', PORT)
    ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()

if __name__ == '__main__':
    main()
