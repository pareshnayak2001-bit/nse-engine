"""Checks of mlstop.one: same answer when future days are cut off, and same as a slow line-by-line copy of the Pine code."""
import numpy as np
from mlstop import one
rng=np.random.default_rng(1); n=700; c=100*np.exp(np.cumsum(rng.normal(.0005,.02,n))); h=c*(1+abs(rng.normal(0,.01,n))); l=c*(1-abs(rng.normal(0,.01,n)))
a=(20,15,50,21,2.5,1.,7,100,5,.2); t,s=one(h,l,c,*a)
for k in (300,451,600): assert (one(h[:k],l[:k],c[:k],*a)[0]==t[:k]).all()
def pine(h,l,c):
    atr=None; tr=[]; T=0; sl=ss=L=S=None; pred,conf=.5,0.; trs=[]
    N=lambda i:(lambda w:(c[i]-min(w))/(max(w)-min(w)) if max(w)>min(w) else .5)(c[i-4:i+1])
    for i in range(len(c)):
        trs.append(h[i]-l[i] if i==0 else max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])))
        atr=None if i<20 else (np.mean(trs) if i==20 else (atr*20+trs[-1])/21)
        if i<20: tr.append(0); continue
        er=abs(c[i]-c[i-20])/sum(abs(c[k]-c[k-1]) for k in range(i-19,i+1)); sc=(er*(2/16-2/51)+2/51)**2
        if i>110:
            D=sorted([(np.sqrt(sum((N(i-k)-N(i-k-o))**2 for k in range(5))),o) for o in range(5,101)])[:7]
            oc=[float(c[i-o+5]>c[i-o]) for _,o in D]; W=[1/(d+.001) if d>0 else 1. for d,_ in D]; pred=np.dot(oc,W)/sum(W); conf=abs(sum(oc)/7-.5)*2
        adj=(pred-.5)*.2*conf; sd=atr*2.5*(2-er); rl,rs=c[i]-sd*(1-adj),c[i]+sd*(1+adj)
        sl=rl if sl is None else sl+sc*(rl-sl); ss=rs if ss is None else ss+sc*(rs-ss); pl,ps=L,S
        L=max(sl,pl) if pl is not None and c[i-1]>pl else sl; S=min(ss,ps) if ps is not None and c[i-1]<ps else ss
        if ps is not None and c[i]>ps: T=1
        elif pl is not None and c[i]<pl: T=-1
        tr.append(T)
    return np.array(tr)
p=pine(h,l,c); print('same as slow copy on',(p==t).mean(),'of days; share red',(t==-1).mean(),'flips',int((np.diff(t)!=0).sum())); assert (p==t).all()
