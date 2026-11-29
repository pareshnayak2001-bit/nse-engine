#!/usr/bin/env python3
"""'Don't chase' (rubber-band extension) entry rule on MID 10 (breadth rule daily, after tax, cash 6%, 4 rebalance days, delisted included).
A new buy is skipped when the stock is more than X% above its 20-week EMA (weekly closes, last completed week), X = 10/15/20/25/30,
or when it rose more than 80% in under 4 months (close / lowest close of the last 84 trading days > 1.8).
Skipped stocks go to the next-ranked stock ('next') or the slot waits in cash until the next rebalance ('cash').
Holdings are never sold by the rule (it only affects new buys), as in the colleague's method."""
import os, sys, json, itertools, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb, regime_bt as rb
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
B = rb.breadth(A, H, Lo, TV); bear = rb.signals(B, I, None)
dates = A.index; cols = list(A.columns)
Cf = A.ffill(limit=5)
wk = Cf.resample('W-FRI').last()
ema = wk.ewm(span=20, adjust=False, min_periods=20).mean()
ema.index = ema.index + pd.Timedelta(days=1)                      # usable from the Saturday after the week closes
E20 = ema.reindex(dates.union(ema.index)).ffill().reindex(dates)
EXT = (Cf / E20 - 1).to_numpy()                                    # % above the 20-week EMA
SURGE = (Cf / Cf.rolling(84, min_periods=60).min() - 1).to_numpy() # rise from the 4-month low
rk = json.load(open(os.path.join(sb.DATA, 'ranks_v1.json'))); base = {int(d): v for d, v in rk['mid'].items()}
def rule(kind):
    if kind == 'base': return None
    if kind == 'ema20_surge80': return lambda d: set(j for j in base.get(d, []) if EXT[d, j] > 0.2 or SURGE[d, j] > 0.8)
    if kind.startswith('ema'):
        x = int(kind[3:]) / 100
        return lambda d: set(j for j in base.get(d, []) if EXT[d, j] > x)
    if kind == 'surge80': return lambda d: set(j for j in base.get(d, []) if SURGE[d, j] > 0.8)
    if kind == 'ema20_surge80': return lambda d: set(j for j in base.get(d, []) if EXT[d, j] > 0.2 or SURGE[d, j] > 0.8)
# how often the top-10 candidates are extended
top10 = [(d, j) for d, l in base.items() if dates[d] >= sb.TRADE_FROM for j in l[:10]]
ext = np.array([EXT[d, j] for d, j in top10]); sur = np.array([SURGE[d, j] for d, j in top10])
share = {x: np.nanmean(ext > x / 100) for x in [10, 15, 20, 25, 30]}; share_s = np.nanmean(sur > 0.8)
sb.log('median extension of top-10 picks', np.nanmedian(ext), share, 'surge80', share_s)
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
mk = pd.Series(range(len(dates)), index=dates)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
VARS = [('base', 'next'), ('ema10', 'next'), ('ema15', 'next'), ('ema20', 'next'), ('ema25', 'next'), ('ema30', 'next'),
        ('surge80', 'next'), ('ema20_surge80', 'next'), ('ema15', 'cash'), ('ema20', 'cash'), ('surge80', 'cash')]
rows = []; navs = {}
for (kind, mode), stop, k in itertools.product(VARS, [('trail', .20), None], sb.OFFSETS):
    sig = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch
    nav, tr, ns, _ = sb.simulate(dates, Cx, Ox, Hx, Lx, None, base, e, sig, 10, stop, False, True, cash_rate=0.06, block=rule(kind), block_mode=mode)
    st, y = sb.stats(nav)
    rows.append({'variant': kind, 'mode': mode, 'stop': 'none' if stop is None else 'trail 20%', 'offset': k, **st, 'win_rate': np.mean(np.array(tr) > 0),
                 'avg_trade': np.mean(tr), 'trades': len(tr), 'stops': ns})
    if k == 0 and stop is not None: navs[f'{kind}|{mode}'] = y
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'antichase_runs.csv'), index=False)
pd.DataFrame(navs).to_csv(os.path.join(sb.RES, 'antichase_yearly_offset0.csv'))
S = R.groupby(['variant', 'mode', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean'), avg=('avg_trade', 'mean'), n=('trades', 'mean')).reset_index()
p = lambda x: f'{100*x:.1f}'
names = {'base': 'MID 10 (no anti-chase rule)', 'ema10': 'Skip if >10% above 20-week EMA', 'ema15': 'Skip if >15% above 20-week EMA', 'ema20': 'Skip if >20% above 20-week EMA',
         'ema25': 'Skip if >25% above 20-week EMA', 'ema30': 'Skip if >30% above 20-week EMA', 'surge80': 'Skip if up >80% in 4 months', 'ema20_surge80': '>20% above EMA or >80% in 4 months'}
L = ['# Anti-chase entry rule on MID 10 (breadth rule daily, after tax, cash 6%, delisted included, avg of 4 rebalance days)', '',
     f'Top-10 candidates since 2015: median {p(np.nanmedian(ext))}% above the 20-week EMA. Share above 10/15/20/25/30%: ' + ' / '.join(p(share[x]) for x in [10, 15, 20, 25, 30]) + f' %. Up >80% in 4 months: {p(share_s)} %.', '',
     '| Variant | Skipped stock | Stop | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Win rate % | Avg trade % | Trades |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {names[r['variant']]} | {'next ranked' if r['mode']=='next' else 'cash'} | {r['stop']} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {p(r['a'])} | {p(r['b'])} | {p(r['win'])} | {p(r['avg'])} | {r['n']:.0f} |" for _, r in S.iterrows()]
d = max(base); L += ['', f'Latest ranked day {dates[d].date()}: top 10 with % above 20-week EMA / 4-month rise: ' + ', '.join(f'{cols[j]} {p(EXT[d, j])}/{p(SURGE[d, j])}' for j in base[d][:10])]
open(os.path.join(sb.RES, 'antichase_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
