#!/usr/bin/env python3
"""Quality watchlist + momentum (PARESH, 29 Nov 2026): build a rules-based list of 'good companies' (market leaders, low debt,
steady profits, good cash conversion) and run the MID 10 style momentum ONLY on that list.

No hand-picking: membership on any day uses only annual results already published (fiscal year-end + 92 days), from Screener's
public company pages (consolidated, else standalone). Size / leadership = among the 500 most-traded NSE stocks that day
(historical market cap is not available). Promoter pledge is not available historically -> shown only for today's list.

Lists (each re-checked every day with the data known then):
  STRICT  profit > 0 in each of the last 3-5 years, profit fell in at most 1 of them, 3-yr avg ROCE (ROE for banks/NBFCs) >= 15%,
          debt/equity <= 0.5, 3-yr profit growth >= 8%/yr, 3-yr sales growth >= 5%/yr, operating cash flow >= 70% of profit (3 yrs)
  BROAD   profit > 0 each year, ROCE >= 12%, debt/equity <= 1.0, profit and sales growth > 0, cash flow >= 50% of profit
Both: top 500 by 20-day median traded value, >= Rs 3 Cr/day, price >= Rs 50, latest annual result not older than 18 months.

Portfolios (breadth rule daily: under 40% of the top-500 above their 200-DMA -> 50% in stocks; 4 rebalance days; cash 6%;
0.3% cost per side; after tax; delisted stocks included; signal at close, fill at next close):
  MID 10 (reference, the live rule)
  QUALITY list + Calm Trend momentum, top 10 / top 15 (keep 2x)
  QUALITY list + simple momentum (only 'above 200-DMA'), top 10
  QUALITY list held equal-weight (50 most traded members, re-set every September, no market rule, no stop)
Each with no stop and with the 20% trailing stop.

Usage: python backtest/quality_bt.py            (fetch missing Screener pages within FETCH_MINUTES, then run)
"""
import os, sys, json, time, itertools, urllib.parse
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
FETCH_MINUTES = float(os.environ.get('FETCH_MINUTES', 200)); GAP = float(os.environ.get('SCREENER_GAP', 3))
SDIR = os.path.join(sb.DATA, 'screener'); os.makedirs(SDIR, exist_ok=True)
NAMED = ['LT', 'ITC', 'AJAXENGG', 'HDFCBANK', 'TCS', 'INFY', 'ASIANPAINT', 'HINDUNILVR', 'NESTLEIND', 'PIDILITIND', 'TITAN', 'BAJFINANCE']

c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
adv = F['adv']; Cf = F['C']
liq_rank = adv.where((F['n'] >= 200) & (Cf >= 20)).rank(axis=1, ascending=False)

# ───────────── 1) which companies need fundamentals: ever top-600 and >= Rs 3 Cr/day on a month start since mid-2014 ─────────────
ms = pd.Series(range(len(dates)), index=dates).groupby([dates.year, dates.month]).nth(0)
ms = ms[ms.index >= pd.Timestamp('2014-06-01')]
cand = {}
for d in ms.values:
    r = liq_rank.iloc[d]; a = adv.iloc[d]
    for s in r[(r <= 600) & (a >= 3e7)].index: cand[s] = min(cand.get(s, 1e9), r[s])
for s in NAMED:
    if s in ci: cand.setdefault(s, 999)
cand = sorted(cand, key=lambda s: cand[s])
sb.log('candidates', len(cand))

def page_path(s): return os.path.join(SDIR, s + '.html')
def fetch(s):
    q = urllib.parse.quote(s, safe='')
    for url in [f'https://www.screener.in/company/{q}/consolidated/', f'https://www.screener.in/company/{q}/']:
        time.sleep(GAP)
        try: raw = core.http_get(url, tries=3, backoff=15)
        except RuntimeError: raw = None
        if raw and raw.count(b'<td') > 60: open(page_path(s), 'wb').write(raw); return True
    open(page_path(s) + '.none', 'w').write('none'); return False

