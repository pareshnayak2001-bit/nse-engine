"""17 Dec 2026 research batch, part A (PARESH's queue items 2, 3, 7, 8b-d). Research only; the live system is not touched.

Data: NSE bhavcopies 2013+ (delisted included), Screener pages + chart TTM EPS cached by earlier tests (bt_data/screener*),
portfolios from FROM (default 2017-01, when Screener EPS history starts to be usable) with the live MID 10 machinery
(two half-portfolios day 1 + day 11, 25% band, keep 2N, weekly SuperTrend exit, two-step breadth gold, 0.3%/side, after tax).

ITEM 2  Fair value + buy price per stock: fair P/E = own median P/E over up to 5 years (min 2), cut for slow growth
        (TTM EPS growth >= 15%: x1, 0-15%: x0.85, falling: x0.6); fair value = TTM EPS (used 60 days after the quarter) x fair P/E;
        buy price = fair value x 0.85 (15% margin of safety). Negative cash-flow flag = latest annual operating cash flow < 0
        (annual figures used from year-end + 92 days). Tested as "don't BUY" filters (holdings kept) on MID 10, GROWTH 10, QUALITY 30,
        plus an event study of price / fair value buckets.
ITEM 3  Industry groups (Screener 'Industry'): group RS = median 6-month return of its liquid members; group surge = share of members
        above their 50-day average up 30+ points in 20 days to 70%+ with a top-20% 1-month move. Tight fixed stops 7% / 10% on top of
        the SuperTrend exit. (News-impact replay: no history before the 24 Nov 2026 collector -> not testable.)
ITEM 7  Factor check: monthly regression of each list on market, size, momentum, value (E/P) and quality factors built from the same data.
ITEM 8  GROWTH 10 with EPS used 60 / 90 days late; fills on circuit-locked days; 7.5% per-stock cap across MID 10 A + B + GROWTH 10.
"""
import os, sys, time, json, re, collections, traceback
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb, r17_common as rc

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}; nD, nS = A.shape
sb.TRADE_FROM = pd.Timestamp(os.environ.get('FROM', '2017-01-01'))
STDOWN, WEEK_END = rc.supertrend_down(A, H, Lo)
UPL, DNL = rc.circuit_locks(A, H, Lo)
B = rb.breadth(A, H, Lo, TV); br = B['br200'].reindex(dates)
weak = (br < 40).fillna(False).to_numpy(); vweak = (br < 25).fillna(False).to_numpy()
e = np.where(vweak, 0., np.where(weak, .5, 1.))
G = rc.gold_series(dates, os.path.join(sb.DATA, 'gold.csv'))
gret = (G / G.shift(1)).fillna(1.0).to_numpy()
days = np.r_[0, np.diff(dates.values).astype('timedelta64[D]').astype(float)]
GROW = np.where(weak, gret, 1.06 ** (days / 365.25))
chg = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
mk = pd.Series(range(nD), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | chg for k in sb.OFFSETS}
need = sorted(set().union(*SIG.values()))
need = [x for x in need if dates[x] >= sb.TRADE_FROM - pd.Timedelta(days=20)]
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=40)))
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}
PQ = {'min_turnover_cr': 10, 'size_rank': [101, 500], 'size_rank_floor_cr': 1}
Cn = F['C'].to_numpy(); ADV = F['adv'].to_numpy()
OUT = []      # summary lines, written as we go
def flush():
    open(os.path.join(sb.RES, 'r17_fund_summary.md'), 'w').write('\n'.join(OUT) + '\n')
sb.log('panel', A.shape, f'{time.time()-t0:.0f}s')

# ───────────── Screener data already cached (charts: TTM EPS + sales; pages: annual tables, industry) ─────────────
SD = os.path.join(sb.DATA, 'screener'); GD = os.path.join(sb.DATA, 'screener_g')
GS = {}
for f in (os.listdir(GD) if os.path.isdir(GD) else []):
    s = f[:-5]
    if not f.endswith('.json') or s not in ci: continue
    try: j = json.load(open(os.path.join(GD, f)))
    except Exception: continue
    g = {}
    for k in ('eps', 'sales'):
        v = j.get(k) or []
        if len(v) >= 2: g[k] = (np.array(pd.to_datetime([x[0] for x in v]).values.astype('datetime64[D]')), np.array([x[1] for x in v], float))
    if g: GS[s] = g
