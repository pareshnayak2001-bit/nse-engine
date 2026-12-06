#!/usr/bin/env python3
"""Cross-asset research data (research only): copper, yen, junk bonds, bitcoin, long crude/gold into backtest/crash_data/."""
import os, pandas as pd, yfinance as yf
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crash_data')
T = {'xlu': 'XLU', 'xlp': 'XLP', 'xlk': 'XLK', 'xlf': 'XLF', 'hsi': '^HSI', 'shanghai': '000001.SS', 'move': '^MOVE', 'platinum': 'PL=F',
     'usdchf': 'CHF=X', 'irx': '^IRX', 'fvx': '^FVX', 'smallcap_nse': '^CNXSC', 'midcap_nse': '^NSEMDCP50', 'nifty_it': '^CNXIT',
     'ftse': '^FTSE', 'dax': '^GDAXI', 'n225': '^N225', 'axjo': '^AXJO', 'bvsp': '^BVSP', 'gsptsc': '^GSPTSE', 'ks11': '^KS11',
     'twii': '^TWII', 'fchi': '^FCHI', 'mxx': '^MXX', 'jkse': '^JKSE', 'rut': '^RUT', 'ndx': '^NDX', 'iwm': 'IWM', 'spy': 'SPY', 'ief': 'IEF', 'shy': 'SHY'}
for name, t in T.items():
    try:
        y = yf.download(t, start='1985-01-01', auto_adjust=False, progress=False)
        s = y['Close'].squeeze(); s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
        s.dropna().rename('v').rename_axis('date').to_csv(os.path.join(OUT, f'{name}.csv')); print(name, len(s), s.index.min().date(), flush=True)
    except Exception as e: print('FAIL', t, e, flush=True)
