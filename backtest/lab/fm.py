"""Factor test that does not depend on picking a top 8: every month 2000-2026, all ~400 stocks of rank 101-500, regress next month's return
on each stock's rank (0-1) in each reading (Fama-MacBeth). t is Newey-West (3 lags). Published factors must clear t = 3 (Harvey, Liu, Zhu 2016)."""
from paths import LAB, ENG
from run import *
s=SIG[0]; s=s[(s>=START)&(ix[s]>=0)]; Cf=pd.DataFrame(C).ffill(limit=60).to_numpy()
def nw(x,L=3):
    x=x[np.isfinite(x)]; n=len(x); e=x-x.mean(); v=(e*e).mean()+2*sum((1-l/(L+1))*(e[l:]*e[:-l]).mean() for l in range(1,L+1)); return x.mean(),x.mean()/np.sqrt(v/n)
fac={'momentum (6+12m / risk)':lambda m:live(m),'holders in profit':lambda m:F['vwap'],'volatility':lambda m:F['vol'],'beta':lambda m:F['beta'],'1-month return':lambda m:F['r21'],'size (traded value)':lambda m:F['adv'],'near 52w high':lambda m:F['hi'],'residual momentum':lambda m:F['resir'],'above 200-day avg':lambda m:F['C']/F['ma200']}
fac={k:f for k,f in fac.items()}
era=[('2000-12',2000,2012),('2013-26',2013,2026),('all',2000,2026)]
for u in ('midsmall','mid','all500'):
    m=uni(u); print('\n##',u); RK={}
    for k,f in fac.items():
        try: RK[k]=pr(f(m),m)
        except KeyError as e: print('no',k,e)
    def ret(i):
        a=s[i]+1; b=(s[i+1]+1) if i+1<len(s) else nD-1
        r=Cf[b]/Cf[a]-1; return np.where(C[a]>0,r,np.nan)
    Y=[ret(i) for i in range(len(s)-1)]; ys=dates[s[:-1]].year.to_numpy()
    def fm(ks,filt=None):
        B=[]
        for i,y_ in enumerate(Y):
            X=np.stack([RK[k][ix[s[i]]] for k in ks],1); ok=np.isfinite(X).all(1)&np.isfinite(y_)
            if filt is not None: ok&=filt[ix[s[i]]]
            if ok.sum()<30: B.append([np.nan]*len(ks)); continue
            yy=np.clip(y_[ok],-1,1.5); A=np.c_[np.ones(ok.sum()),X[ok]-.5]; B.append(np.linalg.lstsq(A,yy,rcond=None)[0][1:])
        return np.array(B)
    def show(t,ks,B):
        for j,k in enumerate(ks):
            print(t.ljust(12),k.ljust(26),'  '.join(f"{n}: {100*nw(B[(ys>=a)&(ys<=b),j])[0]:+.2f}%/mo t={nw(B[(ys>=a)&(ys<=b),j])[1]:.1f}" for n,a,b in era))
    for k in RK: show('alone',[k],fm([k]))
    k2=['momentum (6+12m / risk)','holders in profit']; show('together',k2,fm(k2)); show('uptrend only',k2,fm(k2,trend(m)))
    k3=k2+[k for k in RK if k in('volatility','beta','1-month return','size (traded value)')]; show('all controls',k3,fm(k3))
