"""Finalists on all 10 pairs of start days (day k and k+10): is it luck of the calendar?"""
import run; from run import *
Z=P; dts=dates; colmask=ks
Cd=pd.DataFrame(C,index=dates).ffill(limit=5); TV=pd.DataFrame(P['TV'][:,colmask],index=dates); r=Cd.pct_change(fill_method=None).clip(-.6,1.5); x=K['mkt']
s0=set(sd); 
for k in range(20): s0|=set(int(v) for v in mk.groupby([dates.year,dates.month]).nth(k).values)
S=np.array(sorted(v for v in s0 if v>=252)); g=lambda a:a.to_numpy()[S].astype('float32')
F2=dict(C=g(Cd),n=g(Cd.notna().rolling(260,min_periods=1).sum()),adv=g(TV.rolling(20,min_periods=15).median()),RAW=g(pd.DataFrame(P['RAW'][:,colmask]).ffill(limit=5)),ma50=g(Cd.rolling(50,min_periods=45).mean()),ma200=g(Cd.rolling(200,min_periods=180).mean()),
 hi=g(Cd/Cd.rolling(252,min_periods=200).max()),vol=g(r.rolling(252,min_periods=200).std()*252**.5),r126=g(Cd/Cd.shift(126)-1),r252=g(Cd/Cd.shift(252)-1),vwap=g(Cd/((Cd*TV).rolling(252,min_periods=200).sum()/TV.rolling(252,min_periods=200).sum())))
R_=r.to_numpy(); X=np.where(np.isfinite(R_),x[:,None],np.nan); rs=lambda a:pd.DataFrame(a).rolling(252,min_periods=201).mean().to_numpy()[S]
a,b_,ab,aa,bb=rs(X),rs(R_),rs(X*R_),rs(X*X),rs(R_*R_); be=(ab-a*b_)/(aa-a*a); F2['resir']=((b_-be*a)/np.sqrt(np.maximum(bb-b_*b_-be**2*(aa-a*a),1e-10))).astype('float32')
F.clear(); F.update(F2); run.sd=S; run.ix[:]=-1; run.ix[S]=np.arange(len(S)); y=yr[S]
el=(F['n']>=250)&np.isfinite(F['r252'])&(F['RAW']>=np.where(y>=2013,50,20)[:,None]); adv=np.where(el,F['adv'],np.nan)
a250=np.array([np.sort(v[np.isfinite(v)])[::-1][249] if np.isfinite(v).sum()>=250 else np.nan for v in adv]); a250=pd.Series(a250).ffill().bfill().to_numpy(); fl=5e7*np.minimum(1,a250/ref); adv=np.where(adv>=fl[:,None],adv,np.nan)
rk=np.full(adv.shape,9999.)
for i,v in enumerate(adv): o=np.argsort(-np.where(np.isfinite(v),v,-1)); m=np.isfinite(v).sum(); rk[i,o[:m]]=np.arange(1,m+1)
run.rank=rk
for k in range(20): run.SIG[k]=np.array([v for v in mk.groupby([dates.year,dates.month]).nth(k).values],int)
out=[]; NV={}
for u in('mid','midsmall'):
    m=(rk>=UN[u][0])&(rk<=UN[u][1]); tm=trend(m); q=lambda a:pr(a,m); l=q(live(m)); v=q(F['vwap']); e=q(F['resir'])
    for n,s in(('LIVE',l),('L+VWAP',l+v),('L+VWAP+RES',l+v+e)):
        s=topk(np.where(tm,s,np.nan))
        for N,kp in((10,20),(8,24),(8,16)):
            o=[book(s,k,N=N,keep=kp)[0] for k in range(20)]; pv=[(o[k]+o[k+10])/2 for k in range(10)]; NV[(u,n,N,kp)]=pv
            c=[st1(p) for p in pv]; g_=lambda k:np.array([z[k] for z in c]); out.append(dict(u=u,v=n,N=f'{N}/{kp}',cagr=g_('cagr').mean(),lo=g_('cagr').min(),hi=g_('cagr').max(),old=g_('old').mean(),new=g_('new').mean(),**{k:g_(k).mean() for k in('00-06','07-12','13-19','20-26')},dd=g_('dd').mean(),dd_w=g_('dd').min(),ddn=g_('dd_new').mean(),wy=g_('wy').mean(),sh=g_('sharpe').mean()))
D=pd.DataFrame(out); D.to_csv('days20.csv',index=False); print(D.round(3).to_string(index=False)); import pickle; pickle.dump(NV,open('days20.pkl','wb'))
