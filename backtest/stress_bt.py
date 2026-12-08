"""Stress test of the LIVE system (PARESH 8 Dec 2026: "lets keep any stone unturned"). Research only, changes nothing live.

Same harness as recovery_bt.py / excellent_bt.py: live MID 10 / GROWTH 10 execution (two halves day 1 + 11, 25% band,
weekly SuperTrend(10,3) exit, two-step breadth gold, 0.3%/side, after Indian tax, delisted stocks in prices), from 2018
(GROWTH needs Screener quarterly EPS/sales charts); MID 10 also from 2015.
Checks:
 1. Random picks: 200 runs choosing random stocks from the same eligible lists on the same days, same machinery.
 2. Costs x2 and x3.
 3. Without the best 1 / 5 / 10 trades (the stock is blocked for that holding period and the next one fills in).
 4. Execution 1 and 2 days late (signal and SuperTrend exits).
 5. Market regimes (NIFTY 500 trend each month, and the month's own move), yearly table, 2018-20 vs 2021-now.
 6. Multiple testing: deflated Sharpe (Bailey & Lopez de Prado) with the trial spread taken from every earlier
    backtest variant in results/*_runs.csv, Bonferroni-adjusted t-test of the return over NIFTY 500, block bootstrap.
 Plus neighbours: 8 and 12 stocks."""
import os, sys, time, inspect, json, re, glob, math, collections
import multiprocessing as mp
from concurrent.futures import ThreadPoolExecutor
import urllib.parse

import numpy as np, pandas as pd
from statistics import NormalDist
_N = NormalDist()
class norm:
    cdf = staticmethod(_N.cdf); ppf = staticmethod(_N.inv_cdf)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
RUNS = int(os.environ.get('RUNS', '200'))
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
nD, nS = A.shape

# ---- weekly SuperTrend(10,3) down at a week's last close (same code as recovery_bt.py)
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
del fu, fl_, up

# ---- two-step breadth rule, the non-stock part in gold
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

F15 = pd.Timestamp('2015-01-01'); F18 = pd.Timestamp('2018-01-01')
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}

# ---- Screener quarterly EPS / sales charts (point in time) for the GROWTH ordering; cached in bt_data by earlier runs
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= F18 - pd.Timedelta(days=40)))
U = set()
for d in me: U |= set(core.momentum_scores(F, dates[d], c, PS).index)
GD = os.path.join(sb.DATA, 'screener_g'); os.makedirs(GD, exist_ok=True)
GAP = float(os.environ.get('SCREENER_GAP', '3'))
def get(url):
    time.sleep(GAP)
    try: return core.http_get(url, tries=3, backoff=20)
    except Exception: return None
def fetch(sym):
    gp_ = os.path.join(GD, sym + '.json')
    if os.path.exists(gp_): return
    q = urllib.parse.quote(sym, safe=''); out = {}
    for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
        raw = get(url)
        if not raw: continue
        m = re.search(rb'data-company-id="(\d+)"', raw)
        if m and not out.get('eps'):
            cid = m.group(1).decode()
            for key, qq in [('eps', 'Price+to+Earning-Median+PE-EPS'), ('sales', 'Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales')]:
                r = get(f'https://www.screener.in/api/company/{cid}/chart/?q={qq}&days=4000&consolidated={cons}')
                try: j = json.loads(r) if r else {}
                except Exception: j = {}
                for ds in j.get('datasets', []):
                    if ds.get('metric') in ('EPS', 'Sales') or (key == 'sales' and 'sales' not in out and str(ds.get('metric')) != 'Market Cap to Sales' and 'Median' not in str(ds.get('label', ''))):
                        out[key] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
        if out.get('eps'): break
    json.dump(out, open(gp_, 'w'))
todo = [s for s in sorted(U) if not os.path.exists(os.path.join(GD, s + '.json'))]
sb.log('growth symbols', len(U), 'to download', len(todo))
deadline = time.time() + 60 * float(os.environ.get('FETCH_MIN', '90'))
with ThreadPoolExecutor(2) as ex: list(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo))
GS = {}
for s in U:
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
sb.log('chart data for', len(GS), 'of', len(U), f'{time.time()-t0:.0f}s')

