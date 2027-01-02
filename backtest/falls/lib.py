"""Falls study: the lab simulator with gold bought a day after the signal, four start-day pairs, and the yearly-reset mixer."""
import os,sys; H_=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H_+'/../lab')
import run as r; from run import *
BADS=['AURUM','SUVEN','GFLLIMITED','MIRZAINT','KESORAMIND','FEL','YESBANK']; bad=np.isin(syms.astype(str),BADS)
A0=int(np.searchsorted(dates.values,np.datetime64('2017-01-01'))); D64=lambda s:np.datetime64(s); I=lambda s:min(int(np.searchsorted(dates.values,D64(s))),nD)
U={}
for u in('mid','midsmall'): U[u]=uni(u); U[u][:,bad]=False
E0=K['expo'].copy(); GR,CS=K['gret'],K['cash']
def grow(e,idle=1.): x=np.r_[1.,1.,e[:-2]]; return np.where(x<1,idle*GR+(1-idle)*CS,CS)
def sw(e): x=np.r_[0,np.abs(np.diff(e))]; x=np.r_[0,x[:-1]]; return np.cumprod(1-x*.003)
def bk(R,q,start,e=None,idle=1.,N=10,keep=None):
    """One book from one start day, in rupees per rupee."""
    e=E0 if e is None else e; n=book(R,q,N=N,keep=keep or 2*N,expo=e,GROW=grow(e,idle),start=start)[0]; s=sw(e); return n*s/s[start]
OFF=(0,5,10,15)
def four(R,start,**k): return {q:bk(R,q,start,**k) for q in OFF}
MP=((0,10),(5,15))
def live_rank(u,volq=.9,extra=None):
    m=U[u]; t=trend(m,volq=volq)
    if extra is not None: t=t&extra
    return np.where(t,live(m),np.nan)
def mix(L,w,start):
    """Reset to the weights each April; 0.3% a side and 12.5% tax on half of what is moved."""
    w=np.array(w,float); c=w.copy(); out=np.ones(nD); G=[x/np.r_[x[0],x[:-1]] for x in L]
    for d in range(start+1,nD):
        c=c*[g[d] for g in G]
        if aprl[d]:
            t=c.sum(); mv=np.abs(c-w*t).sum()/2; t-=mv*(.006+.125*.5); c=w*t
        out[d]=c.sum()
    return out
def cg(n,a,b,start): i=max(I(a)-1,start); j=I(b)-1; return 100*((n[j]/n[i])**(365.25/(cday[j]-cday[i]))-1)
def dd(n,a,b,start): x=n[max(I(a)-1,start):I(b)]; return 100*(x/np.maximum.accumulate(x)-1).min()
def deep3(n,start):
    """Average of the three deepest separate falls."""
    x=n[start:]; p=np.maximum.accumulate(x); z=x/p-1; o=[]; k=np.r_[True,z[1:]==0]; g=np.cumsum(z==0); return 100*pd.Series(z).groupby(g).min().nsmallest(3).mean()
def yrs(n,start): y=pd.Series(n[start:],dates[start:]).resample('YE').last(); return 100*(y/y.shift(1).fillna(1)-1)
