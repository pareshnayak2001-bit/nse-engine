import urllib.request, re, io, zipfile, json, datetime as dt
H={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36','Accept':'*/*','Referer':'https://www.nseindia.com/'}
def g(u,t=25,h=H):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=t); b=r.read(); print('OK',r.status,len(b),u); return b
    except Exception as e: print('FAIL',u,str(e)[:120]); return None
d=dt.date(2026,11,30)
b=g(f'https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip')
if b:
    z=zipfile.ZipFile(io.BytesIO(b)); t=z.read(z.namelist()[0]).decode(); L=t.splitlines(); print(L[0]); [print(x) for x in L[1:4]]
    print([x for x in L if ',NIFTY,' in x][:3])
for u in ['https://www.nseindia.com/api/allIndices','https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY','https://www.nseindia.com/api/marketStatus',
          'https://www.nseix.com/','https://www.nseix.com/api/market-data/gift-nifty','https://www.nseix.com/markets/equity-derivatives',
          'https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx','https://www.fpi.nsdl.co.in/','https://www.fpi.nsdl.co.in/web/StaticReports/FII_Daily_Investment_Limit_Monitoring.htm',
          'https://query1.finance.yahoo.com/v8/finance/chart/ES=F?range=2d&interval=1h']:
    b=g(u)
    if b:
        s=b.decode('utf8','ignore')
        if 'allIndices' in u:
            j=json.loads(s); [print({k:x.get(k) for k in ('index','last','percentChange','advances','declines','unchanged')}) for x in j['data'] if x['index'] in ('NIFTY 50','NIFTY 500','INDIA VIX','NIFTY BANK')]
        elif 'option-chain' in u: print(s[:300])
        else:
            print(s[:200].replace('\n',' '))
            print(sorted(set(re.findall(r'href="([^"]*(?:[Ll]imit|Red|Flag|GIFT|gift|nifty|Nifty)[^"]*)"',s)))[:30])
            print(re.findall(r'(?i)gift\s*nifty[^<]{0,120}',s)[:5])
