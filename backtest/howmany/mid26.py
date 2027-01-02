"""MID alone since 2000 by number of shares."""
import contextlib,sys,os; sys.path[:0]=[os.path.dirname(os.path.abspath(__file__))+'/../falls']
from lib import *
M=topk(live_rank('mid')); print('| shares | keep | 2000-08 | 2009-16 | 2000-16 | fall 2000-16 | 2017-26 | fall 2017-26 |\n|'+'---|'*8)
for kx in(2,3):
    for N in(5,6,7,8,9,10,12,15,20):
        x={q:bk(M,q,START,N=N,keep=kx*N) for q in OFF}; v=[(x[a]+x[b])/2 for a,b in MP]; f=lambda fn,a,b:np.mean([fn(n,a,b,START) for n in v])
        print(f'| {N} | {kx}x | '+' | '.join(f'{y:.1f}' for y in(f(cg,'2000-01-01','2009-01-01'),f(cg,'2009-01-01','2017-01-01'),f(cg,'2000-01-01','2017-01-01'),f(dd,'2000-01-01','2017-01-01'),f(cg,'2017-01-01','2027-01-02'),f(dd,'2017-01-01','2027-01-02')))+' |',flush=True)
