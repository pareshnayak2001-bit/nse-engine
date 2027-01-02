"""Part A: winners of every two-week window and what they looked like beforehand."""
from base import *
from scipy.stats import rankdata
Z=load(); F,Cf,Hf,Lf,Of=feats(Z); D,S,el,yr=Z['D'],Z['S'],Z['el'],Z['yr']; f,lock=fwd(Z,Cf,Of); n=len(D)
cl=pd.DataFrame(Z['C']).ffill().to_numpy(); hc=np.full(cl.shape,np.nan); hc[:-H]=cl[H:]/cl[:-H]-1    # close to close: the headline move
W=np.arange(n-1-H,int(np.searchsorted(D.values,np.datetime64('2005-01-01'))),-H)[::-1]
keys=list(F); rows=[]; lift={k:[] for k in keys}; lose={k:[] for k in keys}; stat=[]
for d in W:
    e=np.nonzero(el[d]&np.isfinite(hc[d]))[0]; x=hc[d,e]; o=np.argsort(-x); w=e[o[:20]]; l=e[o[-20:]]
    j1=max(Z['C'].shape[1],1); seg=Cf[d:d+H+1][:,w]; best=np.nanmax(seg[1:]/seg[:-1]-1,0)
    stat.append(dict(start=D[d],end=D[d+H],n=len(e),med=np.median(x),top20=x[o[:20]].mean(),top20_buyable=np.nanmean(f[d,w]),bot20=x[o[-20:]].mean(),oneday=np.mean(best/hc[d,w]),
        mom=np.nanmean(x[np.argsort(-np.nan_to_num(F['mom'][d,e],nan=-9))[:20]])))
    for q,j in enumerate(w): rows.append((D[d].date(),D[d+H].date(),q+1,S[j],hc[d,j],f[d,j],best[q],D[d+1+int(np.nanargmax(seg[1:,q]/seg[:-1,q]-1))].date(),*[F[k][d,j] for k in('r21','r126','r252','hi252','ma200','tv5','rsi')]))
    for k in keys:
        v=F[k][d,e]; m=np.isfinite(v); p=np.full(len(e),np.nan); p[m]=(rankdata(v[m])-.5)/m.sum()
        b=lambda s:np.histogram(p[s][np.isfinite(p[s])],[0,.2,.4,.6,.8,1.0001])[0]/max(1,np.isfinite(p[s]).sum())
        lift[k].append(b(o[:20])); lose[k].append(b(o[-20:]))
st=pd.DataFrame(stat); st.to_csv('results/windows.csv',index=False,float_format='%.4f')
R=pd.DataFrame(rows,columns='start,end,rank,symbol,gain,gain_from_next_open,best_day,best_day_date,r21,r126,r252,below_high,above_200d,volume5,rsi'.split(',')); R.to_csv(LAB+'/winners_all.csv',index=False,float_format='%.4f')
R[pd.to_datetime(R.start)>='2025-12-15'].to_csv('results/winners_last_year.csv',index=False,float_format='%.3f')
y=st.start.dt.year; A=[]
for k in keys:
    a,b=np.array(lift[k]),np.array(lose[k]); h=(y<2016).to_numpy(); A.append(dict(k=k,win_low=a[:,0].mean()*5,win_high=a[:,4].mean()*5,lose_low=b[:,0].mean()*5,lose_high=b[:,4].mean()*5,wh1=a[h,4].mean()*5,wh2=a[~h,4].mean()*5,wl1=a[h,0].mean()*5,wl2=a[~h,0].mean()*5))
A=pd.DataFrame(A); A['best']=A[['win_low','win_high']].max(axis=1); A=A.sort_values('best',ascending=False); A.to_csv('results/lifts.csv',index=False,float_format='%.2f')
print(len(W),'windows'); print(st.groupby(st.start.dt.year).mean(numeric_only=True).round(3).to_string()); print(st.mean(numeric_only=True)); print(A.round(2).to_string())
t=R.groupby('start').symbol.apply(set); rep=[len(a&b)/20 for a,b in zip(t[1:],t[:-1])]; print('repeat winners',np.mean(rep),'chance',20/st.n.mean())
print('worst 20 next window',np.mean([np.nanmean(f[W[i+1]][[list(S).index(s) for s in t.iloc[i]]]) for i in range(len(W)-1)]),'median',st.med.mean())
print(R[pd.to_datetime(R.start)>='2026-06-01'].query('rank<=5').round(2).to_string())
