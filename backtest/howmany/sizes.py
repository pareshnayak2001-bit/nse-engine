"""How many shares: every version in RULES.md. Needs LAB_DIR (daily feats, scr/)."""
import os,sys,re,time; H0=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H0+'/../falls',H0+'/../lab']
import run as r
s=open(H0+'/../lab/sim.py').read(); s=s.replace('cache=True,','').replace('nav=np.ones(nD);','nav=np.ones(nD); HH=np.full((nD,M),-1,np.int32);',1).replace('nav[d]=nv\n','nav[d]=nv; HH[d]=pj\n').replace('sumw, suml\n','HH, suml\n'); assert s.count('HH')==3
ns={'__name__':'simh'}; exec(s,ns); r.simulate=ns['simulate']
from lib import *; from joblib import Parallel,delayed
src=open(H0+'/../falls/split.py').read().split("if __name__=='__main__':")[0].replace('import ideas,time; from ideas import M0','import time; M0=topk(live_rank("mid"))'); H_=H0+'/../falls'; exec(compile(src,'split','exec'))
t0=time.time(); S0=S
def full(R,q,start,N,kx): n,_,_,_,h,_=r.book(R,q,N=N,keep=kx*N,expo=E0,GROW=grow(E0),start=start); x=sw(E0); return n*x/x[start],h
def joint(A,B):
    O=-np.ones((len(sd),120),np.int64)
    for i in range(len(sd)):
        o=[];z=set()
        for a,b in zip(A[i],B[i]):
            for j in(a,b):
                if j>=0 and j not in z: z.add(j); o.append(j)
        O[i,:len(o)]=o[:120]
    return O
def hold(hs,a=S0):
    c=[];o=0
    sets=[]
    for d in range(a,nD): sets.append(set().union(*[set(h[d][h[d]>=0]) for h in hs]))
    c=[len(x) for x in sets]; o=sum(len(x^y) for x,y in zip(sets,sets[1:])); return np.mean(c),max(c),o/((nD-a)/250)
def stats(v): return np.array([np.mean([f(n) for n in v]) for f in(lambda n:cg(n,'2017-01-01','2027-01-02',S0),lambda n:cg(n,'2017-01-01','2021-01-01',S0),lambda n:cg(n,'2021-01-01','2027-01-02',S0),lambda n:dd(n,'2017-01-01','2027-01-02',S0),lambda n:dd(n,'2017-01-01','2021-01-01',S0),lambda n:dd(n,'2021-01-01','2027-01-02',S0),lambda n:yrs(n,S0).min())])
def two(M,G,N,kx,cnt=False,Ng=None):
    m={q:full(M,q,S0,N,kx) for q in OFF}; g={q:full(G,q,S0,Ng or N,kx) for q in OFF}
    v=[mix([(m[MP[p][0]][0]+m[MP[p][1]][0])/2,g[q][0]],(.5,.5),S0) for p,q in PAIR]
    LAST['one']=[mix([m[q][0],g[q][0]],(.5,.5),S0) for q in OFF]
    return v,(np.mean([hold([m[a][1],m[b][1],g[q][1]]) for p,q in PAIR for a,b in[MP[p]]],0) if cnt else None),(np.mean([hold([m[q][1],g[q][1]]) for q in OFF],0) if cnt else None)
def one(R,N,kx,cnt=False):
    x={q:full(R,q,S0,N,kx) for q in OFF}; LAST['one']=[x[q][0] for q in OFF]; return [(x[a][0]+x[b][0])/2 for a,b in MP],(np.mean([hold([x[a][1],x[b][1]]) for a,b in MP],0) if cnt else None),(np.mean([hold([x[q][1]]) for q in OFF],0) if cnt else None)
J=joint(M0,G0); VERS={}; LAST={}
for kx in(2,3):
    for N in(5,6,7,8,9,10,12): VERS[f'Two books of {N}, keep {kx}x']=('two',N,kx)
    for N in(10,12,14,16,18,20): VERS[f'Joined list of {N}, keep {kx}x']=('J',N,kx)
    for N in(10,12,15): VERS[f'MID only {N}, keep {kx}x']=('M',N,kx); VERS[f'GROWTH only {N}, keep {kx}x']=('G',N,kx)
def go(spec,M,G,J,cnt): k,N,kx=spec; return two(M,G,N,kx,cnt) if k=='two' else one({'J':J,'M':M,'G':G}[k],N,kx,cnt)
def drop(R,bad): 
    O=-np.ones_like(R)
    for i in range(len(R)): o=[j for j in R[i] if j>=0 and not bad[j]]; O[i,:len(o)]=o
    return O
if __name__=='__main__':
    rows=[];NV={}
    for k,sp in VERS.items():
        v,c2,c1=go(sp,M0,G0,J,True); w=[stats([n]) for n in LAST['one']]; rows.append([k,*stats(v),*c2,*c1,*np.mean(w,0)[:4],min(x[0] for x in w),min(x[3] for x in w)]); NV[k]=np.array(v); NV['one '+k]=np.array(LAST['one'])
    T=pd.DataFrame(rows,columns=['version','%/yr','2017-20','2021-26','worst fall','fall 17-20','fall 21-26','worst year','shares avg','shares max','names in+out/yr','avg (one start day a book)','max ','in+out/yr ','one: %/yr','one: 17-20','one: 21-26','one: fall','one: lowest','one: deepest fall']); print(f'{time.time()-t0:.0f}s')
    np.savez_compressed(LAB+'/howmany.npz',**NV)
    sel=list(VERS)
    def seed(z):
        b=np.random.default_rng(z).random(nS)<.2; Mz,Gz=drop(M0,b),drop(G0,b); Jz=joint(Mz,Gz); return [stats(go(VERS[k],Mz,Gz,Jz,False)[0])[[0,3]] for k in sel]
    X=np.array([seed(z) for z in range(100)]); b=sel.index('Two books of 10, keep 2x')
    T['rerun mean']=X[:,:,0].mean(0); T['rerun low']=X[:,:,0].min(0); T['rerun high']=X[:,:,0].max(0); T['rerun fall']=X[:,:,1].mean(0); T['ahead of live in reruns %']=100*(X[:,:,0]>X[:,[b],0]).mean(0)
    L={k:np.log(NV[k].mean(0)[S0+1:]/NV[k].mean(0)[S0:-1]) for k in VERS}; n=nD-S0-1; rng=np.random.default_rng(1); W={k:0 for k in VERS}
    for _ in range(2000):
        j=((rng.integers(0,n,n//125+1)[:,None]+np.arange(125)).ravel()[:n])%n
        for k in VERS: W[k]+=L[k][j].sum()>L['Two books of 10, keep 2x'][j].sum()
    T['ahead in reshuffled histories %']=[W[k]/20 for k in VERS]
    T.to_csv(H0+'/results/sizes.csv',index=False,float_format='%.1f'); print(T.round(1).to_string()); print(f'{time.time()-t0:.0f}s')