assert len(GS) >= 300, f'Screener chart data missing ({len(GS)} stocks) - cache not restored'
dv = dates.values.astype('datetime64[D]')
def eps_panel(lag):
    EP = np.full((nD, nS), np.nan)
    for s, g in GS.items():
        if 'eps' not in g: continue
        dts, v = g['eps']; j = ci[s]
        k = np.searchsorted(dts + np.timedelta64(lag, 'D'), dv, side='right') - 1
        ok = k >= 0; kk = np.where(ok, k, 0)
        age = dv - (dts[kk] + np.timedelta64(lag, 'D'))
        EP[:, j] = np.where(ok & (age <= np.timedelta64(200, 'D')), v[kk], np.nan)
    return EP
def yoy_fn(lag_days):
    LAG = np.timedelta64(lag_days, 'D')
    def yoy(s, k, t):
        g = GS.get(s, {}).get(k)
        if g is None: return np.nan
        dts, v = g; i = np.searchsorted(dts, np.datetime64(t, 'D') - LAG, side='right') - 1
        if i < 0 or (np.datetime64(t, 'D') - LAG - dts[i]) > np.timedelta64(200, 'D'): return np.nan
        j = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
        if j < 0 or (dts[i] - dts[j]) > np.timedelta64(420, 'D') or v[j] <= 0: return np.nan
        return v[i] / v[j] - 1
    return yoy
EP60 = eps_panel(60)
sb.log('chart EPS', len(GS))

# annual tables (point in time: year-end + 92 days) + industry, parsed once per stock
from bs4 import BeautifulSoup
ANN = {}; IND = {}
def ann_table(html):
    s = BeautifulSoup(html, 'lxml')
    pl, bs, ra, cf = (core._table(s, k) for k in ['profit-loss', 'balance-sheet', 'ratios', 'cash-flow'])
    if pl is None or pl.empty: return None, None
    cl = list(pl.columns)
    bank = core._row(pl, cl, 'Revenue').notna().any() and not core._row(pl, cl, 'Sales').notna().any()
    m = re.search(r'title="Broad Sector">([^<]*)<', html)
    d = pd.DataFrame({'sales': core._row(pl, cl, 'Sales', 'Revenue'), 'np': core._row(pl, cl, 'Net Profit'), 'eqcap': core._row(bs, cl, 'Equity Capital'),
                      'reserves': core._row(bs, cl, 'Reserves'), 'borrow': core._row(bs, cl, 'Borrowings', 'Borrowing'), 'roce': core._row(ra, cl, 'ROCE'),
                      'cfo': core._row(cf, cl, 'Cash from Operating')})
    d['avail'] = [pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92) for k in cl]
    d = d.dropna(subset=['np']).sort_values('avail').reset_index(drop=True)
    eq = d['eqcap'] + d['reserves']; prev = lambda x, k=1: x.shift(k)
    d['roe'] = 100 * d['np'] / ((eq + prev(eq).fillna(eq)) / 2); d['de'] = d['borrow'] / eq
    g3 = lambda x: np.where((x > 0) & (prev(x, 3) > 0), (x / prev(x, 3)) ** (1 / 3) - 1, np.nan)
    d['np_cagr3'] = g3(d['np']); d['sales_cagr3'] = g3(d['sales'])
    d['q'] = d['roce'].where(d['roce'].notna(), d['roe'])
    d['fin'] = bool(bank or (m and m.group(1).strip() == 'Financial Services'))
    ind = None
    for key in ('Industry', 'Broad Industry', 'Sector'):
        mm = re.search(r'title="' + key + r'"[^>]*>\s*([^<]+?)\s*<', html)
        if mm: ind = mm.group(1).strip(); break
    return d[['avail', 'q', 'de', 'np_cagr3', 'sales_cagr3', 'cfo', 'fin']], ind
for f in (os.listdir(SD) if os.path.isdir(SD) else []):
    if not f.endswith('.html'): continue
    s = f[:-5]
    if s not in ci: continue
    try:
        d, ind = ann_table(open(os.path.join(SD, f), encoding='utf-8', errors='replace').read())
        if d is not None and len(d): ANN[s] = d
        if ind: IND[s] = ind
    except Exception as ex: pass
sb.log('annual tables', len(ANN), 'industry', len(IND), f'{time.time()-t0:.0f}s')
def ann_at(s, t):
    d = ANN.get(s)
    if d is None: return None
    d = d[d['avail'] <= t]
    return None if d.empty else d.iloc[-1]

