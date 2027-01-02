"""Part A again on weekly bars, where costs matter least."""
from daily import *
wk=dates.to_period('W-FRI'); g=pd.factorize(wk)[0]; last=np.r_[np.asarray(wk[1:]!=wk[:-1]),True]; w=np.nonzero(last)[0]; f=lambda a,h:getattr(pd.DataFrame(a).groupby(g),h)().to_numpy()
WO,WH,WL,WC,WV=f(O,'first'),f(H,'max'),f(L,'min'),f(C,'last'),f(TV,'sum'); I=indicators(WH,WL,WC); U=liq[w]; yw=yr[w]; M=MK[w]; cw=cost[w]; W2=s200[w]
def g_(tgt=.66,K=3,strict=True,side=1):
    a=(WO,WH,WL,WC,WV)+I if side>0 else (-WO,-WL,-WH,-WC,WV)+(-I[0],100-I[1],I[2]); o=np.zeros((200000,12)); t=trades(*a,U if side>0 else top200[w],K,tgt,.236,10,52,2.,np.zeros(len(w),np.int64),side,strict,o)
    T=pd.DataFrame(o[:t],columns=COL)
    for k in ('j','i','e','q','typ','nd','why'): T[k]=T[k].astype(int)
    T=T[yw[T.e]>=2006].copy(); T['g']=(T.x-T.px)/T.px.abs(); T['net']=T.g-2*cw[T.e]*(1 if side>0 else 1/3); T['R']=T.net/((T.px-T.st)/T.px.abs()); T['mkt']=side*(M[T.q]/M[T.e]-1); T['year']=yw[T.e]; T['up']=WC[T.i,T.j]>W2[T.i,T.j]; return T
import daily; daily.dates=dates[w]
print('## Weekly bars (last column in weeks)\n'+HD); B=g_(); line('ALL long, target 66%',B); line('regular',B[B.typ==0]); line('hidden',B[B.typ==1]); line('all 3 divergences',B[B.nd==3]); line('above 200-day average',B[B.up])
line('entry-week stop judged kindly',g_(strict=False)); line('target 100%',g_(1.)); line('target 38%',g_(.382)); line('swing 2',g_(K=2)); line('swing 5',g_(K=5)); line('SHORT',g_(side=-1))
