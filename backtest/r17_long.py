"""17 Dec 2026 research batch, part B (PARESH's queue items 4 and 8a). Research only; the live system is not touched.

ITEM 8a  MID 10 (live rules: mid caps rank 101-250, Rs 5 Cr/day, two halves day 1 + 11, 25% band, keep 20, weekly SuperTrend exit,
         two-step breadth rule with gold, 0.3%/side, after tax, delisted stocks included) from Jan 2005, so 2008 is inside the test.
         NSE bhavcopies 2003-2012 (bt_data/raw_long) + 2013+ (bt_data/raw). Before 2013 splits/bonuses come from the bhavcopy
         PREVCLOSE (adjusted on the ex-date), with standard-ratio snapping for gaps beyond 25% when PREVCLOSE is not adjusted.
ITEM 4   Crash protection on top of MID 10 through 2008 and 2020: valuation triggers (NIFTY 50 P/E), Faber 10-month rule,
         a crash trigger (NIFTY 5-day fall >= 7%, out 20 days), and dual momentum for the money outside stocks
         (best 12-month return of gold / gilt fund / liquid fund) vs gold only vs cash, plus absolute momentum (all out when
         stocks' 12-month return trails the liquid fund).
NIFTY P/E: niftyindices via fetch_history.extra() when it answers, else backtest/crash_data/nifty50_pe_1999_2026.csv (public copy of
niftyindices data, ends 13 Jan 2026; NSE moved to consolidated earnings in 2021, so fixed levels are less comparable after that).
"""
import os, sys, glob, time, json, io, urllib.request, traceback
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb, r17_common as rc

t0 = time.time()
OUT = []
def flush(): open(os.path.join(sb.RES, 'r17_long_summary.md'), 'w').write('\n'.join(OUT) + '\n')

# ───────────── long panel ─────────────
c = core.cfg(); c['data']['path'] = sb.DATA; c['data']['start'] = '2013-01-01'
os.makedirs(os.path.join(sb.DATA, 'state'), exist_ok=True)
files = sorted(glob.glob(os.path.join(sb.DATA, 'raw_long', '*.csv.gz'))) + sorted(glob.glob(os.path.join(sb.DATA, 'raw', '*.csv.gz')))
L = pd.concat([pd.read_csv(f, parse_dates=['date'], dtype={'SYMBOL': str}) for f in files], ignore_index=True)
sb.log('rows', len(L), 'files', len(files))
for _, r in core.symbol_changes(c).iterrows():
    m = (L['SYMBOL'] == r['old']) & (L['date'] < r['eff'])
    if m.any(): L.loc[m, 'SYMBOL'] = r['new']
