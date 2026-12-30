"""Whole portfolio 2000-2026: MID 10 book, equity funds, US, gold, cash. Every sale pays today's Indian tax (FIFO), funds pay 1% exit load
inside a year, signals at one close trade at the next. Rule settings come from published work or from the live book; none is tuned here."""
from paths import LAB, ENG
from run import *
import sys,os
CD=ENG+'/backtest/crash_data/'; rd=lambda f:pd.read_csv(CD+f+'.csv',parse_dates=['date']).set_index('date')['v'].dropna()
Bk=sum(pair(live(uni('mid'))&0 if False else np.where(trend(uni('mid')),live(uni('mid')),np.nan))[0])/2
N=pd.Series(K['N'],dates); br=pd.Series(K['br200'],dates)
# funds: 40% NIFTY 50 + 60% NIFTY midcap index (before Oct 2007: the 500 most-traded stocks equally weighted, delisted included), 1.2% dividends less 0.6% fees
al0=lambda s:s.reindex(s.index.union(dates)).ffill().reindex(dates)
Cd=pd.DataFrame(C,dates).ffill(limit=10); rr=Cd.pct_change(fill_method=None).clip(-.25,.25).to_numpy(); s0=SIG[0]; s0=s0[ix[s0]>=0]; ew=np.zeros(nD); row=-1; nx=set(s0+1)
sm=np.zeros(nS,bool)
for d in range(nD):
    if sm.any():
        v=rr[d,sm]; v=v[np.isfinite(v)]; ew[d]=v.mean() if len(v) else 0
    if d in nx: sm=uni('all500')[ix[d-1]]
MI=al0(rd('midcap_nse')).pct_change().fillna(0).to_numpy(); mid=np.where(dates>pd.Timestamp('2007-10-01'),MI,ew)
fr=.4*N.pct_change().fillna(0)+.6*mid+.012/250-.006/250; FUND=(1+fr).cumprod()
for f_,u_ in (('goldm.csv','gold-prices/main/data/monthly.csv'),('inr.csv','exchange-rates/main/data/daily.csv')):     # public monthly gold and daily rupee history
    if not os.path.exists(LAB+'/'+f_):
        import urllib.request; t_=urllib.request.urlopen('https://raw.githubusercontent.com/datasets/'+u_).read().decode(); open(LAB+'/'+f_,'w').write(t_ if f_=='goldm.csv' else '\n'.join(x for x in t_.splitlines() if ',India,' in x))
inr=pd.read_csv(LAB+'/inr.csv',header=None,names=['date','c','v'],parse_dates=['date']).set_index('date')['v'].dropna(); fx=pd.concat([inr[inr.index<'2003-12-01'],rd('usdinr')]); fx=fx[~fx.index.duplicated()]; fx=fx[fx>1]
al=lambda s:s.reindex(s.index.union(dates)).ffill().reindex(dates)
gm=pd.read_csv(LAB+'/goldm.csv',parse_dates=['Date']).set_index('Date')['Price']; gu=pd.concat([gm[gm.index<'2000-08-30'],rd('gold')]); goldusd=al(gu)*al(fx); gret=pd.Series(K['gret'],dates)-1; gr=np.where(dates<pd.Timestamp('2000-09-01'),goldusd.pct_change().fillna(0),gret); GOLD=(1+pd.Series(gr,dates)).cumprod()
US=al(rd('spx'))*al(fx); US=US*(1+.015/250)**np.arange(nD)
CASH=pd.Series(np.cumprod(1.06**(K['dgap']/365.25)),dates)
A=['BOOK','FUND','US','GOLD','CASH']; PX=np.stack([Bk/Bk[START],FUND,US,GOLD,CASH],1)
if len(sys.argv)>1 and sys.argv[1]=='check':
    W=pd.read_csv(ENG+'/backtest/results/wealth_assets_monthly.csv',index_col=0,parse_dates=True); mf=(W[['MID','SMALL','FLEXI']].pct_change().mean(axis=1)).iloc[1:-1]; a=FUND.resample('ME').last().pct_change().reindex(mf.index); y=len(mf)/12
    print('fund proxy vs real funds 2014-26: corr %.2f, a year %.1f vs %.1f'%(a.corr(mf),100*((1+a).prod()**(1/y)-1),100*((1+mf).prod()**(1/y)-1)))
    for i,k in enumerate(A): x=PX[START:,i]; print(k,round(100*((x[-1]/x[0])**(1/27)-1),1),round(100*(x/np.maximum.accumulate(x)-1).min(),1))
