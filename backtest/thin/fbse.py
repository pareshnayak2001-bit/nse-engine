import datetime as dt,subprocess,os,time,zipfile,io
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
O='/root/lab/bse';B0='https://www.bseindia.com/download/BhavCopy/Equity/'
K=['SC_CODE','SC_NAME','SC_GROUP','OPEN','HIGH','LOW','CLOSE','PREVCLOSE','NO_TRADES','NO_OF_SHRS','NET_TURNOV','ISIN_CODE']
def get(u):
    b=b''
    for k in range(3):
        r=subprocess.run(['curl','-sS','-m','40','-A','Mozilla/5.0','-e','https://www.bseindia.com/',u],capture_output=True);b=r.stdout
        if r.returncode==0 and len(b)>3000:return b
        time.sleep(1.5*(k+1))
    return b
def one(d):
    p=f'{O}/{d:%Y%m%d}.csv.gz'
    if os.path.exists(p) or os.path.exists(p+'.none'):return 0
    if d>=dt.date(2024,7,8):U=[f'{B0}BhavCopy_BSE_CM_0_0_0_{d:%Y%m%d}_F_0000.CSV']
    else:
        U=[f'{B0}EQ{d:%d%m%y}_CSV.ZIP'];i=f'{B0}EQ_ISINCODE_{d:%d%m%y}.zip'
        U=[i]+U if d>=dt.date(2016,1,1) else U
    for u in U:
        b=get(u)
        try:
            if b[:2]==b'PK':z=zipfile.ZipFile(io.BytesIO(b));b=z.read(z.namelist()[0])
            elif b[:6].lstrip()[:1]==b'<' or len(b)<3000:continue
            x=pd.read_csv(io.BytesIO(b),dtype=str,encoding_errors='replace',on_bad_lines='skip',index_col=False);x.columns=[c.strip() for c in x.columns]
            if 'FinInstrmId' in x:
                x=x[x.FinInstrmTp.str.strip()=='STK'].rename(columns={'FinInstrmId':'SC_CODE','ISIN':'ISIN_CODE','SctySrs':'SC_GROUP','FinInstrmNm':'SC_NAME','OpnPric':'OPEN','HghPric':'HIGH','LwPric':'LOW','ClsPric':'CLOSE','PrvsClsgPric':'PREVCLOSE','TtlTrfVal':'NET_TURNOV','TtlTradgVol':'NO_OF_SHRS','TtlNbOfTxsExctd':'NO_TRADES'})
            if 'ISIN_CODE' not in x:x['ISIN_CODE']=''
            x=x[K].apply(lambda s:s.str.strip())
            x=x[x.SC_CODE.str.match(r'^5\d{5}$')&~x.SC_GROUP.isin(['F','G','E','R','W','IF','IT'])&~x.ISIN_CODE.fillna('').str.startswith('INF')]
            if len(x)<500:continue
            x.to_csv(p,index=False);return 1
        except Exception as e:print('BAD',d,u[-30:],repr(e)[:80],flush=True)
    open(p+'.none','w').write('');return 0
D=[];d=dt.date(2010,1,1)
while d<=dt.date(2027,1,1):
    if d.weekday()<5:D.append(d)
    d+=dt.timedelta(1)
t=time.time();n=0
with ThreadPoolExecutor(6) as ex:
    for i,r in enumerate(ex.map(one,D[::-1])):
        n+=r
        if i%300==0:print(i,len(D),n,f'{time.time()-t:.0f}s',flush=True)
print('DONE',n)
