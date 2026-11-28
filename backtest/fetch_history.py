#!/usr/bin/env python3
"""Download NSE daily bhavcopies (with OPEN/HIGH/LOW, delisted stocks included) and NIFTY index closes from 2013.
Stored under bt_data/ (cached between GitHub runs). Safe to re-run: skips days already stored."""
import os, sys, io, time, zipfile, datetime as dt, threading
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import core

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bt_data')
RAW = os.path.join(OUT, 'raw'); os.makedirs(RAW, exist_ok=True)
START = dt.date(2013, 1, 1)
lock = threading.Lock()

def parse(raw, d):
    z = zipfile.ZipFile(io.BytesIO(raw)); x = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str)
    x.columns = [k.strip() for k in x.columns]
    if 'TckrSymb' in x.columns:
        x = x.rename(columns={'TckrSymb': 'SYMBOL', 'SctySrs': 'SERIES', 'OpnPric': 'OPEN', 'ClsPric': 'CLOSE', 'PrvsClsgPric': 'PREVCLOSE',
                              'TtlTrfVal': 'TOTTRDVAL', 'HghPric': 'HIGH', 'LwPric': 'LOW', 'TtlTradgVol': 'TOTTRDQTY'})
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

if __name__ == '__main__':
    today = dt.date.today(); days = []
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
    index_closes()
