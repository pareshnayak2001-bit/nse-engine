import requests,time
S=requests.Session(); S.headers.update({'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36','Accept':'application/json, text/plain, */*'})
PG='https://www.nseindia.com/companies-listing/corporate-filings-shareholding-pattern'
def sess():
    S.headers['Referer']=PG; S.get(PG,timeout=30)
def api(path,**q):
    for a in range(5):
        try:
            r=S.get('https://www.nseindia.com/api/'+path,params=q,timeout=60); time.sleep(.7)
            if r.status_code==200 and r.text.strip()[:1] in '[{': return r.json()
            sess()
        except Exception as e: print('api',e)
        time.sleep(3*(a+1))
sess()
