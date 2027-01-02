"""Cuts the lab files to shares ever ranked <= 1000 at any price floor, with one size-rank table per price floor (down to Rs 1 Cr a day; FL = what Rs 1 Cr was worth then). Reads and writes $LAB_DIR."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab'))
from paths import LAB; import numpy as np,pandas as pd
P=np.load(LAB+'/panel.npz',allow_pickle=True); dates=pd.DatetimeIndex(P['dates']); syms=P['syms'].astype(str); Z=np.load(LAB+'/feats.npz'); sd=Z['sd']; y=dates.year.to_numpy()[sd]
KEEP=['C','adv','n','ma50','ma200','RAW','r21','r126','r252','hi','vol']; F={k:Z[k] for k in KEEP if k in Z.files}; R={}
FL=None
for p in(50,30,20,10,0):
    pm=np.where(y>=2013,p,p*.4)[:,None]                         # the lab's own rule: 20 before 2013 for 50 now
    el=(F['n']>=250)&np.isfinite(F['r252'])&(F['RAW']>=pm); adv=np.where(el,F['adv'],np.nan)
    a=np.array([np.sort(v[np.isfinite(v)])[::-1][249] if np.isfinite(v).sum()>=250 else np.nan for v in adv]); a=pd.Series(a).ffill().bfill().to_numpy(); b0=np.nanmedian(a[(y>=2013)&(y<=2014)]); fl=5e7*np.minimum(1,a/b0) if b0>0 else np.full(len(a),5e7); FL=fl/5 if p==50 else FL
    adv=np.where(adv>=fl[:,None]/5,adv,np.nan); rk=np.full(adv.shape,9999,'int16')
    for i,v in enumerate(adv):
        o=np.argsort(-np.where(np.isfinite(v),v,-1)); m=np.isfinite(v).sum(); rk[i,o[:m]]=np.arange(1,m+1)
    R[f'rk{p}']=rk; print(p,'eligible shares by year',{int(q):int((rk[y==q]<9999).sum(1).mean()) for q in(2000,2005,2010,2013,2017,2020,2023,2026) if (y==q).any()},flush=True)
BAD=['AURUM','SUVEN','GFLLIMITED','MIRZAINT','KESORAMIND','FEL','YESBANK']          # price lines found broken in earlier studies
ks=np.any([(v<=1000).any(0) for v in R.values()],0)&~np.isin(syms,BAD)
np.savez(LAB+'/micro.npz',dates=dates.values,syms=syms[ks],sd=sd,FL=FL,C=P['C'][:,ks],ST=np.load(LAB+'/st.npy')[:,ks],**{'F_'+k:v[:,ks].astype('float32') for k,v in F.items()},**{k:v[:,ks] for k,v in R.items()}); print('kept',ks.sum())
