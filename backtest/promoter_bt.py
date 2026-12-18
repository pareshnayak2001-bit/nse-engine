"""PROMOTERS BUYING as a ranking priority inside MID 10 / GROWTH 10 (PARESH chose "Backtest it", 17 Dec 2026, after the winners study:
stocks whose promoter holding rose over the last year doubled 1.31x as often, in every period and size/volatility group).

Signal (point in time): promoter holding from the Screener page (yearly + last 12 quarterly shareholding columns, each used 30 days
after its quarter end) is up >= X points vs a year earlier (X = 0.5 main, 1.0 strict). No data = not buying.
Portfolios: the same live MID 10 machinery as rerating_bt.py / excellent_bt.py (two half-portfolios day 1 + 11, 25% band, weekly
SuperTrend(10,3) exit, two-step breadth gold, keep 2x, 0.3%/side, after tax, delisted stocks in prices), from FROM (default 2018-01:
promoter history is mostly 2017+). Growth data (TTM EPS/sales from Screener charts) used 7 days late, as in earlier GROWTH 10 tests.
Research only.
"""
import os, sys, time, inspect, json, re, collections
from concurrent.futures import ThreadPoolExecutor

import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
P = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}; N = 10
VOL = F['vol'].to_numpy()

# weekly SuperTrend(10,3) down at a week's last close (same code as ipo_bt.py)
nD, nS = A.shape
Cf, Hf, Lf = A.ffill(limit=5), H.ffill(limit=5), Lo.ffill(limit=5)
wkey = dates.to_period('W-FRI'); last_day = pd.Series(range(nD), index=dates).groupby(wkey).max()
Wc = Cf.groupby(wkey).last(); Wh = Hf.groupby(wkey).max(); Wl = Lf.groupby(wkey).min(); pc = Wc.shift(1)
TRW = pd.concat([(Wh - Wl), (Wh - pc).abs(), (Wl - pc).abs()]).groupby(level=0).max().reindex(Wc.index)
atr10 = TRW.ewm(alpha=1 / 10, adjust=False, min_periods=10).mean().to_numpy()
hl2 = ((Wh + Wl) / 2).to_numpy(); wc = Wc.to_numpy(); nW = len(Wc)
ub0, lb0 = hl2 + 3 * atr10, hl2 - 3 * atr10
fu = np.full((nW, nS), np.nan); fl_ = np.full((nW, nS), np.nan); up = np.ones((nW, nS), bool)
for w in range(nW):
    if w == 0: fu[w], fl_[w] = ub0[w], lb0[w]; continue
    pu, pl, pcw = fu[w - 1], fl_[w - 1], wc[w - 1]
    fu[w] = np.where(np.isnan(pu) | (ub0[w] < pu) | (pcw > pu), ub0[w], pu)
    fl_[w] = np.where(np.isnan(pl) | (lb0[w] > pl) | (pcw < pl), lb0[w], pl)
    prev = up[w - 1]; up[w] = np.where(prev, ~(wc[w] < fl_[w]), wc[w] > fu[w])
    up[w] = np.where(np.isnan(wc[w]) | np.isnan(atr10[w]), prev, up[w])
STDOWN = np.zeros((nD, nS), bool); STDOWN[last_day.to_numpy()] = ~up

# two-step breadth rule, the non-stock part in gold
B = rb.breadth(A, H, Lo, TV); br = B['br200'].reindex(dates)
weak = (br < 40).fillna(False).to_numpy(); vweak = (br < 25).fillna(False).to_numpy()
e = np.where(vweak, 0., np.where(weak, .5, 1.))
gp = os.path.join(sb.DATA, 'gold.csv')
if not os.path.exists(gp):
    import yfinance as yf
    g = yf.download('GOLDBEES.NS', start='2012-01-01', auto_adjust=True, progress=False)['Close'].squeeze()
    if len(g) < 2000:
        a_ = yf.download('GC=F', start='2012-01-01', auto_adjust=True, progress=False)['Close'].squeeze()
        b_ = yf.download('INR=X', start='2012-01-01', auto_adjust=True, progress=False)['Close'].squeeze()
        g = (a_ * b_.reindex(a_.index).ffill()).dropna()
    g.index = pd.to_datetime(g.index).tz_localize(None); g.name = 'gold'; g.to_frame().to_csv(gp)
