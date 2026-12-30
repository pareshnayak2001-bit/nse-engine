"""Selection-bias checks on every version run in stages 1-3: choose on one era / judge on the other, yearly walk-forward, White's reality check."""
import pickle; from run import *
R=[]
for f in('exp1','exp2','exp3'):
    for r in pickle.load(open(f+'.pkl','rb')): r['id']=f"{f}|{r.get('u','')}|{r.get('f','')}|{r.get('N','')}|{r['v']}"; R.append(r)
base=[r for r in R if r['v'].startswith('LIVE MID 10')][0]
nv=np.stack([r['_nav'] for r in R]); me=np.array(mk.groupby([dates.year,dates.month]).max().values,int); me=me[me>=START]; X=np.log(nv[:,me]); X=np.diff(X,axis=1); d=dates[me][1:]; b=X[R.index(base)] if False else np.diff(np.log(base['_nav'][me]))
ann=lambda x:np.exp(x.mean(-1)*12)-1
old=d<pd.Timestamp('2013-01-01'); print('versions',len(R),'months',X.shape[1])
for nm,a,c in(('choose on 2013-26, judge on 2000-12',~old,old),('choose on 2000-12, judge on 2013-26',old,~old)):
    o=np.argsort(-ann(X[:,a]))[:10]; print('\n'+nm,'| live there',round(ann(b[a]),3),'->',round(ann(b[c]),3),'| all versions beat live out of sample:',round((ann(X[:,c])>ann(b[c])).mean(),2),'; top 25 beat live:',round((ann(X[np.argsort(-ann(X[:,a]))[:25]][:,c])>ann(b[c])).mean(),2))
    for i in o: print('  ',R[i]['id'][:75].ljust(75),round(ann(X[i,a]),3),'->',round(ann(X[i,c]),3))
    print('  rank correlation of versions between eras',round(pd.Series(ann(X[:,a])).corr(pd.Series(ann(X[:,c])),method='spearman'),2))
# walk forward: every January hold the version with the best last 5 / 8 years
for w in(5,8):
    wf=[];lv=[]
    for y in range(2000+w,2027):
        p=(d.year>=y-w)&(d.year<y); q=d.year==y; i=np.argmax(X[:,p].mean(1)); wf.append(X[i,q]); lv.append(b[q])
    print('walk-forward',w,'y:',round(ann(np.concatenate(wf)),3),'live',round(ann(np.concatenate(lv)),3))
# White reality check (stationary bootstrap, 12-month blocks) on monthly log excess over live
rng=np.random.default_rng(1); D=X-b; n=D.shape[1]; mu=D.mean(1); T=np.sqrt(n)*mu.max(); B=2000; mx=np.empty(B); own=np.zeros(len(R))
for k in range(B):
    idx=np.empty(n,int); idx[0]=rng.integers(n)
    j=rng.random(n)<1/12
    for t in range(1,n): idx[t]=rng.integers(n) if j[t] else (idx[t-1]+1)%n
    m_=D[:,idx].mean(1); mx[k]=np.sqrt(n)*(m_-mu).max(); own+=(m_>0)
print('\nReality check: best version',R[mu.argmax()]['id'],'excess %.2f%%/yr'%(100*(np.exp(mu.max()*12)-1)),'p =',(mx>=T).mean())
o=np.argsort(-mu)[:14]
for i in o: print(R[i]['id'][:78].ljust(78),'%+.1f pts log/yr'%(1200*mu[i]),'own chance>0 %.2f'%(own[i]/B))
