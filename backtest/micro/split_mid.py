"""The best MID 10 versions inside the 50/50 split with the live GROWTH 10, 2017-2026, fair costs (run after growth.py)."""
from growth import *
if __name__=='__main__':
    G=growers(topk(score(101,500,50),50)); G2=growers(topk(score(101,500,20),50)); g={k:bk(G,k,S,XC) for k in OFF}; g2={k:bk(G2,k,S,XC) for k in OFF}
    for v,a,gg in(('LIVE',(101,250,50),g),('MID Rs 20',(101,250,20),g),('both books Rs 20',(101,250,20),g2),('MID 101-300',(101,300,50),g),('MID 101-300 Rs 20',(101,300,20),g),('MID 101-400',(101,400,50),g),('MID 101-400 Rs 20',(101,400,20),g),('MID 101-500 Rs 20',(101,500,20),g),('MID 101-1000 1 Cr',(101,1000,50,None,1),g)):
        m=topk(score(*a)); b={k:bk(m,k,S,XC) for k in OFF}; h=[(b[p]+b[q])/2 for p,q in MP]; x=[mix([h[p],gg[q]],(.5,.5),S) for p,q in PAIR]
        print(v,*[f'{n} {np.mean([f(y,s,e,S) for y in x]):.1f}' for n,f,s,e in(('a year',cg,'2017-01-01','2027-01-02'),('2017-20',cg,'2017-01-01','2021-01-01'),('2021-26',cg,'2021-01-01','2027-01-02'),('worst fall',dd,'2017-01-01','2027-01-02'))],flush=True)
