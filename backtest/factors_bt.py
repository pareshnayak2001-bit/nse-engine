"""MID 10 "why stocks rise" test (PARESH 4 Dec 2026): factors not tested before, on the LIVE two-half MID 10
(halves rebalanced on trading day 1 and 11, 25% re-weight band, weekly SuperTrend exit, two-step gold, 6-month IPO rule).
After tax, delisted included, 0.3% cost per side, signal at close -> fill next close; two pairs of halves (day 1+11, day 6+16).
Variants change only the ranking among stocks that already pass the MID 10 rule:
  volume expansion   filter: 50-day avg traded value >= 200-day avg; blend: score + 0.5 x z(log 20d/120d traded value)
  delivery %         NSE MTO files (share of traded qty taken for delivery): filter 20d avg >= 120d avg;
                     blend on the rise (20d - 120d); blend on the level (20d avg)
  split / bonus      stocks with a split or bonus in the last 6 months go to the front of the list
"""
import os, sys, time, inspect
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

# ── delivery % from NSE MTO files (cached in bt_data/mto) ──
import concurrent.futures as cf
MD = os.path.join(sb.DATA, 'mto'); os.makedirs(MD, exist_ok=True)
def mto(d):
    p = os.path.join(MD, f'{d:%Y%m%d}.csv')
    if os.path.exists(p): return p
    raw = None
    try: raw = core.http_get(f'https://nsearchives.nseindia.com/archives/equities/mto/MTO_{d:%d%m%Y}.DAT', tries=3, backoff=3)
    except Exception: raw = None
    rows = []
    for ln in (raw or b'').decode('latin-1').splitlines():
        x = ln.split(',')
        if len(x) >= 7 and x[0].strip() == '20' and x[3].strip() in ('EQ', 'BE', 'BZ'):
            try: rows.append((x[2].strip(), float(x[6])))
            except ValueError: pass
    pd.DataFrame(rows, columns=['s', 'pct']).to_csv(p, index=False); return p
todo = [d for d in dates if d >= pd.Timestamp('2014-06-01')]
with cf.ThreadPoolExecutor(6) as ex: paths = list(ex.map(mto, todo))
DL = {}
for d, p in zip(todo, paths):
    try: x = pd.read_csv(p)
    except Exception: continue
    if len(x): DL[d] = x.drop_duplicates('s').set_index('s')['pct']
DP = pd.DataFrame(DL).T.reindex(index=dates, columns=cols)
sb.log('delivery days with data', len(DL), 'of', len(todo), f'{time.time()-t0:.0f}s')
D20 = DP.rolling(20, min_periods=10).mean(); D120 = DP.rolling(120, min_periods=60).mean()
TVf = TV.reindex_like(A)
V20 = TVf.rolling(20, min_periods=15).median(); V120 = TVf.rolling(120, min_periods=80).median()
V50 = TVf.rolling(50, min_periods=40).mean(); V200 = TVf.rolling(200, min_periods=160).mean()
CA = pd.read_csv(os.path.join(sb.DATA, 'state', 'corporate_actions.csv'), parse_dates=['date'])
CA = CA[(pd.to_numeric(CA['factor'], errors='coerce') - 1).abs() > 0.05]
EV = {}
for r_ in CA.itertuples():
    if r_.symbol in ci: EV.setdefault(r_.symbol, []).append(r_.date)
sb.log('split/bonus events', len(CA))

def zs(x): x = x.replace([np.inf, -np.inf], np.nan); return ((x - x.mean()) / x.std()).fillna(0)
def ranked(t, mode):
    s = core.momentum_scores(F, t, c, P)
    if mode == 'base' or not len(s): return list(s.index)
    i = s.index
    if mode == 'vol_filter': return [x for x in i if not (V50.at[t, x] < V200.at[t, x])]
    if mode == 'vol_blend': return list((s + 0.5 * zs(np.log(V20.loc[t, i] / V120.loc[t, i]))).sort_values(ascending=False).index)
    if mode == 'deliv_filter': return [x for x in i if not (D20.at[t, x] < D120.at[t, x])]
    if mode == 'deliv_blend': return list((s + 0.5 * zs(D20.loc[t, i] - D120.loc[t, i])).sort_values(ascending=False).index)
    if mode == 'deliv_level': return list((s + 0.5 * zs(D20.loc[t, i])).sort_values(ascending=False).index)
    if mode == 'split':
        ev = [x for x in i if any(pd.Timedelta(0) <= t - e <= pd.Timedelta(days=183) for e in EV.get(x, []))]
        return ev + [x for x in i if x not in ev]

