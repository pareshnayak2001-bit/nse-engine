"""Idea 3 (and the results-day signal as a share book) with real costs and tax, against MID 10 in the same test."""
import sys,os; H_=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H_,'..','twoweek')); from base import *
import run as r0; from run import uni,trend,live,topk
Z=load(); D,S=Z['D'],Z['S']; n,m=Z['C'].shape; A=Z['a']; r2=np.load(LAB+'/r2.npy'); B=pd.read_pickle(LAB+'/board.pkl'); B=B[B.md<n-2].sort_values('md'); last={}; K=[]
for j,x in zip(B.j,B.md): ok=x-last.get(j,-99)>20; K.append(ok); last[j]=x if ok else last[j]
B=B[K]; X=np.full((n,m),np.nan); X[B.md+1,B.j]=r2[B.md+1,B.j]; SG=X.copy(); X=pd.DataFrame(X).ffill(limit=75).to_numpy()     # last results reaction, at most 75 sessions old
mp={s:i for i,s in enumerate(S)}; c=np.array([mp.get(str(s),-1) for s in r0.syms]); q=r0.sd-A; Q=np.full(r0.rank.shape,np.nan); ok=q>=0; Q[ok]=np.where(c>=0,X[q[ok]][:,np.maximum(c,0)],np.nan); np.save(LAB+'/Q.npy',Q)
A0=int(np.searchsorted(r0.dates.values,np.datetime64('2010-07-01'))); cd=r0.cday; N=r0.nD-1
def cg(v,a,b): i=max(np.searchsorted(r0.dates.values,np.datetime64(a))-1,A0); j=min(np.searchsorted(r0.dates.values,np.datetime64(b))-1,N); return 100*((v[j]/v[i])**(365.25/(cd[j]-cd[i]))-1)
def st(vs): f=lambda a,b:np.mean([cg(v,a,b) for v in vs]); return dict(all=f('2010-07-01','2027-01-02'),e1=f('2010-07-01','2016-01-01'),e2=f('2016-01-01','2021-01-01'),e3=f('2021-01-01','2027-01-02'),lo=min(cg(v,'2010-07-01','2027-01-02') for v in vs),hi=max(cg(v,'2010-07-01','2027-01-02') for v in vs),fall=np.mean([100*(v[A0:]/np.maximum.accumulate(v[A0:])-1).min() for v in vs]))
def book(s,**k): R=s if s.dtype==np.int64 else topk(s); b={o:r0.book(R,o,start=A0,**k)[0] for o in(0,5,10,15)}; return [(b[0]+b[10])/2,(b[5]+b[15])/2]
W=lambda c,a:np.where(c,a,np.nan); pr=lambda a,m_:r0.pr(a,m_)
def variants(Q=Q):
    V={}; mid,ms=uni('mid'),uni('midsmall'); tm,ts=trend(mid),trend(ms); lm,ls=W(tm,live(mid)),W(ts,live(ms)); top=pd.DataFrame(ls).rank(axis=1,ascending=False).to_numpy()<=50
    V['MID 10 (live)']=lm; V['Top 50 mid+small momentum, plain top 10']=ls
    V['MID 10, skip shares whose last results fell 5%+']=W(~(Q<=-.05),lm); V['MID 10, skip shares whose last results fell 3%+']=W(~(Q<=-.03),lm)
    V['MID 10, last results up 3%+ first']=W(tm,lm+100*(Q>=.03)); V['Top 50 mid+small, last results up 3%+ first']=W(top,ls+100*(Q>=.03)); V['Top 50 mid+small, last results up 5%+ first']=W(top,ls+100*(Q>=.05)); V['Top 50 mid+small, ranked by results reaction']=W(top,np.nan_to_num(Q,nan=-1))
    V['Mid sizes: average of momentum and results reaction']=W(tm,pr(live(mid),tm)+np.nan_to_num(pr(Q,tm),nan=.4)); V['Mid+small: average of momentum and results reaction']=W(ts,pr(live(ms),ts)+np.nan_to_num(pr(Q,ts),nan=.4))
    V['Results reaction alone, mid+small uptrend']=W(ts,Q); V['Results reaction alone, any mid+small share']=W(ms,Q); return V
if __name__=='__main__':
    R=[]; NV={}
    for k,s in variants().items(): v=book(s); NV[k]=np.mean(v,0); R.append(dict(rule=k,**st(v)))
    T=pd.DataFrame(R); T.to_csv('results/books.csv',index=False,float_format='%.1f'); print(T.round(1).to_string()); print('share of MID shares with a results reading',np.isfinite(Q[r0.sd>A0][uni('mid')[r0.sd>A0]]).mean())
    for k in list(NV)[2:]:
        b='MID 10 (live)'; M=pd.DataFrame({'a':NV[k],'b':NV[b]},index=r0.dates)[A0:].resample('ME').last().apply(np.log).diff().dropna(); d=(M.a-M.b).to_numpy(); g=np.random.default_rng(0); u=len(d); x=[d[(g.integers(0,u,u//12+1)[:,None]+np.arange(12)).ravel()[:u]%u].mean()*1200 for _ in range(2000)]; print(f'{k}: {d.mean()*1200:+.1f} ({np.quantile(x,.05):+.1f} to {np.quantile(x,.95):+.1f})')
