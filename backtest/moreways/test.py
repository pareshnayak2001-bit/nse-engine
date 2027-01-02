"""Ideas 1, 2: every event counted, against the average eligible share bought the same day, after 0.6% cost."""
import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','twoweek')); from base import *
Z=load(); F,Cf,Hf,Lf,Of=feats(Z); D,el,yr=Z['D'],Z['el'],Z['yr']; n,m=Cf.shape; df=pd.DataFrame
a0=int(np.searchsorted(D.values,np.datetime64('2010-02-01'))); HS=(10,21,63); fw={h:fwd(Z,Cf,Of,h)[0] for h in HS}; bs={h:np.nanmean(np.where(el,fw[h],np.nan),1) for h in HS}
r2=Cf/np.vstack([np.full((2,m),np.nan),Cf[:-2]])-1; r2=r2-np.nanmean(np.where(el,r2,np.nan),1)[:,None]; np.save(LAB+'/r2.npy',r2.astype('float32'))
rk=df(np.where(el,Z['adv'],np.nan)).rank(axis=1,ascending=False).to_numpy(); up=(F['ma200']>0)&(F['ma50_200']>0); q_=np.where(el&(rk>100)&(rk<=500),1.,np.nan); v9=np.nanquantile(F['vol252']*q_,.9,axis=1)[:,None]
T50=df(np.where((q_==1)&up&(F['hi252']>=-.25)&(F['vol252']<=v9),F['mom'],np.nan)).rank(axis=1,ascending=False).to_numpy()<=50
def tst(d,x): M=pd.Series(x).groupby(D[d].to_period('M')).mean(); return M.mean()/M.std()*len(M)**.5 if len(M)>11 else np.nan
ER=[(2010,2015),(2016,2020),(2021,2027)]; rows=[]
def add(name,d,j,c=.006):
    k=(d>=a0)&(d<n-1); d,j=d[k],j[k]; k=el[d,j]; d,j=d[k],j[k]
    if len(d)<100: return
    o=dict(event=name,cases=len(d))
    for h in HS:
        x=fw[h][d,j]; g=np.isfinite(x); e=x[g]-bs[h][d[g]]-c; o[f'lead{h}']=100*e.mean(); o[f't{h}']=tst(d[g],e)
        if h!=10:
            y=yr[d[g]]; o[f'eras{h}']=' / '.join(f'{100*e[(y>=a)&(y<=b)].mean():+.1f}' if ((y>=a)&(y<=b)).sum()>20 else 'n/a' for a,b in ER)
        if h==63: o['x20up']=100*(x[g]>=.2).mean(); o['x20down']=100*(x[g]<=-.2).mean()
    rows.append(o)
E=pd.read_pickle(LAB+'/events.pkl'); B=pd.read_pickle(LAB+'/board.pkl'); B=B[(B.md>=a0)&(B.md<n-2)]
B=B.sort_values('md'); last={}; keep=[]
for j,x in zip(B.j,B.md): ok=x-last.get(j,-99)>20; keep.append(ok); last[j]=x if ok else last[j]
B=B[keep]; L=[(k,g.d.to_numpy(),g.j.to_numpy()) for k,g in E[E.k!='results'].groupby('k')]+[('results (by board-meeting date)',B.md.to_numpy()+1,B.j.to_numpy())]
if __name__=='__main__':
    for k,d,j in L:
        k_=d<n; d,j=d[k_],j[k_]; x=r2[d,j]; add(k+': all',d,j); add(k+': up 5%+',d[x>=.05],j[x>=.05]); add(k+': small move',d[abs(x)<.05],j[abs(x)<.05]); add(k+': down 5%+',d[x<=-.05],j[x<=-.05])
    _,d,j=L[-1]; g=d<n; d,j=d[g],j[g]; x=r2[d,j]; v=F['tv1'][d,j]>=3; add('results: up 8%+ on 3 times volume',d[(x>=.08)&v],j[(x>=.08)&v]); t=T50[d,j]
    for nm,c in(('up 3%+',x>=.03),('down 3%+',x<=-.03),('between',abs(x)<.03)): add('results, live top-50 share: '+nm,d[c&t],j[c&t])
    M=el&np.isfinite(fw[21]); M[:a0]=False; q,w=np.nonzero(M); add('ANY share, any day (only costs)',q,w); q,w=np.nonzero(M&T50); add('ANY live top-50 share, any day',q,w)
    T=pd.DataFrame(rows); T.to_csv('results/events.csv',index=False,float_format='%.2f'); print(T.round(2).to_string())
    # idea 2: bought before the meeting
    for nm,s0,s1 in(('5 sessions before -> close before the meeting',-5,-1),('5 sessions before -> day after the meeting',-5,1),('day before -> day after',-1,1),('15 sessions before -> close before',-15,-1)):
        b=B[(B.d<=B.md+s0-1)&(B.md+s0-1>=a0)]; i,j=b.md.to_numpy(),b.j.to_numpy(); k=el[i+s0-1,j]; i,j=i[k],j[k]; x=Cf[i+s1,j]/Of[i+s0,j]-1; cl=Cf[np.minimum(i+s1,n-1)]; u=np.unique(i); bb=np.full(n,np.nan)
        for z in u: bb[z]=np.nanmean(np.where(el[z+s0-1],Cf[z+s1]/Of[z+s0]-1,np.nan))
        e=x-bb[i]-.006; g=np.isfinite(e); y=yr[i[g]]; print(nm,g.sum(),f'{100*e[g].mean():+.2f}% t {tst(i[g],e[g]):.1f}',[round(100*e[g][(y>=a)&(y<=b)].mean(),2) for a,b in ER])
