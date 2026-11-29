#!/usr/bin/env python3
"""Two ideas tested against the live MID 10 (mid caps 101-250, top 10, 20% trailing stop, breadth rule daily, after tax, cash 6%,
delisted stocks included, average of 4 rebalance days, trading from 2015). Same simulator as the earlier stop / anti-chase tests.

A) Regime switch: what to do when under 40% of the 500 most-traded stocks are above their 200-day average.
   now: 50% stocks + 50% cash.  Variants: 25% / 0% stocks, a two-step rule (<40% -> 50%, <25% -> 0%),
   and the same with GOLD (GOLDBEES, else gold in rupees) instead of cash for the part not in stocks.
B) Results-day gap-up scanner. NSE has no free history of results dates, so the event is the price/volume footprint of a strong
   result: opens >= 3% above yesterday's close, closes >= 5% up in the top half of its range, on >= 3x its 50-day median traded value.
   (Nov 2026 check below: how many such gaps came within 2 days of a results filing.)
   B1 stand-alone: buy at the next close (mid+small 101-500, >= Rs 5 Cr/day, price >= 50), 10 slots, exit on a 20% trailing stop
      and/or after 60 trading days; breadth rule = at most 5 slots in weak markets.
   B2 overlay on MID 10: among the top-20 ranked stocks, ones with such a gap in the last 20 trading days are moved to the front.
   B3 50/50 mix of MID 10 and B1."""
import os, sys, json, glob, inspect, itertools, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb, regime_bt as rb, core
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load(); sb.log('panel', A.shape)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
mk = pd.Series(range(len(dates)), index=dates)
start = int(np.searchsorted(dates.values, sb.TRADE_FROM.to_datetime64()))

# ranks (MID universe, same as the live engine); cached in bt_data
rp = os.path.join(sb.DATA, 'ranks_v1.json')
if os.path.exists(rp): base = {int(d): v for d, v in json.load(open(rp))['mid'].items()}
else:
    F = core.features(A, TV, I); base = {}
    s0 = int(np.searchsorted(dates.values, (sb.TRADE_FROM - pd.Timedelta(days=10)).to_datetime64()))
    for d in range(s0, len(dates)):
        base[d] = [ci[x] for x in core.momentum_scores(F, dates[d], c, sb.UNIV['mid']).index[:60]]
    json.dump({'mid': base}, open(rp, 'w')); del F
sb.log('ranks', len(base), f'{time.time()-t0:.0f}s')

B = rb.breadth(A, H, Lo, TV); br = B['br200'].reindex(dates)

# gold in rupees: GOLDBEES (yfinance), else COMEX gold x USD/INR
def gold():
    p = os.path.join(sb.DATA, 'gold.csv')
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < 86400 * 3: return pd.read_csv(p, index_col=0, parse_dates=True)['gold']
    import yfinance as yf
    g = None
    try:
        y = yf.download('GOLDBEES.NS', start='2012-01-01', auto_adjust=True, progress=False)['Close'].squeeze()
        if len(y) > 2000: g = y; sb.log('gold: GOLDBEES', len(y))
    except Exception as e: sb.log('goldbees failed', e)
    if g is None:
        a = yf.download('GC=F', start='2012-01-01', auto_adjust=True, progress=False)['Close'].squeeze()
        b = yf.download('INR=X', start='2012-01-01', auto_adjust=True, progress=False)['Close'].squeeze()
        g = (a * b.reindex(a.index).ffill()).dropna(); sb.log('gold: GC=F x INR', len(g))
    g.index = pd.to_datetime(g.index).tz_localize(None); g.name = 'gold'; g.to_frame().to_csv(p); return g
G = gold().reindex(dates).ffill()
gret = (G / G.shift(1)).fillna(1.0).to_numpy()
days = np.r_[0, np.diff(dates.values).astype('timedelta64[D]').astype(float)]
cash6 = 1.06 ** (days / 365.25)

# simulator copy whose idle cash grows by GROW[d] (6% a year, or gold on weak-market days)
src = inspect.getsource(sb.simulate).replace(
    'if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)',
    'if d > start and cash > 0: cash *= GROW[d]')
assert 'GROW[d]' in src
ns = dict(sb.__dict__); exec(src, ns); simulate = ns['simulate']
def run(ranks, e, grow, k, stop=('trail', .20)):
    ns['GROW'] = grow
    ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
    sig = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch
    nav, tr, nst, tax = simulate(dates, Cx, Ox, Hx, Lx, None, ranks, e, sig, 10, stop, False, True, cash_rate=0.06)
    return nav, tr

