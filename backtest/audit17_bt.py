"""17 Dec 2026, ideas from the app audit (PARESH: backtest them rather than add them). Research only.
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

# event study: flags
Cfa = A.ffill().to_numpy(); F6 = np.full((nD, nS), np.nan); F6[:-126] = Cfa[126:] / Cfa[:-126] - 1
LIQ5 = np.nan_to_num(ADV) >= 5e7; REF = LIQ5 & HASANN[None, :]
mid = int(np.searchsorted(dates.values, np.datetime64('2021-01-01')))
OUT += ['# App-audit ideas backtest (17 Dec 2026)', '', f'{sb.TRADE_FROM.date()} to {dates[-1].date()}, after tax, live machinery, avg of 2 start-day pairs unless said. Screener data: charts {len(GS)}, annual {len(ANN)}, industry {len(IND)}.', '',
        '## 5) Forensic flags: forward 6M vs all liquid stocks with annual data (monthly, before costs)', '', '| group | part | obs | 6M vs all % | beat % |', '|---|---|---|---|---|']
for name, M in [('Clean (0 flags)', REF & (FLAGS == 0)), ('1+ flags', REF & (FLAGS >= 1)), ('2+ flags', REF & (FLAGS >= 2)),
                ('Cash < 50% of operating profit', REF & FL['f_cash']), ('Debtor days rising', REF & FL['f_debt']), ('Other income > 30% of PBT', REF & FL['f_oi']), ('Odd tax rate', REF & FL['f_tax'])]:
    for part, rng in [('all', me), ('2017-20', [d for d in me if d < mid]), ('2021-now', [d for d in me if d >= mid])]:
        ex, wn, n = [], 0, 0
        for d in rng:
            base = np.nanmean(np.where(REF[d], F6[d], np.nan)) if REF[d].any() else np.nan
            v = F6[d][M[d] & np.isfinite(F6[d])]
            if len(v) and np.isfinite(base): ex.append(np.mean(v) - base); wn += int((v > base).sum()); n += len(v)
        OUT.append(f"| {name} | {part} | {n} | {rc.fmt(np.mean(ex) if ex else np.nan)} | {rc.fmt(wn / n if n else np.nan, 0)} |")
flush()

# rankings
RKS = collections.defaultdict(dict); need = sorted(set().union(*sigs(e_live).values(), *[set(me)]))
need = [d for d in need if dates[d] >= sb.TRADE_FROM - pd.Timedelta(days=20)]
top = lambda idx, n=60: [ci[s] for s in list(idx)[:n]]
for n_, d in enumerate(need):
    t = dates[d]
    lm = core.momentum_scores(F, t, c, PM); ls = core.momentum_scores(F, t, c, PS); lq = core.momentum_scores(F, t, c, PQ)
    RKS['mid10'][d] = top(lm.index)
    t50 = list(ls.index[:50]); gw = {s: (yoy(s, 'eps', t) >= 0.5) and (yoy(s, 'sales', t) >= 0.3) for s in t50}
    RKS['g10'][d] = top([s for s in t50 if gw[s]] + [s for s in t50 if not gw[s]])
    for key, within in (('q30', False), ('q30_ind', True)):
        rows = {s: a for s in lq.index if (a := ann_at(s, t)) is not None}
        Q = pd.DataFrame(rows).T.reindex(lq.index) if rows else pd.DataFrame(index=lq.index, columns=['q', 'de', 'np_cagr3', 'sales_cagr3', 'fin'])
        fin = Q['fin'].fillna(False).astype(bool); num = lambda k: pd.to_numeric(Q[k], errors='coerce')
        parts = pd.concat([num('q'), (-num('de')).where(~fin), num('np_cagr3'), num('sales_cagr3')], axis=1)
        if within:   # percentiles inside each industry, computed among all liquid stocks with data in that industry (>= 5), else market-wide
            grp = pd.Series({s: IND.get(s) for s in lq.index})
            pr = parts.rank(pct=True)
            for gname, idx in grp.dropna().groupby(grp.dropna()).groups.items():
                if len(idx) >= 5: pr.loc[idx] = parts.loc[idx].rank(pct=True)
            q = pr.mean(axis=1).fillna(0.5)
        else: q = parts.rank(pct=True).mean(axis=1).fillna(0.5)
        sc = 0.6 * lq.rank(pct=True) + 0.4 * q.rank(pct=True)
        RKS[key][d] = [ci[s] for s in sc.sort_values(ascending=False).index[:120]]
    # sleeves
    U = (np.nan_to_num(ADV[d]) >= 5e7) & (F['n'].to_numpy()[d] >= 250) & (Cn[d] >= 20)
    rk = pd.Series(np.where(U, ADV[d], np.nan)).rank(ascending=False).to_numpy()
    lv = np.nonzero((rk <= 300) & np.isfinite(VOL[d]) & (Cn[d] > D200[d]))[0]
    RKS['lowvol'][d] = list(lv[np.argsort(VOL[d][lv])][:60])
    qv = []
    for s in ls.index:      # mid+small uptrend list
        a = ann_at(s, t); j = ci[s]
        if a is None or not np.isfinite(EY[d, j]) or pd.isna(a['q']): continue
        qv.append((s, float(a['q']), EY[d, j]))
    if qv:
        X = pd.DataFrame(qv, columns=['s', 'q', 'ey']).set_index('s'); sc = X['q'].rank(pct=True) + X['ey'].rank(pct=True)
        RKS['qv'][d] = top(sc.sort_values(ascending=False).index)
    else: RKS['qv'][d] = []
    if n_ % 100 == 0: sb.log('ranked', t.date(), f'{time.time()-t0:.0f}s')

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
rows = []; NAV = {}; SINGLE = {}
def run(name, key, n, e=e_live, gr=None, BLOCKF=None, keep=None):
    gr = np.where(e < 1, gret, cash) if gr is None else gr
    sim = rc.make_sim(gr, STDOWN, keep or 2 * n, BLOCKF=BLOCKF); sg = sigs(e)
    out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RKS[key], e, sg[k], n, ('trail', .20), False, True, cash_rate=0.06) for k in sb.OFFSETS}
    for a_, b_ in [(0, 10), (5, 15)]:
        nav = 0.5 * out[a_][0] + 0.5 * out[b_][0]; st_, _ = sb.stats(nav)
        rows.append({'v': name, **st_, 'a': rc.part_cagr(nav, sb.TRADE_FROM, '2021-01-01')})
        if a_ == 0: NAV[name] = nav
    SINGLE[name] = [out[k][0] for k in sb.OFFSETS]
    sb.log(name, f'{time.time()-t0:.0f}s')
ramp = lambda lo, hi, step: np.clip(np.floor(np.clip((br.to_numpy() - lo) / (hi - lo), 0, 1) / step + 1e-9) * step, 0, 1)
e_r25 = np.nan_to_num(ramp(20, 45, 0.25), nan=1.0); e_r20 = np.nan_to_num(ramp(20, 45, 0.2), nan=1.0)
bf = lambda k: (lambda d: set(np.nonzero(FLAGS[d] >= k)[0]))
for args in [('MID 10 live', 'mid10', 10), ('GROWTH 10 (as tested so far = two halves day 1 + 11)', 'g10', 10), ('QUALITY 30 (paper rules)', 'q30', 30),
             ('MID 10, smooth breadth ramp (25% steps)', 'mid10', 10, e_r25), ('MID 10, smooth breadth ramp (20% steps)', 'mid10', 10, e_r20),
             ('GROWTH 10, smooth breadth ramp (25% steps)', 'g10', 10, e_r25), ('GROWTH 10, smooth breadth ramp (20% steps)', 'g10', 10, e_r20),
             ('QUALITY 30, sector-aware quality', 'q30_ind', 30), ('QUALITY 10 rules, market-wide quality', 'q30', 10), ('QUALITY 10 rules, sector-aware quality', 'q30_ind', 10),
             ('Sleeve: LOW-VOL 20', 'lowvol', 20), ('Sleeve: QUALITY-VALUE 20', 'qv', 20)]:
    try: run(*args)
    except Exception: traceback.print_exc()
for lab, key, n in [('MID 10', 'mid10', 10), ('GROWTH 10', 'g10', 10), ('QUALITY 30', 'q30', 30)]:
    for k_ in (1, 2):
        try: run(f'{lab}, skip buys with {k_}+ forensic flags', key, n, BLOCKF=bf(k_))
        except Exception: traceback.print_exc()
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'audit17_runs.csv'), index=False)
S = R.groupby('v', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'), a=('a', 'mean'), b=('cagr_2021_now', 'mean')).reset_index()
OUT += ['', '## Portfolios', '', '| variant | %/yr | worst start | to 2020 | 2021-now | worst fall avg / worst | worst year |', '|---|---|---|---|---|---|---|']
OUT += [f"| {r.v} | {rc.fmt(r.cagr)} | {rc.fmt(r.cmin)} | {rc.fmt(r.a)} | {rc.fmt(r.b)} | {rc.fmt(r.dd)} / {rc.fmt(r.ddw)} | {rc.fmt(r.wy)} |" for r in S.itertuples()]
flush()

# 1) GROWTH 10 single portfolio vs two halves
try:
    OUT += ['', '## 1) GROWTH 10: one portfolio (each start day alone) vs two staggered halves', '', '| version | %/yr avg | worst start | worst fall avg / worst | worst year avg |', '|---|---|---|---|---|']
    for name in ('GROWTH 10 (as tested so far = two halves day 1 + 11)', 'MID 10 live'):
        sg = [sb.stats(x)[0] for x in SINGLE[name]]
        OUT.append(f"| {name.split(' (')[0]} one portfolio | {rc.fmt(np.mean([x['cagr'] for x in sg]))} | {rc.fmt(min(x['cagr'] for x in sg))} | {rc.fmt(np.mean([x['maxdd'] for x in sg]))} / {rc.fmt(min(x['maxdd'] for x in sg))} | {rc.fmt(np.mean([x['worst_year'] for x in sg]))} |")
        r = S[S.v == name].iloc[0]
        OUT.append(f"| {name.split(' (')[0]} two halves | {rc.fmt(r.cagr)} | {rc.fmt(r.cmin)} | {rc.fmt(r.dd)} / {rc.fmt(r.ddw)} | {rc.fmt(r.wy)} |")
    flush()
except Exception: traceback.print_exc()

# 3) thirds vs 50/50, correlations
try:
    nz = lambda x: x / x.iloc[0]
    m, g = nz(NAV['MID 10 live']), nz(NAV['GROWTH 10 (as tested so far = two halves day 1 + 11)'])
    mixes = [('LIVE 50/50 MID 10 / GROWTH 10', 0.5 * m + 0.5 * g)]
    for lab in ('Sleeve: LOW-VOL 20', 'Sleeve: QUALITY-VALUE 20', 'QUALITY 30 (paper rules)'):
        mixes.append((f'Thirds with {lab.replace("Sleeve: ", "")}', (m + g + nz(NAV[lab])) / 3))
    OUT += ['', '## 3) Third sleeve (buy-and-hold thirds, no re-balancing between sleeves)', '', '| mix | %/yr | to 2020 | 2021-now | worst fall | worst year |', '|---|---|---|---|---|---|']
    for lab, nav in mixes:
        st_, _ = sb.stats(nav); OUT.append(f"| {lab} | {rc.fmt(st_['cagr'])} | {rc.fmt(rc.part_cagr(nav, sb.TRADE_FROM, '2021-01-01'))} | {rc.fmt(st_['cagr_2021_now'])} | {rc.fmt(st_['maxdd'])} | {rc.fmt(st_['worst_year'])} |")
    Mr = pd.DataFrame({k: v.resample('ME').last().pct_change() for k, v in [('MID 10', m), ('GROWTH 10', g), ('LOW-VOL 20', NAV['Sleeve: LOW-VOL 20']), ('QUALITY-VALUE 20', NAV['Sleeve: QUALITY-VALUE 20']), ('QUALITY 30', NAV['QUALITY 30 (paper rules)'])]}).dropna()
    OUT += ['', 'Monthly return correlations:', '', Mr.corr().round(2).to_string()]
    flush()
except Exception: traceback.print_exc()
OUT += ['', f'Run took {time.time()-t0:.0f}s.']; flush(); print('\n'.join(OUT))
