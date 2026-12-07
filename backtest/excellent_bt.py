"""Excellent business + strong trend (PARESH 6 Dec 2026, after RPEL / Raghav Productivity: "excellent business, this is what I'm
searching. We need to back test with such companies").
RPEL profile: ROCE ~30%, ROE ~24%, near-zero debt, profit CAGR 28% (3y) / 42% (5y), recent quarters profit +57/67%, RS 97, passes the
8-point trend template, near highs.

Data (point in time, nothing from the future):
  * Annual results from Screener company pages (consolidated, else standalone): ROCE (ROE for banks/NBFCs), debt/equity, 3y and 5y
    profit CAGR, 3y sales CAGR, profit > 0. A fiscal year counts only from year-end + 92 days, and goes stale after 18 months.
  * Latest-quarter growth: Screener chart TTM EPS and TTM sales vs a year earlier (dated at results, +7 days lag), as in growth_bt.py.
Execution = live MID 10 machinery (two half-portfolios day 1 + 11, 25% band, weekly SuperTrend(10,3) exit, two-step breadth gold,
keep 2x, 0.3%/side, after tax, delisted stocks in prices). Trading from 2018 (FROM env). Controls: MID 10, GROWTH 10, plain mid+small,
and "only stocks with data" (Screener lacks most delisted companies -> survivorship check)."""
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

# 1) symbols that ever made the mid+small (then the wider) uptrend list at a month-end -> fetch Screener page + charts
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=40)))
U = set(); UW = set()
for d in me:
    U |= set(core.momentum_scores(F, dates[d], c, PS).index); UW |= set(core.momentum_scores(F, dates[d], c, PW).index)
UW -= U
sb.log('symbols to fetch', len(U), 'wider extra', len(UW))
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
import urllib.parse
deadline = time.time() + 60 * float(os.environ.get('FETCH_MIN', '200'))
for grp in (sorted(U), sorted(UW)):
    todo = [s for s in grp if not ((os.path.exists(os.path.join(SD, s + '.html')) or os.path.exists(os.path.join(SD, s + '.html.none'))) and os.path.exists(os.path.join(GD, s + '.json')))]
    sb.log('to download', len(todo))
    with ThreadPoolExecutor(int(os.environ.get('THREADS', '2'))) as ex:
        for i, _ in enumerate(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo)):
            if i % 100 == 0: sb.log('fetched', i, f'{time.time()-t0:.0f}s')

# 2a) quarterly TTM growth (chart)
GS = {}
for s in U | UW:
    p = os.path.join(GD, s + '.json')
    if not os.path.exists(p): continue
    j = json.load(open(p)); g = {}
    for k in ('eps', 'sales'):
        v = j.get(k) or []
        if len(v) >= 2: g[k] = (np.array(pd.to_datetime([x[0] for x in v]).values.astype('datetime64[D]')), np.array([x[1] for x in v]))
    if g: GS[s] = g
LAG = np.timedelta64(7, 'D')
def yoy(s, k, t):
    g = GS.get(s, {}).get(k)
    if g is None: return np.nan
    dts, v = g; i = np.searchsorted(dts, np.datetime64(t, 'D') - LAG, side='right') - 1
    if i < 0 or (np.datetime64(t, 'D') - dts[i]) > np.timedelta64(200, 'D'): return np.nan
    j = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
    if j < 0 or (dts[i] - dts[j]) > np.timedelta64(420, 'D') or v[j] <= 0: return np.nan
    return v[i] / v[j] - 1

# 2b) annual records (point in time)
from bs4 import BeautifulSoup
def annual(html):
    s = BeautifulSoup(html, 'lxml')
    pl, bs, ra = (core._table(s, k) for k in ['profit-loss', 'balance-sheet', 'ratios'])
    if pl is None or pl.empty: return None
    cl = list(pl.columns)
    bank = core._row(pl, cl, 'Revenue').notna().any() and not core._row(pl, cl, 'Sales').notna().any()
    m = re.search(r'title="Broad Sector">([^<]*)<', html); fin = bool(bank or (m and m.group(1).strip() == 'Financial Services'))
    d = pd.DataFrame({'sales': core._row(pl, cl, 'Sales', 'Revenue'), 'np': core._row(pl, cl, 'Net Profit'), 'eqcap': core._row(bs, cl, 'Equity Capital'),
                      'res': core._row(bs, cl, 'Reserves'), 'borrow': core._row(bs, cl, 'Borrowings', 'Borrowing'), 'roce': core._row(ra, cl, 'ROCE')})
    d['avail'] = [(pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92)).to_datetime64() for k in cl]
    d = d.dropna(subset=['np']).sort_values('avail').reset_index(drop=True)
    eq = d['eqcap'] + d['res']; d['roe'] = 100 * d['np'] / ((eq + eq.shift(1).fillna(eq)) / 2)
    d['de'] = (d['borrow'].fillna(0) / eq).where(eq > 0, 9.9); d['fin'] = fin
    if fin: d['roce'] = d['roe']
    else: d['roce'] = d['roce'].fillna(d['roe'])
    return d
