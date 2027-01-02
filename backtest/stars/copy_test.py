"""Versions 1, 2, 3, 5, 7 and the star-held top 10 (RULES.md)."""
import json,time; from base import *
t0=time.time(); S=I('2018-08-01'); END='2027-01-02'; MID='2023-01-01'; W=list(shp.INV)
HD={}                                   # signal day -> {col: (pct by star, individuals, shares by star)}
DS=sorted(set(int(x) for k in SIG for x in SIG[k] if x>=S-25))
e=K['expo']; fl=[int(i)+1 for i in np.nonzero(np.diff(e)!=0)[0] if i+1>=S-25]; DA=sorted(set(DS)|set(fl))
for d in DA:
    o={}
    for j in FL:
        if not OK[d,j]: continue
        r=asof(j,d)
        if r is not None: o[j]=r
    HD[d]=o
print('companies with a fresh filing and Rs 1 Cr a day:',len(HD[DA[3]]),'->',len(HD[DA[-1]]),f'{time.time()-t0:.0f}s',flush=True)
val=lambda d,j,r,w: r[3].get(w,0)*RAW[d,j]
def held(d,w): o=[(val(d,j,r,w),j) for j,r in HD[d].items() if w in r[2]]; return [j for _,j in sorted(o,reverse=True)]
# entries: star absent in the filing just before (which must exist), present now
ENT={}
for j,x in FL.items():
    for a,b in zip(x[:-1],x[1:]):
        if (b[0]-a[0]).days>100: continue
        for w in set(a[2])|set(b[2]):
            p,n=a[2].get(w,0),b[2].get(w,0); t='NEW' if p==0 else 'EXIT' if n==0 else 'ADD' if n-p>=.3 else 'CUT' if p-n>=.3 else None
            if t: ENT.setdefault((j,w),[]).append((max(a[1],b[1]),t,b[0]))
def newheld(d,w,months=None):
    o=[]
    for j,r in HD[d].items():
        if w in r[2]:
            z=[k for k,t,_ in ENT.get((j,w),[]) if t=='NEW' and k<=d]
            if z and (months is None or d-z[-1]<=21*months): o.append((-z[-1],j))
    return [j for _,j in sorted(o)]
def pack(f,start=S,**k):
    """f(day) -> list. Average of four start days."""
    nv=[]; cnt=[]; extra=fl if k.get('gold') else []
    for q in(0,5,10,15):
        L={d:f(d) for d in DA if (d in set(SIG[q]) or d in extra) and d>=start-25 and d<nD-1}; cnt+=[min(len(v),k.get('N',30)) for v in L.values()]
        first=max([d for d in L if d<=start],default=min(L)); nv.append(run(L,q,first,**k)[0])
    return nv,np.mean(cnt)
ROW=[]
def rep(name,nv,cnt=np.nan,start='2018-08-01',mid=MID):
    f=lambda g,a,b:np.mean([g(x,a,b,I(start)) for x in nv]); r=dict(version=name,a_year=f(cg,start,END),first=f(cg,start,mid),second=f(cg,mid,END),fall=f(dd,start,END),shares=cnt); ROW.append(r); print(name.ljust(46),' '.join(f'{v:7.1f}' for v in list(r.values())[1:]),f'{time.time()-t0:.0f}s',flush=True)
mom=None
def momscore():
    c=pd.DataFrame(Cf); v=c.pct_change(fill_method=None).clip(-.6,1.5).rolling(252,min_periods=200).std()*252**.5; return ((c/c.shift(126)-1)/v).to_numpy(),((c/c.shift(252)-1)/v).to_numpy(),(c>c.rolling(200,min_periods=180).mean()).to_numpy()&(c.rolling(50,min_periods=45).mean()>c.rolling(200,min_periods=180).mean()).to_numpy()&(c/c.rolling(252,min_periods=200).max()>=.75).to_numpy()