todo = [s for s in cand if not os.path.exists(page_path(s)) and not os.path.exists(page_path(s) + '.none')]
sb.log('pages to fetch', len(todo)); ok = bad = 0; tf = time.time()
for i, s in enumerate(todo):
    if time.time() - tf > FETCH_MINUTES * 60: sb.log('fetch time budget used; continuing with what we have'); break
    if fetch(s): ok += 1
    else: bad += 1
    if i % 50 == 0: sb.log('fetched', i, 'ok', ok, 'missing', bad)
sb.log('fetch done ok', ok, 'missing', bad)

# ───────────── 2) yearly records per company ─────────────
from bs4 import BeautifulSoup
def yearly(html):
    s = BeautifulSoup(html, 'lxml')
    pl, bs, cf, ra = (core._table(s, k) for k in ['profit-loss', 'balance-sheet', 'cash-flow', 'ratios'])
    if pl is None or pl.empty: return None, False
    cols_ = list(pl.columns)
    bank = core._row(pl, cols_, 'Revenue').notna().any() and not core._row(pl, cols_, 'Sales').notna().any()
    import re
    m = re.search(r'title="Broad Sector">([^<]*)<', html)
    fin = bool(bank or (m and m.group(1).strip() == 'Financial Services'))
    d = pd.DataFrame({'sales': core._row(pl, cols_, 'Sales', 'Revenue'), 'np': core._row(pl, cols_, 'Net Profit'),
                      'eqcap': core._row(bs, cols_, 'Equity Capital'), 'reserves': core._row(bs, cols_, 'Reserves'),
                      'borrow': core._row(bs, cols_, 'Borrowings', 'Borrowing'), 'cfo': core._row(cf, cols_, 'Cash from Operating'),
                      'roce': core._row(ra, cols_, 'ROCE')})
    d['avail'] = [pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92) for k in cols_]
    d['fy'] = cols_
    d = d.dropna(subset=['np']).sort_values('avail').reset_index(drop=True)
    eq = d['eqcap'] + d['reserves']
    d['roe'] = 100 * d['np'] / ((eq + eq.shift(1).fillna(eq)) / 2)
    d['de'] = (d['borrow'].fillna(0) / eq).where(eq > 0, 9.9)
    return d, fin

def cagr(x, k):
    a, b = x.iloc[-1], x.iloc[-1 - k]
    return (a / b) ** (1 / k) - 1 if (a > 0 and b > 0) else np.nan

def judge(d, fin):
    """Rows of (avail, strict, broad, metrics) - one per fiscal year, using that year and the 4 before it."""
    out = []
    for i in range(len(d)):
        h = d.iloc[max(0, i - 4): i + 1]
        if len(h) < 3: continue
        k = min(3, len(h) - 1)
        roce3 = (h['roe'] if fin else h['roce'].fillna(h['roe'])).iloc[-3:].mean()
        npg, slg = cagr(h['np'], k), cagr(h['sales'], k)
        falls = int((h['np'].diff().iloc[1:] < 0).sum())
        prof = bool((h['np'] > 0).all())
        de = np.nan if fin else float(h['de'].iloc[-1])
        cf3 = h['cfo'].iloc[-3:]; np3 = h['np'].iloc[-3:]
        cfr = np.nan if (fin or cf3.isna().all() or np3.sum() <= 0) else cf3.sum() / np3.sum()
        f = lambda v, lo: (not pd.isna(v)) and v >= lo
        okde = lambda lim: fin or (not pd.isna(de) and de <= lim)
        okcf = lambda lim: fin or pd.isna(cfr) or cfr >= lim
        strict = prof and falls <= 1 and f(roce3, 15) and okde(0.5) and f(npg, 0.08) and f(slg, 0.05) and okcf(0.7)
        broad = prof and f(roce3, 12) and okde(1.0) and f(npg, 1e-9) and f(slg, 1e-9) and okcf(0.5)
        out.append({'avail': h['avail'].iloc[-1], 'fy': h['fy'].iloc[-1], 'strict': strict, 'broad': broad, 'roce3': roce3, 'de': de,
                    'np_cagr3': npg, 'sales_cagr3': slg, 'profit_falls': falls, 'all_profit': prof, 'cfo_np': cfr, 'fin': fin, 'years': len(h)})
    return out

