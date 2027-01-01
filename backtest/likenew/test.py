import pickle,sys,numpy as np,pandas as pd
ds,D=pickle.load(open('/tmp/w/d.pkl','rb')); EX={'INDOMIM','NSE'}
N=pd.read_csv('../results/crashtest_nav.csv',index_col=0,parse_dates=True); END=N.index[-1]; ds=ds[ds<=END]
SPL=N['split'].reindex(ds).ffill(); NF=N['nifty500'].reindex(ds).ffill(); nD=len(ds)
wk=pd.Series(range(nD),index=ds).groupby(ds.to_period('W-FRI')).max().to_numpy()
def good(ac,t):
    if not ac: return None
    K=lambda d:{k:v for k,v in (d or {}).items() if k+pd.Timedelta(days=90)<=t}
    n,s,e,r=(K(ac[k]) for k in('np','s','eq','res')); n,s={k:v for k,v in n.items() if k in s},{k:v for k,v in s.items() if k in n}
    ks=sorted(n)
    if len(ks)<2: return None
    l=ks[-1]; b=ks[-3] if len(ks)>=3 else ks[-2]; b4=ks[max(0,len(ks)-4)]
    yrs=(l-b4).days/365.25; nw=e.get(l,np.nan)+r.get(l,np.nan)
    g=100*((s[l]/s[b4])**(1/yrs)-1) if s[b4]>0 and s[l]>0 else -99
    roe=100*n[l]/nw if nw>0 else np.nan
    return dict(ok=bool(n[l]>0 and n[l]>=n[b] and g>=10 and roe>=15),np=n[l],g=g,roe=roe)
def st_down(y):
    w=y.groupby(y.index.to_period('W-FRI')).agg(H=('HIGH','max'),L=('LOW','min'),C=('CLOSE','last')); pc=w.C.shift()
    tr=pd.concat([w.H-w.L,(w.H-pc).abs(),(w.L-pc).abs()],axis=1).max(axis=1); a=tr.ewm(alpha=.1,adjust=False,min_periods=10).mean()
    m=(w.H+w.L)/2; U,L=(m+3*a).to_numpy(),(m-3*a).to_numpy(); c=w.C.to_numpy(); up=np.ones(len(w),bool); fu=fl=np.nan
    for i in range(len(w)):
        pu,pl,p=fu,fl,c[i-1] if i else np.nan
        fu=U[i] if np.isnan(pu) or U[i]<pu or p>pu else pu; fl=L[i] if np.isnan(pl) or L[i]>pl or p<pl else pl
        if i: up[i]=up[i-1] if np.isnan(a.iloc[i]) else ((not c[i]<fl) if up[i-1] else c[i]>fu)
    return pd.Series(~up,index=w.index)
R=[]; P={}; DN={}
for s,v in D.items():
    if s in EX: continue
    y=v['px']; y=y[y.index<=END]
    if len(y)<22: continue
    p0=y.CLOSE.iloc[0]/v['issue'] if v['issue']>0 else 1
    c=y.CLOSE.reindex(ds); P[s]=c.ffill().to_numpy(); i0=ds.get_loc(y.index[0]); DN[s]=(~st_down(y)).reindex(ds.to_period('W-FRI')).to_numpy()==False
    last=ds.get_loc(y.index[-1]); tv=(y.TV.rolling(20,min_periods=10).median()/1e7).reindex(ds).ffill().to_numpy(); raw=y.RAW.reindex(ds).ffill().to_numpy()
    ma=y.CLOSE.rolling(50,min_periods=15).mean().reindex(ds).ffill().to_numpy(); hi=y.CLOSE.cummax().reindex(ds).ffill().to_numpy(); lh=y.HIGH.iloc[0]; cc=P[s]
    vol=(y.CLOSE.pct_change().iloc[1:].rolling(252,min_periods=15).std()*252**.5).reindex(ds).ffill().to_numpy()
    for d in wk[(wk>=i0+21)&(wk<=min(i0+250,last))]:
        if not(tv[d]>=10 and raw[d]>=50): continue
        r5=cc[d]/cc[i0+5]-1; S=cc[d]>lh and cc[d]>=.9*hi[d] and r5>=.2 and cc[d]>ma[d]; g=good(v['acc'],ds[d])
        o=dict(s=s,d=d,age=d-i0,S=bool(S),G=bool(g and g['ok']),miss=g is None,r5=r5,sc=r5/vol[d],lg=p0-1,**({k:g[k] for k in('np','g','roe')} if g else {}))
        e=d+1
        for h in(63,126,250):
            if e+h<nD: o[f'f{h}']=cc[e+h]/cc[e]-1; o[f'x{h}']=o[f'f{h}']-(NF.iloc[e+h]/NF.iloc[e]-1)
        R.append(o)
R=pd.DataFrame(R); R['date']=ds[R.d]; R.to_pickle('/tmp/w/R.pkl'); pickle.dump((ds,P,DN),open('/tmp/w/P.pkl','wb'))
if __name__=='__main__':
    print('IPOs seen',R.s.nunique(),'with no usable accounts',R.groupby('s').miss.all().sum(),R.date.min().date(),R.date.max().date())
    gr={'All, first look (1 month+)':R,'All, at 2 months':R[R.age>=42],'STRENGTH':R[R.S],'GOOD BUSINESS':R[R.G],'BOTH':R[R.S&R.G],'STRENGTH, not good business':R[R.S&~R.G&~R.miss]}
    for k,x in gr.items():
        x=x.sort_values('d').drop_duplicates('s'); print('\n'+k,'shares',len(x))
        for h in(63,126,250):
            y=x.dropna(subset=[f'x{h}']); z=y[f'x{h}']; f=y[f'f{h}']
            m=y.groupby(y.date.dt.to_period('M'))[f'x{h}'].agg(['mean','size']); e=(z-z.mean()).groupby(y.date.dt.to_period('M')).sum(); t=z.mean()/(np.sqrt((e**2).sum())/len(z))
            a,b=z[y.date<'2021'],z[y.date>='2021']
            print(f'  {h:3}d n={len(z):3} avg {100*f.mean():6.1f} median {100*f.median():6.1f} | lead avg {100*z.mean():6.1f} (t {t:4.1f}) median {100*z.median():6.1f} ahead {100*(z>0).mean():3.0f}% | to2020 {100*a.mean():6.1f} (n{len(a)}) 2021+ {100*b.mean():6.1f} (n{len(b)}) | up50 {100*(f>.5).mean():3.0f}% down30 {100*(f<-.3).mean():3.0f}%')
