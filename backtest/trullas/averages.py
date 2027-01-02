"""Part B: his 6 / 70 / 200 average method, 10 equal places, strongest 6-month return first. Signal at a close, trade at the next open."""
import numpy as np,pandas as pd
from daily import *
def run(weekly=False,exit_='6',slots=10,uni=liq,nocost=False):
    c=Cf
    if weekly:
        wk=dates.to_period('W-FRI'); last=np.r_[np.asarray(wk[1:]!=wk[:-1]),True]; X=Cf[last]; 
    else: last=np.ones(n,bool); X=Cf
    a6,a70,a200=[X.rolling(k,min_periods=int(k*.9)).mean() for k in (6,70,200)]
    ent=(X>a6)&(X.shift(1)<=a6.shift(1))&(X>a70)&(a70>a200); ex=(X<a6) if exit_=='6' else (X<a70)
    E=np.zeros(C.shape,bool); F=E.copy(); E[last]=ent.to_numpy(); F[last]=ex.to_numpy(); E&=uni
    Cm=Cf.to_numpy(); cash=1.; P={}; nav=np.ones(n); real=carry=0.; cnt=0; inv=0
    for d in range(START,n):
        if d>START:
            cash*=1+.03*(dates[d]-dates[d-1]).days/365.25
            if dates[d].month==4 and dates[d-1].month==3: s=real+carry; cash-=max(s,0)*.2; carry=min(s,0); real=0.
        k=0 if nocost else cost[d]
        for j in list(P):
            q,b,la=P[j]; dead=not np.isfinite(Cm[d,j])
            if dead or (F[d-1,j] and np.isfinite(O[d,j])): g=q*(la if dead else O[d,j])*(1-k); cash+=g; real+=g-b; del P[j]
        eq=cash+sum(q*O[d,j] if np.isfinite(O[d,j]) else q*la for j,(q,b,la) in P.items())
        if len(P)<slots:
            r=np.nonzero(E[d-1])[0]; r=r[np.argsort(-np.nan_to_num(rs[d-1,r],nan=-1))]
            for j in r:
                if len(P)>=slots: break
                if j in P or not np.isfinite(O[d,j]): continue
                v=min(eq/slots,cash/(1+k))
                if v<eq*.01: break
                cash-=v*(1+k); P[j]=(v/O[d,j],v*(1+k),O[d,j]); cnt+=1
        iv=0
        for j,(q,b,la) in list(P.items()):
            x=Cm[d,j] if np.isfinite(Cm[d,j]) else la; P[j]=(q,b,x); iv+=q*x
        nav[d]=cash+iv; inv+=iv/nav[d]
    return nav[START:],cnt,inv/(n-START)
if __name__=='__main__':
    print('## 6 / 70 / 200 averages\n'+HB)
    bl('daily, out under the 6',*run()); bl('daily, out under the 6, no costs',*run(nocost=True)); bl('daily, out under the 70',*run(exit_='70'))
    bl('weekly, out under the 6',*run(True)); bl('weekly, out under the 70',*run(True,'70')); bl('weekly, out under the 6, top 200 shares',*run(True,uni=top200)); bl('daily, out under the 70, 20 places',*run(exit_='70',slots=20))