def cg(x, k):
    if len(x) <= k: return np.nan
    a, b = x.iloc[-1], x.iloc[-1 - k]
    return (a / b) ** (1 / k) - 1 if (a > 0 and b > 0) else np.nan
AN = {}   # sym -> (avail array, list of metric dicts)
for s in U | UW:
    p = os.path.join(SD, s + '.html')
    if not os.path.exists(p): continue
    try: d = annual(open(p, encoding='utf-8', errors='replace').read())
    except Exception as ex_: sb.log('parse failed', s, ex_); continue
    if d is None or len(d) < 2: continue
    recs = []
    for i in range(len(d)):
        h = d.iloc[: i + 1]
        recs.append({'roce': h['roce'].iloc[-1], 'roce3': h['roce'].iloc[-3:].mean(), 'de': np.nan if h['fin'].iloc[-1] else h['de'].iloc[-1], 'fin': bool(h['fin'].iloc[-1]),
                     'np3': cg(h['np'], 3), 'np5': cg(h['np'], 5), 'sl3': cg(h['sales'], 3), 'prof3': bool((h['np'].iloc[-3:] > 0).all())})
    AN[s] = (d['avail'].to_numpy().astype('datetime64[D]'), recs)
def ann(s, t):
    a = AN.get(s)
    if a is None: return None
    i = np.searchsorted(a[0], np.datetime64(t, 'D'), side='right') - 1
    if i < 0 or np.datetime64(t, 'D') - a[0][i] > np.timedelta64(548, 'D'): return None
    return a[1][i]
sb.log('annual data for', len(AN), 'of', len(U | UW), '| chart data for', len(GS))

def judge(s, t):
    """-> (strict, medium, quality_only, data_known). STRICT ~ RPEL: ROCE >= 25 (3y avg >= 20), D/E <= 0.3, profit 3y AND 5y CAGR >= 20%
    (5y when 5 years exist), latest TTM EPS +25% YoY, profit in each of 3 years. MEDIUM: ROCE >= 20, D/E <= 0.5, profit 3y CAGR >= 15%,
    TTM EPS +15%. QUALITY: ROCE >= 20, D/E <= 0.5, profit 3y CAGR >= 15% (no recent-quarter test)."""
    a = ann(s, t); eg = yoy(s, 'eps', t)
    if a is None: return False, False, False, False
    ok = lambda v, lo: pd.notna(v) and v >= lo
    de = lambda lim: a['fin'] or (pd.notna(a['de']) and a['de'] <= lim)
    np5 = a['np5'] if pd.notna(a['np5']) else a['np3']
    strict = ok(a['roce'], 25) and ok(a['roce3'], 20) and de(0.3) and ok(a['np3'], 0.20) and ok(np5, 0.20) and ok(eg, 0.25) and a['prof3']
    qual = ok(a['roce'], 20) and de(0.5) and ok(a['np3'], 0.15) and a['prof3']
    med = qual and ok(eg, 0.15)
    return strict, med, qual, True

# 8-point trend template (Minervini) + RS rating
dma150 = Cf.rolling(150, min_periods=135).mean(); d200 = F['dma200']; d200m = d200.shift(21); lo52 = Cf.rolling(252, min_periods=200).min()
RSS = 0.4 * (Cf / Cf.shift(63) - 1) + 0.2 * (Cf / Cf.shift(126) - 1) + 0.2 * (Cf / Cf.shift(189) - 1) + 0.2 * (Cf / Cf.shift(252) - 1)
def tt_ok(t):
    C_ = Cf.loc[t]; rs = RSS.loc[t].where(F['n'].loc[t] >= 250).rank(pct=True) * 100
    return ((C_ > dma150.loc[t]) & (C_ > d200.loc[t]) & (dma150.loc[t] > d200.loc[t]) & (d200.loc[t] > d200m.loc[t]) & (F['dma50'].loc[t] > dma150.loc[t])
            & (C_ > F['dma50'].loc[t]) & (C_ >= 1.3 * lo52.loc[t]) & (C_ >= 0.75 * F['hi52'].loc[t]) & (rs >= 70)), rs

