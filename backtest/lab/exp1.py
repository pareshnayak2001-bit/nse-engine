"""Stage 1: every ranking idea, same machinery as live MID 10. Universe x filter x N. Saves all runs."""
import sys,pickle; from run import *
from joblib import Parallel,delayed
def sigs(m):
    p=lambda k:pr(F[k],m); q=lambda a:pr(a,m)
    s={'LIVE NSE 6+12m/vol':live(m),'12m-1 return':p('r12_1'),'6m-1 return':p('r6_1'),'3m/vol':q(F['r63']/F['vol']),'9m/vol':q(F['r189']/F['vol']),'12-7m return':p('r12_7'),
     '3+6+9+12m/vol ensemble':sum(q(F[k]/F['vol']) for k in('r63','r126','r189','r252')),
     '6+12m/downside vol':zs(F['r126']/F['dvol'],m)+zs(F['r252']/F['dvol'],m),
     'return/max fall (Calmar)':q(F['r252']/np.maximum(-F['mdd'],.02)),
     'residual mom (12-1)':p('res12_1'),'residual alpha IR':p('resir'),'Clenow 90d slope*R2':p('clen90'),'Clenow 252d':p('clen252'),
     'near 52w high':p('hi'),'far above 52w low':p('lo'),'above 1y VWAP (holders in profit)':p('vwap'),
     'overnight mom 12m':p('on252'),'intraday mom 12m':p('id252'),'overnight/vol':q(F['on252']/F['vol']),
     'low vol':-F['vol'],'low beta':-F['beta'],'low market correlation':-F['corr'],
     'same-month seasonality':p('season'),'less liquid (Amihud)':p('illiq'),'positive days %':p('pos'),'low skew':-F['skew']}
    b=pr(live(m),m)
    s.update({'LIVE+residual':b+p('res12_1'),'LIVE+Calmar':b+q(F['r252']/np.maximum(-F['mdd'],.02)),'LIVE+low correlation':b+.5*q(-F['corr']),'LIVE+low beta':b+.5*q(-F['beta']),
     'LIVE+season':b+.5*p('season'),'LIVE+illiquid':b+.5*p('illiq'),'LIVE+volume rising':b+.5*q(F['adv63']/F['adv252']),'LIVE+volume not rising':b-.5*q(F['adv63']/F['adv252']),
     'LIVE+up-volume':b+.5*p('upv'),'LIVE+1m dip':b-.5*p('r21'),'LIVE+low MAX':b-.5*p('max21'),'LIVE+intraday mom':b+p('id252'),'LIVE+overnight mom':b+p('on252'),
     'LIVE+far above low':b+p('lo'),'LIVE+vwap':b+p('vwap'),'LIVE+low vol':b-.5*p('vol'),'LIVE+Clenow252':b+p('clen252'),'LIVE+3m accel':b+.5*q(F['r63']-F['r252']/4)})
    return s
def job(u,filt):
    m=uni(u); mm=trend(m) if filt=='trend' else m; out=[]
    for k,s in sigs(m).items():
        s=np.where(mm,s,np.nan)
        for N in (10,20): r=ev(k,s,N=N,keep=2*N); r.update(u=u,f=filt,N=N); out.append(r)
    return out
if __name__=='__main__':
    t=time.time(); J=[(u,f) for u in('mid','midsmall','all500') for f in('trend','none')]
    R=sum(Parallel(4,backend='multiprocessing')(delayed(job)(*j) for j in J),[]); pickle.dump(R,open('exp1.pkl','wb')); print(len(R),time.time()-t)
    D=pd.DataFrame(R).drop(columns='_nav'); D.to_csv('exp1.csv',index=False)
    for u in('mid','midsmall','all500'):
        for f in('trend','none'):
            d=D[(D.u==u)&(D.f==f)&(D.N==10)].sort_values('cagr',ascending=False); print('\n##',u,f); print((d[['v','cagr','old','new','00-06','07-12','13-19','20-26','dd','wy','sharpe','win']].head(45 if f=='trend' and u!='all500' else 12)).round(3).to_string(index=False))
