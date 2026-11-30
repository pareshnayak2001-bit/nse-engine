"""MID 10 "rising rank" test (PARESH 30 Nov 2026: NSE Ltd at rank ~39 "can go up" - test stocks whose rank is climbing).
Base = live MID 10 ranking (incl. 6-month IPO rule). Variants reorder the list by how many places a stock climbed in 1 or 3 months.
Same harness as ipo_bt.py (copied from it). Originally: MID 10 + recent IPOs (PARESH 29 Nov 2026).

Today MID 10 needs 250 trading days of prices (12-month momentum, 1-year volatility), so a new listing waits ~1 year.
Variant: stocks listed MIN_AGE..249 days ago may also qualify. Their score = return since listing (max 6 months) / its
volatility (from all days since listing, min 40), converted to the same z scale as the regular stocks' 6m/12m score.
Filters for IPOs: price >= 50, >= Rs 5 Cr/day, mid-cap size rank 101-250 (ranked together with regular stocks), price above
its 50-day average (or listing-to-date average if <50 days), within 25% of the high since listing, not in the top 10% most
volatile, and the listing-day spike skipped (return measured from day 5 after listing).
Same harness as list_bt.py: top 10, breadth rule, 4 start days, 0.3% cost, after tax, delisted included, cash 6%.
"""
import os, sys, json, time, itertools
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I); R = c['rule']
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
Cf = F['C']; C = Cf.to_numpy()
first = A.notna().to_numpy().argmax(axis=0); has = A.notna().to_numpy().any(axis=0)
first = np.where(has, first, len(dates))
listed_late = first > 5          # first price after the data start: a new listing (not just old data)
r = Cf.pct_change(fill_method=None)
vol_short = (r.rolling(252, min_periods=40).std() * np.sqrt(252)).to_numpy()
hi_since = Cf.rolling(252, min_periods=1).max().to_numpy()
ma_short = Cf.rolling(50, min_periods=20).mean().to_numpy()
adv = F['adv'].to_numpy()
sb.log('new listings in data', int(listed_late.sum()), f'{time.time()-t0:.0f}s')


