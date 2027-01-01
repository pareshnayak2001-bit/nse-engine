"""MID 10 (live rule, lab copy) with the weekly SuperTrend exit swapped for the Adaptive ML Trailing Stop. Versions were written down before any result was seen."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import run as r; from run import *; import mlstop, pickle
t0=time.time(); H=P['H'][:,ks]; Lw=P['L'][:,ks]
wk=dates.to_period('W-FRI'); we=np.zeros(nD,bool); we[pd.Series(range(nD),index=dates).groupby(wk).max().to_numpy()]=True
def hold(s): return pd.DataFrame(np.where(s==0,np.nan,s)).ffill(limit=5).fillna(0).to_numpy()<0
def daily(**k): return hold(mlstop.state(H,Lw,C,**k))
def weekly_bars(**k):
    g=lambda a,f: getattr(pd.DataFrame(a,index=dates).groupby(wk),f)().to_numpy()
    s=hold(mlstop.state(g(H,'max'),g(Lw,'min'),g(C,'last'),**k)); o=np.zeros((nD,nS),bool); o[we]=s; return o
def flip(s): o=s.copy(); o[1:]&=~s[:-1]; return o
late=lambda s: np.vstack([np.zeros((1,nS),bool),s[:-1]])
ML=daily(); fri=we[:,None]
V={'LIVE: weekly SuperTrend, Friday close':ST,
 'No exit between rebalances':np.zeros_like(ST),
 'ML stop, any day the line is red':ML,
 'ML stop, only on the day it turns red':flip(ML),
 'ML stop, checked on Fridays only':ML&fri,
 'ML stop on weekly candles':weekly_bars(),
 'ML stop without the "AI" part':daily(w=0),
 'Sell if either says sell (Friday)':(ML&fri)|ST,
 'Sell only if both say sell (Friday)':(ML&fri)&ST}
R={'LIVE, sold next day':late(ST),'ML any day, sold next day':late(ML)}
for m in (1.5,2.,3.,4.,5.): R[f'ML any day, width {m}']=daily(mult=m)
for kw,n in ((dict(kl=10),'KAMA 10'),(dict(kl=40),'KAMA 40'),(dict(w=1.),'AI weight 1.0 (max)'),(dict(K=15),'15 neighbours'),(dict(fast=5),'fast 5')): R[f'ML any day, {n}']=daily(**kw)
np.savez_compressed(LAB+'/exits.npz',syms=syms,**{f'v{i}':np.packbits(v) for i,v in enumerate(V.values())},names=np.array(list(V)))
if __name__=='__main__':
    m=uni('mid'); m[:,np.isin(syms.astype(str),['AURUM','SUVEN','GFLLIMITED','MIRZAINT','KESORAMIND','FEL','YESBANK'])]=False   # bad split data
    sc=np.where(trend(m),live(m),np.nan); out=[]; navs={}
    for d_ in (V,R):
        rows=[]
        for k,s in d_.items():
            r.ST=s; e=ev(k,sc); navs[k]=e['_nav']; rows.append(e); print(k,f"{100*e['cagr']:.1f}",f'{time.time()-t0:.0f}s',flush=True)
        out.append(table(rows))
    pd.DataFrame(navs,index=dates)[START:].to_csv(LAB+'/mid_navs.csv')
    B=navs['LIVE: weekly SuperTrend, Friday close']; yl=lambda n:pd.Series(n[START:],index=dates[START:]).resample('YE').last().pct_change().dropna()
    y=pd.DataFrame({k:yl(v) for k,v in navs.items()}); y.index=y.index.year
    out.append('years ahead of LIVE: '+'; '.join(f"{k} {int((y[k]>y.iloc[:,0]).sum())}/{len(y)}" for k in y))
    # paired 12-month block bootstrap of monthly log returns
    M=pd.DataFrame(navs,index=dates)[START:].resample('ME').last().apply(np.log).diff().dropna(); rng=np.random.default_rng(0); n=len(M)
    for k in list(V)[1:]:
        d=(M[k]-M.iloc[:,0]).to_numpy(); b=[d[(rng.integers(0,n,n//12+1)[:,None]+np.arange(12)).ravel()[:n]%n].mean()*12 for _ in range(4000)]
        out.append(f'{k}: {100*d.mean()*12:+.1f} log pts/yr vs LIVE, 90% range {100*np.quantile(b,.05):+.1f} to {100*np.quantile(b,.95):+.1f}, chance better {np.mean(np.array(b)>0):.0%}')
    s='\n'.join(out); print(s); os.makedirs('results',exist_ok=True); open('results/mid.md','w').write(s+'\n')
