"""Pro checks + GROWTH 10 hardening (PARESH's 17 Dec 2026 queue, items 5, 6 and 9). Research only: nothing here changes the live engine.
Same harness as entry_bt.py: live MID 10 / GROWTH 10 execution (two half-portfolios day 1 + 11, 25% band, weekly SuperTrend(10,3)
exit, two-step breadth gold, 0.3%/side, after tax, delisted stocks in prices), from FROM (default 2018-01-01).
  A) GROWTH 10: the 4-quarter EPS check and the promoter filter, each on and off (point-in-time NSE shareholding + SAST history).
  B) Pro checks on both: overfitting holdout (parameter grid, choose on 2018-22, judge 2023-now), costs + slippage tiers by liquidity,
     quarterly rebalance after tax, volatility sizing, sector cap (max 3 or 2 of 10 per industry).
  C) Rank buffer vs weekly swap: MID 10 (keep while top 20) and a MID 30 (keep while top 45 / 60), monthly vs weekly.
A change is worth making only if it wins in BOTH halves (2018-20 and 2021-now) and the worst fall is not deeper by more than 1 pt."""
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


# ───────────── 4-quarter EPS check (live rule: TTM EPS of the latest 4 quarters > the 4 quarters a year earlier) ─────────────
# From the cached Screener page's quarterly table (13 quarters). A quarter counts as known 45 days after it ends (60 for March).
MONS = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}
def qeps(sym):
    p = os.path.join(SD, sym + '.html')
    if not os.path.exists(p): return None
    html = open(p, encoding='utf-8', errors='replace').read()
    i = html.find('id="quarters"')
    if i < 0: return None
    j = html.find('<table', i); k = html.find('</table>', j); t = html[j:k]
    heads = [re.sub(r'<[^>]+>', '', h).strip() for h in re.findall(r'<th[^>]*>([\s\S]*?)</th>', t)][1:]
    for row in re.findall(r'<tr[^>]*>([\s\S]*?)</tr>', t):
        cells = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', x).replace('&nbsp;', ' ')).strip() for x in re.findall(r'<td[^>]*>([\s\S]*?)</td>', row)]
        if not cells or not cells[0].lower().startswith('eps in rs'): continue
        out = []
        for h, v in zip(heads, cells[1:]):
            m = re.match(r'([A-Z][a-z]{2}) (\d{4})', h)
            try: x = float(v.replace(',', ''))
            except Exception: continue
            if m:
                qe = pd.Timestamp(int(m.group(2)), MONS[m.group(1)], 1) + pd.offsets.MonthEnd(0)
                out.append((qe + pd.Timedelta(days=60 if qe.month == 3 else 45), x))
        return sorted(out)
    return None
QE = {s: qeps(s) for s in U}; QE = {s: v for s, v in QE.items() if v}
def q_ok(s, t):
    v = QE.get(s)
    if not v: return True, False
    known = [x for d_, x in v if d_ <= t]
    if len(known) < 8: return True, False
    a, b = sum(known[-4:]), sum(known[-8:-4])
    return (a > b if b > 0 else a > 0), True        # live: q_eps_g > 0; a non-positive base -> needs positive TTM EPS
sb.log('quarterly EPS tables', len(QE))

# ───────────── promoter filter history (NSE shareholding pattern + SAST Reg 29, point in time) ─────────────
import alerts, datetime as dt_
PD_ = os.path.join(sb.DATA, 'promoter'); os.makedirs(PD_, exist_ok=True)
nse = alerts.NSE(); sb.log('NSE session', nse.ok)
PH = {}
pdl = time.time() + 60 * float(os.environ.get('PROMO_MIN', '60'))
for s in sorted(U):
    fp = os.path.join(PD_, s + '.json')
    if not os.path.exists(fp):
        if not nse.ok or time.time() > pdl: continue
        j = nse.get('corporate-share-holdings-master', index='equities', symbol=s)
        if j is None: continue
        json.dump(j, open(fp, 'w'))
    q = []
    for r in json.load(open(fp)) or []:
        try:
            qd = pd.to_datetime(r['date'], format='%d-%b-%Y'); bd = alerts.pdate(r.get('broadcastDate', ''))
            known = pd.Timestamp(bd) if bd else qd + pd.Timedelta(days=21)
            q.append((qd, known, float(r['pr_and_prgrp'])))
        except Exception: pass
    if q: PH[s] = sorted(set(q))
