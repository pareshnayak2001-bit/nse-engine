"""Ideas on MID 10 alone, 2000-2026 (two halves, two pairs of start days)."""
from lib import *; import ideas,time
t0=time.time(); S0=START; P=[('00-08','2000-01-01','2009-01-01'),('09-16','2009-01-01','2017-01-01'),('17-26','2017-01-01','2027-01-02')]; O=[]
def add(k,v): O.append([k,*np.mean([[cg(n,'2000-01-01','2027-01-02',S0),dd(n,'2000-01-01','2027-01-02',S0),*[f(n,a,b,S0) for _,a,b in P for f in(cg,dd)],deep3(n,S0),yrs(n,S0).min()] for n in v],0)]); print(k,np.round(O[-1][1:],1),f'{time.time()-t0:.0f}s',flush=True)
NV={}
for k,(R,kw) in ideas.mid_versions(S0).items():
    b=four(R,S0,**kw); v=[(b[p]+b[q])/2 for p,q in MP]; NV[k]=v; add(k,v)
b=four(ideas.M0,S0); NV['four parts']=[sum(b.values())/4]; add('Four parts',NV['four parts'])
G=np.cumprod(GR)
for w in(10,15,20,25,33): add(f'Gold held all the time {w}%',[mix([n,G],(1-w/100,w/100),S0) for n in NV['LIVE']])
T=pd.DataFrame(O,columns=['version','%/yr','worst fall']+[f'{p} {x}' for p,_,_ in P for x in('%/yr','fall')]+['avg 3 deepest','worst year']); T.to_csv(H_+'/results/mid26.csv',index=False,float_format='%.1f'); print(T.round(1).to_string())
np.savez_compressed(LAB+'/falls_mid.npz',**{k:np.array(v) for k,v in NV.items()})