weak = (br < 40).fillna(False).to_numpy(); vweak = (br < 25).fillna(False).to_numpy()
REG = {'now: weak -> 50% stocks, 50% cash': (np.where(weak, .5, 1.), cash6),
       'weak -> 25% stocks, 75% cash': (np.where(weak, .25, 1.), cash6),
       'weak -> 0% stocks, all cash': (np.where(weak, 0., 1.), cash6),
       'two-step: <40% -> 50%, <25% -> 0% (cash)': (np.where(vweak, 0., np.where(weak, .5, 1.)), cash6),
       'weak -> 50% stocks, 50% GOLD': (np.where(weak, .5, 1.), np.where(weak, gret, cash6)),
       'weak -> 0% stocks, all GOLD': (np.where(weak, 0., 1.), np.where(weak, gret, cash6)),
       'two-step with GOLD': (np.where(vweak, 0., np.where(weak, .5, 1.)), np.where(weak, gret, cash6))}

# gap-up events
Cf = A.ffill(limit=5); prev = Cf.shift(1)
tvmed50 = TV.rolling(50, min_periods=30).median().shift(1)
adv20 = TV.rolling(20, min_periods=15).median()
nobs = Cf.notna().rolling(260, min_periods=1).sum()
size = adv20.where((nobs >= 200) & (Cf >= 20)).rank(axis=1, ascending=False)
rng = (H - Lo).replace(0, np.nan)
ev = (O >= prev * 1.03) & (A >= prev * 1.05) & ((A - Lo) / rng >= 0.5) & (TV >= 3 * tvmed50)
uni = (size >= 101) & (size <= 500) & (adv20 >= 5e7) & (A >= 50)
d200 = Cf.rolling(200, min_periods=180).mean()
EV = (ev & uni).to_numpy(); EVT = (ev & uni & (A > d200)).to_numpy()
VM = (TV / tvmed50).to_numpy()
sb.log('gap events since 2015', int(EV[start:].sum()), 'with uptrend', int(EVT[start:].sum()))

# Nov 2026 check vs collected results filings
check = ''
try:
    ann = pd.concat([pd.read_csv(f, dtype=str) for f in glob.glob(os.path.join(HERE, '..', 'collect', 'announcements', '*.csv'))])
    ann = ann[ann['category'].str.contains('results', na=False) | (ann['feed'] == 'Financial_Results')]
    ann['d'] = pd.to_datetime(ann['pub'].str[:11], format='%d-%b-%Y', errors='coerce')
    ad = ann.dropna(subset=['d']); first = ad['d'].min()
    hits = n = 0; EA = (ev & (size <= 1000)).to_numpy()
    for d in range(len(dates)):
        if dates[d] < first + pd.Timedelta(days=2): continue
        for j in np.nonzero(EA[d])[0]:
            n += 1; s = cols[j]
            hits += bool(((ad['symbol'] == s) & (ad['d'] >= dates[d] - pd.Timedelta(days=3)) & (ad['d'] <= dates[d])).any())
    check = f'Check {first.date()} to {dates[-1].date()}: {n} gap-ups (top-1000 stocks), {hits} ({100*hits/max(n,1):.0f}%) within 3 days after a results filing.'
except Exception as e: check = f'results-date check skipped: {e}'
sb.log(check)

