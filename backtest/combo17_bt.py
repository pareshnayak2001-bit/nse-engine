"""17 Dec 2026 COMBINED CHECK (PARESH chose): crash rule + negative-cash-flow skip together on the live mix. Built on audit17 setup.
Old docstring follows: ideas from the app audit (PARESH: backtest them rather than add them). Research only.
Same harness as r17_fund.py (2017+, live machinery, after tax, delisted stocks included; Screener data cached by r17_fetch.py).

1) GROWTH 10 as two staggered halves (day 1 + day 11, like MID 10 A/B) vs one portfolio (each start day on its own).
2) Smooth breadth ramp instead of the 40% / 25% steps: stock share = (breadth - 20) / 25 (20% -> 0, 45% -> 100%), rounded to 25% steps
   (and a 20%-step version), outside money in gold.
3) A third, low-correlation sleeve: LOW-VOL 20 (lowest 1-year volatility among the 300 most traded, above the 200-day average) and
   QUALITY-VALUE 20 (mid+small, Rs 5 Cr/day, best mix of quality percentile and earnings-yield percentile, above the 200-day average).
   Thirds (MID 10 / GROWTH 10 / sleeve) vs the live 50/50; monthly return correlations.
4) Sector-aware quality: QUALITY 30's quality percentiles taken within each Screener industry (>= 5 of the ranked stocks that day) instead of across
   the whole market.
5) Forensic accounting flags from the annual tables (used from year-end + 92 days): cash from operations < 50% of operating profit over
   3 years; debtor days up > 25% in 2 years and above 60; other income > 30% of profit before tax; tax rate < 10% or swinging > 15 points.
   Skip buys with 1+ / 2+ flags on MID 10, GROWTH 10, QUALITY 30, plus a 6-month event study (flagged vs clean).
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
B = rb.breadth(A, H, Lo, TV); br = B['br200'].reindex(dates)
weak = (br < 40).fillna(False).to_numpy(); vweak = (br < 25).fillna(False).to_numpy()
e_live = np.where(vweak, 0., np.where(weak, .5, 1.))
G = rc.gold_series(dates, os.path.join(sb.DATA, 'gold.csv'))
gret = (G / G.shift(1)).fillna(1.0).to_numpy()
days = np.r_[0, np.diff(dates.values).astype('timedelta64[D]').astype(float)]
cash = 1.06 ** (days / 365.25)
mk = pd.Series(range(nD), index=dates)
def sigs(e):
    chg = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
    return {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | chg for k in sb.OFFSETS}
me = sorted(set(int(v) for v in mk.groupby([dates.year, dates.month]).max().values if dates[v] >= sb.TRADE_FROM - pd.Timedelta(days=40)))
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}
PQ = {'min_turnover_cr': 10, 'size_rank': [101, 500], 'size_rank_floor_cr': 1}
Cn = F['C'].to_numpy(); ADV = F['adv'].to_numpy(); VOL = F['vol'].to_numpy(); D200 = F['dma200'].to_numpy()
OUT = []
def flush(): open(os.path.join(sb.RES, 'audit17_summary.md'), 'w').write('\n'.join(OUT) + '\n')

# Screener data
SD = os.path.join(sb.DATA, 'screener'); GD = os.path.join(sb.DATA, 'screener_g'); GS = {}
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
assert len(GS) >= 300, f'Screener chart data missing ({len(GS)})'
dv = dates.values.astype('datetime64[D]')
LAG7 = np.timedelta64(7, 'D')
def yoy(s, k, t):
    g = GS.get(s, {}).get(k)
    if g is None: return np.nan
    dts, v = g; i = np.searchsorted(dts, np.datetime64(t, 'D') - LAG7, side='right') - 1
    if i < 0 or (np.datetime64(t, 'D') - dts[i]) > np.timedelta64(200, 'D'): return np.nan
    j = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
    if j < 0 or (dts[i] - dts[j]) > np.timedelta64(420, 'D') or v[j] <= 0: return np.nan
    return v[i] / v[j] - 1
EP = np.full((nD, nS), np.nan)
for s, g in GS.items():
    if 'eps' not in g: continue
    dts, v = g['eps']; j = ci[s]; k = np.searchsorted(dts + np.timedelta64(60, 'D'), dv, side='right') - 1
    ok = k >= 0; kk = np.where(ok, k, 0); age = dv - (dts[kk] + np.timedelta64(60, 'D'))
    EP[:, j] = np.where(ok & (age <= np.timedelta64(200, 'D')), v[kk], np.nan)
EY = np.where(EP > 0, EP / Cn, np.nan)

from bs4 import BeautifulSoup
ANN = {}; IND = {}
def ann_table(html):
    s = BeautifulSoup(html, 'lxml')
    pl, bs, ra, cf = (core._table(s, k) for k in ['profit-loss', 'balance-sheet', 'ratios', 'cash-flow'])
    if pl is None or pl.empty: return None, None
    cl = list(pl.columns); R = lambda df, *n: core._row(df, cl, *n)
    bank = R(pl, 'Revenue').notna().any() and not R(pl, 'Sales').notna().any()
    m = re.search(r'title="Broad Sector">([^<]*)<', html)
    d = pd.DataFrame({'sales': R(pl, 'Sales', 'Revenue'), 'np': R(pl, 'Net Profit'), 'op': R(pl, 'Operating Profit', 'Financing Profit'), 'oi': R(pl, 'Other Income'),
                      'pbt': R(pl, 'Profit before tax'), 'tax': R(pl, 'Tax'), 'eqcap': R(bs, 'Equity Capital'), 'reserves': R(bs, 'Reserves'),
                      'borrow': R(bs, 'Borrowings', 'Borrowing'), 'roce': R(ra, 'ROCE'), 'debtor': R(ra, 'Debtor Days'), 'cfo': R(cf, 'Cash from Operating')})
    d['avail'] = [pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92) for k in cl]
    d = d.dropna(subset=['np']).sort_values('avail').reset_index(drop=True)
    eq = d['eqcap'] + d['reserves']; prev = lambda x, k=1: x.shift(k)
    d['roe'] = 100 * d['np'] / ((eq + prev(eq).fillna(eq)) / 2); d['de'] = d['borrow'] / eq
    g3 = lambda x: np.where((x > 0) & (prev(x, 3) > 0), (x / prev(x, 3)) ** (1 / 3) - 1, np.nan)
    d['np_cagr3'] = g3(d['np']); d['sales_cagr3'] = g3(d['sales'])
    d['q'] = d['roce'].where(d['roce'].notna(), d['roe'])
    fin = bool(bank or (m and m.group(1).strip() == 'Financial Services')); d['fin'] = fin
    cfo3, op3 = d['cfo'].rolling(3).sum(), d['op'].rolling(3).sum()
    d['f_cash'] = (~pd.Series(fin, index=d.index)) & (op3 > 0) & (cfo3 < 0.5 * op3)
    d['f_debt'] = (~pd.Series(fin, index=d.index)) & (d['debtor'] > 60) & (d['debtor'] > 1.25 * prev(d['debtor'], 2))
    d['f_oi'] = (d['pbt'] > 0) & (d['oi'] > 0.3 * d['pbt'])
    d['f_tax'] = (d['pbt'] > 0) & ((d['tax'] < 10) | ((d['tax'] - prev(d['tax'])).abs() > 15))
    d['flags'] = d[['f_cash', 'f_debt', 'f_oi', 'f_tax']].fillna(False).astype(int).sum(axis=1)
    ind = None
    for key in ('Industry', 'Broad Industry', 'Sector'):
        mm = re.search(r'title="' + key + r'"[^>]*>\s*([^<]+?)\s*<', html)
        if mm: ind = mm.group(1).strip(); break
    return d[['avail', 'q', 'de', 'np_cagr3', 'sales_cagr3', 'fin', 'flags', 'f_cash', 'f_debt', 'f_oi', 'f_tax']], ind
for f in (os.listdir(SD) if os.path.isdir(SD) else []):
    if not f.endswith('.html') or f[:-5] not in ci: continue
    try:
        d, ind = ann_table(open(os.path.join(SD, f), encoding='utf-8', errors='replace').read())
        if d is not None and len(d): ANN[f[:-5]] = d
        if ind: IND[f[:-5]] = ind
    except Exception: pass
sb.log('annual', len(ANN), 'industry', len(IND), f'{time.time()-t0:.0f}s')
def ann_at(s, t):
    d = ANN.get(s)
    if d is None: return None
    d = d[d['avail'] <= t]; return None if d.empty else d.iloc[-1]
FLAGS = np.zeros((nD, nS), np.int8); FL = {k: np.zeros((nD, nS), bool) for k in ('f_cash', 'f_debt', 'f_oi', 'f_tax')}
for s, d in ANN.items():
    j = ci[s]; k = np.searchsorted(d['avail'].values.astype('datetime64[D]'), dv, side='right') - 1; ok = k >= 0; kk = np.maximum(k, 0)
    FLAGS[:, j] = np.where(ok, d['flags'].to_numpy()[kk], 0)
    for key in FL: FL[key][:, j] = np.where(ok, d[key].fillna(False).astype(bool).to_numpy()[kk], False)
HASANN = np.zeros(nS, bool); HASANN[[ci[s] for s in ANN]] = True


# negative operating cash flow (latest annual, used from year-end + 92 days)
CFNEG = np.zeros((nD, nS), bool)
for s_, path in [(f[:-5], os.path.join(SD, f)) for f in os.listdir(SD) if f.endswith('.html') and f[:-5] in ci]:
    try:
        soup = BeautifulSoup(open(path, encoding='utf-8', errors='replace').read(), 'lxml'); cf = core._table(soup, 'cash-flow')
        if cf is None: continue
        cl = list(cf.columns); v = core._row(cf, cl, 'Cash from Operating')
        av = np.array([np.datetime64((pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92)).date()) for k in cl])
        ok = v.notna().to_numpy(); av, vv = av[ok], v.to_numpy()[ok]; o = np.argsort(av); av, vv = av[o], vv[o]
        k = np.searchsorted(av, dv, side='right') - 1; CFNEG[:, ci[s_]] = np.where(k >= 0, vv[np.maximum(k, 0)] < 0, False)
    except Exception: pass
sb.log('cfneg stocks ever', int(CFNEG.any(axis=0).sum()))
# crash rule: NIFTY 50 5-day fall >= 7% -> all out (gold) for 20 trading days
nif = I['NIFTY50'].ffill().to_numpy(); f5 = np.r_[np.full(5, np.nan), nif[5:] / nif[:-5] - 1]
crash = np.zeros(nD, bool); last = -999
for d in range(nD):
    if np.isfinite(f5[d]) and f5[d] <= -0.07: last = d
    crash[d] = d - last <= 20
e_cr = np.minimum(e_live, np.where(crash, 0., 1.))
sb.log('crash days since FROM', int(crash[dates >= sb.TRADE_FROM].sum()))
def yoy_l(lag):
    L_ = np.timedelta64(lag, 'D')
    def f(s, k, t):
        g = GS.get(s, {}).get(k)
        if g is None: return np.nan
        dts, v = g; i = np.searchsorted(dts, np.datetime64(t, 'D') - L_, side='right') - 1
        if i < 0 or (np.datetime64(t, 'D') - L_ - dts[i]) > np.timedelta64(200, 'D'): return np.nan
        j = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
        if j < 0 or (dts[i] - dts[j]) > np.timedelta64(420, 'D') or v[j] <= 0: return np.nan
        return v[i] / v[j] - 1
    return f
RKS = collections.defaultdict(dict)
need = sorted(set().union(*sigs(e_live).values(), *sigs(e_cr).values()))
need = [d for d in need if dates[d] >= sb.TRADE_FROM - pd.Timedelta(days=20)]
for n_, d in enumerate(need):
    t = dates[d]
    RKS['mid10'][d] = [ci[s] for s in core.momentum_scores(F, t, c, PM).index[:60]]
    t50 = list(core.momentum_scores(F, t, c, PS).index[:50])
    for key, lag in (('g10', 7), ('g10_60', 60)):
        yo = yoy_l(lag); gw = {s: (yo(s, 'eps', t) >= 0.5) and (yo(s, 'sales', t) >= 0.3) for s in t50}
        RKS[key][d] = [ci[s] for s in [s for s in t50 if gw[s]] + [s for s in t50 if not gw[s]]]
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
def sims(key, e, cf):
    gr = np.where(e < 1, gret, cash); sg = sigs(e)
    sim = rc.make_sim(gr, STDOWN, 20, BLOCKF=(lambda d: set(np.nonzero(CFNEG[d])[0])) if cf else None)
    return {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, sg[k], 10, ('trail', .20), False, True, cash_rate=0.06)[0] for k in sb.OFFSETS}
OUT = ['# Combined check: crash rule + negative-cash-flow skip on the live 50/50 mix (17 Dec 2026)', '',
       f'{sb.TRADE_FROM.date()} to {dates[-1].date()}, after tax, live machinery. Mix = MID 10 half A 25% + half B 25% + GROWTH 10 50% (no re-balancing between books); '
       'avg over start-day sets 0/10/0 and 5/15/5. Crash rule: NIFTY 50 5-day fall >= 7% -> both books all in gold for 20 trading days. '
       'Cash-flow rule: GROWTH 10 does not BUY a stock whose latest annual operating cash flow is negative.', '',
       '| version | GROWTH 10 earnings lag | mix %/yr | to 2020 | 2021-now | worst fall | worst year | 2020 | 2022 | MID 10 %/yr | GROWTH 10 %/yr |', '|---|---|---|---|---|---|---|---|---|---|---|']
nz = lambda x: x / x.iloc[0]
for lag_key, lag_lab in (('g10', '7 days'), ('g10_60', '60 days')):
    M0 = sims('mid10', e_live, False); MC = sims('mid10', e_cr, False)
    for lab, M, e, cf in (('LIVE (neither rule)', M0, e_live, False), ('+ cash-flow skip only', M0, e_live, True),
                          ('+ crash rule only', MC, e_cr, False), ('+ BOTH rules', MC, e_cr, True)):
        Gx = sims(lag_key, e, cf); R = []
        for a, b, g in ((0, 10, 0), (5, 15, 5)):
            nav = 0.25 * nz(M[a]) + 0.25 * nz(M[b]) + 0.5 * nz(Gx[g]); st_, _ = sb.stats(nav)
            mm = sb.stats(0.5 * M[a] + 0.5 * M[b])[0]['cagr']; gg = sb.stats(0.5 * Gx[a] + 0.5 * Gx[b])[0]['cagr']
            R.append([st_['cagr'], rc.part_cagr(nav, sb.TRADE_FROM, '2021-01-01'), st_['cagr_2021_now'], st_['maxdd'], st_['worst_year'], rc.year_ret(nav, 2020), rc.year_ret(nav, 2022), mm, gg])
        r = np.nanmean(np.array(R, float), axis=0)
        OUT.append(f"| {lab} | {lag_lab} | " + ' | '.join(rc.fmt(x) for x in r) + ' |')
        sb.log(lab, lag_lab, f'{time.time()-t0:.0f}s')
        open(os.path.join(sb.RES, 'combo17_summary.md'), 'w').write('\n'.join(OUT) + '\n')
OUT += ['', f'Crash-rule days since {sb.TRADE_FROM.date()}: {int(crash[dates >= sb.TRADE_FROM].sum())}. Run took {time.time()-t0:.0f}s.']
open(os.path.join(sb.RES, 'combo17_summary.md'), 'w').write('\n'.join(OUT) + '\n'); print('\n'.join(OUT))
