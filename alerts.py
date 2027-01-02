#!/usr/bin/env python3
"""Evening alerts for the real-money stocks (holdings, or the pending buy list before the first fill), listed in the daily email and
the app. Telegram gets ONE evening message (evening_message) with only the serious ones in it (telegram_worthy):
  (not on Telegram: deals, insider and big-holder filings, far-off results dates)
  🛑 near the exit level (weekly SuperTrend for MID 10; within 5%, then within 2%)
  📅 results date announced, and a reminder the evening before the board meeting
  💰 bulk / block deal in the stock (NSE bulk.csv / block.csv, also kept by collector.py)
  🟢 promoter / big investor BUYING and ⚠ promoter SELLING (NSE SAST Reg 29 disclosures)
  ⚠ promoter warning: promoter holding down >= 0.5 pts in the latest quarterly shareholding, or a pledge / encumbrance filing
  ℹ insider-trading disclosure filed (Reg 7(2); NSE gives no free buy/sell detail, so the filing link is sent)
  🚨 MID-WEEK EMERGENCY (29 Nov 2026, PARESH asked): a holding fell >= 12% in one day or >= 20% in 3 days, or filed a red-flag
     announcement (fraud, forensic audit, SEBI/ED/CBI action, auditor resigns, default, insolvency, trading suspension, rating cut).
     Not an automatic sell (the weekly SuperTrend exit tested better than daily stops): read the news, sell yourself only if it is serious.
Also writes state/stock_checks.csv (one row per stock) for the email's check table.
ALERTS_DRY_RUN=true: compute and write the files, but send nothing and remember nothing (used by the email preview)."""
import os, io, re, json, time, glob, datetime as dt
import pandas as pd, numpy as np
import core, outputs

MAIN = 'mid10'; NEAR = (0.05, 0.02); KEEP_LOG_DAYS = 120
CRASH_1D, CRASH_3D = 0.12, 0.20
RED_FLAG = re.compile(r'fraud|forensic|SEBI.{0,40}(order|show.?cause|investigat)|show.?cause|search.{0,10}seizure|\braid|Enforcement Directorate|\bCBI\b|'
                      r'resignation of (the )?(statutory )?auditor|auditor.{0,30}resign|\bdefault|insolvency|\bNCLT\b|CIRP|suspension of trading|'
                      r'qualified (audit )?opinion|downgrad', re.I)
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36',
      'Accept': 'application/json, text/plain, */*', 'Accept-Language': 'en-US,en;q=0.9',
      'Referer': 'https://www.nseindia.com/companies-listing/corporate-filings-insider-trading'}
DRY = os.environ.get('ALERTS_DRY_RUN') == 'true'

class NSE:
    """www.nseindia.com JSON API. The home page answers 403 to scripts, a filings page gives the cookies the API needs."""
    def __init__(self):
        import requests
        self.s = requests.Session(); self.s.headers.update(UA); self.ok = False
        try: self.ok = self.s.get('https://www.nseindia.com/companies-listing/corporate-filings-insider-trading', timeout=25).status_code == 200
        except Exception as e: core.log.warning('nse session failed: %s', e)
    def get(self, path, **q):
        if not self.ok: return None
        for a in range(3):
            try:
                r = self.s.get('https://www.nseindia.com/api/' + path, params=q, timeout=40); time.sleep(1)
                if r.status_code == 200 and r.text.strip()[:1] in '[{': return r.json()
            except Exception as e: core.log.info('nse %s retry (%s)', path, e)
            time.sleep(3 * (a + 1))
        core.log.warning('nse %s: no data', path); return None

F = lambda d: d.strftime('%d-%m-%Y')
def pdate(s, fmt=None):
    try: return pd.to_datetime(str(s).strip()[:11], format=fmt or '%d-%b-%Y').date()
    except Exception:
        try: return pd.to_datetime(str(s).strip()[:11], dayfirst=True).date()
        except Exception: return None

HALVES = ('mid10', 'mid10b')   # 4 Dec 2026: MID 10 runs as two halves (day 1 and day 11); alerts cover both
# 6 Dec 2026 (PARESH: real money in GROWTH 10 and GROWTH 20 too): alerts cover every real-money portfolio
GROUPS = [('MID 10', HALVES), ('GROWTH 10', ('growth10',))]   # GROWTH 20 back to paper (6 Dec, 50/50 split)

