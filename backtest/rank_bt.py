"""Learning-to-rank (LambdaMART) test on MID 10 and GROWTH 10; rules fixed beforehand in lab/RANKING_TEST.md. Copy of ml_bt.py (19 Dec 2026)
with the return-predicting model replaced by a ranking model. Research only."""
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
UW = set()   # only the mid+small list is needed here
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

TVf = TV.reindex_like(A).fillna(0.0); ret1 = Cf / Cf.shift(1) - 1
upv = TVf.where(ret1 > 0, 0.0).rolling(50, min_periods=40).sum(); dnv = TVf.where(ret1 < 0, 0.0).rolling(50, min_periods=40).sum()
FE = {'r1m': (Cf / Cf.shift(21) - 1), 'r3m': (Cf / Cf.shift(63) - 1), 'r6m': F['r6m'], 'r12m': F['r12m'], 'vol': F['vol'],
      'd50': Cf / F['dma50'], 'd200': Cf / F['dma200'], 'hi': Cf / F['hi52'], 'adv': np.log1p(F['adv']), 'ud': upv / dnv.replace(0, np.nan)}
FE = {k: v.to_numpy() for k, v in FE.items()}
BRn = F['br200'].to_numpy(); NTn = (F['nifty'] / F['nifty_dma200']).to_numpy(); Cn = Cf.to_numpy()
COLS = list(FE) + ['score', 'eps', 'sales', 'br', 'nt']
def feats(d, s_):
    js = [ci[s] for s in s_.index]; X = np.column_stack([FE[k][d, js] for k in FE] + [s_.to_numpy()])
    t = dates[d]; fu = []
    for k in ('eps', 'sales'):
        v = np.array([yoy(s, k, t) for s in s_.index], float); v = np.clip(v, -2, 5)
        v[~np.isfinite(v)] = np.nanmedian(v) if np.isfinite(v).any() else 0.0      # median fill: no "has data" signal
        fu.append(v)
    X = np.column_stack([X] + fu + [np.full(len(js), BRn[d]), np.full(len(js), NTn[d])]).astype(float); X[np.isinf(X)] = np.nan
    return X, js

# training samples: first trading day of every month, mid+small uptrend list, target = rank of next-63-day return
import lightgbm as lgb
PAR = dict(learning_rate=.03, num_leaves=15, min_child_samples=200, subsample=.7, subsample_freq=1, colsample_bytree=.7, reg_lambda=1., n_estimators=300, verbose=-1)
Cfull = A.ffill().to_numpy()
def xr(X): return pd.DataFrame(X).rank(pct=True).to_numpy()      # rank within that day's list
ms = sorted(set(int(v) for k in sb.OFFSETS for v in mk.groupby([dates.year, dates.month]).nth(k).values if v >= 260))
TX, TY, TD = [], [], []
for d in ms:
    if d + 64 >= nD: continue
    s_ = core.momentum_scores(F, dates[d], c, PS)
    if len(s_) < 20: continue
    X, js = feats(d, s_); X = xr(X[:, :-2]); y = Cfull[d + 64, js] / Cfull[d + 1, js] - 1; ok = np.isfinite(y)
    TX.append(X[ok]); TY.append(pd.Series(y[ok]).rank(pct=True).to_numpy()); TD.append(np.full(ok.sum(), d + 64))
TX, TY, TD = np.vstack(TX), np.concatenate(TY), np.concatenate(TD)
sb.log('training rows', len(TY), f'{time.time()-t0:.0f}s')
MOD = {}
def model_for(d):
    y = dates[d].year
    if y not in MOD:
        cut = int(np.searchsorted(dates.values, np.datetime64(f'{y}-01-01')))
        m = TD < cut
        g = np.unique(TD[m], return_counts=True)[1]; lab = np.minimum((TY[m] * 5 - 1e-9).astype(int), 4)     # TD is sorted, one value per day
        assert TD[m].max() < cut and (np.diff(TD) >= 0).all()
        MOD[y] = [lgb.LGBMRanker(objective='lambdarank', lambdarank_truncation_level=20, random_state=k, **PAR).fit(TX[m], lab, group=g) for k in range(5)]
        sb.log('model', y, 'rows', int(m.sum()))
    return MOD[y]

RKS = collections.defaultdict(dict); ov = []
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS)
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}, dtype=float); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index}, dtype=float)
    G50 = (eg >= 0.5) & (sg >= 0.3)
    t50 = list(ls.index[:50]); g10 = [s for s in t50 if G50.get(s, False)] + [s for s in t50 if not G50.get(s, False)]
    top = lambda idx: [ci[s] for s in idx[:60]]
    RKS['mid'][d] = top(list(lm.index)); RKS['g10'][d] = top(g10)
    if len(ls):
        X, _ = feats(d, ls); pr = pd.Series(np.mean([pd.Series(b_.predict(xr(X[:, :-2]))).rank(pct=True).to_numpy() for b_ in model_for(d)], 0), index=ls.index).sort_values(ascending=False)
        RKS['ml_mid'][d] = top([s for s in pr.index if s in lm.index])
        RKS['ml_g10'][d] = top([s for s in pr.index if s in set(t50)])
        RKS['ml_ms'][d] = top(list(pr.index))
        if d in SIG[0]: ov.append(len(set(pr.index[:10]) & set(g10[:10])))
    else:
        for k in ('ml_mid', 'ml_g10', 'ml_ms'): RKS[k][d] = []
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * 1.25 and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * 1.25 + 1:')]:
    assert a in src, a; src = src.replace(a, b)
ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=20); exec(src, ns); sim = ns['simulate']
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
VAR = [('MID 10 live', 'mid'), ('MID 10 model-ranked', 'ml_mid'), ('GROWTH 10 live', 'g10'), ('GROWTH 10 model-ranked (top 50)', 'ml_g10'),
       ('Model top 10 of whole mid+small uptrend list', 'ml_ms')]
rows = []
for name, key in VAR:
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], 10, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, y = sb.stats(nav); rows.append({'v': name, **st_})
    sb.log(name, f'{time.time()-t0:.0f}s')
R = pd.DataFrame(rows)
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), dd=('maxdd', 'mean'), wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Ranking model vs live MID 10 / GROWTH 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}, after costs and tax)', '',
     f'Training rows {len(TY)}; Model top 10 shared {np.mean(ov):.1f} of 10 with GROWTH 10 on average. Run {time.time()-t0:.0f}s.', '',
     '| Variant | %/yr | 2018-20 | 2021-now | worst fall | worst year |', '|---|---|---|---|---|---|']
L += [f'| {r.v} | {p(r.cagr)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} | {p(r.wy)} |' for r in S.itertuples()]
open(os.path.join(sb.RES, 'rank_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
