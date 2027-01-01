"""Buying at the next open after the results day itself (not waiting for the month's list): 10 slots, strong shares whose price jumped on results."""
import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','twoweek')); import contextlib,io
s=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','twoweek','patbook.py')).read()
a=s.index("@njit"); b=s.index("day=D.values"); import test as T; from base import *; from numba import njit
def rep(x,y):
    global c
    assert c.count(x)==1,x; c=c.replace(x,y)
c=s[a:b]; rep("cash*=1.06**(1/250)","cash*=GR[d]"); rep("a0,B,seed)","a0,B,GR,EX)"); rep("X[i] or age>=9","X[i] or age>=B-1 or ST[d,j]"); rep("if B==0:","if B>0:"); rep("def run(S,","def run(ST,S,")
rep("c=np.nonzero(S[d-1])[0]","c=np.nonzero(S[d-1]&(EX[d-1]>=1))[0]"); exec(c)
Z=T.Z; n,m=T.n,T.m; D=T.D; yr=T.yr; r2=T.r2; B=T.B; Of,Cf,F=T.Of,T.Cf,T.F; _,lock=fwd(Z,Cf,Of); cl=pd.DataFrame(Z['C']).ffill().to_numpy(); tr=np.isfinite(Z['C']); low=Cf; ma20=F['ma20'].astype(float)
cost=np.where(yr>=2013,.003,.005); ap=np.r_[False,(D.month[1:]==4)&(D.month[:-1]==3)]; tax=np.where(yr>=2024,.2,.15); st_=np.load(LAB+'/st.npy')[Z['a']:]; P=np.load(LAB+'/panel.npz',allow_pickle=True)['syms'].astype(str); ix={s:i for i,s in enumerate(P)}; ST=st_[:,[ix[s] for s in Z['S']]]; NO=np.zeros_like(ST)
a0=int(np.searchsorted(D.values,np.datetime64('2010-07-01'))); day=D.values.astype('datetime64[D]').astype(int); cg=lambda v,a,b:100*((v[b]/v[a])**(365.25/(day[b]-day[a]))-1); I=lambda s:min(int(np.searchsorted(D.values,np.datetime64(s)))-1,n-1)
X=np.full((n,m),np.nan); X[B.md+1,B.j]=r2[B.md+1,B.j]; o=[]
up=T.up&(F['hi252']>=-.25); K=Z['K']
for nm,M in(('live top 50',T.T50),('any uptrend share rank 101-500',(T.q_==1)&up),('any uptrend share',T.el&up)):
  for x in(.03,.05,.08):
    for h in(42,63,126):
      for mk in(1,0):
        S=(X>=x)&M&~lock; v,nt,w=run(ST,S,Of,cl,tr,np.nan_to_num(F['mom'],nan=-9).astype(float),low,ma20,cost,ap,tax,a0,h,K['GROW'] if mk else K['cash'],K['expo'] if mk else np.ones(n)); e=v[a0:]; o.append((nm,x,h,mk,cg(v,a0-1,n-1),cg(v,a0-1,I('2018-10-01')),cg(v,I('2018-10-01'),n-1),cg(v,a0-1,I('2016-01-01')),cg(v,I('2016-01-01'),I('2021-01-01')),cg(v,I('2021-01-01'),n-1),100*(e/np.maximum.accumulate(e)-1).min(),nt/((n-a0)/250),100*w/max(nt,1)))
R=pd.DataFrame(o,columns='shares,jump,hold,market_rule,all,2010-18,2018-26,10-15,16-20,21-26,fall,trades,win'.split(',')); R.to_csv('results/evbook.csv',index=False,float_format='%.2f'); print(R.sort_values('all',ascending=False).round(1).to_string())
