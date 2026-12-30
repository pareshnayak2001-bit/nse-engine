from paths import LAB, ENG
import numpy as np,pandas as pd,time,sys
t0=time.time(); L=LAB
Z=np.load(L+'/panel.npz',allow_pickle=True); dates=pd.DatetimeIndex(Z['dates']); syms=Z['syms']
def lg(*a): print(f'{time.time()-t0:.0f}s',*a,flush=True)
ff=lambda a: pd.DataFrame(a,index=dates).ffill(limit=5)
A=pd.DataFrame(Z['C'],index=dates); C=ff(Z['C']); O=pd.DataFrame(Z['O'],index=dates); TV=pd.DataFrame(Z['TV'],index=dates); H=pd.DataFrame(Z['H'],index=dates); Lo=pd.DataFrame(Z['L'],index=dates)
nD,nS=C.shape
None
# keep only stocks that ever trade enough to be ranked <= 700
adv=TV.rolling(20,min_periods=15).median(); n=C.notna().rolling(260,min_periods=1).sum()
ma200=C.rolling(200,min_periods=180).mean(); ma50=C.rolling(50,min_periods=45).mean()
rk=adv.where((n>=200)&(C>=5)).rank(axis=1,ascending=False); top=rk<=500
br200=(100*((C>ma200)&top).sum(axis=1)/top.sum(axis=1).replace(0,np.nan))
r=C.pct_change(fill_method=None).clip(-.6,1.5); mkt=r.where(top).mean(axis=1).fillna(0); lg('breadth, market')
pd.DataFrame({'br200':br200,'ew500':mkt,'ntop':top.sum(axis=1)}).to_csv(L+'/market.csv')
sys.path.insert(0,L); import ctx
K=ctx.build(dates,br200.to_numpy()); e=K['expo']; np.savez(L+'/ctx.npz',dates=dates.values,br200=br200.to_numpy(),mkt=mkt.to_numpy(),**K)
mk=pd.Series(range(nD),index=dates); sd=set()
for k in (0,5,10,15): sd|=set(int(v) for v in mk.groupby([dates.year,dates.month]).nth(k).values)
sd|=set(int(i)+1 for i in np.nonzero(np.diff(e)!=0)[0])
sd=np.array(sorted(x for x in sd if x>=252)); np.save(L+'/sigdays.npy',sd); lg('signal days',len(sd))
F={}
def put(k,a): F[k]=(a.to_numpy() if hasattr(a,'to_numpy') else a)[sd].astype('float32'); 
put('C',C); put('adv',adv); put('n',n); put('ma50',ma50); put('ma200',ma200); put('RAW',pd.DataFrame(Z['RAW']).ffill(limit=5))
for k,m in [('r5',5),('r21',21),('r63',63),('r126',126),('r189',189),('r252',252)]: put(k,C/C.shift(m)-1)
put('r12_1',C.shift(21)/C.shift(252)-1); put('r6_1',C.shift(21)/C.shift(126)-1); put('r12_7',C.shift(126)/C.shift(252)-1)
put('hi',C/C.rolling(252,min_periods=200).max()); put('lo',C/C.rolling(252,min_periods=200).min()); lg('returns')
vol=r.rolling(252,min_periods=200).std()*252**.5; put('vol',vol); put('vol63',r.rolling(63,min_periods=50).std()*252**.5)
dn=(r.clip(upper=0)**2).rolling(252,min_periods=200).mean()**.5*252**.5; put('dvol',dn); del dn
adv252=TV.rolling(252,min_periods=200).mean(); put('adv252',adv252); put('adv63',TV.rolling(63,min_periods=50).mean()); 
upv=TV.where(r>0,0).rolling(126,min_periods=100).sum()/TV.rolling(126,min_periods=100).sum(); put('upv',upv); del upv
put('vwap',C/((C*TV).rolling(252,min_periods=200).sum()/TV.rolling(252,min_periods=200).sum()))
put('illiq',(r.abs()/(TV/1e7)).rolling(252,min_periods=200).mean()); lg('volume')
on=np.log(O/C.shift(1)).clip(-.25,.25); idr=np.log(A/O).clip(-.25,.25)
put('on252',on.rolling(252,min_periods=200).sum()); put('id252',idr.rolling(252,min_periods=200).sum()); put('on63',on.rolling(63,min_periods=50).sum()); del on,idr; lg('overnight')
# market beta, residual momentum
x=mkt.to_numpy()[:,None]; R=r.to_numpy()
def rs(a,w): return pd.DataFrame(a).rolling(w,min_periods=int(w*.8)).mean().to_numpy()
ok=np.isfinite(R); X=np.where(ok,x,np.nan)
mx,my,mxy,mxx,myy=[rs(a,252) for a in (X,R,X*R,X*X,R*R)]
beta=(mxy-mx*my)/(mxx-mx*mx); ve=(myy-my*my)-beta**2*(mxx-mx*mx)
alpha=my-beta*mx; F['beta']=beta[sd].astype('float32'); F['resir']=(alpha/np.sqrt(np.maximum(ve,1e-10)))[sd].astype('float32')
m1x,m1y=rs(X,21),rs(R,21); F['res12_1']=((alpha*252-(m1y-beta*m1x)*21)/np.sqrt(np.maximum(ve,1e-10)))[sd].astype('float32')
F['corr']=((mxy-mx*my)/np.sqrt((mxx-mx*mx)*(myy-my*my)))[sd].astype('float32'); del mx,my,mxy,mxx,myy,beta,ve,alpha,X; lg('residual')
put('skew',r.rolling(252,min_periods=200).skew()); put('max21',r.rolling(21,min_periods=15).max())
put('pos',(r>0).where(r.notna()).rolling(252,min_periods=200).mean())
# Clenow slope x R2
lc=np.log(C.to_numpy())
for w in (90,252):
    t=np.arange(nD)[:,None].astype(float); T=np.where(np.isfinite(lc),t,np.nan)
    a,b,ab,aa,bb=[rs(v,w) for v in (T-nD/2,lc,(T-nD/2)*lc,(T-nD/2)**2,lc*lc)]
    cv=ab-a*b; va=aa-a*a; vb=bb-b*b; F[f'clen{w}']=((np.exp(cv/va*250)-1)*cv*cv/(va*vb))[sd].astype('float32')
del a,b,ab,aa,bb,lc; lg('clenow')
# same-calendar-month return in the previous 2-5 years (needs next 21 days' analogue): average of C(t-252k+21)/C(t-252k)
s=[(C.shift(252*k-21)/C.shift(252*k)-1) for k in (1,2,3,4,5)]; put('season',sum(z.fillna(0) for z in s)/sum(z.notna() for z in s).replace(0,np.nan)); del s
# max drawdown over the last 12 months at the signal day
MD=np.full((len(sd),nS),np.nan,'float32'); Ca=C.to_numpy()
for i,d in enumerate(sd):
    w=Ca[d-251:d+1]
    with np.errstate(all='ignore'): MD[i]=np.nanmin(w/np.fmax.accumulate(w,axis=0),axis=0)-1
F['mdd']=MD; lg('drawdown')
np.savez(L+'/feats.npz',sd=sd,**F)
sys.path.insert(0,L); import r17_common as rc
ST,_=rc.supertrend_down(A,H,Lo); np.save(L+'/st.npy',ST); lg('supertrend, done',len(F))