if __name__=='__main__':
    print('version / a year / to 2022 / from 2023 / worst fall / shares held')
    univ=lambda d:[j for j in HD[d]]
    # average of every eligible share, monthly equal weight, same costs ignored
    x=np.ones(nD); 
    for d in range(S,nD):
        ok=OK[d-1]; r=Cf[d]/Cf[d-1]-1; x[d]=x[d-1]*(1+np.nanmean(np.clip(r[ok],-.6,1.5)))
    rep('Average share, Rs 1 Cr+ a day (no costs)',[x])
    a=lambda d,f:list(dict.fromkeys(j for _,j in sorted(((-sum(val(d,j,r,w) for w in r[2]),j) for j,r in HD[d].items() if f(r)))))
    for w in W: n,c=pack(lambda d:held(d,w)); rep(w+': all holdings',n,c)
    for w in W: n,c=pack(lambda d:newheld(d,w)); rep(w+': new names only',n,c)
    n,c=pack(lambda d:a(d,lambda r:len(r[2])>0),N=50); rep('All 18: 50 biggest stakes',n,c)
    nw=lambda d:list(dict.fromkeys(j for _,j in sorted((-max(k for w in r[2] for k,t,_ in ENT.get((j,w),[(-9,'NEW',0)]) if t=='NEW' and k<=d or k==-9),j) for j,r in HD[d].items() if r[2] and any(t=='NEW' and 0<=d-k<=252 for w in r[2] for k,t,_ in ENT.get((j,w),[])))))
    for N in(10,20,40): n,c=pack(lambda d:nw(d),N=N); rep(f'All 18: {N} newest buys',n,c)
    n,c=pack(lambda d:a(d,lambda r:len(r[2])>=2),N=40); rep('Held by 2 or more of the 18',n,c)
    m6,m12,tr=momscore(); z=lambda v:(v-np.nanmean(v))/np.nanstd(v)
    def topmom(d,N,nowstar=True):
        js=np.array([j for j,r in HD[d].items() if r[2] or not nowstar]); s=z(m6[d,js])+z(m12[d,js]); s=np.where(tr[d,js],s,np.nan); o=np.argsort(-np.where(np.isfinite(s),s,-9)); return [int(js[i]) for i in o if np.isfinite(s[i])][:N]
    def keepmom(N,star): return lambda d:topmom(d,N,star)
    for N in(10,20):
        n,c=pack(keepmom(N,True),N=N,gold=True,st=True); rep(f'Star-held, top {N} by momentum, live exits + gold',n,c)
        n,c=pack(keepmom(N,False),N=N,gold=True,st=True); rep(f'ANY share, top {N} by momentum, live exits + gold',n,c)
    # 5: no hindsight
    M=[d for d in SIG[0] if d>=S-60 and d<nD]; MD=sorted(M); hm={}; 
    for d in MD:
        if d not in HD: HD[d]={j:r for j in FL if OK[d,j] for r in [asof(j,d)] if r is not None}
    cl=pd.DataFrame(C).ffill().to_numpy(); recs=[]
    for a_,b_ in zip(MD[:-1],MD[1:]):
        al=[j for j in HD[a_]]; bm=np.mean([cl[min(b_+1,nD-1),j]/cl[a_+1,j]-1 for j in al]); g={}
        for j,r in HD[a_].items():
            x_=cl[min(b_+1,nD-1),j]/cl[a_+1,j]-1-bm
            for m in r[4]: g.setdefault(m,[]).append(x_)
        recs+= [(b_,m,len(v),np.mean(v)) for m,v in g.items() if len(v)>=5]
    R=pd.DataFrame(recs,columns=['d','who','n','x']); R.to_pickle(LAB+'/people.pkl'); print('people with 5+ published holdings in some month:',R.who.nunique())
    st5=I('2020-08-01')
    def best(d,k,rev=False):
        h=R[(R.d<=d)&(R.d>d-505)]; g=h.groupby('who').x.agg(['mean','count']); g=g[g['count']>=18]['mean'].sort_values(ascending=rev); return list(g.index[:k])
    memo={}
    def bst(d,k,rev=False):
        q=[x for x in MD if x<=d][-1]; key=(q,k,rev); memo[key]=memo.get(key) or best(q,k,rev); return memo[key]
    def hold_people(d,ppl): 
        o={}
        for j,r in HD[d].items():
            n_=sum(m in r[4] for m in ppl)
            if n_: o[j]=n_
        return [j for j,_ in sorted(o.items(),key=lambda t:-t[1])]
    for k in(5,10):
        for rev in(False,True): n,c=pack(lambda d:hold_people(d,bst(d,k,rev)),start=st5,N=40); rep(f'{"WORST" if rev else "Best"} {k} holders of the past 2 years',n,c,'2020-08-01','2023-10-01')
    rep('Average share, same window',[x],start='2020-08-01',mid='2023-10-01')
    for d in(MD[30],MD[54],MD[78],MD[-1]): print(dates[d].date(),best(d,10))
    # does skill persist: past 24 months against the next 12
    o=[]
    for i in range(24,len(MD)-12,12):
        p=R[(R.d<=MD[i])&(R.d>MD[i-24])].groupby('who').x.agg(['mean','count']); f=R[(R.d>MD[i])&(R.d<=MD[i+12])].groupby('who').x.agg(['mean','count']); q=p[p['count']>=18].join(f[f['count']>=9],rsuffix='_f',how='inner'); o.append((dates[MD[i]].date(),len(q),q['mean'].rank().corr(q['mean_f'].rank())))
    print('persistence (rank correlation, past 2 years against next year):',o)
    pd.DataFrame(ROW).to_csv(H_+'/results/copy.csv',index=False,float_format='%.1f')
