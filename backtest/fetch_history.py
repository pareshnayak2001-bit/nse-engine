#!/usr/bin/env python3
"""Download NSE daily bhavcopies (with OPEN/HIGH/LOW, delisted stocks included) and NIFTY index closes from 2013.
Stored under bt_data/ (cached between GitHub runs). Safe to re-run: skips days already stored."""
import os, sys, io, time, zipfile, datetime as dt, threading
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import core

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bt_data')
RAW = os.path.join(OUT, os.environ.get('BT_RAW', 'raw')); os.makedirs(RAW, exist_ok=True)
START = dt.date.fromisoformat(os.environ.get('BT_START', '2013-01-01'))
END = dt.date.fromisoformat(os.environ['BT_END']) if os.environ.get('BT_END') else None   # 17 Dec 2026: long-history research (r17_long.py)
lock = threading.Lock()

def parse(raw, d):
    z = zipfile.ZipFile(io.BytesIO(raw)); x = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str)
    x.columns = [k.strip() for k in x.columns]
    if 'TckrSymb' in x.columns:
        x = x.rename(columns={'TckrSymb': 'SYMBOL', 'SctySrs': 'SERIES', 'OpnPric': 'OPEN', 'ClsPric': 'CLOSE', 'PrvsClsgPric': 'PREVCLOSE',
                              'TtlTrfVal': 'TOTTRDVAL', 'HghPric': 'HIGH', 'LwPric': 'LOW', 'TtlTradgVol': 'TOTTRDQTY'})
    if 'ISIN' not in x.columns: x['ISIN'] = ''          # bhavcopies before ~2011 have no ISIN column
    x = x[['SYMBOL', 'SERIES', 'OPEN', 'HIGH', 'LOW', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL', 'ISIN']].copy()
    for k in ['SYMBOL', 'SERIES', 'ISIN']: x[k] = x[k].fillna('').str.strip()
    x = x[x['SERIES'].isin(core.SERIES) & ~x['ISIN'].str.startswith('INF') & ~x['SYMBOL'].str.contains(r'-RE\d*$', regex=True)]
    for k in ['OPEN', 'HIGH', 'LOW', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL']: x[k] = pd.to_numeric(x[k], errors='coerce')
    x = x.assign(p=x['SERIES'].map(core.SERIES)).sort_values('p').drop_duplicates('SYMBOL')
    x.insert(0, 'date', pd.Timestamp(d))
    return x[['date', 'SYMBOL', 'OPEN', 'HIGH', 'LOW', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL']]

def one(d):
    p = os.path.join(RAW, f'{d:%Y%m%d}.csv.gz'); q = p.replace('.csv.gz', '.none')
    if os.path.exists(p) or os.path.exists(q): return 0
    time.sleep(0.4)
    try: raw = core.http_get(core.bhav_url(d), tries=5, backoff=4)
    except RuntimeError as e:
        print('FAIL', d, e, flush=True); return 0
    if raw:
        parse(raw, d).to_csv(p, index=False); return 1
    open(q, 'w').write('none'); return 0

def index_closes():
    p = os.path.join(OUT, 'index.csv')
    if os.path.exists(p) and (time.time() - os.path.getmtime(p)) < 86400 * 3: return
    import yfinance as yf
    cols = {}
    for t, k in [('^NSEI', 'NIFTY50'), ('^CRSLDX', 'NIFTY500')]:
        y = yf.download(t, start='2012-01-01', auto_adjust=True, progress=False)
        if y is not None and len(y): cols[k] = y['Close'].squeeze()
    I = pd.DataFrame(cols); I.index.name = 'date'; I.to_csv(p)
    print('index rows', len(I), 'from', I.index[0] if len(I) else None, flush=True)

def extra():
    """NIFTY 50 P/E, P/B, dividend yield (niftyindices.com, from 2005), India VIX (yfinance), India 10-year yield (FRED, monthly)."""
    import json, urllib.request, yfinance as yf
    p = os.path.join(OUT, 'extra.csv')
    if os.path.exists(p) and (time.time() - os.path.getmtime(p)) < 86400 * 3: return
    cols = {}
    rows = []
    for y in range(2005, dt.date.today().year + 1):
        a, b = f'01-Jan-{y}', f'31-Dec-{y}'
        body = json.dumps({'cinfo': json.dumps({'name': 'NIFTY 50', 'startDate': a, 'endDate': b, 'indexName': 'NIFTY 50'})}).encode()
        for t in range(3):
            try:
                rq = urllib.request.Request('https://www.niftyindices.com/Backpage.aspx/getpepbHistoricaldataDBtoString', data=body,
                                            headers={**core.UA, 'Content-Type': 'application/json; charset=UTF-8', 'Accept': 'application/json, text/javascript, */*; q=0.01',
                                                     'X-Requested-With': 'XMLHttpRequest', 'Origin': 'https://www.niftyindices.com',
                                                     'Referer': 'https://www.niftyindices.com/reports/historical-data'})
                d = json.loads(json.loads(urllib.request.urlopen(rq, timeout=40).read())['d'])
                rows += d; break
            except Exception as e:
                print('pe fetch', y, 'try', t, e, flush=True); time.sleep(5)
        time.sleep(1)
    if rows:
        x = pd.DataFrame(rows); print('pe columns', list(x.columns), len(x), flush=True)
        dcol = [k for k in x.columns if 'date' in k.lower()][0]
        x.index = pd.to_datetime(x[dcol], format='mixed', dayfirst=True)
        for k, n in [('pe', 'PE'), ('pb', 'PB'), ('div', 'DY')]:
            m = [c for c in x.columns if c.lower().startswith(k)]
            if m: cols[n] = pd.to_numeric(x[m[0]], errors='coerce')
    try:
        v = yf.download('^INDIAVIX', start='2008-01-01', auto_adjust=True, progress=False)
        if v is not None and len(v): cols['VIX'] = v['Close'].squeeze()
    except Exception as e: print('vix fail', e)
    try:
        f = pd.read_csv(io.BytesIO(core.http_get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=INDIRLTLT01STM')), index_col=0, parse_dates=True)
        cols['Y10'] = pd.to_numeric(f.iloc[:, 0], errors='coerce')
    except Exception as e: print('fred fail', e)
    X = pd.DataFrame({k: v[~v.index.duplicated()] for k, v in cols.items()}).sort_index(); X.index.name = 'date'; X.to_csv(p)
    print('extra', {k: int(X[k].notna().sum()) for k in X.columns}, flush=True)

if __name__ == '__main__':
    today = END or dt.date.today(); days = []
    d = START
    while d <= today:
        if d.weekday() < 5: days.append(d)
        d += dt.timedelta(days=1)
    t0 = time.time(); n = 0
    with ThreadPoolExecutor(3) as ex:
        for i, r in enumerate(ex.map(one, days)):
            n += r
            if i % 250 == 0: print(f'{i}/{len(days)} days checked, {n} new, {time.time()-t0:.0f}s', flush=True)
    print('bhavcopies new:', n, 'stored:', len([f for f in os.listdir(RAW) if f.endswith('.csv.gz')]), flush=True)
    if END: sys.exit(0)
    index_closes()
    try: extra()
    except Exception as e: print('extra failed', e, flush=True)
