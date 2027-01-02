"""Results-jump book as the paper book trades it (jump 5%+, gold a day after the signal, 0.3% a switch), full calendar."""
import sys,os; M=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','moreways'); sys.path[:0]=[M]; os.chdir(M)
from evlib import *
S=(X>=.05)&T.T50; e=K['expo']; g=np.r_[1.,1.,e[:-2]]; GW=np.where(g<1,K['gret'],K['cash']); sw=np.r_[0,0,np.abs(np.diff(e))[:-1]]
v,nt,w=run(ST,S&~lock,Of,cl,tr,MOM,low,ma20,cost,ap,tax,a0,63,GW,K['expo']); v=v*np.cumprod(1-.003*sw)
f=lambda a,b:round(cg(v,a,b),1); print('results-jump 2010-26',f(a0-1,n-1),f(a0-1,I('2018-10-01')),f(I('2018-10-01'),n-1),'fall',round(100*(v[a0:]/np.maximum.accumulate(v[a0:])-1).min(),1),nt)
np.save(LAB+'/ev5.npy',np.r_[np.ones(Z['a']),v])
