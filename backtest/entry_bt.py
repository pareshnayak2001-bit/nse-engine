"""Entry-filter test (PARESH 9 Dec 2026, after the ChartsMaze screens: "can it increase our chances of getting more return").
Three ideas from those screens, tried on top of the live MID 10 and GROWTH 10 rules (same harness as excellent_bt.py: two
half-portfolios day 1 + 11, 25% band, weekly SuperTrend(10,3) exit, two-step breadth gold, 0.3%/side, after tax, delisted in prices):
  * ACCUMULATION (volume footprint): skip a pick whose up-day turnover is below its down-day turnover over 50 days (also < 0.8).
  * BIG VOLUME DAY (highest volume in a year): stocks whose biggest turnover day of the last 252 came in the last 21 days, on an up
    day, move to the front of the top 20.
  * RESULTS DUE: skip a pick whose results come out within the next 3 trading days (dates = Screener chart points, which are dated
    on the results day; SEBI makes companies announce the board meeting days ahead, so this is known in time).
A filter is worth switching on only if it wins in BOTH halves and the worst fall is not deeper.
Part 2: a screen scorecard. Every Friday since 2015, the stocks each screen picks (liquid, Rs 5 Cr/day+) and their next 1 and 3 months
vs NIFTY 500, before costs."""
import os, sys, time, inspect, json, re, collections
from concurrent.futures import ThreadPoolExecutor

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


sb.TRADE_FROM = pd.Timestamp(os.environ.get('FROM', '2018-01-01'))
need = sorted((set().union(*SIG.values()) | set(int(x) for x in last_day.to_numpy())))
need = [x for x in need if dates[x] >= sb.TRADE_FROM - pd.Timedelta(days=20)]
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}
PW = {'min_turnover_cr': 3, 'size_rank': [101, 750], 'ipo_min_days': 126}     # wider: smaller companies like RPEL

# 1) symbols that ever made the mid+small (then the wider) uptrend list at a month-end -> fetch Screener page + charts
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=40)))
U = set(); UW = set()
for d in me:
    U |= set(core.momentum_scores(F, dates[d], c, PS).index); UW |= set(core.momentum_scores(F, dates[d], c, PW).index)
UW = set()   # only the mid+small list is needed here
sb.log('symbols to fetch', len(U), 'wider extra', len(UW))
SD = os.path.join(sb.DATA, 'screener'); GD = os.path.join(sb.DATA, 'screener_g'); os.makedirs(SD, exist_ok=True); os.makedirs(GD, exist_ok=True)
GAP = float(os.environ.get('SCREENER_GAP', '3'))
def get(url):
    time.sleep(GAP)
    try: return core.http_get(url, tries=3, backoff=20)
    except Exception: return None
def fetch(sym):
    hp, gp_ = os.path.join(SD, sym + '.html'), os.path.join(GD, sym + '.json')
    have_g = os.path.exists(gp_); saved = os.path.exists(hp)
    if (saved or os.path.exists(hp + '.none')) and have_g: return
    q = urllib.parse.quote(sym, safe=''); out = {}
    for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
        raw = get(url)
        if not raw: continue
        if not saved and raw.count(b'<td') > 60: open(hp, 'wb').write(raw); saved = True
        if not have_g and not out.get('eps'):
            m = re.search(rb'data-company-id="(\d+)"', raw)
            if m:
                cid = m.group(1).decode()
                for key, qq in [('eps', 'Price+to+Earning-Median+PE-EPS'), ('sales', 'Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales')]:
                    r = get(f'https://www.screener.in/api/company/{cid}/chart/?q={qq}&days=4000&consolidated={cons}')
                    try: j = json.loads(r) if r else {}
                    except Exception: j = {}
                    for ds in j.get('datasets', []):
                        if ds.get('metric') in ('EPS', 'Sales') or (key == 'sales' and 'sales' not in out and str(ds.get('metric')) != 'Market Cap to Sales' and 'Median' not in str(ds.get('label', ''))):
                            out[key] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
        if saved and (have_g or out.get('eps')): break
    if not saved: open(hp + '.none', 'w').write('none')
    if not have_g: json.dump(out, open(gp_, 'w'))
import urllib.parse
deadline = time.time() + 60 * float(os.environ.get('FETCH_MIN', '200'))
for grp in (sorted(U), sorted(UW)):
    todo = [s for s in grp if not ((os.path.exists(os.path.join(SD, s + '.html')) or os.path.exists(os.path.join(SD, s + '.html.none'))) and os.path.exists(os.path.join(GD, s + '.json')))]
    sb.log('to download', len(todo))
    with ThreadPoolExecutor(int(os.environ.get('THREADS', '2'))) as ex:
        for i, _ in enumerate(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo)):
            if i % 100 == 0: sb.log('fetched', i, f'{time.time()-t0:.0f}s')

