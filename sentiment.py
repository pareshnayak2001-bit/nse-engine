"""Market mood panel for the news briefs. Every number is fetched and scored by code (Gemini only gets the result to mention it).
Sources (official, free, no login):
  * GIFT Nifty: NSE's own market-status feed (nseindia.com/api/marketStatus -> 'giftnifty').
  * Advance / decline: nseindia.com/api/allIndices (NIFTY 500 advances vs declines, plus India VIX).
  * Put/call ratio, max pain, biggest call / put open interest: NSE F&O bhavcopy (nsearchives, one zip per trading day).
  * FII / client index-futures positioning: NSE participant-wise open interest (already fetched by fii_dii.py).
  * Breadth (% of top stocks above their 50 / 200-day average, new highs / lows): state/market_signal.json from the engine.
  * FII / DII streak: state/fii_dii_cash.csv (NSE provisional cash figures, logged daily from 27 Nov 2026).
  * Bulk / block deals: collect/deals/YYYY-MM.csv (NSE, collected daily).
  * FII limit red flags: NSDL 'Red Flag List' page, used only when it parses cleanly."""
import os, io, re, csv, json, zipfile, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'state')
H = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36',
     'Accept': '*/*', 'Referer': 'https://www.nseindia.com/'}
NOTES = []   # sources that failed today (shown in the footer of the panel)

def _get(u, t=30):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=t).read()
    except Exception: return None

def _f(x):
    try: return float(str(x).replace(',', ''))
    except Exception: return None

# ───────────── data ─────────────
def gift():
    try:
        j = json.loads(_get('https://www.nseindia.com/api/marketStatus'))
        g = j['giftnifty']; nifty = next((m for m in j['marketState'] if m.get('index') == 'NIFTY 50'), {})
        return {'last': _f(g['LASTPRICE']), 'pct': _f(g['PERCHANGE']), 'at': g.get('TIMESTMP', ''), 'nifty': _f(nifty.get('last'))}
    except Exception: NOTES.append('GIFT Nifty'); return None

def indices():
    try:
        d = {x['index']: x for x in json.loads(_get('https://www.nseindia.com/api/allIndices'))['data']}
        n5 = d['NIFTY 500']
        return {'adv': int(n5['advances']), 'dec': int(n5['declines']), 'vix': _f(d['INDIA VIX']['last']), 'vix_pct': _f(d['INDIA VIX']['percentChange'])}
    except Exception: NOTES.append('advance/decline'); return None

def _fo_day(d):
    b = _get(f'https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip', 60)
    if not b or b[:2] != b'PK': return None
    z = zipfile.ZipFile(io.BytesIO(b)); out = {}
    for r in csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode('utf-8', 'ignore'))):
        if r['FinInstrmTp'] != 'IDO' or r['TckrSymb'] not in ('NIFTY', 'BANKNIFTY'): continue
        out.setdefault(r['TckrSymb'], []).append((r['XpryDt'], _f(r['StrkPric']), r['OptnTp'], _f(r['OpnIntrst']) or 0, _f(r['UndrlygPric'])))
    return out or None

