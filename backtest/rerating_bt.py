"""PE RE-RATING after EPS growth (PARESH 12 Dec 2026, Caplin Point example): "if EPS is increasing and PE is decreasing, and suddenly
PE increases by some percentage, there is a very good chance the stock will jump".

Signal (point in time; TTM EPS from Screener's chart, each point used LAG days after its date, default 60 = no look-ahead):
  COMPRESSION over the 6 months before last month (t-7m .. t-1m): TTM EPS up >= 10% and rising at each step (t-7m <= t-4m <= t-1m),
  P/E (close / TTM EPS) down >= 10% and not rising in the last 3 of those months.
  TRIGGER at t: P/E now >= (1 + X) x P/E a month ago (X = 10 / 15 / 20%), EPS not lower than a month ago and above a year ago.
  Because EPS barely moves in a month, a P/E jump is a price jump: the control "price +X% in a month, any history" tells whether the
  compression history adds anything.
1) Event study: every trigger (one per stock per 3 months), forward 1/3/6-month returns vs all stocks with EPS data that day, both halves.
2) Portfolios with the live MID 10 machinery (two half-portfolios day 1 + 11, 25% band, weekly SuperTrend(10,3) exit, two-step breadth
   gold, keep 2x, 0.3%/side, after tax, delisted stocks in prices), from FROM (default 2017-01, Screener charts start ~Dec 2015).
"""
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


sb.TRADE_FROM = pd.Timestamp(os.environ.get('FROM', '2017-01-01'))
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
UW -= U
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
ALLG = set(f[:-5] for f in os.listdir(GD) if f.endswith('.json')) & set(cols)   # every cached chart (earlier tests too)
for s in ALLG:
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


sb.log('chart EPS for', len(GS), 'stocks')

# 3) daily panels: TTM EPS known at each day (LAG days after its date, stale after 200 days) and P/E = close / EPS
ELAG = int(os.environ.get('LAG', '60'))
Cfull = A.ffill(); Cn = Cf.to_numpy()
EP = np.full((nD, nS), np.nan)
dv = dates.values.astype('datetime64[D]')
for s, g in GS.items():
    if 'eps' not in g: continue
    dts, v = g['eps']; j = ci[s]
    k = np.searchsorted(dts + np.timedelta64(ELAG, 'D'), dv, side='right') - 1
    ok = k >= 0; kk = np.where(ok, k, 0)
    age = dv - (dts[kk] + np.timedelta64(ELAG, 'D'))
    EP[:, j] = np.where(ok & (age <= np.timedelta64(200, 'D')), v[kk], np.nan)
HAS = np.isfinite(EP).any(axis=0)
PE = np.where(EP > 0, Cn / EP, np.nan)
ADV = F['adv'].to_numpy(); LIQ = np.nan_to_num(ADV) >= 1e7          # Rs 1 Cr/day for the event study
def sh(x, k):
    o = np.full_like(x, np.nan); o[k:] = x[:-k]; return o
with np.errstate(invalid='ignore', divide='ignore'):
    e0, e1, e4, e7, e12 = EP, sh(EP, 21), sh(EP, 84), sh(EP, 147), sh(EP, 252)
    p0, p1, p4, p7, p12 = PE, sh(PE, 21), sh(PE, 84), sh(PE, 147), sh(PE, 252)
    pos = (e0 > 0) & (e1 > 0) & (e7 > 0) & (e12 > 0)
    COMP = pos & (e1 >= 1.10 * e7) & (e1 >= e4) & (e4 >= e7) & (p1 <= 0.90 * p7) & (p1 <= p4 * 1.02)
    EPSOK = (e0 >= e1) & (e0 > e12)
    PJ = p0 / p1 - 1                       # P/E change over the last month
    PRJ = Cn / sh(Cn, 21) - 1              # price change over the last month
    EPPE = pos & (e0 > e4) & (e4 > e7) & (e0 >= 1.15 * e12) & (p0 <= 0.9 * p12)   # the app's EPS up / P/E down idea (8 Dec test)
    D200 = Cn > F['dma200'].to_numpy()
