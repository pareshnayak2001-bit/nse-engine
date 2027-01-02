"""The close versions again: 20 start days, and only the small, cheap or thin shares pay more (0.2% a side extra under Rs 50 or past size 250, 0.5% extra under Rs 5 Cr a day)."""
from lib import *; from mksim import simulate as simx; from concurrent.futures import ThreadPoolExecutor
S=S00; row=pd.Series(np.where(ix>=0,ix,np.nan)).ffill().fillna(0).to_numpy().astype(int); pl=np.where(yr[sd]>=2013,50,20)[:,None]
x=np.where(F['adv']<5*FL*.9999,.005,np.where((F['RAW']<pl)|(RK[0]>250),.002,0.)).astype('float32'); XC=x[row]; X0=np.zeros_like(XC)
def bk(R,k,start,X,N=10):
    sr=-np.ones(nD,np.int64); s=SIG(k); s=s[ix[s]>=0]; sr[s]=ix[s]; f=np.nonzero(np.diff(E)!=0)[0]+1; f=f[ix[f]>=0]; sr[f]=ix[f]
    n=simx(C,ST,sr,R,np.ones(R.shape),E,GROW,K['dgap'],aprl,yr-1,cost,cday,N,2*N,.25,start,True,True,False,0,X)[0]; return n*SW/SW[start]
if __name__=='__main__':
    V={'LIVE':(101,250,50),**{f'101-250, Rs {p}':(101,250,p) for p in(30,20,10,0)},**{f'101-300, Rs {p}':(101,300,p) for p in(50,20)},**{f'101-400, Rs {p}':(101,400,p) for p in(50,20)},**{f'101-{h}, Rs 50, {c} Cr':(101,h,50,None,c) for h in(400,500,600,750,1000) for c in(2,1)}}
    DAYS=[0,5,10,15]
    P=[('%/yr','2000-01-01','2027-01-02'),('2000-12','2000-01-01','2013-01-01'),('2013-26','2013-01-01','2027-01-02'),('2013-19','2013-01-01','2020-01-01'),('2020-26','2020-01-01','2027-01-02')]
    def one(v):
        R=topk(score(*V[v])); return v,[bk(R,k,S,XC) for k in DAYS]
    with ThreadPoolExecutor(3) as ex: T=dict(ex.map(one,V))
    L=T['LIVE']; o=[]
    for v,n in T.items():
        d=np.mean([np.diff(np.log(a[S:]))-np.diff(np.log(b[S:])) for a,b in zip(n,L)],0); g=np.random.default_rng(1); m=len(d); j=((g.integers(0,m,(2000,m//125+1))[:,:,None]+np.arange(125)).reshape(2000,-1)[:,:m])%m; z=d[j].mean(1)*25000
        o.append([v,*[np.mean([cg(a,s,e,S) for a in n]) for _,s,e in P],np.mean([dd(a,*P[0][1:],S) for a in n]),np.mean([dd(a,*P[2][1:],S) for a in n]),100*np.mean(z>0),np.quantile(z,.05),np.quantile(z,.95)])
    print(pd.DataFrame(o,columns=['version',*[p[0] for p in P],'worst fall','worst fall 2013-26','chance ahead %','low','high']).round(1).to_string())
