"""Learning-to-rank test. Rules fixed beforehand in RANKING_TEST.md. Needs panel.npz, ctx.npz, feats.npz, st.npy (see README)."""
from run import *
import lightgbm as lgb, json, sys
from joblib import Parallel, delayed
H=63; M=uni('midsmall'); TL=trend(M); m=uni('mid'); TM=trend(m)
X={k:F[k] for k in F if k not in('C','ma50','ma200','RAW','adv')}
X.update(d50=F['C']/F['ma50'],d200=F['C']/F['ma200'],ma=F['ma50']/F['ma200'],size=-rank,vr=F['adv63']/F['adv252'],mom=live(M)); X.pop('adv252'); X.pop('adv63')
names=sorted(X); U=TL|TM; Q=np.stack([pr(X[k],U) for k in names],-1).astype('float32')     # rank within that day's own list only
Cf=pd.DataFrame(C).ffill().to_numpy()      # delisted: last price
ok=sd+1+H<nD; fw=np.full((len(sd),nS),np.nan); fw[ok]=Cf[sd[ok]+1+H]/Cf[sd[ok]+1]-1
sig=np.zeros(len(sd),bool)
for s in SIG.values(): sig[ix[s[ix[s]>=0]]]=True
fr=pr(fw,TL); fwd_ok=TL&np.isfinite(fr); use=sig&ok&(fwd_ok.sum(1)>=20)
PAR=dict(learning_rate=.03,num_leaves=15,min_child_samples=200,subsample=.7,subsample_freq=1,colsample_bytree=.7,reg_lambda=1.,n_estimators=300,verbose=-1,n_jobs=1,deterministic=True,force_row_wise=True)
Y0=int(sys.argv[1]) if len(sys.argv)>1 else 2006
def job(y,kind,seed):
    cut=int(np.searchsorted(dates.values,np.datetime64(f'{y}-01-01'))); tr=np.nonzero(use&(sd+1+H<cut))[0]; assert dates[sd[tr].max()+1+H].year<y
    r,c=np.nonzero(fwd_ok[tr]); r=tr[r]; g=np.bincount(r,minlength=len(sd))[tr]; t=fr[r,c]
    if kind=='shuf':
        rng=np.random.default_rng(seed); t=t[np.lexsort((rng.random(len(r)),r))]
    if kind=='reg': b=lgb.LGBMRegressor(random_state=seed,**PAR).fit(Q[r,c],t)
    else: b=lgb.LGBMRanker(objective='lambdarank',lambdarank_truncation_level=20,random_state=seed,**PAR).fit(Q[r,c],np.minimum((t*5-1e-9).astype(int),4),group=g)
    te=np.nonzero(yr[sd]==y)[0]; a,cc=np.nonzero(U[te]); return y,kind,te[a],cc,b.predict(Q[te[a],cc]),b.booster_.feature_importance('gain')/b.booster_.feature_importance('gain').sum(),len(r)
if __name__=='__main__':
    res=Parallel(4)(delayed(job)(y,k,s) for y in range(Y0,2027) for k in('rank','reg','shuf') for s in range(5))
    S={k:np.zeros((len(sd),nS)) for k in('rank','reg','shuf')}; imp=np.zeros(len(names))
    for y,k,a,c,p,i,n in res:
        S[k][a,c]+=pd.Series(p).groupby(a).rank(pct=True).to_numpy()/5
        if k=='rank': imp+=i
    np.savez_compressed(LAB+'/rank_scores.npz',**S); on=lambda s,l: np.where(l,s,np.nan)
    st=int(np.searchsorted(dates.values,np.datetime64(f'{Y0}-01-01'))); L10=on(live(m),TM); LM=on(live(M),TL); R=S['rank']
    V=[('MID 10 (live rule)',L10),('RANK MAIN: model orders the MID 10 list',on(R,TM)),('side: model picks freely 101-500',on(R,TL)),('side: momentum picks 101-500',LM),
       ('side: half model half momentum, MID 10 list',on(pr(R,TM)+pr(L10,TM),TM)),('side: half and half, 101-500',on(pr(R,TL)+pr(LM,TL),TL)),
       ('side: plain return prediction, MID 10 list',on(S['reg'],TM)),('check: shuffled answers, MID 10 list',on(S['shuf'],TM))]
    rows=[]
    for n,s in V:
        T=topk(s); o={k:book(T,k,start=st)[0] for k in(0,5,10,15)}
        for a,b in((0,10),(5,15)):
            z=(o[a]+o[b])/2; z[:st]=1; w=z[st-1:]; q=lambda A,B:(lambda i,j:(z[j]/z[i])**(365.25/(cday[j]-cday[i]))-1)(max(np.searchsorted(dates.values,np.datetime64(A))-1,st),np.searchsorted(dates.values,np.datetime64(B))-1)
            ye=pd.Series(w,index=dates[st-1:]).resample('YE').last().pct_change().dropna()
            rows.append(dict(v=n,all=q(f'{Y0}-01-01','2027-01-01'),h1=q(f'{Y0}-01-01','2016-07-01'),h2=q('2016-07-01','2027-01-01'),since18=q('2018-01-01','2027-01-01'),dd=(w/np.maximum.accumulate(w)-1).min(),wy=ye.min(),pair=a,years={int(k.year):round(float(x),3) for k,x in ye.items()}))
    D=pd.DataFrame(rows); D.to_json(LAB+'/rank_runs.json',orient='records'); G=D.groupby('v',sort=False)[['all','h1','h2','since18','dd','wy']].mean()*100
    ic=[]; e=np.nonzero(use&(yr[sd]>=Y0))[0]
    for n,s in(('momentum',LM),('rank',R),('reg',S['reg']),('shuf',S['shuf'])):
        a=pr(np.where(fwd_ok[e],s[e],np.nan),fwd_ok[e]); b=fr[e]; c=[np.corrcoef(u[k],v[k])[0,1] for u,v,k in zip(a,b,fwd_ok[e])]; t10=[np.nanmean(np.where(u>=np.sort(u[k])[-10],fw[q],np.nan))-np.nanmean(fw[q][k]) for u,k,q in zip(a,fwd_ok[e],e)]
        ic.append(f'| {n} | {np.mean(c):.3f} | {100*np.mean(t10):.2f} |')
    out='| version | %/yr | 2006 to Jun 2016 | Jul 2016 to 2026 | 2018 to 2026 | worst fall | worst year |\n|---|---|---|---|---|---|---|\n'+'\n'.join('| '+n+' | '+' | '.join(f'{x:.1f}' for x in r)+' |' for n,r in zip(G.index,G.to_numpy()))
    out+='\n\nEach pair: '+json.dumps({n:[[round(100*x,1) for x in r] for r in g[['all','h1','h2']].to_numpy()] for n,g in D.groupby('v',sort=False)})
    out+='\n\n| order | match with next 63-day order | top 10 beat the list by, % |\n|---|---|---|\n'+'\n'.join(ic)+f'\n\nTraining rows {min(r[6] for r in res)} to {max(r[6] for r in res)}. Most used: '+', '.join(f'{names[i]} {100*imp[i]/imp.sum():.0f}%' for i in np.argsort(-imp)[:10])
    open(LAB+'/rank_summary.md','w').write(out+'\n'); print(out)
