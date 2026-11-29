#!/usr/bin/env python3
"""Promoter-warning filter on MID 10 (mid caps 101-250, top 10, 20% trailing stop, breadth rule daily, after tax, cash 6%,
delisted included, average of 4 rebalance days). A NEW buy is skipped when the stock carries a promoter warning that was public
on the signal day, and the next-ranked stock comes up instead (holdings are never sold by the filter).
Warnings (point in time):
  shp_X   promoter + promoter-group holding in the latest filed quarterly shareholding is down >= X pts vs the quarter before
          (NSE corporate-share-holdings-master, usable from its broadcast date)
  sast_X  promoters net SOLD >= X% of the company in the last 90 days (NSE SAST Reg 29 disclosures; family transfers excluded)
  either  shp_1 or sast_1
Pledge history is not available free from NSE (its pledge API returns nothing), so pledges are not tested."""
import os, sys, json, time, re, itertools, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb, regime_bt as rb
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
dates = A.index; cols = list(A.columns)
rk = json.load(open(os.path.join(sb.DATA, 'ranks_v1.json'))); base = {int(d): v for d, v in rk['mid'].items()}
start = int(np.searchsorted(dates.values, sb.TRADE_FROM.to_datetime64()))
syms = sorted({cols[j] for d, l in base.items() if d >= start for j in l[:25]})
sb.log('candidate stocks', len(syms))

import requests
S = requests.Session(); S.headers.update({'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36',
                                          'Accept': 'application/json, text/plain, */*', 'Referer': 'https://www.nseindia.com/companies-listing/corporate-filings-insider-trading'})
def session():
    try: S.get('https://www.nseindia.com/companies-listing/corporate-filings-insider-trading', timeout=25)
    except Exception as e: sb.log('session', e)
if not os.environ.get('BT_OFFLINE'): session()
def api(path, **q):
    if os.environ.get('BT_OFFLINE'): return None
    for a in range(4):
        try:
            r = S.get('https://www.nseindia.com/api/' + path, params=q, timeout=40); time.sleep(0.7)
            if r.status_code == 200 and r.text.strip()[:1] in '[{': return r.json()
            if r.status_code in (401, 403): session()
        except Exception: pass
        time.sleep(3 * (a + 1))
    return None
CD = os.path.join(sb.DATA, 'promoter'); os.makedirs(CD, exist_ok=True)
def cached(name, fn):
    p = os.path.join(CD, name)
    if os.path.exists(p): return json.load(open(p))
    j = fn()
    if j is not None: json.dump(j, open(p, 'w'))
    return j
# 1) quarterly shareholding history per stock
SH = {}
for i, s in enumerate(syms):
    j = cached(f'shp_{s}.json', lambda: api('corporate-share-holdings-master', index='equities', symbol=s)) or []
    q = []
    for r in j:
        try: q.append((pd.to_datetime(r['date'], format='%d-%b-%Y'), pd.to_datetime(str(r.get('broadcastDate') or r.get('submissionDate'))[:11], format='%d-%b-%Y'), float(r['pr_and_prgrp'])))
        except Exception: pass
    if q: SH[s] = sorted(q)
    if i % 100 == 0: sb.log('shareholding', i, len(SH), f'{time.time()-t0:.0f}s')
first = pd.Series({s: q[0][0] for s, q in SH.items()})
sb.log('shareholding: stocks with data', len(SH), 'of', len(syms), 'earliest quarter median', first.median() if len(first) else None)
# 2) SAST Reg 29, month by month since 2014
rows = []
m = pd.Timestamp('2014-07-01')
while m < pd.Timestamp.today():
    e = m + pd.offsets.MonthEnd(0)
    j = cached(f'sast_{m:%Y%m}.json', lambda: api('corporate-sast-reg29', index='equities', from_date=m.strftime('%d-%m-%Y'), to_date=e.strftime('%d-%m-%Y')))
    for r in ((j or {}).get('data') or []):
        if (r.get('promoterType') or '').upper() != 'Y': continue
        if re.search(r'inter.?se|gift|transmission|family|off.?market transfer', str(r.get('acquisitionMode')), re.I): continue
        sale = (r.get('acqSaleType') or '').lower().startswith('sale')
        pct = pd.to_numeric(r.get('totSaleShare') if sale else r.get('totAcqShare'), errors='coerce')
        try: d = pd.to_datetime(str(r.get('timestamp') or r.get('sysTime'))[:11], format='%d-%b-%Y')
        except Exception: continue
        rows.append((r.get('symbol', '').strip(), d, -pct if sale else pct))
    m = m + pd.offsets.MonthBegin(1)
X = pd.DataFrame(rows, columns=['symbol', 'date', 'pct']).dropna().drop_duplicates()
sb.log('sast promoter rows', len(X), 'from', X['date'].min() if len(X) else None, f'{time.time()-t0:.0f}s')
ci = {s: i for i, s in enumerate(cols)}

