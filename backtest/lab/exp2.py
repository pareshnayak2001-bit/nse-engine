"""Stage 2: how the live MID 10 ranking is run (size, buffer, sleeves, market rule, volatility targeting, gold), 2000-2026."""
import pickle; from run import *
from joblib import Parallel,delayed
m=uni('mid'); LS=np.where(trend(m),live(m),np.nan); mv=np.isfinite(LS)
cash,gret=K['cash'],K['gret']; br=K['br200']; crash=K['crash']
two=np.where(br<25,0.,np.where(br<40,.5,1.)); two[np.isnan(br)]=1
def G(e): return np.where(e<1,gret,cash)
N50=pd.Series(K['N'],index=dates); wk=N50.resample('W-FRI').last()
base=ev('LIVE MID 10 (breadth + crash rule, gold)',LS); R=[base]
def add(n,s=LS,**k): R.append(ev(n,s,**k)); R[-1]['grp']=GR
GR='rule'
add('no market rule',expo=np.ones(nD),GROW=cash); add('breadth only (no crash rule)',expo=two,GROW=G(two)); add('live rule, cash instead of gold',GROW=cash)
e=np.where(crash,0.,1.); add('crash rule only',expo=e,GROW=G(e))
for w in (100,200):
    e=np.where(K['N']<pd.Series(K['N']).rolling(w).mean().to_numpy(),0.,1.); add(f'NIFTY below {w}-day avg: all gold',expo=e,GROW=G(e))
# NIFTY weekly SuperTrend on closes (10,3)
c_=wk.to_numpy(); tr=np.abs(np.diff(c_,prepend=c_[0])); atr=pd.Series(tr).ewm(alpha=.1,adjust=False).mean().to_numpy()*1.6; up=np.ones(len(c_),bool); fu=c_+3*atr; fl=c_-3*atr
for i in range(1,len(c_)):
    fu[i]=fu[i] if fu[i]<fu[i-1] or c_[i-1]>fu[i-1] else fu[i-1]; fl[i]=fl[i] if fl[i]>fl[i-1] or c_[i-1]<fl[i-1] else fl[i-1]
    up[i]=(c_[i]>=fl[i]) if up[i-1] else (c_[i]>fu[i])
e=pd.Series(np.where(up,1.,0.),index=wk.index).reindex(dates,method='ffill').fillna(1).to_numpy(); add('NIFTY weekly SuperTrend down: all gold',expo=e,GROW=G(e))
GR='volatility scaling'
nv=pair(LS,expo=np.ones(nD),GROW=cash,tax=False)[0]; r=pd.Series(np.mean([n for n in nv],0)).pct_change()
for win in (21,63,126):
    vol=(r.rolling(win).std()*250**.5).to_numpy()
    for tg in (.18,.22,.27):
        k=np.clip(tg/vol,0,1); k[np.isnan(k)]=1; k=np.round(k*4)/4      # quarter steps
        last=1.; h=np.empty(nD); sset=set(np.concatenate(list(SIG.values())))
        for d in range(nD):
            if d in sset: last=k[d]
            h[d]=last
        e=K['expo']*h; add(f'live x vol target {tg:.0%} ({win}d), rest gold',expo=e,GROW=G(e),flips=True)
GR='size and buffer'
for N in (5,8,10,12,15,20,30):
    for b in (1.5,2,3):
        if (N,b)!=(10,2): add(f'{N} stocks, keep while top {int(N*b)}',N=N,keep=int(N*b))
GR='execution'
add('no SuperTrend exit',useST=False); add('band 0%',band=.0); add('band 50%',band=.5); add('every 2nd month',every=2); add('quarterly',every=3); add('costs x2',cm=2)
iv=np.where(np.isfinite(F['vol']),1/np.maximum(F['vol'],.1),1); add('inverse-volatility weights',W=iv)
GR='universe'
for u in ('midsmall','top250','large','all500'):
    mm=uni(u); add('live rank on '+u,np.where(trend(mm),live(mm),np.nan))
GR='filters'
add('no trend filter',np.where(m,live(m),np.nan))
for q in (.7,.8,1.): add(f'volatility cut keep {q:.0%}',np.where(trend(m,volq=q),live(m),np.nan))
for h in (.6,.85,.9,.95): add(f'within {1-h:.0%} of high',np.where(trend(m,near=h),live(m),np.nan))
pickle.dump(R,open('exp2.pkl','wb')); D=pd.DataFrame(R).drop(columns='_nav'); D.to_csv('exp2.csv',index=False)
print(D[['grp','v','cagr','old','new','00-06','07-12','13-19','20-26','dd','dd_new','wy','sharpe','win']].round(3).to_string(index=False))
