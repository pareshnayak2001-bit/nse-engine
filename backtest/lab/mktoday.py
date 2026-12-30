from paths import LAB, ENG
import sys; import numpy as np,pandas as pd,core,lab_today
L=LAB+'/'; Z=np.load(L+'panel.npz',allow_pickle=True); d=pd.DatetimeIndex(Z['dates'])[-410:]; K=np.load(L+'ctx.npz')
A=pd.DataFrame(Z['C'][-410:],index=d,columns=Z['syms']).dropna(axis=1,how='all'); TV=pd.DataFrame(Z['TV'][-410:],index=d,columns=Z['syms'])[A.columns]
F=core.features(A,TV,pd.DataFrame({'NIFTY50':K['N'][-410:]},index=d)); lab_today.write(A,TV,F,d[-1]); c=core.cfg(); P=[p for p in c['portfolios'] if p['id']=='power8'][0]; print(d[-1],list(core.momentum_scores(F,d[-1],c,P).index[:12]))
