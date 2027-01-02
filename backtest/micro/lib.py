"""Live ranking and the lab's simulator with a free price floor and size range."""
import os,sys; H_=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H_+'/../lab')
from paths import LAB,ENG; import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore'); from sim import simulate
Z=np.load(LAB+'/micro.npz',allow_pickle=True); dates=pd.DatetimeIndex(Z['dates']); syms=Z['syms']; sd=Z['sd']; C=Z['C']; ST=Z['ST']; F={k[2:]:Z[k] for k in Z.files if k[:2]=='F_'}; RK={int(k[2:]):Z[k] for k in Z.files if k[:2]=='rk'}
K=dict(np.load(LAB+'/ctx.npz')); nD,nS=C.shape; ix=-np.ones(nD,int); ix[sd]=np.arange(len(sd)); yr=dates.year.to_numpy(); aprl=np.r_[False,(dates.month.to_numpy()[1:]==4)&(dates.month.to_numpy()[:-1]==3)]; cday=dates.values.astype('datetime64[D]').astype(int).astype(float)
cost=np.where(yr>=2013,.003,.005); mk=pd.Series(range(nD),index=dates); SIG=lambda k:mk.groupby([dates.year,dates.month]).nth(k).values.astype(int)
I=lambda s:min(int(np.searchsorted(dates.values,np.datetime64(s))),nD); S00,S17=I('2000-01-01'),I('2017-01-01'); E=K['expo']; OFF=(0,5,10,15); MP=((0,10),(5,15))
x_=np.r_[1.,1.,E[:-2]]; GROW=np.where(x_<1,K['gret'],K['cash']); q_=np.r_[0,0,np.abs(np.diff(E))[:-1]]; SW=np.cumprod(1-q_*.003)          # gold bought a day after the signal
def zs(a,m): a=np.where(m&np.isfinite(a),a,np.nan); return (a-np.nanmean(a,1)[:,None])/np.nanstd(a,1)[:,None]
FL=Z['FL'][:,None]                                            # 'Rs 1 Cr a day' scaled back before 2013, as in the lab
def score(lo,hi,pmin=50,pmax=None,cr=5,vq=.9):
    m=(RK[pmin]>=lo)&(RK[pmin]<=hi)&(F['adv']>=cr*FL*.9999)
    if pmax: m&=F['RAW']<np.where(yr[sd]>=2013,pmax,pmax*.4)[:,None]
    v=np.where(m,F['vol'],np.nan); q=np.nanquantile(v,vq,axis=1)[:,None]
    t=m&(F['C']>F['ma200'])&(F['ma50']>F['ma200'])&(F['hi']>=.75)&(F['vol']<=q); return np.where(t,(zs(F['r126']/F['vol'],m)+zs(F['r252']/F['vol'],m))/2,np.nan)
def topk(s,k=60): s=np.where(np.isfinite(s),s,-np.inf); o=np.argsort(-s,axis=1,kind='stable')[:,:k]; v=np.take_along_axis(s,o,1); return np.where(np.isfinite(v),o,-1).astype(np.int64)
def book(R,k,start,cm=1.,N=10):
    sr=-np.ones(nD,np.int64); s=SIG(k); s=s[ix[s]>=0]; sr[s]=ix[s]; f=np.nonzero(np.diff(E)!=0)[0]+1; f=f[ix[f]>=0]; sr[f]=ix[f]
    n=simulate(C,ST,sr,R,np.ones(R.shape),E,GROW,K['dgap'],aprl,yr-1,cost*cm,cday,N,2*N,.25,start,True,True,False,0)[0]; return n*SW/SW[start]
def cg(n,a,b,st): i=max(I(a)-1,st); j=I(b)-1; return 100*((n[j]/n[i])**(365.25/(cday[j]-cday[i]))-1)
def dd(n,a,b,st): x=n[max(I(a)-1,st):I(b)]; return 100*(x/np.maximum.accumulate(x)-1).min()
def wy(n,st): y=pd.Series(n[st:],dates[st:]).resample('YE').last(); return 100*(y/y.shift(1).fillna(1)-1).min()