L = L.sort_values('date').drop_duplicates(['date', 'SYMBOL'], keep='last')
P = {k: L.pivot(index='date', columns='SYMBOL', values=k).sort_index().astype('float64') for k in ['OPEN', 'HIGH', 'LOW', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL']}
del L
C = P['CLOSE']; dates = C.index
cut = pd.Timestamp('2013-01-01')
# 2013+: the engine's own split/bonus factors (same as every earlier test)
f_new = core.corporate_factors(c, C[C.index >= cut - pd.Timedelta(days=10)]).reindex(C.index).fillna(1.0)
# before 2013: PREVCLOSE / yesterday's close
prevc = C.ffill(limit=5).shift(1)
with np.errstate(invalid='ignore', divide='ignore'):
    pr = (P['PREVCLOSE'] / prevc).to_numpy(); raw = (C / prevc).to_numpy()
    f_old = np.where(np.isfinite(pr) & (np.abs(np.log(np.where(pr > 0, pr, 1))) > 0.02), pr, 1.0)
    big = np.isfinite(raw) & ((raw < 0.75) | (raw > 1.6)) & (f_old == 1.0)
    for i, j in zip(*np.nonzero(big)):
        dd = np.abs(np.log(raw[i, j] / core.RATIOS)); k = dd.argmin()
        if dd[k] < np.log(1.2): f_old[i, j] = core.RATIOS[k]
f_old = pd.DataFrame(f_old, index=C.index, columns=C.columns)
newer = f_new.index >= cut + pd.Timedelta(days=3)
f = f_old.copy(); f.loc[newer] = f_new.loc[newer]
adj = f.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
A = (C * adj).where(C > 0)
O, H, Lo = [(P[k] * adj).where(P[k] > 0) for k in ['OPEN', 'HIGH', 'LOW']]
TV = P['TOTTRDVAL']; del P
sb.log('panel', A.shape, dates[0].date(), dates[-1].date(), f'{time.time()-t0:.0f}s')

import yfinance as yf
def yser(t, start='2000-01-01'):
    try:
        s = yf.download(t, start=start, auto_adjust=True, progress=False)['Close'].squeeze().dropna()
        s.index = pd.to_datetime(s.index).tz_localize(None); return s[~s.index.duplicated()]
    except Exception as ex: print('yahoo fail', t, ex); return pd.Series(dtype=float)
nsei = yser('^NSEI')
pe_file = pd.read_csv(os.path.join(HERE, 'crash_data', 'nifty50_pe_1999_2026.csv'), parse_dates=['date']).set_index('date')
n50 = pd.concat([pe_file['Close'], nsei[nsei.index > pe_file.index[-1]]]).sort_index()
n50 = n50[~n50.index.duplicated(keep='last')]
I = pd.DataFrame({'NIFTY50': n50.reindex(n50.index.union(dates)).ffill().reindex(dates)}); I['NIFTY500'] = I['NIFTY50']
F = core.features(A, TV, I)
nD, nS = A.shape; cols = list(A.columns)
sb.log('features', f'{time.time()-t0:.0f}s')

# ───────────── market inputs ─────────────
STDOWN, _ = rc.supertrend_down(A, H, Lo)
B = rb.breadth(A, H, Lo, TV); br = B['br200'].reindex(dates)
weak = (br < 40).fillna(False).to_numpy(); vweak = (br < 25).fillna(False).to_numpy()
e_live = np.where(vweak, 0., np.where(weak, .5, 1.))
G = rc.gold_series(dates, os.path.join(sb.DATA, 'gold_long.csv'))
gret = (G / G.shift(1)).fillna(1.0).to_numpy()
days = np.r_[0, np.diff(dates.values).astype('timedelta64[D]').astype(float)]
cash = 1.06 ** (days / 365.25)
def amfi(query, cache):
    p = os.path.join(sb.DATA, cache)
    if not os.path.exists(p):
        best = None
        try:
            lst = json.loads(urllib.request.urlopen(urllib.request.Request(f'https://api.mfapi.in/mf/search?q={query}', headers=core.UA), timeout=60).read())
            cand = [x for x in lst if 'growth' in x['schemeName'].lower() and 'direct' not in x['schemeName'].lower()
                    and not any(w in x['schemeName'].lower() for w in ('bonus', 'idcw', 'dividend', 'pf ', 'provident', 'institutional', 'super'))][:40]
            for x in cand:
                try:
                    j = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.mfapi.in/mf/{x['schemeCode']}", headers=core.UA), timeout=60).read())
                    s = pd.Series({pd.to_datetime(r['date'], dayfirst=True): float(r['nav']) for r in j['data']}).sort_index()
                    if len(s) > 2000 and s.index[-1] > pd.Timestamp('2026-06-01') and (best is None or s.index[0] < best[1].index[0]): best = (x['schemeName'], s)
                except Exception: pass
                time.sleep(0.3)
        except Exception as ex: print('amfi fail', query, ex)
        if best: best[1].rename('nav').rename_axis('date').to_csv(p); open(p + '.name', 'w').write(best[0])
    if not os.path.exists(p): return None, None
    s = pd.read_csv(p, index_col=0, parse_dates=True)['nav']; nm = open(p + '.name').read() if os.path.exists(p + '.name') else ''
    return s, nm
def asset_series(s, rate):
    """Daily index on our dates; before the fund's first NAV a fixed-rate stand-in."""
    syn = pd.Series(np.cumprod(rate ** (days / 365.25)), index=dates)
    if s is None or not len(s): return syn, 'fixed %.1f%%' % (100 * (rate - 1))
    s = s.reindex(s.index.union(dates)).ffill().reindex(dates)
    k = s.first_valid_index(); out = syn.copy(); out[dates >= k] = s[dates >= k] * syn[k] / s[k]
    return out, f'from {k.date()}'
gilt_s, gilt_name = amfi('gilt', 'gilt_nav.csv'); liq_s, liq_name = amfi('liquid', 'liquid_nav.csv')
GILT, gnote = asset_series(gilt_s, 1.075); LIQD, lnote = asset_series(liq_s, 1.065)
DEF = {'gold': G.ffill().bfill(), 'gilt': GILT, 'liquid': LIQD}
DR = {k: (v / v.shift(1)).fillna(1.0).to_numpy() for k, v in DEF.items()}
sb.log('gilt', gilt_name, gnote, 'liquid', liq_name, lnote)

mk = pd.Series(range(nD), index=dates)
MEND = set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values)
def monthly_pick(fn):
    """Re-decide at each month-end, hold the choice through the next month."""
    out = []; cur = None
    for d in range(nD):
        if cur is None or d - 1 in MEND: cur = fn(d)
        out.append(cur)
    return out
R12 = {k: (v / v.shift(252) - 1).to_numpy() for k, v in DEF.items()}
best_def = monthly_pick(lambda d: max(R12, key=lambda k: -9 if not np.isfinite(R12[k][d]) else R12[k][d]))
DUAL = np.array([DR[k][d] for d, k in enumerate(best_def)])
# NIFTY P/E
pe = pe_file['PE']
xp = os.path.join(sb.DATA, 'extra.csv')
if os.path.exists(xp):
    X = pd.read_csv(xp, index_col=0, parse_dates=True)
    if 'PE' in X and X['PE'].notna().sum() > 1000: pe = pd.concat([pe, X['PE'].dropna()]); pe = pe[~pe.index.duplicated(keep='last')].sort_index(); sb.log('P/E from niftyindices too', pe.index[-1].date())
PEd = pe.reindex(pe.index.union(dates)).ffill().reindex(dates)
pe10 = pe.rolling(2500, min_periods=1250).quantile(0.9).reindex(pe.index.union(dates)).ffill().reindex(dates)
nif = I['NIFTY50']
nm_ = nif.groupby([dates.year, dates.month]).transform('last'); mser = nif[[dates[d] for d in sorted(MEND)]]
ma10 = mser.rolling(10).mean(); below10 = pd.Series((mser < ma10).to_numpy(), index=mser.index).reindex(dates).shift(1).ffill().fillna(False).to_numpy()
f5 = (nif / nif.shift(5) - 1).to_numpy(); crash = np.zeros(nD, bool); last = -999
for d in range(nD):
    if np.isfinite(f5[d]) and f5[d] <= -0.07: last = d
    crash[d] = d - last <= 20
# absolute momentum: equal-weight 12m return of the 500 most traded stocks vs the liquid fund
Cf = A.ffill(limit=5); r12s = (Cf / Cf.shift(252) - 1)
top500 = F['adv'].where((F['n'] >= 250) & (Cf >= 20)).rank(axis=1, ascending=False) <= 500
ew12 = r12s.where(top500).mean(axis=1).to_numpy()
abs_off = np.array(monthly_pick(lambda d: bool(np.isfinite(ew12[d]) and np.isfinite(R12['liquid'][d]) and ew12[d] < R12['liquid'][d])))

# ───────────── ranks (lazy, only on signal days) ─────────────
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
class Ranks(dict):
    def get(self, d, default=None):
        if d not in self:
            self[d] = [CI[s] for s in core.momentum_scores(F, dates[d], c, PM).index[:60]]
        return self[d]
CI = {s: i for i, s in enumerate(cols)}
RK = Ranks()
sb.TRADE_FROM = pd.Timestamp(os.environ.get('FROM', '2005-01-01'))
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
def sigs(e):
    chg = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
    return {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | chg for k in sb.OFFSETS}
def grow(e, defret):
    return np.where(e < 1, defret, cash)
VARS = [
    ('MID 10 live (breadth rule, outside money in gold)', e_live, grow(e_live, gret)),
    ('MID 10, breadth rule, outside money in cash 6%', e_live, grow(e_live, cash)),
    ('MID 10, no market rule (always invested)', np.ones(nD), cash),
    ('+ valuation: NIFTY P/E >= 25 -> at most half in stocks', np.minimum(e_live, np.where(PEd.to_numpy() >= 25, .5, 1.)), None),
    ('+ valuation: NIFTY P/E in top 10% of its last 10 years -> at most half', np.minimum(e_live, np.where(PEd.to_numpy() >= pe10.to_numpy(), .5, 1.)), None),
    ('+ valuation: NIFTY P/E >= 28 -> all out', np.minimum(e_live, np.where(PEd.to_numpy() >= 28, 0., 1.)), None),
    ('+ Faber: NIFTY 50 below 10-month average -> all out', np.minimum(e_live, np.where(below10, 0., 1.)), None),
    ('+ crash trigger: NIFTY 5-day fall >= 7% -> all out for 20 days', np.minimum(e_live, np.where(crash, 0., 1.)), None),
    ('Dual momentum: breadth rule, outside money in best of gold/gilt/liquid (12M)', e_live, grow(e_live, DUAL)),
    ('Dual momentum + absolute: all out to best of gold/gilt/liquid when stocks trail liquid fund (12M)', np.minimum(e_live, np.where(abs_off, 0., 1.)), 'dual'),
]
rows = []; YR = {}
nb = nif[nif.index >= sb.TRADE_FROM]
bst, _ = sb.stats(nb)
def line(name, nav, extra=None):
    st_, _ = sb.stats(nav)
    r = {'v': name, 'cagr': st_['cagr'], 'maxdd': st_['maxdd'], 'worst_year': st_['worst_year'],
         'p05_12': rc.part_cagr(nav, '2005-01-01', '2013-01-01'), 'p13_20': rc.part_cagr(nav, '2013-01-01', '2021-01-01'), 'p21': rc.part_cagr(nav, '2021-01-01', '2100-01-01'),
         'y2008': rc.year_ret(nav, 2008), 'y2020': rc.year_ret(nav, 2020),
         'dd0809': (lambda s: (s / s.cummax() - 1).min())(nav[(nav.index >= '2007-10-01') & (nav.index < '2009-07-01')]),
         'dd2020': (lambda s: (s / s.cummax() - 1).min())(nav[(nav.index >= '2020-01-01') & (nav.index < '2020-07-01')])}
    if extra: r.update(extra)
    return r
rows.append(line('NIFTY 50 (price, before tax)', nb))
for name, e, gr in VARS:
    try:
        if gr is None: gr = grow(e, gret)
        if isinstance(gr, str): gr = grow(e, DUAL)
        sim = rc.make_sim(gr, STDOWN, 20)
        out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RK, e, sigs(e)[k], 10, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
        for a_, b_ in [(0, 10), (5, 15)]:
            nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; ta = np.array(out[a_][1] + out[b_][1], float)
            rows.append(line(name, nav, {'pair': a_, 'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2}))
            if a_ == 0: YR[name] = nav.resample('YE').last().pct_change()
        sb.log(name, f'{time.time()-t0:.0f}s')
    except Exception: traceback.print_exc()
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'r17_long_runs.csv'), index=False)
pd.DataFrame(YR).to_csv(os.path.join(sb.RES, 'r17_long_yearly.csv'))
S = R.groupby('v', sort=False).mean(numeric_only=True).reset_index()
OUT += [f'# 17 Dec research batch B: MID 10 from {sb.TRADE_FROM.date()} (items 8a and 4)', '',
        f"Prices {dates[0].date()} to {dates[-1].date()}, {nS} symbols incl. delisted. After tax, 0.3%/side, avg of 2 start-day pairs. "
        f"Gilt: {gilt_name or 'fixed'} ({gnote}); liquid: {liq_name or 'fixed'} ({lnote}). NIFTY P/E to {pe.index[-1].date()}.", '',
        '| version | %/yr | 2005-12 | 2013-20 | 2021-now | worst fall | fall Oct07-Jun09 | 2008 | fall H1 2020 | 2020 | worst year |',
        '|---|---|---|---|---|---|---|---|---|---|---|']
OUT += [f"| {r.v} | {rc.fmt(r.cagr)} | {rc.fmt(r.p05_12)} | {rc.fmt(r.p13_20)} | {rc.fmt(r.p21)} | {rc.fmt(r.maxdd)} | {rc.fmt(r.dd0809)} | {rc.fmt(r.y2008)} | {rc.fmt(r.dd2020)} | {rc.fmt(r.y2020)} | {rc.fmt(r.worst_year)} |" for r in S.itertuples()]
OUT += ['', f"Time out of stocks: valuation>=25 {100*np.mean(PEd.to_numpy()[dates >= sb.TRADE_FROM] >= 25):.0f}% of days, Faber {100*np.mean(below10[dates >= sb.TRADE_FROM]):.0f}%, "
        f"crash trigger {100*np.mean(crash[dates >= sb.TRADE_FROM]):.0f}%, absolute momentum {100*np.mean(abs_off[dates >= sb.TRADE_FROM]):.0f}%.",
        'Dual momentum choice share: ' + ', '.join(f'{k} {100*np.mean([x == k for x in np.array(best_def)[dates >= sb.TRADE_FROM]]):.0f}%' for k in DEF),
        f'Run took {time.time()-t0:.0f}s.']
flush(); print('\n'.join(OUT))
