"""flags per signal day and share"""
import sys;sys.path.append('/home/user/bt')
from run import *
import pickle,datetime as dt,score
P0=pickle.load(open('/home/user/bt/pit.pkl','rb'));pos={s:i for i,s in enumerate(syms.astype(str))}
NM=['has','fin','cash1','cash3','de1','de2','jump','intc','thin','grow','prof']
def facts(t,lag=90):
    ca=t-dt.timedelta(lag);R=np.zeros((len(NM),nS),bool);F=score.fund(P0,t,lag,58+lag-90,25)
    for i,o in P0.items():
        j=pos.get(i)
        if j is None or i not in F.index:continue
        f=F.loc[i];la=f.la;g=lambda k:o.get(k) or {};v={}
        v['has']=True;v['fin']=bool(f.fin) or any(w in (o['ind']+' '+o['ind_broad']) for w in('Capital Market','Stockbrok','Financial','Finance','Bank','Insur','Asset Management','Exchange'))
        cf,l=score.seq(g('cfo'),ca,3)
        if cf and (t-l).days<800:v['cash1']=cf[-1]<0;v['cash3']=len(cf)==3 and sum(cf)<0
        b=g('bor').get(la);b0=score.back(g('bor'),la,1);nw=(g('eq').get(la) or 0)+(g('res').get(la) or 0)
        if b is not None:
            de=99 if nw<=0 else b/nw;v['de1']=de>1;v['de2']=de>2
            if b0 is not None and nw>0:v['jump']=(b-b0)/nw>=.25
        it,pb=g('int').get(la),g('pbt').get(la)
        if it and it>0 and pb is not None:v['intc']=(pb+it)/it<2
        om=g('opm').get(la);v['thin']=om is not None and om<5
        s0=score.back(o['sales'],la,1);s1=o['sales'].get(la)
        v['grow']=bool(s0 and s0>0 and s1 is not None and s1/s0-1>=.3 and f.get('eps_g',np.nan)>=50);v['prof']=f.profit>0
        for k,x in v.items():R[NM.index(k),j]=bool(x)
    for k in('cash1','cash3','de1','de2','jump','intc','thin'):R[NM.index(k)]&=~R[1]
    return R
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    lag=int(sys.argv[1]) if len(sys.argv)>1 else 90
    k=np.nonzero(dates[sd]>='2018-06-25')[0];ts=[dates[sd[i]].date() for i in k]
    with ProcessPoolExecutor(4) as ex:o=list(ex.map(facts,ts,[lag]*len(ts),chunksize=8))
    A=np.zeros((len(NM),len(sd),nS),bool)
    for i,x in zip(k,o):A[:,i]=x
    np.savez_compressed(LAB+f'/flags{lag}.npz',A=A);print(A[:,k].mean((1,2)))
    print('SBC now',{n:bool(A[q,-1,pos['SBC']]) for q,n in enumerate(NM)})