# 2a) quarterly TTM growth (chart)
GS = {}
for s in U | UW:
    p = os.path.join(GD, s + '.json')
    if not os.path.exists(p): continue
    j = json.load(open(p)); g = {}
    for k in ('eps', 'sales'):
        v = j.get(k) or []
        if len(v) >= 2: g[k] = (np.array(pd.to_datetime([x[0] for x in v]).values.astype('datetime64[D]')), np.array([x[1] for x in v]))
    if g: GS[s] = g
LAG = np.timedelta64(7, 'D')
def yoy(s, k, t):
    g = GS.get(s, {}).get(k)
    if g is None: return np.nan
    dts, v = g; i = np.searchsorted(dts, np.datetime64(t, 'D') - LAG, side='right') - 1
    if i < 0 or (np.datetime64(t, 'D') - dts[i]) > np.timedelta64(200, 'D'): return np.nan
    j = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
    if j < 0 or (dts[i] - dts[j]) > np.timedelta64(420, 'D') or v[j] <= 0: return np.nan
    return v[i] / v[j] - 1


# 3) signals from prices and turnover (turnover in rupees stands in for volume: bhavcopy history has no share count here)
TVf = TV.reindex_like(A).fillna(0.0)
ret1 = Cf / Cf.shift(1) - 1
upv = TVf.where(ret1 > 0, 0.0).rolling(50, min_periods=40).sum(); dnv = TVf.where(ret1 < 0, 0.0).rolling(50, min_periods=40).sum()
UD = (upv / dnv.replace(0, np.nan))
hvd = (TVf >= TVf.rolling(252, min_periods=200).max()) & (ret1 > 0) & (TVf > 0)
HVY = hvd.astype(float).rolling(21, min_periods=1).max() > 0
dv = dates.values.astype('datetime64[D]'); RES = np.zeros((nD, nS), bool); nres = 0
for sym, g in GS.items():
    if 'eps' not in g or sym not in ci: continue
    j = ci[sym]
    for t_ in g['eps'][0]:
        dr = int(np.searchsorted(dv, t_))
        if dr >= nD: continue
        RES[max(0, dr - 3):dr + 1, j] = True; nres += 1       # on signal day d, results fall in d..d+3
sb.log('results days', nres, 'stocks with dates', len(GS))
UDn, HVn = UD.to_numpy(), HVY.to_numpy()

RKS = collections.defaultdict(dict); FILT = collections.Counter(); ME_SET = set(me)
need = sorted(set(need) | set(me))
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS)
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}, dtype=float); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index}, dtype=float)
    G50 = (eg >= 0.5) & (sg >= 0.3)
    t50 = list(ls.index[:50]); g10 = [s for s in t50 if G50.get(s, False)] + [s for s in t50 if not G50.get(s, False)]
    for base, lst in (('mid', list(lm.index)), ('g10', g10)):
        top = lambda idx: [ci[s] for s in idx[:60]]
        ud = lambda s: UDn[d, ci[s]]; hv = lambda s: bool(HVn[d, ci[s]]); rs_ = lambda s: bool(RES[d, ci[s]])
        RKS[base][d] = top(lst)
        RKS[base + '_acc1'][d] = top([s for s in lst if not (ud(s) < 1.0)])
        RKS[base + '_acc08'][d] = top([s for s in lst if not (ud(s) < 0.8)])
        t20 = lst[:20]; RKS[base + '_hv'][d] = top([s for s in t20 if hv(s)] + [s for s in t20 if not hv(s)] + lst[20:])
        RKS[base + '_res'][d] = top([s for s in lst if not rs_(s)])
        RKS[base + '_acc1res'][d] = top([s for s in lst if not (ud(s) < 1.0) and not rs_(s)])
        if d in SIG[0]:
            FILT[base + ' acc<1'] += sum(ud(s) < 1.0 for s in lst[:10]); FILT[base + ' acc<0.8'] += sum(ud(s) < 0.8 for s in lst[:10])
            FILT[base + ' hv in top20'] += sum(hv(s) for s in t20); FILT[base + ' results due'] += sum(rs_(s) for s in lst[:10]); FILT[base + ' signals'] += 1
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * 1.25 and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * 1.25 + 1:')]:
    assert a in src, a; src = src.replace(a, b)
