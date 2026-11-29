#!/usr/bin/env python3
"""Exit-rule test on today's live MID 10 (mid caps 101-250, top 10, monthly rebalance + re-rank when the market rule changes,
two-step gold rule, promoter filter on new buys, after tax, delisted included, avg of 4 rebalance days, trading from 2015).
Exits compared (all on closing prices, cash waits for the next rebalance as now):
  trail20       sell when the close is 20% below the highest close since buying (live today)
  st            weekly SuperTrend(10, 3) turns down at a week's close (as in PARESH's TradingView indicator)
  chand3/4      close below highest close since buying minus 3x (4x) the weekly ATR(22) (chandelier stop)
  trail20+st, trail20+chand3   whichever comes first
  none          no stop (only the monthly rebalance sells)"""
import os, sys, json, glob, re, inspect, itertools, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb, regime_bt as rb
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load(); sb.log('panel', A.shape)
dates = A.index; cols = list(A.columns); nD, nS = A.shape
base = {int(d): v for d, v in json.load(open(os.path.join(sb.DATA, 'ranks_v1.json')))['mid'].items()}
start = int(np.searchsorted(dates.values, sb.TRADE_FROM.to_datetime64()))
mk = pd.Series(range(nD), index=dates)

# ---- weekly bars, SuperTrend(10,3) and ATR(22) ----
Cf, Of, Hf, Lf = A.ffill(limit=5), O.ffill(limit=5), H.ffill(limit=5), Lo.ffill(limit=5)
wkey = dates.to_period('W-FRI')
last_day = pd.Series(range(nD), index=dates).groupby(wkey).max()          # day index of each week's last trading day
Wc = Cf.groupby(wkey).last(); Wh = Hf.groupby(wkey).max(); Wl = Lf.groupby(wkey).min()
pc = Wc.shift(1)
TR = pd.concat([(Wh - Wl), (Wh - pc).abs(), (Wl - pc).abs()]).groupby(level=0).max().reindex(Wc.index)
def rma(x, n): return x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
atr10, atr22 = rma(TR, 10).to_numpy(), rma(TR, 22).to_numpy()
hl2 = ((Wh + Wl) / 2).to_numpy(); wc = Wc.to_numpy(); nW = len(Wc)
ub0, lb0 = hl2 + 3 * atr10, hl2 - 3 * atr10
fu = np.full((nW, nS), np.nan); fl = np.full((nW, nS), np.nan); up = np.ones((nW, nS), bool)
for w in range(nW):
    if w == 0: fu[w], fl[w] = ub0[w], lb0[w]; continue
    pu, pl, pcw = fu[w - 1], fl[w - 1], wc[w - 1]
    fu[w] = np.where(np.isnan(pu) | (ub0[w] < pu) | (pcw > pu), ub0[w], pu)
    fl[w] = np.where(np.isnan(pl) | (lb0[w] > pl) | (pcw < pl), lb0[w], pl)
    prev = up[w - 1]
    up[w] = np.where(prev, ~(wc[w] < fl[w]), wc[w] > fu[w])
    up[w] = np.where(np.isnan(wc[w]) | np.isnan(atr10[w]), prev, up[w])
STDOWN = np.zeros((nD, nS), bool); ATRW = np.full((nD, nS), np.nan)
ld = last_day.to_numpy()
STDOWN[ld] = ~up
for w in range(nW):   # weekly ATR known from that week's last close until the next week's last close
    a, b = ld[w], (ld[w + 1] if w + 1 < nW else nD)
    ATRW[a:b] = atr22[w]
sb.log('supertrend/atr done', f'{time.time()-t0:.0f}s')

# ---- gold two-step market rule ----
B = rb.breadth(A, H, Lo, TV); br = B['br200'].reindex(dates)
weak = (br < 40).fillna(False).to_numpy(); vweak = (br < 25).fillna(False).to_numpy()
e = np.where(vweak, 0., np.where(weak, .5, 1.))
G = pd.read_csv(os.path.join(sb.DATA, 'gold.csv'), index_col=0, parse_dates=True)['gold'].reindex(dates).ffill()
gret = (G / G.shift(1)).fillna(1.0).to_numpy()
days = np.r_[0, np.diff(dates.values).astype('timedelta64[D]').astype(float)]
GROW = np.where(weak, gret, 1.06 ** (days / 365.25))
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)

# ---- promoter filter (cached NSE data from promoter_bt.py) ----
CD = os.path.join(sb.DATA, 'promoter'); SH = {}
for f in glob.glob(os.path.join(CD, 'shp_*.json')):
    q = []
    for r in json.load(open(f)) or []:
        try: q.append((pd.to_datetime(r['date'], format='%d-%b-%Y'), pd.to_datetime(str(r.get('broadcastDate') or r.get('submissionDate'))[:11], format='%d-%b-%Y'), float(r['pr_and_prgrp'])))
        except Exception: pass
    if q: SH[os.path.basename(f)[4:-5]] = sorted(q)
