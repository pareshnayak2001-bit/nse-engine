from paths import LAB, ENG
from alloc import *
import whole, alloc
Z=np.load(LAB+'/alloc.npz'); nm=list(Z['names']); X=Z['nav']
print('## rolling 5-year windows: share ahead of the plan on return / with a smaller worst fall')
b=X[0]; st=np.nonzero(me)[0]; st=st[(st>=START)&(st+1250<nD)][::3]
def w5(v): return np.array([v[i+1250]/v[i]-1 for i in st]),np.array([(v[i:i+1250]/np.maximum.accumulate(v[i:i+1250])-1).min() for i in st])
br_,bd=w5(b)
for n in nm:
    if n.startswith(('EXIT funds+US to gold','EXIT funds+US to cash | Br','QUANT each','QUANT hold','MIX Book 50 / funds 10','MIX Book 60')): r_,d_=w5(X[nm.index(n)]); print(f"{n:70s} {100*(r_>br_).mean():4.0f}% {100*(d_>bd).mean():4.0f}%")
ens=np.mean([R[k][0] for k in ('NIFTY above 10-month average','NIFTY 12-month return above 0','Breadth rule (live in MID 10)','Volatility target 15%','Out at -10%, back above 200-day')],0)
E_={}
E_['5 rules vote, funds+US to gold, move by share']=sched(timed(ens,g),me,.1); E_['5 rules vote, half of funds+US to gold when 3+ say leave']=sched(timed(np.where(ens<.5,.5,1.),g),me); E_['5 rules vote, funds+US all to gold+cash when 4+ say leave']=sched(timed(np.where(ens<.25,0.,1.),h),me)
hi=N.cummax(); s_=0;o=[]
for a,p_ in zip(N.bfill().values,hi.bfill().values):
    s_=1 if a<=.8*p_ else 0 if a>=p_ else s_; o.append(s_)
o=np.array(o); W=np.tile(PLAN,(nD,1)); W[:,3]-=.075*o; W[:,1]+=.075*o; E_['Gold into funds: half the gold when NIFTY is 20% down, back at a new high']=sched(W,me,.03)
for k,T in E_.items(): J[k]=T
print('\n## more rules');
for k in E_: r_=res(k)[0]; print(f"{k:75s}",{a:round(x,1) for a,x in r_.items() if a!='v'})
print('\n## fixed mixes, and the same if gold earns 4 points a year less')
P0=PX.copy()
for w in [(.4,.35,.1,.15,0),(.4,.3,.1,.2,0),(.4,.25,.1,.25,0),(.4,.2,.1,.3,0),(.4,.1,.1,.4,0),(.5,.25,.1,.15,0),(.5,.15,.1,.25,0),(.5,.1,.1,.3,0),(.45,.25,.1,.2,0),(.5,.2,.1,.2,0)]:
    T=fix(w); l=[]
    for hc in (0,.04):
        whole.PX[:,3]=P0[:,3]*(1-hc)**((cday-cday[START])/365.25); nav,fin,_,_=sim(T); v=nav[START:]; l+=[100*(fin**(1/yrs)-1),100*(v/np.maximum.accumulate(v)-1).min()]
    whole.PX[:,3]=P0[:,3]; hb=sim(T,hair=.08); hv=hb[0][START:]; print([round(100*x) for x in w],'%.1f %.0f | gold -4: %.1f %.0f | book -8: %.1f %.0f'%(*l,100*(hb[1]**(1/yrs)-1),100*(hv/np.maximum.accumulate(hv)-1).min()))
print('\n## without any tax, cost or exit load')
sv=(whole.rate,list(COST)); whole.rate=lambda *a:0.; COST[:]=[0]*5
for n in nm:
    if n.startswith(('PLAN','EXIT funds+US to gold','QUANT each','QUANT hold')): r_=res(n)[0]; print(f"{n:70s} {r_['cagr']:.1f} {r_['dd']:.0f}")
whole.rate=sv[0]; COST[:]=sv[1]
print('\n## monthly new money: 1.5% of the first value each month, money-weighted return, worst fall of the whole')
def irr(cf,fin):
    lo,hi_=-.5,1.; t=(cday[-1]-cday)/365.25; i=np.nonzero(cf)[0]
    for _ in range(60):
        m_=(lo+hi_)/2; lo,hi_=((m_,hi_) if (1+m_)**yrs+(cf[i]*(1+m_)**t[i]).sum()<fin else (lo,m_))
    return 100*lo
def ddf(nav,cf):
    r=np.ones(nD); r[START+1:]=(nav[START+1:]-cf[START+1:])/nav[START:-1]; v=np.cumprod(r); return 100*(v/np.maximum.accumulate(v)-1)[START:].min()
base=np.tile(PLAN,(nD,1)); f=fix(PLAN)
for t,T,S in [('Plan, new money by plan',f,base)]+[(f'New money only to gold | {k}',f,timed(R[k][0],g)) for k in R]+[('New money only to funds when NIFTY is 20% down',f,np.where(o[:,None]>0,np.array([0,1.,0,0,0]),base))]:
    nav,fin,cf,_=sim(T,sip=.015,sipT=S); print(f'{t:62s} {irr(cf,fin):.2f} {ddf(nav,cf):.0f}')
