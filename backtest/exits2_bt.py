"""MID 10 exit test (PARESH 5 Dec 2026): Minervini / Manas Arora style exits vs the live weekly SuperTrend exit.
Live two-half MID 10 (day 1 + day 11, 25% re-weight band, two-step gold, 6-month IPO rule; promoter filter left out, same for all).
Stops are checked on the day's LOW (stop order), filled at the stop or at the open if it gaps below; partial profits on the HIGH
(limit order). After a full exit the cash waits for that half's next rebalance; a partly sold stock is not topped up again.
After tax, delisted included, 0.3% cost per side, two pairs of halves (day 1+11, day 6+16).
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

need = sorted(set().union(*SIG.values()))
RK = {}
for n_, d in enumerate(x for x in need if dates[x] >= pd.Timestamp('2014-12-15')):
    RK[d] = [ci[s] for s in core.momentum_scores(F, dates[d], c, P).index[:60]]
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')
# daily ATR(14) and 50-day average for the exit rules
Cfa, Hfa, Lfa = A.ffill(limit=5), H.ffill(limit=5), Lo.ffill(limit=5); pcl = Cfa.shift(1)
TRD = pd.concat([(Hfa - Lfa), (Hfa - pcl).abs(), (Lfa - pcl).abs()]).groupby(level=0).max().reindex(A.index)
ATR = TRD.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().to_numpy()
MA50 = Cfa.rolling(50, min_periods=40).mean().to_numpy()

src = inspect.getsource(sb.simulate)
OLD_STOP = src[src.index("        # 3) stops on today's prices"):src.index("        # 4) delisted")]
NEW_STOP = """        # 3) exits (EXIT rule: list of ('all', px) or ('part', fraction, px))
        for j in list(pos):
            p = pos[j]
            if p['day'] >= d: continue
            hi, lo, op, cl = Hx[d, j], Lx[d, j], Ox[d, j], Cx[d, j]
            if not (cl > 0): continue
            for act in EXIT(d, j, p, hi, lo, op, cl):
                if act[0] == 'all': sell(j, act[1], d, 'stop'); blocked.add(j); break
                psell(j, act[1], act[2], d); p['nofill'] = True
            if j in pos and cl > p['peak']: p['peak'] = cl
"""
PSELL = """    def psell(j, frac, px, d):
        nonlocal cash, fy_st, fy_lt
        p = pos[j]; pr = p['u'] * frac * px * (1 - COST); cb = p['cost'] * frac; cash += pr; g = pr - cb
        if (dates[d] - dates[p['entry_day']]).days > 365: fy_lt += g
        else: fy_st += g
        p['u'] *= (1 - frac); p['cost'] -= cb
    for d in range(start, len(dates)):
"""
for a_, b_ in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
               (OLD_STOP, NEW_STOP),
               ('    for d in range(start, len(dates)):\n', PSELL),
               ('keep = 2 * N;', 'keep = KEEP;'),
               ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * (1 + BAND) and j in pos:'),
               ('if goal > cur * 1.02 + 1:', "if goal > cur * (1 + BAND) + 1 and not (j in pos and pos[j].get('nofill')):")]:
    assert src.count(a_) == 1, a_[:50]; src = src.replace(a_, b_)

def make(exitfn, keep=20, band=0.25, cost=0.003):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=keep, BAND=band, EXIT=exitfn, COST=cost); exec(src, ns)
    return ns['simulate']

def rule(init=None, atr=None, be=None, take=None, trail='st'):
    """init: fixed stop below entry; atr: k x ATR(14) below entry; be: after a close >= entry*(1+be) the stop moves to entry;
    take: (gain, fraction) sell that fraction once the high reaches entry*(1+gain); trail: 'st' weekly SuperTrend, 'ma50' close below 50-day avg."""
    def f(d, j, p, hi, lo, op, cl):
        out = []; e = p['entry']; lvl = -1.0
        if init: lvl = max(lvl, e * (1 - init))
        if atr:
            a0 = ATR[p['entry_day'], j]
            if a0 > 0: lvl = max(lvl, e - atr * a0)
        if be and p.get('be'): lvl = max(lvl, e)
        if lvl > 0 and lo > 0 and lo <= lvl:
            return [('all', op if (op > 0 and op < lvl) else lvl)]
        if take and not p.get('took') and hi >= e * (1 + take[0]):
            px = max(e * (1 + take[0]), op if op > 0 else 0); p['took'] = True; out.append(('part', take[1], px))
        if trail == 'st' and STDOWN[d, j]: return out + [('all', cl)]
        if trail == 'ma50' and MA50[d, j] > 0 and cl < MA50[d, j]: return out + [('all', cl)]
        if be and cl >= e * (1 + be): p['be'] = True
        return out
    return f

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
MODES = {
    'Live: weekly SuperTrend exit only': rule(),
    '5% stop + SuperTrend': rule(init=0.05),
    '7% stop + SuperTrend': rule(init=0.07),
    '8% stop + SuperTrend': rule(init=0.08),
    '1.5x ATR stop + SuperTrend': rule(atr=1.5),
    '7% stop, breakeven after +10%, + SuperTrend': rule(init=0.07, be=0.10),
    'Sell 1/3 at +20%, rest SuperTrend': rule(take=(0.20, 1 / 3)),
    'Sell 1/2 at +25%, rest SuperTrend': rule(take=(0.25, 0.5)),
    'Manas/Minervini: 7% stop, 1/3 at +14% (2R), breakeven after +10%, rest SuperTrend': rule(init=0.07, be=0.10, take=(0.14, 1 / 3)),
    'Manas/Minervini: 7% stop, 1/3 at +20%, breakeven after +10%, rest below 50-day avg': rule(init=0.07, be=0.10, take=(0.20, 1 / 3), trail='ma50'),
    'Minervini: 8% stop, 1/2 at +25%, breakeven after +10%, rest SuperTrend': rule(init=0.08, be=0.10, take=(0.25, 0.5)),
}
rows = []; yearly = {}
for name, fn in MODES.items():
    sim = make(fn)
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RK, e, SIG[k], N, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st, y = sb.stats(nav); tr = out[a_][1] + out[b_][1]
        rows.append({'v': name, 'offset': f'{a_}+{b_}', **st, 'win': np.mean(np.array(tr) > 0), 'trades': len(tr) / 2,
                     'exits': (out[a_][2] + out[b_][2]) / 2, 'tax': (out[a_][3] + out[b_][3]) / 2})
        if a_ == 0: yearly[name] = y
    sb.log(name, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'exits2_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'exits2_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean'),
        exits=('exits', 'mean'), tax=('tax', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# MID 10 Minervini / Manas Arora style exits ({sb.TRADE_FROM.date()} to {dates[-1].date()}; two-half MID 10 + 25% band, two-step gold; after tax, delisted included, 2 pairs of halves)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Run took {time.time()-t0:.0f}s.", '',
     '| Exit | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | full exits | stop/trail exits | tax paid Rs (on 10 L) |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {r.exits:.0f} | {r.tax:,.0f} |" for r in S.itertuples()]
open(os.path.join(sb.RES, 'exits2_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
