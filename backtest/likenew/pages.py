"""Screener pages (consolidated, else standalone) for symbols listed on the command line's file. Gentle: 3 at a time."""
import sys,os,time,urllib.request,urllib.error,urllib.parse
from concurrent.futures import ThreadPoolExecutor
PG=os.path.expanduser('~/lab/pg')
def get(u):
    for a in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read().decode('utf8','replace')
        except urllib.error.HTTPError as e:
            if e.code==404: return ''
            time.sleep(8*(a+1))
        except Exception: time.sleep(4*(a+1))
    return None
def one(s):
    for v in ('consolidated/',''):
        k='c' if v else 's'; p=f'{PG}/{s}.{k}.html'
        if os.path.exists(p): continue
        h=get(f'https://www.screener.in/company/{urllib.parse.quote(s)}/{v}')
        if h is None: print('FAIL',s,flush=True); return
        open(p,'w').write(h); time.sleep(.3)
if __name__=='__main__':
    S=[x.strip() for x in open(sys.argv[1]) if x.strip()]; t=time.time()
    with ThreadPoolExecutor(8) as ex:
        for i,_ in enumerate(ex.map(one,S)):
            if i%100==0: print(i,len(S),f'{time.time()-t:.0f}s',flush=True)
    print('DONE',flush=True)
