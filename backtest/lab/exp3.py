"""Stage 3: blends of the ranking definitions that held up in BOTH eras, neighbours around them, mixes; plus luck checks."""
import pickle; from run import *
def parts(m):
    q=lambda a:pr(a,m)
    return dict(live=q(live(m)),ens=q(sum(q(F[k]/F['vol']) for k in('r63','r126','r189','r252'))),vwap=q(F['vwap']),res=q(F['resir']),cal=q(F['r252']/np.maximum(-F['mdd'],.02)),clen=q(F['clen252']),low=q(F['lo']),dv=q(F['r126']/F['dvol'])+0,corr=q(-F['corr']),mom=q(F['r12_1']),volr=q(F['adv63']/F['adv252']))
R=[];M={}
for u in('mid','midsmall'):
    m=uni(u); p=parts(m); tm=trend(m)
    def go(n,s,**k):
        r=ev(n,np.where(tm,s,np.nan),**k); r['u']=u; R.append(r)
    B={'LIVE':p['live'],'live+ens':p['live']+p['ens'],'live+vwap':p['live']+p['vwap'],'live+vwap+res':p['live']+p['vwap']+p['res'],'BLEND5 live+ens+vwap+res+cal':p['live']+p['ens']+p['vwap']+p['res']+p['cal'],
       'BLEND4 live+ens+vwap+res':p['live']+p['ens']+p['vwap']+p['res'],'BLEND7':sum(p[k] for k in('live','ens','vwap','res','cal','clen','low')),'BLEND4+corr':p['live']+p['ens']+p['vwap']+p['res']+p['corr'],'ens+vwap':p['ens']+p['vwap']}
    for n,s in B.items():
        for N,k in((10,20),(8,24),(8,16),(5,15),(15,30)): go(f'{n} [{N}/{k}]',s,N=N,keep=k)
D=pd.DataFrame(R).drop(columns='_nav')
for u in('mid','midsmall'):
    for t in('[10/20]','[8/24]','[8/16]','[5/15]','[15/30]'):
        d=D[(D.u==u)&D.v.str.contains(t,regex=False)]; print('\n',u,t); print(d[['v','cagr','old','new','00-06','07-12','13-19','20-26','dd','dd_new','wy','sharpe']].round(3).to_string(index=False))
pickle.dump(R,open('exp3.pkl','wb'))