# ───────────── ITEM 2 panels: fair value, buy price, cash-flow flag ─────────────
PE = np.where(EP60 > 0, Cn / EP60, np.nan)
PEd = pd.DataFrame(PE, index=dates)
wk = PEd.groupby(dates.to_period('W-FRI')).last()
MED = wk.rolling(260, min_periods=104).median()
MED.index = [dates[i] for i in WEEK_END[:len(MED)]]
MED = MED.reindex(dates).ffill(limit=10).to_numpy()
def sh(x, k):
    o = np.full_like(x, np.nan); o[k:] = x[:-k]; return o
with np.errstate(invalid='ignore', divide='ignore'):
    g_eps = EP60 / sh(EP60, 252) - 1
    g_eps = np.where(sh(EP60, 252) > 0, g_eps, np.nan)
    cut = np.where(g_eps >= 0.15, 1.0, np.where(g_eps >= 0, 0.85, 0.6)); cut = np.where(np.isfinite(g_eps), cut, 1.0)
    FV = np.where((EP60 > 0) & np.isfinite(MED), EP60 * MED * cut, np.nan)
    PFV = Cn / FV                                # price / fair value (NaN = no data)
    NEGEPS = (EP60 <= 0)                         # loss-making on TTM EPS: no fair value -> treated as 'no data'
CFNEG = np.zeros((nD, nS), bool)
for s, d in ANN.items():
    j = ci[s]; x = d.dropna(subset=['cfo'])
    if x.empty: continue
    k = np.searchsorted(x['avail'].values.astype('datetime64[D]'), dv, side='right') - 1
    neg = x['cfo'].to_numpy() < 0
    CFNEG[:, j] = np.where(k >= 0, neg[np.maximum(k, 0)], False)
sb.log('fair value days with data', int(np.isfinite(PFV).sum()), f'{time.time()-t0:.0f}s')

# event study: monthly, liquid (>= Rs 5 Cr/day) stocks, forward 6M return vs all with a fair value that day
LIQ5 = np.nan_to_num(ADV) >= 5e7
Cfa = A.ffill().to_numpy()
F6 = np.full((nD, nS), np.nan); F6[:-126] = Cfa[126:] / Cfa[:-126] - 1
F3 = np.full((nD, nS), np.nan); F3[:-63] = Cfa[63:] / Cfa[:-63] - 1
mid = int(np.searchsorted(dates.values, np.datetime64('2021-01-01')))
def bucket_study(masks, ref):
    rows = []
    for name, M in masks:
        for part, rng in [('all', me), ('2017-20', [d for d in me if d < mid]), ('2021-now', [d for d in me if d >= mid])]:
            ex, wn, n = [], [], 0
            for d in rng:
                base = np.nanmean(np.where(ref[d], F6[d], np.nan)) if ref[d].any() else np.nan
                v = F6[d][M[d] & np.isfinite(F6[d])]
                if len(v) and np.isfinite(base): ex.append(np.mean(v) - base); wn += int((v > base).sum()); n += len(v)
            rows.append({'group': name, 'part': part, 'obs': n, '6M vs all': np.mean(ex) if ex else np.nan, 'beat': wn / n if n else np.nan})
    return pd.DataFrame(rows)
try:
    REF = LIQ5 & np.isfinite(PFV)
    ES = bucket_study([('Price < buy price (fair value x 0.85)', REF & (PFV < 0.85)), ('Buy price to fair value', REF & (PFV >= 0.85) & (PFV < 1)),
                       ('Fair value to 1.5x', REF & (PFV >= 1) & (PFV < 1.5)), ('Above 1.5x fair value', REF & (PFV >= 1.5)),
                       ('Negative operating cash flow (any liquid stock)', LIQ5 & CFNEG), ('Positive operating cash flow', LIQ5 & ~CFNEG & np.isfinite(PFV))], REF)
    ES.to_csv(os.path.join(sb.RES, 'r17_fairvalue_events.csv'), index=False)
    OUT += ['# 17 Dec research batch A (items 2, 3, 7, 8b-d)', '', f'Trading {sb.TRADE_FROM.date()} to {dates[-1].date()}. Chart EPS for {len(GS)} stocks, annual tables for {len(ANN)}, industry for {len(IND)}.', '',
            '## Item 2: fair value buckets, forward 6 months vs all liquid stocks with a fair value (monthly, before costs)', '',
            '| group | part | obs | 6M vs all % | beat all % |', '|---|---|---|---|---|']
    OUT += [f"| {r.group} | {r.part} | {r.obs} | {rc.fmt(r['6M vs all'])} | {rc.fmt(r.beat, 0)} |" for _, r in ES.iterrows()]
    flush()
except Exception: traceback.print_exc()

