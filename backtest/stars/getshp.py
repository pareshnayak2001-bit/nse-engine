import json,re,sys,os,time,html,requests,threading,gzip,datetime as dt
from concurrent.futures import ThreadPoolExecutor
J=json.load(open('shp/index.json')); Q={(3,31),(6,30),(9,30),(12,31)}
def pd_(s):
    try: return dt.datetime.strptime(s.strip().title(),'%d-%b-%Y %H:%M:%S' if ':' in s else '%d-%b-%Y')
    except Exception: return None
LQ=set(open('shp/liq.txt').read().split('\n'))
B={}
for r in J:
    if r['symbol'] not in LQ: continue
    d=pd_(r['date'] or ''); b=pd_(r['broadcastDate'] or r['submissionDate'] or '')
    if not d or not b or (d.month,d.day) not in Q or (r['xbrl'] or '-').endswith('/-'): continue
    k=(r['symbol'],d.date().isoformat())
    if k not in B or b<B[k][0]: B[k]=(b,r['xbrl'].replace('nseindia.in','nseindia.com'),r['name'])
OUT='shp/holders.jsonl'; done=set()
if os.path.exists(OUT):
    for l in open(OUT): x=json.loads(l); done.add((x['s'],x['q']))
T=sorted((k for k in B if k not in done),key=lambda k:k[1],reverse=True); print('filings',len(B),'todo',len(T),flush=True)
loc=threading.local(); lk=threading.Lock()
N=re.compile(r':NameOfTheShareholder contextRef="([^"]+)"[^>]*>([^<]*)<'); P=re.compile(r':ShareholdingAsAPercentageOfTotalNumberOfShares contextRef="([^"]+)"[^>]*>([^<]*)<')
SH=re.compile(r':NumberOfFullyPaidUpEquityShares contextRef="([^"]+)"[^>]*>([^<]*)<')
def parse(t):
    pct=dict(P.findall(t)); sh=dict(SH.findall(t)); h=[]
    for c,n in N.findall(t):
        for k in (c[2:] if c.startswith('D_') else c, c[:-1]+'I', c):
            if k in pct: break
        else: continue
        try: v=float(pct[k])
        except ValueError: continue
        if v>0: h.append([re.sub(r'_?Context\d*|\d+[DI]$|^D_|DetailsOfSharesHeldBy','',c),html.unescape(n).strip()[:80],v,sh.get(k,'')])
    return h
def one(k):
    if not hasattr(loc,'s'): loc.s=requests.Session(); loc.s.headers['User-Agent']='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36'
    b,u,n=B[k]; t=None
    for a in range(4):
        try:
            r=loc.s.get(u,timeout=40)
            if r.status_code==200: t=r.text; break
            if r.status_code==404: break
        except Exception: pass
        time.sleep(3*(a+1))
    with lk: f.write(json.dumps({'s':k[0],'q':k[1],'b':b.isoformat(),'u':u[-60:],'ok':t is not None,'h':parse(t) if t else []})+'\n')
    time.sleep(.1); return t is not None
if __name__=='__main__':
    f=open(OUT,'a'); t0=time.time(); ok=0
    with ThreadPoolExecutor(6) as ex:
        for i,r in enumerate(ex.map(one,T)):
            ok+=r
            if i%500==0: print(i,len(T),ok,f'{time.time()-t0:.0f}s',flush=True); f.flush()
    f.close(); print('DONE',ok,len(T))
