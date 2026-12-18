"""PARESH 11:10 PM: "lets do it for top 50 mid+small. and search for strong business stocks and run it." -> t50 variants.
Fast-growth + uptrend test (PARESH 5 Dec 2026, after MACPOWER: "search such stocks which has strong business and are
bullish and backtest. Can they beat our mid 10"). Same harness as improve_bt.py / rs_bt.py: live MID 10 execution (two
half-portfolios day 1 + 11, 25% band, weekly SuperTrend(10,3) exit, two-step breadth gold, after tax, delisted in prices).
Growth = Screener chart data (TTM EPS and TTM sales, points dated when results were published, 7-day extra lag):
  EPS growth = TTM EPS now vs ~1 year earlier (needs positive base), sales growth the same.
Trading from 2018 (chart history starts ~2017, one year needed for YoY). Promoter filter left out for all.
Caveat: companies Screener no longer lists (delisted/merged) have no growth data, so growth variants skip them."""
import os, sys, time, inspect, json, re, threading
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

# 1) which stocks ever made the mid+small uptrend list (month-ends) -> fetch their growth history
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=40)))
U = set()
for d in me: U |= set(core.momentum_scores(F, dates[d], c, PS).index)
sb.log('symbols to fetch', len(U))
GD = os.path.join(sb.DATA, 'screener_g'); os.makedirs(GD, exist_ok=True)
GAP = float(os.environ.get('SCREENER_GAP', '2')); lock = threading.Lock()
def get(url):
    time.sleep(GAP)
    try: return core.http_get(url, tries=3, backoff=20)
    except Exception: return None
def fetch(sym):
    p = os.path.join(GD, sym + '.json')
    if os.path.exists(p): return
    out = {}
    q = urllib.parse.quote(sym, safe='')
    for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
        raw = get(url)
        if not raw: continue
        m = re.search(rb'data-company-id="(\d+)"', raw)
        if not m: continue
        cid = m.group(1).decode()
        for key, qq in [('eps', 'Price+to+Earning-Median+PE-EPS'), ('sales', 'Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales')]:
            r = get(f'https://www.screener.in/api/company/{cid}/chart/?q={qq}&days=4000&consolidated={cons}')
            try: j = json.loads(r) if r else {}
            except Exception: j = {}
            for ds in j.get('datasets', []):
                out.setdefault('_m', []).append(str(ds.get('metric')))
                if ds.get('metric') in ('EPS', 'Sales') or (key == 'sales' and str(ds.get('metric')) not in ('Market Cap to Sales',) and 'Median' not in str(ds.get('label', '')) and 'sales' not in out):
                    out[key] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
        if out.get('eps') or out.get('sales'): break
    json.dump(out, open(p, 'w'))
import urllib.parse
todo = sorted(s for s in U if not os.path.exists(os.path.join(GD, s + '.json')))
sb.log('to download', len(todo))
deadline = time.time() + 60 * float(os.environ.get('FETCH_MIN', '150'))
with ThreadPoolExecutor(int(os.environ.get('THREADS', '2'))) as ex:
    for i, _ in enumerate(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo)):
        if i % 100 == 0: sb.log('fetched', i, f'{time.time()-t0:.0f}s')
GS = {}
for s in U:
    p = os.path.join(GD, s + '.json')
    if not os.path.exists(p): continue
    j = json.load(open(p)); g = {}
    for k in ('eps', 'sales'):
        v = j.get(k) or []
        if len(v) >= 2:
            g[k] = (np.array(pd.to_datetime([x[0] for x in v]).values.astype('datetime64[D]')), np.array([x[1] for x in v]))
    if g: GS[s] = g
SALES_OK = np.mean(['sales' in g for g in GS.values()]) > 0.5 if GS else False
sb.log('growth data for', len(GS), 'of', len(U), 'sales usable', SALES_OK)
import collections; sb.log('metrics seen', collections.Counter(m for s in list(U)[:50] if os.path.exists(os.path.join(GD, s + '.json')) for m in json.load(open(os.path.join(GD, s + '.json'))).get('_m', [])))
probe = next(iter(GS.values()), None)
if probe: sb.log('probe', {k: (str(v[0][0]), str(v[0][-1]), len(v[0])) for k, v in probe.items()})
LAG = np.timedelta64(7, 'D')
def yoy(s, k, t):
    g = GS.get(s, {}).get(k)
    if g is None: return np.nan
    dts, v = g; i = np.searchsorted(dts, np.datetime64(t, 'D') - LAG, side='right') - 1
    if i < 0 or (np.datetime64(t, 'D') - dts[i]) > np.timedelta64(200, 'D'): return np.nan
    j = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
    if j < 0 or (dts[i] - dts[j]) > np.timedelta64(420, 'D') or v[j] <= 0: return np.nan
    return v[i] / v[j] - 1

