import os,sys,numpy as np,pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); from paths import LAB,ENG
from eng import run
Z=np.load(LAB+'/champ.npz'); D={k:Z[k] for k in Z.files}; dates=pd.DatetimeIndex(D['dates']); nD=len(dates); syms=D['syms']
yr=dates.year.to_numpy().astype(np.int64); mon=dates.month.to_numpy().astype(np.int64); cday=dates.values.astype('datetime64[D]').astype(float)
for k in ('e9','e10','e20','e21','s50','rs','adr'): D[k]=D[k].astype('float64')
cost=np.where(yr>=2013,.003,.005); idx=lambda s:int(np.searchsorted(dates.values,np.datetime64(s))); START=idx('2006-01-01')
def cands(k,score=None):
    v=D[k+'|v']; r,c=np.nonzero(v); sc=(D['rs'] if score is None else score)[r,c]; o=np.lexsort((-sc,r)); r,c,sc=r[o],c[o],sc[o]
    ptr=np.searchsorted(r,np.arange(nD+1)); return ptr.astype(np.int64),c.astype(np.int64),D[k+'|t'][r,c].astype(float),D[k+'|s'][r,c].astype(float),sc
CA={k[:-2]:cands(k[:-2]) for k in D if k.endswith('|v')}
ALL=np.ones(nD,bool); NONE=np.zeros(0)
B=dict(risk=.0125,wcap=.25,maxp=8,gross=1.,ladder=NONE,partR=2.,partF=0.,be=False,exh=0.,addR=.35,nadd=0,tstop=0,prog=0,intr=.15,maxgap=.03,T1='s50',T2='s50',mkt=None,softday=False)
CH={ # rules as published; numbers fixed before any result
 'minervini':dict(B,risk=.0125,wcap=.25,maxp=8,partF=.5,partR=2.,be=True,prog=1),
 'ryan':dict(B,risk=.007,wcap=.10,maxp=10,nadd=2,addR=.36,tstop=10,mkt='mkt50'),
 'kell':dict(B,ladder=np.array([.35,.35,.20,.20,.12,.12,.12,.12,.08,.08,.08,.08])/1.9,maxp=12,T1='e10',T2='e20',exh=3.5),
 'law':dict(B,risk=.005,wcap=.25,maxp=10,T1='e21',T2='e21',prog=1),
 'luk':dict(B,risk=.005,wcap=.30,maxp=20,partF=.125,partR=3.,be=True,T1='e9',T2='e9')}
CH['luk_1.5% stop']=dict(CH['luk'])
LEV={'minervini':2.,'ryan':2.,'kell':1.9,'law':2.,'luk':2.8,'luk_1.5% stop':2.8}
def go(k,a=None,b=None,tax=True,cm=1.,ca=None,**kw):
    c=dict(CH[k],**kw); p,j,t,s,sc=CA[k] if ca is None else ca; tr=np.zeros((60000,6)); a=START if a is None else a; b=nD if b is None else b
    m=ALL if c['mkt'] is None else (D[c['mkt']] if isinstance(c['mkt'],str) else c['mkt'])
    nav,nt,g=run(D['A'],D['C'],D['O'],D['H'],D['L'],D[c['T1']],D[c['T2']],D['adr'],D['e10'],p,j,t,s,sc,int(D[k+'|m']),m,a,b,yr,mon,cday,cost*cm,
      c['risk'],c['wcap'],c['maxp'],c['gross'],c['ladder'],c['partR'],c['partF'],c['be'],c['exh'],c['addR'],c['nadd'],c['tstop'],c['prog'],c['intr'],tax,c['softday'],c['maxgap'],tr)
    return nav[a:b],tr[:min(nt,len(tr))],g
def cg(n,d): return (n[-1]/n[0])**(365.25/(d[-1]-d[0]).days)-1
ERA=[('2006-12','2006-01-01','2013-01-01'),('2013-19','2013-01-01','2020-01-01'),('2020-26','2020-01-01','2027-01-01')]
def stat(nav,tr=None,g=None,a=None):
    d=dates[START if a is None else a:][:len(nav)]; s=pd.Series(nav,index=d); o={'cagr':cg(nav,d),'dd':(s/s.cummax()-1).min()}
    y=s.resample('YE').last(); y=y/y.shift(1).fillna(s.iloc[0])-1; o['best']=y.max(); o['besty']=y.idxmax().year; o['worst']=y.min()
    for n,p,q in ERA:
        e=s[(d>=p)&(d<q)]; o[n]=cg(e.to_numpy(),e.index) if len(e)>200 else np.nan
    if tr is not None and len(tr):
        R=tr[:,3]; P=tr[:,4]; o.update(tpy=len(R)/((d[-1]-d[0]).days/365.25),win=(R>0).mean(),aw=P[R>0].mean() if (R>0).any() else 0,al=P[R<=0].mean(),expR=R.mean(),gross=g)
    return o,y
def row(n,o):
    f=lambda x:f'{100*x:.1f}'; t=f"| {o['tpy']:.0f} | {f(o['win'])} | {f(o['aw'])} | {f(o['al'])} | {o['expR']:.2f} | {f(o['gross'])} |" if 'tpy' in o else '| | | | | | |'
    return f"| {n} | {f(o['cagr'])} | {f(o['2006-12'])} | {f(o['2013-19'])} | {f(o['2020-26'])} | {f(o['dd'])} | {f(o['best'])} ({o['besty']}) | {f(o['worst'])} "+t
HEAD='| Version | %/yr | 2006-12 | 2013-19 | 2020-26 | worst fall | best year | worst year | trades/yr | win % | avg win % | avg loss % | per trade R | avg invested % |\n'+'|---'*14+'|'

def add_random(seed=0,n=20,trend=False):
    """Control: n random liquid shares a day, bought at the next open with a 5% stop (Law's exits and sizes)."""
    g=np.random.default_rng(seed); ok=np.isfinite(D['rs'])&np.isfinite(D['A'])
    if trend: ok&=(D['C']>D['s50'])&(D['rs']>=90)
    u=np.where(ok,g.random(ok.shape),9.); th=np.partition(u,n,axis=1)[:,n:n+1]; v=ok&(u<th); r,c=np.nonzero(v); w=g.random(len(r)); o=np.lexsort((w,r)); r,c=r[o],c[o]
    k='random strong shares' if trend else 'random shares'; px=D['C'][r,c]; D[k+'|m']=1; CA[k]=(np.searchsorted(r,np.arange(nD+1)).astype(np.int64),c.astype(np.int64),px,px*.95,w); CH[k]=dict(CH['law']); LEV[k]=2.; return k
