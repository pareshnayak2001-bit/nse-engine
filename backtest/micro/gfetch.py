"""Copy of ../falls/gfetch.py for every version in gv.py. Screener EPS/sales charts + company page (public) for every stock that was in GROWTH 10's top 50 on a signal day since 2017. Resumable."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'.'))
from lib import *; from gv import V; import core,json,re,time,urllib.parse; from concurrent.futures import ThreadPoolExecutor
T=np.concatenate([topk(score(*a),50) for a in V.values()],1); q=dates[sd]>=pd.Timestamp("2016-12-01")
U=sorted(set(syms[j] for j in np.unique(T[q]) if j>=0)); D=LAB+'/scr/'; os.makedirs(D,exist_ok=True)
cnt=pd.Series(syms[T[q][T[q]>=0]]).value_counts(); U=list(cnt.index)
GAP=1.2
def get(u):
    time.sleep(GAP)
    try: return core.http_get(u,tries=3,backoff=20)
    except Exception: return None
def one(s):
    f=D+s+'.json'
    if os.path.exists(f) and json.load(open(f)).get('eps'): return
    o={}
    for pth,cons in (('consolidated/','true'),('','false')):
        raw=get(f'https://www.screener.in/company/{urllib.parse.quote(s,safe="")}/{pth}')
        if not raw: continue
        a=re.search(rb'data-company-id="(\d+)"',raw)
        if not a: continue
        if raw.count(b'<td')>60 and 'page' not in o: o['page']=1; open(D+s+'.html','wb').write(raw)
        for k,z in (('eps','Price+to+Earning-Median+PE-EPS'),('sales','Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales')):
            r_=get(f'https://www.screener.in/api/company/{a.group(1).decode()}/chart/?q={z}&days=4000'+('&consolidated=true' if cons=='true' else ''))
            try: j=json.loads(r_)
            except Exception: j={}
            for ds in j.get('datasets',[]):
                if ds.get('metric')==('EPS' if k=='eps' else 'Sales'): o[k]=[[x[0],float(x[1])] for x in ds['values'] if x[1] is not None]
        if o.get('eps'): break
    json.dump(o,open(f,'w'))
print('symbols',len(U),flush=True)
with ThreadPoolExecutor(6) as ex:
    for i,_ in enumerate(ex.map(one,U)):
        if i%50==0: print(i,time.strftime('%H:%M:%S'),flush=True)
print('DONE')