# ───────────── ITEM 3 industry groups ─────────────
GRP = sorted(set(IND.values())); gi = {g: k for k, g in enumerate(GRP)}
gcol = np.full(nS, -1);
for s, g in IND.items(): gcol[ci[s]] = gi[g]
LIQ1 = np.nan_to_num(ADV) >= 1e7
R6 = F['r6m'].to_numpy(); R1 = (F['C'] / F['C'].shift(21) - 1).to_numpy(); A50 = Cn > F['dma50'].to_numpy()
nG = len(GRP)
GR6 = np.full((nD, nG), np.nan); GR1 = np.full((nD, nG), np.nan); GB50 = np.full((nD, nG), np.nan)
for k in range(nG):
    m = gcol == k
    if m.sum() < 3: continue
    L_ = LIQ1[:, m]; cnt = L_.sum(axis=1)
    with np.errstate(invalid='ignore'):
        GR6[:, k] = np.where(cnt >= 3, np.nanmedian(np.where(L_, R6[:, m], np.nan), axis=1), np.nan)
        GR1[:, k] = np.where(cnt >= 3, np.nanmedian(np.where(L_, R1[:, m], np.nan), axis=1), np.nan)
        GB50[:, k] = np.where(cnt >= 3, 100 * (L_ & A50[:, m]).sum(axis=1) / np.maximum(cnt, 1), np.nan)
GRS = pd.DataFrame(GR6).rank(axis=1, pct=True).to_numpy()          # 1 = strongest group
GR1r = pd.DataFrame(GR1).rank(axis=1, pct=True).to_numpy()
SURGE = (GB50 - sh(GB50, 20) >= 30) & (GB50 >= 70) & (GR1r >= 0.8)
SURGE = np.nan_to_num(SURGE, nan=0).astype(bool)
cs = np.cumsum(SURGE.astype(np.int32), axis=0); RECENT_SURGE = np.zeros_like(SURGE); w = 42
RECENT_SURGE[w:] = (cs[w:] - cs[:-w]) > 0; RECENT_SURGE[:w] = cs[:w] > 0
def stock_grp(M):          # map group-level (nD, nG) to stocks (nD, nS)
    o = np.zeros((nD, nS), M.dtype) if M.dtype == bool else np.full((nD, nS), np.nan)
    ok = gcol >= 0; o[:, ok] = M[:, gcol[ok]]; return o
S_RS = stock_grp(GRS); S_SURGE = stock_grp(RECENT_SURGE)
try:
    REFL = LIQ5 & (gcol >= 0)[None, :]
    first_surge = SURGE & ~np.nan_to_num(sh(RECENT_SURGE.astype(float), 1), nan=0).astype(bool)
    ES3 = bucket_study([('Member of a group that just surged (first day)', stock_grp(first_surge) & REFL),
                        ('Industry RS top third', REFL & (S_RS >= 2 / 3)), ('Industry RS bottom third', REFL & (S_RS < 1 / 3))], REFL)
    ES3.to_csv(os.path.join(sb.RES, 'r17_groups_events.csv'), index=False)
    OUT += ['', f'## Item 3: industry groups ({nG} Screener industries), forward 6M vs all liquid stocks with an industry', '', '| group | part | obs | 6M vs all % | beat % |', '|---|---|---|---|---|']
    OUT += [f"| {r.group} | {r.part} | {r.obs} | {rc.fmt(r['6M vs all'])} | {rc.fmt(r.beat, 0)} |" for _, r in ES3.iterrows()]
    OUT += ['', f"Group surges per year: {SURGE[int(np.searchsorted(dates.values, sb.TRADE_FROM.to_datetime64())):].sum() / max(1, (dates[-1] - sb.TRADE_FROM).days / 365.25):.1f}"]
    flush()
except Exception: traceback.print_exc()

