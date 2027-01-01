"""Daily panel + readings known at each close. Nothing here looks forward except fwd()."""
import os,sys,warnings; warnings.filterwarnings('ignore')
import numpy as np,pandas as pd
LAB=os.environ.get('LAB_DIR',os.path.expanduser('~/lab')); LABCODE=os.environ.get('LAB_CODE',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); sys.path.insert(0,LABCODE)
H=10
def load():
    P=np.load(LAB+'/panel.npz',allow_pickle=True); K=dict(np.load(LAB+'/ctx.npz')); D=pd.DatetimeIndex(P['dates']); a=int(np.searchsorted(D.values,np.datetime64('2003-06-01')))
    C,O,Hi,Lo,TV,RAW=[P[k][a:] for k in('C','O','H','L','TV','RAW')]; D=D[a:]; df=lambda x:pd.DataFrame(x)
    n=df(C).ffill(limit=5).notna().cumsum().to_numpy(); adv=df(TV).rolling(20,min_periods=15).median().to_numpy(); raw=df(RAW).ffill(limit=5).to_numpy()
    yr=D.year.to_numpy(); ok=(n>=250)&(raw>=20)&np.isfinite(C)
    v=np.where(ok,adv,np.nan); q=np.sort(np.nan_to_num(v,nan=-1),1)[:,-250]; q=pd.Series(np.where(q>0,q,np.nan)).rolling(60,min_periods=20).median().bfill().to_numpy(); ref=np.nanmedian(q[(yr>=2013)&(yr<=2014)])
    fl=5e7*np.minimum(1,q/ref); el=ok&(adv>=fl[:,None]); ks=el.any(0)
    o=dict(D=D,S=P['syms'][ks].astype(str),C=C[:,ks],O=O[:,ks],H=Hi[:,ks],L=Lo[:,ks],TV=TV[:,ks],adv=adv[:,ks],el=el[:,ks],yr=yr,K={k:x[a:] for k,x in K.items()}); o['a']=a; return o
def feats(Z):
    df=pd.DataFrame; Cf=df(Z['C']).ffill(limit=5); Hf=df(Z['H']).fillna(Cf); Lf=df(Z['L']).fillna(Cf); Of=df(Z['O']).fillna(Cf); TV=df(Z['TV']).fillna(0); F={}
    r=Cf.pct_change(fill_method=None).clip(-.6,1.5); rk=lambda a:a
    def put(k,a): F[k]=(a.to_numpy() if hasattr(a,'to_numpy') else a).astype('float32')
    for m in(1,2,5,10,21,63,126,252): put(f'r{m}',Cf/Cf.shift(m)-1)
    for w in(20,50,200): put(f'ma{w}',Cf/Cf.rolling(w,min_periods=int(w*.9)).mean()-1)
    F['ma50_200']=((Cf.rolling(50,min_periods=45).mean())/(Cf.rolling(200,min_periods=180).mean())-1).to_numpy('float32')
    for w in(20,60,252): put(f'hi{w}',Cf/Hf.rolling(w,min_periods=int(w*.8)).max()-1); put(f'lo{w}',Cf/Lf.rolling(w,min_periods=int(w*.8)).min()-1)
    v1=r.rolling(10,min_periods=8).std(); v2=r.rolling(63,min_periods=50).std(); v3=r.rolling(252,min_periods=200).std(); put('vol63',v2); put('vol252',v3); put('squeeze',v1/v2)
    put('mom',((Cf/Cf.shift(126)-1)/v3+(Cf/Cf.shift(252)-1)/v3)); 
    a20=TV.rolling(20,min_periods=15).mean(); a100=TV.rolling(100,min_periods=80).mean(); put('tv1',TV/a100); put('tv5',TV.rolling(5).mean()/a100); put('tv20',a20/a100); put('adv',np.log(a20.clip(lower=1)))
    up=TV.where(r>0,0).rolling(50,min_periods=40).sum()/TV.rolling(50,min_periods=40).sum(); put('upv',up)
    put('cpos',((Cf-Lf)/(Hf-Lf).where(Hf>Lf)).fillna(.5)); put('gap',Of/Cf.shift(1)-1); put('max21',r.rolling(21,min_periods=15).max())
    d=r; g=d.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean(); l=(-d.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean(); put('rsi',100*g/(g+l))
    return F,Cf.to_numpy(),Hf.to_numpy(),Lf.to_numpy(),Of.to_numpy()
def fwd(Z,Cf,Of,h=H):
    """Return from next open to the close h sessions after the signal day; NaN when it can't be bought (no trade / locked up). Delisted: last price."""
    C=Z['C']; n=len(C); cl=pd.DataFrame(C).ffill().to_numpy(); o=np.full(C.shape,np.nan); x=np.full(C.shape,np.nan)
    o[:-1]=np.where(np.isfinite(C[1:]),Of[1:],np.nan); x[:-h]=cl[h:]
    pc=np.vstack([np.full((1,C.shape[1]),np.nan),Cf[:-1]]); lock=(Z['H']<=Z['L']*1.002)&(C/pc-1>.015); L=np.zeros(C.shape,bool); L[:-1]=lock[1:]
    return np.where(L,np.nan,x/o-1),L
