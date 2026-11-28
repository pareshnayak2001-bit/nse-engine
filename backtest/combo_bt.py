#!/usr/bin/env python3
"""MID 10 final check: trailing stop x market rule, acted on daily (exposure change -> re-rank), 4 rebalance days, cash 6%/yr, after tax."""
import os, sys, json, itertools, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb, regime_bt as rb
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
B = rb.breadth(A, H, Lo, TV); bear = rb.signals(B, I, None)
rk = json.load(open(os.path.join(sb.DATA, 'ranks_v1.json'))); ranks = {u: {int(d): v for d, v in x.items()} for u, x in rk.items()}
dates = A.index; Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
mk = pd.Series(range(len(dates)), index=dates)
rows = []
for (pname, u, N), rule, stop, k in itertools.product([('MID 10', 'mid', 10), ('MID 20', 'mid', 20), ('MID+SMALL 20', 'midsmall', 20)],
        ['none', 'nifty200', 'br200_40', 'faber_10m', 'nhnl'], [None, ('trail', .15), ('trail', .20)], sb.OFFSETS):
    monthly = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values)
    if rule == 'none': e = np.ones(len(dates)); sig = monthly
    else:
        b = bear[rule].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
        sig = monthly | set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
    nav, tr, ns, tax = sb.simulate(dates, Cx, Ox, Hx, Lx, None, ranks[u], e, sig, N, stop, False, True, cash_rate=0.06)
    st, _ = sb.stats(nav)
    rows.append({'portfolio': pname, 'market_rule': rule + ('' if rule == 'none' else ' -> 50%'), 'stop': 'none' if stop is None else f'trail {int(stop[1]*100)}%', 'offset': k, **st,
                 'win_rate': np.mean(np.array(tr) > 0), 'stops': ns})
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'combo_runs.csv'), index=False)
S = R.groupby(['portfolio', 'market_rule', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cagr_min=('cagr', 'min'), cagr_max=('cagr', 'max'), maxdd=('maxdd', 'mean'),
        maxdd_worst=('maxdd', 'min'), worst_year=('worst_year', 'mean'), c1520=('cagr_2015_20', 'mean'), c21=('cagr_2021_now', 'mean'), stops=('stops', 'mean')).reset_index()
S.to_csv(os.path.join(sb.RES, 'combo_summary.csv'), index=False)
p = lambda x: f'{100*x:.1f}'
L = ['# MID 10 / MID 20 / MID+SMALL 20: trailing stop x market rule (after tax, cash 6%, average of 4 rebalance days)', '',
     '| Portfolio | Market rule (checked daily) | Stop | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Stops |', '|---|---|---|---|---|---|---|---|---|---|']
for _, r in S.iterrows():
    L.append(f"| {r['portfolio']} | {r['market_rule']} | {r['stop']} | {p(r['cagr'])} | {p(r['cagr_min'])}–{p(r['cagr_max'])} | {p(r['maxdd'])} / {p(r['maxdd_worst'])} | {p(r['worst_year'])} | {p(r['c1520'])} | {p(r['c21'])} | {int(r['stops'])} |")
open(os.path.join(sb.RES, 'combo_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