# ───────────── rankings on signal days ─────────────
RKS = collections.defaultdict(dict)
yo7, yo60, yo90 = yoy_fn(7), yoy_fn(60), yoy_fn(90)
top = lambda idx: [ci[s] for s in idx[:60]]
first = lambda lst, f: [s for s in lst if f(s)] + [s for s in lst if not f(s)]
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS); lq = core.momentum_scores(F, t, c, PQ)
    t50 = list(ls.index[:50])
    for key, yo in (('g10', yo7), ('g10_lag60', yo60), ('g10_lag90', yo90)):
        G50 = {s: (yo(s, 'eps', t) >= 0.5) and (yo(s, 'sales', t) >= 0.3) for s in t50}
        RKS[key][d] = top(first(t50, lambda s: G50.get(s, False)))
    RKS['mid10'][d] = top(lm.index)
    # QUALITY 30: 60% momentum percentile + 40% quality percentile (ROCE/ROE, low D/E, 3y profit + sales CAGR; no data = 0.5)
    if len(lq):
        rows = {}
        for s in lq.index:
            a = ann_at(s, t)
            if a is not None: rows[s] = a
        Q = pd.DataFrame(rows).T.reindex(lq.index) if rows else pd.DataFrame(index=lq.index, columns=['q', 'de', 'np_cagr3', 'sales_cagr3', 'fin'])
        fin = Q['fin'].fillna(False).astype(bool); num = lambda k: pd.to_numeric(Q[k], errors='coerce')
        q = pd.concat([num('q').rank(pct=True), (-num('de')).where(~fin).rank(pct=True), num('np_cagr3').rank(pct=True), num('sales_cagr3').rank(pct=True)], axis=1).mean(axis=1).fillna(0.5)
        sc = 0.6 * lq.rank(pct=True) + 0.4 * q.rank(pct=True)
        RKS['q30'][d] = [ci[s] for s in sc.sort_values(ascending=False).index[:120]]
        # cheapness tilt (item 2): 70% momentum + 30% fair-value discount (no data = middle)
        disc = pd.Series({s: PFV[d, ci[s]] for s in lq.index}); dr = (-disc).rank(pct=True).fillna(0.5)
        RKS['q30_cheap'][d] = [ci[s] for s in (0.7 * sc.rank(pct=True) + 0.3 * dr).sort_values(ascending=False).index[:120]]
    else: RKS['q30'][d] = []; RKS['q30_cheap'][d] = []
    disc = pd.Series({s: PFV[d, ci[s]] for s in lm.index}); dr = (-disc).rank(pct=True).fillna(0.5)
    RKS['mid10_cheap'][d] = top((0.7 * lm.rank(pct=True) + 0.3 * dr).sort_values(ascending=False).index)
    # item 3: industry variants
    rs = lambda s: S_RS[d, ci[s]]
    RKS['mid10_rs_top3'][d] = top([s for s in lm.index if not (rs(s) < 2 / 3)])          # unknown industry passes
    RKS['mid10_rs_blend'][d] = top((0.7 * lm.rank(pct=True) + 0.3 * pd.Series({s: rs(s) for s in lm.index}).fillna(0.5)).sort_values(ascending=False).index)
    RKS['mid10_surge_first'][d] = top(first(list(lm.index), lambda s: bool(S_SURGE[d, ci[s]])))
    g10 = [cols[j] for j in RKS['g10'][d]]
    RKS['g10_rs_top3'][d] = top([s for s in g10 if not (rs(s) < 2 / 3)])
    gg = set(s for s in t50 if (yo7(s, 'eps', t) >= 0.5) and (yo7(s, 'sales', t) >= 0.3))
    RKS['g10_surge_first'][d] = top([s for s in t50 if s in gg and S_SURGE[d, ci[s]]] + [s for s in t50 if s in gg and not S_SURGE[d, ci[s]]]
                                    + [s for s in t50 if s not in gg and S_SURGE[d, ci[s]]] + [s for s in t50 if s not in gg and not S_SURGE[d, ci[s]]])
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

# ───────────── portfolios ─────────────
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
def blockf(M):
    return lambda d: set(np.nonzero(M[d])[0])
OVER = np.nan_to_num(PFV, nan=0) > 1.0; OVERBP = np.nan_to_num(PFV, nan=0) > 0.85; OVER15 = np.nan_to_num(PFV, nan=0) > 1.5
NAV = {}; rows = []; HOLD = {}
def run(name, key, n, FIX=0.0, locks=False, BLOCKF=None, rec=False, offs=sb.OFFSETS):
    out = {}
    for k in offs:
        hr = {} if rec else None
        sim = rc.make_sim(GROW, STDOWN, 2 * n, FIX=FIX, UPL=UPL if locks else None, DNL=DNL if locks else None, BLOCKF=BLOCKF, HREC=hr)
        out[k] = sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, SIG[k], n, ('trail', .20), False, True, cash_rate=0.06)
        if rec: HOLD[(name, k)] = hr
    for a_, b_ in [(0, 10), (5, 15)]:
        if a_ not in out or b_ not in out: continue
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, _ = sb.stats(nav); ta = np.array(out[a_][1] + out[b_][1], float)
        rows.append({'v': name, **st_, 'a': rc.part_cagr(nav, sb.TRADE_FROM, '2021-01-01'), 'win': np.mean(ta > 0) if len(ta) else np.nan, 'trades': len(ta) / 2})
        if a_ == 0: NAV[name] = nav
    sb.log(name, f'{time.time()-t0:.0f}s')
    return out
