"""Good business inside the thin groups, from a random third of all BSE companies."""
from tlib import *
import datetime as dt
p=pickle.load(open('pit.pkl','rb'));col={c:i for i,c in enumerate(names.SC_CODE) if isinstance(c,str)}
import os;got={f.split('.')[0] for f in os.listdir('/root/w/pg')}
S=np.zeros(nS,bool)
for c in got:
    if c in col:S[col[c]]=True
Q=np.full((4,len(me),nS),np.nan)
for c,o in p.items():
    j=col.get(c)
    if j is None:continue
    A=lambda n:{k:v for k,v in dict(o.get(n) or []).items() if v is not None}
    np_,ro,eq,re,bo,cf=[A(n) for n in('np','roce','eq','res','bor','cfo')]
    for i,t in enumerate(md):
        lim=(t-pd.DateOffset(months=4)).date();y=[x for x in np_ if x<=lim]
        if not y:continue
        y0=max(y)
        if (t.date()-y0).days>600:continue
        Q[0,i,j]=ro.get(y0,np.nan);e=eq.get(y0,0)+re.get(y0,0)
        if y0 in eq and e>0:Q[1,i,j]=bo.get(y0,0)/e
        b=[x for x in y if 300<(y0-x).days<1130]
        if b:
            b=min(b);n=(y0-b).days/365.25
            if np_[b]>0 and np_[y0]>0:Q[2,i,j]=(np_[y0]/np_[b])**(1/n)-1
        Q[3,i,j]=cf.get(y0,np.nan)
good=(Q[0]>=20)&(Q[1]<.5)&(Q[2]>.1)&(Q[3]>0);has=np.isfinite(Q[1])
import tlib;s0=int(np.searchsorted(md.values,np.datetime64('2016-06-15')));tlib.S0=s0
P=pd.DataFrame(X['A']).ffill().to_numpy()
def fwd(h):
    o=np.full((len(me),nS),np.nan)
    for a in range(len(me)-h):o[a]=P[me[a+h]]/F['P'][a]-1
    return o
f1=np.clip(fwd(1),-1,3);f12=np.clip(fwd(12),-1,20)
print('sample',S.sum(),'of which vanished',(S&gone).sum(),'with accounts',len([c for c in p if c in col]),'vanished with accounts',sum(gone[col[c]] for c in p if c in col))
for g in GM:
    M=GM[g]&S[None,:];M[:s0]=False
    for n,m in(('all sampled',M),('no accounts',M&~has),('ordinary',M&has&~good),('GOOD business',M&good),('GOOD + above 200-day',trend(M&good))):
        a=np.where(m,f1,np.nan);e=np.nanmean(a,1);e=e[np.isfinite(e)]
        if len(e)<60:continue
        v=f12[m&np.isfinite(f12)];b=np.nanmean(np.where(M,f1,np.nan),1);z=(np.nanmean(a,1)-b)[s0:-1];z=z[np.isfinite(z)]
        print(f'{g:13s} {n:22s} n/mth {m[s0:].sum(1).mean():5.0f} ew {100*(np.prod(1+e)**(12/len(e))-1):5.1f}%/yr  12m avg {100*v.mean():5.1f} middle {100*np.median(v):5.1f} doubled {100*(v>1).mean():4.1f} fell40 {100*(v<-.4).mean():4.1f} up {100*(v>0).mean():4.1f} lead t {z.mean()/z.std()*len(z)**.5:4.1f} spread {100*np.nanmedian(F["sp"][m]):.1f}%')
def bk(n,sc,N=20,KS=(0,5e5),**kw):
    for K in KS:
        ex=dict(exact=True) if K==0 else {};r,_=bk2(top(sc,N),N,K or 1e5,**ex,**kw);line(f'{n} | '+('paper' if K==0 else f'Rs {K/1e5:.0f} lakh'),r)
def bk2(T,N,K,months=(0,3,6,9),every=12,**kw):
    R=[]
    for m in months:
        nav,x,st=run(T,N,K,m,every,**kw);n=nav[st:];R.append([cg(nav,st,'2016-07-01','2027-01-02'),cg(nav,st,'2016-07-01','2021-07-01'),cg(nav,st,'2021-07-01','2027-01-02'),(n/np.maximum.accumulate(n)-1).min(),*x])
    return dict(zip(['cagr','h1','h2','dd','filled','invested','turn','cost','selldays','win','ntr'],np.mean(R,0))),0
for nm,gs in(('1-10 lakh',['1-10 lakh']),('10 lakh-1 Cr',['10 lakh-1 Cr']),('1 lakh-1 Cr',['1-10 lakh','10 lakh-1 Cr'])):
    U=np.any([GM[g] for g in gs],0)&S[None,:];m=U&good
    sz=m[s0:].sum(1);print(nm,'good shares a month',sz.min(),int(np.median(sz)))
    for N in(10,20):
        R=[bk2(top(np.where(m,np.random.default_rng(z).random(m.shape),np.nan),N),N,5e5)[0] for z in range(6)];line(f'{nm} GOOD, random {N} | Rs 5 lakh',{a:np.mean([x[a] for x in R]) for a in R[0]})
        R=[bk2(top(np.where(U&has&~good,np.random.default_rng(z).random(m.shape),np.nan),N),N,5e5)[0] for z in range(6)];line(f'{nm} ordinary, random {N} | Rs 5 lakh',{a:np.mean([x[a] for x in R]) for a in R[0]})
        bk(f'{nm} GOOD + momentum {N}',np.where(trend(m),mom(U),np.nan),N);bk(f'{nm} GOOD, best ROCE {N}',np.where(m,Q[0],np.nan),N)
i=-1
print('passing now:')
for j in np.nonzero(good[-1]&(GM['1-10 lakh'][-1]|GM['10 lakh-1 Cr'][-1]))[0]:print(names.SC_CODE.iloc[j],names.SYMBOL.iloc[j],'ROCE',Q[0][-1,j],'DE',round(Q[1][-1,j],2),'pg',round(100*Q[2][-1,j]),'lakh',round(float(F['adv'][-1,j]/1e5),1),'above200',bool(F['P'][-1,j]>F['ma200'][-1,j]))