rows = []
for f in glob.glob(os.path.join(CD, 'sast_*.json')):
    for r in ((json.load(open(f)) or {}).get('data') or []):
        if (r.get('promoterType') or '').upper() != 'Y': continue
        if re.search(r'inter.?se|gift|transmission|family|off.?market transfer', str(r.get('acquisitionMode')), re.I): continue
        sale = (r.get('acqSaleType') or '').lower().startswith('sale')
        pct = pd.to_numeric(r.get('totSaleShare') if sale else r.get('totAcqShare'), errors='coerce')
        try: d = pd.to_datetime(str(r.get('timestamp') or r.get('sysTime'))[:11], format='%d-%b-%Y')
        except Exception: continue
        rows.append((r.get('symbol', '').strip(), d, -pct if sale else pct))
X = pd.DataFrame(rows, columns=['symbol', 'date', 'pct']).dropna().drop_duplicates()
XS = {s: g for s, g in X.groupby('symbol')}
sb.log('promoter data: shareholding', len(SH), 'sast rows', len(X))
assert len(SH) > 300 or os.environ.get('BT_TEST'), 'promoter cache missing: run promoter_bt.py first'
def flagged(d):
    D = dates[d]; bad = set()
    for j in base.get(d, [])[:25]:
        s = cols[j]; q = [x for x in SH.get(s, []) if x[1] <= D]
        chg = q[-1][2] - q[-2][2] if len(q) >= 2 else None
        g = XS.get(s); net = float(g[(g['date'] <= D) & (g['date'] > D - pd.Timedelta(days=90))]['pct'].sum()) if g is not None else 0.0
        if (chg is not None and chg <= -1) or net <= -1: bad.add(j)
    return bad

# ---- simulator copy: gold cash growth + extra exit types ----
src = inspect.getsource(sb.simulate)
src = src.replace('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)',
                  'if d > start and cash > 0: cash *= GROW[d]')
src = src.replace("if stop[0] == 'trail' and cl <= lvl:", "if stop[0] != 'fixed' and EXITF(stop[0], p, d, j, cl, lvl):")
assert 'GROW[d]' in src and 'EXITF(' in src
def EXITF(kind, p, d, j, cl, lvl):
    tr = cl <= lvl
    stx = STDOWN[d, j]
    a = ATRW[d, j]
    ch3 = (not np.isnan(a)) and cl <= p['peak'] - 3 * a
    ch4 = (not np.isnan(a)) and cl <= p['peak'] - 4 * a
    return {'trail20': tr, 'st': stx, 'chand3': ch3, 'chand4': ch4, 'trail20+st': tr or stx, 'trail20+chand3': tr or ch3}[kind]
ns = dict(sb.__dict__); ns.update(GROW=GROW, EXITF=EXITF); exec(src, ns); simulate = ns['simulate']
Cx, Ox, Hx, Lx = A.to_numpy(), O.to_numpy(), H.to_numpy(), Lo.to_numpy()
VARS = ['trail20', 'st', 'chand3', 'chand4', 'trail20+st', 'trail20+chand3', 'none']
res = []
for kind, k in itertools.product(VARS, sb.OFFSETS):
    sig = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch
    stop = None if kind == 'none' else (kind, .20)
    nav, tr, nst, _ = simulate(dates, Cx, Ox, Hx, Lx, None, base, e, sig, 10, stop, False, True, cash_rate=0.06, block=flagged, block_mode='next')
    st, y = sb.stats(nav); tr = np.array(tr)
    res.append({'exit': kind, 'offset': k, **st, 'win_rate': np.mean(tr > 0), 'avg_win': tr[tr > 0].mean(), 'avg_loss': tr[tr <= 0].mean(), 'trades': len(tr), 'stops': nst})
    sb.log(kind, k, f"{st['cagr']:.3f}", f'{time.time()-t0:.0f}s')
R = pd.DataFrame(res); R.to_csv(os.path.join(sb.RES, 'exits_runs.csv'), index=False)
S = R.groupby('exit', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win_rate', 'mean'), aw=('avg_win', 'mean'), al=('avg_loss', 'mean'), n=('trades', 'mean'), ns=('stops', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
names = {'trail20': '20% trailing stop (live now)', 'st': 'Weekly SuperTrend(10,3) turns down', 'chand3': 'Chandelier: peak − 3× weekly ATR(22)', 'chand4': 'Chandelier: peak − 4× weekly ATR(22)',
         'trail20+st': '20% trail OR SuperTrend, first wins', 'trail20+chand3': '20% trail OR chandelier 3×, first wins', 'none': 'No stop (monthly rebalance only)'}
L = ['# Exit rules on live MID 10 (gold two-step rule + promoter filter; after tax, delisted included, avg of 4 start days)', '',
     '| Exit | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Win rate % | Avg win % | Avg loss % | Trades | Stop exits |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {names[r['exit']]} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {p(r['a'])} | {p(r['b'])} | {p(r['win'])} | {p(r['aw'])} | {p(r['al'])} | {r['n']:.0f} | {r['ns']:.0f} |" for _, r in S.iterrows()]
open(os.path.join(sb.RES, 'exits_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
