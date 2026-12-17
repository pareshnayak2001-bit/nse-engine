"""Pro-practice gaps test (PARESH 17 Dec 2026: "anything important we left out ... let us test all").
Same live harness as entry_bt.py (two half-portfolios day 1 + 11, 25% band, weekly SuperTrend(10,3) exit, two-step breadth gold,
0.3%/side, after tax, delisted in prices, 2018-now). Tested on top of live MID 10 and GROWTH 10:
  1. BENCHMARK: the cheap passive alternative - NIFTY Midcap150 Momentum 50 (and other momentum indices) from niftyindices.com,
     after a 0.3%/yr fund fee and 12.5% tax on the gain when sold. Fallback: a rebuilt copy of its rules from NSE prices.
  2. ONE STOCK IN BOTH BOOKS: GROWTH 10 skips a stock MID 10 already holds (next one comes in).
  3. EXIT LIQUIDITY: skip a pick that trades in a 2%/5% price band (inferred: no daily move above 5% in 60 days and 2+ closes
     pinned at a 5% (or one at 2%) limit).
  4. PLEDGE: skip a pick whose promoters have pledged >= 25% of their shares, or where the pledge rose >= 5 points in a quarter
     (NSE pledge disclosures per company, known 30 days after the quarter end).
  5. FILLS: buy/sell at the next day's OPEN, or at the day's average (O+H+L+C)/4, instead of the close.
  6. ORDER SIZE vs VOLUME: share of buys above 1% of that day's turnover at Rs 10 L / 25 L / 50 L / 1 Cr per book.
  7. HOUSEHOLD: 50/50 MID 10 + GROWTH 10 drawdowns, recovery times, correlation (for the written drawdown plan).
A filter is worth switching on only if it wins in BOTH halves and the worst fall is not deeper."""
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




# ───────────── 4) pledge history (NSE pledge disclosures, one call per company, cached in bt_data/pledge) ─────────────
PD = os.path.join(sb.DATA, 'pledge'); os.makedirs(PD, exist_ok=True)
PLG = {}; pledge_note = ''
try:
    from alerts import NSE
    todo = [s for s in sorted(U) if not os.path.exists(os.path.join(PD, s + '.json'))]
    pdl = time.time() + 60 * float(os.environ.get('PLEDGE_MIN', '70'))
    if todo:
        nse = NSE(); sb.log('pledge session', nse.ok, 'to fetch', len(todo))
        for i, s in enumerate(todo):
            if not nse.ok or time.time() > pdl: break
            J = nse.get('corporate-pledgedata', index='equities', symbol=s)
            if J is None: continue
            rows = J.get('data') if isinstance(J, dict) else J
            json.dump(rows or [], open(os.path.join(PD, s + '.json'), 'w'))
            if i == 0 and rows: sb.log('pledge fields', list(rows[0].keys()))
            if i % 100 == 0: sb.log('pledge fetched', i)
except Exception as ex_:
    sb.log('pledge fetch failed', ex_)
first = []
for s in U:
    p_ = os.path.join(PD, s + '.json')
    if not os.path.exists(p_): continue
    pts = {}
    for r in json.load(open(p_)) or []:
        v = str(r.get('percPromoterShares', '')).replace(',', '').strip()
        try: v = float(v)
        except Exception: continue
        d_ = pd.to_datetime(str(r.get('shp') or ''), dayfirst=True, errors='coerce')
        if pd.isna(d_): continue
        pts[d_] = max(v, pts.get(d_, 0.0))
    if pts:
        k_ = sorted(pts); PLG[s] = (np.array([np.datetime64(x + pd.Timedelta(days=30), 'D') for x in k_]), np.array([pts[x] for x in k_]))
        first.append(k_[0])
if first:
    fs = pd.Series(first)
    pledge_note = (f'Pledge history for {len(PLG)} of {len(U)} stocks; earliest quarter {fs.min().date()}; '
                   f'stocks with data by 2018: {(fs <= "2018-06-30").sum()}, by 2020: {(fs <= "2020-06-30").sum()}.')