def watched(c, ids=HALVES):
    PP = {p['id']: p for p in c.get('portfolios', [])}; P = PP.get(ids[0], {})
    st = {'units': {}, 'peak': {}, 'exit_level': {}, 'bought': {}, 'cash': 0.0, 'gold_units': 0.0, 'gold_px': None, 'logs': [], 'list_note': None}; tgt = []
    for pid in ids:
        if pid not in PP: continue
        hp = core.paper_path(core.paper_file(PP[pid], 'holdings.json'))
        h = json.load(open(hp)) if os.path.exists(hp) else {}
        if not h: continue
        for s, u in (h.get('units') or {}).items(): st['units'][s] = st['units'].get(s, 0.0) + float(u)
        for k in ('peak', 'exit_level', 'bought'): st[k].update(h.get(k) or {})
        ln, was = h.get('list_note') or {}, st['list_note'] or {}      # both halves can make a list on the same evening
        if ln.get('date', '') >= was.get('date', '') and ln: st['list_note'] = dict(ln, trades=' | '.join(x for x in (was.get('trades') if ln['date'] == was.get('date') else '', ln['trades']) if x))
        st['cash'] += float(h.get('cash') or 0) if h.get('start') else 0.0
        st['gold_units'] += float(h.get('gold_units') or 0); st['gold_px'] = h.get('gold_px') or st['gold_px']
        if h.get('start'): st['logs'].append(os.path.join(core.HERE, core.paper_file(PP[pid], 'paper_log.csv')))
        tgt += [s for s in (h.get('pending') or {}).get('target', []) if s not in tgt]
    syms = sorted(st['units']) or tgt
    return P, st, syms

def results_dates(nse, syms, today):
    """Next board meeting per stock that mentions results (NSE board-meeting list, per-stock history and the event calendar)."""
    rows = []
    for j in [nse.get('corporate-board-meetings', index='equities'), nse.get('event-calendar')]:
        for r in (j or []):
            s = (r.get('bm_symbol') or r.get('symbol') or '').strip()
            if s in syms: rows.append((s, pdate(r.get('bm_date') or r.get('date')), f"{r.get('bm_purpose') or r.get('purpose') or ''} {r.get('bm_desc') or ''}"))
    for s in syms:
        for r in (nse.get('corporate-board-meetings', index='equities', symbol=s) or [])[:6]:
            rows.append((s, pdate(r.get('bm_date')), f"{r.get('bm_purpose', '')} {r.get('bm_desc', '')}"))
    out = {}
    for s, d, txt in rows:
        if not d or d < today or d > today + dt.timedelta(days=120): continue
        if not re.search(r'result|financial statement|quarter ended|half year', txt, re.I): continue
        if s not in out or d < out[s][0]: out[s] = (d, re.sub(r'\s+', ' ', txt).strip()[:140])
    return out

def sast(nse, syms, today, days=90):
    j = nse.get('corporate-sast-reg29', index='equities', from_date=F(today - dt.timedelta(days=days)), to_date=F(today))
    rows = []
    for r in ((j or {}).get('data') or []):
        s = (r.get('symbol') or '').strip()
        if s not in syms: continue
        if re.search(r'inter.?se|gift|transmission|family|off.?market transfer', str(r.get('acquisitionMode')), re.I): continue   # moves inside the promoter family
        sale = (r.get('acqSaleType') or '').lower().startswith('sale')
        pct = r.get('totSaleShare') if sale else r.get('totAcqShare')
        rows.append({'symbol': s, 'date': pdate(r.get('timestamp') or r.get('sysTime')), 'who': (r.get('acquirerName') or '')[:60],
                     'promoter': (r.get('promoterType') or '').upper() == 'Y', 'sale': sale, 'pct': pct, 'after': r.get('totAftShare'),
                     'mode': r.get('acquisitionMode') or '', 'app': r.get('application_no'), 'key': f"sast|{r.get('application_no')}|{r.get('acquirerName')}"})
    X = pd.DataFrame(rows)
    # one disclosure is often repeated once per promoter-group member with the same group total: count it once
    return X.drop_duplicates(['symbol', 'date', 'sale', 'pct', 'promoter']) if len(X) else X

