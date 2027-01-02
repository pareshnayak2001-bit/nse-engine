"""The fast exits on GROWTH 10 and the 50/50 mix (2017 on), then what selling next morning did against waiting for Friday."""
import io,contextlib; exec(open('growth.py').read().split("out=[f'Stock-days")[0])
from fast import V,cur,sm,below,drop,last,wi,Of,LOCKC,LOCKD,LINE; r.simulate=sm
out=['| Exit | GROWTH 10 %/yr | 2017-20 | 2021-26 | worst fall | worst year | 50/50 mix %/yr | 2017-20 | 2021-26 | worst fall | worst year |','|'+'---|'*11]
for k,v in V.items():
    cur[0]=v; f=lambda Q:{q:book(Q,q,start=A0)[0] for q in(0,5,10,15)}; g=f(G7); b=f(M)
    a=np.mean([st(x) for x in g.values()],0); mx=np.mean([st(.25*b[p]+.25*b[q]+.5*g[p]) for p,q in((0,10),(5,15))],0); out.append(f'| {k} | '+' | '.join(f'{x:.1f}' for x in [*a,*mx])+' |')
out+=['','Selling next morning against waiting for Friday (each stock-day once, all MID 10 / GROWTH 10-type holdings in the top 20 of either list)','','| Trigger, midweek | cases | Friday close vs next open: average | median | worst tenth, average | best tenth, average | Friday higher | 2013 on: average | 20%+ worse by Friday |','|---|---|---|---|---|---|---|---|---|']
Cl=pd.DataFrame(C).ffill(limit=30).to_numpy(); fri=np.array([np.nonzero(wi==w)[0][-1] for w in range(wi[-1]+1)]); R1=topk(score('mid') if 'score' in globals() else np.where(trend(uni('mid')),live(uni('mid')),np.nan))[:,:20]; m2=uni('midsmall'); m2[:,np.isin(syms.astype(str),BADS)]=False; R2=topk(np.where(trend(m2),live(m2),np.nan))[:,:20]
IN=np.zeros((nD,nS),bool); sg_=SIG[0]; sg_=[d for d in sg_ if d>=START and ix[d]>=0]
for u,d in enumerate(sg_[:-1]):
    for j in set(R1[ix[d]])|set(R2[ix[d]]):
        if j>=0: IN[d+2:sg_[u+1]+1,j]=True
E_={'closed under the line':below,'closed under the line after a 10%+ fall that day':below&drop(1,.10),'closed under the line after a 15%+ fall that day':below&drop(1,.15),'closed 10%+ under the line':np.nan_to_num(C,nan=1e18)<.9*LINE,'fell 15%+ in a day, line or not':drop(1,.15)}
for k,s in E_.items():
    seen=set(); A=[]
    for d,j in zip(*np.nonzero(s&IN&~last[:,None])):
        w=(wi[d],j)
        if w in seen or d+2>=nD or LOCKD[d+1,j]: continue
        seen.add(w); F_=fri[wi[d]]; op=Of[d+1,j]
        if op>0: A.append((Cl[F_,j]/op-1,yr[d]))
    x=np.array([a for a,_ in A]); y=np.array([b for _,b in A]); q=np.sort(x); n=max(1,len(x)//10); p=lambda z:f'{100*z:+.1f}%'
    out.append(f'| {k} | {len(x)} | {p(x.mean())} | {p(np.median(x))} | {p(q[:n].mean())} | {p(q[-n:].mean())} | {100*(x>0).mean():.0f}% | {p(x[y>=2013].mean())} | {100*(x<-.2).mean():.1f}% |')
s='\n'.join(out); print(s); open('results/fast_growth.md','w').write(s+'\n')
