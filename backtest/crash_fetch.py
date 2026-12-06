#!/usr/bin/env python3
"""Crash-engine research, step 1: download free daily history (Yahoo, FRED, niftyindices) into backtest/crash_data/*.csv.
Research only. Each series is optional: a failure is logged and the rest still download."""
import os, sys, io, json, time, datetime as dt
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import core

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crash_data'); os.makedirs(OUT, exist_ok=True)
START = '2000-01-01'
YAHOO = {'nifty50': '^NSEI', 'sensex': '^BSESN', 'nifty500': '^CRSLDX', 'indiavix': '^INDIAVIX', 'usdinr': 'INR=X',
         'dxy': 'DX-Y.NYB', 'gold': 'GC=F', 'silver': 'SI=F', 'brent': 'BZ=F', 'wti': 'CL=F', 'ust10': '^TNX', 'usvix': '^VIX',
         'spx': '^GSPC', 'hyg': 'HYG', 'eem': 'EEM', 'niftybank': '^NSEBANK', 'goldbees': 'GOLDBEES.NS'}
FRED = ['DGS10', 'T10Y2Y', 'NFCI', 'VIXCLS', 'DCOILBRENTEU', 'BAMLH0A0HYM2', 'INDIRLTLT01STM', 'DTWEXBGS', 'DEXINUS', 'STLFSI4']

def save(name, s):
    s = s.dropna(); s.index.name = 'date'
    s.rename('v').to_csv(os.path.join(OUT, f'{name}.csv')); print(f'{name}: {len(s)} rows {s.index.min():%Y-%m-%d}..{s.index.max():%Y-%m-%d}', flush=True)

def yahoo():
    import yfinance as yf
    for name, t in YAHOO.items():
        for k in range(3):
            try:
                y = yf.download(t, start=START, auto_adjust=False, progress=False)
                if y is None or not len(y): raise RuntimeError('empty')
                s = y['Close'].squeeze(); s.index = pd.to_datetime(s.index).tz_localize(None).normalize(); save(name, s)
                if name in ('nifty50', 'nifty500'):
                    v = y['Volume'].squeeze(); v.index = s.index; save(name + '_vol', v[v > 0])
                break
            except Exception as e:
                print('FAIL', name, t, e, flush=True); time.sleep(5)

def fred():
    for sid in FRED:
        try:
            raw = core.http_get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={START}')
            f = pd.read_csv(io.BytesIO(raw)); f.columns = ['date', 'v']
            save('fred_' + sid, pd.Series(pd.to_numeric(f['v'], errors='coerce').values, index=pd.to_datetime(f['date'])))
        except Exception as e: print('FAIL fred', sid, e, flush=True)

def nifty_pe():
    """NIFTY 50 / NIFTY 500 P/E, P/B, dividend yield from niftyindices.com, one year per request."""
    import urllib.request
    H = {'Content-Type': 'application/json; charset=UTF-8', 'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json',
         'Origin': 'https://www.niftyindices.com', 'Referer': 'https://www.niftyindices.com/reports/historical-data'}
    for idx in ['NIFTY 50', 'NIFTY 500']:
        rows = []
        for yr in range(2001, dt.date.today().year + 1):
            ci = "{'name':'%s','startDate':'01-Jan-%d','endDate':'31-Dec-%d','indexName':'%s'}" % (idx, yr, yr, idx)
            body = json.dumps({'cinfo': ci}).encode()
            for k in range(3):
                try:
                    r = urllib.request.urlopen(urllib.request.Request('https://www.niftyindices.com/Backpage.aspx/getpepbHistoricaldataDBtoString', body, H), timeout=40)
                    d = json.loads(json.loads(r.read())['d'])
                    for x in d: rows.append((x.get('DATE'), x.get('pe'), x.get('pb'), x.get('divYield')))
                    break
                except Exception as e:
                    print('pe fail', idx, yr, e, flush=True); time.sleep(4)
            time.sleep(1)
        if rows:
            f = pd.DataFrame(rows, columns=['date', 'pe', 'pb', 'dy']); f['date'] = pd.to_datetime(f['date'], format='mixed', dayfirst=True)
            for k in ['pe', 'pb', 'dy']: f[k] = pd.to_numeric(f[k], errors='coerce')
            f = f.dropna(subset=['date']).drop_duplicates('date').sort_values('date')
            tag = idx.replace(' ', '').lower()
            f.to_csv(os.path.join(OUT, f'pe_{tag}.csv'), index=False); print(f'pe {idx}: {len(f)} rows', flush=True)

if __name__ == '__main__':
    yahoo(); fred(); nifty_pe()
