"""Exit rules with settings taken from published work, never tuned here, on 16 stock markets. A rule that only fits India's past would fail elsewhere."""
from paths import LAB, ENG
import numpy as np,pandas as pd
CD=ENG+'/backtest/crash_data/'
rd=lambda f:pd.read_csv(CD+f+'.csv',parse_dates=['date']).set_index('date')['v'].dropna()
M={'India':'sensex','US':'spx','Germany':'dax','France':'fchi','UK':'ftse','Japan':'n225','Hong Kong':'hsi','Australia':'axjo','Brazil':'bvsp','Canada':'gsptsc','Indonesia':'jkse','Korea':'ks11','Mexico':'mxx','China':'shanghai','Taiwan':'twii','US small':'rut'}
irx=rd('irx')/100
def sig(p):
    r=p.pct_change(); me=~pd.Series(p.index.to_period('M'),index=p.index).duplicated(keep='last'); mon=lambda s:s.where(me).ffill().fillna(1)
    m2,m5=p.rolling(200).mean(),p.rolling(50).mean(); f5=p/p.shift(5)-1; cr=(f5<=-.07).rolling(20,min_periods=1).max()
    H={}
    H['Hold']=p*0+1.
    H['10-month average (Faber)']=mon((p>p.rolling(210).mean()).astype(float).where(p.rolling(210).mean().notna(),1))
    H['12-month return > 0']=mon((p>p.shift(252)).astype(float).where(p.shift(252).notna(),1))
    H['50 over 200-day average']=(m5>m2).astype(float).where(m2.notna(),1)
    H['Trend blend (1 to 12 months)']=mon(sum((p>p.shift(21*k)).astype(float).where(p.shift(21*k).notna(),1) for k in(1,3,6,9,12))/5)
    H['Crash rule: -7% in 5 days, 20 days out']=1-cr
    H['Volatility target 15%']=(.15/(r.rolling(21).std()*252**.5)).clip(upper=1).fillna(1)
    o=[];s=1.;pk=p.iloc[0]
    for a,b in zip(p.values,m2.values):     # the peak restarts after each re-entry
        if s:
            pk=max(pk,a)
            if a<=.9*pk: s=0.
        elif a>b: s=1.;pk=a
        o.append(s)
    H['Out at -10%, back above 200-day']=pd.Series(o,index=p.index)
    return H
rows=[]
for n,f in M.items():
    p=rd(f); p=p[p.index>='1990-01-01']; p=p[~p.index.duplicated()]; r=p.pct_change().fillna(0).clip(-.25,.25)+.025/252; c=irx.reindex(p.index,method='ffill').clip(lower=0).fillna(.03)/252
    for k,w in sig(p).items():
        w=w.shift(1).fillna(1); x=w*r+(1-w)*c-w.diff().abs().fillna(0)*.002; v=(1+x).cumprod(); y=(p.index[-1]-p.index[0]).days/365.25
        rows.append((n,k,100*(v.iloc[-1]**(1/y)-1),100*(v/v.cummax()-1).min(),(x-c).mean()/x.std()*252**.5,w.diff().abs().sum()/2/y,100*(1-w.mean())))
D=pd.DataFrame(rows,columns=['m','rule','cagr','dd','sh','trips','out']); h=D[D.rule=='Hold'].set_index('m')
print('hold median',h.cagr.median().round(1),h.dd.median().round(1),h.sh.median().round(2))
for k,g in D.groupby('rule',sort=False):
    g=g.set_index('m'); a=g.cagr-h.cagr; b=g.dd-h.dd; print(f"{k:42s} return {g.cagr.median():5.1f} (vs hold {a.median():+.1f}, better in {(a>0).sum():2d}/16) worst fall {g.dd.median():6.1f} ({b.median():+.1f}, smaller in {(b>0).sum():2d}/16) sharpe {g.sh.median():.2f} (better {(g.sh>h.sh).sum():2d}/16) trips/yr {g.trips.median():.1f} out {g.out.median():.0f}% | India {g.cagr['India']:.1f} {g.dd['India']:.0f}")
D.to_csv(LAB+'/world.csv',index=False)
