"""Test 2: shares that pass, 5% each (most 4), taken from the 50/50 split and returned to it when sold."""
import pickle,sys,numpy as np,pandas as pd
from test import st_down
ds,P,DN=pickle.load(open('/tmp/w/P.pkl','rb')); R=pd.read_pickle('/tmp/w/R.pkl')
N=pd.read_csv('../results/crashtest_nav.csv',index_col=0,parse_dates=True); SP=N['split'].reindex(ds).ffill().to_numpy(); T0=int(np.searchsorted(ds,pd.Timestamp('2016-07-01')))
wk=pd.Series(range(len(ds)),index=ds).groupby(ds.to_period('W-FRI')).max().to_numpy(); WK=set(wk)
AGE0={s:int(d-a) for s,d,a in R[['s','d','age']].drop_duplicates('s').values}
def sim(mask,slot=.05,mx=4,drop=(),skip=None,cost=.003,delay=1,shift=0):
    X=R[mask&~R.s.isin(drop)]; 
    if skip is not None: X=X[~X.s.isin(skip)]
    by={int(d):list(g.sort_values('sc',ascending=False).s) for d,g in X.groupby('d')}
    core=1.; pos={}; nav=np.ones(len(ds)); tr=[]; gain=0.; todo=[]; occ=0
    for d in range(T0,len(ds)):
        if d>T0: core*=SP[d]/SP[d-1]
        for when,sells,buys in [x for x in todo if x[0]==d]:
            for s in sells:
                if s in pos: u,c=pos.pop(s); v=u*P[s][d]*(1-cost); core+=v; gain+=v-c; tr.append((s,v/c-1,v-c))
            tot=core+sum(u*P[s][d] for s,(u,c) in pos.items())
            for s in buys:
                if s not in pos and len(pos)<mx and P[s][d]>0: a=slot*tot; core-=a; pos[s]=(a*(1-cost)/P[s][d],a)
        if d in WK:
            sells=[s for s in pos if DN[s][d] or d-AGE0[s]>250]; keep=len(pos)-len(sells)
            buys=[s for s in by.get(d,[]) if s not in pos and not DN[s][d]][:mx-keep]
            todo=[x for x in todo if x[0]>d]+[(d+delay,sells,buys)]
        if ds[d].month==4 and ds[d-1].month==3:
            if gain>0: core-=.2*gain; gain=0.
        nav[d]=core+sum(u*P[s][d] for s,(u,c) in pos.items()); occ+=len(pos)
    return pd.Series(nav[T0:],index=ds[T0:]),tr,occ/(len(ds)-T0)
def st(n):
    f=lambda x:100*((x.iloc[-1]/x.iloc[0])**(365.25/(x.index[-1]-x.index[0]).days)-1)
    return [round(float(v),1) for v in(f(n),f(n[:'2020']),f(n['2021':]),100*(n/n.cummax()-1).min())]
M={'BOTH':R.S&R.G,'STRENGTH':R.S,'GOOD BUSINESS':R.G}
if __name__=='__main__':
    b=pd.Series(SP[T0:]/SP[T0],index=ds[T0:]); print('50/50 split        ',st(b),'(a year, to 2020, 2021 on, worst fall)')
    for k,m in M.items():
        n,tr,o=sim(m); T=pd.DataFrame(tr,columns=['s','r','v']); best=T.groupby('s').v.sum().idxmax()
        print(f'+ {k:16}',st(n),f'trades {len(T)} win {100*(T.r>0).mean():.0f}% avg {100*T.r.mean():.1f}% held {o:.1f} | without {best}:',st(sim(m,drop=(best,))[0]))
    rng=np.random.default_rng(1); S=R.s.unique(); m=M['BOTH']; z=[st(sim(m,skip=set(rng.choice(S,int(.15*len(S)),replace=False)))[0]) for _ in range(16)]
    print('BOTH, 15% of shares left out x16: mean',np.mean(z,0).round(1),'ahead of split',sum(x[0]>st(b)[0] for x in z),'both halves',sum(x[1]>st(b)[1] and x[2]>st(b)[2] for x in z))
    print('BOTH bought 5 days later',st(sim(m,delay=5)[0]) ,'double cost',st(sim(m,cost=.006)[0]))
    n,tr,o=sim(m); T=pd.DataFrame(tr,columns=['s','r','v']).sort_values('v'); print(T.head(6).round(3).to_string(),'\n',T.tail(8).round(3).to_string())