def shp_drop(s, d):
    """Change in promoter holding in the latest quarter filed by day d (None if not known)."""
    q = [x for x in SH.get(s, []) if x[1] <= d]
    if len(q) < 2: return None
    return q[-1][2] - q[-2][2]
XS = {s: g.sort_values('date') for s, g in X.groupby('symbol')} if len(X) else {}
def sast_net(s, d):
    g = XS.get(s)
    if g is None: return 0.0
    w = g[(g['date'] <= d) & (g['date'] > d - pd.Timedelta(days=90))]
    return float(w['pct'].sum())
cache = {}
def flags(d):
    if d in cache: return cache[d]
    D = dates[d]; out = {}
    for j in base.get(d, [])[:25]:
        s = cols[j]; out[j] = (shp_drop(s, D), sast_net(s, D))
    cache[d] = out; return out
def rule(kind):
    if kind == 'base': return None
    def f(d):
        bad = set()
        for j, (ch, net) in flags(d).items():
            hit = {'shp_0.5': ch is not None and ch <= -0.5, 'shp_1': ch is not None and ch <= -1, 'shp_2': ch is not None and ch <= -2,
                   'sast_0.5': net <= -0.5, 'sast_2': net <= -2, 'either': (ch is not None and ch <= -1) or net <= -1}[kind]
            if hit: bad.add(j)
        return bad
    return f
B = rb.breadth(A, H, Lo, TV); bear = (B['br200'] < 40).reindex(dates).fillna(False)
e = np.where(bear.values, 0.5, 1.0); ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
mk = pd.Series(range(len(dates)), index=dates)
# how often a top-10 pick is flagged, and data coverage, by year
cov = []
for d in sorted(k for k in base if k >= start)[::21]:
    fl = flags(d)
    for j in base[d][:10]:
        chg, net = fl[j]; cov.append({'year': dates[d].year, 'has_shp': chg is not None, 'shp_1': chg is not None and chg <= -1, 'sast_1': net <= -1})
C_ = pd.DataFrame(cov).groupby('year').mean().mul(100).round(0)
sb.log('coverage by year\n' + C_.to_string())
VARS = ['base', 'shp_0.5', 'shp_1', 'shp_2', 'sast_0.5', 'sast_2', 'either']
res = []
for kind, k in itertools.product(VARS, sb.OFFSETS):
    sig = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch
    nav, tr, ns, _ = sb.simulate(dates, Cx, Ox, Hx, Lx, None, base, e, sig, 10, ('trail', .20), False, True, cash_rate=0.06, block=rule(kind), block_mode='next')
    st, y = sb.stats(nav)
    def part(a, b):
        s_ = nav[(nav.index >= a) & (nav.index < b)]
        return (s_.iloc[-1] / s_.iloc[0]) ** (365.25 / (s_.index[-1] - s_.index[0]).days) - 1 if len(s_) > 50 else np.nan
    res.append({'variant': kind, 'offset': k, **st, 'cagr_2021_now_only_data': part('2021-07-01', '2100-01-01'), 'win_rate': np.mean(np.array(tr) > 0), 'trades': len(tr)})
    sb.log(kind, k, f"{st['cagr']:.3f}")
R = pd.DataFrame(res); R.to_csv(os.path.join(sb.RES, 'promoter_runs.csv'), index=False)
G = R.groupby('variant', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), c2=('cagr_2021_now_only_data', 'mean'), win=('win_rate', 'mean'), n=('trades', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
names = {'base': 'MID 10 now (no filter)', 'shp_0.5': 'Skip if promoter holding down ≥0.5 pts last qtr', 'shp_1': 'Skip if down ≥1 pt', 'shp_2': 'Skip if down ≥2 pts',
         'sast_0.5': 'Skip if promoters net sold ≥0.5% in 90 days', 'sast_2': 'Skip if promoters net sold ≥2% in 90 days', 'either': 'Skip if down ≥1 pt OR net sold ≥1%'}
L = ['# Promoter-warning filter on MID 10 (skipped pick → next-ranked stock; after tax, delisted included, avg of 4 start days)', '',
     f'Shareholding history found for {len(SH)} of {len(syms)} candidate stocks; median first quarter {first.median().date() if len(first) else "n/a"}. '
     f'SAST promoter rows {len(X)} from {X["date"].min().date() if len(X) else "n/a"}. Pledge history: not available.', '',
     'Top-10 picks by year: % with shareholding data / % flagged (down ≥1 pt) / % flagged (net sold ≥1%):', '',
     '| Year | Has data % | Down ≥1 pt % | Sold ≥1% % |', '|---|---|---|---|']
L += [f'| {y} | {r["has_shp"]:.0f} | {r["shp_1"]:.0f} | {r["sast_1"]:.0f} |' for y, r in C_.iterrows()]
L += ['', '| Variant | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Jul 2021-now % | Win rate % | Trades |', '|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {names[r['variant']]} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {p(r['a'])} | {p(r['b'])} | {p(r['c2'])} | {p(r['win'])} | {r['n']:.0f} |" for _, r in G.iterrows()]
open(os.path.join(sb.RES, 'promoter_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
