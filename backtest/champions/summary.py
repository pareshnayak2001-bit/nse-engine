"""Year by year next to NIFTY 500 and MID 10, and what a slice of the best champion method would do beside MID 10."""
from common import *
import json
m=np.load(LAB+'/mid10_nav.npy'); d=dates[START:]; X=pd.read_csv(LAB+'/idx_m.csv',parse_dates=['date']).set_index('date'); a=pd.read_csv(ENG+'/backtest/crash_data/nifty500.csv',parse_dates=['date']).set_index('date')['v']
n5=pd.concat([a,X.n500[X.index>a.index[-1]]]); n5=n5.reindex(n5.index.union(d)).ffill().reindex(d)
N={'MID 10 (live rule, lab copy)':m}
for k in ('law','minervini','ryan','kell','luk'): N[k]=go(k)[0]
F=pd.DataFrame(N,index=d); F['NIFTY 500']=n5; mid=X.mid100; 
y=F.resample('YE').last(); Y=y/y.shift(1)-1; Y.iloc[0]=y.iloc[0]/F.iloc[0]-1; Y.iloc[0,Y.columns.get_loc('NIFTY 500')]=y['NIFTY 500'].iloc[0]/a[:'2005-12-31'].iloc[-1]-1
Y['Midcap 100']=mid.resample('YE').last().pct_change(); Y.index=Y.index.year; Y.loc[2012,'Midcap 100']=np.nan
Y.to_csv(LAB+'/yearly.csv'); print((100*Y).round(0).to_string()); r=F.pct_change().iloc[1:]
print('daily correlation with MID 10',r.corr().iloc[0].round(2).to_dict())
for w in (0,.1,.25,.5):
    # rebalanced yearly in January
    p=[1.]; A=B=None
    yrs=d.year.to_numpy(); v=np.ones(len(d)); x,z=1-w,w
    for i in range(1,len(d)):
        x*=F.iloc[i,0]/F.iloc[i-1,0]; z*=F['law'].iloc[i]/F['law'].iloc[i-1]; v[i]=x+z
        if yrs[i]!=yrs[i-1]: x,z=v[i]*(1-w),v[i]*w
    s=pd.Series(v); print(f'law slice {w:.0%}: {100*cg(v,d):.1f}%/yr, worst {100*(s/s.cummax()-1).min():.0f}')
n,t,g=go('law'); R=np.sort(t[:,3])[::-1]; print('law trades',len(R),'sum R',R.sum().round(0),'top 10',R[:10].sum().round(0),'top 5%',R[:len(R)//20].sum().round(0))
n,t,g=go('minervini'); R=np.sort(t[:,3])[::-1]; print('minervini trades',len(R),'sum R',R.sum().round(0),'top 10',R[:10].sum().round(0))
