import os,sys
s=open('/home/user/nse-engine/backtest/lab/fetch.py').read().replace('dt.date(1998,1,1)','dt.date(2014,12,1)').replace('dt.date(2026,12,29)','dt.date(2027,1,1)')
sys.path.insert(0,'/home/user/nse-engine/backtest/lab'); exec(s)
