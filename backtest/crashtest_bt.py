"""Crash test + drift reference + drawdown plan (PARESH 15-17 Dec 2026, approved app upgrades).
Runs the LIVE MID 10 and GROWTH 10 rules (same harness as entry_bt.py / excellent_bt.py: two half-portfolios day 1 + 11, 25% band,
weekly SuperTrend(10,3) exit, two-step breadth gold, 0.3%/side, after tax, delisted stocks in prices) from FROM (default 2015) and
saves the daily NAVs. Then:
  1. CRASH TEST: every NIFTY 500 fall of 10%+ since FROM - how far MID 10, GROWTH 10 and the real 50/50 split fell and how long
     they took to get back. Plus a rough 2008 / 2011 estimate (no stock history before 2013): NIFTY Midcap with the same breadth->gold
     rule, scaled by how hard the 50/50 split fell vs that proxy in the 2015+ falls.
  2. DRIFT REFERENCE: for every holding period of 5..500 trading days, the spread of the backtest's excess return over NIFTY 500 and
     of its worst fall -> state/drift_ref.json. drift.py compares the live paper books with it every evening.
  3. DRAWDOWN PLAN: how often the 50/50 split fell 10/15/20/25/30% from a peak, what happened next, and whether simple
     "cut exposure at -X%" rules beat holding (both halves, worst fall not deeper)."""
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


sb.TRADE_FROM = pd.Timestamp(os.environ.get('FROM', '2015-01-01'))
need = sorted((set().union(*SIG.values()) | set(int(x) for x in last_day.to_numpy())))
need = [x for x in need if dates[x] >= sb.TRADE_FROM - pd.Timedelta(days=20)]
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}
PW = {'min_turnover_cr': 3, 'size_rank': [101, 750], 'ipo_min_days': 126}     # wider: smaller companies like RPEL

# 1) symbols that ever made the mid+small (then the wider) uptrend list at a month-end -> fetch Screener page + charts
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=40)))
U = set(); UW = set()
for d in me:
    U |= set(core.momentum_scores(F, dates[d], c, PS).index)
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



# ranks for the two live books only
RKS = collections.defaultdict(dict)
need = sorted(set(need) | set(me))
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS)
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}, dtype=float); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index}, dtype=float)
    G50 = (eg >= 0.5) & (sg >= 0.3)
    t50 = list(ls.index[:50]); g10 = [s for s in t50 if G50.get(s, False)] + [s for s in t50 if not G50.get(s, False)]
    RKS['mid'][d] = [ci[s] for s in list(lm.index)[:60]]; RKS['g10'][d] = [ci[s] for s in g10[:60]]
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
sim = make(20)
NAV = {}
for key in ('mid', 'g10'):
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], 10, ('trail', .20), False, True, cash_rate=0.06) for k in (0, 10)}
    NAV[key] = 0.5 * out[0][0] / out[0][0].iloc[0] + 0.5 * out[10][0] / out[10][0].iloc[0]
    sb.log(key, 'simulated', f'{time.time()-t0:.0f}s')
D = pd.DataFrame({'mid10': NAV['mid'], 'growth10': NAV['g10']})
D['split'] = 0.5 * D.mid10 + 0.5 * D.growth10            # 50/50 at the start, no rebalancing (close to how real money sits)
D['nifty500'] = I['NIFTY500'].reindex(D.index).ffill(); D['nifty500'] /= D['nifty500'].iloc[0]
D['br200'] = br.reindex(D.index)
D.round(5).to_csv(os.path.join(sb.RES, 'crashtest_nav.csv'))
p1 = lambda x: '' if x is None or pd.isna(x) else f'{100*x:.1f}'
BOOKS = [('mid10', 'MID 10'), ('growth10', 'GROWTH 10'), ('split', '50/50 real split'), ('nifty500', 'NIFTY 500')]

# ---------- 1. crash test: NIFTY 500 falls of 10%+ ----------
def falls(s, thr=0.10):
    """peak -> trough episodes deeper than thr; an episode ends when s regains the old peak."""
    out = []; pk = s.iloc[0]; pk_t = s.index[0]; tr = pk; tr_t = pk_t
    for t, v in s.items():
        if v >= pk:
            if tr / pk - 1 <= -thr: out.append((pk_t, tr_t, t, tr / pk - 1))
            pk, pk_t, tr, tr_t = v, t, v, t
        elif v < tr: tr, tr_t = v, t
    if tr / pk - 1 <= -thr: out.append((pk_t, tr_t, None, tr / pk - 1))
    return out
def rec_days(s, t0_, lvl):
    after = s[s.index > t0_]; hit = after[after >= lvl]
    return None if hit.empty else int((hit.index[0] - t0_).days)