def promoter_holding(nse, syms):
    out = {}
    for s in syms:
        j = nse.get('corporate-share-holdings-master', index='equities', symbol=s) or []
        q = []
        for r in j:
            try: q.append((pd.to_datetime(r['date'], format='%d-%b-%Y'), float(r['pr_and_prgrp']), r.get('broadcastDate') or '', r.get('xbrl') or ''))
            except Exception: pass
        q = sorted(set(q))[::-1]
        if q: out[s] = {'qtr': q[0][0].strftime('%b %Y'), 'now': q[0][1], 'prev': q[1][1] if len(q) > 1 else None, 'filed': pdate(q[0][2]),
                         'files': (q[1][3], q[0][3]) if len(q) > 1 else None}
    return out

def share_counts(url):
    """(promoters' own shares, all shares) from one NSE shareholding filing (XBRL)."""
    raw = core.http_get('https://nsearchives.nseindia.com/corporate/xbrl/' + url.split('/')[-1], tries=2)
    t = (raw or b'').decode('utf8', 'replace')
    f = lambda c: float(re.search(r'<[\w-]+:NumberOfShares contextRef="%s_?(?:Context)?I"[^>]*>([\d.]+)<' % c, t)[1])
    return f('ShareholdingOfPromoterAndPromoterGroup'), f('ShareholdingPattern')

def drop_cause(h):
    """Why promoter % fell between two filings, in words, or '' when it can't be told. A label only (2 Jan 2027, PARESH): the skip
    rule stays as tested, new-share cases included (backtest/dilution)."""
    try:
        (p0, t0), (p1, t1) = [share_counts(u) for u in h['files']]; p, t = p1 / p0, t1 / t0
        if not 0.7 < t < 1.45 or p > 1.005: return ''      # split, bonus or big merger: the counts can't be compared directly
        if p >= 0.995: return f'new shares issued (+{100 * (t - 1):.1f}%), promoters sold none' if t > 1.005 else ''
        return f"promoters' own shares down {100 * (1 - p):.1f}%" + (f', new shares also issued (+{100 * (t - 1):.1f}%)' if t > 1.005 else '')
    except Exception as e: core.log.info('share counts: %s', e); return ''

def promoter_flags(syms, holding_drop=1.0, net_sold=1.0, today=None, missing=None):
    """{symbol: reason} for stocks whose promoter holding fell >= holding_drop pts in the latest quarterly shareholding,
    or whose promoters net SOLD >= net_sold % of the company in the last 90 days (SAST; family transfers left out)."""
    today = today or dt.date.today(); nse = NSE(); out = {}
    if not nse.ok: raise RuntimeError('NSE session failed')
    X = sast(nse, set(syms), today)
    PH = promoter_holding(nse, syms)
    if missing is not None: missing += [s for s in syms if s not in PH]   # 17 Dec 2026: report stocks NSE gave no shareholding for
    for s, h in PH.items():
        if h['prev'] is not None and h['now'] - h['prev'] <= -holding_drop:
            why = drop_cause(h); out[s] = f"promoter holding {h['prev']:.1f}% → {h['now']:.1f}% ({h['qtr']})" + (f': {why}' if why else '')
    if len(X):
        P_ = X[X['promoter']].copy(); P_['v'] = pd.to_numeric(P_['pct'], errors='coerce') * np.where(P_['sale'], -1, 1)
        for s, v in P_.groupby('symbol')['v'].sum().items():
            if v <= -net_sold: out[s] = (out[s] + '; ' if s in out else '') + f'promoters net sold {-v:.2f}% in 90 days'
    return out

def announcements(syms, since):
    files = sorted(glob.glob(os.path.join(core.HERE, 'collect', 'announcements', '*.csv')))[-4:]
    if not files: return pd.DataFrame()
    a = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)
    a = a[a['symbol'].isin(syms)].copy()
    a['d'] = a['pub'].map(lambda x: pdate(x, '%d-%b-%Y'))
    return a[a['d'].notna() & (a['d'] >= since)]

def deals(syms, since):
    rows = []
    for f in sorted(glob.glob(os.path.join(core.HERE, 'collect', 'deals', '*.csv')))[-2:]:
        rows.append(pd.read_csv(f, dtype=str))
    for kind in ['bulk', 'block']:   # today's file too, in case the collector has not run since the close
        try:
            raw = core.http_get(f'https://nsearchives.nseindia.com/content/equities/{kind}.csv', tries=2)
            if raw:
                d = pd.read_csv(io.BytesIO(raw), dtype=str); d.columns = [x.strip() for x in d.columns]; d['kind'] = kind
                d['key'] = d.drop(columns=['kind']).astype(str).agg('|'.join, axis=1) + '|' + kind; rows.append(d)
        except Exception as e: core.log.info('%s deals fetch: %s', kind, e)
    if not rows: return pd.DataFrame()
    D = pd.concat(rows, ignore_index=True).drop_duplicates('key')
    D = D[D['Symbol'].str.strip().isin(syms)].copy()
    D['d'] = D['Date'].map(lambda x: pdate(x.title(), '%d-%b-%Y'))
    return D[D['d'].notna() & (D['d'] >= since)]