VAR = [
    ('MID 10 live', 'mid10', 10, {}),
    ('MID 10, skip buys above fair value', 'mid10', 10, {'BLOCKF': blockf(OVER)}),
    ('MID 10, buy only at/below buy price (fair value x 0.85)', 'mid10', 10, {'BLOCKF': blockf(OVERBP)}),
    ('MID 10, skip buys above 1.5x fair value', 'mid10', 10, {'BLOCKF': blockf(OVER15)}),
    ('MID 10, skip negative cash flow', 'mid10', 10, {'BLOCKF': blockf(CFNEG)}),
    ('MID 10, skip above fair value OR negative cash flow', 'mid10', 10, {'BLOCKF': blockf(OVER | CFNEG)}),
    ('MID 10, 70% momentum + 30% fair-value discount', 'mid10_cheap', 10, {}),
    ('GROWTH 10 live', 'g10', 10, {}),
    ('GROWTH 10, skip buys above fair value', 'g10', 10, {'BLOCKF': blockf(OVER)}),
    ('GROWTH 10, buy only at/below buy price', 'g10', 10, {'BLOCKF': blockf(OVERBP)}),
    ('GROWTH 10, skip buys above 1.5x fair value', 'g10', 10, {'BLOCKF': blockf(OVER15)}),
    ('GROWTH 10, skip negative cash flow', 'g10', 10, {'BLOCKF': blockf(CFNEG)}),
    ('GROWTH 10, skip above fair value OR negative cash flow', 'g10', 10, {'BLOCKF': blockf(OVER | CFNEG)}),
    ('QUALITY 30 (paper rules)', 'q30', 30, {}),
    ('QUALITY 30, skip buys above fair value', 'q30', 30, {'BLOCKF': blockf(OVER)}),
    ('QUALITY 30, buy only at/below buy price', 'q30', 30, {'BLOCKF': blockf(OVERBP)}),
    ('QUALITY 30, skip buys above 1.5x fair value', 'q30', 30, {'BLOCKF': blockf(OVER15)}),
    ('QUALITY 30, skip negative cash flow', 'q30', 30, {'BLOCKF': blockf(CFNEG)}),
    ('QUALITY 30, 70% blend + 30% fair-value discount', 'q30_cheap', 30, {}),
    # item 3
    ('MID 10, industry RS top third only', 'mid10_rs_top3', 10, {}),
    ('MID 10, 70% momentum + 30% industry RS', 'mid10_rs_blend', 10, {}),
    ('MID 10, surging-group stocks first', 'mid10_surge_first', 10, {}),
    ('GROWTH 10, industry RS top third only', 'g10_rs_top3', 10, {}),
    ('GROWTH 10, surging-group stocks first (after growers)', 'g10_surge_first', 10, {}),
    ('MID 10 + 7% stop from entry', 'mid10', 10, {'FIX': 0.07}),
    ('MID 10 + 10% stop from entry', 'mid10', 10, {'FIX': 0.10}),
    ('GROWTH 10 + 7% stop from entry', 'g10', 10, {'FIX': 0.07}),
    ('GROWTH 10 + 10% stop from entry', 'g10', 10, {'FIX': 0.10}),
    # item 8
    ('GROWTH 10, EPS/sales growth used 60 days late', 'g10_lag60', 10, {}),
    ('GROWTH 10, EPS/sales growth used 90 days late', 'g10_lag90', 10, {}),
    ('MID 10, no fills on circuit-locked days', 'mid10', 10, {'locks': True}),
    ('GROWTH 10, no fills on circuit-locked days', 'g10', 10, {'locks': True}),
]
OUTS = {}
for name, key, n, kw in VAR:
    try: OUTS[name] = run(name, key, n, rec=name in ('MID 10 live', 'GROWTH 10 live'), **kw)
    except Exception: traceback.print_exc()
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'r17_fund_runs.csv'), index=False)
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        a=('a', 'mean'), b=('cagr_2021_now', 'mean'), win=('win', 'mean'), trades=('trades', 'mean')).reset_index()
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
OUT += ['', f'## Portfolios ({sb.TRADE_FROM.date()} to {dates[-1].date()}, after tax, avg of 2 start-day pairs)', '', f"NIFTY 500 {rc.fmt(bst['cagr'])}%/yr, worst fall {rc.fmt(bst['maxdd'])}%.", '',
        '| variant | %/yr | worst start | to 2020 | 2021-now | worst fall avg / worst | worst year | win % | trades/half |', '|---|---|---|---|---|---|---|---|---|']
