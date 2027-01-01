"""Part B of lab/COMBINED_TEST.md (rules fixed there first): methods voting together vs GROWTH 10. Setup and ranking model copied unchanged from rank_bt.py (1 Jan 2027). Research only."""
import os, sys, time, inspect, json, re, collections
from concurrent.futures import ThreadPoolExecutor

import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, 'lab'))
import core, stop_bt as sb, regime_bt as rb, r17_common as rc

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
nif = I['NIFTY50'].ffill().to_numpy(); f5 = np.r_[np.full(5, np.nan), nif[5:] / nif[:-5] - 1]; last_ = -999      # live crash rule
for d in range(nD):
    if np.isfinite(f5[d]) and f5[d] <= -.07: last_ = d
    if d - last_ <= 20: e[d] = 0.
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
GROW = np.where(e < 1, gret, 1.06 ** (days / 365.25))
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


# latest annual operating cash flow negative (used from year-end + 92 days): GROWTH 10 does not buy, as live
from bs4 import BeautifulSoup
dv = dates.values.astype('datetime64[D]'); CFNEG = np.zeros((nD, nS), bool)
for f in os.listdir(SD):
    if not f.endswith('.html') or f[:-5] not in ci: continue
    try:
        cf = core._table(BeautifulSoup(open(os.path.join(SD, f), encoding='utf-8', errors='replace').read(), 'lxml'), 'cash-flow')
        if cf is None: continue
        cl = list(cf.columns); v = core._row(cf, cl, 'Cash from Operating')
        av = np.array([np.datetime64((pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92)).date()) for k in cl])
        ok = v.notna().to_numpy(); av, vv = av[ok], v.to_numpy()[ok]; o = np.argsort(av); av, vv = av[o], vv[o]
        k = np.searchsorted(av, dv, side='right') - 1; CFNEG[:, ci[f[:-5]]] = np.where(k >= 0, vv[np.maximum(k, 0)] < 0, False)
    except Exception as x: print('cf', f, repr(x)[:80])
sb.log('growth data', len(GS), 'of', len(U), '; negative cash flow ever', int(CFNEG.any(axis=0).sum()), f'{time.time()-t0:.0f}s')
VW = (Cf / ((Cf * TVf).rolling(252, min_periods=200).sum() / TVf.rolling(252, min_periods=200).sum())).to_numpy()
rng = np.random.default_rng(1); RKS = collections.defaultdict(dict); ov = collections.defaultdict(list); NH = collections.defaultdict(list)
pc_ = lambda s: s.rank(pct=True)
for n_, d in enumerate(need):
    t = dates[d]; lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS); ix_ = ls.index
    top = lambda idx: [ci[s] for s in idx[:60]]
    RKS['mid'][d] = top(list(lm.index))
    if not len(ls):
        for k in ('g10', 'mom', 'B1', 'B2', 'B3', 'B1r', 'B2r', 'B3r'): RKS[k][d] = []
        continue
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ix_}, dtype=float); sg = pd.Series({s: yoy(s, 'sales', t) for s in ix_}, dtype=float)
    G50 = (eg >= 0.5) & (sg >= 0.3)
    first = lambda l: [s for s in l if G50[s]] + [s for s in l if not G50[s]]
    X, js = feats(d, ls)
    mR = pc_(pd.Series(np.mean([pd.Series(b_.predict(xr(X[:, :-2]))).rank(pct=True).to_numpy() for b_ in model_for(d)], 0), index=ix_))
    mM = pc_(ls); mH = pc_(pd.Series(VW[d, js], index=ix_)).fillna(.5); mG = pc_((pc_(eg).fillna(.5) + pc_(sg).fillna(.5)) / 2)
    z1, z2 = (pc_(pd.Series(rng.random(len(ls)), index=ix_)) for _ in range(2))
    od = lambda s: list(s.sort_values(ascending=False, kind='stable').index)
    for tag, h, r in (('', mH, mR), ('r', z1, z2)):
        avg = (mM + h + r + mG) / 4; v = (mM > .8).astype(int) + (h > .8) + (r > .8) + G50
        RKS['B1' + tag][d] = top(od(avg)); RKS['B2' + tag][d] = top(od((v + avg)[v >= 3])); RKS['B3' + tag][d] = top(first(od(mM + h + r)[:50]))
    RKS['g10'][d] = top(first(list(ix_[:50]))); RKS['mom'][d] = top(list(ix_))
    if d in SIG[0]:
        for k in RKS: ov[k].append(len(set(RKS[k][d][:10]) & set(RKS['g10'][d][:10]))); NH[k].append(len(RKS[k][d][:10]))
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
neg = lambda d: set(np.nonzero(CFNEG[d])[0])
VAR = [('GROWTH 10 (live rule)', 'g10'), ('B1 average rank of 4', 'B1'), ('B2 at least 3 of 4 votes', 'B2'), ('B3 GROWTH rule on the 3-method top 50', 'B3'),
       ('check: momentum alone, same list', 'mom'), ('check: B1 with 2 random voters', 'B1r'), ('check: B2 with 2 random voters', 'B2r'), ('check: B3 with 2 random voters', 'B3r'), ('for reference: MID 10', 'mid')]
rows = []; NV = {}
for name, key in VAR:
    sim = rc.make_sim(GROW, STDOWN, 20, BLOCKF=None if key == 'mid' else neg)
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], 10, ('trail', .20), False, True, cash_rate=0.06)[0] for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_] + 0.5 * out[b_]; st_, y = sb.stats(nav); rows.append({'v': name, **st_, 'y': {i.year: x for i, x in y.items()}}); NV[name, a_] = nav
    sb.log(name, f'{time.time()-t0:.0f}s')
R = pd.DataFrame(rows); b0 = VAR[0][0]
lr = lambda n: np.mean([np.diff(np.log(NV[n, a].resample('ME').last().to_numpy())) for a in (0, 5)], 0)
yv = lambda n: pd.DataFrame(list(R[R.v == n].y)).mean()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Methods voting together vs GROWTH 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}, after costs and tax)', '', f'Rules: lab/COMBINED_TEST.md, fixed first. Profit and sales data for {len(GS)} of {len(U)} stocks. Run {time.time()-t0:.0f}s.', '',
     '| version | %/yr | 2018-20 | 2021-now | worst fall | worst year | stocks found | shared with GROWTH 10 | luck p | years ahead |', '|---|---|---|---|---|---|---|---|---|---|']
for n, key in VAR:
    g = R[R.v == n]; x = lr(n) - lr(b0); k = len(x); s0 = rng.integers(k, size=(4000, k // 12 + 1)); pv = (x[((s0[:, :, None] + np.arange(12)) % k).reshape(4000, -1)[:, :k]].mean(1) <= 0).mean()
    L.append(f"| {n} | " + ' | '.join(p(g[q].mean()) for q in ('cagr', 'cagr_2015_20', 'cagr_2021_now', 'maxdd', 'worst_year')) + f' | {np.mean(NH[key]):.1f} | {np.mean(ov[key]):.1f} | {pv:.2f} | {int((yv(n) > yv(b0)).sum())} of {len(yv(n))} |')
L += ['', 'Each start-day pair (all, 2018-20, 2021-now, worst fall): ' + json.dumps({n: [[round(100 * z, 1) for z in r] for r in R[R.v == n][['cagr', 'cagr_2015_20', 'cagr_2021_now', 'maxdd']].to_numpy()] for n, _ in VAR})]
open(os.path.join(sb.RES, os.environ.get('OUT', 'agree_summary') + '.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
