import urllib.request, re, json, html
H={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36','Accept':'*/*','Referer':'https://www.nseindia.com/'}
def g(u,t=30):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=t); b=r.read(); print('OK',r.status,len(b),u); return b.decode('utf8','ignore')
    except Exception as e: print('FAIL',u,str(e)[:120]); return ''
s=g('https://www.nseindia.com/api/marketStatus'); print(json.dumps(json.loads(s).get('giftnifty'))); print([k for k in json.loads(s)])
s=g('https://www.fpi.nsdl.co.in/web/Reports/ForeignInvestmentLimitMonitoringListing.aspx')
t=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' | ',s)); i=t.find('Red'); print(t[max(0,i-500):i+3000])
print(sorted(set(re.findall(r'href="([^"]+)"',s)))[:60])