def book_block(P, st, syms, px, p1, dist, name):
    """One real-money book inside the evening message: value, then one line per stock, the nearest to its exit first."""
    units = st.get('units', {})
    if not units and not st.get('gold_units'): return [f'{name}: not bought yet. Buy list: ' + ', '.join(syms)]
    cost = {}
    for lp in st.get('logs') or []:
        if os.path.exists(lp):
            g = pd.read_csv(lp); g = g[g['action'].astype(str).str.upper() == 'BUY']
            cost.update({r.symbol: core.adj_price(r.symbol, r.exec_date, r.exec_price) for r in g.itertuples()})
    gold = float(st.get('gold_units', 0) or 0) * float(st.get('gold_px') or 0); val = float(st.get('cash', 0)) + gold; rows = []
    f = lambda x: '-' if pd.isna(x) else f'{100 * x:+.1f}%'
    for s in sorted(units, key=lambda x: dist.get(x, (9, 0))[0]):
        cl, y = px.get(s), p1.get(s); val += units[s] * (cl if pd.notna(cl) else 0); b = cost.get(s)
        ex = dist.get(s, (np.nan, None))[0]
        where = '' if pd.isna(ex) else f', {-100 * ex:.0f}% BELOW exit level ⚠' if ex < 0 else f', {100 * ex:.0f}% above exit' + (' ⚠' if ex <= NEAR[0] else '')
        rows.append(f"{s}: {f(cl / y - 1 if pd.notna(cl) and pd.notna(y) and y else np.nan)} today, {f(cl / b - 1 if b and pd.notna(cl) else np.nan)} since buy{where}")
    return [f"{name}: paper value ₹{val:,.0f} (start ₹{10 * max(1, len(st.get('logs') or []))} lakh)" + (f', ₹{gold:,.0f} of it gold' if gold else '')] + rows

def market_line():
    try:
        m = json.load(open(core.paper_path('market_signal.json'))); br = float(m['numbers']['above_200dma_%'])
        rule = 'all gold' if br < 25 else '50% stocks / 50% gold' if br < 40 else 'fully in stocks'
        near = ' (close to the 40% switch)' if 40 <= br < 45 else ' (close to the 25% switch)' if 25 <= br < 30 else ''
        import escape_plan
        if escape_plan.load().get('crash'): rule, near = 'but the 7% crash rule is on: all gold', ''
        return f"Market {m.get('signal', '')}: {br:.0f}% of stocks above 200-day avg → {rule}{near}"
    except Exception as e: core.log.warning('evening message: market signal unavailable: %s', e); return None

def exits_tonight(G, t):
    """{book: [stocks its exit rule sold at the close of day t]} from the paper logs."""
    out = {}
    for name, _, st, _ in G:
        for lp in st.get('logs') or []:
            try: g = pd.read_csv(lp, dtype=str); x = g[(g['exec_date'] == str(t)) & g['action'].fillna('').str.contains('EXIT-SELL|STOP-SELL')]['symbol']
            except Exception: continue
            for s in x:
                if s not in out.setdefault(name, []): out[name].append(s)
    return {n: x for n, x in out.items() if x}

def telegram_worthy(new):
    """What goes to Telegram from tonight's alerts: crashes and red-flag filings, promoter moves, results on the next trading day.
    Bulk / block deals, other big holders, insider filings and far-off results dates stay in the email and the app (the NEWS bot has the deals)."""
    return [x for _, k, x in new if k == 'emergency'], [x for _, k, x in new if k in ('promoter', 'results-eve')]