OUT += [f"| {r.v} | {rc.fmt(r.cagr)} | {rc.fmt(r.cmin)} | {rc.fmt(r.a)} | {rc.fmt(r.b)} | {rc.fmt(r.dd)} / {rc.fmt(r.ddw)} | {rc.fmt(r.wy)} | {rc.fmt(r.win, 0)} | {r.trades:.0f} |" for r in S.itertuples()]
flush()

# ───────────── ITEM 8d: 7.5% cap across MID 10 A + MID 10 B + GROWTH 10 (25 / 25 / 50) ─────────────
try:
    def combo(na, nb, ng):
        s = lambda x: x / x.iloc[0]
        return 0.25 * s(na) + 0.25 * s(nb) + 0.5 * s(ng)
    def max_w(ha, hb, hg, na, nb, ng):
        mx = []; over = 0; tot = 0
        sa, sb_, sg = na.iloc[0], nb.iloc[0], ng.iloc[0]
        for t in na.index[::5]:
            d = dates.get_loc(t)
            W = collections.Counter()
            for h, nv, s0, wt in ((ha, na, sa, .25), (hb, nb, sb_, .25), (hg, ng, sg, .5)):
                for j, v in h.get(d, {}).items(): W[j] += wt * v / s0
            tv = 0.25 * na[t] / sa + 0.25 * nb[t] / sb_ + 0.5 * ng[t] / sg
            m = max(W.values()) / tv if W else 0; mx.append(m); tot += 1; over += m > 0.075
        return np.mean(mx), np.max(mx), over / max(tot, 1)
    L8 = ['', '## Item 8d: combined real-money mix (MID 10 half A 25% + half B 25% + GROWTH 10 50%), 7.5% per-stock cap', '',
          '| version | %/yr | to 2020 | 2021-now | worst fall | avg biggest stock % | max stock % | weeks with a stock > 7.5% |', '|---|---|---|---|---|---|---|---|']
    for (a0, b0, g0) in [(0, 10, 0), (5, 15, 5)]:
        HA, HB, HG = HOLD[('MID 10 live', a0)], HOLD[('MID 10 live', b0)], HOLD[('GROWTH 10 live', g0)]
        na, nb, ng = OUTS['MID 10 live'][a0][0], OUTS['MID 10 live'][b0][0], OUTS['GROWTH 10 live'][g0][0]
        nav = combo(na, nb, ng); st_, _ = sb.stats(nav); mw = max_w(HA, HB, HG, na, nb, ng)
        L8.append(f"| no cap (start days {a0}/{b0}/{g0}) | {rc.fmt(st_['cagr'])} | {rc.fmt(rc.part_cagr(nav, sb.TRADE_FROM, '2021-01-01'))} | {rc.fmt(st_['cagr_2021_now'])} | {rc.fmt(st_['maxdd'])} | {rc.fmt(mw[0])} | {rc.fmt(mw[1])} | {rc.fmt(mw[2], 0)} |")
        for lab, fn in [('GROWTH 10 skips a stock both MID halves hold', lambda d: set(HA.get(d, {})) & set(HB.get(d, {}))),
                        ('GROWTH 10 skips any stock MID 10 holds (no overlap)', lambda d: set(HA.get(d, {})) | set(HB.get(d, {})))]:
            hg = {}
            sim = rc.make_sim(GROW, STDOWN, 20, BLOCKF=fn, HREC=hg)
            ng2 = sim(dates, Cx, Ox, Hx, Lx, None, RKS['g10'], e, SIG[g0], 10, ('trail', .20), False, True, cash_rate=0.06)[0]
            nav = combo(na, nb, ng2); st_, _ = sb.stats(nav); mw = max_w(HA, HB, hg, na, nb, ng2)
            L8.append(f"| {lab} ({a0}/{b0}/{g0}) | {rc.fmt(st_['cagr'])} | {rc.fmt(rc.part_cagr(nav, sb.TRADE_FROM, '2021-01-01'))} | {rc.fmt(st_['cagr_2021_now'])} | {rc.fmt(st_['maxdd'])} | {rc.fmt(mw[0])} | {rc.fmt(mw[1])} | {rc.fmt(mw[2], 0)} |")
    OUT += L8; flush(); sb.log('cap done', f'{time.time()-t0:.0f}s')
except Exception: traceback.print_exc()