G = pd.read_csv(gp, index_col=0, parse_dates=True)['gold'].reindex(dates).ffill()
gret = (G / G.shift(1)).fillna(1.0).to_numpy()
days = np.r_[0, np.diff(dates.values).astype('timedelta64[D]').astype(float)]
GROW = np.where(weak, gret, 1.06 ** (days / 365.25))
chg = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
mk = pd.Series(range(len(dates)), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | chg for k in sb.OFFSETS}


sb.TRADE_FROM = pd.Timestamp(os.environ.get('FROM', '2018-01-01'))
need = sorted((set().union(*SIG.values()) | set(int(x) for x in last_day.to_numpy())))
need = [x for x in need if dates[x] >= sb.TRADE_FROM - pd.Timedelta(days=20)]
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}
PW = {'min_turnover_cr': 3, 'size_rank': [101, 750], 'ipo_min_days': 126}     # wider: smaller companies like RPEL

# 1) Screener pages + charts (same cache as winners_bt.py); fill the stocks of the mid+small lists that are still missing
import urllib.parse, io
from bs4 import BeautifulSoup
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=40)))
U = set()
for d in me: U |= set(core.momentum_scores(F, dates[d], c, PS).index)
SD = os.path.join(sb.DATA, 'screener'); WD = os.path.join(sb.DATA, 'screener_w'); os.makedirs(SD, exist_ok=True); os.makedirs(WD, exist_ok=True)
GAP = float(os.environ.get('SCREENER_GAP', '3'))
def get(url):
    time.sleep(GAP)
    try: return core.http_get(url, tries=3, backoff=20)
    except Exception: return None
CHARTS = [('pe', 'Price+to+Earning-Median+PE-EPS'), ('sales', 'Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales'), ('margin', 'GPM-OPM-NPM-Quarter+Sales')]
def fetch(sym):
    hp, wp = os.path.join(SD, sym + '.html'), os.path.join(WD, sym + '.json')
    saved = os.path.exists(hp); have_w = os.path.exists(wp)
    if (saved or os.path.exists(hp + '.none')) and (have_w or os.path.exists(wp + '.none')): return
    q = urllib.parse.quote(sym, safe=''); out = {}
    for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
        raw = get(url)
        if not raw: continue
        if not saved and raw.count(b'<td') > 60: open(hp, 'wb').write(raw); saved = True
        if not have_w and not out.get('EPS'):
            m = re.search(rb'data-company-id="(\d+)"', raw)
            if m:
                cid = m.group(1).decode()
                for key, qq in CHARTS:
                    r = get(f'https://www.screener.in/api/company/{cid}/chart/?q={qq}&days=4000&consolidated={cons}')
                    try: j = json.loads(r) if r else {}
                    except Exception: j = {}
                    for ds in j.get('datasets', []):
                        met = str(ds.get('metric') or ds.get('label') or '')
                        if met and met not in out: out[met] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
        if saved and (have_w or out.get('EPS')): break
    if not saved: open(hp + '.none', 'w').write('none')
    if not have_w and out: json.dump(out, open(wp, 'w'))
    elif not have_w: open(wp + '.none', 'w').write('none')
done = lambda s: (os.path.exists(os.path.join(SD, s + '.html')) or os.path.exists(os.path.join(SD, s + '.html.none'))) and \
                 (os.path.exists(os.path.join(WD, s + '.json')) or os.path.exists(os.path.join(WD, s + '.json.none')))
todo = sorted(s for s in U if not done(s))
sb.log('mid+small list symbols', len(U), 'to download', len(todo))
deadline = t0 + 60 * float(os.environ.get('FETCH_MIN', '120'))
with ThreadPoolExecutor(int(os.environ.get('THREADS', '3'))) as ex:
    list(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo))
sb.log('still missing', sum(not done(s) for s in U))

