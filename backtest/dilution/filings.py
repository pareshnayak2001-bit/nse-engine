"""Shareholding filings for every share near a MID 10 / mid+small list: list of filings, then promoter and total share counts.
Needs the lab steps (../lab: fetch, fetchbc, panel, feats). argv: 'list' or 'counts'."""
import sys,os,json,re,time,threading,subprocess
H_=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,os.path.join(H_,'..','lab'))
from run import *
from concurrent.futures import ThreadPoolExecutor
D=LAB+'/shp';OUT=LAB+'/counts.json';os.makedirs(D,exist_ok=True)
OK=np.nonzero(dates[sd]>='2018-06-25')[0]
M_=np.where(trend(uni('mid')),live(uni('mid')),np.nan);S_=np.where(trend(uni('midsmall')),live(uni('midsmall')),np.nan)
for b_ in(M_,S_):b_[:,syms.astype(str)=='AURUM']=np.nan      # Rs 974 special dividend on a Rs 986 share (Dec 2020) reads as a split, then +826%: false
NEED={}
for i in OK:
    for j in set(topk(M_[i:i+1],30)[0])|set(topk(S_[i:i+1],30)[0]):
        if j>=0:NEED.setdefault(str(syms[j]),[]).append(dates[sd[i]])
def rows(x):
    """[(published, as-of date, promoter %, file)] sorted by publication"""
    p=f'{D}/{x}.json';o=[]
    if not os.path.exists(p):return o
    for y in json.load(open(p)):
        b=pd.to_datetime(y['broadcastDate'] or y['submissionDate'],errors='coerce',dayfirst=True);q=pd.to_datetime(y['date'],errors='coerce',dayfirst=True)
        try:h=float(y['pr_and_prgrp'])
        except Exception:continue
        if pd.notna(b) and pd.notna(q):o.append((b,q,h,(y['xbrl'] or '').split('/')[-1]))
    return sorted(o)
def last2(r,t):
    """the two newest as-of dates known by the evening of t (same as alerts.promoter_holding)"""
    k={}
    for z in r:
        if z[0].normalize()<=t:k[z[1]]=z
    k=sorted(k.values(),key=lambda z:z[1]);return k[-2:] if len(k)>1 else None
def lists():
    from alerts import NSE
    L_=threading.local()
    def one(x):
        p=f'{D}/{x}.json'
        if os.path.exists(p):return 0
        if not hasattr(L_,'n'):L_.n=NSE()
        j=L_.n.get('corporate-share-holdings-master',index='equities',symbol=x)
        if j is None:return 1
        r=(j.get('data') if isinstance(j,dict) else j) or [];json.dump([{k:y.get(k) for k in('date','broadcastDate','submissionDate','xbrl','pr_and_prgrp')} for y in r],open(p,'w'));return 0
    with ThreadPoolExecutor(6) as ex:print(len(NEED),'failed',sum(ex.map(one,sorted(NEED))))
def counts():
    T=json.load(open(OUT)) if os.path.exists(OUT) else {};need=set()
    for x,ds in NEED.items():
        r=rows(x)
        for t in ds:
            k=last2(r,t)
            if k and k[1][2]-k[0][2]<=-1:need|={k[0][3],k[1][3]}     # only flagged pairs need counts
    need={f for f in need if f.endswith('.xml')}-set(T);print('files',len(need),flush=True)
    def one(f):
        for h in range(3):
            t=subprocess.run(['curl','-sS','--compressed','-m','40','-A','Mozilla/5.0','https://nsearchives.nseindia.com/corporate/xbrl/'+f],capture_output=True).stdout.decode('utf8','replace')
            if '<' in t and len(t)>5000:break
            time.sleep(2)
        else:return f,None
        v=lambda c:(lambda z:float(z[1]) if z else None)(re.search(r'<[\w-]+:NumberOfShares contextRef="%s_?(?:Context)?I"[^>]*>([\d.]+)<'%c,t))
        return f,[v('ShareholdingOfPromoterAndPromoterGroup'),v('ShareholdingPattern')]
    with ThreadPoolExecutor(8) as ex:
        for f,r in ex.map(one,sorted(need)):
            if r:T[f]=r
    json.dump(T,open(OUT,'w'));print('have',len(T),'without a count',sum(1 for r in T.values() if None in r))
if __name__=='__main__':{'list':lists,'counts':counts}[sys.argv[1]]()
