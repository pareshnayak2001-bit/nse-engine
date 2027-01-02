"""20 start days for the closest versions, fair costs (check.py). LAB_DIR must hold every-day readings (../falls/feats_daily.py, then prep.py)."""
from check import *
V={'LIVE':(101,250,50),**{f'101-250, Rs {p}':(101,250,p) for p in(30,25,20,15,10)},'101-300, Rs 50':(101,300,50),'101-300, Rs 20':(101,300,20),'101-400, Rs 50':(101,400,50),'101-400, Rs 20':(101,400,20),'101-400, Rs 50, 1 Cr':(101,400,50,None,1),'101-500, Rs 50, 1 Cr':(101,500,50,None,1),'101-750, Rs 50, 1 Cr':(101,750,50,None,1),'101-1000, Rs 50, 1 Cr':(101,1000,50,None,1)}
V={k:v for k,v in V.items() if v[2] in RK}
def f20(v): R=topk(score(*V[v])); n=[bk(R,k,S,XC) for k in range(20)]; return v,np.array([[cg(a,'2000-01-01',e,S) if s is None else cg(a,s,e,S) for s,e in((None,'2027-01-02'),('2000-01-01','2013-01-01'),('2013-01-01','2027-01-02'),('2000-01-01','2007-01-01'),('2007-01-01','2013-01-01'),('2013-01-01','2020-01-01'),('2020-01-01','2027-01-02'))]+[dd(a,'2000-01-01','2027-01-02',S),dd(a,'2013-01-01','2027-01-02',S)] for a in n])
if __name__=='__main__':
    with ThreadPoolExecutor(3) as ex: T=dict(ex.map(f20,V))
    L=T['LIVE']; print(pd.DataFrame([[v,*x.mean(0),x[:,7].min(),(x[:,0]>L[:,0]).sum(),(x[:,1]>L[:,1]).sum(),(x[:,2]>L[:,2]).sum()] for v,x in T.items()],columns='version,%/yr,2000-12,2013-26,2000-06,2007-12,2013-19,2020-26,worst fall,worst fall 2013-26,worst day fall,days ahead of 20,ahead 2000-12,ahead 2013-26'.split(',')).round(1).to_string())
