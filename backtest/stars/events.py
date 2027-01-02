"""Versions 6 and 7: what happened after each published move, and what the disclosed holdings did without the delay."""
from copy_test import *
cl=pd.DataFrame(C).ffill().to_numpy(); HZ={'1m':21,'3m':63,'6m':126,'12m':252}
def peers(d,j):
    """Mean forward return of the 100 shares closest in daily trading."""
    js=np.nonzero(OK[d])[0]; o=js[np.argsort(np.abs(np.log(adv[d,js])-np.log(adv[d,j])))[:101]]; return o[o!=j]
rows=[]
for (j,w),L in ENT.items():
    for k,t,q in L:
        if k<S-25 or k>=nD-2 or not OK[k,j] or not C[k+1,j]>0: continue
        p=peers(k,j); r=dict(who=w,sym=syms[j],k=k,date=dates[k],t=t,q=q)
        for h,n in HZ.items():
            if k+1+n<nD: r[h]=cl[k+1+n,j]/cl[k+1,j]-1; r['x'+h]=r[h]-np.nanmean(np.clip(cl[k+1+n,p]/cl[k+1,p]-1,-1,5))
        a=int(np.searchsorted(dates.values,np.datetime64(q)+np.timedelta64(1,'D')))-1     # quarter end -> buyable day: the move you miss
        if a>0: r['miss']=cl[k+1,j]/cl[a,j]-1-np.nanmean(cl[k+1,p]/cl[a,p]-1)
        a0=max(a-63,0); r['inqtr']=cl[a,j]/cl[a0,j]-1-np.nanmean(cl[a,p]/cl[a0,p]-1); rows.append(r)
E_=pd.DataFrame(rows); E_.to_csv(LAB+'/star_events.csv',index=False)
def tt(g,c):   # months as the unit, so many events on one day count once
    m=g.groupby(g.date.dt.to_period('Q'))[c].mean().dropna(); return m.mean()/m.std()*len(m)**.5 if len(m)>5 else np.nan
def line(nm,g):
    o=[nm,len(g),100*g.inqtr.mean(),100*g.miss.mean()]
    for h in HZ: x=g['x'+h].dropna(); o+=[100*(x.mean()-.008),tt(g.assign(z=g['x'+h]-.008),'z')]
    x=g.xh if 'xh' in g else g['x6m']; a=g[g.date<MID].x6m.mean()-.008; b=g[g.date>=MID].x6m.mean()-.008
    return o+[100*a,100*b,100*(g['x6m'].dropna()>.008).mean()]
cols=['move','cases','in quarter','before public']+[z for h in HZ for z in(h,'t')]+['6m to 2022','6m from 2023','% beating 6m']
T=pd.DataFrame([line(t,E_[E_.t==t]) for t in('NEW','ADD','CUT','EXIT')]+[line('NEW, 2+ stars within a year',E_[(E_.t=='NEW')&E_.apply(lambda r:any(w!=r.who and any(x[1]=='NEW' and 0<=r.k-x[0]<=252 for x in ENT[(ix[r.sym],w)]) for w in W if (ix[r.sym],w) in ENT),axis=1)])]+[line('NEW by '+w,E_[(E_.t=='NEW')&(E_.who==w)]) for w in W if ((E_.t=='NEW')&(E_.who==w)).sum()>=10],columns=cols); print('\nLead over similar-size shares after 0.8% costs, %'); print(T.round(1).to_string(index=False)); T.to_csv(H_+'/results/events.csv',index=False,float_format='%.2f')
# 7: disclosed holdings quarter by quarter, no delay (bought on the quarter's last day, as nobody outside could)
print('\nDisclosed holdings without the publication delay, no costs: stake-weighted / equal-weighted % a year, worst quarter-end fall, names, value now Rs Cr')
Q=sorted({x[0] for L in FL.values() for x in L if x[0]>=pd.Timestamp('2018-03-31')}); qd=[int(np.searchsorted(dates.values,np.datetime64(q)+np.timedelta64(1,'D')))-1 for q in Q]; out=[]
for w in W:
    nv=[1.]; ne=[1.]; n_=[]; 
    for i,q in enumerate(Q):
        d0=qd[i]; d1=qd[i+1] if i+1<len(Q) else nD-1
        h=[(j,x[3].get(w,0)*RAW[d0,j]) for j in FL for x in FL[j] if x[0]==q and w in x[2] and np.isfinite(cl[d0,j])]; h=[(j,v) for j,v in h if v>0]; n_.append(len(h))
        if not h: nv.append(nv[-1]); ne.append(ne[-1]); continue
        r=np.array([cl[d1,j]/cl[d0,j]-1 for j,_ in h]); v=np.array([v for _,v in h]); nv.append(nv[-1]*(1+(r*v).sum()/v.sum())); ne.append(ne[-1]*(1+r.mean())); last=v.sum()/1e7
    y=(cday[-1]-cday[qd[0]])/365.25; f=lambda n:100*(n[-1]**(1/y)-1); g=lambda n:100*(np.array(n)/np.maximum.accumulate(n)-1).min(); y5=lambda n:100*((n[-1]/n[-24])**(365.25/(cday[-1]-cday[qd[len(Q)-23]]))-1)
    out.append([w,f(nv),f(ne),y5(nv),g(nv),np.mean(n_),n_[-1],last])
O=pd.DataFrame(out,columns=['who','stake-weighted','equal','last ~5.75y stake-weighted','worst fall','avg names','names now','value now']); print(O.round(1).to_string(index=False)); O.to_csv(H_+'/results/holdings.csv',index=False,float_format='%.1f')
