"""Champion habits put on top of the live MID 10 rule (lab copy, two halves): fewer stocks, borrowing, cutting size after losses."""
import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab'))
from run import *
A0=int(np.searchsorted(dates.values,np.datetime64('2006-01-01')))
m=uni('mid')
if os.environ.get('NOBAD'): m[:,np.isin(syms.astype(str),['AURUM','SUVEN','GFLLIMITED','MIRZAINT','KESORAMIND','FEL','YESBANK'])]=False
sc=np.where(trend(m),live(m),np.nan)
def st(n):
    s=pd.Series(n[A0:],index=dates[A0:]); f=lambda a,b:(lambda e:100*((e.iloc[-1]/e.iloc[0])**(365.25/(e.index[-1]-e.index[0]).days)-1))(s[a:b]); y=s.resample('YE').last(); y=y/y.shift(1).fillna(s.iloc[0])-1
    return [f('2006','2026'),f('2006','2012'),f('2013','2019'),f('2020','2026'),100*(s/s.cummax()-1).min(),100*y.max(),100*y.min()],y
res={}
for N in (10,8,5,3): res[f'{N} stocks']=np.mean(pair(sc,N=N,keep=2*N)[0],0)
for bd in (.5,9.): res[f'10 stocks, winners not trimmed until {bd:.0%} over size' if bd<9 else '10 stocks, winners never trimmed']=np.mean(pair(sc,N=10,keep=20,band=bd)[0],0)
b=res['10 stocks']; r=np.r_[0,b[1:]/b[:-1]-1]; gap=K['dgap']
def lev(L,rate=.15): return np.cumprod(1+r*L-(L-1)*((1+rate)**(gap/365)-1))
res['10 stocks, borrowed 1.5x']=lev(1.5); res['10 stocks, borrowed 2x']=lev(2.)
for w in (20,50):
    ma=pd.Series(b).rolling(w).mean().to_numpy(); on=np.r_[True,(b>=ma)[:-1]]; e=np.where(on,1.,.5); tc=np.abs(np.diff(np.r_[1.,e]))*cost
    res[f'half size when own account is under its {w}-day average']=np.cumprod(1+r*e+(1-e)*(K['cash']-1)-tc)
print('| MID 10 version | %/yr | 2006-12 | 2013-19 | 2020-26 | worst fall | best year | worst year |\n'+'|---'*8+'|')
for k,n in res.items(): print(f'| {k} | '+' | '.join(f'{x:.1f}' for x in st(n)[0])+' |')
np.save(LAB+'/mid10_nav.npy',b[A0:]); st(b)[1].to_csv(LAB+'/mid10_y.csv')
