"""Part A: his divergence trades on daily NSE shares, per trade and as a 10-place book."""
import os,sys,numpy as np,pandas as pd
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); from paths import LAB
from core_div import indicators,trades
Z=np.load(LAB+'/panel.npz',allow_pickle=True); dates=pd.DatetimeIndex(Z['dates']); syms=Z['syms'].astype(str)
TV=np.nan_to_num(Z['TV']); adv=pd.DataFrame(TV).rolling(20,min_periods=15).median().to_numpy(); yr=dates.year.to_numpy()
a250=pd.Series([np.sort(v)[::-1][249] for v in np.nan_to_num(adv)],index=dates).rolling(60,min_periods=1).median(); ref=a250[(yr>=2013)&(yr<=2014)].median()
floor=(5e7*np.minimum(1,a250/ref)).to_numpy()[:,None]; keep=(adv>=floor).any(0); syms=syms[keep]; TV=TV[:,keep]; adv=adv[:,keep]
O,H,L,C=[Z[k][:,keep].astype(float) for k in 'OHLC']; RAW=pd.DataFrame(Z['RAW'][:,keep]).ffill(limit=5).to_numpy()
for a in (O,H,L): a[:]=np.where(np.isfinite(a),a,C)
H=np.fmax(np.fmax(H,O),C); L=np.fmin(np.fmin(L,O),C)
liq=(adv>=floor)&(RAW>=np.where(yr>=2013,50,20)[:,None])&np.isfinite(C)
BAD=[('AURUM','2020-12-23'),('SUVEN','2020-01-21'),('GFLLIMITED','2019-08-06'),('MIRZAINT','2023-03-29'),('KESORAMIND','2025-03-10'),('FEL','2016-05-11'),('YESBANK','2020-03-06')]
for a_,b_ in BAD:
    j=np.nonzero(syms==a_)[0]; i=int(np.searchsorted(dates.values,np.datetime64(b_))); liq[max(0,i-130):i+130,j]=False
Cf=pd.DataFrame(C).ffill(limit=5); s200=Cf.rolling(200,min_periods=180).mean().to_numpy(); ret=Cf.pct_change(fill_method=None).to_numpy()
rs=pd.DataFrame(np.where(liq,(Cf/Cf.shift(126)-1).to_numpy(),np.nan)).rank(axis=1,pct=True).to_numpy()
lag=np.vstack([liq[:1],liq[:-1]]); mk=np.nan_to_num(np.nanmean(np.where(lag,np.clip(ret,-.3,.3),np.nan),axis=1)); MK=np.cumprod(1+mk)   # average liquid share
cost=np.where(yr>=2013,.003,.005); START=int(np.searchsorted(dates.values,np.datetime64('2006-01-01'))); n=len(dates); sess=np.zeros(n,np.int64)
top200=(pd.DataFrame(np.where(liq,adv,np.nan)).rank(axis=1,ascending=False)<=200).to_numpy()
I=indicators(H,L,C); NI=(I[0]*-1,100-I[1],I[2]); COL='j i e q px x st tp typ nd why leg'.split()
def get(K=3,tgt=.66,ent=.236,ttl=10,hold=60,side=1,strict=True,uni=None):
    o=np.zeros((900000,12)); u=(liq if side>0 else top200) if uni is None else uni
    a=(O,H,L,C,TV)+I if side>0 else (-O,-L,-H,-C,TV)+NI
    t=trades(*a,u,K,tgt,ent,ttl,hold,2.,sess,side,strict,o); T=pd.DataFrame(o[:t],columns=COL)
    for k in ('j','i','e','q','typ','nd','why'): T[k]=T[k].astype(int)
    T=T[T.e>=START].copy(); T['g']=(T.x-T.px)/T.px.abs(); c=cost[T.e]*(1 if side>0 else 1/3.)
    T['net']=T.g-2*c; T['R']=T.net/((T.px-T.st)/T.px.abs()); T['mkt']=side*(MK[T.q]/MK[T.e]-1); T['year']=yr[T.e]; T['up']=(C[T.i,T.j]>s200[T.i,T.j])==(side>0); T['rs']=rs[T.i,T.j]; return T
def line(n_,T):
    f=lambda s:f'{100*s.net.mean():.2f}' if len(s) else ''
    o,w=T[T.year<2016],T[T.year>=2016]
    # t-value with trades grouped by entry month (trades on the same days move together)
    m=(T.net-T.mkt).groupby(pd.PeriodIndex(dates[T.e],freq='M')).agg(['sum','count']); z=m['sum']-m['count']*(T.net-T.mkt).mean(); se=np.sqrt((z**2).sum())/len(T)
    print(f"| {n_} | {len(T)} | {100*(T.net>0).mean():.0f} | {100*(T.why==1).mean():.0f} | {100*T.g.mean():.2f} | {f(T)} | {T.R.mean():.2f} | {100*T.mkt.mean():.2f} | {(T.net-T.mkt).mean()*100:.2f} ({(T.net-T.mkt).mean()/se:.1f}) | {f(o)} | {f(w)} | {(T.q-T.e).mean():.0f} |",flush=True)
