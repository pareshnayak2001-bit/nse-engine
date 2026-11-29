import urllib.request, re, sys
U = sys.argv[1:] or """
https://t.me/s/redboxindia
https://t.me/s/RedboxGlobal
https://t.me/s/redboxglobalindia
https://t.me/s/redbox_global
https://t.me/s/RedboxGlobalIndia
https://t.me/s/redboxglobal_india
https://www.zeebiz.com/rss
https://www.zeebiz.com/latest.xml
https://www.zeebiz.com/markets.xml
https://www.zeebiz.com/market-news.xml
https://www.zeebiz.com/hindi/rss
https://www.cnbctv18.com/commonfeeds/v1/cne/rss/market.xml
https://www.cnbctv18.com/commonfeeds/v1/cne/rss/latest.xml
https://hindi.cnbctv18.com/commonfeeds/v1/hin/rss/market.xml
https://hindi.cnbctv18.com/commonfeeds/v1/hin/rss/latest.xml
https://www.cnbctv18.com/rss/
https://pulse.zerodha.com/feed.xml
https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en
https://news.google.com/rss/search?q=site:zeebiz.com+when:1d&hl=en-IN&gl=IN&ceid=IN:en
https://news.google.com/rss/search?q=site:hindi.cnbctv18.com+when:1d&hl=hi&gl=IN&ceid=IN:hi
https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-IN&gl=IN&ceid=IN:en
https://news.google.com/rss/headlines/section/topic/NATION?hl=en-IN&gl=IN&ceid=IN:en
https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en
https://feeds.bbci.co.uk/news/world/rss.xml
https://www.thehindu.com/news/national/feeder/default.rss
https://www.livemint.com/rss/markets
https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms
https://www.moneycontrol.com/rss/marketreports.xml
https://www.business-standard.com/rss/markets-106.rss
https://www.youtube.com/feeds/videos.xml?user=cnbcawaaz
https://www.youtube.com/feeds/videos.xml?user=ZeeBusiness
""".split()
for u in U:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Macintosh) AppleWebKit/537.36 Chrome/124 Safari/537.36'}), timeout=20)
        b = r.read().decode('utf-8', 'ignore')
        items = len(re.findall(r'<item|<entry|tgme_widget_message_text', b))
        t = re.findall(r'<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>', b)[:3]
        print('OK ', r.status, len(b), 'items=%d' % items, u, '|', ' || '.join(x[:70] for x in t))
    except Exception as e:
        print('ERR', u, str(e)[:80])
