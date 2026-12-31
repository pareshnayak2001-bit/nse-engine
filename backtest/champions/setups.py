"""Daily setups for five US Investing Championship winners, turned into fixed rules BEFORE any result was seen (31 Dec 2026).
Needs the lab's panel.npz (backtest/lab: fetch.py, fetchbc.py, panel.py). Writes champ.npz."""
import os,sys,numpy as np,pandas as pd,time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); from paths import LAB
t0=time.time(); Z=np.load(LAB+'/panel.npz',allow_pickle=True); dates=pd.DatetimeIndex(Z['dates']); syms=Z['syms']
TV=pd.DataFrame(Z['TV'],index=dates).fillna(0); adv=TV.rolling(20,min_periods=15).median()
yr=dates.year.to_numpy()
# liquidity floor Rs 5 Cr a day in 2013+, scaled down with the size of the market before that (same idea as lab/run.py)
a250=pd.Series([np.sort(v)[::-1][249] for v in adv.fillna(0).to_numpy()],index=dates).rolling(60,min_periods=1).median()
ref=a250[(yr>=2013)&(yr<=2014)].median(); floor=5e7*np.minimum(1,a250/ref)
keep=(adv.ge(floor,axis=0)).any().to_numpy(); syms=syms[keep]; TV=TV.loc[:,keep]; adv=adv.loc[:,keep]
g=lambda k: pd.DataFrame(Z[k][:,keep],index=dates)
A=g('C'); C=A.ffill(limit=5); O=g('O').fillna(C); H=g('H').fillna(C); L=g('L').fillna(C); RAW=g('RAW').ffill(limit=5)
H=pd.DataFrame(np.fmax(np.fmax(H,O),C),index=dates); L=pd.DataFrame(np.fmin(np.fmin(L,O),C),index=dates)
liq=adv.ge(floor,axis=0)&RAW.ge(pd.Series(np.where(yr>=2013,50,20),index=dates),axis=0)&A.notna()
s=lambda n:C.rolling(n,min_periods=int(n*.9)).mean(); e=lambda n:C.ewm(span=n,adjust=False,min_periods=n).mean()
s50,s150,s200=s(50),s(150),s(200); e9,e10,e20,e21=e(9),e(10),e(20),e(21)
r=lambda k:C/C.shift(k)-1
rs=(.4*r(63)+.2*r(126)+.2*r(189)+.2*r(252)).where(liq).rank(axis=1,pct=True)*98+1
hi=H.rolling(252,min_periods=200).max(); lo=L.rolling(252,min_periods=200).min()
adr=((H-L)/C).rolling(20,min_periods=15).mean(); vr=TV/TV.rolling(50,min_periods=40).mean().shift(1)
quiet=TV.rolling(10).mean()<TV.rolling(50).mean(); atrr=((H-L)/C).rolling(10).mean()/((H-L)/C).rolling(50).mean()
def maxage(n):       # sessions since the n-day high, and depth of the fall after it
    h=H.to_numpy(); l=L.to_numpy(); ag=np.full(h.shape,np.nan,'float32'); dp=ag.copy()
    for i in range(n,len(h)):
        w=np.nan_to_num(h[i-n+1:i+1],nan=-1); a=w.argmax(0); m=np.arange(n)[:,None]>=a; wl=np.where(m,np.nan_to_num(l[i-n+1:i+1],nan=1e18),1e18).min(0)
        ag[i]=n-1-a; dp[i]=1-wl/np.maximum(w.max(0),1e-9)
    return pd.DataFrame(ag,index=dates),pd.DataFrame(dp,index=dates)