REC = {}; nyears = []
for s in cand:
    p = page_path(s)
    if not os.path.exists(p): continue
    try:
        d, fin = yearly(open(p, encoding='utf-8', errors='replace').read())
        if d is None: continue
        nyears.append(len(d)); r = judge(d, fin)
        if r: REC[s] = r
    except Exception as e: sb.log('parse failed', s, e)
sb.log('companies with judged years', len(REC), 'median annual columns', int(np.median(nyears)) if nyears else 0,
       'earliest FY', min((r[0]['fy'] for r in REC.values()), key=lambda x: (int(x[-4:]), core.MON[x[:3]])) if REC else '-')

# membership panels (bool, dates x cols)
def member_panel(kind):
    M = np.zeros((len(dates), len(cols)), dtype=bool)
    for s, rs in REC.items():
        if s not in ci: continue
        j = ci[s]
        for a, b in zip(rs, rs[1:] + [None]):
            lo = int(np.searchsorted(dates.values, a['avail'].to_datetime64()))
            hi = int(np.searchsorted(dates.values, b['avail'].to_datetime64())) if b else len(dates)
            hi = min(hi, int(np.searchsorted(dates.values, (a['avail'] + pd.Timedelta(days=548)).to_datetime64())))   # stale after 18 months
            if a[kind]: M[lo:hi, j] = True
    liq = ((liq_rank <= 500) & (adv >= 3e7) & (Cf >= 50)).to_numpy()
    return M & liq

MEM = {k: member_panel(k) for k in ['strict', 'broad']}
cnt = {k: pd.Series(v.sum(axis=1), index=dates) for k, v in MEM.items()}
yr = pd.DataFrame({k: v.resample('YE').mean().round(0) for k, v in cnt.items()})
sb.log('average list size by year\n' + yr.to_string())
first = {k: next((dates[i] for i in range(len(dates)) if v.iloc[i] >= 30), None) for k, v in cnt.items()}
sb.log('first day with >= 30 members', first)