def make(keep):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=keep); exec(src, ns); return ns['simulate']
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
LBL = {'': 'live rules', '_acc1': '+ skip if up-day volume < down-day volume (50 days)', '_acc08': '+ skip if up/down volume < 0.8',
       '_hv': '+ biggest-volume-of-the-year up day in last month moves to the front of the top 20', '_res': '+ skip if results due within 3 trading days',
       '_acc1res': '+ volume skip (<1) AND results skip'}
VAR = [(f"{'MID 10' if b == 'mid' else 'GROWTH 10'} {LBL[k]}", b + k, 10) for b in ('mid', 'g10') for k in LBL]
rows = []; yearly = {}
sim = make(20)
for name, key, n in VAR:
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], n, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, y = sb.stats(nav); ta = np.array(out[a_][1] + out[b_][1], float)
        rows.append({'v': name, **st_, 'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2})
        if a_ == 0: yearly[name] = y
    sb.log(name, f'{time.time()-t0:.0f}s')
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'entry_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'entry_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
# verdict per filter: wins both halves vs its base, worst fall not deeper by more than 1 pt
V = []
for r in S.itertuples():
    base = S[S.v == r.v.split(' + ')[0].replace(' live rules', '') + ' live rules'] if ' + ' in r.v else None
    if base is None or base.empty: V.append(''); continue
    b0 = base.iloc[0]; ok = r.a > b0.a and r.b > b0.b and r.dd >= b0.dd - 0.01
    V.append('PASS' if ok else 'no')
S['verdict'] = V
L = [f'# Entry filters from the ChartsMaze screens vs live MID 10 and GROWTH 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}; live execution, after tax)', '',
     f"NIFTY 500: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Results dates for {len(GS)} stocks. Run took {time.time()-t0:.0f}s. "
     'PASS = beats its live version in BOTH halves and the average worst fall is not more than 1 point deeper.', '',
     '| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | verdict |',
     '|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {r.verdict} |" for r in S.itertuples()]
L += ['', '## How often each filter touched the picks (per rebalance, top 10)', '']
for b in ('mid', 'g10'):
    n = max(FILT[b + ' signals'], 1)
    L.append(f"- {'MID 10' if b == 'mid' else 'GROWTH 10'}: volume < 1 on {FILT[b+' acc<1']/n:.1f} of 10, < 0.8 on {FILT[b+' acc<0.8']/n:.1f}, results due on {FILT[b+' results due']/n:.2f}, big-volume day in top 20 on {FILT[b+' hv in top20']/n:.1f} ({n} rebalances)")

# 4) screen scorecard: every Friday since 2015, liquid stocks (Rs 5 Cr/day, price 20+, 1 year of history)
sb.log('scorecard')
ema200 = Cf.ewm(span=200, adjust=False, min_periods=180).mean()
up50 = Cf > F['dma50']; adv = F['adv']; liq = (adv >= 5e7) & (Cf >= 20) & (F['n'] >= 250)
rng = Hf - Lf; Hp, Lp = Hf.shift(1), Lf.shift(1)
Of = O.reindex_like(A)
wk_rsi = lambda s: (lambda d_: 100 - 100 / (1 + d_.clip(lower=0).ewm(alpha=1/14, adjust=False, min_periods=14).mean() / (-d_.clip(upper=0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean()))(s.diff())
rw = wk_rsi(Wc); Mc = Cf.groupby(dates.to_period('M')).last(); rm = wk_rsi(Mc)
day_w = pd.Series(wkey, index=dates); day_m = pd.Series(dates.to_period('M'), index=dates)
RW = rw.shift(1).reindex(day_w.values).set_axis(dates)      # last COMPLETED week / month (no peeking)
RM = rm.shift(1).reindex(day_m.values).set_axis(dates)
hi120 = Hf.rolling(120, min_periods=100).max(); touch = (Hf >= 0.98 * hi120).rolling(120, min_periods=100).sum()
gl = Hp.where(Of > Hp * 1.01).ffill(limit=20)
r63 = Cf / Cf.shift(63) - 1; mrank = r63.where(liq).rank(axis=1, ascending=False)
wc3 = Wc.rolling(3).max() / Wc.rolling(3).min() - 1; W3 = wc3.reindex(day_w.values).set_axis(dates)
SCR = {
    'Inside bar (daily, uptrend)': (Hf <= Hp) & (Lf >= Lp) & up50,
    'NR7 (narrowest of 7 days, uptrend)': (rng <= rng.rolling(7).min()) & up50,
    'Volume surge (3x turnover, up 3%+)': (TVf >= 3 * adv) & (ret1 >= 0.03),
    'Gap-up (opened above yesterday high, up 4%+, 2x turnover)': (Of > Hp) & (ret1 >= 0.04) & (TVf >= 2 * adv),
    'Gap filling (back near a gap of the last 20 days)': (Cf <= gl * 1.02) & (Cf >= gl * 0.97),
    'Shakeout 200 EMA (below it in last 5 days, back above today)': ((Cf / ema200).rolling(5).min() < 0.99) & (Cf > ema200) & (Cf.shift(25) > ema200.shift(25)),
    'Biggest volume day of the year, up day, last month': HVY & up50,
    'Accumulation (up-day volume 1.5x down-day, 50 days, above 200 DMA)': (UD >= 1.5) & (Cf > F['dma200']),
    'Near resistance (3+ touches of a 6-month ceiling, within 5% below)': (touch >= 3) & (Cf >= 0.95 * hi120) & (Cf < 0.995 * hi120),
    'Momentum top 100 (3-month return)': mrank <= 100,
    'Weekly AND monthly RSI above 60': (RW > 60) & (RM > 60),
    'Near 52-week high (within 5%, uptrend)': (Cf >= 0.95 * F['hi52']) & up50,
    '3 weeks tight (weekly closes within 1.5%)': (W3 <= 0.015) & up50,
}
fri = [int(x) for x in last_day.to_numpy() if dates[x] >= pd.Timestamp('2015-01-01')]
N5 = I['NIFTY500'].reindex(dates).ffill().to_numpy(); Cn = Cf.to_numpy(); Lq = liq.to_numpy()
def fwd(mask):
    r1, r3, b1, b3 = [], [], [], []
    for d in fri:
        js = np.nonzero(mask[d] & Lq[d])[0]
        for h, rr, bb in ((21, r1, b1), (63, r3, b3)):
            if d + h >= nD or not len(js): continue
            x = Cn[d + h, js] / Cn[d, js] - 1; x = x[np.isfinite(x)]; bx = N5[d + h] / N5[d] - 1
            rr.extend(x - bx); bb.extend(x > bx)
    return len(r3), np.mean(r1) if r1 else np.nan, np.mean(b1) if b1 else np.nan, np.mean(r3) if r3 else np.nan, np.mean(b3) if b3 else np.nan
SC = [('All liquid stocks (baseline)', *fwd(np.ones((nD, nS), bool)))]
for k, m in SCR.items():
    SC.append((k, *fwd(m.fillna(False).to_numpy().astype(bool)))); sb.log('scored', k)
base3 = SC[0][4]
SCD = pd.DataFrame(SC, columns=['screen', 'n', 'ex1', 'beat1', 'ex3', 'beat3']); SCD.to_csv(os.path.join(sb.RES, 'entry_scorecard.csv'), index=False)
L += ['', '## Screen scorecard (every Friday 2015-now, next 1 and 3 months vs NIFTY 500, before costs)', '',
      '"Edge" = 3-month excess return at least 1 point above the baseline AND beats NIFTY 500 more often than the baseline. Before costs; a screen with no edge here cannot have one after costs.', '',
      '| Screen | stock-weeks | 1M vs NIFTY 500 | beat 1M | 3M vs NIFTY 500 | beat 3M | edge? |', '|---|---|---|---|---|---|---|']
for r in SCD.itertuples():
    edge = '' if r.Index == 0 else ('yes' if (r.ex3 >= SCD.ex3[0] + 0.01 and r.beat3 > SCD.beat3[0]) else 'no')
    L.append(f'| {r.screen} | {r.n} | {p(r.ex1)}% | {p(r.beat1)}% | {p(r.ex3)}% | {p(r.beat3)}% | {edge} |')
J = {'date': str(dates[-1].date()), 'filters': [dict(v=r.v, cagr=float(r.cagr), a=float(r.a), b=float(r.b), dd=float(r.dd), verdict=r.verdict) for r in S.itertuples()],
     'scorecard': [dict(screen=r.screen, n=int(r.n), ex1=float(r.ex1), beat1=float(r.beat1), ex3=float(r.ex3), beat3=float(r.beat3)) for r in SCD.itertuples()]}
clean = lambda o: {k: clean(v) for k, v in o.items()} if isinstance(o, dict) else [clean(v) for v in o] if isinstance(o, list) else (None if isinstance(o, float) and not np.isfinite(o) else o)
json.dump(clean(J), open(os.path.join(sb.RES, 'entry_bt.json'), 'w'))
open(os.path.join(sb.RES, 'entry_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
