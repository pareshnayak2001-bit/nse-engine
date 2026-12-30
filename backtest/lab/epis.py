from paths import LAB, ENG
from alloc import *
import json
NM={'plan':(.4,.35,.1,.15,0),'steady':(.4,.25,.1,.25,0),'calm':(.4,.15,.1,.35,0)}
nav={k:sim(fix(w))[0] for k,w in NM.items()}; nav['nifty']=PX[:,1]*0+(1+(N.pct_change().fillna(0)+.013/250)).cumprod().to_numpy(); nav['switch']=sim(J['EXIT funds+US to gold | Breadth rule (live in MID 10)'])[0]; nav['faber']=sim(J['EXIT everything to gold+cash | NIFTY above 10-month average'])[0]
for k in ('plan','steady','calm'):
    n,fin,_,_=sim(fix(NM[k])); v=n[START:]; y_=pd.Series(v,dates[START:]).resample('YE').last(); y_=np.r_[v[0],y_.values]; print(k,round(100*(fin**(1/yrs)-1),1),round(100*(v/np.maximum.accumulate(v)-1).min(),1),'worst yr',round(100*(y_[1:]/y_[:-1]-1).min(),1),[round(100*seg(n,a,b),1) for _,a,b in ERA], 'stress gold-4/book-8 later')
b=nav['plan']; st=np.nonzero(me)[0]
for k in ('steady','calm'):
  for H in (750,1250,2500):
    s_=st[(st>=START)&(st+H<nD)][::3]; f=lambda v:(np.array([v[i+H]/v[i] for i in s_]),np.array([(v[i:i+H]/np.maximum.accumulate(v[i:i+H])-1).min() for i in s_])); a,c=f(nav[k]),f(b); print(k,H//250,'y: ahead on return %.0f%%, smaller fall %.0f%%, worst window: %.1f%%/yr vs %.1f'%(100*(a[0]>c[0]).mean(),100*(a[1]>c[1]).mean(),100*(a[0].min()**(250/H)-1),100*(c[0].min()**(250/H)-1)))
# NIFTY falls of 20%+ peak to low
n=N[START:]; ep=[('2000-02','2001-09'),('2004-01','2004-06'),('2006-05','2006-06'),('2008-01','2008-10'),('2010-11','2011-12'),('2015-03','2016-02'),('2020-01','2020-03'),('2021-10','2022-06'),('2024-09','2025-03')]
for a,z in ep:
    s=n[a:z+'-28'] if not z.endswith('-02') else n[a:z+'-28']; p=s.idxmax(); l=s[p:].idxmin(); i,j=dates.get_loc(p),dates.get_loc(l); print(p.date(),l.date(),{k:round(100*(v[j]/v[i]-1)) for k,v in nav.items()})
print(nav['plan'][-1],dates[-1]); np.savez(LAB+'/navs3.npz',**nav)
