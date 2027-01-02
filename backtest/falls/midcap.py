"""Neighbours of 'half out while the midcap index is under its 200-day average', MID 10 2000-2026 and the 50/50 split 2017-2026 (when split.py's data is there)."""
import sys; from lib import *; import ideas; from ideas import M0,mi
ew=pd.Series(np.cumprod(1+np.load(LAB+'/ctx.npz')['mkt'])); N=pd.Series(K['N'])
def rule(ix_,k,cut=0.,back=.02,lv=.5):
    m=(ix_/ix_.rolling(k,min_periods=int(k*.9)).mean()-1).to_numpy(); e=np.ones(nD); o=False
    for d in range(nD):
        if np.isfinite(m[d]): o=m[d]<(back if o else cut)
        e[d]=lv if o else 1.
    return np.minimum(E0,e)
V={'LIVE':E0}
for k in(50,100,125,150,175,200,225,250,300): V[f'midcap index {k}d']=rule(mi,k)
for c_,b_ in((0,0),(0,.05),(-.02,.02),(-.03,0),(-.05,0)): V[f'200d, out {c_:+.0%} back {b_:+.0%}']=rule(mi,200,c_,b_)
for l in(0,.25,.75): V[f'200d, keep {l:.0%}']=rule(mi,200,lv=l)
V['500 shares, equal weight 200d']=rule(ew,200); V['NIFTY 50 200d']=rule(N,200)
if __name__=='__main__':
    S0=START; P=[('2000-01-01','2009-01-01'),('2009-01-01','2017-01-01'),('2017-01-01','2027-01-02')]
    for n,e in V.items():
        b=four(M0,S0,e=e); v=[(b[p]+b[q])/2 for p,q in MP]; f=lambda fn,*a:np.mean([fn(x,*a,S0) for x in v]); print(f'{n:32s}',f"{f(cg,'2000-01-01','2027-01-02'):.1f} {f(dd,'2000-01-01','2027-01-02'):.1f} |",' | '.join(f'{f(cg,*p):.1f} {f(dd,*p):.1f}' for p in P),f'| deep3 {np.mean([deep3(x,S0) for x in v]):.1f} flips/yr {(np.diff(e[S0:])!=0).sum()/27:.1f}',flush=True)
