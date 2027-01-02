"""Older years: where MID 10 fell most with and without the midcap rule, and results-jump beside MID 10 in 2010-16 (GROWTH 10 has no data then)."""
from lib import *; import ideas; from ideas import M0
def top(n,a):
    x=n[a:]; pk=np.maximum.accumulate(x); z=x/pk-1; g=np.cumsum(z==0); D=dates[a:]; return [(str(D[np.nonzero(g==h)[0][0]].date()),str(D[np.nonzero(g==h)[0][0]+int(np.argmin(z[g==h]))].date()),round(100*v)) for h,v in pd.Series(z).groupby(g).min().nsmallest(6).items()]
for k,e in(('LIVE',E0),('midcap rule',ideas.mid200())): b=four(M0,START,e=e); print(k,top((b[0]+b[10])/2,START))
S=int(np.searchsorted(dates.values,np.datetime64('2010-07-01'))); b=four(M0,S); E5=np.load(LAB+'/ev5.npy'); G=np.cumprod(GR)
for k,L,w in(('MID 10',[G],None),('MID 10 two thirds + results-jump a third',[E5],(2/3,1/3)),('MID 10 two thirds + gold a third',[G],(2/3,1/3)),('MID 10 85% + gold 15%',[G],(.85,.15))):
    v=[(b[p]+b[q])/2 for p,q in MP]; v=v if w is None else [mix([x,*L],w,S) for x in v]
    for a,z in(('2010-07-01','2017-01-01'),('2017-01-01','2027-01-02')): print(k,a[:4],z[:4],round(np.mean([cg(x,a,z,S) for x in v]),1),round(np.mean([dd(x,a,z,S) for x in v]),1),'deep3' if 0 else '')
e=ideas.mid200(); m=(mi:=ideas.mi)/ideas.mi.rolling(200).mean()-1; print('midcap index vs 200-day average, last reading in file 4 Dec:',round(100*m[dates<=pd.Timestamp('2026-12-04')].iloc[-1],1),'%')
