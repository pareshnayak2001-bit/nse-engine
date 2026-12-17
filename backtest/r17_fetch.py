"""17 Dec 2026 research: make sure the Screener pages + chart EPS/sales (public, no login) exist for every stock the r17 tests rank
(mid+small uptrend lists at month-ends from FROM). Same fetch as rerating_bt.py; skips files already cached; stops after FETCH_MIN minutes."""
import os, sys, time, json, re, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load(); F = core.features(A, TV, I); dates = A.index
FROM = pd.Timestamp(os.environ.get('FROM', '2017-01-01')) - pd.Timedelta(days=40)
mk = pd.Series(range(len(dates)), index=dates)
me = [int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= FROM]
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}
PQ = {'min_turnover_cr': 10, 'size_rank': [101, 500], 'size_rank_floor_cr': 1}
U = set()
for d in me:
    U |= set(core.momentum_scores(F, dates[d], c, PS).index[:80]); U |= set(core.momentum_scores(F, dates[d], c, PQ).index)
SD = os.path.join(sb.DATA, 'screener'); GD = os.path.join(sb.DATA, 'screener_g'); os.makedirs(SD, exist_ok=True); os.makedirs(GD, exist_ok=True)
GAP = float(os.environ.get('SCREENER_GAP', '3'))
def get(url):
    time.sleep(GAP)
    try: return core.http_get(url, tries=3, backoff=20)
    except Exception: return None
def fetch(sym):
    hp, gp_ = os.path.join(SD, sym + '.html'), os.path.join(GD, sym + '.json')
    have_g = os.path.exists(gp_); saved = os.path.exists(hp)
    if (saved or os.path.exists(hp + '.none')) and have_g: return
    q = urllib.parse.quote(sym, safe=''); out = {}
    for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
        raw = get(url)
        if not raw: continue
        if not saved and raw.count(b'<td') > 60: open(hp, 'wb').write(raw); saved = True
        if not have_g and not out.get('eps'):
            m = re.search(rb'data-company-id="(\d+)"', raw)
            if m:
                cid = m.group(1).decode()
                for key, qq in [('eps', 'Price+to+Earning-Median+PE-EPS'), ('sales', 'Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales')]:
                    r = get(f'https://www.screener.in/api/company/{cid}/chart/?q={qq}&days=4000&consolidated={cons}')
                    try: j = json.loads(r) if r else {}
                    except Exception: j = {}
                    for ds in j.get('datasets', []):
                        if ds.get('metric') in ('EPS', 'Sales') or (key == 'sales' and 'sales' not in out and str(ds.get('metric')) != 'Market Cap to Sales' and 'Median' not in str(ds.get('label', ''))):
                            out[key] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
        if saved and (have_g or out.get('eps')): break
    if not saved: open(hp + '.none', 'w').write('none')
    if not have_g: json.dump(out, open(gp_, 'w'))
todo = [s for s in sorted(U) if not ((os.path.exists(os.path.join(SD, s + '.html')) or os.path.exists(os.path.join(SD, s + '.html.none'))) and os.path.exists(os.path.join(GD, s + '.json')))]
sb.log('symbols', len(U), 'already cached', len(U) - len(todo), 'to download', len(todo))
deadline = time.time() + 60 * float(os.environ.get('FETCH_MIN', '150'))
with ThreadPoolExecutor(int(os.environ.get('THREADS', '2'))) as ex:
    for i, _ in enumerate(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo)):
        if i % 100 == 0: sb.log('fetched', i, f'{time.time()-t0:.0f}s')
sb.log('done; pages', len([f for f in os.listdir(SD) if f.endswith('.html')]), 'charts', len(os.listdir(GD)))
