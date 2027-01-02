"""Version 4: star holdings as a tie-break or a veto inside live MID 10 and GROWTH 10."""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): import copy_test as ct
import importlib.util,base
sys_path=ct.H_+'/../falls'; import sys; sys.path.insert(0,sys_path)
import lib as fl_; from lib import *
S=ct.I('2018-08-01'); fl_.A0=S; cs=ct.syms; n2={s:i for i,s in enumerate(syms.astype(str))}
starred={}; sold={}
for i,d in enumerate(sd):
    if d<S-25: continue
    a=set(); b=set()
    for j in ct.FL:
        c=n2.get(cs[j])
        if c is None: continue
        r=ct.asof(j,d)
        if r is not None and r[2]: a.add(c)
        for w in ct.W:
            for k,t,_ in ct.ENT.get((j,w),[]):
                if 0<=d-k<=63 and t in('EXIT','CUT'): b.add(c)
    starred[i]=a; sold[i]=b
def first(T,top):   # star-held names inside the first `top` places go in front
    O=-np.ones_like(T)
    for i in range(len(T)):
        s=[j for j in T[i] if j>=0]; h=[j for j in s[:top] if j in starred.get(i,())]; o=h+[j for j in s if j not in h]; O[i,:len(o)]=o
    return O
def skip(T):
    O=-np.ones_like(T)
    for i in range(len(T)): s=[j for j in T[i] if j>=0 and j not in sold.get(i,())]; O[i,:len(s)]=s
    return O
def show(nm,T):
    v=four(T,S); v=[(v[a]+v[b])/2 for a,b in MP] if 'MID' in nm else list(v.values()); f=lambda g,a,b:np.mean([g(x,a,b,S) for x in v]); print(nm.ljust(44),*(f'{f(*q):7.1f}' for q in((cg,'2018-08-01','2027-01-02'),(cg,'2018-08-01','2023-01-01'),(cg,'2023-01-01','2027-01-02'),(dd,'2018-08-01','2027-01-02'))),flush=True)
M0=topk(live_rank('mid')); print('version / a year / to 2022 / from 2023 / worst fall'); cov=np.mean([np.mean([j in starred[i] for j in M0[i][:10] if j>=0]) for i in starred]); print(f'live MID 10 places already held by a star: {cov:.0%}')
show('MID 10 live',M0); show('MID 10, star-held in top 20 first',first(M0,20)); show('MID 10, star-held in top 40 first',first(M0,40)); show('MID 10, skip if a star cut or left (3 months)',skip(M0))
if os.path.isdir(LAB+'/scr') and len(os.listdir(LAB+'/scr'))>300:
    fl_.A0=S; import types; src=open(ENG+'/backtest/falls/split.py').read(); g=dict(globals()); g['H_']=fl_.H_; g['A0']=S
    a=src.index("src=open("); b=src.index("n_=[sum"); exec(src[a:b].replace("T0=topk(live_rank('midsmall'),50)","T0=topk(live_rank('midsmall'),50)"),g); G0=g['growers'](g['T0'])
    show('GROWTH 10 live',G0); show('GROWTH 10, star-held in top 20 first',first(G0,20)); show('GROWTH 10, star-held in top 40 first',first(G0,40)); show('GROWTH 10, skip if a star cut or left',skip(G0))
m=four(M0,S); v=[(m[a]+m[b])/2 for a,b in MP]; print('MID 10 live from Aug 2020 / to Sep 2023 / after:',*[round(np.mean([cg(x,a,b,S) for x in v]),1) for a,b in(('2020-08-01','2027-01-02'),('2020-08-01','2023-10-01'),('2023-10-01','2027-01-02'))])
