import json,re,pandas as pd,urllib.request
d=json.load(open('/tmp/w/past_issues.json')); R=[]
for x in d:
    if x.get('securityType')!='Equity': continue
    R.append(dict(sym=(x.get('symbol') or '').strip(),old=x.get('symbolOld') or x.get('oldSymbol'),co=x.get('company'),end=x['ipoEndDate'],listed=x.get('listingDate'),issue=x.get('issuePrice'),pr=x.get('priceRange'),typ=x.get('issueType')))
I=pd.DataFrame(R); I['listed']=pd.to_datetime(I.listed,format='%d-%b-%Y',errors='coerce'); I['end']=pd.to_datetime(I.end,format='%d-%b-%Y')
import sys; sys.path.insert(0,'/home/user/nse-engine'); import core
c=core.cfg(); c['data']['path']='/root/lab'; SC=core.symbol_changes(c)
def now(s,d):
    for r in SC.itertuples():
        if r.old==s and r.eff>=d: s=r.new
    return s
I['cur']=[now(a,b) for a,b in zip(I.sym,I.end)]
I.to_csv('/tmp/w/ipos.csv',index=False); I.cur.drop_duplicates().to_csv('/tmp/w/s1.txt',index=False,header=False)
print(len(I),I.cur.nunique(),I.listed.isna().sum(),(I.cur!=I.sym).sum()); print(I[I.listed.isna()].to_string()[:3000])
