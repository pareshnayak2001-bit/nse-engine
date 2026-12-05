"""RS-rating head-to-head (PARESH 5 Dec 2026: "top 20 by the new RS rating" vs live MID 10). Built on improve_bt.py.
RS score = 0.4*r63 + 0.2*r126 + 0.2*r189 + 0.2*r252 (same as the app's RS 1-99; percentile order = score order).
Same eligible mid caps (size rank 101-250, Rs 5 Cr, price, 1 yr of history), same gold switch, weekly SuperTrend exit,
two half-portfolios + 25% re-weight band (live). Promoter filter left out for every variant (no history).
Old header follows.
MID 10 improvement test (PARESH 4 Dec 2026: "Can we make the system better than we have now").
All variants run on the LIVE MID 10: mid caps (size rank 101-250, Rs 5 Cr/day), 6-month IPO rule, weekly SuperTrend(10,3)
exit, two-step breadth rule into gold (<40% -> 50% stocks, <25% -> 0%). Promoter filter left out (same for all variants).
Harness = stop_bt.simulate (after tax, delisted included, 0.3% cost per side, signal at close -> fill next close,
avg of 4 start days 1/6/11/16). Only execution / sizing / turnover changes are tested; the ranking is untouched:
  keep rank   hold a stock while it ranks within 15 / 20 (live) / 30
  band        re-weight a holding only when it drifts more than 25% from its equal share (live: 2%, i.e. every month)
  inverse vol weight each pick by 1 / its 1-year volatility (capped at 1.5x equal), instead of equal
  refill      after a SuperTrend exit buy the best-ranked stock not held at the next close (live: cash/gold till next rebalance)
  tranches    two half-portfolios, rebalanced on trading day 1 and day 11 (spreads the monthly timing luck)
  cost 0.5%   live rule with 0.5% per side (slippage check, info only)
"""
import os, sys, time, inspect
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
P = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}; N = 10
VOL = F['vol'].to_numpy()

# weekly SuperTrend(10,3) down at a week's last close (same code as ipo_bt.py)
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

# two-step breadth rule, the non-stock part in gold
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
mk = pd.Series(range(len(dates)), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | chg for k in sb.OFFSETS}

# ranks (live ranking incl. IPO rule) on every signal day and every week's last day (a refill buys from the exit day's list)
RK = {}; RS_PURE = {}; RS_FILT = {}
RSS = 0.4 * (Cf / Cf.shift(63) - 1) + 0.2 * (Cf / Cf.shift(126) - 1) + 0.2 * (Cf / Cf.shift(189) - 1) + 0.2 * (Cf / Cf.shift(252) - 1)
need = sorted((set().union(*SIG.values()) | set(int(x) for x in last_day.to_numpy())))
for n_, d in enumerate(x for x in need if dates[x] >= pd.Timestamp('2014-12-15')):
    t = dates[d]
    RK[d] = [ci[s] for s in core.momentum_scores(F, t, c, P).index[:60]]
    R_ = c['rule']; base = (F['C'].loc[t] >= R_['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna()
    el = base & (F['adv'].loc[t] >= 5e7); rk = F['adv'].loc[t][el].rank(ascending=False, method='first')
    el = el & el.index.isin(rk[(rk >= 101) & (rk <= 250)].index)
    rs = RSS.loc[t][el].dropna(); Cn = F['C'].loc[t][el]; v = F['vol'].loc[t][el]
    ok = (Cn > F['dma200'].loc[t][el]) & (F['dma50'].loc[t][el] > F['dma200'].loc[t][el]) & (Cn >= R_['near_high'] * F['hi52'].loc[t][el]) & (v <= v.quantile(R_['max_vol_quantile']))
    RS_PURE[d] = [ci[s] for s in rs.sort_values(ascending=False).index[:60]]
    RS_FILT[d] = [ci[s] for s in rs[ok.reindex(rs.index).fillna(False)].sort_values(ascending=False).index[:60]]
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')

src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('goal = value * w', 'goal = value * ex_ / N'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * (1 + BAND) and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * (1 + BAND) + 1:'),
]:
    assert a in src, a; src = src.replace(a, b)

def make(keep=20, band=0.25, cost=0.003):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=keep, BAND=band, COST=cost); exec(src, ns)
    return ns['simulate']


Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
VAR = {  # name: (ranks, N)
    'MID 10 live (NSE momentum score, trend filters, IPO rule)': (RK, 10),
    'RS top 20 (mid caps, no other filter)': (RS_PURE, 20),
    'RS top 20 + live trend filters (>200 avg, 50>200, near high, calm)': (RS_FILT, 20),
    'RS top 10 (mid caps, no other filter)': (RS_PURE, 10),
    'RS top 10 + live trend filters': (RS_FILT, 10),
    'Live score top 20 (same rules, 20 stocks)': (RK, 20),
}
rows = []; yearly = {}
for name, (RKx, Nx) in VAR.items():
    sim = make(keep=2 * Nx)
    run = lambda k: sim(dates, Cx, Ox, Hx, Lx, None, RKx, e, SIG[k], Nx, ('trail', .20), False, True, cash_rate=0.06)
    out = {k: run(k) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st, y = sb.stats(nav); tr = out[a_][1] + out[b_][1]
        rows.append({'v': name, 'offset': f'{a_}+{b_}', **st, 'win': np.mean(np.array(tr) > 0), 'trades': len(tr) / 2,
                     'exits': (out[a_][2] + out[b_][2]) / 2, 'tax': (out[a_][3] + out[b_][3]) / 2})
        if a_ == 0: yearly[name] = y
    sb.log(name, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'rs_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'rs_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean'),
        exits=('exits', 'mean'), tax=('tax', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# RS rating vs live MID 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}; two half-portfolios, 25% band, SuperTrend exit, two-step gold; after tax, delisted included)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Run took {time.time()-t0:.0f}s.", '',
     '| Variant | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | SuperTrend exits | tax paid Rs (on 10 L) |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {r.exits:.0f} | {r.tax:,.0f} |" for r in S.itertuples()]
open(os.path.join(sb.RES, 'rs_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