COST=[.003,.0005,.003,.002,0.]
def rate(k,age,g):
    if k==0: return 0.       # the book already pays its own tax each April
    if k==4: return .312
    if k==1: return .125 if age>365 else .20
    return (.125 if age>(730 if k==2 else 365) else .312)
def sim(T,start=None,sip=0.,sipT=None,hair=0.):
    """T: day x 5 target weights, NaN rows = no trade; trades fill next close. sip = new money each month start, put by sipT (or the last target)."""
    st=START if start is None else start; P=PX.copy(); 
    if hair: P[:,0]*=(1-hair)**((cday-cday[st])/365.25)
    lots=[[] for _ in A]; cash=1.; cr=0.; nav=np.zeros(nD); u=np.zeros(5); last=T[st] if np.isfinite(T[st,0]) else np.array([0,0,0,0,1.]); tg=last; pend=True; ms=set(s0); inv=1.
    tax=0.; cf=np.zeros(nD)
    def sell(k,amt,d):
        nonlocal cash,cr,tax
        need=amt/P[d,k]
        while need>1e-12 and lots[k]:
            q,c,t=lots[k][0]; z=min(q,need); cb=c*z/q; gross=z*P[d,k]; age=cday[d]-t; pr=gross*(1-COST[k]-(.01 if k==1 and age<365 else 0)); g=pr-cb; x=g*rate(k,age,g)
            if x<0: cr-=x; x=0
            else: m=min(cr,x); cr-=m; x-=m
            cash+=pr-x; tax+=x; u[k]-=z; need-=z
            if z>=q-1e-12: lots[k].pop(0)
            else: lots[k][0]=(q-z,c-cb,t)
    def buy(k,amt,d):
        nonlocal cash
        amt=min(amt,cash)
        if amt>1e-9: q=amt*(1-COST[k])/P[d,k]; lots[k].append((q,amt,cday[d])); u[k]+=q; cash-=amt
    for d in range(st,nD):
        if sip and d-1 in ms and d>st: cash+=sip; cf[d]=sip
        if pend:
            tot=(u*P[d]).sum()+cash
            for k in range(5):
                x=u[k]*P[d,k]-tg[k]*tot
                if x>.002*tot: sell(k,x,d)
            tot=(u*P[d]).sum()+cash
            for k in range(5): buy(k,tg[k]*tot-u[k]*P[d,k],d)
            pend=False
        elif cash>1e-9:
            w=sipT[d-1] if sipT is not None else tg; tot=(u*P[d]).sum()+cash; gap=np.maximum(0,w*tot-u*P[d]); gap=gap/gap.sum() if gap.sum()>0 else w; c=cash
            for k in range(5): buy(k,c*gap[k],d)
        nav[d]=(u*P[d]).sum()+cash
        if np.isfinite(T[d,0]) and d>st: tg=T[d]; pend=True
    d=nD-1; nn=nav.copy()
    for k in range(5): sell(k,1e18 if False else u[k]*P[d,k],d)
    return nav,cash,cf,tax
PLAN=np.array([.40,.35,.10,.15,0.])
yrs=(cday[-1]-cday[START])/365.25
me=np.r_[dates.month[1:]!=dates.month[:-1],True]; mar=np.r_[(dates.month[1:]==4)&(dates.month[:-1]==3),False]
def sched(W,when,change=.05):
    """trade on `when` days, only if the wanted weights moved by more than `change` since the last trade, or in March."""
    T=np.full((nD,5),np.nan); last=None
    for d in range(START,nD):
        if d==START or mar[d] or (when[d] and np.abs(W[d]-last).max()>change): T[d]=W[d]; last=W[d]
    return T
