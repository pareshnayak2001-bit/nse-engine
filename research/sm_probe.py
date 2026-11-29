"""Temporary probe: which NSE endpoints give big-investor / MF holdings from GitHub runners."""
import sys, os, json, re, io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import alerts, core
out = []
P = lambda *a: out.append(' '.join(str(x) for x in a))
n = alerts.NSE(); P('session', n.ok)
j = n.get('corporate-share-holdings-master', index='equities', symbol='TATAELXSI') or []
P('SHP rows', len(j)); P(json.dumps(j[:2], indent=1)[:3000])
for r in j[:1]:
    for k, v in r.items():
        if isinstance(v, str) and ('http' in v or v.endswith('.xml')):
            P('link field', k, v)
            raw = core.http_get(v, tries=2)
            if raw:
                x = raw.decode('utf-8', 'replace'); P('xbrl len', len(x))
                tags = sorted(set(re.findall(r'<in-bse-shp:([A-Za-z]+)', x)) | set(re.findall(r'<([a-z\-]+:[A-Za-z]+)', x)))
                P('tags', tags[:400])
                P(x[:200]); 
                i = x.find('MutualFund'); P('MF ctx', x[max(0,i-500):i+1500] if i>=0 else 'none')
                i = x.find('NameOfTheShareholder'); P('name ctx', x[max(0,i-300):i+800] if i>=0 else 'none')
                open('research/sample_shp.xml','w').write(x)
for path, q in [('historical/bulk-deals', {'from': '01-11-2026', 'to': '28-11-2026'}),
                ('historical/block-deals', {'from': '01-11-2026', 'to': '28-11-2026'}),
                ('historical/bulk-deals', {'optionType': 'bulk_deals', 'from': '01-11-2026', 'to': '28-11-2026'}),
                ('historicalOR/bulk-block-short-deals', {'optionType': 'bulk_deals', 'from': '01-11-2026', 'to': '28-11-2026'}),
                ('historicalOR/bulk-block-short-deals', {'optionType': 'bulk_deals', 'from': '01-01-2026', 'to': '31-01-2026'}),
                ('snapshot-capital-market-largedeal', {})]:
    r = n.get(path, **q); P('==', path, q, type(r).__name__, str(r)[:1500])
    if isinstance(r, dict) and r.get('data'): P('n', len(r['data']))
open('research/sm_probe_out.txt', 'w').write('\n'.join(out))
print('\n'.join(out)[:20000])
