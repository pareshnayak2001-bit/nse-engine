from paths import LAB, ENG
import sys,os,json,types,shutil,tempfile; import numpy as np,pandas as pd,core,outputs,run_monthly as M
T=tempfile.mkdtemp(); os.makedirs(T+'/state'); c=core.cfg(); P=[p for p in c['portfolios'] if p['id']=='power8'][0]
core.HERE=T; core.paper_path=lambda f:os.path.join(T,'state',f)
tg=[]; outputs.telegram=lambda c,m,*a,**k:tg.append(m); outputs.sheet=lambda *a,**k:tg.append('SHEET '+str(k.get('tab')))
core.fscores=lambda c,s,t:pd.Series(np.nan,index=s); core.pe_eps_info=lambda c,s:{}; core.fii_dii_info=lambda c,s:{}; core.weekly_supertrend=lambda c:{}; core.gold_price=lambda t,g:100.
import tracking; tracking.log_picks=lambda *a:None
L=LAB+'/'; Z=np.load(L+'panel.npz',allow_pickle=True); K=np.load(L+'ctx.npz'); d=pd.DatetimeIndex(Z['dates'])[-410:]
A=pd.DataFrame(Z['C'][-410:],index=d,columns=Z['syms']).dropna(axis=1,how='all'); TV=pd.DataFrame(Z['TV'][-410:],index=d,columns=Z['syms'])[A.columns]
I=pd.DataFrame({'NIFTY50':K['N'][-410:],'NIFTY500':K['N'][-410:]},index=d)
def day(i,**k):
    n=len(d)+i+1; F=core.features(A.iloc[:n],TV.iloc[:n],I.iloc[:n]); M.run_portfolio(c,types.SimpleNamespace(force=False),F,I.iloc[:n],d[n-1],P)
    s=json.load(open(T+'/state/'+core.paper_file(P,'holdings.json'))); print(d[n-1].date(),'pending',(s['pending'] or {}).get('target'),'units',list(s['units']),'cash',round(s['cash']),'expo',s.get('exposure'))
f=[i for i in range(-60,0) if d[i].month!=d[i-1].month][-1]
for i in (f-1,f,f+1,-1): day(i)
print(open(T+'/'+core.paper_file(P,'paper_nav.csv')).read()); print(len(tg),[x[:300] for x in tg])
