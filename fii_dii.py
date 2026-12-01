"""FII / DII activity for the morning email, laid out like StockEdge's FII/DII screen (green = net buy, red = net sell,
darker = bigger). All data is official and public:
  * Cash market, FII + DII net (Rs Cr): NSE provisional figures (nseindia.com/api/fiidiiTradeReact, same numbers StockEdge shows
    as "FII CM*" / "DII CM*"). NSE only gives the latest day, so each day is kept in state/fii_dii_cash.csv; weekly and monthly
    totals are summed from that log (complete from the day the log started).
  * FII derivatives, Rs Cr net buy/sell + open interest: NSE archive fii_stats_DD-Mon-YYYY.xls (one file per trading day).
  * FII positions (contracts long vs short): NSE archive fao_participant_oi_DDMMYYYY.csv."""
import os, io, csv, json, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, 'state', 'fii_dii_cash.csv')
H = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36',
     'Accept': '*/*', 'Referer': 'https://www.nseindia.com/'}

LAST_FNO = None   # last fno() result, reused by sentiment.py

def _get(u, t=25):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=t).read()
    except Exception: return None

def _num(x):
    try: return float(str(x).replace(',', ''))
    except Exception: return None

# ───── cash market ─────
def cash_log():
    """Fetch NSE's latest FII/DII cash numbers, add them to the log, return all logged rows (oldest first)."""
    rows = {}
    if os.path.exists(LOG):
        with open(LOG) as f:
            for r in csv.DictReader(f): rows[r['date']] = r
    b = _get('https://www.nseindia.com/api/fiidiiTradeReact')
    try:
        new = {}
        for x in json.loads(b or b'[]'):
            d = dt.datetime.strptime(x['date'], '%d-%b-%Y').date().isoformat()
            k = 'fii' if 'FII' in x['category'].upper() else 'dii'
            new.setdefault(d, {'date': d})
            new[d].update({f'{k}_buy': x['buyValue'], f'{k}_sell': x['sellValue'], f'{k}_net': x['netValue']})
        for d, r in new.items():
            if 'fii_net' in r and 'dii_net' in r: rows[d] = r
    except Exception as e: print('fii_dii: NSE cash not readable:', e)
    out = [rows[d] for d in sorted(rows)]
    if out:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        cols = ['date', 'fii_buy', 'fii_sell', 'fii_net', 'dii_buy', 'dii_sell', 'dii_net']
        with open(LOG, 'w', newline='') as f:
            w = csv.DictWriter(f, cols); w.writeheader(); [w.writerow({c: r.get(c, '') for c in cols}) for r in out]
    return out

def cash_tables(rows):
    """(daily rows, period rows): last 5 days; this week, last week, this month, last month, last 3 months."""
    rs = [(dt.date.fromisoformat(r['date']), _num(r['fii_net']), _num(r['dii_net'])) for r in rows]
    rs = [r for r in rs if r[1] is not None and r[2] is not None]
    if not rs: return [], [], None
    first, last = rs[0][0], rs[-1][0]
    daily = [(d.strftime('%a %d %b'), f, di) for d, f, di in rs[-5:]][::-1]
    def tot(a, b, label):
        sel = [(f, di) for d, f, di in rs if a <= d <= b]
        if not sel: return None
        part = a < first   # log does not cover the whole period yet
        return (label + (' *' if part else ''), sum(x[0] for x in sel), sum(x[1] for x in sel), len(sel))
    wk = last - dt.timedelta(days=last.weekday())
    m0 = last.replace(day=1); pm_end = m0 - dt.timedelta(days=1); pm0 = pm_end.replace(day=1)
    q0 = (m0 - dt.timedelta(days=62)).replace(day=1)
    per = [tot(wk, last, 'This week'), tot(wk - dt.timedelta(days=7), wk - dt.timedelta(days=1), 'Last week'),
           tot(m0, last, f'{last:%B} (month to date)'), tot(pm0, pm_end, f'{pm_end:%B}'), tot(q0, last, 'Last 3 months')]
    return daily, [p for p in per if p], first

# ───── derivatives ─────
def _trading_days(n, start):
    d, out = start, []
    for _ in range(12):
        if d.weekday() < 5: out.append(d)
        if len(out) >= n + 4: break
        d -= dt.timedelta(days=1)
    return out

