"""Neighbours of 'half out while the book is under its own average' on MID 10, 2000-2026."""
from lib import *; import ideas; from ideas import M0
S0=START; b=four(M0,S0); base=sum(b.values())/4; P=[('2000-01-01','2009-01-01'),('2009-01-01','2017-01-01'),('2017-01-01','2027-01-02')]; G=np.cumprod(GR)
def e_(k,cut,back,lv): 
    s=pd.Series(base); g=(s/s.rolling(k,min_periods=k).mean()-1).to_numpy(); e=np.ones(nD); o=False
    for d in range(S0+k,nD): o=g[d]<(back if o else cut); e[d]=lv if o else 1.
    return e
def rep(n,e):
    b2=four(M0,S0,e=np.minimum(E0,e)); v=[(b2[p]+b2[q])/2 for p,q in MP]; f=lambda fn,*a:np.mean([fn(x,*a,S0) for x in v]); fl=(np.diff(np.minimum(E0,e)[S0:])!=0).sum()/27
    print(f'{n:38s}',f"{f(cg,'2000-01-01','2027-01-02'):.1f} {f(dd,'2000-01-01','2027-01-02'):.1f} |",' | '.join(f'{f(cg,*p):.1f} {f(dd,*p):.1f}' for p in P),f'| deep3 {np.mean([deep3(x,S0) for x in v]):.1f} flips/yr {fl:.1f}',flush=True)
rep('live',np.ones(nD))
for k in (50,75,100,125,150,175,200,225,250,300): rep(f'own avg {k}d half out',e_(k,0,.02,.5))
for c_,bk_ in ((0,0),(0,.05),(-.03,0),(-.05,0),(-.02,.02)): rep(f'200d cut {c_} back {bk_}',e_(200,c_,bk_,.5))
for lv in(0,.25,.75): rep(f'200d keep {lv}',e_(200,0,.02,lv))
