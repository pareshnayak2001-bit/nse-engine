import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd, core
Fl = pd.read_csv('state/smart_money/filings.csv', dtype=str)
out = []
for s in ['ZAGGLE', 'SAFARI', 'TFCILTD']:
    r = Fl[(Fl.symbol == s)].sort_values('qtr').iloc[-1]
    x = core.http_get(r.xbrl).decode('utf-8', 'replace')
    names = re.findall(r'<in-bse-shp:NameOfTheShareholder contextRef="([^"]+)">([^<]+)<', x)
    out.append(f'== {s} {len(names)}')
    for c, n in names: 
        k = c[2:] if c.startswith('D_') else c
        m = re.search(rf'<in-bse-shp:ShareholdingAsAPercentageOfTotalNumberOfShares contextRef="{re.escape(k)}"[^>]*>([^<]*)<', x)
        out.append(f'{c} | {n} | {m.group(1) if m else None}')
    i = x.find('KACHOLIA'); i = i if i >= 0 else x.lower().find('kacholia')
    out.append('ctx: ' + (x[max(0, i - 1500):i + 1500] if i >= 0 else 'none'))
open('research/sm_probe_out.txt', 'w').write('\n'.join(out))