def fno(n=3, today=None):
    """Last n trading days: FII net Rs Cr (index fut / index opt / stock fut / stock opt) + FII long/short contracts."""
    import xlrd
    today = today or dt.date.today()
    out = []
    for d in _trading_days(n, today):
        if len(out) >= n: break
        x = _get(f'https://nsearchives.nseindia.com/content/fo/fii_stats_{d:%d-%b-%Y}.xls')
        oi = _get(f'https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{d:%d%m%Y}.csv')
        if not x or not oi or x[:4] != b'\xd0\xcf\x11\xe0': continue
        rec = {'date': d}
        try:
            sh = xlrd.open_workbook(file_contents=x).sheet_by_index(0)
            for r in range(sh.nrows):
                name = str(sh.cell_value(r, 0)).strip().upper()
                if name in ('INDEX FUTURES', 'INDEX OPTIONS', 'STOCK FUTURES', 'STOCK OPTIONS', 'NIFTY FUTURES', 'BANKNIFTY FUTURES'):
                    buy, sell, oiv = _num(sh.cell_value(r, 2)), _num(sh.cell_value(r, 4)), _num(sh.cell_value(r, 6))
                    rec[name] = {'net': buy - sell, 'oi_cr': oiv}
            lines = list(csv.reader(io.StringIO(oi.decode('utf-8', 'ignore'))))
            hdr = [h.strip() for h in lines[1]]
            for ln in lines[2:]:
                if ln and ln[0].strip() == 'FII':
                    v = {h: _num(c) for h, c in zip(hdr, ln)}
                    rec['oi'] = v
        except Exception as e: print('fii_dii: F&O', d, e); continue
        if 'oi' in rec and 'INDEX FUTURES' in rec: out.append(rec)
    return out   # newest first

# ───── HTML (StockEdge style) ─────
def shade(v, scale):
    """green for buying, red for selling; stronger colour = bigger number (StockEdge style)."""
    if v is None: return '#f1f3f5'
    f = min(1, abs(v) / scale) if scale else 0
    if v >= 0: return ['#ebfbee', '#d3f9d8', '#b2f2bb', '#8ce99a', '#69db7c'][int(f * 4.999)]
    return ['#fff5f5', '#ffe3e3', '#ffc9c9', '#ffa8a8', '#ff8787'][int(f * 4.999)]

def cr(v): return '' if v is None else f'{v:+,.0f}'

