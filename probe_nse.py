import requests, time, json, datetime as dt
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
s = requests.Session(); s.headers.update({'User-Agent': UA, 'Accept': 'application/json, text/plain, */*', 'Accept-Language': 'en-US,en;q=0.9', 'Referer': 'https://www.nseindia.com/companies-listing/corporate-filings-insider-trading'})
r = s.get('https://www.nseindia.com/companies-listing/corporate-filings-insider-trading', timeout=20); print('HOME', r.status_code)
t = dt.date.today(); F = lambda d: d.strftime('%d-%m-%Y')
def show(u, n=1500):
    try:
        r = s.get(u, timeout=40); print('URL', u, r.status_code, len(r.text))
        try:
            j = r.json(); d = j.get('data', j) if isinstance(j, dict) else j
            print('keys', list(j.keys()) if isinstance(j, dict) else type(j), 'n', len(d) if hasattr(d, '__len__') else '')
            print(json.dumps(d[:2] if isinstance(d, list) else d)[:n])
        except Exception: print(r.text[:n])
    except Exception as e: print('URL', u, 'ERR', e)
    print(); time.sleep(2)
show('https://www.nseindia.com/api/corporates-pit?index=equities')
show(f'https://www.nseindia.com/api/corporates-pit?index=equities&from_date={F(t-dt.timedelta(days=30))}&to_date={F(t)}')
show('https://www.nseindia.com/api/corporates-pit?index=equities&symbol=SBC')
show('https://www.nseindia.com/api/corporate-pledgedata?index=equities&symbol=SBC')
show(f'https://www.nseindia.com/api/corporate-pledgedata?index=equities&from_date={F(t-dt.timedelta(days=90))}&to_date={F(t)}')
show('https://www.nseindia.com/api/event-calendar', 800)
show(f'https://www.nseindia.com/api/corporate-sast-reg29?index=equities&from_date={F(t-dt.timedelta(days=7))}&to_date={F(t)}', 2500)
show('https://www.nseindia.com/api/corporate-share-holdings-master?index=equities&symbol=SBC', 1200)
x = requests.get('https://nsearchives.nseindia.com/content/RSS/Insider_Trading.xml', headers={'User-Agent': UA}, timeout=30).text
i = x.find('<item>'); print('RSS ITEMS', x[i:i + 2500])
