"""The closer exits on GROWTH 10 and the 50/50 mix, 2017 on."""
exec(open('growth.py').read().split("out=[f'Stock-days")[0])
from close import X,use,after,LOG
out=['| Exit | GROWTH 10 %/yr | 2017-20 | 2021-26 | worst fall | worst year | 50/50 mix %/yr | 2017-20 | 2021-26 | worst fall | worst year | GROWTH 10 exit sales a year | higher 3 months later |','|'+'---|'*13]
for k,v in X.items():
    use(v); g={}; A=[]
    for q in(0,5,10,15): g[q]=book(G7,q,start=A0)[0]; A.append(after(LOG[0]))
    b={q:book(M,q,start=A0)[0] for q in(0,5,10,15)}; A=np.vstack(A)
    a=np.mean([st(x) for x in g.values()],0); mx=np.mean([st(.25*b[p]+.25*b[q]+.5*g[p]) for p,q in((0,10),(5,15))],0); out.append(f'| {k} | '+' | '.join(f'{x:.1f}' for x in [*a,*mx])+f' | {len(A)/4/((nD-A0)/250):.1f} | '+(f'{100*np.nanmean(A[:,1]>0):.0f}%' if len(A) else '')+' |')
s='\n'.join(out); print(s); open('results/close_growth.md','w').write(s+'\n')