# ---- whole universe (no trend / volatility filter) = the widest random baseline
R_ = c['rule']
def universe(t, p):
    base = (F['C'].loc[t] >= R_['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna()
    adv = F['adv'].loc[t]; el = base & (adv >= p['min_turnover_cr'] * 1e7)
    lo, hi = p['size_rank']; rk = adv[el].rank(ascending=False, method='first')
    return list(rk[(rk >= lo) & (rk <= hi)].index)

# ---- rank lists (full eligible lists kept for the random draws)
need = sorted(x for x in set().union(*SIG.values()) if dates[x] >= F15 - pd.Timedelta(days=20))
RK = collections.defaultdict(dict); EL = collections.defaultdict(dict)
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM)
    RK['mid10'][d] = [ci[s] for s in lm.index[:60]]
    EL['mid_up'][d] = [ci[s] for s in lm.index]
    EL['mid_all'][d] = [ci[s] for s in universe(t, PM)]
    if t >= F18 - pd.Timedelta(days=20):
        ls = core.momentum_scores(F, t, c, PS); t50 = list(ls.index[:50])
        gr = {s: (yoy(s, 'eps', t) >= 0.5) and (yoy(s, 'sales', t) >= 0.3) for s in t50}
        RK['g10'][d] = [ci[s] for s in [s for s in t50 if gr[s]] + [s for s in t50 if not gr[s]]]
        EL['ms_top50'][d] = [ci[s] for s in t50]
        EL['ms_up'][d] = [ci[s] for s in ls.index]
        EL['ms_all'][d] = [ci[s] for s in universe(t, PS)]
    if n_ % 100 == 0: sb.log('ranked', t.date(), len(lm), f'{time.time()-t0:.0f}s')
del F

# ---- simulator: live harness + trade log, overridable costs / start / SuperTrend / cash growth
src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * 1.25 and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * 1.25 + 1:'),
             ("trades.append(proceeds / p['cost'] - 1)", "trades.append(proceeds / p['cost'] - 1); TRD.append((j, p['entry_day'], d, g))")]:
    assert a in src, a; src = src.replace(a, b)
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
def shift(arr, k):
    if k == 0: return arr
    out = np.empty_like(arr); out[k:] = arr[:-k]; out[:k] = arr[:1] if arr.ndim == 1 else False
    return out
def make(n=10, cost=sb.COST, start=F18, delay=0):
    ns = dict(sb.__dict__)
    ns.update(GROW=shift(GROW, delay) if delay else GROW, STDOWN=shift(STDOWN, delay), KEEP=2 * n, COST=cost, TRADE_FROM=start, TRD=[])
    exec(src, ns); sim = ns['simulate']; ex = shift(e, delay)
    def run(ranks, k):
        ns['TRD'] = []
        sig = SIG[k]
        if delay: sig = {x + delay for x in sig if x + delay < nD}; ranks = {x + delay: v for x, v in ranks.items()}
        nav, tr, _, tax = sim(dates, Cx, Ox, Hx, Lx, None, ranks, ex, sig, n, ('trail', .20), False, True, cash_rate=0.06)
        return nav, list(ns['TRD'])
    return run
def pair(run, ranks, a, b):
    (na, ta), (nb, tb) = run(ranks, a), run(ranks, b)
    return 0.5 * na + 0.5 * nb, [(a,) + x for x in ta] + [(b,) + x for x in tb]
def both(run, ranks):
    """average of the two half-pairs (day 1+11 and day 6+16) like every earlier report; returns stats + the live-pair nav/trades."""
    n1, t1 = pair(run, ranks, 0, 10); n2, _ = pair(run, ranks, 5, 15)
    s1, y1 = sb.stats(n1); s2, _ = sb.stats(n2)
    return {k: (s1[k] + s2[k]) / 2 for k in s1}, n1, t1, y1

STRATS = {'MID 10': ('mid10', F18), 'GROWTH 10': ('g10', F18), 'MID 10 (from 2015)': ('mid10', F15)}
rows = []; NAV = {}; TR = {}; YR = {}
def add(strat, test, st):
    rows.append({'strategy': strat, 'test': test, **st}); sb.log(strat, test, f"{100*st['cagr']:.1f}%", f'{time.time()-t0:.0f}s')

