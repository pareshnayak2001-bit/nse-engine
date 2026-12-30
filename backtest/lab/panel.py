from paths import LAB, ENG
import os,glob,sys,time,numpy as np,pandas as pd
import core
from concurrent.futures import ProcessPoolExecutor
L=LAB
def rd(f):
    x=pd.read_csv(f,dtype={'SYMBOL':str,'SERIES':str,'ISIN':str}); x['date']=pd.Timestamp(os.path.basename(f)[:8]); return x[['date','SYMBOL','OPEN','HIGH','LOW','CLOSE','PREVCLOSE','TOTTRDVAL']]
if __name__=='__main__':
    t=time.time(); fs=sorted(glob.glob(L+'/raw/*.csv.gz'))
    with ProcessPoolExecutor(4) as ex: X=pd.concat(list(ex.map(rd,fs,chunksize=50)),ignore_index=True)
    print(len(fs),len(X),time.time()-t,flush=True)
    c=core.cfg(); c['data']['path']=L; SC=core.symbol_changes(c)
    G={k:v for k,v in X.groupby('SYMBOL').indices.items()}; sy=X.SYMBOL.to_numpy(object).copy(); dd=X.date.to_numpy()
    for r in SC.itertuples():
        i=G.get(r.old)
        if i is None: continue
        k=dd[i]<np.datetime64(r.eff); mv=i[k]
        if len(mv): sy[mv]=r.new; G[r.old]=i[~k]; G[r.new]=np.concatenate([G[r.new],mv]) if r.new in G else mv
    X['SYMBOL']=sy
    X=X.drop_duplicates(['date','SYMBOL'],keep='last')
    ds=np.sort(X.date.unique()); ss=np.sort(X.SYMBOL.unique().astype(str)); di=np.searchsorted(ds,X.date.values); si=np.searchsorted(ss,X.SYMBOL.values.astype(str))
    P={}
    for k in ['OPEN','HIGH','LOW','CLOSE','PREVCLOSE','TOTTRDVAL']:
        a=np.full((len(ds),len(ss)),np.nan); a[di,si]=pd.to_numeric(X[k],errors='coerce'); a[a<=0]=np.nan; P[k]=a
    print('panel',a.shape,time.time()-t,flush=True)
    C=P['CLOSE']; Cd=pd.DataFrame(C,index=pd.DatetimeIndex(ds),columns=ss); prev=Cd.ffill(limit=5).shift(1).to_numpy()
    f=np.ones_like(C); src=np.zeros(C.shape,'int8')
    # 1) NSE's own split/bonus list 2010+
    bc=[pd.read_csv(p,parse_dates=['ex_date']) for p in glob.glob(L+'/bc/*.csv')]; bc=[b for b in bc if len(b)]
    S=pd.concat(bc,ignore_index=True); S['symbol']=S.symbol.astype(str)
    S=S.drop_duplicates(['symbol','ex_date'],keep='last')
    for r in SC.itertuples():
        m=(S.symbol==r.old)&(S.ex_date<r.eff)
        if m.any(): S.loc[m,'symbol']=r.new
    ix={s:i for i,s in enumerate(ss)}; used=bad=0
    for r in S.itertuples():
        j=ix.get(r.symbol); 
        if j is None: continue
        d=np.searchsorted(ds,np.datetime64(r.ex_date)); 
        while d<len(ds) and np.isnan(C[d,j]): d+=1
        if d>=len(ds) or np.isnan(prev[d,j]): continue
        left=C[d,j]/prev[d,j]/r.factor
        if .65<left<1.5: f[d,j]=r.factor; src[d,j]=1; used+=1
        else: bad+=1
    # 2) gaps not explained: PREVCLOSE adjusted by the exchange, else nearest standard ratio
    with np.errstate(all='ignore'):
        raw=C/prev; pr=P['PREVCLOSE']/prev
        big=np.isfinite(raw)&((raw<.76)|(raw>1.6))&(src==0)
    n2=n3=n4=0; med=np.nanmedian(np.where(np.isfinite(raw),raw,np.nan),axis=1)
    for i,j in zip(*np.nonzero(big)):
        if np.isfinite(pr[i,j]) and abs(np.log(pr[i,j]))>.05 and .7<raw[i,j]/pr[i,j]<1.45: f[i,j]=pr[i,j]; n2+=1; continue
        x=raw[i,j]; dd=np.abs(np.log(x/core.RATIOS)); k=dd.argmin()
        listed_era=ds[i]>=np.datetime64('2010-07-01')      # NSE's own list is complete from here: an unlisted -25..-42% day is a real fall
        if .57<x<.79:
            if (not listed_era) and dd[k]<.05 and med[i]>.97: f[i,j]=core.RATIOS[k]; n3+=1
            else: n4+=1
        elif x<=.57 and dd[k]<np.log(1.2): f[i,j]=core.RATIOS[k]; n3+=1
        elif x>1.6 and dd[k]<np.log(1.1) and x>1.9: f[i,j]=core.RATIOS[k]; n3+=1
        elif x<.45: f[i,j]=x; n3+=1                      # compound split / bonus / capital reduction no single ratio explains: neutral day
        else: n4+=1
    for sy_,d_ in [('HINDPETRO','2017-07-11'),('GAIL','2008-10-06'),('EMAMILTD','2013-06-26'),('TMPV','2025-10-14'),('SIEMENS','2025-04-07'),('RAYMOND','2024-07-11'),('BSOFT','2019-01-24'),('TATACOMM','2019-09-17'),('FEL','2013-06-21')]:
        i=np.searchsorted(ds,np.datetime64(d_)); f[i,ix[sy_]]=raw[i,ix[sy_]]     # missed 1:2 bonuses and demergers: neutral day
    print('splits listed',used,'misfit',bad,'prevclose',n2,'ratio',n3,'left as real',n4,flush=True)
    adj=np.ones_like(f); adj[:-1]=np.cumprod(f[::-1],axis=0)[::-1][1:]
    out={k:(P[k]*adj).astype('float64') for k in ['OPEN','HIGH','LOW','CLOSE']}
    np.savez(L+'/panel.npz',dates=ds,syms=ss,O=out['OPEN'],H=out['HIGH'],L=out['LOW'],C=out['CLOSE'],RAW=C.astype('float32'),TV=P['TOTTRDVAL'])
    print('saved',time.time()-t)
