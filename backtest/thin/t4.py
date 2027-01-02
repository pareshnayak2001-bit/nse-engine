"""Few shares issued: today's count rolled back for splits/bonuses; compared inside equal traded-value groups."""
from tlib import *
import json
m1={};isin={}
for l in open('/mnt/project-files/stock-research/data/fund.jsonl'):
    o=json.loads(l)
    if o.get('mcap') and o.get('price'):m1[str(o['id'])]=o['mcap']/o['price']
pr=pd.read_csv('/mnt/project-files/stock-research/data/prices.csv',dtype={'bse':str,'id':str});b={r.bse:r.id for r in pr.itertuples() if isinstance(r.bse,str)}
sh=np.full(nS,np.nan)
for j,(c,s) in enumerate(zip(names.SC_CODE,names.SYMBOL)):
    for q in(s,b.get(c) if isinstance(c,str) else None,c):
        if isinstance(q,str) and q in m1:sh[j]=m1[q]*1e7;break
try:
    for c,o in pickle.load(open('pit.pkl','rb')).items():
        j=np.nonzero((names.SC_CODE==c).values)[0]
        if len(j) and not np.isfinite(sh[j[0]]) and o.get('mc') and o.get('px'):sh[j[0]]=o['mc']/o['px']*1e7
except FileNotFoundError:pass
N=sh[None,:]*F['adj'];print('share counts for',np.isfinite(sh).sum(),'of',nS,'vanished with count',(np.isfinite(sh)&gone).sum())
P=pd.DataFrame(X['A']).ffill().to_numpy()
def fwd(h):
    o=np.full((len(me),nS),np.nan)
    for a in range(len(me)-h):o[a]=P[me[a+h]]/F['P'][a]-1
    return o
f1=np.clip(fwd(1),-1,3);f12=np.clip(fwd(12),-1,20)
B=[('under 25 lakh',0,2.5e6),('25 lakh-1 Cr',2.5e6,1e7),('1-5 Cr',1e7,5e7),('5-20 Cr',5e7,2e8),('20 Cr+',2e8,1e13)]
for g in list(GM)+['ALL']:
    M=(np.any(list(GM.values()),0) if g=='ALL' else GM[g])&np.isfinite(N);M[:S0]=False;base=np.nanmean(np.where(M,f1,np.nan),1)
    for n,a,c in B:
        m=M&(N>=a)&(N<c);w=m[S0:].sum(1).mean()
        if w<8:continue
        x=np.nanmean(np.where(m,f1,np.nan),1);e=x[np.isfinite(x)];z=(x-base)[S0:-1];z=z[np.isfinite(z)];h=len(z)//2;v=f12[m&np.isfinite(f12)]
        print(f'{g:13s} {n:14s} n {w:5.0f} ew {100*(np.prod(1+e)**(12/len(e))-1):5.1f}%/yr 12m avg {100*v.mean():5.1f} mid {100*np.median(v):5.1f} fell40 {100*(v<-.4).mean():4.1f} | lead/mth {100*z.mean():5.2f} (t {z.mean()/z.std()*len(z)**.5:4.1f}) halves {100*z[:h].mean():5.2f} {100*z[h:].mean():5.2f} spread {100*np.nanmedian(F["sp"][m]):.1f}%')