# 2) rank lists per signal / week-end day
RSS = 0.4 * (Cf / Cf.shift(63) - 1) + 0.2 * (Cf / Cf.shift(126) - 1) + 0.2 * (Cf / Cf.shift(189) - 1) + 0.2 * (Cf / Cf.shift(252) - 1)
KEYS = ['t100_g', 't100_g20', 't50_g', 't50_gfirst', 't50_g20', 'live', 'live_g', 'ms', 'ms_g', 'ms_epsrank', 'ms_blend', 'ms_fast_rs']
ROBUST = bool(os.environ.get('ROBUST')); PROTECT = bool(os.environ.get('PROTECT')); BIAS = bool(os.environ.get('BIAS')) or PROTECT; THR = [(0.2, 0.1), (0.3, 0.2), (0.5, 0.3)]; TOPS = [30, 40, 50, 60, 75]
RKS = {k: {} for k in KEYS}; cover = []; CNT = []; ME_SET = set(me)
need = sorted(set(need) | set(me))
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS)
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index})
    cover.append(eg.notna().mean() if len(eg) else np.nan)
    if not SALES_OK: sg = pd.Series(1.0, index=eg.index)
    grow = (eg >= 0.30) & (sg >= 0.20); fast = (eg >= 0.40) & (sg >= 0.25)
    top = lambda idx: [ci[s] for s in idx[:60]]
    RKS['live'][d] = top(lm.index); RKS['ms'][d] = top(ls.index)
    RKS['live_g'][d] = top([s for s in lm.index if grow.get(s, False)])
    RKS['ms_g'][d] = top([s for s in ls.index if grow.get(s, False)])
    RKS['ms_epsrank'][d] = top(eg[grow.reindex(eg.index).fillna(False)].sort_values(ascending=False).index)
    bl = (ls.rank(pct=True) + eg.rank(pct=True)).dropna()
    RKS['ms_blend'][d] = top(bl[grow.reindex(bl.index).fillna(False)].sort_values(ascending=False).index)
    t50 = list(ls.index[:50]); g50 = [s for s in t50 if grow.get(s, False)]
    t100 = list(ls.index[:100]); g100 = [s for s in t100 if grow.get(s, False)]
    RKS['t100_g'][d] = top(g100); RKS['t100_g20'][d] = top(eg.reindex(g100).sort_values(ascending=False).index)
    if d in ME_SET: CNT.append({'date': t, 'list': len(ls), 'top50': len(t50), 'growers50': len(g50), 'top100': len(t100), 'growers100': len(g100),
                               'grow': [ci[s] for s in g100], 'rest': [ci[s] for s in t100 if s not in g100 and s in eg.index and pd.notna(eg[s])]})
    RKS['t50_g'][d] = top(g50)                                                       # top-50 mid+small momentum, only strong growers, momentum order
    RKS['t50_gfirst'][d] = top(g50 + [s for s in t50 if s not in g50])                # growers first, then the rest of the top 50 (always 10 held)
    RKS['t50_g20'][d] = top(eg.reindex(g50).sort_values(ascending=False).index)       # strong growers in the top 50, fastest EPS growth first
    rs = RSS.loc[t][[s for s in ls.index if fast.get(s, False)]].dropna()
    RKS['ms_fast_rs'][d] = top(rs.sort_values(ascending=False).index)
    if BIAS:   # survivorship check: same rules but only stocks that HAVE growth data (no-data stocks are often later delisted)
        known = [x for x in ls.index if pd.notna(eg.get(x, np.nan))]
        RKS.setdefault('k_ctrl', {})[d] = top(known)
        for (ea, sa) in [(0.3, 0.2), (0.5, 0.3)]:
            gg = (eg >= ea) & (sg >= sa)
            for n in (50, 60):
                tn = known[:n]; gn = [x for x in tn if gg.get(x, False)]
                RKS.setdefault(f'k{n}_{ea}_{sa}', {})[d] = top(gn + [x for x in tn if x not in gn])
                tn = list(ls.index[:n]); gn = [x for x in tn if gg.get(x, False)]
                RKS.setdefault(f'ms{n}_{ea}_{sa}', {})[d] = top(gn + [x for x in tn if x not in gn])
    if ROBUST:
        for (ea, sa) in THR:
            gg = (eg >= ea) & (sg >= sa)
            for n in TOPS:
                tn = list(ls.index[:n]); gn = [s for s in tn if gg.get(s, False)]
                RKS.setdefault(f'ms{n}_{ea}_{sa}', {})[d] = top(gn + [s for s in tn if s not in gn])
            tl = list(lm.index[:30]); gl = [s for s in tl if gg.get(s, False)]
            RKS.setdefault(f'mid30_{ea}_{sa}', {})[d] = top(gl + [s for s in tl if s not in gl])
    if n_ % 100 == 0: sb.log('ranked', t.date(), 'growth data on', f'{cover[-1]:.0%}', 'growers', int(grow.sum()), f'{time.time()-t0:.0f}s')

