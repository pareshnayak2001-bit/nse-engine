"""Part C: NIFTY and NIFTY Bank inside the day, 2022 to 2026. The index has no volume, so only MACD and RSI are checked."""
import numpy as np,pandas as pd,sys,os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); from paths import LAB
from core_div import indicators,trades_fine
COST=.00065  # round trip on index futures today: STT 0.05% on the sell side, exchange, stamp, GST, Rs 20 an order, about 0.5 point slip a side
def go(nm,tf,tgt=.66,K=3,side=0,ent=.236,carry=False):
    x=pd.read_pickle(f'{LAB}/{nm}_1m.pkl').set_index('t').between_time('09:15','15:19'); x=x[x.index.dayofweek<5]
    b=x.resample(f'{tf}min',origin='start_day').agg({'O':'first','H':'max','L':'min','C':'last'}).dropna() if tf>1 else x
    day=b.index.normalize(); s=pd.factorize(day)[0].astype(np.int64); fday=x.index.normalize(); fs=pd.factorize(fday)[0].astype(np.int64); end=np.searchsorted(x.index.values,(b.index+pd.Timedelta(minutes=tf)).values).astype(np.int64)
    if carry: s=s*0; fs=fs*0
    FX=[x[k].to_numpy(float) for k in 'OHLC']; O,H,L,C=[b[k].to_numpy(float)[:,None] for k in 'OHLC']; V=np.ones_like(C); R=[]
    I=indicators(H,L,C)
    for sd in ((1,-1) if side==0 else (side,)):
        a=(O,H,L,C,V)+I if sd>0 else (-O,-L,-H,-C,V)+(-I[0],100-I[1],I[2]); o=np.zeros((200000,12))
        f=FX if sd>0 else [-FX[0],-FX[2],-FX[1],-FX[3]]; t=trades_fine(*a[1:],K,tgt,ent,10,60,2.,s,end,*f,fs,o); T=pd.DataFrame(o[:t],columns='j i e q px x st tp typ nd why leg'.split()); T['side']=sd; R.append(T)
    T=pd.concat(R); T['g']=(T.x-T.px)/T.px.abs(); T['day']=fday[T.e.astype(int)]; T['risk']=(T.px-T.st)/T.px.abs(); T['net']=T.g-COST; return T
def line(n,T):
    d=T.groupby('day').g.agg(['sum','count']); z=d['sum']-d['count']*T.g.mean(); t=T.g.mean()/(np.sqrt((z**2).sum())/len(T)); f=lambda q:f'{100*q.net.mean():.3f}'
    print(f"| {n} | {len(T)} | {len(T)/T.day.nunique():.1f} | {100*(T.g>0).mean():.0f} | {100*T.leg.div(T.px.abs()).mean():.2f} | {100*T.g.mean():.4f} ({t:.1f}) | {100*T.net.mean():.3f} | {100*(T.net>0).mean():.0f} | {f(T[T.day<'2024-07'])} | {f(T[T.day>='2024-07'])} |")
print('| Version | trades | a day | win % before costs | leg % | average before costs % (t) | average after costs % | win % after | to Jun 2024 | after |\n'+'|---'*10+'|')
for nm in ('nifty','bank'):
    for tf in (1,5,15):
        for tg in (.66,.382): line(f'{nm} {tf} min, target {100*tg:.0f}%',go(nm,tf,tg))
for nm in ('nifty','bank'): line(f'{nm} 60 min, target 66%, held overnight',go(nm,60,carry=True))
T=go('nifty',5); line('nifty 5 min regular',T[T.typ==0]); line('nifty 5 min hidden',T[T.typ==1]); line('nifty 5 min MACD + RSI',T[T.nd==2]); line('nifty 5 min long',T[T.side==1]); line('nifty 5 min short',T[T.side==-1])
line('nifty 5 min swing 2',go('nifty',5,K=2)); line('nifty 5 min swing 5',go('nifty',5,K=5)); T=go('bank',5); line('bank 5 min MACD + RSI',T[T.nd==2])