def gap_sim(EVm, slots=10, trail=.20, max_hold=None, weak_slots=5, off=0):
    """Event portfolio. Signal at close d, buy at close d+1 with 1/slots of current value. off = skip the first `off` days (luck check)."""
    cash = sb.CAP; pos = {}; nav = np.empty(len(dates)); trades = []; fy_st = fy_lt = st_cf = lt_cf = 0.0; q = []; last = {}
    def sell(j, px, d):
        nonlocal cash, fy_st, fy_lt
        p = pos.pop(j); pr = p['u'] * px * (1 - sb.COST); cash += pr; g = pr - p['cost']
        if (dates[d] - dates[p['day']]).days > 365: fy_lt += g
        else: fy_st += g
        trades.append(pr / p['cost'] - 1)
    for d in range(start + off, len(dates)):
        if d > start + off and cash > 0: cash *= cash6[d]
        if d > start and dates[d].month == 4 and dates[d - 1].month == 3:
            sr, lr, ex = sb.fy_rates(dates[d].year - 1); st = fy_st + st_cf; lt = fy_lt + lt_cf
            if st < 0 and lt > 0: m = min(-st, lt); st += m; lt -= m
            st_cf = min(st, 0.0); lt_cf = min(lt, 0.0); cash -= max(st, 0) * sr + max(lt - ex, 0) * lr; fy_st = fy_lt = 0.0
        val = cash + sum(p['u'] * (Cx[d, j] if Cx[d, j] > 0 else last.get(j, 0)) for j, p in pos.items())
        cap = weak_slots if weak[d] else slots
        for j in q:   # buys from yesterday's signals
            if len(pos) >= cap or j in pos or not (Cx[d, j] > 0): continue
            amt = min(val / slots, cash)
            if amt < val / slots * 0.5: continue
            pos[j] = {'u': amt * (1 - sb.COST) / Cx[d, j], 'cost': amt, 'peak': Cx[d, j], 'day': d}; cash -= amt
        q = []
        for j in list(pos):
            p = pos[j]; cl = Cx[d, j]
            if cl > 0:
                last[j] = cl
                if p['day'] < d and cl <= p['peak'] * (1 - trail): sell(j, cl, d); continue
                if max_hold and d - p['day'] >= max_hold: sell(j, cl, d); continue
                p['peak'] = max(p['peak'], cl)
            elif d - max(k for k in range(p['day'], d + 1) if Cx[k, j] > 0) >= 10: sell(j, last.get(j, 0), d)
        nav[d] = cash + sum(p['u'] * (Cx[d, j] if Cx[d, j] > 0 else last.get(j, 0)) for j, p in pos.items())
        e = np.nonzero(EVm[d])[0]
        if len(e): q = sorted(e, key=lambda j: -VM[d, j])
    nav = pd.Series(nav[start + off:], index=dates[start + off:])
    return nav, trades

# overlay ranks: recent gap (last 20 days) among top 20 goes first
recent = pd.DataFrame(EV.astype(float), index=dates).rolling(20, min_periods=1).max().to_numpy() > 0
boost = {d: ([j for j in r[:20] if recent[d, j]] + [j for j in r if not (j in r[:20] and recent[d, j])]) for d, r in base.items()}

rows = []; yearly = {}
def add(group, name, nav, tr, k):
    st, y = sb.stats(nav)
    rows.append({'group': group, 'variant': name, 'offset': k, **st, 'win_rate': np.mean(np.array(tr) > 0) if len(tr) else np.nan,
                 'avg_trade': np.mean(tr) if len(tr) else np.nan, 'trades': len(tr)})
    if k == 0: yearly[name] = y
mid10 = {}
for name, (e, grow) in REG.items():
    for k in sb.OFFSETS:
        nav, tr = run(base, e, grow, k); add('A regime', name, nav, tr, k)
        if name.startswith('now'): mid10[k] = nav
    sb.log(name, f'{time.time()-t0:.0f}s')
e0, g0 = REG['now: weak -> 50% stocks, 50% cash']
for k in sb.OFFSETS:
    nav, tr = run(boost, e0, g0, k); add('B gap-up', 'B2 MID 10, recent gap-ups first', nav, tr, k)
GV = [('B1 gap-ups, 20% trailing stop', EV, None), ('B1 gap-ups, trailing stop + sell after 60 days', EV, 60),
      ('B1 gap-ups above 200-DMA, trailing stop', EVT, None), ('B1 gap-ups above 200-DMA, stop + 60 days', EVT, 60)]
for name, m, mh in GV:
    for k in sb.OFFSETS:
        nav, tr = gap_sim(m, max_hold=mh, off=k); add('B gap-up', name, nav, tr, k)
        if name == 'B1 gap-ups, 20% trailing stop':
            a = mid10[k].reindex(nav.index); r = 0.5 * a.pct_change().fillna(0) + 0.5 * nav.pct_change().fillna(0)
            add('B gap-up', 'B3 50% MID 10 + 50% gap-ups', (1 + r).cumprod() * sb.CAP, [], k)
    sb.log(name, f'{time.time()-t0:.0f}s')
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'thread_runs.csv'), index=False); pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'thread_yearly_offset0.csv'))
S = R.groupby(['group', 'variant'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean'), n=('trades', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = ['# Regime switch and results-day gap-up tests vs MID 10 (after tax, delisted included, avg of 4 start days)', '',
     f'Weak market (<40% above 200-DMA) {100*weak[start:].mean():.0f}% of days since 2015; very weak (<25%) {100*vweak[start:].mean():.0f}%. Gap-up events since 2015: {int(EV[start:].sum())} (above 200-DMA: {int(EVT[start:].sum())}).', '',
     check, '', '| Test | Variant | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Win rate % | Trades |', '|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r['group']} | {r['variant']} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {p(r['a'])} | {p(r['b'])} | {p(r['win'])} | {r['n']:.0f} |" for _, r in S.iterrows()]
open(os.path.join(sb.RES, 'thread_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
