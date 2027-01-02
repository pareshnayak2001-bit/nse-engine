"""20 start days for the close ones (LAB_DIR = the daily folder)."""
import os; os.environ['MORE']='1'
from xsim import *; S=S00; L=topk(score(101,250,50))
V=[('today: to 250, live exit',L,LV)]+[(f'to {h}, Rs {p}: {x}',topk(score(101,h,p)),x) for h,p in((300,50),(400,20)) for x in(LV,'live line + 8% one-day fall','live line + 10% one-day fall','live line + 12% one-day fall','tighter line 10,2','trailing 15%, Fridays','trailing 15%, every day')]
def f(v): n=[run(v[1],q,S,LV,v[2]) for q in range(20)]; return np.array([[cg(a,'2000-01-01','2027-01-02',S),cg(a,'2000-01-01','2013-01-01',S),cg(a,'2013-01-01','2027-01-02',S),dd(a,'2000-01-01','2027-01-02',S),dd(a,'2013-01-01','2027-01-02',S)] for a in n])
with ThreadPoolExecutor(3) as ex: T=list(ex.map(f,V))
o=[]
for (n,_,x),t in zip(V,T):
    b=T[0] if n.startswith('to')==False else T[[i for i,v in enumerate(V) if v[0].split(':')[0]==n.split(':')[0]][0]]; o.append([n,*t.mean(0),(t[:,0]>T[0][:,0]).sum(),(t[:,0]>b[:,0]).sum(),(t[:,4]>b[:,4]).sum()])
print(pd.DataFrame(o,columns=['version','a year','2000-12','2013-26','worst fall','fall since 2013','days ahead of today (of 20)','days ahead of same book with live exit','days with smaller fall']).round(1).to_string(index=False))
