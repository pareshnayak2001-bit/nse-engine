"""Large caps vs MID 10 (PARESH 5 Dec 2026: "we are totally ignoring large cap. may be large may do well. back test").
Every variant uses the full LIVE MID 10 machinery (copied from rs_bt.py): NSE momentum score + trend filters + 6-month IPO rule,
weekly SuperTrend(10,3) exit, two-step breadth rule into gold, two half-portfolios (day 1 / day 11) and a 25% re-weight band,
after tax, delisted stocks included, 0.3% cost per side. Promoter filter left out for all (no history).
Size buckets = rank by 20-day median traded value: 1-100 ~ NIFTY 100 (large), 101-250 ~ mid (live MID 10).
Variants: (a) large only, (b) large+mid, (c) mixed money split MID 10 + LARGE 10, (d) regime: own the large-cap list
when mid+small caps lag large caps (checked on rebalance days), else the MID 10 list.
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


UNIS = {'mid': dict(P), 'large': dict(P, size_rank=[1, 100]), 'largemid': dict(P, size_rank=[1, 250])}
need = sorted((set().union(*SIG.values()) | set(int(x) for x in last_day.to_numpy())))
RKS = {k: {} for k in UNIS}
for n_, d in enumerate(x for x in need if dates[x] >= pd.Timestamp('2014-12-15')):
    t = dates[d]
    for k, p_ in UNIS.items(): RKS[k][d] = [ci[s] for s in core.momentum_scores(F, t, c, p_).index[:60]]
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

# own equal-weight indices: large = top 100 by traded value, mid+small = 101-500 (Rs 5 Cr floor, price >= min), members from yesterday
R_ = c['rule']; okb = (F['C'] >= R_['min_price']) & (F['n'] >= 250) & (F['adv'] >= 5e7)
rkall = F['adv'].where(okb).rank(axis=1, ascending=False, method='first').shift(1)
ret = F['C'].pct_change(fill_method=None).clip(-0.5, 1.0)
LG = (1 + ret.where(rkall <= 100).mean(axis=1).fillna(0)).cumprod()
MS = (1 + ret.where((rkall > 100) & (rkall <= 500)).mean(axis=1).fillna(0)).cumprod()
rel = MS / LG
REG = {'200d': (rel < rel.rolling(200, min_periods=150).mean()).to_numpy(),
       '6m': (rel / rel.shift(126) < 1).fillna(False).to_numpy(),
       '6m+200d': ((rel < rel.rolling(200, min_periods=150).mean()) & (rel / rel.shift(126) < 1)).fillna(False).to_numpy()}
REGSHARE = {}
for k, m in REG.items():
    RKS['reg_' + k] = {d: (RKS['large'][d] if m[d] else RKS['mid'][d]) for d in RKS['mid']}
    sd = [d for d in sorted(set().union(*SIG.values())) if dates[d] >= sb.TRADE_FROM]
    REGSHARE[k] = float(np.mean([m[d] for d in sd]))
rely = rel.resample('YE').last().pct_change()
sb.log('mid+small vs large own index, yearly:', ' '.join(f'{i.year}:{100*v:+.0f}' for i, v in rely.items() if i.year >= 2015))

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
VAR = {  # name: (ranks key, N)
    'MID 10 live (mid caps 101-250)': ('mid', 10),
    '(a) LARGE 10 (NIFTY 100-size, top 100)': ('large', 10),
    '(a) LARGE 20 (top 100)': ('large', 20),
    '(b) LARGE+MID 10 (top 250)': ('largemid', 10),
    '(b) LARGE+MID 20 (top 250)': ('largemid', 20),
    '(d) Regime: LARGE 10 when mid+small below 200-day avg vs large, else MID 10': ('reg_200d', 10),
    '(d) Regime: LARGE 10 when mid+small lag large over 6 months, else MID 10': ('reg_6m', 10),
    '(d) Regime: LARGE 10 only when both lag signals agree, else MID 10': ('reg_6m+200d', 10),
}
rows = []; yearly = {}; NAVS = {}
def add(name, nav, tr=None, ex=np.nan, tx=np.nan, off='0+10'):
    st, y = sb.stats(nav)
    rows.append({'v': name, 'offset': off, **st, 'win': np.mean(np.array(tr) > 0) if tr else np.nan, 'trades': len(tr) / 2 if tr else np.nan, 'exits': ex, 'tax': tx})
    if off == '0+10': yearly[name] = y
for name, (key, Nx) in VAR.items():
    sim = make(keep=2 * Nx)
    run = lambda k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], Nx, ('trail', .20), False, True, cash_rate=0.06)
    out = {k: run(k) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; NAVS[(name, a_)] = nav
        add(name, nav, out[a_][1] + out[b_][1], (out[a_][2] + out[b_][2]) / 2, (out[a_][3] + out[b_][3]) / 2, f'{a_}+{b_}')
    sb.log(name, f'{time.time()-t0:.0f}s')
# (c) mixed: money split once at the start between MID 10 and LARGE 10 (each runs on its own, own tax), re-split every March 31
M = 'MID 10 live (mid caps 101-250)'; Lg = '(a) LARGE 10 (NIFTY 100-size, top 100)'
for w in [0.7, 0.5]:
    for a_ in [0, 5]:
        m_, l_ = NAVS[(M, a_)], NAVS[(Lg, a_)]
        rm, rl = m_.pct_change().fillna(0).to_numpy(), l_.pct_change().fillna(0).to_numpy()
        vm, vl = w, 1 - w; out_ = np.empty(len(m_)); yr = m_.index.year; mo = m_.index.month
        for i in range(len(m_)):
            vm *= 1 + rm[i]; vl *= 1 + rl[i]; out_[i] = vm + vl
            if i + 1 < len(m_) and mo[i] == 3 and mo[i + 1] == 4: tot = vm + vl; vm, vl = w * tot, (1 - w) * tot
        add(f'(c) Mixed {int(w*100)}% MID 10 + {int(100-w*100)}% LARGE 10 (re-split each April)', pd.Series(out_, index=m_.index), off=f'{a_}+{a_+10}')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'large_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'large_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean'),
        exits=('exits', 'mean'), tax=('tax', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
n50 = I['NIFTY50'].dropna(); n50 = n50[n50.index >= sb.TRADE_FROM]; s50, _ = sb.stats(n50)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Large caps vs live MID 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}; full MID 10 machinery, after tax, delisted included)', '',
     f"NIFTY 50: {p(s50['cagr'])}%/yr, worst fall {p(s50['maxdd'])}%. NIFTY 500: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Run took {time.time()-t0:.0f}s.", '',
     'Time in large caps (share of rebalance days): ' + ', '.join(f'{k} {100*v:.0f}%' for k, v in REGSHARE.items()), '',
     'Mid+small own index vs large own index, each year: ' + ', '.join(f'{i.year} {100*v:+.0f}%' for i, v in rely.items() if i.year >= 2015), '',
     '| Variant | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | SuperTrend exits | tax paid Rs (on 10 L) |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {'' if pd.isna(r.trades) else f'{r.trades:.0f}'} | {'' if pd.isna(r.exits) else f'{r.exits:.0f}'} | {'' if pd.isna(r.tax) else f'{r.tax:,.0f}'} |" for r in S.itertuples()]
Y = pd.DataFrame(yearly); Y.index = Y.index.year
L += ['', '## Each year (start offset 0+10)', '', '| Year | ' + ' | '.join(Y.columns) + ' |', '|---' * (len(Y.columns) + 1) + '|']
L += [f'| {yy} | ' + ' | '.join(p(v) for v in Y.loc[yy]) + ' |' for yy in Y.index]
open(os.path.join(sb.RES, 'large_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