def options(today):
    """PCR (all expiries) for NIFTY + BANKNIFTY, today vs previous day; for NIFTY's nearest expiry: max pain, call wall, put wall."""
    days, d = [], today
    for _ in range(10):
        if len(days) == 2: break
        if d.weekday() < 5:
            x = _fo_day(d)
            if x: days.append((d, x))
        d -= dt.timedelta(days=1)
    if not days: NOTES.append('put/call ratio'); return None
    def pcr(rows):
        ce = sum(r[3] for r in rows if r[2] == 'CE'); pe = sum(r[3] for r in rows if r[2] == 'PE')
        return pe / ce if ce else None
    out = {'date': days[0][0]}
    for sym in ('NIFTY', 'BANKNIFTY'):
        rows = days[0][1].get(sym, [])
        out[sym] = pcr(rows); out[sym + '_prev'] = pcr(days[1][1].get(sym, [])) if len(days) > 1 else None
    rows = days[0][1].get('NIFTY', [])
    if rows:
        exp = min(r[0] for r in rows if r[0] > days[0][0].isoformat())   # next expiry (today's has expired by the close)
        near = [r for r in rows if r[0] == exp]
        ce = {}; pe = {}
        for _, k, t, oi, _u in near: (ce if t == 'CE' else pe)[k] = (ce if t == 'CE' else pe).get(k, 0) + oi
        ks = sorted(set(ce) | set(pe))
        pain = lambda P: sum(ce.get(k, 0) * max(0, P - k) + pe.get(k, 0) * max(0, k - P) for k in ks)
        spot = near[0][4] or 0
        near_k = lambda d: {k: v for k, v in d.items() if abs(k / spot - 1) <= .05} or d if spot else d   # walls within 5% of spot
        cw, pw = near_k(ce), near_k(pe)
        out.update(expiry=dt.date.fromisoformat(exp), max_pain=min(ks, key=pain), call_wall=max(cw, key=cw.get), put_wall=max(pw, key=pw.get),
                   spot=near[0][4], pcr_near=(sum(pe.values()) / sum(ce.values())) if sum(ce.values()) else None)
    return out

def positions():
    """FII + client index futures long % from NSE participant OI (reuses fii_dii's download when it already ran)."""
    try:
        import fii_dii
        F = fii_dii.LAST_FNO if getattr(fii_dii, 'LAST_FNO', None) else fii_dii.fno(2)
        if not F: raise ValueError
        def lp(o, who='FII'):
            L, S = o.get('Future Index Long'), o.get('Future Index Short')
            return 100 * L / (L + S) if L and S else None
        r = {'date': F[0]['date'], 'fii': lp(F[0]['oi']), 'fii_prev': lp(F[1]['oi']) if len(F) > 1 else None}
        return r
    except Exception: NOTES.append('FII futures positions'); return None

def breadth():
    try:
        s = json.load(open(os.path.join(STATE, 'market_signal.json'))); n = s['numbers']
        return {'date': s.get('date'), 'a50': n.get('above_50dma_%'), 'a200': n.get('above_200dma_%'), 'nh': n.get('new_highs'), 'nl': n.get('new_lows'),
                'signal': s.get('signal', '')}
    except Exception: NOTES.append('breadth'); return None

def streak():
    try:
        rows = list(csv.DictReader(open(os.path.join(STATE, 'fii_dii_cash.csv'))))
        rows = [(r['date'], _f(r['fii_net']), _f(r['dii_net'])) for r in rows][-20:]
        def run(i):
            v = [r[i] for r in rows if r[i] is not None]
            if not v: return 0, 0
            sign, n = v[-1] > 0, 0
            for x in reversed(v):
                if (x > 0) != sign: break
                n += 1
            return (n if sign else -n), sum(v[-5:])
        f, d = run(1), run(2)
        return {'fii_run': f[0], 'fii_5d': f[1], 'dii_run': d[0], 'dii_5d': d[1], 'days': len(rows)}
    except Exception: NOTES.append('FII/DII streak'); return None

def deals(U, today, n=8):
    """Latest day's bulk/block deals: any in your stocks, then the biggest (>= Rs 50 Cr)."""
    rows = []
    for m in {today.strftime('%Y-%m'), (today.replace(day=1) - dt.timedelta(days=1)).strftime('%Y-%m')}:
        p = os.path.join(HERE, 'collect', 'deals', m + '.csv')
        if os.path.exists(p): rows += list(csv.DictReader(open(p)))
    if not rows: NOTES.append('bulk/block deals'); return None, []
    day = lambda r: dt.datetime.strptime(r['Date'], '%d-%b-%Y').date()
    last = max(day(r) for r in rows)
    agg = {}
    for r in rows:
        if day(r) != last: continue
        k = (r['Symbol'], r['Client Name'].strip().title(), r['Buy/Sell'].upper(), r['kind'])
        q, p = _f(r['Quantity Traded']) or 0, _f(r['Trade Price / Wght. Avg. Price']) or 0
        agg[k] = agg.get(k, 0) + q * p / 1e7
    allr, seen = [], set()
    for (s, c, bs, kind), v in sorted(agg.items(), key=lambda x: (x[0][3] != 'block', -x[1])):   # NSE lists some trades as both bulk and block
        if (s, c, bs, round(v)) not in seen: seen.add((s, c, bs, round(v))); allr.append((s, c, bs, kind, v))
    allr.sort(key=lambda x: -x[4])
    mine = [x for x in allr if x[0] in U][:4]
    return last, mine + [x for x in allr if x[0] not in U and x[4] >= 50][:n - len(mine)]

