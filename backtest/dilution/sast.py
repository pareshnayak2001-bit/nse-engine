import sys,os,json,pandas as pd,threading
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..'));import alerts
from concurrent.futures import ThreadPoolExecutor
D=os.path.expanduser('~/lab/sast');os.makedirs(D,exist_ok=True);L=threading.local()
def one(m):
    p=f'{D}/{m}.json'
    if os.path.exists(p):return 0
    if not hasattr(L,'n'):L.n=alerts.NSE()
    j=L.n.get('corporate-sast-reg29',index='equities',from_date=alerts.F(m.start_time.date()),to_date=alerts.F(m.end_time.date()))
    if j is None:return 1
    json.dump(j,open(p,'w'));return 0
with ThreadPoolExecutor(3) as ex:print('sast failed',sum(ex.map(one,pd.period_range('2018-01','2027-01',freq='M'))))