src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if (STON and STDOWN[d, j]) or EX[d, j] or (TRAIL and cl <= lvl):"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * (1 + BAND) and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * (1 + BAND) + 1:')]:
    assert a in src, a; src = src.replace(a, b)
def make(keep=20, band=0.25, cost=0.003, ex=None, trail=False, ston=True):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, EX=(ex if ex is not None else NOEX), TRAIL=trail, STON=ston, KEEP=keep, BAND=band, COST=cost); exec(src, ns)
    return ns['simulate']

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
VAR = {
    'MID 10 live (mid caps, live score)': 'live',
    'Top 100 mid+small momentum -> strong growers only, best momentum first': 't100_g',
    'Top 100 mid+small -> strong growers, fastest EPS growth first': 't100_g20',
    'Top 50 mid+small momentum -> strong growers only, best momentum first': 't50_g',
    'Top 50 mid+small -> strong growers first, rest of top 50 fills empty slots': 't50_gfirst',
    'Top 50 mid+small -> strong growers, fastest EPS growth first': 't50_g20',
    'MID 10 + only fast growers (EPS +30%, sales +20%)': 'live_g',
    'Mid+small live score (no growth rule; control)': 'ms',
    'Mid+small live score, only fast growers': 'ms_g',
    'Mid+small uptrend, fastest EPS growth first': 'ms_epsrank',
    'Mid+small uptrend, 50/50 momentum + EPS growth': 'ms_blend',
    'Macpower-style: EPS +40%, sales +25%, uptrend, strongest RS': 'ms_fast_rs',
}
if ROBUST:
    VAR = {'MID 10 live (mid caps, live score)': 'live', 'Mid+small live score top 10 (control)': 'ms'}
    for (ea, sa) in THR:
        for n in TOPS: VAR[f'Top {n} mid+small, growers first (EPS +{ea:.0%}, sales +{sa:.0%})'] = f'ms{n}_{ea}_{sa}'
        VAR[f'MID 10 top 30, growers first (EPS +{ea:.0%}, sales +{sa:.0%})'] = f'mid30_{ea}_{sa}'
if BIAS and not PROTECT:
    VAR = {'MID 10 live': 'live', 'Mid+small top 10 (all stocks)': 'ms', 'Mid+small top 10, ONLY stocks with growth data (control)': 'k_ctrl'}
    for (ea, sa) in [(0.3, 0.2), (0.5, 0.3)]:
        for n in (50, 60):
            VAR[f'Top {n}, growers first (EPS +{ea:.0%}, sales +{sa:.0%}), all stocks'] = f'ms{n}_{ea}_{sa}'
            VAR[f'Top {n}, growers first (EPS +{ea:.0%}, sales +{sa:.0%}), ONLY stocks with growth data'] = f'k{n}_{ea}_{sa}'
