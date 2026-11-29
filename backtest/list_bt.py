"""Momentum on NSE index lists (PARESH's uploaded constituent files, 27 Nov 2026).

Same harness as quality_bt.py: Calm Trend momentum ranking, top 10, breadth rule (50% when <40% of stocks are above
their 200-day average), monthly rebalance averaged over 4 start days, 0.3% cost per side, after tax, delisted stocks
included, cash earns 6%. Only change: a stock may be bought only if it is in TODAY's index list.

WARNING: today's lists know the future (stocks that did well got added, losers got dropped), so every list result is
biased upward. 'MID 10 limited to today's lists' measures how big that bias is.
"""
import os, sys, json, time, itertools, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
LISTS = {os.path.basename(f)[:-4]: [l.strip() for l in open(f) if l.strip()] for f in sorted(glob.glob(os.path.join(HERE, 'lists', '*.txt')))}
LISTS['ALL-13-LISTS'] = sorted(set().union(*LISTS.values()))
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
for k, v in LISTS.items():
    miss = [s for s in v if s not in ci]
    sb.log(k, len(v), 'not in price data:', len(miss), miss[:15])
SETS = {k: set(v) for k, v in LISTS.items()}

bear = rb.signals(rb.breadth(A, H, Lo, TV), I, None)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
mk = pd.Series(range(len(dates)), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch for k in sb.OFFSETS}
alld = [d for d in sorted(set().union(*SIG.values())) if dates[d] >= pd.Timestamp('2014-12-15')]

RK = {k: {} for k in LISTS}
rp1 = os.path.join(sb.DATA, 'ranks_v1.json')
if os.path.exists(rp1): RK['mid10'] = {int(d): v for d, v in json.load(open(rp1))['mid'].items()}
else: RK['mid10'] = {d: [ci[x] for x in core.momentum_scores(F, dates[d], c, sb.UNIV['mid']).index[:60]] for d in alld}
U = SETS['ALL-13-LISTS']
RK['mid10_inlists'] = {d: [j for j in v if cols[j] in U] for d, v in RK['mid10'].items()}
for n_, d in enumerate(alld):
    calm = core.momentum_scores(F, dates[d], c, {'min_turnover_cr': 5})
    for k, S in SETS.items(): RK[k][d] = [ci[x] for x in calm.index if x in S][:60]
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
NAMES = {'mid10': 'MID 10 (live rule, all mid caps)', 'mid10_inlists': "MID 10 limited to today's lists (bias check)"}
RUNS = ['mid10', 'mid10_inlists', 'ALL-13-LISTS'] + [k for k in LISTS if k != 'ALL-13-LISTS']
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
rows = [{'portfolio': 'NIFTY 500 index (price, no tax)', 'stop': '', 'offset': 'all', **bst}]
for key, stop in itertools.product(RUNS, [None, ('trail', .20)]):
    for k in sb.OFFSETS:
        nav, tr, ns, tax = sb.simulate(dates, Cx, Ox, Hx, Lx, None, RK[key], e, SIG[k], 10, stop, False, True, cash_rate=0.06)
        st, y = sb.stats(nav)
        rows.append({'portfolio': NAMES.get(key, key + ', top 10'), 'stop': 'none' if stop is None else 'trail 20%', 'offset': k, **st,
                     'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan, 'trades': len(tr)})
    sb.log(key, stop, f'{time.time()-t0:.0f}s')
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'list_runs.csv'), index=False)
S = R[R['offset'] != 'all'].groupby(['portfolio', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean')).reset_index()
S.to_csv(os.path.join(sb.RES, 'list_summary.csv'), index=False)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Momentum on index lists ({sb.TRADE_FROM.date()} to {dates[-1].date()}; after tax, delisted included, avg of 4 rebalance days)', '',
     "Lists are today's (27 Nov 2026) members, so list results are biased upward. Compare with the bias-check row.", '',
     '| Portfolio | Stop | %/yr | worst start | 2015-20 | 2021-now | worst fall | worst year | win rate |', '|---|---|---|---|---|---|---|---|---|',
     f"| NIFTY 500 index | | {p(bst['cagr'])} | | {p(bst.get('cagr_2015_20'))} | {p(bst.get('cagr_2021_now'))} | {p(bst['maxdd'])} | {p(bst.get('worst_year'))} | |"]
L += [f"| {r.portfolio} | {r.stop} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} | {p(r.wy)} | {p(r.win)} |" for r in S.itertuples()]
open(os.path.join(sb.RES, 'list_summary.md'), 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
