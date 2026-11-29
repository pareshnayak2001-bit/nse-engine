import urllib.request, re, html
H = {'User-Agent': 'Mozilla/5.0 (Macintosh) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20).read().decode('utf-8', 'ignore')
b = get('https://t.me/s/redboxglobalindia')
print('TG classes:', sorted(set(re.findall(r'class="(tgme_widget_message[a-z_ ]*)', b)))[:30])
i = b.find('tgme_widget_message'); print(b[i:i+3000])
for u in ['https://news.google.com/rss/search?q=site:zeebiz.com/hindi+when:1d&hl=hi&gl=IN&ceid=IN:hi',
          'https://www.zeebiz.com/hindi/latest.xml', 'https://www.zeebiz.com/hindi/rss/latest.xml',
          'https://www.youtube.com/@ZeeBusiness', 'https://www.youtube.com/@CNBCAwaaz']:
    try:
        x = get(u); print('OK', u, len(x), re.findall(r'"externalId":"(UC[^"]+)"|channel_id=(UC[\w-]+)', x)[:2], re.findall(r'<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>', x)[:4])
    except Exception as e: print('ERR', u, e)
x = get('https://www.zeebiz.com/latest.xml'); print(x[:2500])
