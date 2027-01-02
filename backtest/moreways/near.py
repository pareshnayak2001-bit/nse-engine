"""Does the one promising rule hold? All 20 start days, nearby settings, halves, costs doubled, results used a day later."""
from book import *; import itertools
from joblib import Parallel,delayed
ms=uni('midsmall'); ts=trend(ms); ls=W(ts,live(ms)); rkm=pd.DataFrame(ls).rank(axis=1,ascending=False).to_numpy(); lm=W(trend(uni('mid')),live(uni('mid')))
def sc(top,x): return W(rkm<=top,ls+100*(Q>=x))
def s2(vs): f=lambda a,b:np.mean([cg(v,a,b) for v in vs]); return [f('2010-07-01','2027-01-02'),f('2010-07-01','2018-10-01'),f('2018-10-01','2027-01-02'),f('2010-07-01','2016-01-01'),f('2016-01-01','2021-01-01'),f('2021-01-01','2027-01-02'),np.mean([100*(v[A0:]/np.maximum.accumulate(v[A0:])-1).min() for v in vs])]
H=['rule','all','2010-18','2018-26','10-15','16-20','21-26','fall']; o=[]
def go(k,s,**kw): o.append([k]+s2(book(s,**kw)))
go('MID 10',lm); go('top 50 plain',ls)
for t,x in itertools.product((30,40,50,60,80),(.02,.03,.05,.08)): go(f'top {t}, results up {x:.0%}+ first',sc(t,x))
for N,k in((8,16),(12,24),(15,30),(20,40)): go(f'top 50, 5%+ first, {N} shares',sc(50,.05),N=N,keep=k)
go('MID 10, costs doubled',lm,cm=2.); go('top 50, 5%+ first, costs doubled',sc(50,.05),cm=2.)
T=pd.DataFrame(o,columns=H); T.to_csv('results/near.csv',index=False,float_format='%.1f'); print(T.round(1).to_string())