age,dep=maxage(65); print('base',time.time()-t0,flush=True)
tmpl=liq&(C>s50)&(s50>s150)&(s150>s200)&(s200>s200.shift(21))&(C>=1.3*lo)&(C>=.75*hi)
h10,l10=H.rolling(10).max(),L.rolling(10).min(); h5,l5=H.rolling(5).max(),L.rolling(5).min()
S={}
# 1 Minervini: trend template, RS 70+, a base that contracts (VCP) on falling volume; buy-stop over the 10-day high
v=tmpl&(rs>=70)&(age>=10)&(dep>=.06)&(dep<=.35)&((h10-l10)/C<=.12)&((h10-l10)/C<=.6*dep.clip(lower=.1))&(atrr<.85)&quiet
S['minervini']=(v,h10*1.001,pd.DataFrame(np.fmax(l10*.999,h10*.92),index=dates),0)
# 2 David Ryan (CAN SLIM, price part): RS 85+, 5+ week base, close at a new 65-day high on 1.4x volume, bought next open
ph=H.shift(1).rolling(65).max(); v=liq&(rs>=85)&(C>s50)&(s50>s200)&(age.shift(1)>=25)&(dep.shift(1)<=.35)&(C>ph)&(C<=ph*1.05)&(vr>=1.4)&(C>=.85*hi)
S['ryan']=(v,C*1.0,C*.93,1)
# 3 Kell: RS 90+; EMA crossback (dip to the 20 EMA, close back over the 10) or base-n-break; bought next open
up=liq&(rs>=90)&(e10>e20)&(e20>s50)&(s50>s200)
cb=up&(L.rolling(3).min()<=e20*1.01)&(C>e10)&(C>H.shift(1)); rng=(H.shift(1).rolling(15).max()-L.shift(1).rolling(15).min())/C
bb=up&(rng<=.15)&(C>H.shift(1).rolling(15).max())&(vr>=1.2); l3=L.rolling(3).min()*.998
S['kell']=(cb|bb,C*1.0,pd.DataFrame(np.fmax(l3,C*.92),index=dates),1)
# 4 J Law: leaders (RS 90+) in a very tight area near highs; buy-stop over the 5-day high, stop at most 5%
v=tmpl&(rs>=90)&(C>=.85*hi)&(age>=5)&((h5-l5)/C<=.07)&(atrr<.85)
S['law']=(v,h5*1.001,pd.DataFrame(np.fmax(l5*.999,h5*.95),index=dates),0)
# 5 Martin Luk: up 30%+ in 1/3/6 months, daily range 4%+, dips to the rising 9/21 EMA and closes back over the 9; buy-stop over that day's high
fast=(r(21)>=.3)|(r(63)>=.3)|(r(126)>=.3)
v=liq&fast&(adr>=.04)&(C>s50)&(e21>e21.shift(5))&(e9>e21)&(L.rolling(2).min()<=e9)&(L.rolling(2).min()>=e21*.96)&(C>e9)&(C>O)
S['luk']=(v,H*1.001,pd.DataFrame(np.fmax(L*.999,H*.95),index=dates),0)
S['luk_1.5% stop']=(v,H*1.001,H*1.001*.985,0)
# a demerger, a Rs 974 dividend (AURUM) or a real crash (YESBANK) that the panel had to treat as a split: no trades around it, the later 'gain' is not real
BAD=[('AURUM','2020-12-23'),('SUVEN','2020-01-21'),('GFLLIMITED','2019-08-06'),('MIRZAINT','2023-03-29'),('KESORAMIND','2025-03-10'),('FEL','2016-05-11'),('YESBANK','2020-03-06')]
bad=np.zeros(C.shape,bool)
for a_,b_ in BAD:
    j_=np.nonzero(syms.astype(str)==a_)[0]; i_=int(np.searchsorted(dates.values,np.datetime64(b_))); print(a_,len(j_)); bad[max(0,i_-130):i_+130,j_]=True
out={}
for k,(v,tr,st,mo) in S.items():
    v=(v&(tr/st-1>.004)).fillna(False).to_numpy()&~bad; print(k,int(v[yr>=2006].sum()/21),'setups a year',flush=True)
    out[k+'|v']=v; out[k+'|t']=tr.to_numpy('float32'); out[k+'|s']=st.to_numpy('float32'); out[k+'|m']=mo
# market: NIFTY 500 stand-in = equal-weight return of the 500 most traded (used only for the market rule)
top=adv.rank(axis=1,ascending=False)<=500; m=(1+C.pct_change(fill_method=None).clip(-.3,.3).where(top.shift(1)).mean(axis=1).fillna(0)).cumprod()
br=(100*((C>s200)&top).sum(axis=1)/top.sum(axis=1).replace(0,np.nan))
np.savez(LAB+'/champ.npz',dates=dates.values,syms=syms.astype(str),A=A.to_numpy(),C=C.to_numpy(),O=O.to_numpy(),H=H.to_numpy(),L=L.to_numpy(),rs=rs.to_numpy('float32'),adr=adr.to_numpy('float32'),
 e9=e9.to_numpy('float32'),e10=e10.to_numpy('float32'),e20=e20.to_numpy('float32'),e21=e21.to_numpy('float32'),s50=s50.to_numpy('float32'),mkt50=(m>m.rolling(50).mean()).to_numpy(),br=br.to_numpy(),**out)
print('saved',time.time()-t0)