else:
    pledge_note = 'No pledge history could be fetched, so the pledge rows are the live rules unchanged.'
sb.log(pledge_note)
def pledge_at(s, t):
    g = PLG.get(s)
    if g is None: return np.nan, np.nan
    i = np.searchsorted(g[0], np.datetime64(t, 'D'), side='right') - 1
    if i < 0: return np.nan, np.nan
    return g[1][i], (g[1][i - 1] if i >= 1 else np.nan)

# ───────────── 5) price-band (2%/5%) proxy ─────────────
R1 = (Cf / Cf.shift(1) - 1); aR = R1.abs()
pin = (Cf >= Hf * 0.9995) | (Cf <= Lf * 1.0005)
c5 = ((aR >= 0.048) & (aR <= 0.0505) & pin).astype(float); c2 = ((aR >= 0.019) & (aR <= 0.0205) & pin).astype(float)
BAND = (aR.rolling(60, min_periods=40).max() <= 0.0505) & ((c5.rolling(60, min_periods=1).sum() >= 2) | (c2.rolling(60, min_periods=1).sum() >= 1))
BANDn = BAND.fillna(False).to_numpy()

# ───────────── 6) ranks ─────────────
RKS = collections.defaultdict(dict); CNT = collections.Counter(); ME_SET = set(me)
need = sorted(set(need) | set(me))
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS)
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}, dtype=float); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index}, dtype=float)
    G50 = (eg >= 0.5) & (sg >= 0.3)
    t50 = list(ls.index[:50]); g10 = [s for s in t50 if G50.get(s, False)] + [s for s in t50 if not G50.get(s, False)]
    for base, lst in (('mid', list(lm.index)), ('g10', g10)):
        top = lambda idx: [ci[s] for s in idx[:60]]
        band = lambda s: bool(BANDn[d, ci[s]])
        def plh(s, rise=False):
            cur, prev = pledge_at(s, t)
            if not np.isfinite(cur): return False
            return cur >= 25 or (rise and np.isfinite(prev) and cur - prev >= 5)
        RKS[base][d] = top(lst)
        RKS[base + '_band'][d] = top([s for s in lst if not band(s)])
        RKS[base + '_pl25'][d] = top([s for s in lst if not plh(s)])
        RKS[base + '_plrise'][d] = top([s for s in lst if not plh(s, True)])
        if d in SIG[0]:
            CNT[base + ' band'] += sum(band(s) for s in lst[:10]); CNT[base + ' pl25'] += sum(plh(s) for s in lst[:10])
            CNT[base + ' plrise'] += sum(plh(s, True) for s in lst[:10]); CNT[base + ' pledge known'] += sum(np.isfinite(pledge_at(s, t)[0]) for s in lst[:10])
            CNT[base + ' signals'] += 1
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

# ───────────── 7) simulator: live execution + exec-price choice + holdings record + order-size log ─────────────
src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)',
              'if d > start and cash > 0: cash *= GROW[d]\n        if HOLD is not None and d > start: HOLD[d - 1] = set(pos) | (set(pending[0]) if pending is not None else set())'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * 1.25 and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * 1.25 + 1:'),
             ('        amt = min(amt, cash)\n', '        amt = min(amt, cash)\n        if PART is not None and amt > 0: PART.append((amt, TVx[d, j]))\n')]:
    assert a in src, a; src = src.replace(a, b)