MODES = {'MID 10 live (two halves + 25% band)': 'base',
         'Volume expansion filter (50d avg value >= 200d)': 'vol_filter',
         'Volume expansion blend (+0.5 z of 20d/120d value)': 'vol_blend',
         'Delivery % rising filter (20d >= 120d)': 'deliv_filter',
         'Delivery % rising blend (+0.5 z of 20d-120d)': 'deliv_blend',
         'High delivery % blend (+0.5 z of 20d level)': 'deliv_level',
         'Split/bonus in last 6 months first': 'split'}
need = sorted(set().union(*SIG.values()))
RKS = {k: {} for k in MODES}
for n_, d in enumerate(x for x in need if dates[x] >= pd.Timestamp('2014-12-15')):
    for k, m in MODES.items(): RKS[k][d] = [ci[s] for s in ranked(dates[d], m)[:60]]
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')
# info: how often each variant changes the top 10, and today's lists
chg_note = []
for k in list(MODES)[1:]:
    diff = np.mean([len(set(RKS[k][d][:10]) - set(RKS['MID 10 live (two halves + 25% band)'][d][:10])) for d in RKS[k]])
    chg_note.append(f'{k}: {diff:.1f} of the top 10 differ on an average signal day')

def w_equal(target, d): return {j: 1.0 / N for j in target}
def w_ivol(target, d):
    t = list(target); v = np.array([VOL[d, j] for j in t]); v = np.where(np.isfinite(v) & (v > 0), v, np.nanmedian(v))
    x = (1 / v) / (1 / v).sum() * len(t) / N
    for _ in range(3): x = np.minimum(x, 1.5 / N); x = x / x.sum() * len(t) / N
    return dict(zip(t, x))

src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('goal = value * w', 'goal = value * ex_ * WD.get(j, 1.0 / N)'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * (1 + BAND) and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * (1 + BAND) + 1:'),
             ('pending = (set(target), expo[d] if regime else 1.0)', 'pending = (set(target), expo[d] if regime else 1.0); WD.clear(); WD.update(WFN(target, d))')]:
    assert a in src, a; src = src.replace(a, b)

def make(keep=20, band=0.02, wfn=w_equal, cost=0.003):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=keep, BAND=band, WFN=wfn, WD={}, COST=cost); exec(src, ns)
    return ns['simulate']

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
rows = []; yearly = {}
sim = make(band=0.25)
for name in MODES:
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[name], e, SIG[k], N, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st, y = sb.stats(nav); tr = out[a_][1] + out[b_][1]
        rows.append({'v': name, 'offset': f'{a_}+{b_}', **st, 'win': np.mean(np.array(tr) > 0), 'trades': len(tr) / 2,
                     'exits': (out[a_][2] + out[b_][2]) / 2, 'tax': (out[a_][3] + out[b_][3]) / 2})
        if a_ == 0: yearly[name] = y
    sb.log(name, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'factors_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'factors_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean'),
        exits=('exits', 'mean'), tax=('tax', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# MID 10 "why stocks rise" factors ({sb.TRADE_FROM.date()} to {dates[-1].date()}; two-half MID 10 + 25% band, SuperTrend exit, two-step gold; after tax, delisted included, 2 pairs of halves)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Run took {time.time()-t0:.0f}s.", '',
     '| Variant | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | SuperTrend exits | tax paid Rs (on 10 L) |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {r.exits:.0f} | {r.tax:,.0f} |" for r in S.itertuples()]
L += [''] + chg_note + ['', "Today's top 10: " + '; '.join(f"{k}: {', '.join(cols[j] for j in RKS[k][max(RKS[k])][:10])}" for k in MODES)]
open(os.path.join(sb.RES, 'factors_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
