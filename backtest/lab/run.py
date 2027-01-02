from paths import LAB, ENG
import numpy as np,pandas as pd,time,warnings; warnings.filterwarnings('ignore')
from sim import simulate
L=LAB
P=np.load(L+'/panel.npz',allow_pickle=True); dates=pd.DatetimeIndex(P['dates']); syms=P['syms']
C=P['C']; ST=np.load(L+'/st.npy'); K=dict(np.load(L+'/ctx.npz')); Fz=np.load(L+'/feats.npz'); F={k:Fz[k].astype('float32') for k in Fz.files if k!='sd'}; sd=Fz['sd']
nD,nS=C.shape; ix=-np.ones(nD,int); ix[sd]=np.arange(len(sd))
yr=dates.year.to_numpy(); aprl=np.r_[False,(dates.month.to_numpy()[1:]==4)&(dates.month.to_numpy()[:-1]==3)]; cday=(dates.values.astype('datetime64[D]').astype(int)).astype(float)
cost=np.where(yr>=2013,.003,.005); mk=pd.Series(range(nD),index=dates)
SIG={k:np.array(mk.groupby([dates.year,dates.month]).nth(k).values,int) for k in (0,5,10,15)}
START=int(np.searchsorted(dates.values,np.datetime64('2000-01-01')))
# ---- universes (rank by 20-day median traded value among stocks with a year of prices)
floor=np.full(len(sd),5e7); y=yr[sd]
el=(F['n']>=250)&np.isfinite(F['r252'])&(F['RAW']>=np.where(y>=2013,50,20)[:,None])
adv=np.where(el,F['adv'],np.nan)
a250=np.array([np.sort(v[np.isfinite(v)])[::-1][249] if np.isfinite(v).sum()>=250 else np.nan for v in adv]); a250=pd.Series(a250).ffill().bfill().to_numpy()
ref=np.nanmedian(a250[(y>=2013)&(y<=2014)]); ref=ref if np.isfinite(ref) else 1e-9   # data that starts after 2014: plain Rs 5 Cr floor
floor=5e7*np.minimum(1,a250/ref)
adv=np.where(adv>=floor[:,None],adv,np.nan)
rank=np.full(adv.shape,9999.)
for i,v in enumerate(adv):
    o=np.argsort(-np.where(np.isfinite(v),v,-1)); m=np.isfinite(v).sum(); rank[i,o[:m]]=np.arange(1,m+1)
ks=(rank<=500).any(0); C=C[:,ks]; ST=ST[:,ks]; syms=syms[ks]; rank=rank[:,ks]; nS=ks.sum()
for k in list(F): F[k]=F[k][:,ks]
del adv,el
UN={'mid':(101,250),'midsmall':(101,500),'large':(1,100),'top250':(1,250),'all500':(1,500)}
def uni(u): a,b=UN[u]; return (rank>=a)&(rank<=b)
def zs(a,m):
    a=np.where(m&np.isfinite(a),a,np.nan); return (a-np.nanmean(a,1)[:,None])/np.nanstd(a,1)[:,None]
def pr(a,m):
    a=np.where(m&np.isfinite(a),a,np.nan); return (pd.DataFrame(a).rank(axis=1,pct=True)).to_numpy()
def trend(m,volq=.9,near=.75):
    v=np.where(m,F['vol'],np.nan); q=np.nanquantile(v,volq,axis=1)[:,None]
    return m&(F['C']>F['ma200'])&(F['ma50']>F['ma200'])&(F['hi']>=near)&(F['vol']<=q)
def live(m): return (zs(F['r126']/F['vol'],m)+zs(F['r252']/F['vol'],m))/2
def topk(s,k=60):
    s=np.where(np.isfinite(s),s,-np.inf); o=np.argsort(-s,axis=1,kind='stable')[:,:k]; v=np.take_along_axis(s,o,1); return np.where(np.isfinite(v),o,-1).astype(np.int64)
def book(score,k,N=10,keep=20,band=.25,expo=None,GROW=None,useST=True,tax=True,W=None,cm=1.,start=None,every=1,flips=True):
    e=K['expo'] if expo is None else expo; g=K['GROW'] if GROW is None else GROW
    sr=-np.ones(nD,np.int64); s=SIG[k][::every]; s=s[ix[s]>=0]; sr[s]=ix[s]
    if flips:
        fl=np.nonzero(np.diff(e)!=0)[0]+1; fl=fl[ix[fl]>=0]; sr[fl]=ix[fl]
    R=score if score.dtype==np.int64 else topk(score); WW=np.ones(R.shape) if W is None else np.take_along_axis(W,np.maximum(R,0),1)
    return simulate(C,ST,sr,R,WW,e,g,K['dgap'],aprl,yr-1,cost*cm,cday,N,keep,band,START if start is None else start,useST,tax,W is not None,0)
def pair(score,**kw):
    R=topk(score); o={k:book(R,k,**kw) for k in (0,5,10,15)}
    navs=[(o[a][0]+o[b][0])/2 for a,b in((0,10),(5,15))]; tr=sum(o[k][1] for k in o); w=sum(o[k][2] for k in o)
    T=sum(o[k][3] for k in o)/4/((nD-START)/250); return navs,dict(win=w/max(tr,1),trades=tr/4/((nD-START)/250),turn=T)
ERA=[('00-06','2000-01-01','2007-01-01'),('07-12','2007-01-01','2013-01-01'),('13-19','2013-01-01','2020-01-01'),('20-26','2020-01-01','2027-01-01')]
def seg(nav,a,b):
    i=max(np.searchsorted(dates.values,np.datetime64(a))-1,START); j=np.searchsorted(dates.values,np.datetime64(b))-1
    return (nav[j]/nav[i])**(365.25/(cday[j]-cday[i]))-1
def st1(nav):
    n=nav[START:]; r=n[1:]/n[:-1]-1; d=dates[START:]; dd=(n/np.maximum.accumulate(n)-1)
    y_=pd.Series(n,index=d).resample('YE').last().pct_change().dropna()
    o={'cagr':seg(nav,'2000-01-01','2027-01-01'),'old':seg(nav,'2000-01-01','2013-01-01'),'new':seg(nav,'2013-01-01','2027-01-01')}
    for k,a,b in ERA: o[k]=seg(nav,a,b)
    j=np.searchsorted(d.values,np.datetime64('2013-01-01')); o.update(dd=dd.min(),dd_new=(n[j:]/np.maximum.accumulate(n[j:])-1).min(),sharpe=r.mean()/r.std()*250**.5,wy=y_.min()); return o
def ev(name,score,**kw):
    navs,x=pair(score,**kw); a=pd.DataFrame([st1(n) for n in navs]).mean().to_dict(); a.update(x); a['v']=name; a['_nav']=np.mean([n for n in navs],0); return a
def table(rows,cols=('cagr','old','new','00-06','07-12','13-19','20-26','dd','dd_new','wy')):
    out='| version | '+' | '.join(cols)+' | sharpe | win | trades/yr |\n'+'|---'*(len(cols)+4)+'|\n'
    for r in rows: out+=f"| {r['v']} | "+' | '.join(f"{100*r[c]:.1f}" for c in cols)+f" | {r['sharpe']:.2f} | {100*r['win']:.0f} | {r['trades']:.0f} |\n"
    return out
