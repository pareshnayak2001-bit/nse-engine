"""MID 10 with each price floor and size end, 2000-2026."""
from lib import *; from concurrent.futures import ThreadPoolExecutor
S=S00; V={'LIVE 101-250, Rs 50':(101,250,50)}
V|={f'101-250, Rs {p}':(101,250,p) for p in(30,20,10,0)}|{f'101-{h}, Rs 50':(101,h,50) for h in(300,400,500,750,1000)}|{f'101-{h}, Rs 20':(101,h,20) for h in(300,400,500,750,1000)}|{f'{a}-{b} only, Rs 50':(a,b,50) for a,b in((251,500),(501,750),(501,1000))}|{f'{a}-{b}, only Rs 10-50':(a,b,10,50) for a,b in((101,250),(101,500),(501,1000))}
V|={f'101-{h}, Rs 50, {c} Cr a day':(101,h,50,None,c) for h in(500,750,1000) for c in(2,1)}|{f'501-1000 only, Rs 50, {c} Cr a day':(501,1000,50,None,c) for c in(2,1)}|{'101-1000, Rs 20, 2 Cr a day':(101,1000,20,None,2)}
def one(v):
    R=topk(score(*V[v])); o={}
    for cm in(1.,5/3):
        b={k:book(R,k,S,cm) for k in OFF}; o[cm]=[(b[p]+b[q])/2 for p,q in MP]
    f=lambda fn,cm,*a:np.mean([fn(n,*a) for n in o[cm]]); A=('2000-01-01','2027-01-02',S); P1=('2000-01-01','2013-01-01',S); P2=('2013-01-01','2027-01-02',S); P3=('2021-01-01','2027-01-02',S)
    return [v,f(cg,1,*A),f(cg,1,*P1),f(cg,1,*P2),f(cg,1,*P3),f(dd,1,*A),f(dd,1,*P2),f(wy,1,S),f(cg,5/3,*A),f(cg,5/3,*P1),f(cg,5/3,*P2)]
if __name__=='__main__':
    with ThreadPoolExecutor(3) as ex: T=list(ex.map(one,V))
    T=pd.DataFrame(T,columns='version,%/yr,2000-12,2013-26,2021-26,worst fall,worst fall 2013-26,worst year,%/yr at 0.5% cost,2000-12 at 0.5%,2013-26 at 0.5%'.split(',')); T.to_csv(H_+'/results/mid.csv',index=False,float_format='%.1f'); print(T.round(1).to_string())