def html(esc):
    rows = cash_log()
    daily, per, first = cash_tables(rows)
    global LAST_FNO
    try: F = fno(3)
    except Exception as e: print('fii_dii: F&O failed', e); F = []
    LAST_FNO = F
    td = 'style="padding:4px 6px;border:1px solid #fff"'
    P = ['<h3 style="margin:16px 0 4px;padding:6px 8px;background:#dbe4ff;border-radius:4px;font-size:15px">🏦 FII / DII activity (₹ Cr)</h3>']
    if daily:
        sc = max(abs(x) for r in daily for x in r[1:3]) or 1
        t = ''.join(f'<tr><td {td}>{esc(d)}</td><td {td} bgcolor="{shade(f, sc)}" align="right"><b>{cr(f)}</b></td>'
                    f'<td {td} bgcolor="{shade(di, sc)}" align="right"><b>{cr(di)}</b></td>'
                    f'<td {td} bgcolor="{shade(f + di, sc)}" align="right">{cr(f + di)}</td></tr>' for d, f, di in daily)
        pt = ''
        if per:
            ps = max(abs(x) for p in per for x in p[1:3]) or 1
            pt = ''.join(f'<tr><td {td}>{esc(l)} <span style="color:#888;font-size:10px">({n}d)</span></td>'
                         f'<td {td} bgcolor="{shade(f, ps)}" align="right"><b>{cr(f)}</b></td><td {td} bgcolor="{shade(di, ps)}" align="right"><b>{cr(di)}</b></td>'
                         f'<td {td} bgcolor="{shade(f + di, ps)}" align="right">{cr(f + di)}</td></tr>' for l, f, di, n in per)
        hd = f'<tr bgcolor="#e9ecef"><th {td} align="left">Cash market</th><th {td}>FII net</th><th {td}>DII net</th><th {td}>Total</th></tr>'
        P.append(f'<table cellspacing="0" cellpadding="0" style="font-size:12px;border-collapse:collapse;display:inline-table;vertical-align:top;margin:0 8px 6px 0">{hd}{t}</table>'
                 + (f'<table cellspacing="0" cellpadding="0" style="font-size:12px;border-collapse:collapse;display:inline-table;vertical-align:top">'
                    f'<tr bgcolor="#e9ecef"><th {td} align="left">Period</th><th {td}>FII net</th><th {td}>DII net</th><th {td}>Total</th></tr>{pt}</table>' if pt else ''))
        if first and any('*' in p[0] for p in per):
            P.append(f'<div style="font-size:10px;color:#888">* NSE gives one day at a time; this log started {first:%d %b %Y}, so starred totals cover only the days since then.</div>')
    if F:
        keys = [('INDEX FUTURES', 'Index futures'), ('INDEX OPTIONS', 'Index options'), ('STOCK FUTURES', 'Stock futures'), ('STOCK OPTIONS', 'Stock options')]
        sc = max(abs(r[k]['net']) for r in F for k, _ in keys if k in r) or 1
        hd = f'<tr bgcolor="#e9ecef"><th {td} align="left">FII F&amp;O, net ₹ Cr</th>' + ''.join(f'<th {td}>{r["date"]:%a %d %b}</th>' for r in F) + f'<th {td}>3-day total</th></tr>'
        body = ''
        for k, lab in keys:
            vals = [r.get(k, {}).get('net') for r in F]
            body += f'<tr><td {td}>{lab}</td>' + ''.join(f'<td {td} bgcolor="{shade(v, sc)}" align="right"><b>{cr(v)}</b></td>' for v in vals)
            s = sum(v for v in vals if v is not None); body += f'<td {td} bgcolor="{shade(s, sc * 2)}" align="right">{cr(s)}</td></tr>'
        # positions: long % of (long + short) contracts - StockEdge's "long/short ratio"
        def pct(r, a, b):
            o = r['oi']; L, S = o.get(a), o.get(b)
            return None if not L or not S else 100 * L / (L + S)
        pos = [('Index futures long %', 'Future Index Long', 'Future Index Short'), ('Stock futures long %', 'Future Stock Long', 'Future Stock Short')]
        body2 = ''
        for lab, a, b in pos:
            vals = [pct(r, a, b) for r in F]
            chg = (vals[0] - vals[-1]) if None not in (vals[0], vals[-1]) else None
            body2 += (f'<tr><td {td}>{lab}</td>' + ''.join(f'<td {td} bgcolor="{shade(None if v is None else v - 50, 40)}" align="right"><b>{"" if v is None else f"{v:.0f}%"}</b></td>' for v in vals)
                      + f'<td {td} bgcolor="{shade(chg, 10)}" align="right">{"" if chg is None else f"{chg:+.1f} pts"}</td></tr>')
        # index options: net long calls minus net long puts (contracts) - bullish when positive
        def opt(r):
            o = r['oi']
            try: return (o['Option Index Call Long'] - o['Option Index Call Short']) - (o['Option Index Put Long'] - o['Option Index Put Short'])
            except Exception: return None
        ov = [opt(r) for r in F]; osc = max([abs(v) for v in ov if v is not None] or [1])
        ochg = (ov[0] - ov[-1]) if None not in (ov[0], ov[-1]) else None
        body2 += (f'<tr><td {td}>Index options: net calls − net puts (contracts)</td>' + ''.join(f'<td {td} bgcolor="{shade(v, osc)}" align="right"><b>{"" if v is None else f"{v:+,.0f}"}</b></td>' for v in ov)
                  + f'<td {td} bgcolor="{shade(ochg, osc)}" align="right">{"" if ochg is None else f"{ochg:+,.0f}"}</td></tr>')
        hd2 = f'<tr bgcolor="#e9ecef"><th {td} align="left">FII positions</th>' + ''.join(f'<th {td}>{r["date"]:%d %b}</th>' for r in F) + f'<th {td}>Change</th></tr>'
        P.append(f'<table cellspacing="0" cellpadding="0" style="font-size:12px;border-collapse:collapse;margin-top:4px">{hd}{body}</table>'
                 f'<table cellspacing="0" cellpadding="0" style="font-size:12px;border-collapse:collapse;margin-top:6px">{hd2}{body2}</table>')
    P.append('<div style="font-size:10px;color:#888">Green = net buying / bullish, red = net selling / bearish; darker = bigger. Long % above 50 (green) means FIIs hold more long than short contracts. '
             'Source: NSE (provisional cash figures, FII derivatives statistics, participant-wise open interest), the same data StockEdge shows.</div>')
    return ''.join(P) if (daily or F) else '', {'cash_days': len(rows), 'fno_days': len(F)}
