"""Daily NIFTY 50 closes for the crash rule -> $LAB_DIR/nifty_pe.csv (the file lab/ctx.py reads): SENSEX scaled before Sep 2007, Yahoo to 4 Dec 2026, NSE after."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab'))
from paths import LAB,ENG; import pandas as pd
r=lambda f,c:pd.read_csv(f,parse_dates=['date']).set_index('date')[c].dropna(); D=ENG+'/backtest/crash_data/'; n=r(D+'nifty50.csv','v'); s=r(D+'sensex.csv','v'); q=r(ENG+'/state/nifty_pe.csv','close')
k=n.index[0]; s=s[:k]; s=s*n.iloc[0]/s.iloc[-1]; x=pd.concat([s[s.index<k],n,q[q.index>n.index[-1]]]); x.rename('Close').rename_axis('date').to_csv(LAB+'/nifty_pe.csv'); print(len(x),x.index[0],x.tail(3))
