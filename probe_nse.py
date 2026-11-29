import requests, time, json, datetime as dt
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
s = requests.Session(); s.headers.update({'User-Agent': UA, 'Accept': 'application/json, text/plain, */*', 'Accept-Language': 'en-US,en;q=0.9', 'Referer': 'https://www.nseindia.com/'})
for u in ['https://www.nseindia.com/', 'https://www.nseindia.com/companies-listing/corporate-filings-insider-trading']:
    try: r = s.get(u, timeout=20); print('HOME', u, r.status_code, len(r.content), list(s.cookies.keys()))
    except Exception as e: print('HOME', u, 'ERR', e)
    time.sleep(1)
t = dt.date.today(); f = t - dt.timedelta(days=7); F = lambda d: d.strftime('%d-%m-%Y')
urls = [f'https://www.nseindia.com/api/corporates-pit?index=equities&from_date={F(f)}&to_date={F(t)}',
        'https://www.nseindia.com/api/corporate-pledgedata?index=equities',
        'https://www.nseindia.com/api/event-calendar',
        'https://www.nseindia.com/api/corporate-board-meetings?index=equities',
        f'https://www.nseindia.com/api/corporate-sast-reg29?index=equities&from_date={F(f)}&to_date={F(t)}',
        'https://www.nseindia.com/api/corporate-share-holdings-master?index=equities',
        'https://nsearchives.nseindia.com/content/RSS/Insider_Trading.xml',
        'https://nsearchives.nseindia.com/content/RSS/Shareholding_Pattern.xml',
        'https://nsearchives.nseindia.com/content/RSS/SAST.xml']
for u in urls:
    try:
        r = s.get(u, timeout=30); b = r.text
        print('URL', u, r.status_code, len(b)); print(b[:700].replace('\n', ' ')); print()
    except Exception as e: print('URL', u, 'ERR', e)
    time.sleep(2)
b = requests.Session(); b.headers.update({'User-Agent': UA, 'Referer': 'https://www.bseindia.com/', 'Origin': 'https://www.bseindia.com', 'Accept': 'application/json'})
for u in ['https://api.bseindia.com/BseIndiaAPI/api/InsiderTrade15/w?scripcode=&fromdt=&todt=&ddlSecType=&ddlTransType=&ddlType=&ddlPersonType=',
          'https://api.bseindia.com/BseIndiaAPI/api/Corpforthresults/w']:
    try: r = b.get(u, timeout=30); print('BSE', u, r.status_code, len(r.text)); print(r.text[:500]); print()
    except Exception as e: print('BSE', u, 'ERR', e)
