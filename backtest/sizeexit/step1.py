"""Each exit on a book of one category only, and MID 10 to 300 / 400 with the live exit for mid and each exit for the smaller ones."""
from xsim import *
S=S00; P=[('2000-01-01','2027-01-02'),('2000-01-01','2013-01-01'),('2013-01-01','2027-01-02'),('2020-01-01','2027-01-02')]
R0=topk(score(101,250,50)); print('same as the check simulator',np.allclose(run(R0,0,S),bk(R0,0,S,XC)))
def line(n,sold): return [*[np.mean([cg(x,a,b,S) for x in n]) for a,b in P],np.mean([dd(x,*P[0],S) for x in n]),np.mean([dd(x,*P[2],S) for x in n]),sold]
H_c='a year,2000-12,2013-26,2020-26,worst fall,fall since 2013,sales by exit a year'.split(',')
def tab(R,f,names,**k):
    def g(x): o=[run(R,q,S,*f(x),full=True,**k) for q in OFF]; return [x,*line([a[0] for a in o],np.mean([a[3] for a in o])/27)]
    with ThreadPoolExecutor(3) as ex: return pd.DataFrame(list(ex.map(g,names)),columns=['exit',*H_c]).round(1)
if __name__=='__main__':
    o={}
    for nm,a in(('mid only, 101-250',(101,250,50)),('smaller only, 251-400',(251,400,50)),('smaller only, 251-500',(251,500,50)),('smaller only, 251-500 from Rs 2 Cr',(251,500,50,None,2))): o[nm]=tab(topk(score(*a)),lambda x:(x,),X)
    for h in(300,400):
        for p in(50,20): o[f'MID 10 to {h}, Rs {p}: mid live exit, smaller as named']=tab(topk(score(101,h,p)),lambda x:(LV,x),X)
    for k,v in o.items(): print('\n##',k); print(v.to_string(index=False))
