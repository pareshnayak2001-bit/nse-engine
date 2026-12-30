from paths import LAB, ENG
from whole import *
import json
ma=lambda s,n:s.rolling(n).mean()
F_=pd.Series(PX[:,1],dates); G_=pd.Series(PX[:,3],dates); U_=pd.Series(PX[:,2],dates); on=lambda x:x.astype(float).to_numpy()
ok=lambda s,n:s.rolling(n).count()>=n
R={}   # share of equity to keep, 0..1, known at each close
R['NIFTY above 10-month average']=(on((N>ma(N,210))|~ok(N,210)),me)
R['NIFTY 12-month return above 0']=(on(~(N<N.shift(252))),me)
R['Trend blend, 1 to 12 months']=(np.mean([on(~(N<N.shift(21*k))) for k in(1,3,6,9,12)],0),me)
al1=np.ones(nD,bool)
R['Breadth rule (live in MID 10)']=(np.where(br<25,0,np.where(br<40,.5,1.)),al1)
R['Breadth + crash rule (live)']=(np.nan_to_num(K['expo'],nan=1.),al1)
f5=N/N.shift(5)-1; R['Crash rule only, 20 days']=(1-(f5<=-.07).rolling(20,min_periods=1).max().to_numpy(),al1)
R['Volatility target 15%']=((.15/(N.pct_change().rolling(21).std()*250**.5)).clip(upper=1).fillna(1).to_numpy(),me)
pk=0.;s_=1.;o=[];m2=ma(N,200)
for a,b in zip(N.bfill().values,m2.values):
    if s_: 
        pk=max(pk,a)
        if a<=.9*pk: s_=0.
    elif a>b: s_=1.;pk=a
    o.append(s_)
R['Out at -10%, back above 200-day']=(np.array(o),al1)
pb=pd.read_csv(LAB+'/nifty_pe.csv',parse_dates=['date']).set_index('date')['PB']; pb=al(pb); q=pb.expanding(500).rank(pct=True); R['Expensive (P/B in top 20%): half']=(np.where(q>.8,.5,1.),me)
def timed(x,to,which=(1,2)):      # which sleeves the rule moves; `to` = where the money goes
    W=np.tile(PLAN,(nD,1)); 
    for k in which: W[:,k]=PLAN[k]*x
    W=W+np.outer(1-W.sum(1),to); return W
g=np.array([0,0,0,1.,0]); c_=np.array([0,0,0,0,1.]); h=(g+c_)/2
J={}
fix=lambda w:sched(np.tile(np.array(w,float),(nD,1)),np.zeros(nD,bool))
J['PLAN 40/35/10/15, March check']=fix(PLAN)
for n,w in {'Book 100%':(1,0,0,0,0),'Funds 100%':(0,1,0,0,0),'Gold 100%':(0,0,0,1,0),'Book 50 / funds 25 / US 10 / gold 15':(.5,.25,.1,.15,0),'Book 50 / funds 10 / US 10 / gold 30':(.5,.1,.1,.3,0),'Book 40 / funds 25 / US 10 / gold 25':(.4,.25,.1,.25,0),'Book 60 / gold 40':(.6,0,0,.4,0),'Equal 25 x 4':(.25,.25,.25,.25,0),'Plan with 10% cash':(.36,.315,.09,.135,.1)}.items(): J['MIX '+n]=fix(w)
for n,(x,when) in R.items():
    J['EXIT funds+US to gold | '+n]=sched(timed(x,g),when); J['EXIT funds+US to cash | '+n]=sched(timed(x,c_),when)
    J['EXIT everything to gold+cash | '+n]=sched(timed(x,h,(0,1,2)),when)
# quant allocators, monthly, data up to that day only
ret=np.zeros((nD,5)); ret[1:]=PX[1:]/PX[:-1]-1; lr=pd.DataFrame(ret,dates)
def alloc(f):
    W=np.tile(PLAN,(nD,1)); last=PLAN
    for d in range(START,nD):
        if me[d] and d-START>=0: last=f(d)
        W[d]=last
    return sched(W,me)
own=[F_,U_,G_]
def gtaa(d): 
    w=PLAN.copy()
    for k,s in((1,F_),(2,U_),(3,G_)):
        if not s.iloc[d]>s.iloc[max(0,d-210):d+1].mean(): w[4]+=w[k]; w[k]=0
    return w
