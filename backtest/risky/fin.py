from risky import *
rng=np.random.default_rng(5);DR=[None]+[rng.choice(nS,int(.15*nS),replace=False) for _ in range(16)]
F=RULES['SBC type: cash+D/E>1']
def go(cm=1.):
    X=[books(Z0,0,d,cm) for d in DR];Y=[books(F,0,d,cm) for d in DR]
    W={'today':X,'rule in both books':Y,'rule in MID 10 only':[(y[0],x[1],.5*y[0]+.5*x[1]) for x,y in zip(X,Y)]};b=None
    for nm,V in W.items():
        T=np.array([[f(s) for s in v for f in(cg,lambda s:cg(s[:H]),lambda s:cg(s[H:]),dd)] for v in V]);b=T if b is None else b;m=T.mean(0).round(1)
        yy=np.mean([pd.concat([v[2].iloc[:1],v[2].resample('YE').last()]).pct_change().dropna() for v in V],0)
        print('cost x',cm,nm,'MID',m[:4].tolist(),'G10',m[4:8].tolist(),'SPLIT',m[8:].tolist(),'wins mid/g/split',[int((T[:,k]>b[:,k]+1e-9).sum()) for k in(0,4,8)],'worst yrs',[round(100*q) for q in yy],flush=True)
go();go(2.)