i0 = src.index('        if pending is not None:'); i1 = src.index('            blocked = set()', i0)
src = src[:i0] + src[i0:i1].replace('Cx[d, j]', 'EX[d, j]') + src[i1:]
bdef = src.index('    def buy('); bend = src.index('    for d in range(start', bdef)
src = src[:bdef] + src[bdef:bend].replace('px = Cx[d, j]', 'px = EX[d, j]') + src[bend:]
Cx = A.to_numpy(); Ox = O.reindex_like(A).to_numpy(); Hx = H.reindex_like(A).to_numpy(); Lx = Lo.reindex_like(A).to_numpy()
TVx = TV.reindex_like(A).fillna(0.0).to_numpy()
EXO = np.where(Ox > 0, Ox, Cx)
EXA = np.where((Ox > 0) & (Hx > 0) & (Lx > 0), (Ox + Hx + Lx + Cx) / 4, Cx)
def make(EX, hold=None, part=None):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=20, EX=EX, HOLD=hold, PART=part, TVx=TVx); exec(src, ns); return ns['simulate']
def run(key, EX=Cx, ranks_by_off=None, hold=None, part=None):
    out = {}
    for k in sb.OFFSETS:
        h = {} if hold is not None else None
        rk = ranks_by_off[k] if ranks_by_off is not None else RKS[key]
        out[k] = make(EX, h, part)(dates, Cx, Ox, Hx, Lx, None, rk, e, SIG[k], 10, ('trail', .20), False, True, cash_rate=0.06)
        if hold is not None: hold[k] = h
    return out
rows = []; NAVS = {}
def record(name, out):
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, y = sb.stats(nav); ta = np.array(out[a_][1] + out[b_][1], float)
        rows.append({'v': name, **st_, 'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2})
        NAVS.setdefault(name, []).append(nav)
    sb.log(name, f'{time.time()-t0:.0f}s')

PART = {}
HOLD_MID = {}
LBL = {'': 'live rules', '_band': '+ skip 2%/5% price-band stocks', '_pl25': '+ skip if promoter pledge >= 25%',
       '_plrise': '+ skip if pledge >= 25% or up 5+ pts in a quarter'}
for b in ('mid', 'g10'):
    nm = 'MID 10' if b == 'mid' else 'GROWTH 10'
    part = []; out = run(b, hold=HOLD_MID if b == 'mid' else None, part=part); PART[nm] = part; record(f'{nm} live rules', out)
    for k in ('_band', '_pl25', '_plrise'): record(f'{nm} {LBL[k]}', run(b + k))
    record(f'{nm} + fills at next morning open', run(b, EX=EXO))
    record(f'{nm} + fills at the day average (O+H+L+C)/4', run(b, EX=EXA))
# GROWTH 10 skips what MID 10 holds (same offset = same rebalance days)
OVL = []; RKO = {}
for k in sb.OFFSETS:
    hk = HOLD_MID[k]; RKO[k] = {}
    for d, lst in RKS['g10'].items():
        hs = hk.get(d, set()); RKO[k][d] = [j for j in lst if j not in hs]
        if d in SIG[k] and dates[d] >= sb.TRADE_FROM: OVL.append(sum(j in hs for j in lst[:10]))
record('GROWTH 10 + skip stocks MID 10 already holds', run('g10', ranks_by_off=RKO))

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'gaps_runs.csv'), index=False)
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean')).reset_index()
V = []
for r in S.itertuples():
    if ' + ' not in r.v: V.append(''); continue
    b0 = S[S.v == r.v.split(' + ')[0] + ' live rules'].iloc[0]
    V.append('PASS' if (r.a > b0.a and r.b > b0.b and r.dd >= b0.dd - 0.01) else 'no')
S['verdict'] = V
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'

# ───────────── 8) household 50/50 + drawdown plan numbers ─────────────
def avgnav(name): n_ = NAVS[name]; return sum(x / x.iloc[0] for x in n_) / len(n_)
M, G = avgnav('MID 10 live rules'), avgnav('GROWTH 10 live rules')
rm_, rg_ = M.pct_change().fillna(0), G.pct_change().fillna(0)
HH = (1 + 0.5 * rm_ + 0.5 * rg_).cumprod()
HO = (1 + 0.5 * rm_ + 0.5 * avgnav('GROWTH 10 + skip stocks MID 10 already holds').pct_change().fillna(0)).cumprod()
corr = M.resample('ME').last().pct_change().corr(G.resample('ME').last().pct_change())
def episodes(nav, th=0.10):
    pk = nav.cummax(); dd = nav / pk - 1; E = []; i = 0; v = dd.values; ix = nav.index
    while i < len(v):
        if v[i] < 0:
            j = i
            while j < len(v) and v[j] < 0: j += 1
            seg = v[i:j]; lo = int(np.argmin(seg)) + i
            if seg.min() <= -th: E.append((ix[i - 1].date() if i else ix[i].date(), ix[lo].date(), seg.min(), (ix[lo] - ix[max(i - 1, 0)]).days, (ix[j].date() if j < len(v) else None), ((ix[j] - ix[lo]).days if j < len(v) else None)))
            i = j
        else: i += 1
    return E
