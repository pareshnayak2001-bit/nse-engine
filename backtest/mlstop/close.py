"""Closer exits (PARESH, 1 Jan 2027: the exit line looked too far away). Versions fixed before any result was seen.
Friday = looked at on the week's last close and sold there, as the live rule. Daily = looked at every close, sold at the next open."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fast; from fast import *; import closesim
def strend(h,l,c,n,mult):       # returns up-state and the active line (same rules as the live weekly one)
    N=len(c); p=np.vstack([np.full((1,c.shape[1]),np.nan),c[:-1]]); t=np.fmax(h-l,np.fmax(abs(h-p),abs(l-p))); a=pd.DataFrame(t).ewm(alpha=1/n,adjust=False,min_periods=n).mean().to_numpy()
    u=(h+l)/2+mult*a; f=(h+l)/2-mult*a; s=np.ones(c.shape,bool)
    for w in range(1,N):
        u[w]=np.where(np.isnan(u[w-1])|(u[w]<u[w-1])|(c[w-1]>u[w-1]),u[w],u[w-1]); f[w]=np.where(np.isnan(f[w-1])|(f[w]>f[w-1])|(c[w-1]<f[w-1]),f[w],f[w-1])
        s[w]=np.where(np.isnan(c[w])|np.isnan(a[w]),s[w-1],np.where(s[w-1],~(c[w]<f[w]),c[w]>u[w]))
    return s,np.where(s,f,np.nan)
W,Dl={}, {}
def weekly(n,m): s,f=strend(wh,wl,wc,n,m); o=np.zeros((nD,nS),bool); o[last]=~s[wi[last]]; return o,f[wi]
def daily(n,m):
    h,l,c=[df(a).ffill(limit=5).to_numpy() for a in (H,Lw,C)]; s,f=strend(h,l,c,n,m); return ~s&np.isfinite(C),f
Z0=np.zeros_like(ST); AL=np.ones(nD,bool)
def V1(s,tr=0.,fri=True): return dict(ST=s,FP=C,OK=OC,TR=tr,CHK=last if fri else AL,NX=not fri)
def Vd(s): q=late(s); return dict(ST=q,FP=np.where(q,Of,C),OK=np.where(q,OD,OC),TR=0.,CHK=AL,NX=False)
X={}; GAP={}
X['LIVE: weekly SuperTrend 10,3']=V1(ST); GAP['LIVE: weekly SuperTrend 10,3']=weekly(10,3)[1]
for n,m in((10,2.5),(10,2),(10,1.5),(7,2),(10,4)): k=f'Weekly SuperTrend {n},{m}'; s,f=weekly(n,m); X[k]=V1(s); GAP[k]=f
for n,m in((10,3),(10,5),(20,7)): k=f'Daily SuperTrend {n},{m}'; s,f=daily(n,m); X[k]=Vd(s); GAP[k]=f
for t in(.10,.15,.20,.25,.30): X[f'Trailing stop {t:.0%}, daily']=V1(Z0,t,False)
for t in(.15,.20,.25): X[f'Trailing stop {t:.0%}, Fridays']=V1(Z0,t)
for t in(.15,.20,.25,.30): X[f'LIVE line, never more than {t:.0%} below the peak, Fridays']=V1(ST,t)
X['No exit between rebalances']=V1(Z0)
LOG=[None]
def use(v):
    def f(C_,ST_,*a): LOG[0]=np.full((20000,3),np.nan); return closesim.simclose(Of,OD,v['TR'],v['CHK'],v['NX'],LOG[0],v['FP'],v['OK'],C_,v['ST'],*a)
    r.simulate=f
Cl=df(C).ffill(limit=70).to_numpy()
def after(L):
    L=L[np.isfinite(L[:,0])]; d=L[:,0].astype(int); j=L[:,1].astype(int); k=d+63<nD; d,j,x=d[k],j[k],L[k,2]; return np.c_[Cl[d+21,j]/x-1,Cl[d+63,j]/x-1]
if __name__=='__main__':
    R=topk(score('mid')); rows=[]; navs={}; ex=[]
    for k,v in X.items():
        use(v); o={}; A=[]
        for q in(0,5,10,15): o[q]=book(R,q); A.append(after(LOG[0]))
        n=[(o[a][0]+o[b][0])/2 for a,b in((0,10),(5,15))]; a=pd.DataFrame([st1(x) for x in n]).mean().to_dict(); y=(nD-START)/250
        a.update(v=k,win=sum(x[2] for x in o.values())/sum(x[1] for x in o.values()),trades=sum(x[1] for x in o.values())/4/y); rows.append(a); navs[k]=np.mean(n,0)
        A=np.vstack(A); ex.append(f'| {k} | {len(A)/4/y:.1f} | '+(f'{100*np.nanmean(A[:,0]>0):.0f}% | {100*np.nanmean(A[:,1]>0):.0f}% | {100*np.nanmean(A[:,1]):+.1f}% |' if len(A) else '| | |'))
    out=[table(rows),'| Exit | sales a year (10 shares) | higher a month later | higher 3 months later | average 3 months later |','|---|---|---|---|---|',*ex]
    M=pd.DataFrame(navs,index=dates)[START:].resample('ME').last().apply(np.log).diff().dropna(); rng=np.random.default_rng(0); n=len(M); b0=list(X)[0]; out.append('')
    for k in list(X)[1:]:
        d=(M[k]-M[b0]).to_numpy(); b=[d[(rng.integers(0,n,n//12+1)[:,None]+np.arange(12)).ravel()[:n]%n].mean()*12 for _ in range(2000)]; out.append(f'- {k}: {100*d.mean()*12:+.1f} log pts/yr vs LIVE, 90% range {100*np.quantile(b,.05):+.1f} to {100*np.quantile(b,.95):+.1f}')
    # how far the line sits below the price for shares in the top 20 on signal days
    out+=['','| Line | fall needed to reach it: median | nearest tenth | furthest tenth | 27% or more away |','|---|---|---|---|---|']
    g=[d for d in SIG[0] if d>=START and ix[d]>=0]; dd=np.repeat(g,20); jj=R[ix[g]][:,:20].ravel(); q=jj>=0; dd,jj=dd[q],jj[q]
    for k,f in GAP.items():
        z=1-f[dd,jj]/C[dd,jj]; z=z[np.isfinite(z)]; out.append(f'| {k} | {100*np.median(z):.0f}% | {100*np.quantile(z,.1):.0f}% | {100*np.quantile(z,.9):.0f}% | {100*np.mean(z>=.27):.0f}% |')
    s='\n'.join(out); print(s); open('results/close_mid.md','w').write(s+'\n')
