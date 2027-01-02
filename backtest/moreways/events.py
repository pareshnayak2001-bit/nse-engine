"""Reads the saved PR files -> events (session index, share, type) and board-meeting dates for results."""
import sys,os,re,gzip,glob; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','twoweek')); from base import *
from concurrent.futures import ProcessPoolExecutor
REC=re.compile(r'^\s*(\S.{1,110}?)\s+([A-Z0-9][A-Z0-9&\-]{0,14})\s+: (.*)$')
T={'results':r'(financial results? (for|of)|results for the (quarter|period|year)|unaudited financial result|audited financial result|submitted to the exchange, the financial results|press release.{0,80}results)',
 'order win':r'(bagging|bagged|receipt of (an? )?(new )?order|receiving of orders|received (an? )?(new |significant |major |large )?(order|contract|letter of (award|intent|acceptance))|awarding or bagging|wins? .{0,40}(order|contract)|secure[sd]? .{0,40}(order|contract)|awarded .{0,40}contract)',
 'drug approval':r'(usfda|us fda|u\.s\. fda|food and drug administration).{0,200}(approv|eir|no observation|zero observation)|(approv).{0,80}(usfda|us fda|food and drug)',
 'deal or merger':r'(: acquisition|scheme of (arrangement|amalgamation)|amalgamation|demerger|slump sale|definitive agreement|to acquire)',
 'open offer':r'(open offer|public announcement.{0,40}sharehold)','buyback':r'buy-? ?back','bonus or split':r'(bonus (issue|share|equity)|issue of bonus|sub-? ?division|stock split|split of (equity|share))',
 'fund raising':r'(qualified institution|preferential (issue|allotment|basis)|issue of warrants|fund raising)','rating upgrade':r'(rating).{0,200}(upgrad)',
 'expansion':r'(capacity (expansion|addition)|commenc.{0,40}(commercial )?production|new (plant|facility|manufacturing)|commission.{0,30}(plant|facility|unit))','auditor or chief leaves':r'(resignation|resigned).{0,120}(auditor|managing director|chief executive|chief financial|ceo|cfo)|(auditor|managing director|chief executive|chief financial).{0,80}resign',
 'NSE asked about price or volume':r'(spurt in volume|movement in price|price movement|significant (increase|movement) in)'}
T={k:re.compile(v) for k,v in T.items()}; NOT=re.compile(r'(newspaper|board meeting intimation|trading window|schedule of meet|net asset value|daily buy|buy-back of equity shares .{0,60}bought|postal ballot|record date|clarification|transcript|link of recording)'); DT=re.compile(r'(\d{1,2}[- ][A-Za-z]{3}[a-z]*[- ,]+\d{4}|[A-Z][a-z]+ \d{1,2}, \d{4})')
def one(f):
    s=os.path.basename(f)[:8]; o=[];b=[]; sec='an'; cur=None; R=[]
    for l in gzip.open(f).read().decode('latin1').split('\n'):
        if l[:3] in('#an','#bm'): sec=l[1:3]; cur=None; continue
        m=REC.match(l)
        if m: cur=[sec,m[2],m[3]]; R.append(cur)
        elif cur and len(cur[2])<900: cur[2]+=' '+l.strip()
    for sec,y,t in R:
        u=t.lower()
        if sec=='bm':
            if 'result' in u:
                k=DT.match(t)
                if k: b.append((s,y,k[1]))
            continue
        if 'board meeting' in u and 'to be held on' in u and 'result' in u:
            k=DT.search(t[u.index('to be held on'):])
            if k: b.append((s,y,k[1]))
            continue
        if 'net asset value' in u: continue
        for k,r in T.items():
            if k!='NSE asked about price or volume' and NOT.search(u) and not(k=='buyback' and 'daily' not in u): continue
            if r.search(u): o.append((s,y,k))
    return o,b
if __name__=='__main__':
    import core; Z=load(); c=core.cfg(); c['data']['path']=LAB; SC=core.symbol_changes(c)
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(one,sorted(glob.glob(LAB+'/pr/*.gz')),chunksize=40))
    E=pd.DataFrame([x for a,_ in R for x in a],columns=['f','s','k']); B=pd.DataFrame([x for _,b in R for x in b],columns=['f','s','m'])
    for q in(E,B):
        q['f']=pd.to_datetime(q.f); g={o:(n,pd.Timestamp(e)) for o,n,e in zip(SC.old,SC.new,SC.eff)}
        for _ in range(3):
            n=[g[s][0] if s in g and f<g[s][1] else s for s,f in zip(q.s,q.f)]; q['s']=n
    D=Z['D']; S={s:i for i,s in enumerate(Z['S'])}
    E['j']=E.s.map(S); E=E.dropna(subset=['j']); E['j']=E.j.astype(int); E['d']=np.searchsorted(D.values,E.f.values); E=E.drop_duplicates(['d','j','k']).sort_values('d'); keep=[]; last={}
    for d,j,k in zip(E.d,E.j,E.k):
        w=20 if k=='results' else 5; ok=d-last.get((j,k),-99)>w; keep.append(ok); 
        if ok: last[j,k]=d
    E=E[keep][['d','j','k']]; E.to_pickle(LAB+'/events.pkl')
    B['j']=B.s.map(S); B=B.dropna(subset=['j']); B['m']=pd.to_datetime(B.m,errors='coerce',format='mixed',dayfirst=True); B=B.dropna(); B['d']=np.searchsorted(D.values,B.f.values); B['md']=np.searchsorted(D.values,B.m.values); B=B[(B.m>=B.f)&(B.m<B.f+pd.Timedelta(days=60))].sort_values('d').drop_duplicates(['j','md'],keep='first'); B[['d','j','md']].astype(int).to_pickle(LAB+'/board.pkl')
    yr=Z['yr']; print(E.groupby([E.k,yr[np.minimum(E.d,len(yr)-1)]]).size().unstack(0).fillna(0).astype(int).to_string()); print('board',B.groupby(B.m.dt.year).size().to_dict())