def evening_message(G, A, t, dist, new):
    """📋 the one portfolio message of the evening (1 Jan 2027, PARESH: too many messages): verdict, alerts, MID 10, GROWTH 10, market."""
    Cf = A.ffill(limit=5); px, p1 = Cf.iloc[-1], Cf.iloc[-2]; urgent, other = telegram_worthy(new)
    nearx = [s for s, (d, _) in dist.items() if d <= NEAR[0]]; notes = {n: s.get('list_note') for n, _, s, _ in G}
    tonight = [n for n, x in notes.items() if x and x.get('date') == str(t)]; trades = [n for n in tonight if notes[n].get('trades')]
    L = [f'📋 Evening summary, {t:%a %d %b}']; out = exits_tonight(G, t)
    for n, x in out.items(): L.append(f"🔴 {n}: exit rule sold {', '.join(x)}. Sell yours on the next trading day if you still hold it.")
    if urgent: L.append('👉 EMERGENCY below: read the news and decide on selling that stock.')
    for n in trades: L.append(f"🛒 {n}, next trading day: {notes[n]['trades']}")
    if tonight and len(trades) < len(tonight): L.append(f"{' and '.join(n for n in tonight if n not in trades)}: list checked tonight, nothing to trade.")
    if nearx and t.weekday() != 4: L.append(f"👉 Watch {', '.join(nearx)}. An exit is decided only on Friday's close.")
    elif not urgent and not trades and not out: L.append('👉 No action today.')
    if urgent or other: L += [''] + urgent + other
    for name, P, st, syms in G: L += [''] + book_block(P, st, syms, px, p1, {k: v for k, v in dist.items() if k in syms}, name)
    m = market_line()
    return '\n'.join(L + (['', m] if m else []))