# ---- 2,3,4 and neighbours
for name, (key, start) in STRATS.items():
    base = make(start=start); st, nv, tr, y = both(base, RK[key]); add(name, 'live rules (base)', st); NAV[name] = nv; TR[name] = tr; YR[name] = y
    if 'from 2015' in name:
        continue
    for m in (2, 3): add(name, f'costs x{m} ({0.3*m:.1f}% per side)', both(make(cost=sb.COST * m, start=start), RK[key])[0])
    for dl in (1, 2): add(name, f'{dl} day{"s" if dl > 1 else ""} late (buys, sells and SuperTrend exits)', both(make(start=start, delay=dl), RK[key])[0])
    for n in (8, 12): add(name, f'{n} stocks instead of 10', both(make(n=n, start=start), RK[key])[0])
    # 3) without the best trades (by rupee gain, either half), the stock is skipped for that holding and the next one fills in
    T = sorted(tr, key=lambda x: -x[4])
    for k in (1, 5, 10):
        blk = collections.defaultdict(lambda: {kk: list(v) for kk, v in RK[key].items()})
        for off, j, ent, ext, g in T[:k]:
            r = blk[off]
            for dd in r:
                if ent - 1 <= dd <= ext and j in r[dd]: r[dd] = [x for x in r[dd] if x != j]
        nv0 = 0.5 * base(blk[0] if 0 in blk else RK[key], 0)[0] + 0.5 * base(blk[10] if 10 in blk else RK[key], 10)[0]
        st0, _ = sb.stats(nv0); add(name, f'without its best {k} trade{"s" if k > 1 else ""} (day 1+11 halves)', st0)
    gains = np.array([x[4] for x in tr]); tot = gains.sum()
    TR[name + ' share'] = {k: float(np.sort(gains)[::-1][:k].sum() / tot) for k in (1, 5, 10, 20)} if tot > 0 else {}
    TR[name + ' top'] = [(cols[j], dates[ent].date(), dates[ext].date(), round(g / 1e5, 1)) for off, j, ent, ext, g in T[:5]]
base_live = {k: sb.stats(NAV[k])[0] for k in STRATS}   # day 1+11 pair only (for the 'without best trades' rows)

# ---- 1) random picks (parallel)
RCFG = [('MID 10', 'mid_up', 'random 10 from the same MID uptrend list (tests the ranking)', F18),
        ('MID 10', 'mid_all', 'random 10 from ALL mid caps, no trend filter (tests filter + ranking)', F18),
        ('MID 10 (from 2015)', 'mid_up', 'random 10 from the same MID uptrend list (tests the ranking)', F15),
        ('GROWTH 10', 'ms_top50', 'random 10 from the same top 50 (tests the growers-first order)', F18),
        ('GROWTH 10', 'ms_up', 'random 10 from the whole mid+small uptrend list', F18),
        ('GROWTH 10', 'ms_all', 'random 10 from ALL mid+small caps, no trend filter', F18)]
SIMS = {F18: make(start=F18), F15: make(start=F15)}
def rand_job(arg):
    ci_, seed = arg; strat, ek, _, start = RCFG[ci_]; rng = np.random.default_rng(seed); run = SIMS[start]
    ranks = {d: list(rng.permutation(v)) for d, v in EL[ek].items()}
    nv, _ = pair(run, ranks, 0, 10); st, _ = sb.stats(nv); return ci_, st
budget = time.time() + 60 * float(os.environ.get('RANDOM_MIN', '180'))
RND = collections.defaultdict(list)
jobs = [(i, 1000 * i + s) for s in range(RUNS) for i in range(len(RCFG))]
with mp.get_context('fork').Pool(os.cpu_count()) as pool:
    for n_, (i, st) in enumerate(pool.imap_unordered(rand_job, jobs, chunksize=2)):
        RND[i].append(st)
        if n_ % 50 == 0: sb.log('random', n_, 'of', len(jobs), f'{time.time()-t0:.0f}s')
        if time.time() > budget: sb.log('random time budget hit'); pool.terminate(); break
RR = pd.DataFrame(columns=['cfg', 'strategy', 'cagr', 'maxdd']) if not RND else pd.DataFrame([{'cfg': RCFG[i][2], 'strategy': RCFG[i][0], **st} for i, L in RND.items() for st in L])
R = pd.DataFrame(rows)
os.makedirs(sb.RES, exist_ok=True)
R.to_csv(os.path.join(sb.RES, 'stress_runs.csv'), index=False); RR.to_csv(os.path.join(sb.RES, 'stress_random.csv'), index=False)

