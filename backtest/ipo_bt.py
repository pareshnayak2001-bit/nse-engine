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

def scores(d, min_age):
    t = dates[d]
    reg = core.momentum_scores(F, t, c, sb.UNIV['mid'])          # regular MID 10 ranking (unchanged)
    if min_age is None: return list(reg.index)
    # regular population (same eligibility as core) for size rank and z scale
    base = (F['C'].loc[t] >= R['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (F['adv'].loc[t] >= 5e7)
    x6 = (F['r6m'].loc[t] / F['vol'].loc[t])[base]; x12 = (F['r12m'].loc[t] / F['vol'].loc[t])[base]
    age = d - first
    ipo = listed_late & (age >= min_age) & (age < 250) & (C[d] >= R['min_price']) & (adv[d] >= 5e7) & np.isfinite(vol_short[d])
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
    zi = zi[ok & rk.reindex(zi.index).between(101, 250).to_numpy()]
    allz = pd.concat([reg, zi]).sort_values(ascending=False)
    return list(allz.index)

bear = rb.signals(rb.breadth(A, H, Lo, TV), I, None)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
mk = pd.Series(range(len(dates)), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch for k in sb.OFFSETS}
alld = [d for d in sorted(set().union(*SIG.values())) if dates[d] >= pd.Timestamp('2014-12-15')]

VAR = {'MID 10 (today: needs 1 year of prices)': None, 'MID 10 + IPOs listed 3+ months': 63, 'MID 10 + IPOs listed 6+ months': 126}
RK = {k: {} for k in VAR}; ipo_in_top10 = {k: [] for k in VAR}
for n_, d in enumerate(alld):
    for k, ma in VAR.items():
        lst = scores(d, ma)[:60]; RK[k][d] = [ci[s] for s in lst]
        if ma is not None: ipo_in_top10[k].append(sum(1 for s in lst[:10] if d - first[ci[s]] < 250 and listed_late[ci[s]]))
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')
# today's IPO candidates
d = len(dates) - 1; today = {}
for k, ma in VAR.items():
    if ma is None: continue
    lst = scores(d, ma)[:10]; today[k] = [(s, 'IPO' if d - first[ci[s]] < 250 and listed_late[ci[s]] else '') for s in lst]

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
rows = []
for key, stop in itertools.product(VAR, [None, ('trail', .20)]):
    for k in sb.OFFSETS:
        nav, tr, ns, tax = sb.simulate(dates, Cx, Ox, Hx, Lx, None, RK[key], e, SIG[k], 10, stop, False, True, cash_rate=0.06)
        st, y = sb.stats(nav)
        rows.append({'portfolio': key, 'stop': 'none' if stop is None else 'trail 20%', 'offset': k, **st,
                     'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan})
    sb.log(key, stop, f'{time.time()-t0:.0f}s')
Rr = pd.DataFrame(rows); Rr.to_csv(os.path.join(sb.RES, 'ipo_runs.csv'), index=False)
S = Rr.groupby(['portfolio', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# MID 10 + recent IPOs ({sb.TRADE_FROM.date()} to {dates[-1].date()}; after tax, delisted included, avg of 4 start days)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%", '',
     '| Portfolio | Stop | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | win rate |', '|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.portfolio} | {r.stop} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {p(r.win)} |" for r in S.itertuples()]
L += ['', 'Average number of IPO stocks in the top 10 on signal days: ' + ', '.join(f"{k}: {np.mean(v):.2f}" for k, v in ipo_in_top10.items() if v), '']
for k, v in today.items(): L.append(f"Today's top 10, {k}: " + ', '.join(s + (' (IPO)' if f else '') for s, f in v))
open(os.path.join(sb.RES, 'ipo_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
