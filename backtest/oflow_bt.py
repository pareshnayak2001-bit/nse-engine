"""Free "order flow" test (PARESH 5 Dec 2026: can live order flow / earnings estimates be had free?).
Only order-flow data with free daily HISTORY is testable: NSE F&O bhavcopies (futures + options open interest, 2014+)
and NSE participant-wise open interest (FII / DII / Pro / Client long-short positions in index futures).
Run on the LIVE two-half MID 10 (halves on trading day 1 and 11, 25% re-weight band, weekly SuperTrend exit, two-step gold,
6-month IPO rule), after tax, delisted included, 0.3% cost per side, two pairs of halves. Variants:
  stock OI    (F&O stocks only; others untouched) 20-day price change vs 20-day futures OI change:
              skip short build-up (price down, OI up >10%), skip short-covering rallies (price up, OI down >10%),
              long build-up (price up, OI up >10%) moved to the front of the list
  market      added to the breadth rule (can only lower exposure, the rest goes to gold):
              FII index-futures long share (5-day avg) < 30% -> at most 50% in stocks
              NIFTY options put/call OI ratio (5-day avg) < 0.8 -> at most 50% in stocks
Delivery % and volume surges were tested on 4 Dec (factors_bt.py) and are not repeated.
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


# ── F&O open interest from NSE F&O bhavcopies + participant-wise OI (cached in bt_data/fo, bt_data/part) ──
import concurrent.futures as cf, zipfile, io
FD = os.path.join(sb.DATA, 'fo'); PD_ = os.path.join(sb.DATA, 'part'); os.makedirs(FD, exist_ok=True); os.makedirs(PD_, exist_ok=True)
def fo_url(d):
    if d.date() >= core.NEW_FORMAT_FROM:
        return f'https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip'
    m = d.strftime('%b').upper(); return f'https://nsearchives.nseindia.com/content/historical/DERIVATIVES/{d:%Y}/{m}/fo{d:%d}{m}{d:%Y}bhav.csv.zip'
def fo(d):
    p = os.path.join(FD, f'{d:%Y%m%d}.csv')
    if os.path.exists(p): return p
    try: raw = core.http_get(fo_url(d), tries=3, backoff=3)
    except Exception: raw = None
    out = pd.DataFrame(columns=['s', 'kind', 'fut_oi', 'call_oi', 'put_oi'])
    if raw:
        try:
            z = zipfile.ZipFile(io.BytesIO(raw)); x = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str); x.columns = [k.strip() for k in x.columns]
            if 'FinInstrmTp' in x.columns:
                x = x.rename(columns={'FinInstrmTp': 'I', 'TckrSymb': 'S', 'OptnTp': 'T', 'OpnIntrst': 'OI'})
                x['I'] = x['I'].str.strip().map({'STF': 'FUTSTK', 'IDF': 'FUTIDX', 'STO': 'OPTSTK', 'IDO': 'OPTIDX'})
            else:
                x = x.rename(columns={'INSTRUMENT': 'I', 'SYMBOL': 'S', 'OPTION_TYP': 'T', 'OPEN_INT': 'OI'}); x['I'] = x['I'].str.strip()
            x['S'] = x['S'].str.strip(); x['T'] = x['T'].fillna('').str.strip(); x['OI'] = pd.to_numeric(x['OI'], errors='coerce').fillna(0)
            x = x.dropna(subset=['I'])
            x['kind'] = np.where(x['I'].str.endswith('IDX'), 'idx', 'stk')
            x['fut'] = np.where(x['I'].str.startswith('FUT'), x['OI'], 0); x['ce'] = np.where(x['T'] == 'CE', x['OI'], 0); x['pe'] = np.where(x['T'] == 'PE', x['OI'], 0)
            out = x.groupby(['S', 'kind'])[['fut', 'ce', 'pe']].sum().reset_index(); out.columns = ['s', 'kind', 'fut_oi', 'call_oi', 'put_oi']
        except Exception as ex_: print('fo parse fail', d.date(), ex_, flush=True)
    out.to_csv(p, index=False); return p
def part(d):
    p = os.path.join(PD_, f'{d:%Y%m%d}.csv')
    if os.path.exists(p): return p
    try: raw = core.http_get(f'https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{d:%d%m%Y}.csv', tries=3, backoff=3)
    except Exception: raw = None
    r = {}
    if raw:
        try:
            x = pd.read_csv(io.BytesIO(raw), skiprows=1); x.columns = [k.strip() for k in x.columns]
            x = x.set_index(x.columns[0]); x.index = x.index.astype(str).str.strip().str.upper()
            if 'FII' in x.index:
                f = x.loc['FII']; r = {'fii_idx_long': float(f['Future Index Long']), 'fii_idx_short': float(f['Future Index Short'])}
        except Exception as ex_: print('part parse fail', d.date(), ex_, flush=True)
    pd.DataFrame([r]).to_csv(p, index=False); return p
todo = [d for d in dates if d >= pd.Timestamp('2014-09-01')]
with cf.ThreadPoolExecutor(4) as ex: fpaths = list(ex.map(fo, todo))
sb.log('fo files ready', f'{time.time()-t0:.0f}s')
with cf.ThreadPoolExecutor(4) as ex: ppaths = list(ex.map(part, todo))
sb.log('participant files ready', f'{time.time()-t0:.0f}s')
FUT, PCR, FII = {}, {}, {}
for d, p in zip(todo, fpaths):
    try: x = pd.read_csv(p)
    except Exception: continue
    if not len(x): continue
    st_ = x[(x['kind'] == 'stk') & (x['fut_oi'] > 0)]; FUT[d] = st_.drop_duplicates('s').set_index('s')['fut_oi']
    n_ = x[(x['kind'] == 'idx') & (x['s'] == 'NIFTY')]
    if len(n_) and n_['call_oi'].iloc[0] > 0: PCR[d] = n_['put_oi'].iloc[0] / n_['call_oi'].iloc[0]
for d, p in zip(todo, ppaths):
    try: x = pd.read_csv(p)
    except Exception: continue
    if len(x) and 'fii_idx_long' in x.columns and pd.notna(x['fii_idx_long'].iloc[0]):
        FII[d] = x['fii_idx_long'].iloc[0] / (x['fii_idx_long'].iloc[0] + x['fii_idx_short'].iloc[0])
OI = pd.DataFrame(FUT).T.reindex(index=dates, columns=cols)
PCRs = pd.Series(PCR).reindex(dates); FIIs = pd.Series(FII).reindex(dates)
sb.log('F&O days', len(FUT), 'PCR days', len(PCR), 'FII days', len(FII), 'of', len(todo), f'{time.time()-t0:.0f}s')
dOI = OI / OI.shift(20) - 1; dPx = A.ffill(limit=5) / A.ffill(limit=5).shift(20) - 1

def regime(extra):
    """breadth two-step rule; extra (bool array) caps stocks at 50%, the rest in gold like the weak-breadth half."""
    w = weak | extra; e_ = np.where(vweak, 0., np.where(w, .5, 1.))
    g_ = np.where(w | vweak, gret, 1.06 ** (days / 365.25))
    ch = set(int(i) for i in np.nonzero(np.diff(e_) != 0)[0] + 1)
    return e_, g_, {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch for k in sb.OFFSETS}
fiil = (FIIs.rolling(5, min_periods=3).mean() < 0.30).fillna(False).to_numpy()
pcrl = (PCRs.rolling(5, min_periods=3).mean() < 0.80).fillna(False).to_numpy()
REG = {'base': regime(np.zeros(len(dates), bool)), 'fii': regime(fiil), 'pcr': regime(pcrl)}
sb.log('days FII rule on', int(fiil.sum()), 'days PCR rule on', int(pcrl.sum()), 'breadth weak', int(weak.sum()))

def cat(t, x):
    o, p_ = dOI.at[t, x], dPx.at[t, x]
    if pd.isna(o) or pd.isna(p_): return ''
    if p_ > 0 and o > .10: return 'long_buildup'
    if p_ > 0 and o < -.10: return 'short_covering'
    if p_ < 0 and o > .10: return 'short_buildup'
    if p_ < 0 and o < -.10: return 'long_unwinding'
    return 'flat_oi'
def ranked(t, mode):
    s = core.momentum_scores(F, t, c, P)
    i = list(s.index)
    if mode in ('base', 'fii', 'pcr') or not len(i): return i
    if mode == 'skip_short': return [x for x in i if cat(t, x) != 'short_buildup']
    if mode == 'skip_cover': return [x for x in i if cat(t, x) != 'short_covering']
    if mode == 'long_first':
        top = i[:20]; lb = [x for x in top if cat(t, x) == 'long_buildup']
        return lb + [x for x in top if x not in lb] + i[20:]

MODES = {'MID 10 live (two halves + 25% band)': 'base',
         'Skip short build-up (price down, futures OI up >10%)': 'skip_short',
         'Skip short-covering rallies (price up, OI down >10%)': 'skip_cover',
         'Long build-up first (price up, OI up >10%, within top 20)': 'long_first',
         'Breadth rule + FII index-futures long share <30% -> half gold': 'fii',
         'Breadth rule + NIFTY put/call OI ratio <0.8 -> half gold': 'pcr'}
REGOF = {k: (m if m in REG else 'base') for k, m in MODES.items()}
need = sorted(set().union(*[set().union(*REG[r][2].values()) for r in REG]))
RKS = {k: {} for k in MODES}
for n_, d in enumerate(x for x in need if dates[x] >= pd.Timestamp('2014-12-15')):
    base_ = None
    for k, m in MODES.items():
        if m in REG:
            base_ = base_ or [ci[s] for s in ranked(dates[d], 'base')[:60]]; RKS[k][d] = base_
        else: RKS[k][d] = [ci[s] for s in ranked(dates[d], m)[:60]]
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')
chg_note = []
for k in list(MODES)[1:4]:
    diff = np.mean([len(set(RKS[k][d][:10]) - set(RKS['MID 10 live (two halves + 25% band)'][d][:10])) for d in RKS[k]])
    chg_note.append(f'{k}: {diff:.2f} of the top 10 differ on an average signal day')

# info: what each OI state did next (MID 10 top-10 picks on month starts, next 21 trading days), NIFTY after FII/PCR readings
Cff = A.ffill(limit=5); fwd = Cff.shift(-21) / Cff - 1
rec = []
for d in sorted(SIG[0]):
    if dates[d] < pd.Timestamp('2015-01-01') or d + 21 >= len(dates): continue
    for j in RKS['MID 10 live (two halves + 25% band)'][d][:10]:
        t = dates[d]; rec.append({'cat': cat(t, cols[j]) or 'not F&O', 'r': fwd.iat[d, j]})
RC = pd.DataFrame(rec).groupby('cat')['r'].agg(['count', 'mean', 'median', lambda x: (x > 0).mean()])
nf = I['NIFTY50'].reindex(dates).ffill(); nfw = nf.shift(-21) / nf - 1
def buckets(sig, name):
    x = pd.DataFrame({'s': sig.rolling(5, min_periods=3).mean(), 'r': nfw}).dropna()
    if len(x) < 100: return f'{name}: not enough data ({len(x)} days)'
    x['q'] = pd.qcut(x['s'], 5, labels=['lowest', 'low', 'mid', 'high', 'highest'])
    g = x.groupby('q', observed=True).agg(lo=('s', 'min'), hi=('s', 'max'), r=('r', 'mean'), up=('r', lambda v: (v > 0).mean()))
    return f'{name} (5-day avg, {len(x)} days) -> NIFTY next 21 days: ' + '; '.join(f'{q} {r.lo:.2f}-{r.hi:.2f}: {100*r.r:+.1f}% avg, up {100*r.up:.0f}%' for q, r in g.iterrows())
info = [buckets(FIIs, 'FII index-futures long share'), buckets(PCRs, 'NIFTY put/call OI ratio')]

def w_equal(target, d): return {j: 1.0 / N for j in target}
def w_ivol(target, d):
    t = list(target); v = np.array([VOL[d, j] for j in t]); v = np.where(np.isfinite(v) & (v > 0), v, np.nanmedian(v))
    x = (1 / v) / (1 / v).sum() * len(t) / N
    for _ in range(3): x = np.minimum(x, 1.5 / N); x = x / x.sum() * len(t) / N
    return dict(zip(t, x))

src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('goal = value * w', 'goal = value * ex_ * WD.get(j, 1.0 / N)'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * (1 + BAND) and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * (1 + BAND) + 1:'),
             ('pending = (set(target), expo[d] if regime else 1.0)', 'pending = (set(target), expo[d] if regime else 1.0); WD.clear(); WD.update(WFN(target, d))')]:
    assert a in src, a; src = src.replace(a, b)

def make(keep=20, band=0.02, wfn=w_equal, cost=0.003, grow=None):
    ns = dict(sb.__dict__); ns.update(GROW=grow, STDOWN=STDOWN, KEEP=keep, BAND=band, WFN=wfn, WD={}, COST=cost); exec(src, ns)
    return ns['simulate']

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')
rows = []; yearly = {}
for name in MODES:
    e_, g_, S_ = REG[REGOF[name]]; sim = make(band=0.25, grow=g_)
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[name], e_, S_[k], N, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st, y = sb.stats(nav); tr = out[a_][1] + out[b_][1]
        rows.append({'v': name, 'offset': f'{a_}+{b_}', **st, 'win': np.mean(np.array(tr) > 0), 'trades': len(tr) / 2,
                     'exits': (out[a_][2] + out[b_][2]) / 2, 'tax': (out[a_][3] + out[b_][3]) / 2})
        if a_ == 0: yearly[name] = y
    sb.log(name, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'oflow_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'oflow_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean'),
        exits=('exits', 'mean'), tax=('tax', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# MID 10 free order-flow test (F&O OI, FII positions, PCR) ({sb.TRADE_FROM.date()} to {dates[-1].date()}; two-half MID 10 + 25% band, SuperTrend exit, two-step gold; after tax, delisted included, 2 pairs of halves)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Run took {time.time()-t0:.0f}s.", '',
     '| Variant | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | SuperTrend exits | tax paid Rs (on 10 L) |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {r.exits:.0f} | {r.tax:,.0f} |" for r in S.itertuples()]
L += [''] + chg_note + ['', '## What happened next (info)', '', 'MID 10 top-10 picks by 20-day OI state, next 21 trading days:', '', RC.round(3).to_string(), ''] + info + ['', "Today's top 10: " + '; '.join(f"{k}: {', '.join(cols[j] for j in RKS[k][max(RKS[k])][:10])}" for k in MODES)]
open(os.path.join(sb.RES, 'oflow_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