EP = []
for pk, tr, back, depth in falls(D.nifty500):
    row = {'start': str(pk.date()), 'bottom': str(tr.date()), 'nifty500': depth}
    w_end = tr + pd.Timedelta(days=90)
    for k, _ in BOOKS[:3]:
        s = D[k]; seg = s[(s.index >= pk) & (s.index <= w_end)]
        pk_k = s[s.index <= pk].max()                        # its own high up to the market's top
        tr_k = seg.min(); row[k] = tr_k / pk_k - 1
        row[k + '_same'] = s[s.index <= tr].iloc[-1] / s[s.index <= pk].iloc[-1] - 1
        row[k + '_back_days'] = rec_days(s, seg.idxmin(), pk_k)
    row['nifty500_back_days'] = rec_days(D.nifty500, tr, D.nifty500[pk])
    row['gold_share_at_bottom'] = float(1 - e[dates.get_loc(tr)])
    EP.append(row)
EPD = pd.DataFrame(EP); EPD.to_csv(os.path.join(sb.RES, 'crashtest_episodes.csv'), index=False)
# own falls of the 50/50 split
OWN = [{'start': str(a.date()), 'bottom': str(b.date()), 'back': str(c_.date()) if c_ is not None else 'not yet', 'depth': d_} for a, b, c_, d_ in falls(D.split)]

# 2008 / 2011 rough estimate: NIFTY Midcap + the same breadth->gold rule (no stock data before 2013)
CD = os.path.join(HERE, 'crash_data')
rd = lambda f: pd.read_csv(os.path.join(CD, f), index_col=0, parse_dates=True)['v']
try:
    mc = rd('midcap_nse.csv'); mc = mc.iloc[1:] if mc.iloc[0] == 1000.0 else mc    # first row is a placeholder
    bl = pd.read_csv(os.path.join(CD, 'breadth_long.csv'), index_col=0, parse_dates=True)['br200']
    gu = rd('gold.csv') * rd('usdinr.csv').reindex(rd('gold.csv').index).ffill()
    X = pd.DataFrame({'mc': mc}).dropna(); X['br'] = bl.reindex(X.index).ffill(); X['g'] = gu.reindex(X.index).ffill()
    ex = np.where(X.br < 25, 0., np.where(X.br < 40, .5, 1.)); ex = pd.Series(ex, X.index).shift(1).fillna(1.0)   # act next day
    pr = ex * X.mc.pct_change().fillna(0) + (1 - ex) * X.g.pct_change().fillna(0)
    X['proxy'] = (1 + pr).cumprod(); X['mc'] = X.mc / X.mc.iloc[0]
    def win_fall(s, a, b):
        seg = s[(s.index >= a) & (s.index <= b)]; return seg.min() / s[s.index <= a].max() - 1 if len(seg) else np.nan
    # calibration: how hard the 50/50 split fell vs the proxy in the same 2015+ NIFTY falls
    ratios = []
    for r in EP:
        a, b = pd.Timestamp(r['start']), pd.Timestamp(r['bottom']) + pd.Timedelta(days=90)
        pf = win_fall(X.proxy, a, b)
        if pf < -0.08: ratios.append(r['split'] / pf)
    ratio = float(np.median(ratios)) if ratios else 1.0
    OLD = []
    for name, a, b in [('2008 global crash', '2008-01-01', '2009-06-30'), ('2011 slide', '2010-11-01', '2012-03-31')]:
        a, b = pd.Timestamp(a), pd.Timestamp(b)
        OLD.append({'name': name, 'midcap': win_fall(X.mc, a, b), 'proxy': win_fall(X.proxy, a, b), 'est_split': win_fall(X.proxy, a, b) * ratio})
except Exception as ex_:
    sb.log('2008 proxy failed', ex_); OLD = []; ratio = np.nan; ratios = []

# ---------- 2. drift reference ----------
H_ = [5, 10, 21, 42, 63, 126, 189, 252, 378, 504]; Q = [2, 10, 25, 50, 75, 90, 98]
REF = {'from': str(D.index[0].date()), 'to': str(D.index[-1].date()), 'horizons': H_, 'pcts': Q, 'books': {}}
for k in ('mid10', 'growth10', 'split'):
    s = D[k]; b = D.nifty500; R = {}
    for h in H_:
        ex_ret = (s / s.shift(h) - (b / b.shift(h))).dropna()
        dd = s.rolling(h + 1).apply(lambda w: (w / np.maximum.accumulate(w) - 1).min(), raw=True).dropna()
        R[str(h)] = {'excess': [round(float(np.percentile(ex_ret, q)), 4) for q in Q], 'own': [round(float(np.percentile((s / s.shift(h) - 1).dropna(), q)), 4) for q in Q],
                     'worst_fall': [round(float(np.percentile(dd, q)), 4) for q in Q]}
    REF['books'][k] = R
