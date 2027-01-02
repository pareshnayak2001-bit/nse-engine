"""Calm half / jumpy half with different exits, GROWTH 10 with a separate exit for its smaller shares, and the 50/50 split."""
import os; os.environ['MORE']='1'
from step1 import *; import sys; sys.path.insert(0,H0+'/../micro'); import importlib; gr=importlib.import_module('growth')
def sw_():
    for nm,a in(('MID 10 to 250',(101,250,50)),('MID 10 to 400, Rs 20',(101,400,20))):
        yield nm+': calm half live exit, jumpy half as named',tab(topk(score(*a)),lambda x:(LV,x),[x for x in X],cls=swing(*a))
S7=S17; A=('2017-01-01','2027-01-02'); B1=('2017-01-01','2021-01-01'); B2=('2021-01-01','2027-01-02')
def l3(n): return [np.mean([f(y,*p,S7) for y in n]) for f,p in((cg,A),(cg,B1),(cg,B2),(dd,A),(dd,B1),(dd,B2))]
if __name__=='__main__':
    for k,v in sw_(): print('\n##',k); print(v.to_string(index=False),flush=True)
    G=gr.growers(topk(score(101,500,50),50)); mk_={'to 250 (today)':topk(score(101,250,50)),'to 300, Rs 50':topk(score(101,300,50)),'to 400, Rs 50':topk(score(101,400,50)),'to 400, Rs 20':topk(score(101,400,20))}
    with ThreadPoolExecutor(3) as ex:
        g={x:v for x,v in zip(X,ex.map(lambda x:{q:run(G,q,S7,LV,x) for q in OFF},X))}; m={h:{x:v for x,v in zip(X,ex.map(lambda x:{q:run(R,q,S7,LV,x) for q in OFF},X))} for h,R in mk_.items()}
    c='exit for the smaller shares,a year,2017-20,2021-26,worst fall,fall 2017-20,fall 2021-26'.split(',')
    print('\n## GROWTH 10: mid live exit, smaller as named'); print(pd.DataFrame([[x,*l3(list(v.values()))] for x,v in g.items()],columns=c).round(1).to_string(index=False))
    sp=lambda a,b:[gr.mix([(a[p]+a[q])/2,b[z]],(.5,.5),S7) for (p,q),z in((MP[0],0),(MP[1],5),(MP[0],10),(MP[1],15))]
    print('\n## 50/50 split, today\'s books',np.round(l3(sp(m['to 250 (today)'][LV],g[LV])),1)); print('only GROWTH 10 changed'); print(pd.DataFrame([[x,*l3(sp(m['to 250 (today)'][LV],g[x]))] for x in X],columns=c).round(1).to_string(index=False))
    for h in list(mk_)[1:]: print(f'\n## split, MID 10 {h}, GROWTH 10 as today'); print(pd.DataFrame([[x,*l3(sp(m[h][x],g[LV]))] for x in X],columns=c).round(1).to_string(index=False))