HD='| Version | trades | win % | hit target % | before costs % | after costs % | per risk unit | average share, entry close to exit % | difference (t) | 2006-15 % | 2016-26 % | days |\n'+'|---'*12+'|'
def book(T,slots=10,key=('nd','rs')):
    """equal places, mark to market daily, 20% tax on each April's net gains, idle cash 3%"""
    T=T.sort_values(['e']+list(key),ascending=[True]+[False]*len(key)); by={d:g for d,g in T.groupby('e')}; cash=1.; P=[]; nav=np.ones(n); real=0.; carry=0.; cnt=0; inv=0
    Cm=Cf.to_numpy()
    for d in range(START,n):
        if d>START:
            cash*=1+.03*(dates[d]-dates[d-1]).days/365.25
            if dates[d].month==4 and dates[d-1].month==3:
                s=real+carry; cash-=max(s,0)*.2; carry=min(s,0); real=0.
        k=cost[d]
        def val(p): return p[1]*(Cm[d,p[0]] if np.isfinite(Cm[d,p[0]]) else p[2])
        eq=cash+sum(val(p) for p in P); held={p[0] for p in P}
        if d in by and len(P)<slots:
            for r in by[d].itertuples():
                if len(P)>=slots: break
                if r.j in held: continue
                v=min(eq/slots,cash/(1+k))
                if v<eq*.01: break
                cash-=v*(1+k); P.append([r.j,v/r.px,r.px,r.q,r.x,v*(1+k)]); held.add(r.j); cnt+=1
        Q=[]
        for p in P:
            if p[3]==d: g=p[1]*p[4]*(1-k); cash+=g; real+=g-p[5]
            else: Q.append(p)
        P=Q; iv=sum(val(p) for p in P); nav[d]=cash+iv; inv+=iv/nav[d]
    return nav[START:],cnt,inv/(n-START)
def bl(n_,nav,cnt=0,inv=np.nan):
    s=pd.Series(nav,index=dates[START:]); c=lambda x:100*((x.iloc[-1]/x.iloc[0])**(365.25/(x.index[-1]-x.index[0]).days)-1)
    print(f"| {n_} | {c(s):.1f} | {c(s[:'2012']):.1f} | {c(s['2013':'2019']):.1f} | {c(s['2020':]):.1f} | {100*(s/s.cummax()-1).min():.0f} | {cnt/21:.0f} | {100*inv:.0f} |",flush=True)
HB='| Book | %/yr after costs and tax | 2006-12 | 2013-19 | 2020-26 | worst fall % | trades a year | invested % |\n'+'|---'*8+'|'
if __name__=='__main__':
    print('## Trades\n'+HD); B=get(); line('ALL long, target 66%',B)
    line('regular only',B[B.typ==0]); line('hidden only',B[B.typ==1])
    for k in (1,2,3): line(f'{k} divergence(s)',B[B.nd==k])
    line('above 200-day average',B[B.up]); line('all 3, above 200-day',B[B.up&(B.nd==3)]); line('hidden, all 3, above 200-day',B[B.up&(B.nd==3)&(B.typ==1)])
    line('top 200 shares',B[top200[B.i,B.j]]); B3=get(tgt=.382); line('target 38%',B3); line('target 100%',get(tgt=1.)); line('entry-day stop judged kindly',get(strict=False))
    line('swing 2',get(K=2)); line('swing 5',get(K=5)); S=get(side=-1); line('SHORT, target 66%',S); line('SHORT, regular',S[S.typ==0]); line('SHORT, hidden',S[S.typ==1]); line('SHORT, all 3',S[S.nd==3]); line('SHORT, target 38%',get(side=-1,tgt=.382))
    print('\n## Books\n'+HB); bl('average liquid share, no costs',MK[START:])
    for n_,T in [('all long',B),('all 3 divergences',B[B.nd==3]),('regular',B[B.typ==0]),('hidden',B[B.typ==1]),('above 200-day average',B[B.up]),('hidden, all 3, above 200-day',B[B.up&(B.nd==3)&(B.typ==1)]),('target 38%',B3)]: bl(n_,*book(T))
    bl('all long, entry-day stop judged kindly (upper limit)',*book(get(strict=False)))
    bl('hidden, above 200-day, strongest first, 20 places',*book(B[B.up&(B.typ==1)],20,('rs',)))