os.makedirs(os.path.join(HERE, '..', 'state'), exist_ok=True)
json.dump(REF, open(os.path.join(HERE, '..', 'state', 'drift_ref.json'), 'w'), indent=0)

# ---------- 3. drawdown plan ----------
s = D.split; ddn = s / s.cummax() - 1
LV = [-0.10, -0.15, -0.20, -0.25, -0.30]; DDT = []
for lv in LV:
    hits = []; armed = True; pk_v = s.iloc[0]
    for i, (t, v) in enumerate(s.items()):
        if v >= s.iloc[:i + 1].max() - 1e-12: armed = True
        if armed and ddn.iloc[i] <= lv:
            armed = False; fut = s.iloc[i:]; pk_ = s.iloc[:i + 1].max()
            back = fut[fut >= pk_]; worst = fut.iloc[:back.index.size and fut.index.get_loc(back.index[0]) or len(fut)].min() / pk_ - 1
            f6 = s.iloc[min(i + 126, len(s) - 1)] / v - 1 if i + 126 < len(s) else np.nan
            f12 = s.iloc[min(i + 252, len(s) - 1)] / v - 1 if i + 252 < len(s) else np.nan
            hits.append({'date': t, 'worst': worst, 'back_days': (back.index[0] - t).days if len(back) else None, 'f6': f6, 'f12': f12})
    DDT.append({'level': lv, 'times': len(hits), 'dates': ', '.join(str(h['date'].date()) for h in hits),
                'worst_after': min([h['worst'] for h in hits], default=np.nan),
                'median_back_days': float(np.median([h['back_days'] for h in hits if h['back_days'] is not None])) if any(h['back_days'] is not None for h in hits) else np.nan,
                'never_back': sum(h['back_days'] is None for h in hits),
                'f6': float(np.nanmedian([h['f6'] for h in hits])) if hits else np.nan, 'f12': float(np.nanmedian([h['f12'] for h in hits])) if hits else np.nan})
# simple rules on the split's own curve: at -X% from its high hold only `keep` (rest earns 6%), back to full when the curve
# recovers to -Y% or after N days; 0.3% cost per side on the switched part
r_ = s.pct_change().fillna(0).to_numpy(); cash_d = 1.06 ** (1 / 252) - 1
def rule(cut, keep, back_at, max_days=None):
    shadow = s.to_numpy(); pk = shadow[0]; x = 1.0; out = [1.0]; days = 0
    for i in range(1, len(shadow)):
        pk = max(pk, shadow[i - 1]); dd_ = shadow[i - 1] / pk - 1
        tgt = x
        if x == 1.0 and dd_ <= cut: tgt = keep; days = 0
        elif x < 1.0:
            days += 1
            if dd_ >= back_at or (max_days and days >= max_days): tgt = 1.0
        cost = abs(tgt - x) * 0.003; x = tgt
        out.append(out[-1] * (1 + x * r_[i] + (1 - x) * cash_d - cost))
    return pd.Series(out, s.index)
RULES = [('hold (no rule)', None)]
for cut in (-0.15, -0.20, -0.25):
    for keep in (0.5, 0.0):
        for back_at in (cut / 2, -0.05):
            RULES.append((f'at {p1(cut)}% keep {int(keep*100)}%, back at {p1(back_at)}%', (cut, keep, back_at, None)))
        RULES.append((f'at {p1(cut)}% keep {int(keep*100)}%, back after 3 months', (cut, keep, 0.0, 63)))
RR = []
half = pd.Timestamp('2021-01-01')
for name, args in RULES:
    n_ = s / s.iloc[0] if args is None else rule(*args)
    st_, y = sb.stats(n_)
    RR.append({'rule': name, 'cagr': st_['cagr'], 'a': st_['cagr_2015_20'], 'b': st_['cagr_2021_now'], 'maxdd': st_['maxdd'], 'worst_year': st_['worst_year']})
RRD = pd.DataFrame(RR); b0 = RRD.iloc[0]
RRD['verdict'] = ['base'] + ['PASS' if (r.a > b0.a and r.b > b0.b and r.maxdd >= b0.maxdd) else ('safer, costs return' if r.maxdd > b0.maxdd + 0.02 else 'no') for r in RRD.iloc[1:].itertuples()]
RRD.to_csv(os.path.join(sb.RES, 'crashtest_ddrules.csv'), index=False)

