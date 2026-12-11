"""MID 10 + recent IPOs (PARESH 29 Nov 2026).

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

# 30 Nov 2026 rerun (PARESH: 'NSE has a great chart, why not top 20'): env IPO_UNIV = mid (MID 10) or all (MOMENTUM 20, all sizes),
# IPO_AGES = listing ages in trading days to test (42 = 2 months).
UK = os.environ.get('IPO_UNIV', 'mid'); UNI = {'mid': sb.UNIV['mid'], 'all': {'min_turnover_cr': 10}}[UK]
NHOLD = 10 if UK == 'mid' else 20; FLOOR = UNI['min_turnover_cr'] * 1e7; SR = UNI.get('size_rank')
AGES = [int(x) for x in os.environ.get('IPO_AGES', '42,63,126').split(',')]
STRONG = [int(x) for x in os.environ.get('IPO_STRONG_AGES', '').split(',') if x]   # 11 Dec 2026: 'strong listing' early entry
TAG = ('' if UK == 'mid' and AGES == [63, 126] else f'_{UK}') + ('_strong' if STRONG else '')
Hn = H.to_numpy(); lst_hi = Hn[np.minimum(first, len(dates) - 1), np.arange(len(cols))]   # listing-day high
r6all = (Cf / Cf.shift(126) - 1).to_numpy()

def scores(d, min_age):
    t = dates[d]
    strong = False
    if isinstance(min_age, tuple): min_age, strong = min_age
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
    ok = np.isfinite(ret) & (C[d, j] > ma_short[d, j])
    if strong and min_age < 126:
        # young listings (< 6 months) only if: above listing-day high, within 10% of high since listing,
        # and return since day 5 beats 80% of regular stocks' 6-month return (high RS)
        young = (d - first[j]) < 126
        rs_cut = np.nanpercentile(r6all[d][base.to_numpy()], 80)
        good = (C[d, j] > lst_hi[j]) & (C[d, j] >= 0.9 * hi_since[d, j]) & (ret >= rs_cut)
        ok = ok & (~young | good) & (C[d, j] >= R['near_high'] * hi_since[d, j]) & (v <= F['vol'].loc[t][base].quantile(R['max_vol_quantile']))
    # size rank among regular eligible + IPOs
    pool = pd.concat([F['adv'].loc[t][base], pd.Series(adv[d, j], index=[cols[q] for q in j])])
    rk = pool.rank(ascending=False, method='first')
    xi = pd.Series(ret / v, index=[cols[q] for q in j])   # same units as r6m/vol
    zi = (xi - x6.mean()) / x6.std()
    zi = zi[ok & (rk.reindex(zi.index).between(*SR).to_numpy() if SR else True)]
    allz = pd.concat([reg, zi]).sort_values(ascending=False)
    return list(allz.index)

bear = rb.signals(rb.breadth(A, H, Lo, TV), I, None)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
mk = pd.Series(range(len(dates)), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch for k in sb.OFFSETS}
alld = [d for d in sorted(set().union(*SIG.values())) if dates[d] >= pd.Timestamp('2014-12-15')]

NM = 'MID 10' if UK == 'mid' else 'ALL-SIZE 20'
VAR = {f'{NM} (today: needs 1 year of prices)': None, **{f'{NM} + IPOs listed {a}+ trading days (~{a/21:.0f} months)': a for a in AGES},
       **{f'{NM} + STRONG IPOs from {a}+ days (~{a/21:.0f} mo), others 126+': (a, True) for a in STRONG}}
RK = {k: {} for k in VAR}; ipo_in_top10 = {k: [] for k in VAR}
for n_, d in enumerate(alld):
    for k, ma in VAR.items():
        lst = scores(d, ma)[:60]; RK[k][d] = [ci[s] for s in lst]
        if ma is not None: ipo_in_top10[k].append(sum(1 for s in lst[:NHOLD] if d - first[ci[s]] < 250 and listed_late[ci[s]]))
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')
# today's IPO candidates
d = len(dates) - 1; today = {}
for k, ma in VAR.items():
    if ma is None: continue
    lst = scores(d, ma)[:NHOLD]; today[k] = [(s, 'IPO' if d - first[ci[s]] < 250 and listed_late[ci[s]] else '') for s in lst]

# NSE Ltd (BSE-only, listed 24 Sep 2026): where would it rank today if the engine could see it? (prices: state/nse_ltd_bse.csv)
nse_note = []
try:
    X = pd.read_csv(os.path.join(HERE, '..', 'state', 'nse_ltd_bse.csv'), parse_dates=['date']).sort_values('date')
    px = X['close'].astype(float).to_numpy(); n = len(px); t = dates[-1]
    k0 = max(min(5, n - 1 - 20), n - 1 - 126); ret = px[-1] / px[k0] - 1
    rr = np.diff(px) / px[:-1]; v = rr.std(ddof=1) * np.sqrt(252) if len(rr) >= 40 else np.nan
    ma = px[-50:].mean() if n >= 20 else np.nan; hi = px.max(); advn = np.median(X['value_rs'].astype(float).to_numpy()[-20:])
    base = (F['C'].loc[t] >= R['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (F['adv'].loc[t] >= FLOOR)
    x6 = (F['r6m'].loc[t] / F['vol'].loc[t])[base]; zn = (ret / v - x6.mean()) / x6.std()
    vcut = F['vol'].loc[t][base].quantile(R['max_vol_quantile'])
    srank = int((F['adv'].loc[t][base] > advn).sum()) + 1
    reg = core.momentum_scores(F, t, c, UNI); pos = int((reg > zn).sum()) + 1
    nse_note = [f"NSE Ltd on {X['date'].iloc[-1].date()}: {n} trading days since listing, return since day 5 {100*ret:.1f}%, volatility {100*v:.0f}%/yr (cut {100*vcut:.0f}%),",
                f"score {zn:.2f} (top regular score {reg.iloc[0]:.2f}, #{NHOLD} {reg.iloc[min(NHOLD, len(reg)) - 1]:.2f}) -> would rank #{pos} of {len(reg) + 1};",
                f"traded value Rs {advn/1e7:.0f} Cr/day = size rank #{srank} (MID 10 takes 101-250); above 50-day avg: {px[-1] > ma}; within 25% of high: {px[-1] >= R['near_high'] * hi}."]
except Exception as ex: nse_note = [f'NSE Ltd check failed: {ex}']
print('\n'.join(nse_note))

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
rows = []
for key, stop in itertools.product(VAR, [None, ('trail', .20)]):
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
L = [f'# MID 10 + recent IPOs ({sb.TRADE_FROM.date()} to {dates[-1].date()}; after tax, delisted included, avg of 4 start days)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%", '',
     '| Portfolio | Stop | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | win rate |', '|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.portfolio} | {r.stop} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {p(r.win)} |" for r in S.itertuples()]
L += ['', 'Average number of IPO stocks in the top picks on signal days: ' + ', '.join(f"{k}: {np.mean(v):.2f}" for k, v in ipo_in_top10.items() if v), '']
L += nse_note + ['']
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
        if d not in RK[k]: RK[k][d] = [ci[s] for s in scores(d, ma)[:60]]
rows2 = []
for key in VAR:
    for k in sb.OFFSETS:
        nav, tr, nst, _ = ns['simulate'](dates, Cx, Ox, Hx, Lx, None, RK[key], e, sig2[k], NHOLD, ('trail', .20), False, True, cash_rate=0.06)
        st_, y = sb.stats(nav); yy = {yr: v for yr, v in zip(y.index.year, y.values)}
        rows2.append({'portfolio': key, 'offset': k, **st_, 'y2018': yy.get(2018, np.nan), 'y2022': yy.get(2022, np.nan), 'y2024': yy.get(2024, np.nan), 'y2025': yy.get(2025, np.nan), 'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan})
    sb.log('live', key, f'{time.time()-t0:.0f}s')
S2 = pd.DataFrame(rows2).groupby('portfolio', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean'),
        y18=('y2018', 'mean'), y22=('y2022', 'mean'), y24=('y2024', 'mean'), y25=('y2025', 'mean')).reset_index()
L += ['', '## On the live exits (weekly SuperTrend + two-step gold)', '', '| Portfolio | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | 2018 | 2022 | 2024 | 2025 | win rate |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.portfolio} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {p(r.y18)} | {p(r.y22)} | {p(r.y24)} | {p(r.y25)} | {p(r.win)} |" for r in S2.itertuples()]
open(os.path.join(sb.RES, 'ipo_summary' + TAG + '.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L[-8:]))
