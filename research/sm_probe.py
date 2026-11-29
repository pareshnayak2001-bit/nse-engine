"""Temporary probe 2."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import alerts, core
out = []
P = lambda *a: out.append(' '.join(str(x) for x in a))
n = alerts.NSE(); P('session', n.ok)
for q in [dict(index='equities', from_date='01-11-2026', to_date='28-11-2026'), dict(index='equities', period='Quarterly'), dict(index='equities')]:
    j = n.get('corporate-share-holdings-master', **q)
    P('== SHP', q, type(j).__name__, len(j) if j else 0, str(j)[:600] if j else '')
for opt in ['bulk_deals', 'block_deals']:
    for a, b in [('03-11-2026', '03-11-2026'), ('02-11-2026', '08-11-2026'), ('01-10-2026', '31-10-2026')]:
        r = n.get('historicalOR/bulk-block-short-deals', optionType=opt, **{'from': a, 'to': b})
        d = (r or {}).get('data') or []
        P('==', opt, a, b, len(d), 'keys', list(r.keys()) if isinstance(r, dict) else '', str(d[:1])[:300])
r = n.get('corporate-sast-reg29', index='equities', from_date='01-10-2026', to_date='28-11-2026'); d = (r or {}).get('data') or []
P('sast n', len(d), str(d[:1])[:800])
import time; t = time.time()
for s in ['KPITTECH', 'ZAGGLE', 'GAJA']:
    j = n.get('corporate-share-holdings-master', index='equities', symbol=s) or []
    P(s, len(j), j[0]['date'] if j else '', j[0].get('xbrlFileSize') if j else '')
    if j:
        t1 = time.time(); raw = core.http_get(j[0]['xbrl'], tries=2); P(' xbrl bytes', len(raw or b''), round(time.time() - t1, 1), 's')
P('elapsed', round(time.time() - t, 1))
open('research/sm_probe_out.txt', 'w').write('\n'.join(out)); print('\n'.join(out))
