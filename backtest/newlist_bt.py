"""🆕 NEW LISTINGS 10 sleeve (PARESH 17 Dec 2026: "NSE Ltd gave me 45%. We shouldn't ignore such shares. Test it and get it in
our final list").

A separate book that holds ONLY young listings (between MIN_AGE and 250 trading days since listing, i.e. before MID 10 /
GROWTH 10 can see them), ranked like ipo_bt.py: return since day 5 after listing (at most 6 months) / volatility since
listing, all sizes, price >= 50, >= Rs 10 Cr/day, above its 50-day (or since-listing) average, within 25% of the high
since listing, not in the top 10% most volatile. Variants: listed 1, 2 or 3 months+; and a STRONG version (close above
the listing-day high and within 10% of the high since listing, like the app's 💪 strong new listing tag).
Live exits: weekly SuperTrend(10,3) flip, two-step breadth gold (same as MID 10), monthly rebalance, hold while top 20,
0.3% cost, after tax, delisted included, 4 start days. Empty slots sit in cash (6%/yr) or gold when breadth is weak.
Then the sleeve next to the real 50/50 core (backtest/results/crashtest_nav.csv): 45/45/10 and 42.5/42.5/15, monthly
re-weighted, vs the 50/50 alone. NSE-listed stocks only (no BSE price history before 2025 in this data).
"""
import os, sys, time, inspect
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I); R = c['rule']
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
Cf = F['C']; C = Cf.to_numpy(); Hn = H.to_numpy()
nD, nS = A.shape
first = A.notna().to_numpy().argmax(axis=0); has = A.notna().to_numpy().any(axis=0)
first = np.where(has, first, nD)
listed_late = first > 5
list_hi = np.array([Hn[first[j], j] if first[j] < nD else np.nan for j in range(nS)])
r = Cf.pct_change(fill_method=None)
vol_short = (r.rolling(252, min_periods=20).std() * np.sqrt(252)).to_numpy()
hi_since = Cf.rolling(252, min_periods=1).max().to_numpy()
ma_short = Cf.rolling(50, min_periods=15).mean().to_numpy()
adv = F['adv'].to_numpy(); FLOOR = 10 * 1e7
sb.log('new listings in data', int(listed_late.sum()), f'{time.time()-t0:.0f}s')

