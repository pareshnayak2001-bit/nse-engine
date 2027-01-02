"""Why NELCAST and SYNCOMF were not picked on the recent signal days, and how shares like them did at other times."""
from lib import *; import lib
def line(s,i):
    j=int(np.nonzero(syms==s)[0][0]); f=lambda k:F[k][i,j]; v=np.nanquantile(np.where((RK[50][i]>=1)&(RK[50][i]<=1000),F['vol'][i],np.nan),.9)
    tr=[f('C')>f('ma200'),f('ma50')>f('ma200'),f('hi')>=.75]; o=[]
    for nm,lo,hi,p in(('MID live',101,250,50),('MID any price',101,250,10),('GROWTH live',101,500,50),('GROWTH any price',101,500,10),('101-1000 any price',101,1000,10)):
        s_=score(lo,hi,p)[i]; o.append(f"{nm}: {int((s_>s_[j]).sum()+1) if np.isfinite(s_[j]) else '-'}/{np.isfinite(s_).sum()}")
    return f"{s} {dates[sd[i]].date()} price {f('RAW'):.1f} traded {f('adv')/1e7:.1f} Cr size rank {RK[50][i,j]} (any price {RK[10][i,j]}) 1m {100*f('r21'):.0f}% trend ok {tr} vol {f('vol'):.2f} place: "+', '.join(o)
for s in('NELCAST','SYNCOMF'):
    for i in range(len(sd)-13,len(sd)): print(line(s,i))
    j=int(np.nonzero(syms==s)[0][0]); x=pd.Series(C[:,j],dates).ffill(); print(s,'last 30 sessions',f'{100*(x.iloc[-1]/x.iloc[-22]-1):.0f}% in 21 sessions',f"since 1 Dec {100*(x.iloc[-1]/x[:'2026-12-01'].iloc[-1]-1):.0f}%")
