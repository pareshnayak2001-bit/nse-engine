from risky import *
rng=np.random.default_rng(5);DR=[None]+[rng.choice(nS,int(.15*nS),replace=False) for _ in range(16)]
j=list(syms).index('SBC');F=RULES['SBC type: cash+D/E>1'];G=F.copy();G[:,j]=False
V={'today':Z0,'SBC type':F,'SBC type without SBC itself':G,'SBC only':F&~G}
for end in(None,'2026-11-30'):
    b=None
    for nm,X in V.items():
        T=np.array([[f(s[:end]) for s in books(X,0,d) for f in(cg,dd)] for d in DR]);b=T if b is None else b
        print(end,nm,T.mean(0).round(1).tolist(),'split better',(T[:,4]>b[:,4]+1e-9).sum(),'mid better',(T[:,0]>b[:,0]+1e-9).sum(),'g better',(T[:,2]>b[:,2]+1e-9).sum())