# ───────────── ITEM 7: factor regression ─────────────
try:
    mends = [d for d in me if d < nD - 1]
    U = (np.nan_to_num(ADV) > 0) & (F['n'].to_numpy() >= 250) & (Cn >= 20)
    rk = pd.DataFrame(np.where(U, ADV, np.nan)).rank(axis=1, ascending=False).to_numpy()
    R12_1 = (F['C'].shift(21) / F['C'].shift(252) - 1).to_numpy()
    EPY = np.where(EP60 > 0, EP60 / Cn, np.nan)                    # earnings yield
    QS = np.full((nD, nS), np.nan)
    for d in mends:
        t = dates[d]
        for s in ANN:
            a = ann_at(s, t)
            if a is not None and not a['fin']:
                QS[d, ci[s]] = a['q'] if pd.notna(a['q']) else np.nan
    fr = []
    for i in range(len(mends) - 1):
        d, d2 = mends[i], mends[i + 1]
        r = Cfa[d2] / Cfa[d] - 1; u = (rk[d] <= 500) & np.isfinite(r)
        def ls_(x, hi=0.7, lo=0.3, m=u):
            m = m & np.isfinite(x)
            if m.sum() < 30: return np.nan
            q1, q2 = np.nanquantile(x[m], [lo, hi]); return np.nanmean(r[m & (x >= q2)]) - np.nanmean(r[m & (x <= q1)])
        smb = np.nanmean(r[u & (rk[d] > 250)]) - np.nanmean(r[u & (rk[d] <= 100)])
        rf = 1.06 ** ((dates[d2] - dates[d]).days / 365.25) - 1
        mkt = I['NIFTY500'].iloc[d2] / I['NIFTY500'].iloc[d] - 1 - rf
        fr.append({'date': dates[d2], 'rf': rf, 'MKT': mkt, 'SMB': smb, 'WML': ls_(R12_1[d]), 'HML': ls_(EPY[d]), 'QMJ': ls_(QS[d])})
    FR = pd.DataFrame(fr).set_index('date'); FR.to_csv(os.path.join(sb.RES, 'r17_factors_monthly.csv'))
    L7 = ['', '## Item 7: factor check (monthly, after-tax list returns minus 6% cash, on market, size, momentum, value = earnings yield, quality = ROCE)', '',
          f"Factor premia per year: " + ', '.join(f'{k} {rc.fmt(12 * FR[k].mean())}%' for k in ['MKT', 'SMB', 'WML', 'HML', 'QMJ']), '',
          '| list | alpha %/yr | alpha t | MKT | SMB | WML | HML | QMJ | R² | months |', '|---|---|---|---|---|---|---|---|---|---|']
    def reg(nav, name):
        m = nav.reindex(FR.index, method='ffill'); y = (m / m.shift(1) - 1 - FR['rf']).iloc[1:]
        X = FR[['MKT', 'SMB', 'WML', 'HML', 'QMJ']].iloc[1:]
        ok = y.notna() & X.notna().all(axis=1); y = y[ok].to_numpy(); X = X[ok].to_numpy(); Xc = np.c_[np.ones(len(y)), X]
        b, *_ = np.linalg.lstsq(Xc, y, rcond=None); res = y - Xc @ b; s2 = res @ res / (len(y) - Xc.shape[1])
        se = np.sqrt(np.diag(s2 * np.linalg.inv(Xc.T @ Xc))); r2 = 1 - res @ res / ((y - y.mean()) @ (y - y.mean()))
        return f"| {name} | {rc.fmt(12 * b[0])} | {b[0] / se[0]:.1f} | " + ' | '.join(f'{x:.2f}' for x in b[1:]) + f" | {r2:.2f} | {len(y)} |"
    for name in ['MID 10 live', 'GROWTH 10 live', 'QUALITY 30 (paper rules)']:
        if name in NAV: L7.append(reg(NAV[name], name))
    if 'MID 10 live' in NAV and 'GROWTH 10 live' in NAV:
        L7.append(reg(0.5 * NAV['MID 10 live'] / NAV['MID 10 live'].iloc[0] + 0.5 * NAV['GROWTH 10 live'] / NAV['GROWTH 10 live'].iloc[0], '50/50 real-money mix'))
    L7 += ['', 'Alpha t above ~2 = return not explained by these five factors. Value and quality factors use only stocks with Screener data (survivor-leaning).']
    OUT += L7; flush()
except Exception: traceback.print_exc()
OUT += ['', f'Run took {time.time()-t0:.0f}s.']; flush(); print('\n'.join(OUT))
