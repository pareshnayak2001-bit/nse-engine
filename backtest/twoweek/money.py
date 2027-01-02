"""Part C: money. Same book machinery, costs and tax for every rule; MID 10 is the yardstick."""
from base import *
import time; import run as r0
from sim import simulate
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
t0=time.time(); Z=load(); F,Cf,Hf,Lf,Of=feats(Z); D,S,el,yr,K=Z['D'],Z['S'],Z['el'],Z['yr'],Z['K']; n,m=Cf.shape; df=pd.DataFrame; a0=int(np.searchsorted(D.values,np.datetime64('2005-01-01')))
aprl=np.r_[False,(D.month.to_numpy()[1:]==4)&(D.month.to_numpy()[:-1]==3)]; cday=D.values.astype('datetime64[D]').astype(int).astype(float); cost=np.where(yr>=2013,.003,.005); NOST=np.zeros((n,m),bool)
OFF=(0,2,4,6,8); days=sorted({d for o in OFF for d in range(a0-10+o,n,H)}); flip=np.nonzero(np.diff(K['expo'])!=0)[0]+1
SD=np.array(sorted(set(days)|{d for d in flip if d>=a0-10})); ix=-np.ones(n,int); ix[SD]=np.arange(len(SD)); g=lambda k:F[k][SD].astype(float); E=el[SD]
rk=df(np.where(E,Z['adv'][SD],np.nan)).rank(axis=1,ascending=False).to_numpy(); up=(g('ma200')>0)&(g('ma50_200')>0); pr=lambda a:df(np.where(E,a,np.nan)).rank(axis=1,pct=True).to_numpy()
def topk(s,k=60):
    s=np.where(E&np.isfinite(s),s,-np.inf); o=np.argsort(-s,1,kind='stable')[:,:k]; v=np.take_along_axis(s,o,1); return np.where(np.isfinite(v),o,-1).astype(np.int64)
ncol=m
def book(R,o,N,keep,mkt,C=Z['C']):
    e=K['expo'] if mkt else np.ones(n); gr=K['GROW'] if mkt else K['cash']; sr=-np.ones(n,np.int64); q=[d for d in range(a0-10+o,n,H)]; sr[q]=ix[q]
    if mkt: fl=flip[ix[flip]>=0]; sr[fl]=ix[fl]
    return simulate(C,NOST,sr,R,np.ones(R.shape),e,gr,K['dgap'],aprl,yr-1,cost,cday,N,keep,.25,a0-10,False,True,False,0)
iA,iB,iC=a0-1,int(np.searchsorted(D.values,np.datetime64('2016-01-01')))-1,n-1
cg=lambda v,a,b:100*((v[b]/v[a])**(365.25/(cday[b]-cday[a]))-1); dd=lambda v:100*(v[a0:]/np.maximum.accumulate(v[a0:])-1).min()
def stat(vs,a=None): return dict(all=np.mean([cg(v,iA,iC) for v in vs]),h1=np.mean([cg(v,iA,iB) for v in vs]),h2=np.mean([cg(v,iB,iC) for v in vs]),lo=min(cg(v,iA,iC) for v in vs),hi=max(cg(v,iA,iC) for v in vs),fall=np.mean([dd(v) for v in vs]))
# learning model: aimed at being a top-20 two-week share, trained on earlier years only
f10,_=fwd(Z,Cf,Of); KEY=list(F); cl=df(Z['C']).ffill().to_numpy()
def ml():
    tr=np.arange(300,n-H-2,5); X=[];yc=[];yr_=[];dy=[]
    def fx(d,e): return np.column_stack([df(F[k][d,e]).rank(pct=True).to_numpy()[:,0].astype('float32') for k in KEY])
    for d in tr:
        e=np.nonzero(el[d]&np.isfinite(f10[d]))[0]
        if len(e)<100: continue
        v=f10[d,e]; X.append(fx(d,e)); yc.append(v>=np.sort(v)[-20]); yr_.append(pd.Series(v).rank(pct=True).to_numpy()); dy.append(np.full(len(e),d))
    X=np.vstack(X);yc=np.concatenate(yc);yr_=np.concatenate(yr_);dy=np.concatenate(dy); P1=np.full((len(SD),m),np.nan);P2=P1.copy(); print('train rows',X.shape,f'{time.time()-t0:.0f}s',flush=True)
    for Y in range(2005,2028):
        t=np.searchsorted(D.values,np.datetime64(f'{Y}-01-01')); q=dy<t-H-2; s=[i for i,d in enumerate(SD) if yr[d]==Y]
        if not s: continue
        kw=dict(max_iter=150,learning_rate=.05,max_leaf_nodes=15,min_samples_leaf=300,l2_regularization=5,random_state=0,early_stopping=False)
        a=HistGradientBoostingClassifier(**kw).fit(X[q],yc[q]); b=HistGradientBoostingRegressor(**kw).fit(X[q],yr_[q])
        for i in s:
            e=np.nonzero(E[i])[0]
            if len(e): x=fx(SD[i],e); P1[i,e]=a.predict_proba(x)[:,1]; P2[i,e]=b.predict(x)
        print(Y,f'{time.time()-t0:.0f}s',flush=True)
    np.savez(LAB+'/ml.npz',P1=P1,P2=P2); return P1,P2
