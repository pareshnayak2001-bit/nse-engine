"""Prices for every NSE share (not only the biggest 500), star holdings as known each day, and the live book's simulator with a cost per share."""
import os,sys,re,inspect,warnings; warnings.filterwarnings('ignore'); H_=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H_,H_+'/../lab']
from paths import LAB,ENG
import numpy as np,pandas as pd,core; from numba import njit; import sim,shp
P=np.load(LAB+'/panel.npz',allow_pickle=True); dates=pd.DatetimeIndex(P['dates']); syms=P['syms'].astype(str); C=P['C']; nD,nS=C.shape; ix={s:i for i,s in enumerate(syms)}
K=dict(np.load(LAB+'/ctx.npz')); Cf=pd.DataFrame(C).ffill(limit=5).to_numpy(); RAW=pd.DataFrame(P['RAW']).ffill(limit=5).to_numpy(); adv=pd.DataFrame(P['TV']).rolling(20,min_periods=10).median().to_numpy()
yr=dates.year.to_numpy(); mo=dates.month.to_numpy(); aprl=np.r_[False,(mo[1:]==4)&(mo[:-1]==3)]; cday=dates.values.astype('datetime64[D]').astype(int).astype(float); I=lambda s:min(int(np.searchsorted(dates.values,np.datetime64(s))),nD)
mk=pd.Series(range(nD),index=dates); SIG={k:np.array(mk.groupby([dates.year,dates.month]).nth(k).values,int) for k in(0,5,10,15)}
OK=(adv>=1e7)&np.isfinite(Cf); BADS=['AURUM','SUVEN','GFLLIMITED','MIRZAINT','KESORAMIND','FEL','YESBANK']; OK[:,np.isin(syms,BADS)]=False     # price breaks mistaken for splits (us champions study)
COST=np.where(adv>=5e7,.003,.006)
s=inspect.getsource(sim.simulate); s=s[s.index('def simulate'):].replace('cs=cost[d]','pass').replace('amt*(1-cs)','amt*(1-cost[d,T[k]])').replace('(1-cs)','(1-cost[d,pj[i]])').replace('TW[k]=1./N','TW[k]=1./max(nT,5)'); assert ' cs' not in s
ns=dict(np=np); exec(s,ns); SIM=njit(cache=False,error_model='numpy')(ns['simulate'])
ST=np.load(LAB+'/st.npy'); ONE=np.ones(nD)
def run(lists,k,start,N=30,gold=False,st=False,tax=True):
    """lists: {signal day: [column, ...] best first}. Everything in the list is held, up to N; under 5 names the rest stays in cash."""
    D=sorted(lists); R=-np.ones((max(len(D),1),60),np.int64); sr=-np.ones(nD,np.int64)
    for i,d in enumerate(D): x=lists[d][:60]; R[i,:len(x)]=x; sr[d]=i
    e=K['expo'] if gold else ONE
    return SIM(C,ST,sr,R,np.ones(R.shape),e,K['GROW'] if gold else K['cash'],K['dgap'],aprl,yr-1,COST,cday,N,60,.25,start,st,tax,False,0)
def cg(n,a,b,start): i=max(I(a)-1,start); j=I(b)-1; return 100*((n[j]/n[i])**(365.25/(cday[j]-cday[i]))-1)
def dd(n,a,b,start): x=n[max(I(a)-1,start):I(b)]; return 100*(x/np.maximum.accumulate(x)-1).min()
# ---- holdings
SC=core.symbol_changes({**core.cfg(),'data':{**core.cfg()['data'],'path':LAB}}); RN={r.old:r.new for r in SC.itertuples()}
def col(s):
    for _ in range(4):
        if s in RN and RN[s]!=s and (s not in ix or not np.isfinite(C[-60:,ix[s]]).any()): s=RN[s]
    return ix.get(s)
def kday(b): d=int(np.searchsorted(dates.values,np.datetime64(b.date()))); return d+1 if d<nD and dates[d].date()==b.date() and (b.hour,b.minute)>=(15,30) else d
GEN=re.compile(r'INVESTOR EDUCATION|IEPF|^OTHERS?$|TRUST|DIRECTOR|NON ?RESIDENT|INSURANCE|CLEARING|EMPLOYEE|SUSPENSE|UNCLAIMED|BANK|MUTUAL|^NRI|GOVERNOR|PRESIDENT OF|CORPORATION OF|KEY MANAGERIAL|^BOD(Y|IES) CORP|RESIDENT|FIRMS?$|PUBLIC|RELATIVES',re.I)   # labels and institutions, not people
FL={}; miss=set()
for s_,q,b,h in shp.rows():
    j=col(s_)
    if j is None: miss.add(s_); continue
    w={}; z={}; ind={}
    for c,n,v,num in h:
        if v<1 or shp.PROM.search(c) or shp.NOTP.search(c): continue
        k=shp.who(n)
        if k: w[k]=w.get(k,0)+v; z[k]=z.get(k,0)+(num if np.isfinite(num) else 0)
        if shp.INDIV.search(c): m=re.sub(r'[^A-Z ]','',n.upper()); m=' '.join(re.sub(r'\b(MR|MRS|MS|DR|SMT|SHRI|PVT|PRIVATE|LTD|LIMITED|LLP|HUF)\b','',m).split()); m=k or m; 
        if shp.INDIV.search(c) and m and not GEN.search(m): ind[m]=max(ind.get(m,0),v) if m!=k else w.get(k,v)
    FL.setdefault(j,[]).append((q,kday(b),w,z,ind))
for j in FL:
    d={}
    for x in sorted(FL[j],key=lambda x:(x[0],x[1])): d.setdefault(x[0],x)
    FL[j]=list(d.values())
def asof(j,d):
    """Newest quarter already public on day d, not older than ~7 months."""
    r=None
    for x in FL[j]:
        if x[1]<=d and (r is None or x[0]>r[0]): r=x
    return r if r is not None and (dates[d]-r[0]).days<=215 else None
