"""GROWTH 10 (growers first inside the top 50) with each price floor and size end, and the 50/50 split, 2017-2026."""
from check import *; import core,json; from gv import V; from bs4 import BeautifulSoup; from concurrent.futures import ProcessPoolExecutor
D=LAB+'/scr/'; src=open(H_+'/../mlstop/growth.py').read(); exec(src[src.index('GS={};CF={}'):src.index("m=uni('midsmall')")])
S=S17
def growers(T,lag=7):
    O=-np.ones((len(sd),60),np.int64)
    for i,d in enumerate(sd):
        if d<S-25: continue
        t=dates[d]; s=[j for j in T[i] if j>=0 and not neg(syms[j],t)]; g=[j for j in s if yoy(syms[j],'eps',t,lag)>=.5 and yoy(syms[j],'sales',t,lag)>=.3]; o=g+[j for j in s if j not in g]; O[i,:len(o)]=o
    return O
def mix(L,w,start):
    w=np.array(w,float); c=w.copy(); out=np.ones(nD); G=[x/np.r_[x[0],x[:-1]] for x in L]
    for d in range(start+1,nD):
        c=c*[g[d] for g in G]
        if aprl[d]: t=c.sum(); mv=np.abs(c-w*t).sum()/2; t-=mv*(.006+.125*.5); c=w*t
        out[d]=c.sum()
    return out
PAIR=[(0,0),(1,5),(0,10),(1,15)]
def one(v):
    T=topk(score(*V[v]),50); R=growers(T); i=[a for a,d in enumerate(sd) if d>=S]; cov=100*np.mean([bool(GS.get(syms[j],{}).get('eps')) for a in i for j in T[a] if j>=0])
    A=('2017-01-01','2027-01-02',S); P1=('2017-01-01','2021-01-01',S); P2=('2021-01-01','2027-01-02',S); g={1.:[book(R,k,S) for k in OFF],5/3:[book(R,k,S,5/3) for k in OFF],0:[bk(R,k,S,XC) for k in OFF]}; f=lambda fn,cm,*a:np.mean([fn(n,*a) for n in g[cm]])
    m=topk(score(101,250,50)); b={k:bk(m,k,S,XC) for k in OFF}; h=[(b[p]+b[q])/2 for p,q in MP]; x=[mix([h[p],g[0][OFF.index(q)]],(.5,.5),S) for p,q in PAIR]
    return [v,f(cg,1,*A),f(cg,1,*P1),f(cg,1,*P2),f(dd,1,*A),f(wy,1,S),f(cg,5/3,*A),f(cg,5/3,*P1),f(cg,5/3,*P2),f(cg,0,*A),f(cg,0,*P1),f(cg,0,*P2),f(dd,0,*A),np.mean([cg(n,*A) for n in x]),np.mean([dd(n,*A) for n in x]),cov]
if __name__=='__main__':
    with ProcessPoolExecutor(2) as ex: T=list(ex.map(one,V))
    T=pd.DataFrame(T,columns='version,%/yr,2017-20,2021-26,worst fall,worst year,%/yr at 0.5% cost,2017-20 at 0.5%,2021-26 at 0.5%,%/yr fair cost,2017-20 fair,2021-26 fair,worst fall fair,50/50 split %/yr,split worst fall,growth data %'.split(',')); T.to_csv(H_+'/results/growth.csv',index=False,float_format='%.1f'); print(T.round(1).to_string())