# 3) rank lists
RKS = collections.defaultdict(dict); cover = []; CNT = []; ME_SET = set(me)
need = sorted(set(need) | set(me)); TODAY = []
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS); lw = core.momentum_scores(F, t, c, PW)
    J = {s: judge(s, t) for s in set(ls.index) | set(lw.index)}
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index})
    cover.append(np.mean([J[s][3] for s in ls.index]) if len(ls) else np.nan)
    G50 = (eg >= 0.5) & (sg >= 0.3)
    top = lambda idx: [ci[s] for s in idx[:60]]
    st = lambda s: J[s][0]; md = lambda s: J[s][1]; ql = lambda s: J[s][2]
    t50 = list(ls.index[:50])
    first = lambda lst, f: [s for s in lst if f(s)] + [s for s in lst if not f(s)]
    RKS['live'][d] = top(lm.index); RKS['ms'][d] = top(ls.index)
    RKS['g10'][d] = top(first(t50, lambda s: G50.get(s, False)))
    RKS['known'][d] = top([s for s in ls.index if J[s][3]])
    RKS['st_only'][d] = top([s for s in ls.index if st(s)])
    RKS['md_only'][d] = top([s for s in ls.index if md(s)])
    RKS['ql_only'][d] = top([s for s in ls.index if ql(s)])
    RKS['st_wide'][d] = top([s for s in lw.index if st(s)])
    RKS['md_wide'][d] = top([s for s in lw.index if md(s)])
    RKS['st_first50'][d] = top(first(t50, st))
    RKS['md_first50'][d] = top(first(t50, md))
    RKS['ql_first50'][d] = top(first(t50, ql))
    RKS['st_g_first50'][d] = top([s for s in t50 if st(s)] + [s for s in t50 if not st(s) and G50.get(s, False)] + [s for s in t50 if not st(s) and not G50.get(s, False)])
    tt, rs = tt_ok(t)
    RKS['md_tt_rs'][d] = top(rs[[s for s in lw.index if md(s) and tt.get(s, False)]].sort_values(ascending=False).index)
    RKS['st_tt_rs'][d] = top(rs[[s for s in lw.index if st(s) and tt.get(s, False)]].sort_values(ascending=False).index)
    if d in ME_SET:
        t100 = list(ls.index[:100])
        CNT.append({'date': t, 'top50': len(t50), 'strict50': sum(st(s) for s in t50), 'medium50': sum(md(s) for s in t50), 'strict_wide': sum(st(s) for s in lw.index),
                    'medium_wide': sum(md(s) for s in lw.index), 'known50': sum(J[s][3] for s in t50),
                    'exc': [ci[s] for s in t100 if md(s)], 'rest': [ci[s] for s in t100 if J[s][3] and not md(s)]})
    if d == len(dates) - 1 or n_ == len(need) - 1:
        TODAY = [(s, 'strict' if st(s) else 'medium', round(float(rs.get(s, np.nan)), 0), bool(tt.get(s, False))) for s in lw.index if md(s)]
    if n_ % 100 == 0: sb.log('ranked', t.date(), 'annual data on', f'{cover[-1]:.0%}', 'strict', int(sum(st(s) for s in ls.index)), 'medium', int(sum(md(s) for s in ls.index)), f'{time.time()-t0:.0f}s')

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
VAR = [
    ('MID 10 live (mid caps)', 'live', 10),
    ('GROWTH 10 live (top 50 mid+small, growers EPS+50/sales+30 first)', 'g10', 10),
    ('Mid+small top 10, all stocks (control)', 'ms', 10),
    ('Mid+small top 10, ONLY stocks with Screener data (survivorship control)', 'known', 10),
    ('EXCELLENT strict (RPEL-like) only, mid+small uptrend, best momentum first', 'st_only', 10),
    ('EXCELLENT medium only, mid+small uptrend', 'md_only', 10),
    ('Quality only (ROCE 20, D/E 0.5, profit +15%/yr; no quarter test), mid+small uptrend', 'ql_only', 10),
    ('EXCELLENT strict only, wider universe (rank 101-750, Rs 3 Cr/day)', 'st_wide', 10),
    ('EXCELLENT medium only, wider universe', 'md_wide', 10),
    ('Top 50 mid+small, EXCELLENT strict first, rest fills', 'st_first50', 10),
    ('Top 50 mid+small, EXCELLENT medium first, rest fills', 'md_first50', 10),
    ('Top 50 mid+small, quality first, rest fills', 'ql_first50', 10),
    ('Top 50: EXCELLENT strict first, then GROWTH growers, then rest', 'st_g_first50', 10),
    ('EXCELLENT strict + 8-point trend template, highest RS first (wider)', 'st_tt_rs', 10),
    ('EXCELLENT medium + 8-point trend template, highest RS first (wider)', 'md_tt_rs', 10),
    ('EXCELLENT medium only, mid+small, top 20', 'md_only', 20),
    ('Top 50 mid+small, EXCELLENT medium first, top 20', 'md_first50', 20),
]
rows = []; yearly = {}; held = {}
for name, key, n in VAR:
    sim = make(2 * n)
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], n, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, y = sb.stats(nav); ta = np.array(out[a_][1] + out[b_][1], float)
        rows.append({'v': name, **st_, 'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2})
        if a_ == 0: yearly[name] = y
    ln = [len(v) for dd, v in RKS[key].items() if dd in SIG[0]]; held[name] = np.mean([min(n, x) for x in ln]) if ln else 0
    sb.log(name, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'excellent_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'excellent_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Excellent business + strong trend vs MID 10 and GROWTH 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}; live execution, after tax)', '',
     f"NIFTY 500: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Annual Screener data for {len(AN)} of {len(U | UW)} stocks, quarterly chart data for {len(GS)}. "
     f"On a typical day {np.nanmean(cover):.0%} of the mid+small uptrend list had annual data. Run took {time.time()-t0:.0f}s.", '',
     '| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | avg stocks available at signal |',
     '|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {held[r.v]:.1f} |" for r in S.itertuples()]
CN = pd.DataFrame([{k: v for k, v in x.items() if k not in ('exc', 'rest')} for x in CNT]); CN.to_csv(os.path.join(sb.RES, 'excellent_counts.csv'), index=False)
L += ['', '## How many excellent businesses are in the uptrend lists (month-ends)', '',
      f"Top 50 mid+small: strict avg {CN.strict50.mean():.1f} (max {CN.strict50.max()}), medium avg {CN.medium50.mean():.1f}; whole wider uptrend list: strict avg {CN.strict_wide.mean():.1f}, medium avg {CN.medium_wide.mean():.1f}. "
      f"Top 50 with annual data: avg {CN.known50.mean():.1f}. Latest ({CN.date.iloc[-1].date()}): strict {CN.strict50.iloc[-1]} / medium {CN.medium50.iloc[-1]} in top 50.", '']
def fwd(lst, d, h):
    out = []
    for j in lst:
        seg = Cf.iloc[d:d + h + 1, j].to_numpy()
        if len(seg) < 2 or not np.isfinite(seg[0]): continue
        seg = seg[np.isfinite(seg)]; out.append((seg[-1] / seg[0] - 1, seg.min() / seg[0] - 1))
    return out
UF = []
for x in CNT:
    d = dates.get_loc(x['date'])
    for grp in ('exc', 'rest'):
        if d + 126 >= len(dates): continue
        for r, lo in fwd(x[grp], d, 126): UF.append({'grp': grp, 'ret': r, 'low': lo})
UF = pd.DataFrame(UF)
L += ['## Each stock, 6 months after a month-end in the top 100 mid+small (before costs)', '', '| Group | stock-months | avg | median | % rose | % fell 20%+ from buy |', '|---|---|---|---|---|---|']
for g_, z_ in UF.groupby('grp'):
    L.append(f"| {'Excellent (medium bar)' if g_ == 'exc' else 'Others with data'} | {len(z_)} | {p(z_.ret.mean())}% | {p(z_.ret.median())}% | {p((z_.ret > 0).mean())}% | {p((z_.low <= -0.2).mean())}% |")
L += ['', f'## Today: excellent businesses in the wider uptrend list ({len(TODAY)})', '', '| Stock | bar | RS | trend template |', '|---|---|---|---|']
L += [f'| {s} | {b} | {r:.0f} | {"yes" if tt else "no"} |' for s, b, r, tt in TODAY[:60]]
for s in ('RPEL',):
    a = ann(s, dates[-1]); L.append(f"\nRPEL in price data: {s in ci}; in wider list today: {s in [x[0] for x in TODAY]}; latest annual: {a}; TTM EPS YoY: {yoy(s, 'eps', dates[-1])}")
open(os.path.join(sb.RES, 'excellent_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
