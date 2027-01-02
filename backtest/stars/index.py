from nse import *
import json,os,datetime as dt
out={}; p='shp/index.json'
a=dt.date(2018,4,1)
while a<=dt.date(2027,1,2):
    b=min(a+dt.timedelta(days=6),dt.date(2027,1,2)); k=api('corporate-share-holdings-master',index='equities',from_date=a.strftime('%d-%m-%Y'),to_date=b.strftime('%d-%m-%Y')) 
    if k is None: print('FAIL',a,flush=True); k=[]
    for x in k: out[str(x['recordId'])]={q:x.get(q) for q in('symbol','isin','date','broadcastDate','submissionDate','xbrl','name','pr_and_prgrp')}
    if len(k)>=0 and a.day<=7: print(a,len(k),len(out),flush=True)
    a=b+dt.timedelta(days=1)
json.dump(list(out.values()),open(p,'w')); print('DONE',len(out))