EP = episodes(HH)
r12 = HH / HH.shift(250) - 1
hst, _ = sb.stats(HH); ost, _ = sb.stats(HO)

# ───────────── 9) momentum index benchmark ─────────────
import urllib.request
IDX = ['NIFTY MIDCAP150 MOMENTUM 50', 'NIFTY200 MOMENTUM 30', 'NIFTY500 MOMENTUM 50', 'NIFTY MIDSMALLCAP400 MOMENTUM QUALITY 100', 'NIFTY MIDCAP 150', 'NIFTY 500']
def nifty_hist(name, tri):
    path = os.path.join(sb.DATA, f"idx_{'tri' if tri else 'px'}_{re.sub('[^A-Z0-9]', '_', name)}.csv")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 86400 * 3:
        return pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
    out = []
    for y in range(2017, dates[-1].year + 1):
        cinfo = {'name': name, 'startDate': f'01-Jan-{y}', 'endDate': f'31-Dec-{y}', 'indexName': name}
        url = 'https://www.niftyindices.com/Backpage.aspx/' + ('getTotalReturnIndexString' if tri else 'getHistoricaldatatabletoString')
        body = json.dumps({'cinfo': json.dumps(cinfo)}).encode()
        for tr in range(3):
            try:
                rq = urllib.request.Request(url, data=body, headers={**core.UA, 'Content-Type': 'application/json; charset=UTF-8',
                    'Accept': 'application/json, text/javascript, */*; q=0.01', 'X-Requested-With': 'XMLHttpRequest',
                    'Origin': 'https://www.niftyindices.com', 'Referer': 'https://www.niftyindices.com/reports/historical-data'})
                dd_ = json.loads(json.loads(urllib.request.urlopen(rq, timeout=40).read())['d']); out += dd_; break
            except Exception as ex_:
                sb.log('index fetch', name, y, tr, ex_); time.sleep(4)
        time.sleep(1)
    if not out: return None
    x = pd.DataFrame(out)
    dcol = [k for k in x.columns if 'date' in k.lower()][0]
    vcol = ([k for k in x.columns if 'return' in k.lower()] or [k for k in x.columns if k.upper() in ('CLOSE', 'INDEX_CLOSE', 'CLOSE_INDEX_VAL')] or [k for k in x.columns if 'close' in k.lower()])[0]
    s = pd.Series(pd.to_numeric(x[vcol].astype(str).str.replace(',', ''), errors='coerce').values, index=pd.to_datetime(x[dcol], format='mixed', dayfirst=True)).dropna()
    s = s[~s.index.duplicated()].sort_index(); s.to_frame(name).to_csv(path); return s
BEN = []
for nm in IDX:
    for tri in (True, False):
        try: s = nifty_hist(nm, tri)
        except Exception as ex_: sb.log('index', nm, ex_); s = None
        if s is None or len(s) < 200: continue
        s = s[s.index >= sb.TRADE_FROM - pd.Timedelta(days=5)]
        if s.index[0] > sb.TRADE_FROM + pd.Timedelta(days=30): BEN.append((nm, tri, None, f'history starts {s.index[0].date()}')); continue
        yrs = (s.index[-1] - s.index[0]).days / 365.25
        g = s.iloc[-1] / s.iloc[0] * (1 - 0.003) ** yrs           # 0.3%/yr fund fee
        after = 1 + (g - 1) * (1 - 0.125)                          # 12.5% LTCG on the whole gain at the end
        st_, _ = sb.stats(s)
        BEN.append((nm, tri, dict(pre=g ** (1 / yrs) - 1, post=after ** (1 / yrs) - 1, dd=st_['maxdd'], a=st_['cagr_2015_20'], b=st_['cagr_2021_now']), ''))
    sb.log('benchmark', nm, BEN[-1] if BEN else None)

