"""Each limit that stopped NELCAST and SYNCOMF, one at a time, and what the live lists would have held on recent days with a Rs 20 floor."""
from check import *
d=lambda s:int(ix[I(s)]); W={'MID live':(101,250,50),'MID Rs 20':(101,250,20),'GROWTH top 50, live':(101,500,50),'GROWTH top 50, Rs 20':(101,500,20),'101-1000, Rs 20, 1 Cr':(101,1000,20,None,1),'same, no wildest-10% cut':(101,1000,20,None,1,1.)}
SC={k:score(*a) for k,a in W.items()}
for day in('2026-12-01','2026-12-15','2027-01-01'):
    i=d(day)
    for s in('NELCAST','SYNCOMF'):
        j=int(np.nonzero(syms==s)[0][0]); print(day,s,f"price {F['RAW'][i,j]:.0f}, Rs {F['adv'][i,j]/1e7:.1f} Cr, size rank {RK[0][i,j]}, swing {F['vol'][i,j]:.3f}",'| '+', '.join(f"{k} {int((x[i]>x[i,j]).sum()+1) if np.isfinite(x[i,j]) else 'no'}" for k,x in SC.items()),'| swing limit',*[f"{k} {np.nanquantile(np.where((RK[50][i]>=a)&(RK[50][i]<=b)&(F['adv'][i]>=5*FL[i]),F['vol'][i],np.nan),.9):.3f}" for k,a,b in(('MID',101,250),('GROWTH',101,500))])
    for k in('MID live','MID Rs 20'): print('  ',k,list(syms[topk(SC[k][i:i+1],12)[0]]))
# how often a MID 10 place would go to a share under Rs 50
q=[i for i,x in enumerate(sd) if x in set(SIG(0)) and x>=S00]; R=topk(SC['MID Rs 20'],10)[q]; lo=np.array([[F['RAW'][i,j]<(50 if yr[sd[i]]>=2013 else 20) for j in r_ if j>=0] for i,r_ in zip(q,R)],object); Y=np.array([yr[sd[i]] for i in q]); print('share of top-10 places under the old price floor:',{int(y):round(100*np.mean([np.mean(v) for v,z in zip(lo,Y) if z==y and len(v)])) for y in sorted(set(Y))})
print('no wildest-10% cut (extra, not in RULES.md)')
for n,a in{'MID live':(101,250,50),'MID no cut':(101,250,50,None,5,1.),'MID Rs 20 no cut':(101,250,20,None,5,1.),'101-500 no cut':(101,500,50,None,5,1.)}.items():
    R=topk(score(*a)); b=[bk(R,k,S,XC) for k in OFF]; print(n,*[f'{np.mean([f(x,*p,S) for x in b]):.1f}' for f,p in((cg,('2000-01-01','2027-01-02')),(cg,('2000-01-01','2013-01-01')),(cg,('2013-01-01','2027-01-02')),(dd,('2000-01-01','2027-01-02')))])