sb.log('shareholding history', len(PH), 'of', len(U))
SA = collections.defaultdict(list)
m0 = pd.Timestamp(sb.TRADE_FROM - pd.Timedelta(days=120)).to_period('M'); m1 = dates[-1].to_period('M')
for mp in pd.period_range(m0, m1, freq='M'):
    fp = os.path.join(PD_, f'sast_{mp}.json')
    if not os.path.exists(fp) or mp >= m1 - 1:
        if not nse.ok: continue
        a_, b_ = mp.start_time.date(), min(mp.end_time.date(), dates[-1].date())
        j = nse.get('corporate-sast-reg29', index='equities', from_date=alerts.F(a_), to_date=alerts.F(b_))
        if j is None: continue
        json.dump(j, open(fp, 'w'))
    for r in ((json.load(open(fp)) or {}).get('data') or []):
        s = (r.get('symbol') or '').strip()
        if s not in U or (r.get('promoterType') or '').upper() != 'Y': continue
        if re.search(r'inter.?se|gift|transmission|family|off.?market transfer', str(r.get('acquisitionMode')), re.I): continue
        sale = (r.get('acqSaleType') or '').lower().startswith('sale')
        try: pct = float(r.get('totSaleShare') if sale else r.get('totAcqShare'))
        except Exception: continue
        d_ = alerts.pdate(r.get('timestamp') or r.get('sysTime'))
        if d_: SA[s].append((pd.Timestamp(d_), -pct if sale else pct, str(r.get('application_no'))))
for s in SA: SA[s] = sorted(set(SA[s]))
sb.log('SAST promoter rows', sum(len(v) for v in SA.values()), 'stocks', len(SA))
def promo_flag(s, t):
    h = [x for x in PH.get(s, []) if x[1] <= t]
    if len(h) >= 2 and h[-1][2] - h[-2][2] <= -1: return True
    net = {}
    for d_, v, app in SA.get(s, []):
        if t - pd.Timedelta(days=90) < d_ <= t: net[(d_, v)] = v     # one disclosure repeated per group member -> count once
    return sum(net.values()) <= -1

# ───────────── sector map (NSE industry, today's lists) ─────────────
sec = {}
for url in ['https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv', 'https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv',
            'https://nsearchives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv']:
    try:
        raw = core.http_get(url, tries=3)
        if raw:
            import io
            x = pd.read_csv(io.BytesIO(raw)); x.columns = [k.strip() for k in x.columns]
            for _, r in x.iterrows(): sec.setdefault(str(r['Symbol']).strip(), str(r['Industry']).strip())
    except Exception as e: sb.log('sector list failed', url, e)
SECJ = np.array([sec.get(s, '') for s in cols]); sb.log('stocks with an industry', len(sec))

# ───────────── rank lists ─────────────
wkf = mk.groupby(wkey).min()
SIGW = set(int(v) for v in wkf.values) | chg
SIGQ = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values if dates[v].month in (1, 4, 7, 10)) | chg for k in sb.OFFSETS}
need = sorted(set(need) | SIGW | set(me))
need = [x for x in need if dates[x] >= sb.TRADE_FROM - pd.Timedelta(days=20)]
RKS = collections.defaultdict(dict); BLK = {}; QSTAT = collections.Counter()
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS)
    eg = pd.Series({s: yoy(s, 'eps', t) for s in ls.index}, dtype=float); sg = pd.Series({s: yoy(s, 'sales', t) for s in ls.index}, dtype=float)
    G50 = (eg >= 0.5) & (sg >= 0.3)
    t50 = list(ls.index[:50]); qk = {s: q_ok(s, t) for s in t50}
    g10 = [s for s in t50 if G50.get(s, False)] + [s for s in t50 if not G50.get(s, False)] + list(ls.index[50:])
    gq = [s for s in t50 if G50.get(s, False) and qk[s][0]]; g10q = gq + [s for s in t50 if s not in gq] + list(ls.index[50:])
    QSTAT['grower slots'] += sum(G50.get(s, False) for s in t50); QSTAT['with 8 quarters'] += sum(G50.get(s, False) and qk[s][1] for s in t50)
    QSTAT['dropped by 4Q'] += sum(G50.get(s, False) and not qk[s][0] for s in t50)
    RKS['mid'][d] = [ci[s] for s in lm.index[:100]]; RKS['g10'][d] = [ci[s] for s in g10[:100]]; RKS['g10q'][d] = [ci[s] for s in g10q[:100]]
    BLK[d] = set(ci[s] for s in set(lm.index[:40]) | set(g10[:40]) | set(g10q[:40]) if promo_flag(s, t))
    QSTAT['blocked'] += len(BLK[d])
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