# fallback / cross-check: rebuilt Midcap150 Momentum 50 rules on NSE prices (mid size rank 101-250, 6M and 12M return / 1y
# volatility, average z-score, top 50 equal weight, rebalanced end of June and December, 0.3%/side, no tax inside a fund)
lr = np.log(Cf / Cf.shift(1)); vol1y = lr.rolling(250, min_periods=200).std() * np.sqrt(250)
r6 = Cf / Cf.shift(126) - 1; r12_ = Cf / Cf.shift(250) - 1
rb_days = [int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v].month in (6, 12) and dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=200)]
vals = np.ones(nD); hold_w = {}; cashv = 1.0; last_v = 1.0
start_i = int(np.searchsorted(dates.values, sb.TRADE_FROM.to_datetime64()))
for d in range(start_i, nD):
    if hold_w:
        v_ = sum(u * (Cx[d, j] if Cx[d, j] > 0 else 0) for j, u in hold_w.items()); last_v = v_ if v_ > 0 else last_v
    vals[d] = last_v
    if d in rb_days or not hold_w:
        t = dates[d]; adv_t = F['adv'].loc[t].dropna(); adv_t = adv_t[(adv_t >= 5e7)]
        rk = adv_t.rank(ascending=False); midu = rk[(rk > 100) & (rk <= 250)].index
        sc = pd.DataFrame({'a': r6.loc[t, midu] / vol1y.loc[t, midu], 'b': r12_.loc[t, midu] / vol1y.loc[t, midu]}).dropna()
        if len(sc) < 60: continue
        z = ((sc - sc.mean()) / sc.std()).mean(axis=1).sort_values(ascending=False)
        pick = [ci[s] for s in z.index[:50]]; val = last_v * (1 - 0.003 * (0.5 if hold_w else 1))
        hold_w = {j: val / 50 / Cx[d, j] for j in pick if Cx[d, j] > 0}; last_v = val; vals[d] = val
rep = pd.Series(vals[start_i:], index=dates[start_i:])
yrs = (rep.index[-1] - rep.index[0]).days / 365.25; gR = rep.iloc[-1] / rep.iloc[0] * (1 - 0.003) ** yrs; rst, _ = sb.stats(rep)
REP = dict(pre=gR ** (1 / yrs) - 1, post=(1 + (gR - 1) * 0.875) ** (1 / yrs) - 1, dd=rst['maxdd'], a=rst['cagr_2015_20'], b=rst['cagr_2021_now'])

# ───────────── 10) order size vs turnover ─────────────
PS_ = {}
for nm, pts_ in PART.items():
    arr = np.array([(a_, tv_) for a_, tv_ in pts_ if tv_ > 0])
    if not len(arr): continue
    sh_ = arr[:, 0] / arr[:, 1]      # simulated book = Rs 10 L at start (grows with returns)
    PS_[nm] = {lab: float(np.mean(sh_ * m > 0.01)) for lab, m in (('10 L', 1), ('25 L', 2.5), ('50 L', 5), ('1 Cr', 10))}
    PS_[nm]['median %'] = float(np.median(sh_) * 100)