# ---------- app file + summary ----------
stats_ = {k: sb.stats(D[k])[0] for k, _ in BOOKS}
APP = {'built': str(pd.Timestamp.now().date()), 'from': str(D.index[0].date()), 'to': str(D.index[-1].date()),
       'stats': {k: {'cagr': round(v['cagr'], 4), 'maxdd': round(v['maxdd'], 4), 'worst_year': round(v['worst_year'], 4)} for k, v in stats_.items()},
       'episodes': [{k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in r.items()} for r in EP],
       'own_falls': [{**o, 'depth': round(o['depth'], 4)} for o in OWN],
       'old': [{k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in o.items()} for o in OLD], 'old_ratio': None if pd.isna(ratio) else round(ratio, 2),
       'dd_levels': [{k_: (None if (isinstance(v, float) and np.isnan(v)) else (round(v, 4) if isinstance(v, float) else v)) for k_, v in r.items()} for r in DDT],
       'dd_rules': [{k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in r.items()} for r in RRD.to_dict('records')]}
json.dump(APP, open(os.path.join(HERE, '..', 'state', 'crash_test.json'), 'w'), indent=0, default=str)

L = [f'# Crash test, drift reference and drawdown plan: live MID 10 + GROWTH 10 rules ({D.index[0].date()} to {D.index[-1].date()}, after tax)', '',
     '| Book | %/yr | worst fall | worst year |', '|---|---|---|---|']
L += [f"| {nm} | {p1(stats_[k]['cagr'])} | {p1(stats_[k]['maxdd'])} | {p1(stats_[k]['worst_year'])} |" for k, nm in BOOKS]
L += ['', '## 1. Every NIFTY 500 fall of 10%+', '',
      'Fall = from the book\'s own high up to the market top, to its lowest point up to 3 months after the market bottom. "Same dates" = top-to-bottom of the market only.', '',
      '| Market top | bottom | NIFTY 500 | MID 10 | GROWTH 10 | 50/50 split (same dates) | split back to high | NIFTY back | gold share at bottom |', '|---|---|---|---|---|---|---|---|---|']
fd = lambda x: 'not yet' if x is None or pd.isna(x) else f'{int(x)} days'
L += [f"| {r['start']} | {r['bottom']} | {p1(r['nifty500'])} | {p1(r['mid10'])} | {p1(r['growth10'])} | {p1(r['split'])} ({p1(r['split_same'])}) | {fd(r['split_back_days'])} | {fd(r['nifty500_back_days'])} | {int(100*r['gold_share_at_bottom'])}% |" for r in EP]
L += ['', '### The 50/50 split\'s own falls of 10%+', '', '| high | low | back | fall |', '|---|---|---|---|']
L += [f"| {o['start']} | {o['bottom']} | {o['back']} | {p1(o['depth'])} |" for o in OWN]
L += ['', f'### Before 2013 (rough estimate, no stock data): NIFTY Midcap + the breadth->gold rule, scaled by {ratio:.2f} (median ratio of the split\'s fall to this proxy\'s fall in {len(ratios)} falls since 2015)', '',
      '| Period | NIFTY Midcap | proxy | estimated 50/50 split |', '|---|---|---|---|']
L += [f"| {o['name']} | {p1(o['midcap'])} | {p1(o['proxy'])} | {p1(o['est_split'])} |" for o in OLD]
L += ['', '## 3. Drawdown levels of the 50/50 split', '', '| Fall from high | times | when | worst it got | median days back to high | not back yet | next 6 months (median) | next 12 months |', '|---|---|---|---|---|---|---|---|']
L += [f"| {p1(r['level'])}% | {r['times']} | {r['dates']} | {p1(r['worst_after'])} | {fd(r['median_back_days'])} | {r['never_back']} | {p1(r['f6'])} | {p1(r['f12'])} |" for r in DDT]
L += ['', '### Cut-at-a-fall rules vs holding (PASS = beats holding in both halves and worst fall not deeper)', '', '| Rule | %/yr | 2015-20 | 2021-now | worst fall | worst year | verdict |', '|---|---|---|---|---|---|---|']
L += [f"| {r.rule} | {p1(r.cagr)} | {p1(r.a)} | {p1(r.b)} | {p1(r.maxdd)} | {p1(r.worst_year)} | {r.verdict} |" for r in RRD.itertuples()]
L += ['', f'Run took {time.time()-t0:.0f}s. Drift reference written to state/drift_ref.json, app file to state/crash_test.json.']
open(os.path.join(sb.RES, 'crashtest_summary.md'), 'w').write('\n'.join(L)); print('\n'.join(L))
