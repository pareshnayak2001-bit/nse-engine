from paths import LAB, ENG
import sys,time; import numpy as np,pandas as pd,core,lab_today
Z=np.load(LAB+'/panel.npz',allow_pickle=True); d=pd.DatetimeIndex(Z['dates']); K=np.load(LAB+'/ctx.npz'); c=core.cfg(); P=[p for p in c['portfolios'] if p['id']=='power8'][0]
PW=P
from run import *
m=uni('midsmall'); sc=np.where(trend(m),pr(live(m),m)+pr(F['vwap'],m),np.nan); fF=F
for day in('2026-12-01','2024-03-01','2019-07-01'):
    e=np.searchsorted(d.values,np.datetime64(day)); s=slice(e-410,e+1)
    A=pd.DataFrame(Z['C'][s],index=d[s],columns=Z['syms']).dropna(axis=1,how='all'); TV=pd.DataFrame(Z['TV'][s],index=d[s],columns=Z['syms'])[A.columns]
    # judge price >= 50 on today's (as-traded) price, as the engine does
    q=Z['RAW'][e].astype(float)/Z['C'][e]; A=A.mul(pd.Series(q,index=Z['syms'])[A.columns].fillna(1),axis=1)
    G=core.features(A,TV,pd.DataFrame({'NIFTY50':K['N'][s]},index=d[s])); r=core.momentum_scores(G,d[e],c,PW); i=ix[e]; o=np.argsort(-np.nan_to_num(sc[i],nan=-9))[:24]; mine=[str(x) for x in syms[o]]; eng=list(r.index[:24])
    print(day,'engine',eng[:8],'| same top 24:',len(set(mine)&set(eng)),'| same order first 8:',mine[:8]==eng[:8])
    T=lab_today.table(A,TV,G,d[e]); j=[np.nonzero(syms==x)[0][0] if x in set(syms) else -1 for x in T.index]; ok=np.array(j)>=0; j=np.array(j)[ok]; T=T[ok]
    for k,ref_ in(('rank',rank[i,j]),('r12',100*fF['r252'][i,j]),('beta',fF['beta'][i,j]),('res',fF['res12_1'][i,j]),('vw',100*(fF['vwap'][i,j]-1)),('volr',fF['adv63'][i,j]/fF['adv252'][i,j])): print('  ',k,'max gap',float(np.nanmax(np.abs(T[k].to_numpy()-ref_))).__round__(4),end='')
    print()