P1,P2=(lambda z:(z['P1'],z['P2']))(np.load(LAB+'/ml.npz')) if os.path.exists(LAB+'/ml.npz') else ml()
tr_=up&(g('hi252')>=-.25); v9=np.nanquantile(np.where(E,g('vol252'),np.nan),.9,axis=1)[:,None]; calm=tr_&(g('vol252')<=v9); sz=(rk>100)&(rk<=250); ms=(rk>100)&(rk<=500); W=lambda c,a:np.where(c,a,np.nan)
RU={'Last 2 weeks\' biggest winners':g('r10'),'Last month\'s biggest winners':g('r21'),'Last 3 months\' biggest winners':g('r63'),'Last 2 weeks\' biggest losers (bounce)':-g('r10'),
 'Pullback: strong share, worst last 2 weeks':W(up&(pr(g('mom'))>.8),-g('r10')),'Strong share, tightest range (VCP idea)':W(calm&(pr(g('mom'))>.8),-g('squeeze')),
 'Strong share near its high, rising volume':W(up&(g('hi252')>-.1)&(pr(g('mom'))>.8),g('tv5')),'Most jumpy shares':g('vol63'),'Furthest above the 52-week low':g('lo252'),
 'Winner lookalike: average of the 5 readings with the best lift to 2015':None,'Learning model: chance of a top-20 two weeks':P1,'Learning model: expected rank':P2,
 'Learning model inside live top-50 momentum':None,'Live momentum score, all sizes, 2-weekly':W(calm,g('mom')),'Live momentum score, MID 10 sizes, 2-weekly':W(calm&sz,g('mom'))}
Lf_=pd.read_csv('results/lifts.csv').set_index('k'); z=Lf_[['wl1','wh1']]; top=z.max(axis=1).sort_values(ascending=False).index[:5]; print('lookalike readings',[(k,'high' if z.wh1[k]>z.wl1[k] else 'low') for k in top])
RU['Winner lookalike: average of the 5 readings with the best lift to 2015']=sum(pr(g(k))*(1 if z.wh1[k]>z.wl1[k] else -1) for k in top)
t50=df(W(calm&ms,g('mom'))).rank(axis=1,ascending=False).to_numpy()<=50; RU['Learning model inside live top-50 momentum']=W(t50&E,P2)
if __name__=='__main__':
    rows=[]; NAV={}
    R=r0.topk(r0.live(r0.uni('mid'))*np.where(r0.trend(r0.uni('mid')),1,np.nan)); b={q:r0.book(R,q)[0][Z['a']:] for q in(0,5,10,15)}; mid=[(b[0]+b[10])/2,(b[5]+b[15])/2]
    rows.append(dict(rule='MID 10, live rules (yardstick)',N=10,market='yes',**stat(mid),trades=np.nan)); NAV['MID 10']=np.mean([v/v[iA] for v in mid],0)
    for k,s in RU.items():
        R=topk(s)
        for N in(10,20):
            for mk in(0,1):
                q=[book(R,o,N,2*N,mk) for o in OFF]; rows.append(dict(rule=k,N=N,market='yes' if mk else 'no',**stat([x[0] for x in q]),trades=np.mean([x[1] for x in q])/((n-a0)/250),win=np.sum([x[2] for x in q])/np.sum([x[1] for x in q]))); NAV[f'{k}|{N}|{mk}']=np.mean([x[0]/x[0][iA] for x in q],0)
        print(k,f'{time.time()-t0:.0f}s',flush=True)
    # perfect foresight, for scale
    Rf=topk(np.vstack([cl[min(d+H+1,n-1)]/cl[min(d+1,n-1)] for d in SD])); q=[book(Rf,o,10,10,0)[0] for o in OFF]; rows.append(dict(rule='PERFECT FORESIGHT (impossible)',N=10,market='no',**stat(q)))
    T=pd.DataFrame(rows); T.to_csv('results/money.csv',index=False,float_format='%.2f'); print(T.round(1).to_string()); np.savez_compressed(LAB+'/navs.npz',**{f'n{i}':v for i,v in enumerate(NAV.values())},names=np.array(list(NAV)))