TRIG = {x: COMP & EPSOK & (PJ >= x) for x in (0.10, 0.15, 0.20)}
DATA_OK = LIQ & np.isfinite(PE) & (EP > 0)
for x in TRIG: TRIG[x] &= LIQ
sb.log('trigger days', {k: int(v.sum()) for k, v in TRIG.items()}, 'compression days', int((COMP & LIQ).sum()))

# 4) event study (first day per stock, then 63 sessions quiet), forward returns before costs
def events(M, gap=63):
    ev = []
    for j in np.nonzero(M.any(axis=0))[0]:
        last = -10 ** 9
        for d in np.nonzero(M[:, j])[0]:
            if d - last >= gap: ev.append((d, j)); last = d
    return ev
H_ = {'1M': 21, '3M': 63, '6M': 126}
FWD = {}
Cfa = Cfull.to_numpy()
for k, h in H_.items():
    f_ = np.full((nD, nS), np.nan); f_[:-h] = Cfa[h:] / Cfa[:-h] - 1; FWD[k] = f_
BASE = {k: np.array([np.nanmean(np.where(DATA_OK[d], FWD[k][d], np.nan)) if DATA_OK[d].any() else np.nan for d in range(nD)]) for k in H_}
nifty = I['NIFTY500'].reindex(dates).ffill().to_numpy()
NB = {k: np.r_[nifty[h:] / nifty[:-h] - 1, np.full(h, np.nan)] for k, h in H_.items()}
EV_FROM = int(np.searchsorted(dates.values, np.datetime64('2016-09-01')))
GROUPS = [('🔄 Re-rating, P/E +10% in a month', TRIG[0.10]), ('🔄 Re-rating, P/E +15% in a month', TRIG[0.15]), ('🔄 Re-rating, P/E +20% in a month', TRIG[0.20]),
          ('🔄 Re-rating +15% AND above 200-day avg', TRIG[0.15] & D200),
          ('Control: price +15% in a month, any history', DATA_OK & (PRJ >= 0.15)),
          ('Control: price +15% in a month, EPS growing (no compression needed)', DATA_OK & EPSOK & (PRJ >= 0.15)),
          ('Compression only (EPS up, P/E down 6 months), no jump yet', COMP & LIQ & ~(PJ >= 0.10)),
          ('EPS up / P/E down list (app, 8 Dec idea)', EPPE & LIQ)]
ER = []; EVS = {}
def evrow(name, ev, part=''):
    r = {'group': name, 'part': part, 'events': len(ev)}
    for k in H_:
        v = np.array([FWD[k][d, j] for d, j in ev]); b = np.array([BASE[k][d] for d, j in ev]); n_ = np.array([NB[k][d] for d, j in ev])
        m = np.isfinite(v) & np.isfinite(b)
        r[k] = np.nanmean(v[m]) if m.any() else np.nan; r[k + ' med'] = np.nanmedian(v[m]) if m.any() else np.nan
        r[k + ' vs all'] = np.nanmean(v[m] - b[m]) if m.any() else np.nan; r[k + ' beat'] = np.mean(v[m] > b[m]) if m.any() else np.nan
        mm_ = m & np.isfinite(n_); r[k + ' vs N500'] = np.nanmean(v[mm_] - n_[mm_]) if mm_.any() else np.nan
    return r
mid = int(np.searchsorted(dates.values, np.datetime64('2021-01-01')))
for name, M in GROUPS:
    M = M.copy(); M[:EV_FROM] = False
    ev = events(M); EVS[name] = ev
    ER.append(evrow(name, ev, 'all'))
    ER.append(evrow(name, [x for x in ev if x[0] < mid], '2017-20'))
    ER.append(evrow(name, [x for x in ev if x[0] >= mid], '2021-now'))
ER = pd.DataFrame(ER); ER.to_csv(os.path.join(sb.RES, 'rerating_events.csv'), index=False)
# per-year 3M excess of the main signal
YR = collections.defaultdict(list)
for d, j in EVS['🔄 Re-rating, P/E +15% in a month']:
    if np.isfinite(FWD['3M'][d, j]) and np.isfinite(BASE['3M'][d]): YR[dates[d].year].append(FWD['3M'][d, j] - BASE['3M'][d])
sb.log('events done', f'{time.time()-t0:.0f}s')

