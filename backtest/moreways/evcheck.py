"""Stress test of the results-jump book and what it adds beside MID 10."""
from evlib import *; import book as bk
W=lambda c,a:np.where(c,a,np.nan); lm=W(bk.trend(bk.uni('mid')),bk.live(bk.uni('mid'))); mid=np.mean([v/v[bk.A0-1] for v in bk.book(lm)],0)[Z['a']:]; O=[]
def yr_(v): return pd.Series(v,index=D)[a0-1:].resample('YE').last().pct_change().dropna()
def line(k,v,w=np.nan): e=v[a0-1:]; O.append((k,cg(v,a0-1,n-1),cg(v,a0-1,I('2018-10-01')),cg(v,I('2018-10-01'),n-1),cg(v,a0-1,I('2016-01-01')),cg(v,I('2016-01-01'),I('2021-01-01')),cg(v,I('2021-01-01'),n-1),100*(e/np.maximum.accumulate(e)-1).min(),100*yr_(v).min(),w)); return v
def mix(a,b,w): # yearly reset each 1 April, no extra cost
    r=np.ones(n); x,y=w,1-w; 
    for d in range(a0,n):
        x*=a[d]/a[d-1]; y*=b[d]/b[d-1]; r[d]=x+y
        if ap[d]: x,y=w*r[d],(1-w)*r[d]
    return r
line('MID 10',mid); BK={}
for x in(.03,.05):
    S=(X>=x)&T.T50; f=lambda **k:ev(S,**k); v,t,w=f(); BK[x]=line(f'Results-jump book {x:.0%}',v,100*w/t); v,t,w=f(cm=2.); line('  costs doubled',v,100*w/t); v,t,w=ev(np.vstack([S[:1]*False,S[:-1]])); line('  bought a day later',v,100*w/t); v,t,w=ev(np.vstack([S[:3]*False,S[:-3]])); line('  bought three days later',v,100*w/t); v,t,w=f(st=NO); line('  no weekly exit line',v,100*w/t)
    g=np.random.default_rng(1); z=[f(pri=g.random((n,m)))[0] for _ in range(20)]; q=[cg(v,a0-1,n-1) for v in z]; print(x,'random priority 20 runs: mean',np.mean(q),'range',min(q),max(q),'2018-26',np.mean([cg(v,I('2018-10-01'),n-1) for v in z]))
    for ww in(.75,.5): line(f'  {ww:.0%} MID 10 + rest this book',mix(mid,BK[x],ww))
pl=T.T50&np.isfinite(X); v,t,w=ev(pl); line('Control: any results, strong share',v,100*w/t); v,t,w=ev((X<=0)&T.T50); line('Control: results fell, strong share',v,100*w/t); sh=np.roll(X,-30,axis=0); v,t,w=ev((sh>=.03)&T.T50); g=np.random.default_rng(0)
c=[]
for _ in range(20):
    R=np.zeros((n,m),bool); d,j=np.nonzero((X>=.03)&T.T50); 
    for a in d: u=np.nonzero(T.T50[a])[0]; R[a,g.choice(u)]=True
    c.append(ev(R)[0])
q=[cg(v,a0-1,n-1) for v in c]; print('Control: random top-50 share on the same days: mean',np.mean(q),min(q),max(q),'halves',np.mean([cg(v,a0-1,I('2018-10-01')) for v in c]),np.mean([cg(v,I('2018-10-01'),n-1) for v in c]),'fall',np.mean([100*(v[a0:]/np.maximum.accumulate(v[a0:])-1).min() for v in c]))
R=pd.DataFrame(O,columns='rule,all,2010-18,2018-26,10-15,16-20,21-26,fall,worst_year,win'.split(',')); R.to_csv('results/evcheck.csv',index=False,float_format='%.1f'); print(R.round(1).to_string())
M=pd.DataFrame({'m':mid,'e':BK[.03],'e5':BK[.05]},index=D)[a0:]; print('daily corr',M.pct_change().corr().round(2).values.tolist()); print((100*pd.DataFrame({'mid':yr_(mid),'e3':yr_(BK[.03]),'e5':yr_(BK[.05])})).round(0).T.to_string()); np.savez(LAB+'/ev.npz',e3=BK[.03],e5=BK[.05],mid=mid)