# ───────────── simulator with hooks ─────────────
src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:"),
             ('keep = 2 * N;', 'keep = KEEP;'),
             ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * 1.25 and j in pos:'),
             ('if goal > cur * 1.02 + 1:', 'if goal > cur * 1.25 + 1:'),
             ('target = (kept + [j for j in r if j not in kept])[:N]', 'target = SEL(d, kept, r, N)'),
             ('goal = value * w; px = Cx[d, j]', 'goal = value * w * WT(d, j, target); px = Cx[d, j]'),
             ('(1 - COST)', '(1 - CST(d, j))'),
             ('kept = [j for j in held if j in zone]', 'kept = [j for j in held if j in zone] + [j for j in held if j not in zone and KEEPX(d, j, pos)]')]:
    assert a in src, a; src = src.replace(a, b)
VOLA = F['vol'].to_numpy(); ADV = F['adv'].to_numpy()
def sel_plain(d, kept, r, N): return (kept + [j for j in r if j not in kept])[:N]
def sel_promo(d, kept, r, N):
    b = BLK.get(d, set()); return (kept + [j for j in r if j not in kept and j not in b])[:N]
def sel_cap(m):
    def f(d, kept, r, N):
        out = list(kept); cnt = collections.Counter(SECJ[j] for j in out if SECJ[j])
        for j in r:
            if len(out) >= N: break
            if j in out: continue
            s_ = SECJ[j]
            if s_ and cnt[s_] >= m: continue
            out.append(j); cnt[s_] += 1 if s_ else 0
        return out
    return f
def wt_eq(d, j, target): return 1.0
def wt_vol(d, j, target):
    v = [VOLA[d - 1, k] for k in target]; v = [x for x in v if x == x and x > 0]
    if not v or not (VOLA[d - 1, j] > 0): return 1.0
    return min(2.0, (1 / VOLA[d - 1, j]) / np.mean([1 / x for x in v]))
def cst_flat(x): return lambda d, j: x
def cst_tier(d, j):    # liquidity tiers: cost + slippage per side by the stock's median turnover (Rs/day)
    a_ = ADV[d - 1, j] if d > 0 else np.nan
    if not (a_ > 0): return 0.008
    return 0.003 + (0.005 if a_ < 1e8 else 0.002 if a_ < 2.5e8 else 0.0005)
def kx_none(d, j, pos): return False
def kx_tax(win):   # 17 Dec 2026 (PARESH, via the pro-practice thread): a holding that would leave only on rank, within `win` days of 12 months, is kept until it turns long-term
    def f(d, j, pos):
        h = (dates[d] - dates[pos[j]['entry_day']]).days
        return 365 - win <= h <= 365
    return f
def make(keep, sel=sel_plain, wt=wt_eq, cst=cst_flat(0.003), kx=kx_none):
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=keep, SEL=sel, WT=wt, CST=cst, KEEPX=kx); exec(src, ns); return ns['simulate']
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()