# Caplin Point (PARESH's chart) and last signals
cap = []
if 'CAPLIPOINT' in ci:
    j = ci['CAPLIPOINT']
    for x in (0.10, 0.15):
        cap.append((x, [str(dates[d].date()) for d, jj in events(np.where(np.arange(nS) == j, TRIG[x], False))]))
    cap_pe = pd.Series(PE[:, j], index=dates).resample('QE').last().dropna()
    cap_eps = pd.Series(EP[:, j], index=dates).resample('QE').last().dropna()
RECENT = np.zeros((nD, nS), bool)
cs = np.cumsum(TRIG[0.15].astype(np.int32), axis=0); w = 42
RECENT[w:] = (cs[w:] - cs[:-w]) > 0; RECENT[:w] = cs[:w] > 0
RECENT10 = np.zeros((nD, nS), bool); cs = np.cumsum(TRIG[0.10].astype(np.int32), axis=0)
RECENT10[w:] = (cs[w:] - cs[:-w]) > 0; RECENT10[:w] = cs[:w] > 0
TODAY = []
for j in np.nonzero(RECENT[-1])[0]:
    dl = nD - 1 - int(np.argmax(TRIG[0.15][::-1, j]))
    TODAY.append((cols[j], str(dates[dl].date()), round(float(PJ[dl, j] * 100), 1), round(float(PE[-1, j]), 1)))
TODAY.sort(key=lambda x: x[1], reverse=True)
pd.DataFrame(TODAY, columns=['symbol', 'signal_date', 'pe_jump_pct', 'pe_now']).to_csv(os.path.join(sb.RES, 'rerating_today.csv'), index=False)

