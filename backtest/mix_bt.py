#!/usr/bin/env python3
"""Mostly mid caps + a few small caps. Breadth rule (under 40% of top-500 above 200-DMA -> 50%), checked daily; 4 rebalance days;
cash 6%; after tax. Split portfolios = two sleeves (e.g. 70% in MID 7, 30% in SMALL 3), each run on its own, not rebalanced between."""
import os, sys, json, itertools, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
B = rb.breadth(A, H, Lo, TV); bear = rb.signals(B, I, None)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
rk = json.load(open(os.path.join(sb.DATA, 'ranks_v1.json'))); ranks = {u: {int(d): v for d, v in x.items()} for u, x in rk.items()}
rp = os.path.join(sb.DATA, 'ranks_v2.json')
if os.path.exists(rp): ranks.update({u: {int(d): v for d, v in x.items()} for u, x in json.load(open(rp)).items()})
else:
    F = core.features(A, TV, I); start = int(np.searchsorted(dates.values, (sb.TRADE_FROM - pd.Timedelta(days=10)).to_datetime64())); new = {}
    for u, P in {'small': {'min_turnover_cr': 5, 'size_rank': [251, 500]}, 'midup': {'min_turnover_cr': 5, 'size_rank': [101, 350]}}.items():
        new[u] = {d: [ci[x] for x in core.momentum_scores(F, dates[d], c, P).index[:60]] for d in range(start, len(dates))}
    json.dump(new, open(rp, 'w')); ranks.update(new); del F
sb.log('ranks ready', time.time() - t0)
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
mk = pd.Series(range(len(dates)), index=dates)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
MIX = {'MID 10': [('mid', 10, 1.0)], '9 mid + 1 small': [('mid', 9, .9), ('small', 1, .1)], '8 mid + 2 small': [('mid', 8, .8), ('small', 2, .2)],
       '7 mid + 3 small': [('mid', 7, .7), ('small', 3, .3)], 'mid + upper small 10 (rank 101-350)': [('midup', 10, 1.0)], 'MID+SMALL 10 (rank 101-500)': [('midsmall', 10, 1.0)]}
rows = []
for (name, sleeves), stop, k in itertools.product(MIX.items(), [None, ('trail', .15), ('trail', .20)], sb.OFFSETS):
    sig = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch
    nav = None; ns = 0
    for u, N, w in sleeves:
        n_, tr, s_, _ = sb.simulate(dates, Cx, Ox, Hx, Lx, None, ranks[u], e, sig, N, stop, False, True, cash_rate=0.06)
        nav = n_ * w if nav is None else nav + n_ * w; ns += s_
    st, _ = sb.stats(nav)
    rows.append({'mix': name, 'stop': 'none' if stop is None else f'trail {int(stop[1]*100)}%', 'offset': k, **st, 'stops': ns})
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'mix_runs.csv'), index=False)
S = R.groupby(['mix', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), stops=('stops', 'mean')).reset_index()
p = lambda x: f'{100*x:.1f}'
L = ['# Mostly mid + a few small (breadth rule daily, after tax, cash 6%, avg of 4 rebalance days)', '',
     '| Mix | Stop | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Stops |', '|---|---|---|---|---|---|---|---|---|']
L += [f"| {r['mix']} | {r['stop']} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {p(r['a'])} | {p(r['b'])} | {int(r['stops'])} |" for _, r in S.iterrows()]
open(os.path.join(sb.RES, 'mix_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
