from paths import LAB, ENG
import os,io,sys,time,zipfile,datetime as dt
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import core
RAW=LAB+'/raw'; S={'EQ':0,'BE':1,'BZ':2}
def one(d):
    p=f'{RAW}/{d:%Y%m%d}.csv.gz'; q=f'{RAW}/{d:%Y%m%d}.none'
    if os.path.exists(p) or os.path.exists(q): return 0
    try: raw=core.http_get(core.bhav_url(d),tries=5,backoff=3)
    except RuntimeError as e: print('FAIL',d,flush=True); return 0
    if not raw: open(q,'w').write(''); return 0
    try:
        z=zipfile.ZipFile(io.BytesIO(raw)); x=pd.read_csv(io.BytesIO(z.read(z.namelist()[0])),dtype=str,index_col=False)
    except Exception as e: print('BAD',d,e,flush=True); return 0
    x.columns=[k.strip() for k in x.columns]
    if 'TckrSymb' in x.columns:
        x=x.rename(columns={'TckrSymb':'SYMBOL','SctySrs':'SERIES','OpnPric':'OPEN','ClsPric':'CLOSE','PrvsClsgPric':'PREVCLOSE','TtlTrfVal':'TOTTRDVAL','HghPric':'HIGH','LwPric':'LOW','TtlTradgVol':'TOTTRDQTY'})
    if 'ISIN' not in x: x['ISIN']=''
    x=x[['SYMBOL','SERIES','OPEN','HIGH','LOW','CLOSE','PREVCLOSE','TOTTRDQTY','TOTTRDVAL','ISIN']].copy()
    for k in ['SYMBOL','SERIES','ISIN']: x[k]=x[k].fillna('').str.strip()
    x=x[x.SERIES.isin(S)&~x.ISIN.str.startswith('INF')&~x.SYMBOL.str.contains(r'-RE\d*$',regex=True)]
    x=x.assign(p=x.SERIES.map(S)).sort_values('p').drop_duplicates('SYMBOL').drop(columns='p')
    x.to_csv(p,index=False); return 1
d=dt.date(1998,1,1); D=[]
while d<=dt.date(2026,12,29):
    D.append(d); d+=dt.timedelta(1)   # Saturdays too (budget/special sessions)
D=[x for x in D if x.weekday()<5][::-1]
t=time.time(); n=0
with ThreadPoolExecutor(6) as ex:
    for i,r in enumerate(ex.map(one,D)):
        n+=r
        if i%500==0: print(i,len(D),n,D[i],f'{time.time()-t:.0f}s',flush=True)
print('DONE',n,flush=True)
