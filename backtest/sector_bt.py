#!/usr/bin/env python3
"""Group / sector leadership on top of MID 10 (breadth rule daily, 20% trailing stop, 4 rebalance days, cash 6%, after tax).
Sector = NSE 'Industry' from the NIFTY Total Market list (today's ~750 constituents; other stocks = 'Unknown', neutral).
Sector strength each day = median 6-month return of its liquid stocks (500 most traded, >= 3 stocks in the sector).
Variants: base; LEAD = only stocks in the top-third sectors; LEAD50 = top-half sectors; BLEND = 70% momentum rank + 30% sector rank;
CAP3 / CAP2 = at most 3 / 2 stocks per sector; LEAD+CAP3."""
import os, sys, io, json, itertools, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
B = rb.breadth(A, H, Lo, TV); bear = rb.signals(B, I, None)
dates = A.index; cols = list(A.columns)
sec = {}
for url in ['https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv', 'https://www.niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv',
            'https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv', 'https://nsearchives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv']:
    try:
        raw = core.http_get(url, tries=3)
        if not raw: continue
        x = pd.read_csv(io.BytesIO(raw)); x.columns = [k.strip() for k in x.columns]
        for _, r in x.iterrows(): sec.setdefault(str(r['Symbol']).strip(), str(r['Industry']).strip())
        sb.log('sectors from', url, len(x))
    except Exception as e: sb.log('sector list failed', url, e)
sb.log('symbols with a sector', len(sec), 'sectors', len(set(sec.values())))
secs = np.array([sec.get(s, 'Unknown') for s in cols])
Cf = A.ffill(limit=5); r6 = (Cf / Cf.shift(126) - 1).to_numpy()
adv = TV.rolling(20, min_periods=15).median(); n = Cf.notna().rolling(260, min_periods=1).sum()
top = (adv.where((n >= 200) & (Cf >= 20)).rank(axis=1, ascending=False) <= 500).to_numpy()
uniq = [s for s in sorted(set(secs)) if s != 'Unknown']
SS = np.full((len(dates), len(uniq)), np.nan)
for k, s in enumerate(uniq):
    m = (secs == s)
    v = np.where(top[:, m], r6[:, m], np.nan)
    cnt = np.sum(~np.isnan(v), axis=1)
    with np.errstate(all='ignore'): med = np.nanmedian(v, axis=1)
    SS[:, k] = np.where(cnt >= 3, med, np.nan)
SR = pd.DataFrame(SS, index=dates, columns=uniq).rank(axis=1, pct=True)   # 1 = strongest sector
sidx = {s: i for i, s in enumerate(uniq)}
srank = lambda d, j: (SR.iat[d, sidx[secs[j]]] if secs[j] in sidx else np.nan)
rk = json.load(open(os.path.join(sb.DATA, 'ranks_v1.json'))); base = {int(d): v for d, v in rk['mid'].items()}
def variant(kind):
    out = {}
    for d, lst in base.items():
        if kind == 'base': out[d] = lst; continue
        s_ = [srank(d, j) for j in lst]
        if kind in ('lead', 'lead50', 'lead_cap3'):
            q = 2 / 3 if kind != 'lead50' else 0.5
            keep = [j for j, v in zip(lst, s_) if (np.isnan(v) or v >= q)]   # unknown sector = allowed
            lst2 = keep
        elif kind == 'blend':
            m = np.linspace(1, 0, len(lst)) if len(lst) > 1 else np.ones(len(lst))
            sc = [0.7 * a + 0.3 * (0.5 if np.isnan(v) else v) for a, v in zip(m, s_)]
            lst2 = [j for _, j in sorted(zip(sc, lst), key=lambda z: -z[0])]
        else: lst2 = lst
        if kind in ('cap3', 'cap2', 'lead_cap3'):
            cap = 2 if kind == 'cap2' else 3; cnt = {}; l3 = []
            for j in lst2:
                g = secs[j]
                if g != 'Unknown' and cnt.get(g, 0) >= cap: continue
                cnt[g] = cnt.get(g, 0) + 1; l3.append(j)
            lst2 = l3
        out[d] = lst2
    return out
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
mk = pd.Series(range(len(dates)), index=dates)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
rows = []
for kind, stop, k in itertools.product(['base', 'lead', 'lead50', 'blend', 'cap3', 'cap2', 'lead_cap3'], [None, ('trail', .20)], sb.OFFSETS):
    R_ = variant(kind) if k == 0 or kind not in globals().get('_cache', {}) else None
    _cache = globals().setdefault('_cache', {}); _cache.setdefault(kind, R_ or _cache.get(kind)); R_ = _cache[kind]
    sig = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch
    nav, tr, ns, _ = sb.simulate(dates, Cx, Ox, Hx, Lx, None, R_, e, sig, 10, stop, False, True, cash_rate=0.06)
    st, _ = sb.stats(nav)
    rows.append({'variant': kind, 'stop': 'none' if stop is None else 'trail 20%', 'offset': k, **st, 'win_rate': np.mean(np.array(tr) > 0), 'stops': ns})
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'sector_runs.csv'), index=False)
S = R.groupby(['variant', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean')).reset_index()
p = lambda x: f'{100*x:.1f}'
names = {'base': 'MID 10 (no sector rule)', 'lead': 'Only top-third sectors', 'lead50': 'Only top-half sectors', 'blend': '70% momentum + 30% sector strength',
         'cap3': 'Max 3 per sector', 'cap2': 'Max 2 per sector', 'lead_cap3': 'Top-third sectors + max 3 per sector'}
L = [f'# Sector leadership on MID 10 (breadth rule daily, after tax, cash 6%, avg of 4 rebalance days). Sectors known for {len(sec)} symbols (today\'s NIFTY Total Market).', '',
     '| Variant | Stop | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Win rate % |', '|---|---|---|---|---|---|---|---|---|']
L += [f"| {names[r['variant']]} | {r['stop']} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {p(r['a'])} | {p(r['b'])} | {p(r['win'])} |" for _, r in S.iterrows()]
last = SR.dropna(how='all').iloc[-1].sort_values(ascending=False)
L += ['', 'Strongest sectors now (6-month median return rank): ' + ', '.join(last.index[:8]), 'Weakest: ' + ', '.join(last.index[-5:])]
open(os.path.join(sb.RES, 'sector_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
