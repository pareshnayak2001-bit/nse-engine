import pickle,pandas as pd,numpy as np
import test as T
from money import sim,st,SP,T0
R=T.R; print('no shares = split?',st(sim(R.S&False)[0]))
x=R[R.S&R.G].sort_values('d').drop_duplicates('s'); y=x.dropna(subset=['f250'])
print('BOTH 12m done',len(y),'doubled',(y.f250>1).sum(),'up50',(y.f250>.5).sum(),'down',(y.f250<0).sum(),'down30',(y.f250<-.3).sum(),'behind NIFTY500',(y.x250<0).sum()); print(y.sort_values('f250')[['s','date','f250']].iloc[[0,1,2,3,4,-6,-5,-4,-3,-2,-1]].round(2).to_string())
z=R[R.S].sort_values('d').drop_duplicates('s').dropna(subset=['f250']); print('STRENGTH 12m',len(z),'doubled',(z.f250>1).sum(),'down',(z.f250<0).sum())
ds,D=pickle.load(open('/tmp/w/d.pkl','rb')); d=ds[-1]; print('today',d.date())
for s,v in D.items():
    p=v['px']; n=len(p)
    if not 22<=n<=251 or p.index[-1]!=d: continue
    c=p.CLOSE; tv=p.TV.iloc[-20:].median()/1e7; r5=c.iloc[-1]/c.iloc[5]-1; off=c.iloc[-1]/c.max()-1
    S=c.iloc[-1]>p.HIGH.iloc[0] and off>=-.1 and r5>=.2 and c.iloc[-1]>c.iloc[-50:].mean(); g=T.good(v['acc'],d)
    if S and tv>=10 and p.RAW.iloc[-1]>=50: print(f"{s:11} days {n-1:3} since d5 {100*r5:5.0f}% off high {100*off:5.1f}% Cr/day {tv:5.0f} price {c.iloc[-1]:.0f}",{k:round(float(a),1) for k,a in g.items()} if g else 'no accounts','<-- BOTH' if g and g['ok'] else '','STdown' if T.st_down(p).iloc[-1] else '')