NOEX = np.zeros(A.shape, bool); EXS = {'none': NOEX}
if PROTECT:   # exits aimed at failing growers (checked daily, sell at the next close; cash/gold waits for the next rebalance)
    Cn = Cf.to_numpy(); ret1 = np.r_[np.full((1, nS), np.nan), Cn[1:] / Cn[:-1] - 1]
    dv = dates.values.astype('datetime64[D]')
    fade20 = np.zeros(A.shape, bool); fade0 = np.zeros(A.shape, bool); gap7 = np.zeros(A.shape, bool); gap5 = np.zeros(A.shape, bool); miss = np.zeros(A.shape, bool)
    for sym, g in GS.items():
        if 'eps' not in g or sym not in ci: continue
        j = ci[sym]; dts, v = g['eps']; prevg = None
        for i in range(len(dts)):
            k = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
            gi = v[i] / v[k] - 1 if k >= 0 and (dts[i] - dts[k]) <= np.timedelta64(420, 'D') and v[k] > 0 else None
            dl = int(np.searchsorted(dv, dts[i] + np.timedelta64(7, 'D')))      # known 7 days after the point date
            dr = int(np.searchsorted(dv, dts[i]))                                # result day
            if dl < nD:
                if gi is not None and gi < 0.2 and (prevg is None or prevg >= 0.2): fade20[dl, j] = True
                if gi is not None and gi < 0 and (prevg is None or prevg >= 0): fade0[dl, j] = True
                if i > 0 and v[i] < v[i - 1]: miss[dl, j] = True                  # TTM EPS fell vs the previous quarter
            first_reaction = dr + int(dr < nD and dv[dr] == dts[i])  # treat a matching results date as after-close
            for q in range(first_reaction, min(first_reaction + 3, nD)):
                if ret1[q, j] <= -0.07: gap7[q, j] = True
                if ret1[q, j] <= -0.05: gap5[q, j] = True
            if gi is not None: prevg = gi
    raw_exits = {'none': NOEX, 'fade20': fade20, 'fade0': fade0, 'miss': miss, 'gap7': gap7, 'gap5': gap5, 'fade20+gap7': fade20 | gap7, 'miss+gap7': miss | gap7}
    # A close-based trigger cannot fill at that same close. Delay the sell signal one trading session.
    EXS = {}
    for name, signal in raw_exits.items():
        delayed = np.zeros_like(signal)
        delayed[1:] = signal[:-1]
        EXS[name] = delayed
    sb.log('exit events', {k: int(x.sum()) for k, x in EXS.items()})
    LAB = {'none': 'no extra exit', 'fade20': 'sell when EPS growth drops below +20%', 'fade0': 'sell when EPS growth turns negative', 'miss': 'sell when TTM EPS falls vs last quarter',
           'gap7': 'sell on a 7%+ fall within 3 days of results', 'gap5': 'sell on a 5%+ fall within 3 days of results', 'fade20+gap7': 'EPS growth < +20% OR 7% results fall', 'miss+gap7': 'EPS falls OR 7% results fall'}
    VAR = {}
    for key, nm in [('live', 'MID 10 live'), ('ms50_0.5_0.3', 'GROWTH 10 (top 50, EPS +50%, sales +30%)'), ('ms50_0.3_0.2', 'Growth top 50 (EPS +30%, sales +20%)')]:
        for ex in (['none', 'gap7', 'miss+gap7'] if key == 'live' else EXS):
            VAR[f'{nm} · {LAB[ex]}'] = (key, ex)
        for tr in ([0.15] if key == 'live' else [0.10, 0.12, 0.15, 0.20]):
            VAR[f'{nm} · SuperTrend + {tr:.0%} trailing stop'] = (key, 'none', tr, True)
        if key != 'live':
            for tr in (0.15, 0.20): VAR[f'{nm} · {tr:.0%} trailing stop INSTEAD of SuperTrend'] = (key, 'none', tr, False)
