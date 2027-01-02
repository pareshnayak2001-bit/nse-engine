"""Checks on the survivors: market-rule neighbours on the split, each big fall, rolling 3-year windows, and a paired block bootstrap of ten-year worst falls."""
import contextlib,io
with contextlib.redirect_stdout(io.StringIO()): from split import *
import midcap as mc
print('| midcap rule on both books | %/yr | fall | 17-20 fall | 21-26 fall | deep3 |\n|---|---|---|---|---|---|')
for n,e in mc.V.items():
    v=split(four(M0,S,e=e),four(G0,S,e=e)); f=lambda fn,*a:np.mean([fn(x,*a,S) for x in v]); print(f"| {n} | {f(cg,'2017-01-01','2027-01-02'):.1f} | {f(dd,'2017-01-01','2027-01-02'):.1f} | {f(dd,'2017-01-01','2021-01-01'):.1f} | {f(dd,'2021-01-01','2027-01-02'):.1f} | {np.mean([deep3(x,S) for x in v]):.1f} |",flush=True)
Z=np.load(LAB+'/falls_split.npz'); B='LIVE 50/50'; SEL=[B,'Gold held all the time 15%','Gold held all the time 25%','Results-jump 20%','Results-jump a third','Results-jump 20% + gold 15%','A quarter each: MID, GROWTH, results-jump, gold','Midcap index under 200-day average: half out']
x=Z[B].mean(0)[S:]; D=dates[S:]; pk=np.maximum.accumulate(x); z=x/pk-1; g=np.cumsum(z==0); q=pd.Series(z).groupby(g).min().nsmallest(6); print('\nBiggest falls of the live split and what the others lost between the same dates')
for h,v in q.items():
    i=np.nonzero(g==h)[0]; a=i[0]; lo=a+int(np.argmin(z[i])); print(D[a].date(),D[lo].date(),' | '.join(f'{k}: {100*(Z[k].mean(0)[S+lo]/Z[k].mean(0)[S+a]-1):.0f}' for k in SEL))
W=[np.array([[100*(y[t:t+750]/np.maximum.accumulate(y[t:t+750])-1).min() for t in range(S,nD-750,21)] for y in Z[k]]).mean(0) for k in SEL]; R3=[np.array([[y[t+750]/y[t] for t in range(S,nD-750,21)] for y in Z[k]]).mean(0) for k in SEL]
print('\n3-year windows: share with a smaller worst fall than live / higher return'); [print(k,f'{np.mean(w>W[0]+.5):.0%} / {np.mean(r_>R3[0]):.0%}, average 3-year worst fall {w.mean():.1f}') for k,w,r_ in zip(SEL,W,R3)]
L=[np.log(np.maximum(Z[k].mean(0)[S+1:],1e-9)/Z[k].mean(0)[S:-1]) for k in SEL]; n=len(L[0]); rng=np.random.default_rng(1); O=[]
for _ in range(2000):
    j=((rng.integers(0,n,n//125+1)[:,None]+np.arange(125)).ravel()[:n])%n; o=[]
    for l in L: c=np.cumsum(l[j]); o+= [100*(np.exp((c-np.maximum(np.maximum.accumulate(c),0)).min())-1),100*(np.exp(c[-1]*250/n)-1)]
    O.append(o)
O=np.array(O); print('\n2000 reshuffled ten-year histories (six-month blocks): typical worst fall, bad-case (1 in 20), return, share where fall is smaller than live')
for i,k in enumerate(SEL): print(f'{k}: {np.median(O[:,2*i]):.0f}, {np.quantile(O[:,2*i],.05):.0f}, {np.median(O[:,2*i+1]):.1f}, {np.mean(O[:,2*i]>O[:,0]):.0%}; return given up {np.median(O[:,1]-O[:,2*i+1]):.1f}')
