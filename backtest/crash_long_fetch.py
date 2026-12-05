#!/usr/bin/env python3
"""Crash research, 30-year extension: long free history into backtest/crash_data/.
1) Yahoo: VEIEX (Vanguard emerging-markets fund, 1994+) as the EM proxy before EEM (2003), ^SP500TR not needed.
2) FRED DEXINUS (rupee per dollar, 1973+) via plain curl (Python urllib failed from GitHub).
3) NSE bhavcopies 1995-2013 -> daily breadth: % of the 500 most-traded stocks above their 200-DMA (prices adjusted with
   PREVCLOSE / yesterday's CLOSE, which removes splits and bonuses). Raw files are not kept."""
import os, sys, io, time, zipfile, subprocess, datetime as dt, threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import core

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crash_data'); os.makedirs(OUT, exist_ok=True)

def yahoo():
    import yfinance as yf
    for name, t in {'veiex': 'VEIEX', 'usvix': '^VIX', 'spx': '^GSPC', 'sensex': '^BSESN', 'usdinr': 'INR=X'}.items():
        try:
            y = yf.download(t, start='1985-01-01', auto_adjust=False, progress=False)
            s = y['Close'].squeeze(); s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
            s.dropna().rename('v').rename_axis('date').to_csv(os.path.join(OUT, f'{name}.csv')); print(name, len(s), s.index.min().date(), flush=True)
        except Exception as e: print('FAIL', t, e, flush=True)

def fred():
    for sid in ['DEXINUS', 'VIXCLS']:
        for k in range(3):
            r = subprocess.run(['curl', '-sSL', '--max-time', '60', '-A', 'Mozilla/5.0', f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}'], capture_output=True)
            if r.returncode == 0 and (r.stdout[:11].lower() == b'observation' or r.stdout[:4] == b'DATE'):
                f = pd.read_csv(io.BytesIO(r.stdout)); f.columns = ['date', 'v']; f['v'] = pd.to_numeric(f['v'], errors='coerce')
                f.dropna().to_csv(os.path.join(OUT, f'fred_{sid}.csv'), index=False); print('fred', sid, len(f), flush=True); break
            print('fred fail', sid, r.returncode, r.stdout[:80], r.stderr[:200], flush=True); time.sleep(10)

rows, lock = {}, threading.Lock()
def one(d):
    time.sleep(0.3)
    try: raw = core.http_get(core.bhav_url(d), tries=4, backoff=3)
    except RuntimeError: print('FAIL', d, flush=True); return
    if not raw: return
    try:
        z = zipfile.ZipFile(io.BytesIO(raw)); x = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str)
        x.columns = [c.strip().upper() for c in x.columns]
        x = x[x['SERIES'].fillna('').str.strip().isin(['EQ', 'BE'])]
        f = pd.DataFrame({'SYMBOL': x['SYMBOL'].str.strip(), 'CLOSE': pd.to_numeric(x['CLOSE'], errors='coerce'),
                          'PREV': pd.to_numeric(x['PREVCLOSE'], errors='coerce'), 'TV': pd.to_numeric(x['TOTTRDVAL'], errors='coerce')})
        f = f.drop_duplicates('SYMBOL').set_index('SYMBOL')
        with lock: rows[pd.Timestamp(d)] = f
    except Exception as e: print('parse fail', d, e, flush=True)

def breadth():
    days = [d for d in pd.bdate_range('1995-01-01', '2013-12-31').date]
    with ThreadPoolExecutor(6) as ex: list(ex.map(one, days))
    print('bhavcopies', len(rows), flush=True)
    if not rows: return
    D = sorted(rows); C = pd.DataFrame({d: rows[d]['CLOSE'] for d in D}).T; PV = pd.DataFrame({d: rows[d]['PREV'] for d in D}).T.reindex_like(C)
    TV = pd.DataFrame({d: rows[d]['TV'] for d in D}).T.reindex_like(C)
    # adjustment: factor_t = PREVCLOSE_t / CLOSE_(t-1) (1 normally; 0.5 on a 1:2 split). Back-adjust older prices.
    f = (PV / C.ffill().shift(1)).where(lambda v: (v > 0.05) & (v < 1.5)).fillna(1.0)
    f = f.where((f - 1).abs() > 0.02, 1.0)   # ignore tiny rounding differences
    A = C * f.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    Cf = A.ffill(limit=5); dma = Cf.rolling(200, min_periods=180).mean(); adv = TV.rolling(20, min_periods=15).median()
    n = Cf.notna().rolling(260, min_periods=1).sum()
    top = adv.where((n >= 200) & (Cf >= 5)).rank(axis=1, ascending=False) <= 500
    br = 100 * ((Cf > dma) & top).sum(axis=1) / top.sum(axis=1).replace(0, np.nan)
    lo = Cf.rolling(252, min_periods=200).min(); nl = 100 * ((Cf <= lo) & top).sum(axis=1) / top.sum(axis=1).replace(0, np.nan)
    pd.DataFrame({'br200': br.round(1), 'nl_pct': nl.round(1), 'stocks': top.sum(axis=1)}).rename_axis('date').to_csv(os.path.join(OUT, 'breadth_long.csv'))
    print('breadth saved', br.dropna().index.min(), flush=True)

if __name__ == '__main__':
    yahoo(); breadth()   # FRED (DEXINUS) is unreachable from GitHub runners (HTTP/2 errors), so the rupee starts in Dec 2003