UK = 'mid'; UNI = sb.UNIV['mid']; NHOLD = 10; FLOOR = UNI['min_turnover_cr'] * 1e7; SR = UNI.get('size_rank'); TAG = '_rise'
def scores(d, min_age):
    t = dates[d]
    reg = core.momentum_scores(F, t, c, UNI)          # regular ranking (unchanged)
    if min_age is None: return list(reg.index)
    # regular population (same eligibility as core) for size rank and z scale
    base = (F['C'].loc[t] >= R['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (F['adv'].loc[t] >= FLOOR)
    x6 = (F['r6m'].loc[t] / F['vol'].loc[t])[base]; x12 = (F['r12m'].loc[t] / F['vol'].loc[t])[base]
    age = d - first
    ipo = listed_late & (age >= min_age) & (age < 250) & (C[d] >= R['min_price']) & (adv[d] >= FLOOR) & np.isfinite(vol_short[d])
    j = np.nonzero(ipo)[0]
    if len(j) == 0: return list(reg.index)
    k0 = np.minimum(first[j] + 5, d - 20); k0 = np.maximum(k0, d - 126)
    ret = C[d, j] / C[k0, j] - 1; v = vol_short[d, j]
    ok = np.isfinite(ret) & (C[d, j] > ma_short[d, j]) & (C[d, j] >= R['near_high'] * hi_since[d, j]) & (v <= F['vol'].loc[t][base].quantile(R['max_vol_quantile']))
    # size rank among regular eligible + IPOs
    pool = pd.concat([F['adv'].loc[t][base], pd.Series(adv[d, j], index=[cols[q] for q in j])])
    rk = pool.rank(ascending=False, method='first')
    xi = pd.Series(ret / v, index=[cols[q] for q in j])   # same units as r6m/vol
    zi = (xi - x6.mean()) / x6.std()
    zi = zi[ok & (rk.reindex(zi.index).between(*SR).to_numpy() if SR else True)]
    allz = pd.concat([reg, zi]).sort_values(ascending=False)
    return list(allz.index)


_full = {}
def full(d):
    if d not in _full: _full[d] = scores(d, 126)
    return _full[d]
def gain(d, k):
    """places climbed vs k trading days ago; a stock not on the eligible list then counts as rank len+1."""
    now = full(d); prev = full(max(d - k, 0)); pr = {s: i for i, s in enumerate(prev)}; m = len(prev)
    return {s: pr.get(s, m) - i for i, s in enumerate(now)}

def ranked(d, mode):
    f = full(d)
    if mode == 'base': return f[:60]
    g1 = gain(d, 21)
    if mode == 'climb1m':  return sorted(f[:40], key=lambda s: -g1[s]) + f[40:60]
    if mode == 'climb3m':  g3 = gain(d, 63); return sorted(f[:40], key=lambda s: -g3[s]) + f[40:60]
    if mode == 'blend':    return sorted(f[:60], key=lambda s: f.index(s) - 0.5 * g1[s])
    if mode == '7plus3':   c = sorted(f[7:40], key=lambda s: -g1[s])[:3]; return f[:7] + c + [s for s in f[7:60] if s not in c]
    if mode == 'rising':   return [s for s in f[:60] if g1[s] >= 0] + [s for s in f[:60] if g1[s] < 0]
    if mode == 'rising_only': return [s for s in f[:60] if g1[s] >= 0]

bear = rb.signals(rb.breadth(A, H, Lo, TV), I, None)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
mk = pd.Series(range(len(dates)), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch for k in sb.OFFSETS}
alld = [d for d in sorted(set().union(*SIG.values())) if dates[d] >= pd.Timestamp('2014-12-15')]


VAR = {'MID 10 (live ranking)': 'base',
       'Climbers 1m: top 40 re-sorted by places climbed in 1 month': 'climb1m',
       'Climbers 3m: top 40 re-sorted by places climbed in 3 months': 'climb3m',
       'Blend: rank minus half of 1-month climb': 'blend',
       '7 best + 3 biggest 1-month climbers from rank 8-40': '7plus3',
       'Rising first: climbing/steady names ahead of falling ones': 'rising',
       'Rising only: skip names that fell in rank over 1 month': 'rising_only'}
RK = {k: {} for k in VAR}
for n_, d in enumerate(alld):
    for k, ma in VAR.items(): RK[k][d] = [ci[s] for s in ranked(d, ma)[:60]]
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')
d = len(dates) - 1; today = {k: [(s, '') for s in ranked(d, ma)[:NHOLD]] for k, ma in VAR.items()}
g1 = gain(d, 21); g3 = gain(d, 63); fl = full(d)
climb_note = ['Biggest climbers in the MID 10 list now (rank today, places climbed 1m / 3m): ' + ', '.join(f"{s} #{fl.index(s)+1} (+{g1[s]}/+{g3[s]})" for s in sorted(fl[:40], key=lambda s: -g1[s])[:10])]

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
rows = []
for key, stop in itertools.product(VAR, [None]):
    for k in sb.OFFSETS:
        nav, tr, ns, tax = sb.simulate(dates, Cx, Ox, Hx, Lx, None, RK[key], e, SIG[k], NHOLD, stop, False, True, cash_rate=0.06)
        st, y = sb.stats(nav)
        rows.append({'portfolio': key, 'stop': 'none' if stop is None else 'trail 20%', 'offset': k, **st,
                     'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan})
    sb.log(key, stop, f'{time.time()-t0:.0f}s')
Rr = pd.DataFrame(rows); Rr.to_csv(os.path.join(sb.RES, 'ipo_runs' + TAG + '.csv'), index=False)
S = Rr.groupby(['portfolio', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# MID 10 rising-rank test ({sb.TRADE_FROM.date()} to {dates[-1].date()}; after tax, delisted included, avg of 4 start days)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%", '',
     '| Portfolio | Stop | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | win rate |', '|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.portfolio} | {r.stop} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {p(r.win)} |" for r in S.itertuples()]
L += [''] + climb_note + ['']
for k, v in today.items(): L.append(f"Today's top {NHOLD}, {k}: " + ', '.join(s + (' (IPO)' if f else '') for s, f in v))
open(os.path.join(sb.RES, 'ipo_summary' + TAG + '.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


# ───────────── confirm on the LIVE exits: weekly SuperTrend(10,3) + two-step gold (promoter filter left out: same for all) ─────────────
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
import inspect
src = inspect.getsource(sb.simulate)
src = src.replace('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]')
src = src.replace("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:")
assert 'GROW[d]' in src and 'STDOWN[d, j]' in src
ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN); exec(src, ns)
sig2 = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | chg for k in sb.OFFSETS}
# ranks on every new signal day (two-step changes add days)
for d in sorted(set().union(*sig2.values())):
    if dates[d] < pd.Timestamp('2014-12-15'): continue
    for k, ma in VAR.items():
        if d not in RK[k]: RK[k][d] = [ci[s] for s in ranked(d, ma)[:60]]
rows2 = []
for key in VAR:
    for k in sb.OFFSETS:
        nav, tr, nst, _ = ns['simulate'](dates, Cx, Ox, Hx, Lx, None, RK[key], e, sig2[k], NHOLD, ('trail', .20), False, True, cash_rate=0.06)
        st_, y = sb.stats(nav); rows2.append({'portfolio': key, 'offset': k, **st_, 'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan})
    sb.log('live', key, f'{time.time()-t0:.0f}s')
S2 = pd.DataFrame(rows2).groupby('portfolio', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean')).reset_index()
L += ['', '## On the live exits (weekly SuperTrend + two-step gold)', '', '| Portfolio | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | win rate |', '|---|---|---|---|---|---|---|---|']
L += [f"| {r.portfolio} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {p(r.win)} |" for r in S2.itertuples()]
open(os.path.join(sb.RES, 'ipo_summary' + TAG + '.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L[-6:]))
