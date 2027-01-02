"""The 50/50 live split, 2017-2026: every version in RULES.md on both books."""
import re; from lib import *; import ideas,time; from ideas import M0
t0=time.time(); S=A0
src=open(H_+'/../mlstop/growth.py').read(); i=src.index('GS={};CF={}'); j=src.index("m=uni('midsmall')"); import core,json; from bs4 import BeautifulSoup; D=LAB+'/scr/'; exec(src[i:j])
T0=topk(live_rank('midsmall'),50)
def growers(T,lag=7,skip=None):
    O=-np.ones((len(sd),60),np.int64)
    for i,d in enumerate(sd):
        if d<A0-25: continue
        t=dates[d]; s=[j for j in T[i] if j>=0 and not neg(syms[j],t)]
        if skip is not None: s=[j for j in s if j not in skip[i]]
        g=[j for j in s if yoy(syms[j],'eps',t,lag)>=.5 and yoy(syms[j],'sales',t,lag)>=.3]; o=g+[j for j in s if j not in g]; O[i,:len(o)]=o
    return O
n_=[sum(1 for j in T0[i] if j>=0 and GS.get(syms[j],{}).get('eps')) for i,d in enumerate(sd) if d>=A0]; q_=[(T0[i]>=0).sum() for i,d in enumerate(sd) if d>=A0]; print('growth data for',f'{100*sum(n_)/sum(q_):.0f}% of top-50 places; files',len(GS),len(CF),flush=True)
G0=growers(T0); O=[]; YR={}; NV={}
PER=[('2017-20','2017-01-01','2021-01-01'),('2021-26','2021-01-01','2027-01-02')]
def row(k,v):
    x=np.array([[cg(n,'2017-01-01','2027-01-02',S),dd(n,'2017-01-01','2027-01-02',S),*[f(n,a,b,S) for _,a,b in PER for f in(cg,dd)],deep3(n,S),yrs(n,S).min()] for n in v]); O.append([k,*x.mean(0),x[:,1].min()]); YR[k]=np.mean([yrs(n,S) for n in v],0); NV[k]=np.array(v); print(k,np.round(O[-1][1:],1),f'{time.time()-t0:.0f}s',flush=True)
def halves(b): return [(b[p]+b[q])/2 for p,q in MP]
PAIR=[(0,0),(1,5),(0,10),(1,15)]                                  # (MID 10 pair, GROWTH 10 start day): GROWTH 10 is one book, as live
def split(m,g): h=halves(m); return [mix([h[p],g[q]],(.5,.5),S) for p,q in PAIR]
m0,g0=four(M0,S),four(G0,S); hm=halves(m0)
if __name__=='__main__':
    row('MID 10 alone',hm); row('GROWTH 10 alone',list(g0.values())); base=split(m0,g0); row('LIVE 50/50',base)
    gh=halves(g0); two=[mix([hm[p],gh[p]],(.5,.5),S) for p in(0,1)]; row('GROWTH 10 in two halves',two)
    row('Both books in four parts',[mix([sum(m0.values())/4,sum(g0.values())/4],(.5,.5),S)])
    G=np.cumprod(GR); 
    for w in(10,15,20,25,33): row(f'Gold held all the time {w}%',[mix([hm[p],g0[q],G],(.5-w/200,.5-w/200,w/100),S) for p,q in PAIR])
    bn=np.mean(base,0); VM=ideas.versions('mid',M0,bn,S); VG=ideas.versions('midsmall',G0,bn,S)
    for q in(.2,.3,.5): k=f'Skip the most volatile {int(q*100)}%'; VM[k]=(topk(ideas.calm('mid',q)),{}); VG[k]=(growers(topk(ideas.calm('midsmall',q),50)),{})
    for q in(.2,.3): k=f'Skip the highest-beta {int(q*100)}%'; VM[k]=(topk(ideas.lowbeta('mid',q)),{}); VG[k]=(growers(topk(ideas.lowbeta('midsmall',q),50)),{})
    for k in VM:
        if k!='LIVE': row(k,split(four(VM[k][0],S,**VM[k][1]),four(VG[k][0],S,**VG[k][1])))
    row('No share in both books',split(m0,four(growers(T0,skip=[set(x[:10]) for x in M0]),S)))
    spx=pd.read_csv(ENG+'/backtest/crash_data/spx.csv',parse_dates=['date']).set_index('date')['v'].dropna(); fx=pd.read_csv(ENG+'/backtest/crash_data/usdinr.csv',parse_dates=['date']).set_index('date')['v'].dropna(); al=lambda s:s.reindex(s.index.union(dates)).ffill().reindex(dates); US=(al(spx)*al(fx)).to_numpy()*(1+.015/250)**np.arange(nD)
    row('S&P 500 in rupees 20%',[mix([hm[p],g0[q],US],(.4,.4,.2),S) for p,q in PAIR]); row('Gold 10% + S&P 500 10%',[mix([hm[p],g0[q],G,US],(.4,.4,.1,.1),S) for p,q in PAIR])
    if os.path.exists(LAB+'/ev5.npy'):
        E5=np.load(LAB+'/ev5.npy'); row('Results-jump book alone',[E5])
        for k,w in(('Results-jump 20%',(.4,.4,.2,0)),('Results-jump a third',(1/3,1/3,1/3,0)),('Results-jump 20% + gold 15%',(.325,.325,.2,.15)),('Results-jump 20% + gold 20%',(.3,.3,.2,.2)),('A quarter each: MID, GROWTH, results-jump, gold',(.25,)*4)): row(k,[mix([hm[p],g0[q],E5,G],w,S) for p,q in PAIR])
        row('COMBINATION: GROWTH in two halves + 20% results-jump + 15% gold',[mix([hm[p],gh[p],E5,G],(.325,.325,.2,.15),S) for p in(0,1)])
    T=pd.DataFrame(O,columns=['version','%/yr','worst fall']+[f'{p} {x}' for p,_,_ in PER for x in('%/yr','fall')]+['avg 3 deepest','worst year','worst start fall'])
    g=T[T.version.str.startswith('Gold held')|(T.version=='LIVE 50/50')].sort_values('worst fall'); T['gold line at same fall']=np.interp(T['worst fall'],g['worst fall'],g['%/yr']); T['ahead of gold line']=T['%/yr']-T['gold line at same fall']
    T.to_csv(H_+'/results/split.csv',index=False,float_format='%.1f'); print(T.round(1).to_string()); pd.DataFrame(YR,index=range(2017,2017+len(YR['LIVE 50/50']))).T.to_csv(H_+'/results/years.csv',float_format='%.1f'); np.savez_compressed(LAB+'/falls_split.npz',**NV)
