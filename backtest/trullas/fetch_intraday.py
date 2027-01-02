"""NIFTY 50 and NIFTY Bank 1-minute bars from Upstox's public history (from January 2022)."""
import os,sys,json,time,urllib.request,urllib.parse,pandas as pd
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); from paths import LAB
def one(a):
    key,p=a; u=f"https://api.upstox.com/v3/historical-candle/{urllib.parse.quote(key,safe='')}/minutes/1/{p.end_time:%Y-%m-%d}/{p.start_time:%Y-%m-%d}"
    for t in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=40))['data']['candles']
        except Exception as e: err=(getattr(e,'code',''),e.read()[:200] if hasattr(e,'read') else repr(e)); time.sleep(3*(t+1))
    print('FAIL',key,p,err,flush=True); return []
M=pd.period_range(sys.argv[1] if len(sys.argv)>1 else '2022-01',sys.argv[2] if len(sys.argv)>2 else '2026-12',freq='M')
for key,nm in [('NSE_INDEX|Nifty 50','nifty'),('NSE_INDEX|Nifty Bank','bank')]:
    with ThreadPoolExecutor(3) as ex: R=sum(ex.map(one,[(key,p) for p in M]),[])
    x=pd.DataFrame([r[:5] for r in R],columns=['t','O','H','L','C']); x['t']=pd.to_datetime(x.t).dt.tz_localize(None); x=x.drop_duplicates('t').sort_values('t'); x.to_pickle(f'{LAB}/{nm}_1m.pkl'); print(nm,len(x),x.t.min(),x.t.max(),flush=True)