# ---- 5) regimes
n500 = I['NIFTY500'].dropna(); d200 = n500.rolling(200).mean()
mN = n500.resample('ME').last(); mret_n = mN.pct_change()
state = pd.Series(np.where((n500 > d200) & (d200 > d200.shift(21)), 'uptrend', np.where((n500 < d200) & (d200 < d200.shift(21)), 'falling', 'sideways')), index=n500.index)
st_prev = state.resample('ME').last().shift(1)
REG = []
for name in ('MID 10', 'GROWTH 10'):
    m = NAV[name].resample('ME').last().pct_change().dropna(); df = pd.DataFrame({'s': m, 'n': mret_n.reindex(m.index), 'st': st_prev.reindex(m.index)}).dropna()
    df['mv'] = np.where(df.n > 0.03, 'NIFTY month up >3%', np.where(df.n < -0.03, 'NIFTY month down >3%', 'NIFTY month flat (-3 to +3%)'))
    for col, lab in (('st', 'trend at start of month'), ('mv', 'the month itself')):
        for k, g in df.groupby(col):
            REG.append({'strategy': name, 'split': lab, 'regime': k, 'months': len(g), 'avg_strategy': g.s.mean(), 'avg_nifty500': g.n.mean(), 'beat_share': (g.s > g.n).mean()})
REG = pd.DataFrame(REG); REG.to_csv(os.path.join(sb.RES, 'stress_regimes.csv'), index=False)

# ---- 6) multiple testing
trials = []
for f in glob.glob(os.path.join(sb.RES, '*_runs*.csv')):
    if 'stress' in f: continue
    try: x = pd.read_csv(f)
    except Exception: continue
    if 'sharpe' in x.columns: trials += list(x['sharpe'].dropna().values)
trials = np.array(trials); V = np.var(trials / math.sqrt(252)) if len(trials) > 5 else (0.3 / math.sqrt(252)) ** 2
def dsr(r, N):
    r = r.dropna(); T = len(r); sr = r.mean() / r.std(); g3 = float(r.skew()); g4 = float(r.kurt()) + 3; em = 0.5772156649
    sr0 = math.sqrt(V) * ((1 - em) * norm.ppf(1 - 1 / N) + em * norm.ppf(1 - 1 / (N * math.e)))
    return float(norm.cdf((sr - sr0) * math.sqrt(T - 1) / math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))), sr0 * math.sqrt(252)