# 2) TTM EPS / sales growth (charts) for the GROWTH 10 "growers first" step
GS = {}
def series(v):
    if not v or len(v) < 2: return None
    d = np.array(pd.to_datetime([x[0] for x in v]).values.astype('datetime64[D]')); y = np.array([x[1] for x in v], float)
    o = np.argsort(d); d, y = d[o], y[o]; keep = np.r_[True, np.diff(y) != 0]; return d[keep], y[keep]
for s in U:
    p = os.path.join(WD, s + '.json')
    if not os.path.exists(p): continue
    try: j = json.load(open(p))
    except Exception: continue
    g = {}
    ee = series(j.get('EPS'))
    if ee: g['eps'] = ee
    v = j.get('Sales') or next((j[k] for k in j if 'Sales' in k and 'Median' not in k and 'Cap' not in k and k != 'Quarter Sales'), None)
    sr = series(v)
    if sr: g['sales'] = sr
    if g: GS[s] = g
LAG = np.timedelta64(int(os.environ.get('GLAG', '7')), 'D')
def yoy(s, k, t):
    g = GS.get(s, {}).get(k)
    if g is None: return np.nan
    dts, v = g; T = np.datetime64(t, 'D') - LAG
    i = np.searchsorted(dts, T, side='right') - 1
    if i < 0 or (T - dts[i]) > np.timedelta64(200, 'D'): return np.nan
    j = np.searchsorted(dts, T - np.timedelta64(365, 'D'), side='right') - 1
    if j < 0 or v[j] <= 0: return np.nan
    return v[i] / v[j] - 1

# 3) promoter holding history (yearly + quarterly shareholding), each column used 30 days after its quarter end
def shp_table(soup, sid):
    div = soup.find(id=sid)
    if div is None or div.find('table') is None: return None
    df = pd.read_html(io.StringIO(str(div.find('table'))))[0]
    df.iloc[:, 0] = df.iloc[:, 0].astype(str).str.replace('\xa0', ' ').str.replace('+', '').str.strip()
    df = df.set_index(df.columns[0]); keep = {}
    for col in df.columns:
        m = re.match(r'^([A-Z][a-z]{2}) (\d{4})', re.sub(r'\s+', ' ', str(col)).strip())
        if m and m.group(1) in core.MON: keep.setdefault(f'{m.group(1)} {m.group(2)}', col)
    return df[list(keep.values())].map(core._num).set_axis(list(keep), axis=1)
PROM = {}
for s in U:
    p = os.path.join(SD, s + '.html')
    if not os.path.exists(p): continue
    try:
        soup = BeautifulSoup(open(p, encoding='utf-8', errors='replace').read(), 'lxml'); rec = {}
        for sid in ('yearly-shp', 'quarterly-shp'):
            t_ = shp_table(soup, sid)
            if t_ is None or t_.empty: continue
            v = core._row(t_, list(t_.columns), 'Promoters')
            for k, x in v.items():
                if pd.notna(x): rec[(pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=30)).to_datetime64()] = x
        if rec:
            sr = pd.Series(rec).sort_index(); PROM[s] = (sr.index.values.astype('datetime64[D]'), sr.to_numpy(float))
    except Exception as ex_: sb.log('shp parse failed', s, str(ex_)[:60])
sb.log('promoter history for', len(PROM), 'of', len(U), '| growth charts', len(GS))
def prom_chg(s, t):
    a = PROM.get(s)
    if a is None: return np.nan
    d_, v = a; T = np.datetime64(t, 'D')
    i = np.searchsorted(d_, T, side='right') - 1
    if i < 0 or (T - d_[i]) > np.timedelta64(200, 'D'): return np.nan
    j = np.searchsorted(d_, T - np.timedelta64(365, 'D'), side='right') - 1
    if j < 0 or (T - d_[j]) > np.timedelta64(560, 'D') or j == i: return np.nan
    return v[i] - v[j]

