"""GROWTH 10 (live rule, lab copy, 2017 on) and the 50/50 real-money mix with the exits saved by mid.py."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab'))
import run as r; from run import *; import core,json; from bs4 import BeautifulSoup
D=LAB+'/scr/'; A0=int(np.searchsorted(dates.values,np.datetime64('2017-01-01')))
BADS=['AURUM','SUVEN','GFLLIMITED','MIRZAINT','KESORAMIND','FEL','YESBANK']
Z=np.load(LAB+'/exits.npz'); V={n:np.unpackbits(Z[f'v{i}'])[:nD*nS].reshape(nD,nS).astype(bool) for i,n in enumerate(Z['names'])}
GS={};CF={}; d64=lambda x:np.array(pd.to_datetime(x).values.astype('datetime64[D]'))
for f in os.listdir(D):
    s=f.rsplit('.',1)[0]
    if f.endswith('.json'):
        j=json.load(open(D+f)); GS[s]={k:(d64([x[0] for x in j[k]]),np.array([x[1] for x in j[k]],float)) for k in('eps','sales') if len(j.get(k) or [])>=2}
    else:
        try:
            t=core._table(BeautifulSoup(open(D+f,encoding='utf-8',errors='replace').read(),'lxml'),'cash-flow'); cl=list(t.columns); v=core._row(t,cl,'Cash from Operating')
            CF[s]=sorted((pd.Timestamp(int(k[-4:]),core.MON[k[:3]],1)+pd.offsets.MonthEnd(0)+pd.Timedelta(days=92),float(x)) for k,x in zip(cl,v) if pd.notna(x))
        except Exception: pass
def yoy(s,k,t,lag):
    g=GS.get(s,{}).get(k)
    if g is None: return np.nan
    dt,v=g; L_=np.datetime64(t,'D')-np.timedelta64(lag,'D'); i=np.searchsorted(dt,L_,side='right')-1
    if i<0 or L_-dt[i]>np.timedelta64(200,'D'): return np.nan
    j=np.searchsorted(dt,dt[i]-np.timedelta64(330,'D'),side='right')-1
    return np.nan if j<0 or dt[i]-dt[j]>np.timedelta64(420,'D') or v[j]<=0 else v[i]/v[j]-1
def neg(s,t):
    k=[x for a,x in CF.get(s,[]) if a<=t]; return bool(k) and k[-1]<0
m=uni('midsmall'); m[:,np.isin(syms.astype(str),BADS)]=False; T=topk(np.where(trend(m),live(m),np.nan),50); miss=tot=0
def ranks(lag):
    global miss,tot
    O=-np.ones((len(sd),60),np.int64)
    for i,d in enumerate(sd):
        if d<A0-25: continue
        t=dates[d]; s=[j for j in T[i] if j>=0]; tot+=len(s); miss+=sum(not GS.get(syms[j],{}).get('eps') for j in s)
        s=[j for j in s if not neg(syms[j],t)]; g=[j for j in s if yoy(syms[j],'eps',t,lag)>=.5 and yoy(syms[j],'sales',t,lag)>=.3]; o=g+[j for j in s if j not in g]; O[i,:len(o)]=o
    return O
G7,G60=ranks(7),ranks(60); m=uni('mid'); m[:,np.isin(syms.astype(str),BADS)]=False; M=topk(np.where(trend(m),live(m),np.nan))
def sg(n,a,b): i=max(np.searchsorted(dates.values,np.datetime64(a))-1,A0); j=np.searchsorted(dates.values,np.datetime64(b))-1; return 100*((n[j]/n[i])**(365.25/(cday[j]-cday[i]))-1)
def st(n): x=n[A0:]; y=pd.Series(x,index=dates[A0:]).resample('YE').last(); y=y/y.shift(1).fillna(1)-1; return [sg(n,'2017-01-01','2027-01-01'),sg(n,'2017-01-01','2021-01-01'),sg(n,'2021-01-01','2027-01-01'),100*(x/np.maximum.accumulate(x)-1).min(),100*y.min()]
out=[f'Stock-days in the top 50 with no Screener growth history: {100*miss/tot:.1f}%','','| Exit | GROWTH 10 %/yr | 2017-20 | 2021-26 | worst fall | worst year | with results used 60 days late | 50/50 mix %/yr | 2017-20 | 2021-26 | worst fall | worst year |','|'+'---|'*12]
for k,s in V.items():
    r.ST=s; f=lambda R:{q:book(R,q,start=A0)[0] for q in(0,5,10,15)}; g=f(G7); h=f(G60); b=f(M)
    a=np.mean([st(x) for x in g.values()],0); l=np.mean([st(x)[0] for x in h.values()]); mx=np.mean([st(.25*b[p]+.25*b[q]+.5*g[p]) for p,q in((0,10),(5,15))],0)
    out.append(f'| {k} | '+' | '.join(f'{x:.1f}' for x in [*a,l,*mx])+' |')
s='\n'.join(out); print(s); open('results/growth.md','w').write(s+'\n')
