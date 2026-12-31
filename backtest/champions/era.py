"""Each period with a fresh account, so an early wipe-out does not hide the later years."""
from common import *
SP=[('2006-12','2006-01-01','2013-01-01'),('2013-19','2013-01-01','2020-01-01'),('2020-26','2020-01-01','2027-01-01')]
def cells(k,**kw):
    o=[]
    for _,a,b in SP:
        a,b=idx(a),idx(b); n,t,g=go(k,a=a,b=b,**kw); d=dates[a:b]; s=pd.Series(n); R=t[:,3]
        o.append(f"{100*cg(n,d):.0f} / {100*(s/s.cummax()-1).min():.0f} / {len(R)/7:.0f} / {100*(R>0).mean():.0f}% / {R.mean():.2f}")
    return ' | '.join(o)
if __name__=='__main__':
    print('| Version: %/yr, worst fall, trades a year, win rate, R per trade | '+' | '.join(x[0] for x in SP)+' |\n|---|---|---|---|')
    for k in CH:
        r=CH[k]['risk']; ld=len(CH[k]['ladder'])>0
        print(f'| {k} | {cells(k)} |'); print(f'| {k}, no costs or tax | {cells(k,cm=0.,tax=False)} |',flush=True)
        for z in ((2,) if ld else (2,3)): print(f"| {k}, {'borrowed '+str(LEV[k])+'x' if z==2 else 'borrowed '+str(LEV[k])+'x'}, bets x{z} | {cells(k,risk=r*z,wcap=min(.5,CH[k]['wcap']*z),gross=LEV[k])} |",flush=True)
