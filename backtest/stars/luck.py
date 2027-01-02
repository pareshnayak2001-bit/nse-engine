"""Are the best copies better than chance? Every share an investor held is swapped for a random share of similar daily trading (fixed for the whole test), 200 times. Plus index numbers and the 45% question."""
from copy_test import *
import io,urllib.request
from concurrent.futures import ThreadPoolExecutor
cl=pd.DataFrame(C).ffill().to_numpy(); rng=np.random.default_rng(7); SD=[d for d in SIG[0] if S-25<=d<nD-1]
st=max(d for d in SD if d<=S)
def one(w,f):
    L={d:f(d,w) for d in SD}; base=cg(run(L,0,st)[0],'2018-08-01',END,S); o=[]
    fst={}
    for d in SD:
        for j in L[d]: fst.setdefault(j,d)
    pool={j:(lambda js:js[np.argsort(np.abs(np.log(adv[d,js])-np.log(adv[d,j])))[:100]])(np.nonzero(OK[d])[0]) for j,d in fst.items()}
    for _ in range(200): m={j:int(rng.choice(p)) for j,p in pool.items()}; o.append(cg(run({d:list(dict.fromkeys(m[j] for j in L[d] if np.isfinite(Cf[d,m[j]]))) for d in SD},0,st)[0],'2018-08-01',END,S))
    return base,np.median(o),np.mean(np.array(o)>=base)
for w in W:
    if sum(len(held(d,w)) for d in SD)/len(SD)<5: continue
    for nm,f in(('all',held),('new',newheld)): b,m,p=one(w,f); print(f'{w} {nm}: copy {b:.1f}, random look-alikes {m:.1f}, random did as well {p:.0%}',flush=True)
# 45% question: stake-weighted value of published holdings between quarter ends
Q=sorted({x[0] for L in FL.values() for x in L if x[0]>=pd.Timestamp('2018-03-31')}); qd=[int(np.searchsorted(dates.values,np.datetime64(q)+np.timedelta64(1,'D')))-1 for q in Q]; n=[1.]; w='Mukul Agrawal'
for i,q in enumerate(Q):
    d0=qd[i]; d1=qd[i+1] if i+1<len(Q) else nD-1; h=[(j,x[3].get(w,0)*RAW[d0,j]) for j in FL for x in FL[j] if x[0]==q and w in x[2] and np.isfinite(cl[d0,j])]; v=np.array([b for _,b in h]); n.append(n[-1]*(1+(v*np.array([cl[d1,j]/cl[d0,j]-1 for j,_ in h])).sum()/v.sum()))
T=[dates[d] for d in qd]+[dates[-1]]; print('Mukul from each quarter end to now, % a year:',{str(T[i])[:7]:round(100*((n[-1]/n[i])**(365.25/(T[-1]-T[i]).days)-1)) for i in range(0,len(T)-4,2)})
b=max((((n[k]/n[i])**(365.25/(T[k]-T[i]).days)-1),str(T[i])[:7],str(T[k])[:7]) for i in range(len(T)) for k in range(i+12,len(T))); print('best 3-year+ stretch',b); print('5-year+ best',max((((n[k]/n[i])**(365.25/(T[k]-T[i]).days)-1),str(T[i])[:7],str(T[k])[:7]) for i in range(len(T)) for k in range(i+20,len(T))))
def ix_(d):
    for a in range(3):
        try: x=pd.read_csv(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'https://nsearchives.nseindia.com/content/indices/ind_close_all_{dates[d]:%d%m%Y}.csv',headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read())); z=x.set_index(x['Index Name'].str.lower())['Closing Index Value']; return [float(z.get('nifty 500')),float(z.get('nifty smallcap 250',np.nan))]
        except Exception: pass
    return [np.nan]*2
dd_=[S-1]+[d for d in SIG[0] if d>S]+[nD-1]
with ThreadPoolExecutor(4) as ex: Z=pd.DataFrame(list(ex.map(ix_,dd_)),index=[dates[d] for d in dd_],columns=['NIFTY 500','Smallcap 250'])
for c in Z: z=Z[c].dropna(); f=lambda a,b:100*((z[:b].iloc[-1]/z[a:].iloc[0])**(365.25/(z[:b].index[-1]-z[a:].index[0]).days)-1); print(c,len(z),round(f('2018-07-01','2027-01-02'),1),round(f('2018-07-01','2023-01-05'),1),round(f('2022-12-31','2027-01-02'),1),'monthly worst fall',round(100*(z/z.cummax()-1).min(),1))