def ranks(d, min_age, strong):
    t = dates[d]
    base = (F['C'].loc[t] >= R['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (F['adv'].loc[t] >= FLOOR)
    vcut = F['vol'].loc[t][base].quantile(R['max_vol_quantile'])
    age = d - first
    ok = listed_late & (age >= min_age) & (age < 250) & (C[d] >= R['min_price']) & (adv[d] >= FLOOR) & np.isfinite(vol_short[d])
    j = np.nonzero(ok)[0]
    if len(j) == 0: return []
    k0 = np.minimum(first[j] + 5, d - 15); k0 = np.maximum(k0, d - 126)
    ret = C[d, j] / C[k0, j] - 1; v = vol_short[d, j]
    good = np.isfinite(ret) & (C[d, j] > ma_short[d, j]) & (C[d, j] >= R['near_high'] * hi_since[d, j]) & (v <= vcut) & (ret > 0)
    if strong: good &= (C[d, j] > list_hi[j]) & (C[d, j] >= 0.9 * hi_since[d, j])
    sc = pd.Series(ret / v, index=j)[good].sort_values(ascending=False)
    return [int(x) for x in sc.index[:60]]

VAR = {'NEW 10, listed 1 month+': (21, False), 'NEW 10, listed 2 months+': (42, False), 'NEW 10, listed 3 months+': (63, False),
       'NEW 10 STRONG (above listing-day high), 1 month+': (21, True), 'NEW 10 STRONG, 2 months+': (42, True)}

# live exits: weekly SuperTrend(10,3) + two-step breadth gold (copied from ipo_bt.py)
Cf5, Hf, Lf = A.ffill(limit=5), H.ffill(limit=5), Lo.ffill(limit=5)
wkey = dates.to_period('W-FRI'); last_day = pd.Series(range(nD), index=dates).groupby(wkey).max()
Wc = Cf5.groupby(wkey).last(); Wh = Hf.groupby(wkey).max(); Wl = Lf.groupby(wkey).min(); pc = Wc.shift(1)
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
src = inspect.getsource(sb.simulate)
src = src.replace('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]')
src = src.replace("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:")
assert 'GROW[d]' in src and 'STDOWN[d, j]' in src
ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN); exec(src, ns)
mk = pd.Series(range(nD), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | chg for k in sb.OFFSETS}
alld = [d for d in sorted(set().union(*SIG.values())) if dates[d] >= pd.Timestamp('2014-12-15')]
RK = {k: {} for k in VAR}; cnt = {k: [] for k in VAR}
for d in alld:
    for k, (ma, st) in VAR.items():
        RK[k][d] = ranks(d, ma, st); cnt[k].append(min(10, len(RK[k][d])))
sb.log('ranked', len(alld), 'days', f'{time.time()-t0:.0f}s')

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
core_nav = pd.read_csv(os.path.join(sb.RES, 'crashtest_nav.csv'), index_col=0, parse_dates=True)
def blend(parts, w):
    """Monthly re-weighted mix of daily NAV series (each already after its own tax)."""
    X = pd.concat(parts, axis=1).dropna(); X = X / X.iloc[0]; rr = X.pct_change().fillna(0).to_numpy()
    out = np.empty(len(X)); val = np.array(w, float); mon = X.index.month
    for i in range(len(X)):
        if i: val = val * (1 + rr[i])
        if i and mon[i] != mon[i - 1]: val = val.sum() * np.array(w, float)
        out[i] = val.sum()
    return pd.Series(out, index=X.index)

rows, navs, trades_all = [], {}, {}
for key in VAR:
    nl = []
    for k in sb.OFFSETS:
        nav, tr, _, _ = ns['simulate'](dates, Cx, Ox, Hx, Lx, None, RK[key], e, SIG[k], 10, ('trail', .20), False, True, cash_rate=0.06)
        nl.append(nav / nav.iloc[0])
        st, y = sb.stats(nav); rows.append({'book': key, 'offset': k, **st, 'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan, 'trades': len(tr)})
    navs[key] = pd.concat(nl, axis=1).mean(axis=1)
    sb.log('sim', key, f'{time.time()-t0:.0f}s')
S = pd.DataFrame(rows).groupby('book', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean'), n=('trades', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
cn = core_nav[['mid10', 'growth10']]
core50 = blend([cn.mid10, cn.growth10], [.5, .5]); cst, _ = sb.stats(core50)
L = [f'# 🆕 NEW LISTINGS 10 sleeve ({sb.TRADE_FROM.date()} to {dates[-1].date()}; after tax, live exits, avg of 4 start days)', '',
     f"NIFTY 500: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Real 50/50 core (MID 10 + GROWTH 10, monthly re-weighted): "
     f"{p(cst['cagr'])}%/yr, 2015-20 {p(cst['cagr_2015_20'])}, 2021-now {p(cst['cagr_2021_now'])}, worst fall {p(cst['maxdd'])}%, worst year {p(cst['worst_year'])}%", '',
     '## The sleeve alone', '', '| Book | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | win rate | trades | avg stocks held at rebalance |',
     '|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.book} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {p(r.win)} | {r.n:.0f} | {np.mean(cnt[r.book]):.1f} |" for r in S.itertuples()]
L += ['', '## Next to the 50/50 core (monthly re-weighted)', '', '| Mix | %/yr | 2015-20 | 2021-now | worst fall | worst year | vs 50/50 |', '|---|---|---|---|---|---|---|',
      f"| 50/50 core alone | {p(cst['cagr'])} | {p(cst['cagr_2015_20'])} | {p(cst['cagr_2021_now'])} | {p(cst['maxdd'])} | {p(cst['worst_year'])} | – |"]
mix = []
for key in VAR:
    for w in (.10, .15):
        m = blend([cn.mid10, cn.growth10, navs[key]], [(1 - w) / 2, (1 - w) / 2, w]); s_, _ = sb.stats(m)
        win = s_['cagr_2015_20'] > cst['cagr_2015_20'] and s_['cagr_2021_now'] > cst['cagr_2021_now'] and s_['maxdd'] >= cst['maxdd'] - 0.01
        mix.append((key, w, s_, win))
        L.append(f"| {100*(1-w)/2:.1f}/{100*(1-w)/2:.1f} + {100*w:.0f}% {key} | {p(s_['cagr'])} | {p(s_['cagr_2015_20'])} | {p(s_['cagr_2021_now'])} | {p(s_['maxdd'])} | {p(s_['worst_year'])} | {'PASS' if win else 'fail'} |")
# yearly returns of the best sleeve vs core
best = S.sort_values('cagr', ascending=False).iloc[0].book
yb = navs[best].resample('YE').last().pct_change(); yc = core50.resample('YE').last().pct_change()
L += ['', f'## Year by year: {best} vs 50/50 core', '', '| Year | sleeve | core |', '|---|---|---|']
L += [f"| {i.year} | {p(yb.get(i))} | {p(yc.get(i))} |" for i in yb.index[1:]]
# today's list
d = nD - 1
for key in ['NEW 10, listed 1 month+', 'NEW 10 STRONG (above listing-day high), 1 month+']:
    L.append(''); L.append(f"Today's {key} ({dates[d].date()}): " + ', '.join(f"{cols[j]} ({d - first[j]}d)" for j in ranks(d, *VAR[key])[:10]))
L += ['', 'PASS = higher %/yr in BOTH 2015-20 and 2021-now and worst fall no more than 1 pt deeper than the 50/50 core. '
      'NSE-listed stocks only: BSE-only listings like NSE Ltd have no long price history here.']
open(os.path.join(sb.RES, 'newlist_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
pd.DataFrame(navs).to_csv(os.path.join(sb.RES, 'newlist_nav.csv'))
sb.log('done', f'{time.time()-t0:.0f}s')
