"""Writes the tested numbers the app's 🛡 Where to be screen shows (live-app/where/data.js)."""
from paths import LAB, ENG
from alloc import *
import json,sys
A1=pd.read_csv(LAB+'/alloc.csv').set_index('v'); WD=pd.read_csv(LAB+'/world.csv')
MIX={'plan':('15% gold plan',(.4,.35,.1,.15,0)),'steady':('Steadier',(.4,.25,.1,.25,0)),'calm':('Calmest',(.4,.15,.1,.35,0))}
sr=[]; mi=np.r_[START,np.nonzero(me)[0][np.nonzero(me)[0]>START]]; mx=[]
def row(T): 
    nav,fin,_,_=sim(T); v=nav[START:]; y_=pd.Series(v,dates[START:]).resample('YE').last(); y_=np.r_[v[0],y_.values]; return nav,dict(ret=round(100*(fin**(1/yrs)-1),1),fall=round(100*(v/np.maximum.accumulate(v)-1).min()),year=round(100*(y_[1:]/y_[:-1]-1).min()))
S={}
for k,(n,w) in MIX.items():
    S[k],o=row(fix(w)); s=PX[:,3].copy(); PX[:,3]=s*.96**((cday-cday[START])/365.25); o['gold4']=row(fix(w))[1]['ret']; PX[:,3]=s; o['stress']=round(100*(sim(fix(w),hair=.08)[1]**(1/yrs)-1),1); mx.append(dict(id=k,name=n,w=[round(100*x) for x in w[:4]],**o))
S['switch']=sim(J['EXIT funds+US to cash | Breadth rule (live in MID 10)'])[0]; S['nifty']=(1+(N.pct_change().fillna(0)+.013/250)).cumprod().to_numpy()
S={k:v/v[START] for k,v in S.items()}
hold=WD[WD.rule=='Hold'].set_index('m')
RU=[('avg','NIFTY below its 10-month average','NIFTY above 10-month average','10-month average (Faber)'),('yr','NIFTY lower than 12 months ago','NIFTY 12-month return above 0','12-month return > 0'),('blend','Trend over 1, 3, 6, 9 and 12 months','Trend blend, 1 to 12 months','Trend blend (1 to 12 months)'),
('br','Fewer than 40% of stocks above their 200-day average','Breadth rule (live in MID 10)',None),('crash','NIFTY down 7% in 5 days','Crash rule only, 20 days','Crash rule: -7% in 5 days, 20 days out'),('dd','NIFTY 10% below its high','Out at -10%, back above 200-day','Out at -10%, back above 200-day'),('vol','Market swings above 15% a year','Volatility target 15%','Volatility target 15%'),('pb','NIFTY expensive (P/B in its top fifth)','Expensive (P/B in top 20%): half',None)]
rules=[]
for i,n,a,w in RU:
    b=max(('gold','cash'),key=lambda t:A1.loc[f'EXIT funds+US to {t} | {a}','cagr']); q=A1.loc[f'EXIT funds+US to {b} | {a}']; g_=WD[WD.rule==w].set_index('m') if w else None
    rules.append(dict(id=i,name=n,to=b,ret=round(q.cagr,1),fall=round(q.dd),world=None if g_ is None else int((g_.cagr>hold.cagr).sum())))
ep=[('2000 to 2001','2000-02-11','2001-09-21'),('2004','2004-01-14','2004-05-17'),('2006','2006-05-10','2006-06-14'),('2008','2008-01-08','2008-10-27'),('2010 to 2011','2010-11-05','2011-12-20'),('2015 to 2016','2015-03-03','2016-02-25'),('2020, Covid','2020-01-14','2020-03-23'),('2021 to 2022','2021-10-18','2022-06-17'),('2024 to 2025','2024-09-26','2025-03-04')]
falls=[dict(n=n,**{k:round(100*(S[k][dates.get_loc(b)]/S[k][dates.get_loc(a)]-1)) for k in S}) for n,a,b in ep]
out=dict(made='2026-12-30',from_=str(dates[START].date()),to=str(dates[-1].date()),months=[str(dates[i])[:10] for i in mi],nav={k:[float('%.4g'%v[i]) for i in mi] for k,v in S.items()},mixes=mx,rules=rules,falls=falls,pb80=round(float(pb.quantile(.8)),2))
open(sys.argv[1],'w').write('/* Tested numbers for 🛡 Where to be: nse-engine backtest/lab/export_where.py, 2000 to 2026, after tax and costs. */\nconst WHERE = '+json.dumps(out,separators=(',',':'),ensure_ascii=False).replace('"from_"','"from"')+';\n'); print(json.dumps(mx,indent=0),json.dumps(rules),json.dumps(falls))
x=N.iloc[-1]; print('today',{k:round(float(np.asarray(v[0])[-1]),2) for k,v in R.items()}, float(pb.iloc[-1]), float(q_ if False else 0))