# ───────────── 11) write ─────────────
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
L = [f'# Pro-practice gaps vs live MID 10 and GROWTH 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}; live execution, after tax)', '',
     f"NIFTY 500 (price): {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Run took {time.time()-t0:.0f}s. "
     'PASS = beats the live version in BOTH halves (2018-20 and 2021-now) and the average worst fall is not more than 1 point deeper. '
     'Stock books use price data without dividends (about 0.5-1%/yr low).', '',
     '| Variant | %/yr | worst start | 2018-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | verdict |',
     '|---|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {r.verdict} |" for r in S.itertuples()]
L += ['', '## How often each rule touched the top 10 (per rebalance)', '', pledge_note, '']
for b in ('mid', 'g10'):
    n = max(CNT[b + ' signals'], 1)
    L.append(f"- {'MID 10' if b == 'mid' else 'GROWTH 10'}: price-band stocks {CNT[b+' band']/n:.2f} of 10, pledge known {CNT[b+' pledge known']/n:.1f}, "
             f"pledge >= 25% {CNT[b+' pl25']/n:.2f}, pledge >= 25% or rising {CNT[b+' plrise']/n:.2f} ({n} rebalances)")
if OVL: L.append(f"- GROWTH 10 top 10 already held by MID 10: {np.mean(OVL):.1f} stocks on average, most {max(OVL)}; at least one in {np.mean(np.array(OVL) > 0)*100:.0f}% of rebalances")
L += ['', '## Cheapest passive alternative: momentum index funds (0.3%/yr fee, 12.5% tax on the gain when sold at the end)', '',
      '| Index | data | %/yr before exit tax | %/yr after exit tax | worst fall | 2018-20 | 2021-now |', '|---|---|---|---|---|---|---|']
for nm, tri, r, note in BEN:
    if r is None: L.append(f"| {nm} | {'TRI' if tri else 'price'} | {note} | | | | |")
    else: L.append(f"| {nm} | {'total return' if tri else 'price'} | {p(r['pre'])} | {p(r['post'])} | {p(r['dd'])} | {p(r['a'])} | {p(r['b'])} |")
L.append(f"| Rebuilt Midcap150 Momentum 50 rules (equal weight, NSE prices) | price | {p(REP['pre'])} | {p(REP['post'])} | {p(REP['dd'])} | {p(REP['a'])} | {p(REP['b'])} |")
L += ['', '## Household: 50% MID 10 + 50% GROWTH 10 (rebalanced daily, live rules)', '',
      f"- {p(hst['cagr'])}%/yr after tax, worst fall {p(hst['maxdd'])}%, worst calendar year {p(hst['worst_year'])}%, worst 12 months {p(r12.min())}%, 12-month periods below 0: {p((r12.dropna() < 0).mean())}%",
      f"- With GROWTH 10 skipping MID 10's stocks: {p(ost['cagr'])}%/yr, worst fall {p(ost['maxdd'])}%",
      f"- Monthly return correlation MID 10 vs GROWTH 10: {corr:.2f}", '',
      '| fall started | bottom | depth | days to bottom | recovered | days to recover |', '|---|---|---|---|---|---|']
L += [f"| {a_} | {b_} | {p(c_)}% | {d_} | {e_ or 'not yet'} | {f_ if f_ is not None else ''} |" for a_, b_, c_, d_, e_, f_ in EP]
L += ['', '## Order size vs that day\'s traded value (share of buys above 1% of the day\'s turnover)', '',
      '| Book | per-book money 10 L | 25 L | 50 L | 1 Cr | median order, % of day (10 L) |', '|---|---|---|---|---|---|']
for nm, d_ in PS_.items():
    L.append(f"| {nm} | {p(d_['10 L'])}% | {p(d_['25 L'])}% | {p(d_['50 L'])}% | {p(d_['1 Cr'])}% | {d_['median %']:.2f} |")
J = {'date': str(dates[-1].date()), 'variants': [dict(v=r.v, cagr=float(r.cagr), a=float(r.a), b=float(r.b), dd=float(r.dd), verdict=r.verdict) for r in S.itertuples()],
     'household': dict(cagr=float(hst['cagr']), dd=float(hst['maxdd']), worst12=float(r12.min()), corr=float(corr)),
     'episodes': [dict(start=str(a_), bottom=str(b_), depth=float(c_), days_down=int(d_), recovered=str(e_) if e_ else None, days_up=f_) for a_, b_, c_, d_, e_, f_ in EP],
     'benchmarks': [dict(index=nm, tri=tri, **(r or {}), note=note) for nm, tri, r, note in BEN], 'rebuilt_mom50': REP, 'order_size': PS_}
clean = lambda o: {k: clean(v) for k, v in o.items()} if isinstance(o, dict) else [clean(v) for v in o] if isinstance(o, list) else (None if isinstance(o, float) and not np.isfinite(o) else o)
json.dump(clean(J), open(os.path.join(sb.RES, 'gaps_bt.json'), 'w'))
open(os.path.join(sb.RES, 'gaps_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
