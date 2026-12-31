from common import *
X=pd.read_csv(LAB+'/idx_m.csv',parse_dates=['date']).set_index('date'); a=pd.read_csv(ENG+'/backtest/crash_data/nifty500.csv',parse_dates=['date']).set_index('date')['v']
n5=pd.concat([a,X.n500[X.index>a.index[-1]]]); 
def c(s,p,q):
    s0=s[:p]; base=s0.iloc[-1] if len(s0) else s.iloc[0]; d0=s0.index[-1] if len(s0) else s.index[0]; e=s[:q]; return f'{100*((e.iloc[-1]/base)**(365.25/(e.index[-1]-d0).days)-1):.1f} from {d0.date()}'
for n,s in (('NIFTY500',n5),('Midcap100 monthly',X.mid100)):
    print(n,[c(s,p,q) for p,q in (('2005-12-31','2026-12-31'),('2005-12-31','2012-12-31'),('2012-12-31','2019-12-31'),('2019-12-31','2026-12-31'))],'worst',round(100*(s/s.cummax()-1).min(),1)); y=s.resample('YE').last().pct_change(); print((100*y).round(0).to_dict().values())