def red_flags(U):
    """NSDL red-flag list (foreign holding near its limit). Only your stocks, and only if the page parses cleanly."""
    b = _get('https://www.fpi.nsdl.co.in/web/Reports/frmRedFlagList.aspx', 40)
    if not b: NOTES.append('NSDL FII-limit red flags'); return None
    t = b.decode('utf-8', 'ignore')
    cells = [[re.sub(r'<[^>]+>|&nbsp;', ' ', c).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)] for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', t, re.S)]
    isins = [c for r in cells for c in r if re.fullmatch(r'INE[0-9A-Z]{9}', c)]
    if not isins: NOTES.append('NSDL FII-limit red flags'); return None
    try:
        el = {r[' ISIN NUMBER'].strip(): r['SYMBOL'] for r in csv.DictReader(io.StringIO(_get('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv').decode()))}
    except Exception: el = {}
    syms = [el.get(i) for i in isins]
    return {'count': len(isins), 'mine': sorted({s for s in syms if s and s in U}), 'all': [s for s in syms if s]}

# ───────────── scoring ─────────────
def band(v, cuts, pts):
    """cuts ascending; returns points for the band v falls in (len(pts) == len(cuts)+1)."""
    if v is None: return None
    for c, p in zip(cuts, pts):
        if v < c: return p
    return pts[-1]

READ = {-2: ('very fearful', '#ffa8a8'), -1: ('fearful', '#ffe3e3'), 0: ('normal', '#f1f3f5'), 1: ('confident', '#d3f9d8'), 2: ('crowded / complacent', '#ffd8a8')}
VERDICT = [(-99, 'FEARFUL', '#ff8787', 'The crowd is scared and hedged. Long-term holders usually do better staying put than selling here; traders keep positions small.'),
           (-3, 'CAUTIOUS', '#ffc9c9', 'Mood is nervous. No panic, but expect choppy days.'),
           (0, 'NEUTRAL', '#e9ecef', 'Nothing stretched either way. Follow your system as usual.'),
           (3, 'OPTIMISTIC', '#b2f2bb', 'Buyers in control and breadth is healthy. Good backdrop for momentum stocks.'),
           (5, 'COMPLACENT / CROWDED', '#ffc078', 'Everyone is relaxed and positioned long. Sharp falls more often start from here: do not chase, respect stops.')]

