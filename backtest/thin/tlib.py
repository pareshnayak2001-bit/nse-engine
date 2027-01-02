import numpy as np,pandas as pd,warnings,pickle;warnings.filterwarnings('ignore')
from tsim import sim
L='/root/lab';F=dict(np.load(L+'/tf.npz',allow_pickle=True));X=dict(np.load(L+'/tx.npz'))
d=pd.DatetimeIndex(F['d']);me=F['me'];md=d[me];nD=len(d);k=F['k'];nS=len(k);names=pd.read_csv(L+'/names.csv',index_col=0,dtype=str)
last=(nD-1-np.argmax(X['tr'][::-1],0)).astype(np.int64);gone=last<nD-90
cday=d.values.astype('datetime64[D]').astype(int).astype(float);aprl=np.r_[False,(d.month[1:]==4)&(d.month[:-1]==3)]
age=me[:,None]-F['first'][None,:]
alive=me[:,None]<=last[None,:]
BAD=np.load(L+'/nfac.npy')>=5      # two companies mixed in one line of prices: left out
BASE=~BAD[None,:]&(F['raw']>=20)&(age>=250)&(F['td']>=.5)&alive&np.isfinite(F['P'])&np.isfinite(F['adv'])
G=[('under 1 lakh',0,1e5),('1-10 lakh',1e5,1e6),('10 lakh-1 Cr',1e6,1e7),('1-5 Cr',1e7,5e7),('5 Cr+',5e7,1e15)]
GM={n:BASE&(F['adv']>=a)&(F['adv']<b) for n,a,b in G}
med=np.array([np.nanmedian(np.where(GM['10 lakh-1 Cr'][i],F['sp'][i],np.nan)) if GM['10 lakh-1 Cr'][i].any() else np.nan for i in range(len(me))])
sp=F['sp'].copy()
for n in GM:                                    # no own estimate: the group's middle value
    m=np.nanmedian(np.where(GM[n],sp,np.nan),axis=1)[:,None];sp=np.where(GM[n]&~np.isfinite(sp),m,sp)
sp=np.where(np.isfinite(sp),sp,.03)
for n,fl in zip(GM,(.04,.02,.01,.004,.0015)):sp=np.where(GM[n],np.maximum(sp,fl),sp)   # estimator gives 0 on trending shares: minimum spread per group
HS=np.clip(sp/2,.0005,.05)
S0=int(np.searchsorted(md.values,np.datetime64('2011-11-15')))
def zs(a,m):
    a=np.where(m&np.isfinite(a),a,np.nan);return (a-np.nanmean(a,1)[:,None])/np.nanstd(a,1)[:,None]
def mom(m):return (zs(F['r126']/F['vol'],m)+zs(F['r252']/F['vol'],m))/2
def trend(m):return m&(F['P']>F['ma200'])
def top(score,N):
    s=np.where(np.isfinite(score),score,-np.inf);o=np.argsort(-s,1,kind='stable')[:,:N];return np.where(np.isfinite(np.take_along_axis(s,o,1)),o,-1).astype(np.int64)
def run(T,N,K,start_m=0,every=12,part=.1,fee=.0015,tax=True,hair=0.,exact=False,buydays=40,hsm=1.):
    sig=-np.ones(nD,np.int64);ix=[i for i in range(S0,len(me)) if (md[i].year*12+md[i].month-1-start_m)%every==0 and me[i]<nD-1];sig[me[ix]]=ix
    st=me[ix[0]]+1
    nav,x=sim(X['vw'],X['V'],X['up'],X['dn'],last,HS*hsm,cday,aprl,sig,T,N,float(K),part,fee,st,tax,hair,.06,buydays,exact);return nav,x,st
def cg(nav,st,a,b):
    i=max(np.searchsorted(d.values,np.datetime64(a))-1,st-1);j=min(np.searchsorted(d.values,np.datetime64(b))-1,nD-1);return (nav[j]/nav[i])**(365.25/(cday[j]-cday[i]))-1
def book(T,N,K,months=(0,3,6,9),every=12,**kw):
    R=[];NV=[]
    for m in months:
        nav,x,st=run(T,N,K,m,every,**kw);n=nav[st:];dd=(n/np.maximum.accumulate(n)-1).min()
        R.append([cg(nav,st,'2012-01-01','2027-01-02'),cg(nav,st,'2012-01-01','2020-01-01'),cg(nav,st,'2020-01-01','2027-01-02'),dd,*x]);NV.append(nav)
    a=np.mean(R,0);return dict(zip(['cagr','h1','h2','dd','filled','invested','turn','cost','selldays','win','ntr'],a)),NV
def line(n,r):print(f"{n:44s} {100*r['cagr']:6.1f} | {100*r['h1']:6.1f} {100*r['h2']:6.1f} | fall {100*r['dd']:5.0f} | filled {100*r['filled']:4.0f}% invested {100*r['invested']:4.0f}% cost/yr {100*r['cost']:4.1f} sell {r['selldays']:4.0f}d win {100*r['win']:3.0f}%",flush=True)
