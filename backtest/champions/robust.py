"""Nearby settings for the two methods that made money, plus which habit does the work."""
from era import *
V={'law':[('as written',{}),('bets fixed, no cut after losses',dict(prog=0)),('risk 1%',dict(risk=.01)),('risk 1.5%',dict(risk=.015)),('risk 2%',dict(risk=.02)),('risk 1%, max 5 stocks, 33% each',dict(risk=.01,maxp=5,wcap=.33)),
  ('exit below 9 EMA',dict(T1='e9',T2='e9')),('exit below 50-day average',dict(T1='s50',T2='s50')),('sell half at 2R',dict(partF=.5,partR=2.,be=True)),('sell half at 5R',dict(partF=.5,partR=5.,be=True)),('add twice to winners',dict(nadd=2,addR=1.)),
  ('only when market above 50-day',dict(mkt='mkt50')),('only when breadth above 40%',dict(mkt=D['br']>=40)),('risk 1.5%, exit 50-day, breadth 40%',dict(risk=.015,T1='s50',T2='s50',mkt=D['br']>=40)),('costs doubled',dict(cm=2.))],
 'minervini':[('as written',{}),('no half sale',dict(partF=0.,be=False)),('no cut after losses',dict(prog=0)),('no half sale, no cut, risk 2%',dict(partF=0.,be=False,prog=0,risk=.02)),('add twice',dict(nadd=2,addR=1.,partF=0.,be=False)),('exit 21 EMA',dict(T1='e21',T2='e21')),('breadth 40%',dict(mkt=D['br']>=40)),('costs doubled',dict(cm=2.))],
 'ryan':[('as written',{}),('no 10-day time stop',dict(tstop=0)),('no market rule',dict(mkt=None)),('neither',dict(tstop=0,mkt=None)),('neither, bets x2',dict(tstop=0,mkt=None,risk=.014,wcap=.2))],
 'kell':[('as written',{}),('no selling into strength',dict(exh=0.)),('exit 50-day',dict(T1='s50',T2='s50')),('exit 50-day, breadth 40%',dict(T1='s50',T2='s50',mkt=D['br']>=40)),('cut after losses',dict(prog=1))]}
print('| Change | '+' | '.join(x[0] for x in SP)+' | whole period %/yr / worst |\n|---|---|---|---|---|')
for k in V:
    for n,kw in V[k]:
        w,t,g=go(k,**kw); s=pd.Series(w); print(f"| {k}: {n} | {cells(k,**kw)} | {100*cg(w,dates[START:]):.1f} / {100*(s/s.cummax()-1).min():.0f} |",flush=True)
