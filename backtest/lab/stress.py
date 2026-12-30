from run import *
m2=uni('midsmall'); m1=uni('mid')
def S(m,w): return np.where(trend(m),pr(live(m),m)+w*pr(F['vwap'],m),np.nan)
L_=np.where(trend(m1),live(m1),np.nan); NEW=S(m2,1)
def row(n,s,**k): r=ev(n,s,**k); r['18+']=np.mean([seg(x,'2018-01-01','2027-01-01') for x in [r['_nav']]]); return r
W8=dict(N=8,keep=24)
R=[row('LIVE MID 10',L_),row('NEW: mid+small, momentum + holders-in-profit, top 8 keep 24',NEW,**W8)]
for c in(2,3): R+=[row(f'LIVE costs x{c}',L_,cm=c),row(f'NEW costs x{c}',NEW,cm=c,**W8)]
import run
run.C=np.vstack([C[1:],C[-1:]]);
R+=[row('LIVE filled 1 day later',L_),row('NEW filled 1 day later',NEW,**W8)]; run.C=C
for w in(.25,.5,2): R.append(row(f'NEW, VWAP weight {w}',S(m2,w),**W8))
for N,k in((6,18),(7,21),(9,27),(10,30),(12,36)): R.append(row(f'NEW {N}/{k}',NEW,N=N,keep=k))
ex=np.where(F['adv']>=1e8*np.where(yr[sd]>=2013,1,0)[:,None],NEW,np.nan); R.append(row('NEW, only >= Rs 10 Cr/day (2013+)',ex,**W8))
R.append(row('NEW no market rule',NEW,expo=np.ones(nD),GROW=K['cash'],**W8)); R.append(row('NEW no tax',NEW,tax=False,**W8)); R.append(row('LIVE no tax',L_,tax=False))
print(pd.DataFrame(R)[['v','cagr','old','new','18+','00-06','07-12','13-19','20-26','dd','dd_new','wy','sharpe','win','trades']].round(3).to_string(index=False))
a,b=R[0]['_nav'],R[1]['_nav']; Y=pd.DataFrame({'live':a[START:],'new':b[START:],'nifty':K['N'][START:]},index=dates[START:]).resample('YE').last(); Y=Y.pct_change(); Y.index=Y.index.year; print((100*Y).round(0).T.to_string())
d=pd.DataFrame({'a':a,'b':b},index=dates)[START:].pct_change(); print('daily corr',d.corr().iloc[0,1])
mix=pd.Series(np.cumprod(1+d.mean(axis=1).fillna(0)),index=d.index); print('50/50',(mix.iloc[-1]/mix.iloc[0])**(365.25/(mix.index[-1]-mix.index[0]).days)-1,(mix/mix.cummax()-1).min())
# rolling 3-year wins
q=pd.DataFrame({'a':a,'b':b},index=dates)[START:].resample('ME').last(); z=np.log(q).diff(36).dropna(); print('3-yr windows new ahead',(z.b>z.a).mean(),'1-yr',(lambda z:(z.b>z.a).mean())(np.log(q).diff(12).dropna()))
sc=NEW[-1]; o=np.argsort(-np.nan_to_num(sc,nan=-9))[:12]; print(dates[sd[-1]],[(syms[i],int(rank[-1,i])) for i in o]); sl=L_[-1]; print([syms[i] for i in np.argsort(-np.nan_to_num(sl,nan=-9))[:12]])
