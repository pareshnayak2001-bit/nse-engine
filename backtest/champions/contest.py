"""How far can luck and borrowing take the same rules? 500 pretend traders a year, each following the same method but picking at random among the day's
valid setups (and missing 30% of them), new account every 1 January, no tax, like the contest. Prints the middle, the winner and the losers."""
from common import *
from joblib import Parallel,delayed
add_random(1)
def one(k,lev,scale,seed,y):
    g=np.random.default_rng(seed*1000+y); p,j,t,s,sc=CA[k]; a,b=idx(f'{y}-01-01'),idx(f'{y+1}-01-01'); p0,p1=p[a-1],p[b]
    m=g.random(p1-p0)>.3; day=np.repeat(np.arange(a-1,b),np.diff(p[a-1:b+1]))[m]; o=np.lexsort((g.random(m.sum()),day))
    J,T,S=j[p0:p1][m][o],t[p0:p1][m][o],s[p0:p1][m][o]; q=np.zeros(nD+1,np.int64); q[a:b+1]=np.searchsorted(day[o],np.arange(a-1,b)+1); q[b+1:]=len(J)
    # yesterday's list for the first day: start on the first session of the year
    n,_,g_=go(k,a=a,b=b,tax=False,ca=(q,J,T,S,None),gross=lev,risk=CH[k]['risk']*scale); return n[-1]-1
def many(k,l,s,N,Y): return np.array([[one(k,l,s,i,y) for i in range(N)] for y in Y])
if __name__=='__main__':
    N=int(sys.argv[1]) if len(sys.argv)>1 else 500; Y=range(2006,2027)
    jobs=[(k,l,s) for k in ('minervini','kell','luk','law','random shares') for l,s in ((1.,1.),(LEV[k],2.))]
    R=Parallel(4,backend='multiprocessing')(delayed(many)(*x,N,list(Y)) for x in jobs)
    import pickle; pickle.dump(dict(zip(jobs,R)),open(LAB+'/contest.pkl','wb'))
    print('| Method | borrowing | middle trader, middle year | best of 500: middle year | best of 500: best year | losing traders, all years | traders above +100%, all years |\n'+'|---'*7+'|')
    for x,r in zip(jobs,R):
        print(f"| {x[0]} | {x[1]}x, risk x{x[2]:.0f} | {100*np.median(np.median(r,1)):.0f}% | {100*np.median(r.max(1)):.0f}% | {100*r.max():.0f}% ({2006+r.max(1).argmax()}) | {100*(r<0).mean():.0f}% | {100*(r>1).mean():.1f}% |")
