#!/usr/bin/env python3
"""Cross-asset research data (research only): copper, yen, junk bonds, bitcoin, long crude/gold into backtest/crash_data/."""
import os, pandas as pd, yfinance as yf
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crash_data')
for name, t in {'copper': 'HG=F', 'usdjpy': 'JPY=X', 'jnk': 'JNK', 'btc': 'BTC-USD', 'tlt': 'TLT', 'vwehx': 'VWEHX', 'audjpy': 'AUDJPY=X'}.items():
    try:
        y = yf.download(t, start='1985-01-01', auto_adjust=False, progress=False)
        s = y['Close'].squeeze(); s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
        s.dropna().rename('v').rename_axis('date').to_csv(os.path.join(OUT, f'{name}.csv')); print(name, len(s), s.index.min().date(), flush=True)
    except Exception as e: print('FAIL', t, e, flush=True)