# ───────────── 3) rankings on signal days ─────────────
bear = rb.signals(rb.breadth(A, H, Lo, TV), I, None)
b = bear['br200_40'].reindex(dates).fillna(False); e = np.where(b.values, 0.5, 1.0)
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
mk = pd.Series(range(len(dates)), index=dates)
SIG = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch for k in sb.OFFSETS}
alld = sorted(set().union(*SIG.values()))
alld = [d for d in alld if dates[d] >= pd.Timestamp('2014-12-15')]
P_ALL = {'min_turnover_cr': 3}
def simple_scores(t):
    R = c['rule']; el = (F['C'].loc[t] >= R['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (F['adv'].loc[t] >= 3e7)
    v = F['vol'].loc[t][el]; s = (core.z(F['r6m'].loc[t][el] / v) + core.z(F['r12m'].loc[t][el] / v)) / 2
    return s.where(F['C'].loc[t][el] > F['dma200'].loc[t][el]).dropna().sort_values(ascending=False)
RK = {f'{k}_{m}': {} for k in MEM for m in ['calm', 'simple', 'ew']}
for n_, d in enumerate(alld):
    t = dates[d]; calm = core.momentum_scores(F, t, c, P_ALL); simp = simple_scores(t)
    for k, M in MEM.items():
        RK[f'{k}_calm'][d] = [ci[x] for x in calm.index if M[d, ci[x]]][:60]
        RK[f'{k}_simple'][d] = [ci[x] for x in simp.index if M[d, ci[x]]][:60]
        mem = np.nonzero(M[d])[0]; RK[f'{k}_ew'][d] = [int(j) for j in mem[np.argsort(liq_rank.iloc[d].to_numpy()[mem])]][:50]
    if n_ % 100 == 0: sb.log('ranked', t.date(), {k: len(v.get(d, [])) for k, v in RK.items()})
rp1 = os.path.join(sb.DATA, 'ranks_v1.json')
if os.path.exists(rp1): RK['mid10'] = {int(d): v for d, v in json.load(open(rp1))['mid'].items()}
else: RK['mid10'] = {d: [ci[x] for x in core.momentum_scores(F, dates[d], c, sb.UNIV['mid']).index[:60]] for d in alld}

# ───────────── 4) simulate ─────────────
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sept = set(int(v) for v in mk[mk.index.month == 9].groupby(dates[dates.month == 9].year).nth(0).values)
RUNS = [('MID 10 (live rule, all mid caps)', 'mid10', 10, True),
        ('STRICT quality list + Calm momentum, top 10', 'strict_calm', 10, True), ('STRICT list + Calm momentum, top 15', 'strict_calm', 15, True),
        ('STRICT list + simple momentum (above 200-DMA), top 10', 'strict_simple', 10, True),
        ('BROAD quality list + Calm momentum, top 10', 'broad_calm', 10, True), ('BROAD list + Calm momentum, top 15', 'broad_calm', 15, True),
        ('BROAD list + simple momentum, top 10', 'broad_simple', 10, True),
        ('STRICT list, hold all (50 most traded, equal weight, yearly)', 'strict_ew', 50, False),
        ('BROAD list, hold all (50 most traded, equal weight, yearly)', 'broad_ew', 50, False)]
def windows():
    out = {'full': pd.Timestamp('2015-01-01')}
    f = first['strict']
    if f is not None and f > pd.Timestamp('2015-03-01'): out['from_list_start'] = f + pd.offsets.MonthBegin(1)
    return out
rows = []; yearly_nav = {}
for wname, wstart in windows().items():
    sb.TRADE_FROM = wstart
    bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= wstart]; bst, _ = sb.stats(bench)
    rows.append({'window': wname, 'start': wstart.date(), 'portfolio': 'NIFTY 500 (price, no tax)', 'stop': '', 'offset': 'all', **bst})
    for (name, key, N, regime), stop in itertools.product(RUNS, [None, ('trail', .20)]):
        if not regime and stop is not None: continue
        for k in sb.OFFSETS:
            sig = SIG[k] if regime else set(d + k for d in sept)
            nav, tr, ns, tax = sb.simulate(dates, Cx, Ox, Hx, Lx, None, RK[key], e, sig, N, stop, False, regime, cash_rate=0.06)
            st, y = sb.stats(nav)
            rows.append({'window': wname, 'start': wstart.date(), 'portfolio': name, 'stop': 'none' if stop is None else 'trail 20%', 'offset': k, **st,
                         'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan, 'trades': len(tr), 'stops': ns})
            if k == 0 and wname == 'full': yearly_nav[f"{name} | {'none' if stop is None else 'trail 20%'}"] = y
        sb.log(wname, name, stop, f'{time.time()-t0:.0f}s')
R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'quality_runs.csv'), index=False)
pd.DataFrame(yearly_nav).to_csv(os.path.join(sb.RES, 'quality_yearly_offset0.csv'))
S = R[R['offset'] != 'all'].groupby(['window', 'portfolio', 'stop'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'),
        dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'), sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'),
        win=('win_rate', 'mean'), trades=('trades', 'mean')).reset_index()
S.to_csv(os.path.join(sb.RES, 'quality_summary.csv'), index=False)

# ───────────── 5) today's watchlist ─────────────
d = len(dates) - 1; t = dates[d]; calm = core.momentum_scores(F, t, c, P_ALL)
crank = {s: i + 1 for i, s in enumerate(calm.index)}
wl = []
for s in sorted(set(list(REC) + NAMED)):
    rs = REC.get(s); last = None
    if rs:
        past = [r for r in rs if r['avail'] <= t]; last = past[-1] if past else None
    j = ci.get(s)
    why = []
    if last is None: why.append('no 3+ years of annual results on Screener' if s in ci else 'not traded on NSE')
    else:
        if not last['all_profit']: why.append('a loss year')
        if last['profit_falls'] > 1: why.append(f"profit fell in {last['profit_falls']} years")
        if pd.isna(last['roce3']) or last['roce3'] < 15: why.append(f"ROCE {last['roce3']:.0f}%")
        if not last['fin'] and (pd.isna(last['de']) or last['de'] > 0.5): why.append(f"debt/equity {last['de']:.2f}")
        if pd.isna(last['np_cagr3']) or last['np_cagr3'] < 0.08: why.append('profit growth ' + ('n/a' if pd.isna(last['np_cagr3']) else f"{100*last['np_cagr3']:.0f}%/yr"))
        if pd.isna(last['sales_cagr3']) or last['sales_cagr3'] < 0.05: why.append('sales growth ' + ('n/a' if pd.isna(last['sales_cagr3']) else f"{100*last['sales_cagr3']:.0f}%/yr"))
        if not last['fin'] and not pd.isna(last['cfo_np']) and last['cfo_np'] < 0.7: why.append(f"cash flow {100*last['cfo_np']:.0f}% of profit")
    if j is not None:
        lr = liq_rank.iat[d, j]; a = adv.iat[d, j]
        if not (lr <= 500): why.append(f"size rank {int(lr) if lr == lr else '-'} (needs top 500)")
        if not (a >= 3e7): why.append(f"Rs {a/1e7:.1f} Cr/day (needs 3)")
    if s not in NAMED and not (j is not None and (MEM['strict'][d, j] or MEM['broad'][d, j])): continue
    wl.append({'symbol': s, 'list': 'STRICT' if j is not None and MEM['strict'][d, j] else ('BROAD' if j is not None and MEM['broad'][d, j] else 'not in list'),
               'fy': last['fy'] if last else '', 'roce3': last['roce3'] if last else np.nan, 'de': last['de'] if last else np.nan,
               'np_cagr3': last['np_cagr3'] if last else np.nan, 'sales_cagr3': last['sales_cagr3'] if last else np.nan,
               'cfo_np': last['cfo_np'] if last else np.nan, 'fin': last['fin'] if last else '',
               'calm_rank_in_list': '', 'calm_rank_all': crank.get(s, ''), 'above_200dma': bool(j is not None and F['C'].iat[d, j] > F['dma200'].iat[d, j]),
               'size_rank': liq_rank.iat[d, j] if j is not None else np.nan, 'cr_per_day': adv.iat[d, j] / 1e7 if j is not None else np.nan,
               'close': F['C'].iat[d, j] if j is not None else np.nan, 'fails': '; '.join(why) if not (j is not None and MEM['strict'][d, j]) else ''})
W = pd.DataFrame(wl)
for k in ['strict', 'broad']:
    order = [cols[j] for j in RK[f'{k}_calm'].get(d, [])] or [x for x in calm.index if MEM[k][d, ci[x]]]
    for i, s in enumerate(order): W.loc[(W['symbol'] == s) & (W['calm_rank_in_list'] == ''), 'calm_rank_in_list'] = f"{k[0].upper()}{i+1}"
W.to_csv(os.path.join(sb.RES, 'quality_watchlist_today.csv'), index=False)

# ───────────── 6) summary ─────────────
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Quality watchlist + momentum backtest ({dates[0].date()} to {t.date()}; after tax, delisted included, average of 4 rebalance days, breadth rule daily, cash 6%)', '',
     f'Screener pages: {len(REC)} companies with 3+ years judged (of {len(cand)} candidates). Members today: STRICT {int(MEM["strict"][d].sum())}, BROAD {int(MEM["broad"][d].sum())}.',
     'Average members per year:', '', '| Year | STRICT | BROAD |', '|---|---|---|']
