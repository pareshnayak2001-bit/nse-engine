"""Checks on the one rule that passed (live momentum score, all sizes, top 20, renewed every 2 weeks) and how many two-week winners the live lists held."""
import contextlib,io
from money import *
LAG=lambda x:np.vstack([x[:1]*np.nan,x[:-1]])
s=W(calm,g('mom')); R=topk(s); C0=Z['C']; out=[]
R5=r0.topk(r0.live(r0.uni('mid'))*np.where(r0.trend(r0.uni('mid')),1,np.nan))
def midbook(cm=1.,START=None): b={q:r0.book(R5,q,cm=cm)[0][Z['a']:] for q in(0,5,10,15)}; return [(b[0]+b[10])/2,(b[5]+b[15])/2]
def seg(vs,a,b): i=int(np.searchsorted(D.values,np.datetime64(a)))-1; j=int(np.searchsorted(D.values,np.datetime64(b)))-1; return np.mean([cg(v,i,min(j,n-1)) for v in vs])
c0=cost.copy()
def show(k,vs): out.append(dict(rule=k,**stat(vs),y05_10=seg(vs,'2005-01-01','2011-01-01'),y11_15=seg(vs,'2011-01-01','2016-01-01'),y16_20=seg(vs,'2016-01-01','2021-01-01'),y21_26=seg(vs,'2021-01-01','2027-01-02'),y17_26=seg(vs,'2017-01-01','2027-01-02'))); return vs
M1=show('MID 10',midbook()); A1=show('All sizes top 20, 2-weekly',[book(R,o,20,40,1)[0] for o in OFF]); show('All sizes top 10, 2-weekly',[book(R,o,10,20,1)[0] for o in OFF]); show('All sizes top 30, 2-weekly',[book(R,o,30,60,1)[0] for o in OFF])
for lo,hi,nm in((0,100,'largest 100 only'),(100,500,'rank 101-500'),(0,500,'rank 1-500'),(500,9999,'rank 500+ only')): show(f'top 20, {nm}',[book(topk(W(calm&(rk>lo)&(rk<=hi),g('mom'))),o,20,40,1)[0] for o in OFF])
cost*=2; show('MID 10, costs doubled',midbook(2.)); show('All sizes top 20, costs doubled',[book(R,o,20,40,1)[0] for o in OFF]); cost/=2
Cl1=np.vstack([C0[1:],C0[-1:]*np.nan])   # filled one day later
show('All sizes top 20, filled a day later',[book(R,o,20,40,1,C=C0)[0] for o in ()] or [simulate(C0,NOST,(lambda sr:np.r_[-1,sr[:-1]])(np.where(np.isin(np.arange(n),[d for d in range(a0-10+o,n,H)])|np.isin(np.arange(n),flip),ix,-1)),R,np.ones(R.shape),K['expo'],K['GROW'],K['dgap'],aprl,yr-1,cost,cday,20,40,.25,a0-9,False,True,False,0)[0] for o in OFF])
T=pd.DataFrame(out); T.to_csv('results/robust.csv',index=False,float_format='%.1f'); print(T.round(1).to_string())
a=np.mean([v/v[iA] for v in A1],0); b=np.mean([v/v[iA] for v in M1],0); Q=pd.DataFrame({'a':a,'b':b},index=D)[iA:].resample('ME').last().apply(np.log).diff().dropna(); d=(Q.a-Q.b).to_numpy(); rng=np.random.default_rng(0); N_=len(d)
x=[d[(rng.integers(0,N_,N_//12+1)[:,None]+np.arange(12)).ravel()[:N_]%N_].mean()*1200 for _ in range(3000)]; Y=pd.DataFrame({'a':a,'b':b},index=D)[iA:].resample('YE').last().pct_change().dropna(); print('lead',d.mean()*1200,'90%',np.quantile(x,[.05,.95]),'P(<=0)',np.mean(np.array(x)<=0),'monthly corr',Q.corr().iloc[0,1],'years ahead',(Y.a>Y.b).sum(),len(Y)); print((100*Y).round(0).T.to_string())
# how many winners did the lists hold
cl=pd.DataFrame(C0).ffill().to_numpy(); sy={q:i for i,q in enumerate(S)}; cols=np.array([sy.get(str(q),-1) for q in r0.syms]); res=[]
W_=[d for d in range(a0-10,n-H,H) if d>=a0]
for d in W_:
    e=np.nonzero(el[d])[0]; r_=cl[d+H,e]/cl[d,e]-1; o=np.argsort(-r_); win=set(e[o[:20]]); los=set(e[o[-20:]]); i5=r0.ix[:]; 
    dd_=d+Z['a']; k=r0.sd[r0.sd<=dd_][-1]; m10=set(cols[R5[r0.ix[k]][:10]])-{-1}; l20=set(R[ix[d]][:20])-{-1}; l100=set(R[ix[d]][:60])-{-1}
    if K['expo'][d]<1: continue
    res.append((len(e),len(m10&win)/max(1,len(m10)),len(l20&win)/max(1,len(l20)),len(m10&los)/max(1,len(m10)),len(l20&los)/max(1,len(l20)),20/len(e),len(l100&win)/20,len(l100)/len(e),len(m10&win)>0,len(l20&win)>0))
q=pd.DataFrame(res,columns='n mid10_win top20_win mid10_lose top20_lose chance top60_share_of_winners top60_share_of_shares mid10_any top20_any'.split()); print(q.mean().round(3)); print(q[-250:].mean().round(3))