def compute(U, now, edition):
    today = now.date()
    g, ix, op, po, br, st = gift(), indices(), options(today), positions(), breadth(), streak()
    ddate, dl = deals(U, today)
    rf = red_flags(U)
    rows, score, reasons = [], 0, []
    def add(name, value, chg, pts, why, when=''):
        nonlocal score
        if pts is not None:
            score += pts
            if pts: reasons.append(why)
        lab, col = READ.get(pts, ('info', '#f8f9fa')) if pts is not None else ('info', '#f8f9fa')
        rows.append((name, value, chg, lab, col, when))
    if g and g['last']:
        gap = (g['last'] / g['nifty'] - 1) * 100 if g.get('nifty') else None
        add('GIFT Nifty (Dec fut)', f'{g["last"]:,.0f}', (f'{gap:+.2f}% vs Nifty close' if gap is not None else f'{g["pct"]:+.2f}%'),
            band(gap, [-0.8, -0.3, 0.3, 0.8], [-1, 0, 0, 0, 1]) if edition == 'morning' else None,
            f'GIFT Nifty points to a {"gap-down" if (gap or 0) < 0 else "gap-up"} open ({gap:+.2f}%)' if gap is not None else '', g['at'])
    vix = (ix or {}).get('vix')
    if vix:
        add('India VIX (fear gauge)', f'{vix:.2f}', f'{ix["vix_pct"]:+.2f}%', band(vix, [11, 13, 18, 22], [2, 1, 0, -1, -2]),
            f'VIX {vix:.1f} ({"low, little fear" if vix < 13 else "high, traders paying up for protection"})')
    if op and op.get('NIFTY'):
        p, pp = op['NIFTY'], op.get('NIFTY_prev')
        add('Nifty put/call ratio (OI)', f'{p:.2f}', f'{p - pp:+.2f} vs prev day' if pp else '', band(p, [0.65, 0.8, 1.2, 1.4], [-2, -1, 0, 1, 2]),
            f'Nifty PCR {p:.2f} ({"heavy put writing, traders very bullish" if p >= 1.2 else "call writing, traders bearish"})', f'{op["date"]:%d %b}')
        if op.get('BANKNIFTY'):
            b, bp = op['BANKNIFTY'], op.get('BANKNIFTY_prev')
            add('Bank Nifty put/call ratio', f'{b:.2f}', f'{b - bp:+.2f} vs prev day' if bp else '', None, '', f'{op["date"]:%d %b}')
        if op.get('max_pain'):
            add(f'Nifty expiry {op["expiry"]:%d %b}: max pain', f'{op["max_pain"]:,.0f}',
                f'resistance {op["call_wall"]:,.0f} (most calls) · support {op["put_wall"]:,.0f} (most puts)', None, '', f'spot {op["spot"]:,.0f}')
    if po and po.get('fii') is not None:
        f, fp = po['fii'], po.get('fii_prev')
        add('FII index futures: % long', f'{f:.0f}%', f'{f - fp:+.1f} pts' if fp is not None else '', band(f, [20, 30, 50, 65], [-2, -1, 0, 1, 2]),
            f'FIIs {f:.0f}% long in index futures ({"mostly short" if f < 50 else "mostly long"})', f'{po["date"]:%d %b}')
    if ix:
        r = ix['adv'] / max(1, ix['dec'])
        add('Advance / decline (NIFTY 500)', f'{ix["adv"]} / {ix["dec"]}', f'ratio {r:.2f}', band(r, [0.4, 0.7, 1.5, 2.5], [-1, 0, 0, 0, 1]),
            f'{"weak" if r < 1 else "strong"} breadth today ({ix["adv"]} up, {ix["dec"]} down)')
    if br and br.get('a50') is not None:
        add('Top stocks above 50-day avg', f'{br["a50"]:.0f}%', f'above 200-day: {br["a200"]:.0f}% · new highs/lows {br["nh"]:.0f}/{br["nl"]:.0f}',
            band(br['a50'], [20, 35, 65, 80], [-2, -1, 0, 1, 2]), f'{br["a50"]:.0f}% of stocks above their 50-day average', br.get('date', ''))
    if st and st['days']:
        def says(who, run, s5):
            return f'{who} {"bought" if run > 0 else "sold"} {abs(run)} day{"s" if abs(run) > 1 else ""} in a row'
        add('FII cash streak', says('FIIs', st['fii_run'], st['fii_5d']), f'last {min(5, st["days"])} days: {"+" if st["fii_5d"] >= 0 else "−"}₹{abs(st["fii_5d"]):,.0f} Cr', None, '')
        add('DII cash streak', says('DIIs', st['dii_run'], st['dii_5d']), f'last {min(5, st["days"])} days: {"+" if st["dii_5d"] >= 0 else "−"}₹{abs(st["dii_5d"]):,.0f} Cr', None, '')
    label, col, meaning = next((l, c, m) for lim, l, c, m in reversed(VERDICT) if score >= lim)
    return {'score': score, 'label': label, 'colour': col, 'meaning': meaning, 'reasons': reasons, 'rows': rows,
            'deals': (ddate, dl), 'red': rf, 'notes': list(dict.fromkeys(NOTES))}