rows = []; yearly = {}; held = {}
for name, key in VAR.items():
    key, exk, trl, ston = (tuple(key) + (None, True))[:4] if isinstance(key, tuple) else (key, 'none', None, True)
    sim = make(keep=20, ex=EXS[exk], trail=bool(trl), ston=ston)
    run = lambda k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], 10, ('trail', trl or .20), False, True, cash_rate=0.06)
    out = {k: run(k) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st, y = sb.stats(nav); tr = out[a_][1] + out[b_][1]
        ta = np.array(tr, float)
        rows.append({'v': name, 'offset': f'{a_}+{b_}', **st, 'win': np.mean(ta > 0), 'avg_loss': ta[ta < 0].mean() if (ta < 0).any() else np.nan, 'worst_trade': ta.min() if len(ta) else np.nan, 'trades': len(tr) / 2,
                     'exits': (out[a_][2] + out[b_][2]) / 2, 'tax': (out[a_][3] + out[b_][3]) / 2})
        if a_ == 0: yearly[name] = y
    ln = [len(v) for d, v in RKS[key].items() if d in SIG[0]]; held[name] = np.mean([min(10, x) for x in ln]) if ln else 0
    sb.log(name, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'growth_runs' + ('_protect' if PROTECT else '_bias' if BIAS else '_robust' if ROBUST else '') + '.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'growth_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), al=('avg_loss', 'mean'), wt=('worst_trade', 'min'), trades=('trades', 'mean'),
        exits=('exits', 'mean'), tax=('tax', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Fast growers + uptrend vs live MID 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}; two half-portfolios, 25% band, SuperTrend exit, two-step gold; after tax)',
     'Exit timing audit: results price window starts on the first session after the report date; new fundamental/results exits execute at the next close. Existing SuperTrend/trailing fills retain the simulator convention.', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Growth data for {len(GS)} of {len(U)} stocks; on a typical day {np.nanmean(cover):.0%} of the mid+small uptrend list had growth data. Sales growth used: {SALES_OK}. Run took {time.time()-t0:.0f}s.", '',
     '| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | avg losing trade | worst single trade | trades | avg stocks held at signal | exits |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {p(r.al)} | {p(r.wt)} | {r.trades:.0f} | {held[r.v]:.1f} | {r.exits:.0f} |" for r in S.itertuples()]
# ups and falls: each month-end, top 100 mid+small, strong growers vs the rest; next 3 / 6 months (close to close, before costs)
def fwd(lst, d, h):
    out = []
    for j in lst:
        seg = Cf.iloc[d:d + h + 1, j].to_numpy()
        if len(seg) < 2 or not np.isfinite(seg[0]): continue
        seg = seg[np.isfinite(seg)]; r = seg[-1] / seg[0] - 1; dd = (seg / np.maximum.accumulate(seg) - 1).min()
        out.append((r, dd, seg.min() / seg[0] - 1))
    return np.array(out) if out else np.empty((0, 3))
UF = []
for x in CNT:
    d = dates.get_loc(x['date'])
    for grp in ('grow', 'rest'):
        for h, hn in [(63, '3m'), (126, '6m')]:
            if d + h >= len(dates): continue
            a = fwd(x[grp], d, h)
            for r, dd, lo in a: UF.append({'grp': grp, 'h': hn, 'ret': r, 'dd': dd, 'low': lo})
UF = pd.DataFrame(UF); CN = pd.DataFrame([{k: v for k, v in x.items() if k not in ('grow', 'rest')} for x in CNT])
CN.to_csv(os.path.join(sb.RES, 'growth_counts.csv'), index=False)
L += ['', '## How many of the top momentum stocks have a strong business (EPS +30%, sales +20% over a year), month-ends', '',
      f"Top 50 mid+small: on average {CN.growers50.mean():.1f} strong growers (min {CN.growers50.min()}, max {CN.growers50.max()}). "
      f"Top 100: on average {CN.growers100.mean():.1f} (min {CN.growers100.min()}, max {CN.growers100.max()}). Latest ({CN.date.iloc[-1].date()}): {CN.growers50.iloc[-1]} in top 50, {CN.growers100.iloc[-1]} in top 100.", '',
      '## Ups and falls after the month-end pick (top 100 mid+small, each stock, before costs)', '',
      '| Group | horizon | stock-months | avg return | median return | % that rose | avg biggest fall from peak | avg lowest point vs buy | % fell 20%+ from buy |', '|---|---|---|---|---|---|---|---|---|']
for (g_, h_), z_ in UF.groupby(['grp', 'h']):
    L.append(f"| {'Strong growers' if g_ == 'grow' else 'Others (growth data known)'} | {h_} | {len(z_)} | {p(z_.ret.mean())}% | {p(z_.ret.median())}% | {p((z_.ret > 0).mean())}% | {p(z_.dd.mean())}% | {p(z_.low.mean())}% | {p((z_.low <= -0.2).mean())}% |")
open(os.path.join(sb.RES, 'growth_summary' + ('_protect' if PROTECT else '_bias' if BIAS else '_robust' if ROBUST else '') + '.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