# 5) portfolios
RKS = collections.defaultdict(dict); ME_SET = set(me)
need = sorted(set(need) | set(me)); CNT = []
SC = (F['r6m'] / F['vol']).to_numpy()
rk_wide = lambda d, M: [j for j in np.argsort(-np.nan_to_num(SC[d], nan=-9e9)) if M[d, j] and np.nan_to_num(ADV[d, j]) >= 5e7 and np.isfinite(SC[d, j])]
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS); lw = core.momentum_scores(F, t, c, PW)
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index})
    G50 = (eg >= 0.5) & (sg >= 0.3)
    top = lambda idx: [ci[s] for s in idx[:60]]
    rr = lambda s: bool(RECENT[d, ci[s]]); rr10 = lambda s: bool(RECENT10[d, ci[s]])
    t50 = list(ls.index[:50]); first = lambda lst, f: [s for s in lst if f(s)] + [s for s in lst if not f(s)]
    gw = lambda s: bool(G50.get(s, False))
    RKS['live'][d] = top(lm.index); RKS['g10'][d] = top(first(t50, gw))
    RKS['known'][d] = top([s for s in ls.index if HAS[ci[s]]])
    RKS['rr_ms'][d] = top([s for s in ls.index if rr(s)]); RKS['rr10_ms'][d] = top([s for s in ls.index if rr10(s)])
    RKS['rr_wide'][d] = top([s for s in lw.index if rr(s)])
    RKS['rr_any'][d] = rk_wide(d, RECENT)[:60]
    RKS['rr_first50'][d] = top(first(t50, rr))
    RKS['g_rr_first50'][d] = top([s for s in t50 if gw(s) and rr(s)] + [s for s in t50 if gw(s) and not rr(s)] + [s for s in t50 if rr(s) and not gw(s)] + [s for s in t50 if not gw(s) and not rr(s)])
    RKS['g10_no_rr'][d] = top(first([s for s in t50 if not rr(s)], gw))
    if d in ME_SET: CNT.append({'date': t, 'rr_in_top50': sum(rr(s) for s in t50), 'rr_in_uptrend_ms': sum(rr(s) for s in ls.index), 'rr_any_liquid': int(RECENT[d].sum())})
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
VAR = [
    ('MID 10 live (mid caps)', 'live', 10),
    ('GROWTH 10 live (top 50 mid+small, growers first)', 'g10', 10),
    ('Mid+small top 10, ONLY stocks with Screener EPS data (survivorship control)', 'known', 10),
    ('🔄 Re-rating (+15%, last 2 months) only, mid+small uptrend list, momentum order', 'rr_ms', 10),
    ('🔄 Re-rating (+10%) only, mid+small uptrend list', 'rr10_ms', 10),
    ('🔄 Re-rating only, wider uptrend list (rank 101-750, Rs 3 Cr/day)', 'rr_wide', 10),
    ('🔄 Re-rating only, any trend (Rs 5 Cr/day, best 6M return/volatility)', 'rr_any', 10),
    ('Top 50 mid+small, re-rating first, rest fills', 'rr_first50', 10),
    ('GROWTH 10 with re-rating as extra priority (growers+re-rating, growers, re-rating, rest)', 'g_rr_first50', 10),
    ('GROWTH 10 WITHOUT re-rating stocks (does the signal already help?)', 'g10_no_rr', 10),
    ('🔄 Re-rating only, mid+small uptrend, top 20', 'rr_ms', 20),
]
rows = []; yearly = {}; held = {}
for name, key, n in VAR:
    sim = make(2 * n)
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], n, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, y = sb.stats(nav); ta = np.array(out[a_][1] + out[b_][1], float)
        rows.append({'v': name, **st_, 'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2})
        if a_ == 0: yearly[name] = y
    ln = [len(v) for dd, v in RKS[key].items() if dd in SIG[0]]; held[name] = np.mean([min(n, x) for x in ln]) if ln else 0
    sb.log(name, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'rerating_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'rerating_yearly.csv'))
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# 🔄 PE re-rating after EPS growth ({dates[EV_FROM].date()} to {dates[-1].date()})', '',
     f"Chart TTM EPS for {len(GS)} stocks (each point used {ELAG} days after its date). Run took {time.time()-t0:.0f}s.", '',
     '## 1) Event study: each signal, forward return before costs (one event per stock per 3 months; "vs all" = minus the average of all liquid stocks with EPS data that day)', '',
     '| Group | part | events | 1M | 3M | 6M | 6M median | 1M vs all | 3M vs all | 6M vs all | 6M beat all | 6M vs NIFTY 500 |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.group} | {r.part} | {r.events} | {p(r['1M'])} | {p(r['3M'])} | {p(r['6M'])} | {p(r['6M med'])} | {p(r['1M vs all'])} | {p(r['3M vs all'])} | {p(r['6M vs all'])} | {p(r['6M beat'])} | {p(r['6M vs N500'])} |" for _, r in ER.iterrows()]
L += ['', 'Main signal (+15%), 3M excess vs all by year: ' + ', '.join(f'{y}: {p(np.mean(v))}% ({len(v)})' for y, v in sorted(YR.items())), '']
L += [f'## 2) Portfolios with the live MID 10 machinery ({sb.TRADE_FROM.date()} to {dates[-1].date()}, after tax; "2017-20" column = start to 2020)', '',
      f"NIFTY 500: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%.", '',
      '| Variant | %/yr | worst start | 2017-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | avg stocks available at signal |',
      '|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {held[r.v]:.1f} |" for r in S.itertuples()]
CN = pd.DataFrame(CNT); CN.to_csv(os.path.join(sb.RES, 'rerating_counts.csv'), index=False)
L += ['', f"Re-rating stocks (+15% in the last 2 months) at month-ends: in top 50 mid+small avg {CN.rr_in_top50.mean():.1f}, in the whole mid+small uptrend list {CN.rr_in_uptrend_ms.mean():.1f}, any liquid stock {CN.rr_any_liquid.mean():.1f}.", '']
if cap:
    L += ['## Caplin Point (CAPLIPOINT)', ''] + [f"- Triggers at +{int(x*100)}%: {', '.join(v) or 'none'}" for x, v in cap]
    L += ['- P/E by quarter-end (close / TTM EPS known then): ' + ', '.join(f'{d.strftime("%b%y")} {v:.0f}' for d, v in cap_pe.items() if d.year >= 2022)]
    L += ['- TTM EPS by quarter-end: ' + ', '.join(f'{d.strftime("%b%y")} {v:.0f}' for d, v in cap_eps.items() if d.year >= 2022), '']
L += [f'## Today: re-rating signal (+15%) in the last 2 months ({len(TODAY)})', '', '| Stock | signal day | P/E jump that month % | P/E now |', '|---|---|---|---|']
L += [f'| {s} | {dd} | {a} | {b} |' for s, dd, a, b in TODAY[:80]]
open(os.path.join(sb.RES, 'rerating_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