def text(m):
    """One line for Gemini (it may mention it; it must not change it)."""
    return f'{m["label"]} (code score {m["score"]:+d}): ' + '; '.join(m['reasons'][:5])

# ───────────── HTML ─────────────
def html(m, esc, U, chip):
    td = 'style="padding:4px 6px;border:1px solid #fff;font-size:12px"'
    P = ['<h3 style="margin:14px 0 4px;font-size:15px">🧭 Market mood <span style="font-size:11px;color:#777;font-weight:normal">'
         'computed from NSE data, not opinion</span></h3>',
         f'<div style="background:{m["colour"]};padding:8px 10px;border-radius:6px"><b style="font-size:16px">{esc(m["label"])}</b> '
         f'<span style="font-size:12px">score {m["score"]:+d} (−8 very fearful … +8 very crowded)</span>'
         f'<div style="font-size:13px;margin-top:2px">{esc(m["meaning"])} Your MID 10 rules do not change with this; it is context.</div></div>']
    body = ''.join(f'<tr><td {td}>{esc(n)}{f"<br><span style=color:#888;font-size:10px>{esc(w)}</span>" if w else ""}</td>'
                   f'<td {td} align="right"><b>{esc(v)}</b></td><td {td}>{esc(c)}</td><td {td} bgcolor="{col}" align="center">{esc(lab)}</td></tr>'
                   for n, v, c, lab, col, w in m['rows'])
    P.append(f'<table width="100%" cellspacing="0" cellpadding="0" style="margin-top:4px;background:#f8f9fa">'
             f'<tr bgcolor="#e9ecef"><th {td} align="left">Indicator</th><th {td}>Value</th><th {td} align="left">Change / detail</th><th {td}>Reading</th></tr>{body}</table>')
    ddate, dl = m['deals']
    if dl:
        r = ''.join(f'<tr><td {td}>{chip(s, U[s][1]) if s in U else esc(s)}</td><td {td}>{esc(c[:38])}</td>'
                    f'<td {td} bgcolor="{"#d3f9d8" if bs.startswith("B") else "#ffe3e3"}" align="center">{esc(bs.title())}</td>'
                    f'<td {td} align="right"><b>₹{v:,.0f} Cr</b></td><td {td}>{esc(k)}</td></tr>' for s, c, bs, k, v in dl)
        P.append(f'<div style="font-size:13px;margin:8px 0 2px"><b>🤝 Bulk / block deals {ddate:%d %b}</b> <span style="font-size:11px;color:#777">'
                 f'your stocks first, then deals of ₹50 Cr+</span></div><table width="100%" cellspacing="0" cellpadding="0" style="background:#f8f9fa">{r}</table>')
    rf = m['red']
    if rf:
        mine = ('yours: ' + ', '.join(rf['mine'])) if rf['mine'] else 'none of your stocks'
        P.append(f'<div style="font-size:12px;margin-top:6px">🚩 <b>FII limit red flags (NSDL):</b> {rf["count"]} companies near their foreign-holding limit '
                 f'(FIIs can barely buy more), {esc(mine)}. <span style="color:#777">{esc(", ".join(rf.get("all", [])[:12]))}{" …" if len(rf.get("all", [])) > 12 else ""}</span></div>')
    if m['notes']:
        P.append(f'<div style="font-size:11px;color:#888;margin-top:4px">Not available today, left out: {esc(", ".join(m["notes"]))}.</div>')
    return ''.join(P)

if __name__ == '__main__':
    import sys
    m = compute({}, dt.datetime.now(), sys.argv[1] if len(sys.argv) > 1 else 'morning')
    print(json.dumps({k: v for k, v in m.items() if k != 'deals'}, indent=1, default=str)); print(text(m))