def main():
    c = core.cfg(); core.setup_logging(c, 'alerts')
    PP = {p['id'] for p in c.get('portfolios', [])}
    G = [(name, *watched(c, ids)) for name, ids in GROUPS if ids[0] in PP]
    G = [g for g in G if g[3]]
    if not G: core.log.info('alerts: no stocks yet'); return
    P = G[0][1]; owners = {}
    st = {'units': {}, 'peak': {}, 'exit_level': {}, 'bought': {}}
    for name, _, s_, sy in G:
        for x in sy: owners.setdefault(x, []).append(name)
        for k in st: st[k].update(s_.get(k) or {})
    syms = sorted(owners)
    tag = (lambda x: f" [{' + '.join(owners.get(x, []))}]") if len(G) > 1 else (lambda x: '')
    sp = core.paper_path('alerts_state.json'); S = json.load(open(sp)) if os.path.exists(sp) else {}
    sent = S.setdefault('sent', {}); zone = S.setdefault('stop_zone', {})
    today = dt.date.today(); new = []      # (symbol, kind, text)
    def alert(key, sym, kind, text):
        if key in sent: return
        new.append((sym, kind, text)); sent[key] = str(today)
    held = bool(st.get('units'))
    # 🛑 near the trailing stop
    A, TV = core.build_panel(c); px = A.ffill(limit=5).iloc[-1]; t = A.index[-1].date()
    ts = float(P.get('trailing_stop') or 0); dist = {}
    for s in st.get('units', {}):
        cl, pk = px.get(s), (st.get('peak') or {}).get(s)
        lvl = pk * (1 - ts) if (ts and pk) else (st.get('exit_level') or {}).get(s)
        if not lvl or pd.isna(cl): continue
        d = cl / lvl - 1; dist[s] = (d, lvl)
        z = 2 if d <= NEAR[1] else 1 if d <= NEAR[0] else 0
        if z > zone.get(s, 0):
            new.append((s, 'stop', f"🛑 {s} is {100*d:.1f}% above its exit level (₹{lvl:,.2f}; close ₹{cl:,.2f}). " + ("It is sold if a close ends at or below the stop." if ts else "It is sold if the weekly SuperTrend turns down at Friday's close.")))
        zone[s] = z if (z or d > NEAR[0] + 0.02) else zone.get(s, 0)
    # 🚨 mid-week emergency: one-day / three-day crash in a holding
    Cf = A.ffill(limit=5)
    for s in st.get('units', {}):
        if s not in Cf.columns or len(Cf) < 5: continue
        c0, c1, c3 = Cf[s].iloc[-1], Cf[s].iloc[-2], Cf[s].iloc[-4]
        r1, r3 = c0 / c1 - 1, c0 / c3 - 1
        if r1 <= -CRASH_1D or r3 <= -CRASH_3D:
            alert(f'crash|{s}|{t}', s, 'emergency', f"🚨 {s} CRASHED {100*r1:+.1f}% today ({100*r3:+.1f}% in 3 days), close ₹{c0:,.2f}. Check the news now. "
                  "Sell yourself only for serious news (fraud, regulator, auditor quits, default); otherwise the Friday SuperTrend rule decides.")
    nse = NSE()
    # 📅 results dates
    rd = {}
    try: rd = results_dates(nse, set(syms), today)
    except Exception as e: core.log.warning('results dates failed: %s', e)
    nxt = (pd.Timestamp(today) + pd.offsets.BDay(1)).date()
    for s, (d, txt) in rd.items():
        gx = ' GROWTH 10 sells at the close if it falls 5% or more after results.' if any(o.startswith('GROWTH') for o in owners.get(s, [])) else ''
        alert(f'res|{s}|{d}', s, 'results-date', f"📅 {s}: board meeting for results on {d:%a %d %b}. Expect a big move that day; the weekly SuperTrend exit still decides.{gx}")
        if d <= nxt: alert(f'res-eve|{s}|{d}', s, 'results-eve', f"📅 {s} results {'TODAY' if d == today else 'on ' + format(d, '%a %d %b')}.{gx}")
    # 💰 bulk / block deals (last 3 days, so a late file is not missed)
    D = pd.DataFrame()
    try: D = deals(set(syms), today - dt.timedelta(days=30))
    except Exception as e: core.log.warning('deals failed: %s', e)
    for _, r in D[D['d'] >= today - dt.timedelta(days=3)].iterrows() if len(D) else []:
        try: val = float(r['Quantity Traded']) * float(r['Trade Price / Wght. Avg. Price']) / 1e7
        except Exception: val = np.nan
        alert('deal|' + r['key'], r['Symbol'].strip(), 'deal', f"💰 {r['Symbol'].strip()}: {r['kind']} deal {r['d']:%d %b}, {r['Client Name'].strip()[:50]} {r['Buy/Sell'].strip()} "
              f"{int(float(r['Quantity Traded'])):,} sh @ ₹{r['Trade Price / Wght. Avg. Price']} (₹{val:,.1f} Cr)")
    # 🟢 / ⚠ SAST: promoter and big-holder buying or selling
    X = pd.DataFrame()
    try: X = sast(nse, set(syms), today)
    except Exception as e: core.log.warning('sast failed: %s', e)
    for _, r in X.iterrows() if len(X) else []:
        if r['date'] and r['date'] < today - dt.timedelta(days=7): continue
        if re.search(r'inter.?se|gift|transmission|family', str(r['mode']), re.I): continue   # moves inside the promoter family
        who = 'promoter' if r['promoter'] else 'large holder'
        icon = ('⚠' if r['promoter'] else '🔸') if r['sale'] else '🟢'
        alert(r['key'], r['symbol'], 'promoter' if r['promoter'] else 'holder',
              f"{icon} {r['symbol']}: {who} {r['who']} {'SOLD' if r['sale'] else 'BOUGHT'} {r['pct'] or '?'}% ({r['mode']}), now holds {r['after'] or '?'}%.")
    # ⚠ promoter holding change, pledge filings, ℹ insider disclosures
    PH = {}
    try: PH = promoter_holding(nse, syms)
    except Exception as e: core.log.warning('shareholding failed: %s', e)
    for s, h in PH.items():
        if h['prev'] is not None and h['now'] - h['prev'] <= -0.5:
            alert(f"shp|{s}|{h['qtr']}", s, 'promoter', f"⚠ {s}: promoter holding down {h['prev']:.2f}% → {h['now']:.2f}% ({h['qtr']} shareholding; {drop_cause(h) or 'promoter selling or new shares issued, check which'}).")
    N = pd.DataFrame()
    try: N = announcements(set(syms), today - dt.timedelta(days=90))
    except Exception as e: core.log.warning('announcements failed: %s', e)
    pledge = N[N['subject'].str.contains(r'pledge|encumbrance|Regulation 31', case=False, na=False) | N['category'].str.contains('pledge', na=False)] if len(N) else N
    insider = N[N['subject'].str.contains(r'Regulation 7\s*\(2\)|Reg\.? ?7\(2\)|Insider Trading\)? Regulations.*disclos', case=False, na=False)
                & ~N['subject'].str.contains('Trading Window', case=False, na=False)] if len(N) else N
    flags = N[N['subject'].str.contains(RED_FLAG, na=False)] if len(N) else N
    for _, r in flags.iterrows() if len(flags) else []:
        if r['d'] >= today - dt.timedelta(days=3):
            alert('rf|' + r['link'], r['symbol'], 'emergency', f"🚨 {r['symbol']}: RED-FLAG filing {r['d']:%d %b}: {str(r['subject'])[:160]} {r['link']} "
                  "Read it; if it is real fraud / regulator action / auditor resignation / default, selling now is common sense.")
    for _, r in pledge.iterrows() if len(pledge) else []:
        if r['d'] >= today - dt.timedelta(days=7): alert('pl|' + r['link'], r['symbol'], 'promoter', f"⚠ {r['symbol']}: pledge / encumbrance filing {r['d']:%d %b}. {r['link']}")
    for _, r in insider.iterrows() if len(insider) else []:
        if r['d'] >= today - dt.timedelta(days=7): alert('it|' + r['link'], r['symbol'], 'insider', f"ℹ {r['symbol']}: insider trade disclosure filed {r['d']:%d %b} (open to see buy/sell). {r['link']}")
    # one row per stock for the email
    rows = []
    for s in syms:
        x = X[X['symbol'] == s] if len(X) else X
        # net % of the company bought (+) or sold (-), so transfers inside the promoter group cancel out
        num = lambda v: pd.to_numeric(v, errors='coerce')
        net = lambda m: round(float((num(x.loc[m, 'pct']) * np.where(x.loc[m, 'sale'], -1, 1)).sum()), 2) if len(x) and m.any() else 0.0
        pb, ps = (net(x['promoter']), int(x.loc[x['promoter'], 'app'].nunique())) if len(x) else (0.0, 0)
        ob, osl = (net(~x['promoter']), int(x.loc[~x['promoter'], 'app'].nunique())) if len(x) else (0.0, 0)
        dd = D[D['Symbol'].str.strip() == s] if len(D) else D
        buys = dd['Buy/Sell'].str.upper().str.startswith('B').sum() if len(dd) else 0
        h = PH.get(s, {}); r_ = rd.get(s)
        rows.append({'symbol': s, 'next_results': str(r_[0]) if r_ else '', 'promoter_%': h.get('now'), 'promoter_prev_%': h.get('prev'), 'shp_qtr': h.get('qtr', ''),
                     'promoter_net_90d_%': pb, 'promoter_filings_90d': ps, 'holder_net_90d_%': ob, 'holder_filings_90d': osl,
                     'pledge_filings_90d': len(pledge[pledge['symbol'] == s]) if len(pledge) else 0, 'insider_filings_90d': len(insider[insider['symbol'] == s]) if len(insider) else 0,
                     'deals_30d_buy': int(buys), 'deals_30d_sell': int(len(dd) - buys), 'stop_dist_%': round(100 * dist[s][0], 1) if s in dist else None})
    pd.DataFrame(rows).to_csv(core.paper_path('stock_checks.csv'), index=False)
    # log + Telegram
    lp = core.paper_path('alerts_log.csv')
    L = pd.read_csv(lp, dtype=str) if os.path.exists(lp) else pd.DataFrame(columns=['date', 'symbol', 'kind', 'text'])
    if new:
        L = pd.concat([L, pd.DataFrame([{'date': str(t), 'symbol': s, 'kind': k, 'text': x} for s, k, x in new])], ignore_index=True)
    L = L[pd.to_datetime(L['date']) >= pd.Timestamp(today - dt.timedelta(days=KEEP_LOG_DAYS))]
    L.to_csv(lp, index=False)
    core.log.info('alerts: %d new for %s (%s)', len(new), ', '.join(syms), 'holdings' if held else 'pending buy list')
    new = [(s_, k, x + tag(s_)) for s_, k, x in new]
    for _, _, x in new: core.log.info('  %s', x)
    if DRY: return
    first = S.get('daily_sent') != str(t); urgent, other = telegram_worthy(new); msg = None
    if first: msg = evening_message(G, A, t, dist, new)
    elif urgent or other: msg = f'🔔 New since the evening summary of {t:%d %b}\n' + '\n'.join(urgent + other)      # a later run the same evening found something serious
    if msg:
        try:
            outputs.telegram(c, msg)
            if first: S['daily_sent'] = str(t)
        except Exception as e: core.log.error('telegram failed: %s', e)
    S['sent'] = {k: v for k, v in sent.items() if v >= str(today - dt.timedelta(days=200))}
    json.dump(S, open(sp, 'w'), indent=1)

if __name__ == '__main__':
    main()