L += [f'| {i.year} | {int(r["strict"])} | {int(r["broad"])} |' for i, r in yr.iterrows()]
for wname in S['window'].unique():
    s_ = S[S['window'] == wname]; b_ = R[(R['window'] == wname) & (R['offset'] == 'all')].iloc[0]
    L += ['', f'## Window: {wname} (trading from {b_["start"]}). NIFTY 500: {p(b_["cagr"])}%/yr, max fall {p(b_["maxdd"])}%', '',
          '| Portfolio | Stop | CAGR % | Range % | Max fall % avg / worst | Worst year % | Sharpe | 2015-20 % | 2021-now % | Win rate % | Trades |', '|---|---|---|---|---|---|---|---|---|---|---|']
    L += [f"| {r['portfolio']} | {r['stop']} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {r['sh']:.2f} | {p(r['a'])} | {p(r['b'])} | {p(r['win'])} | {r['trades']:.0f} |"
          for _, r in s_.iterrows()]
L += ['', '## Named stocks today', '', '| Stock | List | Why not STRICT |', '|---|---|---|']
L += [f"| {r['symbol']} | {r['list']} | {r['fails']} |" for _, r in W[W['symbol'].isin(NAMED)].iterrows()]
open(os.path.join(sb.RES, 'quality_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
