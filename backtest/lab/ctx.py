"""Market context: exposure (two-step breadth + crash rule), gold, NIFTY. Saves ctx.npz + signal days."""
from paths import LAB, ENG
import numpy as np,pandas as pd,io,sys,urllib.request
L=LAB; CD=ENG+'/backtest/crash_data/'
def build(dates,br200):
    a=pd.read_csv(L+'/nifty_pe.csv',parse_dates=['date']).set_index('date')['Close']; b=pd.read_csv(CD+'nifty50.csv',parse_dates=['date']).set_index('date')['v']
    n=pd.concat([a,b[b.index>a.index[-1]]]); extra={}
    for d in dates[dates>n.index[-1]]:
        try:
            x=pd.read_csv(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'https://nsearchives.nseindia.com/content/indices/ind_close_all_{d:%d%m%Y}.csv',headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read()))
            extra[d]=float(x[x['Index Name'].str.lower()=='nifty 50']['Closing Index Value'].iloc[0])
        except Exception as e: print(d,e)
    n=pd.concat([n,pd.Series(extra,dtype=float)]).sort_index(); n=n[~n.index.duplicated()]
    N=n.reindex(n.index.union(dates)).ffill().reindex(dates)
    g=pd.read_csv(CD+'gold.csv',parse_dates=['date']).set_index('date')['v']; fx=pd.read_csv(CD+'usdinr.csv',parse_dates=['date']).set_index('date')['v']
    fx=pd.concat([pd.Series([43.5,46.5,48.2,48.0,45.7],index=pd.to_datetime(['2000-01-01','2001-01-01','2002-01-01','2003-01-01','2003-11-28'])),fx]).resample('D').interpolate()
    syn=(g*fx.reindex(g.index,method='ffill')).dropna(); gb=pd.read_csv(CD+'goldbees.csv',parse_dates=['date']).set_index('date')['v']
    k=gb.index[20]; G=pd.concat([syn[syn.index<k]*gb[k]/syn[syn.index<k].iloc[-1],gb[gb.index>=k]]); G=G.reindex(G.index.union(dates)).ffill().bfill().reindex(dates)
    dgap=np.r_[0,np.diff(dates.values).astype('timedelta64[D]').astype(float)]; cash=1.06**(dgap/365.25)
    gret=(G/G.shift(1)).fillna(1).clip(.9,1.1).to_numpy()
    e=np.where(br200<25,0.,np.where(br200<40,.5,1.)); e[np.isnan(br200)]=1
    f5=(N/N.shift(5)-1).to_numpy(); out=np.zeros(len(dates),bool); last=-999
    for d in range(len(dates)):
        if np.isfinite(f5[d]) and f5[d]<=-.07: last=d
        out[d]=d-last<=20
    e=np.where(out,0.,e)
    return dict(N=N.to_numpy(),gret=gret,cash=cash,expo=e,crash=out,dgap=dgap,GROW=np.where(e<1,gret,cash))
