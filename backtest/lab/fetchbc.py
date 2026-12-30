from paths import LAB, ENG
import sys,os,io,datetime as dt,time
from concurrent.futures import ThreadPoolExecutor
import core
days=sorted(f[:8] for f in os.listdir(LAB+'/raw') if f.endswith('.gz') and f>='20100101')
days=days[::3]
def one(s):
    d=dt.datetime.strptime(s,'%Y%m%d').date(); p=LAB+f'/bc/{s}.csv'
    if os.path.exists(p): return 0
    try:
        raw=core.http_get(f'https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{d:%d%m%y}.zip',tries=3)
        if not raw: return 0
        B=core.parse_bc(raw)
        if B is None: return 0
        B.to_csv(p,index=False); return 1
    except Exception as e: print(s,repr(e)[:80],flush=True); return 0
t=time.time()
with ThreadPoolExecutor(3) as ex: print(sum(ex.map(one,days)),len(days),time.time()-t)