# 4) rankings
RKS = collections.defaultdict(dict); ME_SET = set(me); need = sorted(set(need) | set(me)); CNT = []
first = lambda lst, f: [s for s in lst if f(s)] + [s for s in lst if not f(s)]
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS)
    pc = {s: prom_chg(s, t) for s in set(lm.index[:40]) | set(ls.index[:60])}
    b5 = lambda s: pc.get(s, np.nan) >= 0.5; b10 = lambda s: pc.get(s, np.nan) >= 1.0
    eg = {s: yoy(s, 'eps', t) for s in ls.index[:50]}; sg = {s: yoy(s, 'sales', t) for s in ls.index[:50]}
    gw = lambda s: eg.get(s, np.nan) >= 0.5 and sg.get(s, np.nan) >= 0.3
    top = lambda idx: [ci[s] for s in idx[:60]]
    lmi = list(lm.index); t50 = list(ls.index[:50])
    RKS['live'][d] = top(lmi)
    RKS['mid_b5_20'][d] = top(first(lmi[:20], b5) + lmi[20:])          # MID 10: buyers inside the top 20 come first
    RKS['mid_b10_20'][d] = top(first(lmi[:20], b10) + lmi[20:])
    RKS['g10'][d] = top(first(t50, gw))
    pri = lambda b: [s for s in t50 if gw(s) and b(s)] + [s for s in t50 if gw(s) and not b(s)] + [s for s in t50 if b(s) and not gw(s)] + [s for s in t50 if not gw(s) and not b(s)]
    RKS['g10_b5'][d] = top(pri(b5)); RKS['g10_b10'][d] = top(pri(b10))
    RKS['g10_bfirst'][d] = top(first(first(t50, gw), b5))               # buyers above growers
    RKS['ms_b5_50'][d] = top(first(t50, b5))
    if d in ME_SET: CNT.append({'date': t, 'mid_top20_b5': sum(b5(s) for s in lmi[:20]), 'top50_b5': sum(b5(s) for s in t50),
                               'top50_b10': sum(b10(s) for s in t50), 'top50_known': sum(pd.notna(pc.get(s, np.nan)) for s in t50)})
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * 1.25 and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * 1.25 + 1:')]:
    assert a in src, a; src = src.replace(a, b)
def make(keep):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=keep); exec(src, ns); return ns['simulate']
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
VAR = [('MID 10 live', 'live'), ('MID 10, promoters +0.5 pt first (inside top 20)', 'mid_b5_20'), ('MID 10, promoters +1 pt first (inside top 20)', 'mid_b10_20'),
       ('GROWTH 10 live (growers first)', 'g10'), ('GROWTH 10 + promoters +0.5 pt as extra priority', 'g10_b5'),
       ('GROWTH 10 + promoters +1 pt as extra priority', 'g10_b10'), ('GROWTH 10, promoter buyers above growers', 'g10_bfirst'),
       ('Top 50 mid+small, promoter buyers first (no growth step)', 'ms_b5_50')]
rows = []; yearly = {}
for name, key in VAR:
    sim = make(20)
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], 10, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, y = sb.stats(nav); ta = np.array(out[a_][1] + out[b_][1], float)
        rows.append({'v': name, **st_, 'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2})
        if a_ == 0: yearly[name] = y
    sb.log(name, f'{time.time()-t0:.0f}s')
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'promoter_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'promoter_yearly.csv'))
mid_ = pd.Timestamp('2021-01-01')
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
CN = pd.DataFrame(CNT); CN.to_csv(os.path.join(sb.RES, 'promoter_counts.csv'), index=False)
L = [f'# Promoters buying as a priority in MID 10 / GROWTH 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}, after tax)', '',
     f'Promoter history for {len(PROM)} of {len(U)} mid+small list stocks; growth charts {len(GS)}. Run {(time.time()-t0)/60:.0f} min.',
     f'Month-ends: promoter +0.5 pt buyers in MID top 20 avg {CN.mid_top20_b5.mean():.1f}; in top 50 mid+small {CN.top50_b5.mean():.1f} (+1 pt {CN.top50_b10.mean():.1f}); '
     f'top-50 stocks with promoter data {CN.top50_known.mean():.1f}.', '',
     '"2018-20" column = start to end-2020. Same harness for every row, so compare rows with each other, not with the live paper numbers.', '',
     '| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades |', '|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} |" for r in S.itertuples()]
Y = pd.DataFrame(yearly)
L += ['', '## By year (offset 0)', '', '```\n' + Y.map(lambda x: p(x)).to_string() + '\n```']
open(os.path.join(sb.RES, 'promoter_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
