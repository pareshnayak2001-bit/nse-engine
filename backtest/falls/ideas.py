"""Every version in RULES.md as (ranking, simulator settings)."""
from lib import *
M0=topk(live_rank('mid')); top50=topk(live_rank('midsmall'),50)
Cf=pd.DataFrame(C).ffill(limit=5); br=K['br200']
def steps(a,b,crash=True):
    e=np.where(br<b,0.,np.where(br<a,.5,1.)); e[np.isnan(br)]=1; return np.where(K['crash'],0.,e)
def hold_last(sig):                                    # signal known only on signal days -> carried forward
    x=np.full(nD,np.nan); x[sd]=sig; return pd.Series(x).ffill().to_numpy()
# leaders' health, every day: today's share of the latest top-50 list above its own 50-day average, 5-day average
ma50=Cf.rolling(50,min_periods=45).mean().to_numpy(); ab=Cf.to_numpy()>ma50; h=np.full(nD,np.nan); row=-1
for d in range(nD):
    if ix[d]>=0: row=ix[d]
    if row>=0:
        j=top50[row]; j=j[j>=0]
        if len(j)>=10: h[d]=100*ab[d,j].mean()
health=pd.Series(h).rolling(5,min_periods=3).mean().to_numpy()
def health_e(x):                                       # half out under x, back in over x+10
    e=np.ones(nD); o=False
    for d in range(nD):
        if np.isfinite(health[d]): o=health[d]<(x+10 if o else x)
        e[d]=.5 if o else 1.
    return np.minimum(E0,e)
mi=pd.read_csv(ENG+'/backtest/crash_data/midcap_nse.csv',parse_dates=['date']).set_index('date')['v'].dropna(); ew=pd.Series(np.cumprod(1+np.load(LAB+'/ctx.npz')['mkt']),dates)
mi=mi.reindex(mi.index.union(dates)).ffill().reindex(dates); k0=int(np.nonzero(mi.notna())[0][0]); mi=mi.to_numpy().copy(); mi[:k0]=ew.to_numpy()[:k0]*mi[k0]/ew.iloc[k0]; mi=pd.Series(mi)
def mid200():
    m=(mi/mi.rolling(200,min_periods=180).mean()-1).to_numpy(); e=np.ones(nD); o=False
    for d in range(nD):
        if np.isfinite(m[d]): o=m[d]<(.02 if o else -.0)
        e[d]=.5 if o else 1.
    return np.minimum(E0,e)
def own(nav,start,kind):
    """Exposure from the live book's own past value; known at the close, traded the next day."""
    s=pd.Series(nav); e=np.ones(nD)
    if kind=='vol':
        v=s.pct_change().rolling(126,min_periods=100).std().to_numpy().copy(); v[:start+100]=np.nan; avg=pd.Series(v).expanding(60).mean().to_numpy(); x=np.clip(avg/v,0,1); x=np.where(np.isfinite(x),np.round(x*4)/4,1.); on=np.isin(np.arange(nD),np.concatenate([SIG[q] for q in OFF])); last=1.
        for d in range(nD):
            if on[d]: last=x[d]
            e[d]=last
    else:
        m=s.rolling(kind,min_periods=kind).mean().to_numpy(); g=s.to_numpy()/m-1; o=False
        for d in range(start+kind,nD): o=g[d]<(.02 if o else 0.); e[d]=.5 if o else 1.
    return np.minimum(E0,e)
def calm(u,q): return live_rank(u,volq=1-q)
def lowbeta(u,q):
    m=U[u]; b=np.where(m,F['beta'],np.nan); return live_rank(u,extra=F['beta']<=np.nanquantile(b,1-q,axis=1)[:,None])
LR=np.log(Cf).diff().clip(-.25,.25).to_numpy()
def spread(R,cut,deep=40):
    """Walk down the list; a share is passed over when its average 126-day correlation with those already chosen is above the cut."""
    O_=-np.ones_like(R)
    for i,d in enumerate(sd):
        j=R[i][:deep]; j=j[j>=0]
        if len(j)<2: O_[i,:len(j)]=j; continue
        x=np.nan_to_num(LR[d-125:d+1,j]); c=np.corrcoef(x.T); a=[0]; skip=[]
        for z in range(1,len(j)): (a if np.nanmean(c[z,a[:20]])<=cut else skip).append(z)
        o=j[a+skip]; O_[i,:len(o)]=o
    return O_
def versions(u,R0,base_nav,start):
    fx=lambda s:topk(s) 
    V={'LIVE':(R0,{}),'15 shares':(R0,dict(N=15)),'20 shares':(R0,dict(N=20)),
     'Breadth 45/30':(R0,dict(e=steps(45,30))),'Breadth 50/35':(R0,dict(e=steps(50,35))),'Breadth 60/40':(R0,dict(e=steps(60,40)))}
    for x in(30,40,50): V[f"Leaders' health under {x}%: half out"]=(R0,dict(e=health_e(x)))
    V['Midcap index under 200-day average: half out']=(R0,dict(e=mid200())); V['Idle money half gold half cash']=(R0,dict(idle=.5))
    V['Own swings above their average: smaller']=(R0,dict(e=own(base_nav,start,'vol')))
    for k in(100,200): V[f'Book under its own {k}-day average: half out']=(R0,dict(e=own(base_nav,start,k)))
    for c in(.45,.35): V[f'Skip look-alike shares (correlation over {c})']=(spread(R0,c),{})
    return V
def mid_versions(start):
    b=four(M0,start); V=versions('mid',M0,sum(b.values())/4,start)
    for q in(.2,.3,.5): V[f'Skip the most volatile {int(q*100)}%']=(topk(calm('mid',q)),{})
    for q in(.2,.3): V[f'Skip the highest-beta {int(q*100)}%']=(topk(lowbeta('mid',q)),{})
    return V
