"""VOTE 10 (paper): the average-of-3-methods mix (A1 in COMBINED_TEST.md) with the ranking model cut to what the nightly engine can compute:
no opening prices (on252, on63, id252) and no multi-year history (season), features ranked inside the 101-500 uptrend list only. Settings otherwise unchanged.
  python vote3.py test     20 start days against MID 10 and the full version (LAB_DIR: feats.npz made with range(20) start days)
  python vote3.py train    fit the model for the coming year on every finished 63-day outcome -> models/vote3_<year>.json (LAB_DIR: normal feats.npz)
  python vote3.py check    the engine's list (../../vote3.py) against this file's, on four days"""
import sys, run, agree_lab as al
from agree_lab import *
DROP=('on252','on63','id252','season')
Q_full,U_full=al.Q,al.U
names=[k for k in al.names if k not in DROP]; Q3=np.stack([pr(X[k],TL) for k in names],-1).astype('float32')
def use(lite): al.Q,al.U=(Q3,TL) if lite else (Q_full,U_full)
def scores(lite,n=5):
    use(lite); R=np.zeros((len(sd),nS))
    for a,c,p in Parallel(4,backend='multiprocessing')(delayed(al.job)(y,s) for y in range(Y0,2027) for s in range(n)): R[a,c]+=pd.Series(p).groupby(a).rank(pct=True).to_numpy()/n
    return R
if __name__=='__main__' and sys.argv[1]=='test':
    import os; f_=LAB+'/vote3_model.npz'; Rl=np.load(f_)['R'] if os.path.exists(f_) else scores(True); np.savez_compressed(f_,R=Rl); print('model',flush=True)
    for k in range(20): SIG[k]=np.array(mk.groupby([dates.year,dates.month]).nth(k).values,int)
    st=int(np.searchsorted(dates.values,np.datetime64(f'{Y0}-01-01'))); sg=lambda z,A,B:(lambda i,j:(z[j]/z[i])**(365.25/(cday[j]-cday[i]))-1)(max(np.searchsorted(dates.values,np.datetime64(A))-1,st),np.searchsorted(dates.values,np.datetime64(B))-1)
    print('| version | all | half 1 | half 2 | 2022-26 | worst fall |\n|---|---|---|---|---|---|')
    A3=combine([live(M),F['vwap'],Rl],TL)
    for n,s,N in(('MID 10',on(live(m),TM),10),('VOTE 10 (average of 3, engine version)',A3,10),('VOTE 20 (keep while top 40)',A3,20),('VOTE 30 (keep while top 60)',A3,30)):
        T=topk(s); o=[book(T,k,start=st,N=N,keep=2*N)[0] for k in range(20)]; q=[]
        for k in range(10):
            z=(o[k]+o[k+10])/2; z[:st]=1; w=z[st-1:]; q.append([sg(z,'2006-01-01','2027-01-01'),sg(z,'2006-01-01','2016-07-01'),sg(z,'2016-07-01','2027-01-01'),sg(z,'2022-01-01','2027-01-01'),(w/np.maximum.accumulate(w)-1).min()])
        print(f'| {n} | '+' | '.join(f'{100*x:.1f}' for x in np.mean(q,0))+' |',flush=True)
if __name__=='__main__' and sys.argv[1]=='train':
    y=dates[-1].year+1; tr=np.nonzero(al.use&(sd+1+H<nD))[0]; r,c=np.nonzero(fwd_ok[tr]); r=tr[r]; g=np.bincount(r,minlength=len(sd))[tr]; out=[]
    def tree(t):       # flat arrays: feature, threshold, left, right (negative = leaf), leaf values, side a missing value takes
        f,th,l,rr,lv,ml=[],[],[],[],[],[]
        def go(nd):
            if 'leaf_value' in nd: lv.append(nd['leaf_value']); return -len(lv)
            i=len(f); f.append(nd['split_feature']); th.append(nd['threshold']); ml.append(int(nd['default_left'] if nd['missing_type']=='NaN' else 0<=nd['threshold'])); l.append(0); rr.append(0); assert nd['decision_type']=='<='
            l[i]=go(nd['left_child']); rr[i]=go(nd['right_child']); return i
        go(t['tree_structure']); return [f,th,l,rr,[round(v,7) for v in lv],ml]
    for s in range(5):
        b=lgb.LGBMRanker(objective='lambdarank',lambdarank_truncation_level=20,random_state=s,**PAR).fit(Q3[r,c],np.minimum((fr[r,c]*5-1e-9).astype(int),4),group=g); out.append([tree(t) for t in b.booster_.dump_model()['tree_info']])
    os_=__import__('os'); p=ENG+f'/models/vote3_{y}.json'; os_.makedirs(ENG+'/models',exist_ok=True)
    json.dump(dict(year=y,trained_to=str(dates[-1].date()),rows=len(r),features=names,models=out),open(p,'w'),separators=(',',':')); print(p,os_.path.getsize(p),len(r),names)
if __name__=='__main__' and sys.argv[1]=='check':
    import importlib.util,core; sp=importlib.util.spec_from_file_location('vote3_engine',ENG+'/vote3.py'); E=importlib.util.module_from_spec(sp); sp.loader.exec_module(E); md=E.model(dates[-1]); E.model=lambda t: md; sys.modules['vote3']=E
    Z=P; d=dates; PW=[p for p in core.cfg()['portfolios'] if p['id']=='vote10'][0]; c=core.cfg()
    for day in('2026-12-01','2025-08-01','2024-03-01','2019-07-01'):
        e=np.searchsorted(d.values,np.datetime64(day)); s=slice(e-409,e+1); i=ix[e]; A=pd.DataFrame(Z['C'][s],index=d[s],columns=Z['syms']).dropna(axis=1,how='all'); TV=pd.DataFrame(Z['TV'][s],index=d[s],columns=Z['syms'])[A.columns]
        q=Z['RAW'][e].astype(float)/Z['C'][e]; A=A.mul(pd.Series(q,index=Z['syms'])[A.columns].fillna(1),axis=1)
        G=core.features(A,TV,pd.DataFrame({'NIFTY50':K['N'][s]},index=d[s])); t=core.momentum_scores(G,d[e],c,PW)
        on_=np.nonzero(TL[i])[0]; R=np.mean([pd.Series(v).rank(pct=True) for v in E.predict(md,Q3[i,on_])],0); m3=sum(pd.Series(v).rank(pct=True) for v in(live(M)[i,on_],F['vwap'][i,on_],R))/3; mine=[str(x) for x in syms[on_[np.argsort(-m3.to_numpy(),kind='stable')]]]
        Xe=E.table(G,d[e],list(t.index)); gap={k:round(float(np.nanmax(np.abs(Xe[k].rank(pct=True).reindex(mine)-pd.Series(Q3[i,on_,names.index(k)],index=[str(x) for x in syms[on_]]).reindex(mine)))),3) for k in names if k not in('mom','size')}
        print(day,'list',len(t),len(mine),'| same top 10:',len(set(t.index[:10])&set(mine[:10])),'| same top 20:',len(set(t.index[:20])&set(mine[:20])),'| biggest rank gaps',dict(sorted(gap.items(),key=lambda x:-x[1])[:4]),'| missing',int(np.isnan(Q3[i,on_]).sum()))
