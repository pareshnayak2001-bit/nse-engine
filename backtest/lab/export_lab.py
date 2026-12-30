"""Strategy Lab history for the app: every month's first signal day since 2003, the 500 most-traded stocks (delisted included),
readings known that evening, and the return from the next day's close to the next month's buying close (plain, and with the weekly SuperTrend exit)."""
from run import *
import json,struct,gzip,sys
S=SIG[0]; S=S[(ix[S]>=0)&(dates[S]>=pd.Timestamp('2003-01-01'))]; last=nD-1
Cf=pd.DataFrame(C).ffill().to_numpy()
liv=live(uni('mid')); liv_all=live(uni('all500'))
FE=[('rank','Size rank (1 = most traded)',1),('r1','1-month return %',10),('r3','3-month return %',10),('r6','6-month return %',10),('r12','12-month return %',10),('hi','% below 52-week high',10),('lo','% above 52-week low',10),
    ('d200','% above 200-day average',10),('d50','% above 50-day average',10),('gc','50-day vs 200-day average %',10),('vol','Volatility % a year',10),('beta','Beta',100),('volr','Volume: 3 months vs 1 year (x)',100),('vw','% above the average buyer’s price (1 year)',10),('mom','Momentum score',100),('res','Residual momentum',100)]
def fe(i,j):
    g=lambda k:F[k][i,j]
    return [rank[i,j],100*g('r21'),100*g('r63'),100*g('r126'),100*g('r252'),100*(1-g('hi')),100*(g('lo')-1),100*(g('C')/g('ma200')-1),100*(g('C')/g('ma50')-1),100*(g('ma50')/g('ma200')-1),100*g('vol'),g('beta'),g('adv63')/g('adv252'),100*(g('vwap')-1),liv_all[i,j],g('res12_1')]
months=[];off=[0];SY=[];RP=[];RS_=[];V=[];mk_=[]
for q,d in enumerate(S):
    i=ix[d]; j=np.nonzero(rank[i]<=500)[0]; j=j[np.argsort(rank[i,j])]
    b=d+1; f=S[q+1]+1 if q+1<len(S) else last
    if b<=last and f>b:
        p0=Cf[b,j]; r=Cf[f,j]/p0-1
        # weekly SuperTrend exit inside the month: sold at that Friday's close
        st=ST[b+1:f+1][:,j]; hit=st.any(0); first=np.where(hit,st.argmax(0)+b+1,f); rs=Cf[first,j]/p0-1
    else: r=rs=np.full(len(j),np.nan)
    q16=lambda a,m:np.where(np.isfinite(a),np.clip(np.round(np.nan_to_num(a)*m),-32767,32767),-32768).astype('<i2')
    SY.append(j); RP.append(q16(r,5000)); RS_.append(q16(rs,5000)); V.append(np.stack([q16(x,m) for x,(k,l,m) in zip(fe(i,j),FE)]))
    G=np.cumprod(K['gret']); mk_.append([round(float(K['br200'][d]),1),int(K['crash'][d]),round(float(G[f]/G[b]-1),5) if b<=last else 0,round(float(K['N'][f]/K['N'][b]-1),5) if b<=last else 0])
    months.append(str(dates[d].date())); off.append(off[-1]+len(j))
SY=np.concatenate(SY); u,inv=np.unique(SY,return_inverse=True)
head=json.dumps(dict(made=str(dates[-1].date()),months=months,off=off,syms=[str(s) for s in syms[u]],f=[dict(k=k,l=l,m=m) for k,l,m in FE],mk=mk_)).encode(); head+=b' '*((4-len(head)%4)%4)
raw=struct.pack('<I',len(head))+head+inv.astype('<u2').tobytes()+np.concatenate(RP).tobytes()+np.concatenate(RS_).tobytes()+np.concatenate(V,1).tobytes()
open(sys.argv[1],'wb').write(gzip.compress(raw,9)); print(len(months),off[-1],len(u),len(raw)/1e6,'MB raw',__import__('os').path.getsize(sys.argv[1])/1e6)