def part(nav, a, b):
    s = nav[(nav.index >= a) & (nav.index < b)]
    if len(s) < 50: return np.nan
    return (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1
rows = []
def run(group, name, key, n, keep, sig='M', **kw):
    sim = make(keep, **kw); S_ = SIGQ if sig == 'Q' else SIG
    if sig == 'W':
        o = sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIGW, n, ('trail', .20), False, True, cash_rate=0.06); out = {k: o for k in sb.OFFSETS}
    else:
        out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, S_[k], n, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, y = sb.stats(nav); ta = np.array(out[a_][1] + out[b_][1], float)
        rows.append({'group': group, 'v': name, **st_, 'in_2018_22': part(nav, '2018-01-01', '2023-01-01'), 'out_2023_now': part(nav, '2023-01-01', '2100-01-01'),
                     'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2, 'tax': (out[a_][3] + out[b_][3]) / 2 / sb.CAP})
        if sig == 'W': break
    sb.log(group, name, f'{time.time()-t0:.0f}s')

# A) GROWTH 10 checks
run('A GROWTH 10 checks', 'GROWTH 10, no 4Q check, no promoter filter', 'g10', 10, 20)
run('A GROWTH 10 checks', '+ promoter filter only', 'g10', 10, 20, sel=sel_promo)
run('A GROWTH 10 checks', '+ 4-quarter EPS check only', 'g10q', 10, 20)
run('A GROWTH 10 checks', '+ both (live, without the Gemini override)', 'g10q', 10, 20, sel=sel_promo)
run('A MID 10 promoter', 'MID 10 without promoter filter', 'mid', 10, 20)
# B) pro checks
for lab, key, sel0 in (('MID 10', 'mid', sel_promo), ('GROWTH 10', 'g10q', sel_promo)):
    g = 'B ' + lab
    run(g, f'{lab} live', key, 10, 20, sel=sel0)
    run(g, '+ costs 0.6%/side', key, 10, 20, sel=sel0, cst=cst_flat(0.006))
    run(g, '+ costs by liquidity (0.35-0.8%/side)', key, 10, 20, sel=sel0, cst=cst_tier)
    run(g, 'quarterly rebalance (after tax)', key, 10, 20, sig='Q', sel=sel0)
    run(g, 'tax hold: rank exit within 30 days of 12 months waits for LTCG', key, 10, 20, sel=sel0, kx=kx_tax(30))
    run(g, 'tax hold: rank exit within 60 days of 12 months waits for LTCG', key, 10, 20, sel=sel0, kx=kx_tax(60))
    run(g, 'volatility sizing (inverse vol, max 2x)', key, 10, 20, sel=sel0, wt=wt_vol)
    sp = lambda m: (lambda d, kept, r, N: sel_cap(m)(d, kept, [j for j in r if j in kept or j not in BLK.get(d, set())], N))
    run(g, 'sector cap: max 3 of 10 (30%)', key, 10, 20, sel=sp(3))
    run(g, 'sector cap: max 2 of 10 (20%)', key, 10, 20, sel=sp(2))
    for n in (8, 10, 12):
        for km in (1.5, 2, 3):
            run('H ' + lab, f'top {n}, keep while top {int(n * km)}', key, n, int(n * km), sel=sel0)
# C) rank buffer vs weekly swap
run('C MID 10', 'monthly, keep while top 20 (live)', 'mid', 10, 20, sel=sel_promo)
run('C MID 10', 'weekly swap (keep while top 10)', 'mid', 10, 10, sig='W', sel=sel_promo)
run('C MID 10', 'weekly check, keep while top 20', 'mid', 10, 20, sig='W', sel=sel_promo)
run('C MID 30', 'monthly, keep while top 45', 'mid', 30, 45, sel=sel_promo)
run('C MID 30', 'monthly, keep while top 60', 'mid', 30, 60, sel=sel_promo)
run('C MID 30', 'weekly swap (keep while top 30)', 'mid', 30, 30, sig='W', sel=sel_promo)
run('C MID 30', 'weekly check, keep while top 45', 'mid', 30, 45, sig='W', sel=sel_promo)

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'pro_runs.csv'), index=False)
S = R.groupby(['group', 'v'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), i_=('in_2018_22', 'mean'), o_=('out_2023_now', 'mean'),
        win=('win', 'mean'), trades=('trades', 'mean'), tax=('tax', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Pro checks + GROWTH 10 hardening ({sb.TRADE_FROM.date()} to {dates[-1].date()}; live execution, after tax)', '',
     f"NIFTY 500: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. Run took {time.time()-t0:.0f}s. Shareholding history for {len(PH)} of {len(U)} stocks, "
     f"SAST promoter rows {sum(len(v) for v in SA.values())}, quarterly EPS tables {len(QE)}, industry known for {len(sec)} stocks.",
     f"4-quarter check: of {QSTAT['grower slots']} grower slots, {QSTAT['with 8 quarters']} had 8 known quarters (Screener shows 13, so only the last ~1.5 years), "
     f"{QSTAT['dropped by 4Q']} dropped. Promoter flags in the top 40 lists: {QSTAT['blocked']} stock-days over {len(need)} rank days.",
     'Not modelled here: GROWTH 10 results-day 5% fall exit, the Gemini promoter override (can\'t be replayed), circuit-day fills. "tax" = tax paid / starting capital.', '']
for g, D in S.groupby('group', sort=False):
    base = D.iloc[0]
    L += [f'## {g}', '', '| Variant | %/yr | worst start | 2018-20 | 2021-now | 2018-22 | 2023-now | worst fall avg / worst | worst year | Sharpe | win | trades/yr-ish | tax | both halves better? |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for k, r in enumerate(D.itertuples()):
        v = '' if k == 0 else ('YES' if (r.a > base.a and r.b > base.b and r.dd >= base.dd - 0.01) else 'no')
        L.append(f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.i_)} | {p(r.o_)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | {r.trades:.0f} | {p(r.tax)} | {v} |")
    if g.startswith('H '):
        best = D.sort_values('i_', ascending=False).iloc[0]; live = D[D.v == 'top 10, keep while top 20'].iloc[0]
        rk = int((D['o_'] > live.o_).sum()) + 1
        L += ['', f"Holdout: best on 2018-22 = **{best.v}** ({p(best.i_)}%) → 2023-now {p(best.o_)}%. Live (top 10 / keep 20) 2023-now {p(live.o_)}%, "
                  f"#{rk} of {len(D)}; grid median 2023-now {p(D['o_'].median())}%."]
    L.append('')
open(os.path.join(sb.RES, 'pro_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
