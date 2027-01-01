"""Part A of COMBINED_TEST.md (rules fixed there first). Needs panel.npz, ctx.npz, feats.npz, st.npy. Ranking model copied unchanged from the 1 Jan 2027 ranking test."""
from run import *
import lightgbm as lgb, json
from joblib import Parallel, delayed
for s_,d_ in [('AURUM','2020-12-23'),('SUVEN','2020-01-21'),('GFLLIMITED','2019-08-06'),('MIRZAINT','2023-03-29'),('KESORAMIND','2025-03-10'),('FEL','2016-05-11'),('YESBANK','2020-03-06')]:
    j=np.nonzero(syms.astype(str)==s_)[0]; i=int(np.searchsorted(dates.values,np.datetime64(d_))); print(s_,len(j)); rank[np.ix_((sd>=i-130)&(sd<=i+260),j)]=9999
H=63; M=uni('midsmall'); TL=trend(M); m=uni('mid'); TM=trend(m)
X={k:F[k] for k in F if k not in('C','ma50','ma200','RAW','adv')}
X.update(d50=F['C']/F['ma50'],d200=F['C']/F['ma200'],ma=F['ma50']/F['ma200'],size=-rank,vr=F['adv63']/F['adv252'],mom=live(M)); X.pop('adv252'); X.pop('adv63')
names=sorted(X); U=TL|TM; Q=np.stack([pr(X[k],U) for k in names],-1).astype('float32')
Cf=pd.DataFrame(C).ffill().to_numpy(); ok=sd+1+H<nD; fw=np.full((len(sd),nS),np.nan); fw[ok]=Cf[sd[ok]+1+H]/Cf[sd[ok]+1]-1
sig=np.zeros(len(sd),bool)
for s in SIG.values(): sig[ix[s[ix[s]>=0]]]=True
fr=pr(fw,TL); fwd_ok=TL&np.isfinite(fr); use=sig&ok&(fwd_ok.sum(1)>=20)
PAR=dict(learning_rate=.03,num_leaves=15,min_child_samples=200,subsample=.7,subsample_freq=1,colsample_bytree=.7,reg_lambda=1.,n_estimators=300,verbose=-1,n_jobs=1,deterministic=True,force_row_wise=True)
Y0=2006
def job(y,seed):
    cut=int(np.searchsorted(dates.values,np.datetime64(f'{y}-01-01'))); tr=np.nonzero(use&(sd+1+H<cut))[0]; assert dates[sd[tr].max()+1+H].year<y
    r,c=np.nonzero(fwd_ok[tr]); r=tr[r]; g=np.bincount(r,minlength=len(sd))[tr]
    b=lgb.LGBMRanker(objective='lambdarank',lambdarank_truncation_level=20,random_state=seed,**PAR).fit(Q[r,c],np.minimum((fr[r,c]*5-1e-9).astype(int),4),group=g)
    te=np.nonzero(yr[sd]==y)[0]; a,cc=np.nonzero(U[te]); return te[a],cc,b.predict(Q[te[a],cc])
on=lambda s,l: np.where(l,s,np.nan)
def combine(parts,T,need=0):
    P_=np.stack([pr(p,T) for p in parts]); avg=P_.mean(0)
    if not need: return on(avg,T)
    v=(P_>.8).sum(0); return np.where(T&(v>=need),v+avg,np.nan)
if __name__=='__main__':
    R=np.zeros((len(sd),nS)); t=time.time()
    for a,c,p in Parallel(4)(delayed(job)(y,s) for y in range(Y0,2027) for s in range(5)): R[a,c]+=pd.Series(p).groupby(a).rank(pct=True).to_numpy()/5
    np.savez_compressed(LAB+'/agree_model.npz',R=R); print('model',time.time()-t,flush=True)
    st=int(np.searchsorted(dates.values,np.datetime64(f'{Y0}-01-01'))); V_=F['vwap']; lM=live(M); lm=live(m); rng=np.random.default_rng(1); n1,n2=rng.random((2,)+R.shape)
    V=[('MID 10 (live rule)',on(lm,TM)),('A1 average rank of 3',combine([lM,V_,R],TL)),('A2 at least 2 of 3 votes',combine([lM,V_,R],TL,2)),('A3 all 3 votes',combine([lM,V_,R],TL,3)),
       ('A4 average rank of 3, MID 10 list',combine([lm,V_,R],TM)),('check: momentum alone, 101-500',on(lM,TL)),('check: momentum + holders, 101-500',combine([lM,V_],TL)),
       ('check: average, 2 random voters',combine([lM,n1,n2],TL)),('check: 2 of 3 votes, 2 random voters',combine([lM,n1,n2],TL,2))]
    rows=[]; NV={}; held={}
    for n,s in V:
        T=topk(s); e_=(yr[sd]>=Y0)&sig; held[n]=(T[e_][:,:10]>=0).sum(1).mean(); o={k:book(T,k,start=st)[0] for k in(0,5,10,15)}
        for a,b in((0,10),(5,15)):
            z=(o[a]+o[b])/2; z[:st]=1; w=z[st-1:]; q=lambda A,B:(lambda i,j:(z[j]/z[i])**(365.25/(cday[j]-cday[i]))-1)(max(np.searchsorted(dates.values,np.datetime64(A))-1,st),np.searchsorted(dates.values,np.datetime64(B))-1)
            ye=pd.Series(w,index=dates[st-1:]).resample('YE').last().pct_change().dropna()
            rows.append(dict(v=n,all=q(f'{Y0}-01-01','2027-01-01'),h1=q(f'{Y0}-01-01','2016-07-01'),h2=q('2016-07-01','2027-01-01'),since18=q('2018-01-01','2027-01-01'),dd=(w/np.maximum.accumulate(w)-1).min(),wy=ye.min(),pair=a,years={int(k.year):round(float(x),3) for k,x in ye.items()})); NV[(n,a)]=w
    D=pd.DataFrame(rows); D.to_json(LAB+'/agree_runs.json',orient='records'); G=D.groupby('v',sort=False)[['all','h1','h2','since18','dd','wy']].mean()*100
    me=np.array(mk.groupby([dates.year,dates.month]).max().values,int); me=me[me>=st-1]-(st-1); lr=lambda n:np.diff(np.log(np.stack([NV[(n,a)][me] for a in(0,5)])),axis=1).mean(0)
    Yv=lambda n: pd.DataFrame([r for r in D[D.v==n].years]).mean(); out='| version | %/yr | 2006 to Jun 2016 | Jul 2016 to 2026 | 2018 to 2026 | worst fall | worst year | stocks held | luck p vs MID 10 | years ahead |\n|---|---|---|---|---|---|---|---|---|---|\n'
    b0=V[0][0]
    for n in G.index:
        x=lr(n)-lr(b0); k=len(x); s0=rng.integers(k,size=(4000,k//12+1)); I_=((s0[:,:,None]+np.arange(12))%k).reshape(4000,-1)[:,:k]; p=(x[I_].mean(1)<=0).mean()
        out+=f'| {n} | '+' | '.join(f'{x_:.1f}' for x_ in G.loc[n])+f' | {held[n]:.1f} | {p:.2f} | {int((Yv(n)>Yv(b0)).sum())} of {len(Yv(n))} |\n'
    out+='\nEach start-day pair (all, half 1, half 2, worst fall): '+json.dumps({n:[[round(100*x,1) for x in r] for r in g[['all','h1','h2','dd']].to_numpy()] for n,g in D.groupby('v',sort=False)})
    open(LAB+'/agree_summary.md','w').write(out+'\n'); print(out,time.time()-t)
