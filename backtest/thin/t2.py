from tlib import *
import sys
rng=np.random.default_rng(1);res=[]
def rnd(m,N,s):
    return top(np.where(m,np.random.default_rng(s).random(m.shape),np.nan),N)
g=sys.argv[1]
m=GM[g];mm=mom(m);tm=np.where(trend(m),mm,np.nan)
for K in ([0] if g=='5 Cr+' else [0,1e5,5e5,1e6,2.5e6]):
    ex=dict(exact=True) if K==0 else {};kk=K or 1e5;nm='on paper' if K==0 else f'Rs {K/1e5:.0f} lakh'
    R=[book(rnd(m,20,s),20,kk,months=((s*3)%12,),**ex)[0] for s in range(8)];r={a:np.mean([x[a] for x in R]) for a in R[0]};line(f'{g} | random 20 | {nm}',r);res.append(dict(g=g,p='random',K=K,**r))
    r,_=book(top(tm,20),20,kk,**ex);line(f'{g} | momentum 20 yearly | {nm}',r);res.append(dict(g=g,p='momentum',K=K,**r))
    r,_=book(top(tm,20),20,kk,months=(0,1,2),every=3,**ex);line(f'{g} | momentum 20 quarterly | {nm}',r);res.append(dict(g=g,p='momentumQ',K=K,**r))
pd.DataFrame(res).to_csv('t2_'+g.replace(' ','_')+'.csv',index=False)
