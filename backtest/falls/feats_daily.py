"""The lab readings the live ranking needs, for EVERY day (lab/feats.py keeps only signal days), so a changed market rule can trade on its own day.
Reads $LAB_DIR (after lab/feats.py), writes feats.npz to $DAILY_DIR (a folder with links to the other lab files)."""
import os,numpy as np,pandas as pd
L=os.environ['LAB_DIR']; O=os.environ['DAILY_DIR']; Z=np.load(L+'/panel.npz',allow_pickle=True); idx=pd.DatetimeIndex(Z['dates']); D=lambda a:pd.DataFrame(a,index=idx)
C=D(Z['C']).ffill(limit=5); TV=D(Z['TV']); nD=len(C); sd=np.arange(252,nD); F={}
def put(k,a): F[k]=(a.to_numpy() if hasattr(a,'to_numpy') else a)[sd].astype('float32')
put('C',C); put('adv',TV.rolling(20,min_periods=15).median()); put('n',C.notna().rolling(260,min_periods=1).sum()); put('ma50',C.rolling(50,min_periods=45).mean()); put('ma200',C.rolling(200,min_periods=180).mean()); put('RAW',D(Z['RAW']).ffill(limit=5))
for k,m in(('r126',126),('r252',252)): put(k,C/C.shift(m)-1)
put('hi',C/C.rolling(252,min_periods=200).max()); r=C.pct_change(fill_method=None).clip(-.6,1.5); put('vol',r.rolling(252,min_periods=200).std()*252**.5)
x=np.load(L+'/ctx.npz')['mkt'][:,None]; R=r.to_numpy(); rs=lambda a:pd.DataFrame(a).rolling(252,min_periods=201).mean().to_numpy(); X=np.where(np.isfinite(R),x,np.nan); mx=rs(X); F['beta']=((rs(X*R)-mx*rs(R))/(rs(X*X)-mx*mx))[sd].astype('float32')
old=np.load(L+'/feats.npz')     # same numbers as the lab on the lab's own days
for k in F: a=F[k][old['sd']-252]; b=old[k]; print(k,'largest gap to the lab file',np.nanmax(np.abs(a-b)/(np.abs(b)+1e-6)),(np.isfinite(a)!=np.isfinite(b)).sum())
np.savez(O+'/feats.npz',sd=sd,**F)