J['QUANT each asset above its own 10-month average']=alloc(gtaa)
def mom(d):   # cross-asset momentum: 60% in the best two of funds/US/gold by 12-month return, cash if below cash
    m=[PX[d,k]/PX[max(0,d-252),k]-1 for k in(1,2,3)]; w=np.zeros(5); w[0]=.4
    for i in np.argsort(m)[::-1][:2]: w[1+i if m[i]>PX[d,4]/PX[max(0,d-252),4]-1 else 4]+=.3
    return w
J['QUANT hold the best 2 of funds, US, gold (12 months)']=alloc(mom)
lb=lambda d,n:ret[max(START+1,d-n+1):d+1]
def rp(d):
    r=lb(d,756)
    if len(r)<120: return PLAN
    v=1/r[:,:4].std(0); w=np.zeros(5); w[:4]=v/v.sum(); return w
J['QUANT risk parity']=alloc(rp)
rng=np.random.default_rng(0); GR=rng.dirichlet(np.ones(4)*.9,4000); GR=np.r_[GR,np.eye(4),[PLAN[:4]]]
def opt(kind,cap=1.):
    G_c=GR[(GR.max(1)<=cap)]
    def f(d):
        r=lb(d,1250)[:,:4]
        if len(r)<500: return PLAN
        mu=r.mean(0)*250; S=np.cov(r.T)*250; m=G_c@mu; v=np.einsum('ij,jk,ik->i',G_c,S,G_c); z={'sharpe':(m-.06)/np.sqrt(v),'kelly':m-v/2,'minvar':-v}[kind]; w=np.zeros(5); w[:4]=G_c[np.argsort(-z)[:20]].mean(0); return w
    return f
J['QUANT best past Sharpe (mean-variance, 5 y)']=alloc(opt('sharpe')); J['QUANT best past Sharpe, max 50% each']=alloc(opt('sharpe',.5)); J['QUANT Kelly growth, max 50% each']=alloc(opt('kelly',.5)); J['QUANT lowest risk (min variance)']=alloc(opt('minvar'))
def vt(d):   # hold the whole plan at 12% risk
    r=lb(d,63)@PLAN; x=min(1,.12/(r.std()*250**.5)) if len(r)>40 else 1; w=PLAN*x; w[4]+=1-x; return w
J['QUANT whole plan at 12% risk']=alloc(vt)
def res(n):
    nav,fin,_,tax=sim(J[n]); v=nav[START:]; o=dict(v=n,cagr=100*(fin**(1/yrs)-1)); dd=v/np.maximum.accumulate(v)-1; o['dd']=100*dd.min()
    for k,a,b in ERA: o[k]=100*seg(nav,a,b)
    r=v[1:]/v[:-1]-1; o['sharpe']=(r.mean()*250-.06)/(r.std()*250**.5); y_=pd.Series(v,dates[START:]).resample('YE').last(); y_=np.r_[v[0],y_.values]; o['worst year']=100*(y_[1:]/y_[:-1]-1).min(); o['trades']=int(np.isfinite(J[n][START:,0]).sum())
    o['hair']=100*(sim(J[n],hair=.08)[1]**(1/yrs)-1); return o,nav
if __name__=='__main__':
    from joblib import Parallel,delayed
    O=Parallel(4)(delayed(res)(n) for n in J); D=pd.DataFrame([o for o,_ in O]); X=np.stack([v for _,v in O]); np.savez(LAB+'/alloc.npz',nav=X,names=np.array(list(J)))
    mi=np.r_[START,np.nonzero(me)[0][np.nonzero(me)[0]>START]]; Lm=np.diff(np.log(X[:,mi]),axis=1); base=Lm[0]; n=Lm.shape[1]; B=3000; rng=np.random.default_rng(1)   # paired block bootstrap, 12-month blocks
    idx=np.empty((B,n),int); idx[:,0]=rng.integers(n,size=B); jmp=rng.random((B,n))<1/12; rn=rng.integers(n,size=(B,n))
    for t in range(1,n): idx[:,t]=np.where(jmp[:,t],rn[:,t],(idx[:,t-1]+1)%n)
    E=(Lm-base)*1200; D['gap lo']=[np.quantile(e[idx].mean(1),.025) for e in E]; D['gap hi']=[np.quantile(e[idx].mean(1),.975) for e in E]
    mu=E.mean(1); mx=np.max([[ (e[idx].mean(1)-m) for e,m in zip(E,mu)]],axis=1)[0]; D['p all tries']=[(mx>=m).mean() for m in mu]
    D.round(2).to_csv(LAB+'/alloc.csv',index=False); print(D.round(1).to_string())