MT = []
rng = np.random.default_rng(7)
for name in ('MID 10', 'GROWTH 10', 'MID 10 (from 2015)'):
    nav = NAV[name]; r = nav.pct_change().dropna(); b = n500.reindex(nav.index).ffill().pct_change().dropna(); ex_ = (r - b).dropna()
    ir = ex_.mean() / ex_.std() * math.sqrt(252); yrs = len(ex_) / 252; tstat = ir * math.sqrt(yrs); p1 = 1 - norm.cdf(tstat)
    mx = (nav.resample('ME').last().pct_change().dropna() - n500.reindex(nav.index).ffill().resample('ME').last().pct_change().dropna()).dropna().to_numpy()
    hits = 0; BOOT = 2000
    for _ in range(BOOT):   # stationary-ish block bootstrap of monthly excess returns, 6-month blocks
        idx = np.concatenate([np.arange(s, s + 6) % len(mx) for s in rng.integers(0, len(mx), len(mx) // 6 + 1)])[:len(mx)]
        hits += (np.prod(1 + mx[idx]) > 1)
    row = {'strategy': name, 'sharpe': r.mean() / r.std() * math.sqrt(252), 'excess_ir': ir, 't_excess': tstat, 'p_one': p1,
           'p_bonf40': min(1, p1 * 40), 'p_bonf100': min(1, p1 * 100), 'boot_beat': hits / BOOT, 'n_trials_file_rows': len(trials)}
    for N in (40, 100, max(40, len(trials))):
        p, sr0 = dsr(r, N); row[f'dsr_{N}'] = p; row[f'sr0_{N}'] = sr0
    MT.append(row)
MT = pd.DataFrame(MT); MT.to_csv(os.path.join(sb.RES, 'stress_multitest.csv'), index=False)

# ---- report
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
bench = n500[n500.index >= F18]; bst, by = sb.stats(bench)
L = [f'# Stress test of MID 10 and GROWTH 10 ({F18.date()} to {dates[-1].date()}, MID 10 also from 2015; live execution, after tax)', '',
     f'NIFTY 500 (price only, no tax) from 2018: {p(bst["cagr"])}%/yr, worst fall {p(bst["maxdd"])}%. Run took {time.time()-t0:.0f}s. Quarterly chart data for {len(GS)} of {len(U)} growth-list stocks.', '',
     '## Checks 2-4: costs, delays, best trades, size', '',
     '| Strategy | Test | %/yr | 2018-20 (or 2015-20) | 2021-now | worst fall | worst year | Sharpe |', '|---|---|---|---|---|---|---|---|']
L += [f"| {r.strategy} | {r.test} | {p(r.cagr)} | {p(r.cagr_2015_20)} | {p(r.cagr_2021_now)} | {p(r.maxdd)} | {p(r.worst_year)} | {r.sharpe:.2f} |" for r in R.itertuples()]
L += ['', 'The "without best trades" rows use only the live day 1 + day 11 halves; compare them with: ' +
      '; '.join(f"{k} {p(v['cagr'])}%/yr" for k, v in base_live.items()), '']
for name in ('MID 10', 'GROWTH 10'):
    sh = TR.get(name + ' share', {})
    L += [f"{name}: {len(TR[name])} closed trades. Share of all net profit from the best 1/5/10/20 trades: " + ', '.join(f'{k}: {100*v:.0f}%' for k, v in sh.items()) +
          '. Best 5 (stock, bought, sold, gain Rs lakh on a Rs 10 lakh start): ' + '; '.join(f'{a} {b}→{c_} {g}' for a, b, c_, g in TR[name + ' top'])]
L += ['', f'## Check 1: random picks ({RUNS} runs each, day 1 + 11 halves, same exits / gold / tax / costs)', '',
      '| Strategy (its own %/yr) | Random baseline | runs | random median %/yr | random 5th-95th | best random | strategy beats % of random runs | random median worst fall |', '|---|---|---|---|---|---|---|---|']
for i, (strat, ek, lab, start) in enumerate(RCFG):
    x = RR[RR.cfg == lab]
    x = x[x.strategy == strat]
    if not len(x): continue
    own = base_live[strat]['cagr']
    L.append(f"| {strat} ({p(own)}) | {lab} | {len(x)} | {p(x.cagr.median())} | {p(x.cagr.quantile(.05))} to {p(x.cagr.quantile(.95))} | {p(x.cagr.max())} | {100*(x.cagr < own).mean():.1f} | {p(x.maxdd.median())} |")
L += ['', '## Check 5: market regimes (monthly, day 1 + 11 halves)', '', '| Strategy | Split by | Regime | months | strategy avg/month | NIFTY 500 avg/month | months strategy beat NIFTY |', '|---|---|---|---|---|---|---|']
L += [f"| {r.strategy} | {r.split} | {r.regime} | {r.months} | {p(r.avg_strategy)} | {p(r.avg_nifty500)} | {100*r.beat_share:.0f}% |" for r in REG.itertuples()]
YT = pd.DataFrame({k: YR[k] for k in ('MID 10', 'GROWTH 10')}); YT['NIFTY 500'] = by.reindex(YT.index)
L += ['', 'Calendar years (%):', '', '| Year | MID 10 | GROWTH 10 | NIFTY 500 |', '|---|---|---|---|']
L += [f"| {i.year} | {p(r['MID 10'])} | {p(r['GROWTH 10'])} | {p(r['NIFTY 500'])} |" for i, r in YT.iterrows()]
L += ['', f'## Check 6: multiple testing ({len(trials)} earlier backtest variants found in results/; their Sharpe spread sets the luck bar)', '',
      '| Strategy | Sharpe | return over NIFTY 500: info ratio | t | chance it is luck (1 test) | after 40 tests | after 100 tests | deflated Sharpe prob (40 / 100 / all trials) | luck bar Sharpe (40 / all) | bootstrap: share of resamples beating NIFTY 500 |', '|---|---|---|---|---|---|---|---|---|---|']
for r in MT.itertuples():
    nn = max(40, len(trials))
    L.append(f"| {r.strategy} | {r.sharpe:.2f} | {r.excess_ir:.2f} | {r.t_excess:.1f} | {r.p_one:.4f} | {r.p_bonf40:.3f} | {r.p_bonf100:.3f} | {getattr(r, 'dsr_40'):.3f} / {getattr(r, 'dsr_100'):.3f} / {getattr(r, f'dsr_{nn}'):.3f} | {getattr(r, 'sr0_40'):.2f} / {getattr(r, f'sr0_{nn}'):.2f} | {100*r.boot_beat:.0f}% |")
open(os.path.join(sb.RES, 'stress_summary.md'), 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
