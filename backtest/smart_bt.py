#!/usr/bin/env python3
"""Smart-money filter test on today's live MID 10 (mid caps 101-250, top 10, monthly rebalance + re-rank when the market rule changes,
two-step gold rule, promoter filter 'either' on new buys, weekly SuperTrend(10,3) exit, after tax, delisted included, avg of 4 rebalance days, from 2015).

Point-in-time data: every quarterly NSE shareholding filing of the candidate stocks (top 25 on each signal day), usable from its broadcast
date. Each filing's XBRL names every public holder above 1%: tracked investors = config.yaml smart_money.investors (Indian) + .foreign.
Move of an investor in a stock = latest filed quarter vs the one before: NEW (0 -> >0), EXIT (>0 -> 0, i.e. sold or fell below 1%),
CUT / ADD (change >= 0.3 pts). MF % = mutual-fund category total.

Variants:
  base            live MID 10 as it is
  skip_exit_cut   skip a NEW buy when any tracked investor EXITED or CUT last quarter (next-ranked comes in)
  skip_exit       ... only EXIT
  skip_foreign    ... EXIT / CUT by a foreign investor only
  skip_indian     ... EXIT / CUT by an Indian investor only
  drop_exit_cut   skip_exit_cut and also SELL a holding at the rebalance when it gets flagged
  prefer_new      top-20 stocks with a tracked NEW / ADD move are moved to the front of the ranking
  skip_mf_down    skip a NEW buy when mutual funds cut their total holding >= 1 pt last quarter
  prefer_mf_up    top-20 stocks where mutual funds added >= 1 pt are moved to the front

  python backtest/smart_bt.py --fetch     download + parse filings (resumable; SM_BT_BUDGET_MIN, default 200)
  python backtest/smart_bt.py             simulate (needs the fetch done)"""
import os, sys, json, glob, re, inspect, itertools, time, argparse
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb, regime_bt as rb, core, smart_money as sm
ap = argparse.ArgumentParser(); ap.add_argument('--fetch', action='store_true'); args = ap.parse_args()
t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load(); sb.log('panel', A.shape)
dates = A.index; cols = list(A.columns); nD, nS = A.shape; ci = {s: i for i, s in enumerate(cols)}
start = int(np.searchsorted(dates.values, sb.TRADE_FROM.to_datetime64()))
mk = pd.Series(range(nD), index=dates)
rp = os.path.join(sb.DATA, 'ranks_v1.json')
if os.path.exists(rp): base = {int(d): v for d, v in json.load(open(rp))['mid'].items()}
else:
    F = core.features(A, TV, I); base = {}
    s0 = int(np.searchsorted(dates.values, (sb.TRADE_FROM - pd.Timedelta(days=10)).to_datetime64()))
    for d in range(s0, nD):
        base[d] = [ci[x] for x in core.momentum_scores(F, dates[d], c, sb.UNIV['mid']).index[:60]]
        if d % 250 == 0: sb.log('ranks', dates[d].date())
    json.dump({'mid': base}, open(rp, 'w')); del F
sb.log('ranks', len(base), f'{time.time()-t0:.0f}s')
SIGD = sorted(set(int(v) for k in sb.OFFSETS for v in mk.groupby([dates.year, dates.month]).nth(k).values if v >= start))

# ───────────── NSE data (cached in bt_data/promoter and bt_data/smart) ─────────────
import requests
S = requests.Session(); S.headers.update({'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36',
                                          'Accept': 'application/json, text/plain, */*', 'Referer': 'https://www.nseindia.com/companies-listing/corporate-filings-insider-trading'})
def session():
    try: S.get('https://www.nseindia.com/companies-listing/corporate-filings-insider-trading', timeout=25)
    except Exception as e: sb.log('session', e)
def api(path, **q):
    for a in range(4):
        try:
            r = S.get('https://www.nseindia.com/api/' + path, params=q, timeout=40); time.sleep(0.7)
            if r.status_code == 200 and r.text.strip()[:1] in '[{': return r.json()
            if r.status_code in (401, 403): session()
        except Exception: pass
        time.sleep(3 * (a + 1))
    return None
CD = os.path.join(sb.DATA, 'promoter'); SD = os.path.join(sb.DATA, 'smart'); os.makedirs(CD, exist_ok=True); os.makedirs(SD, exist_ok=True)
def cached(name, fn):
    p = os.path.join(CD, name)
    if os.path.exists(p): return json.load(open(p))
    j = fn()
    if j is not None: json.dump(j, open(p, 'w'))
    return j
pdt = lambda s: pd.to_datetime(str(s)[:11], format='%d-%b-%Y', errors='coerce')
syms = sorted({cols[j] for d in SIGD for j in base.get(d, [])[:25]})
sb.log('candidate stocks', len(syms))
if args.fetch: session()
FIL = {}   # symbol -> [(quarter_end, broadcast, xbrl url, pr_and_prgrp)]
for i, s in enumerate(syms):
    j = cached(f'shp_{s}.json', (lambda s=s: api('corporate-share-holdings-master', index='equities', symbol=s)) if args.fetch else (lambda: None)) or []
    q = []
    for r in j:
        qd, bd = pdt(r.get('date')), pdt(r.get('broadcastDate') or r.get('submissionDate'))
        if pd.isna(qd) or pd.isna(bd) or not sm.is_qtr_end(qd.date()): continue
        q.append((qd, bd, r.get('xbrl') or '', r.get('pr_and_prgrp')))
    q.sort(key=lambda x: (x[0], x[1]))
    dd = {}
    for x in q: dd[x[0]] = x          # a revision of the same quarter replaces the earlier one (later broadcast)
    if dd: FIL[s] = sorted(dd.values())
    if i % 100 == 0: sb.log('filing lists', i, len(FIL), f'{time.time()-t0:.0f}s')
# which filings are needed: for each signal day, top-25 stocks, the 2 latest filings broadcast by then
need = set()
for d in SIGD:
    D = dates[d]
    for j in base.get(d, [])[:25]:
        q = [x for x in FIL.get(cols[j], []) if x[1] <= D]
        for x in q[-2:]:
            if x[2]: need.add(x[2])
key = lambda u: re.sub(r'\W', '_', u.rsplit('/', 1)[-1])[:120] + '.json'
have = {os.path.basename(p) for p in glob.glob(os.path.join(SD, '*.json'))}
todo = [u for u in need if key(u) not in have]
sb.log('filings needed', len(need), 'to fetch', len(todo))
if args.fetch:
    budget = float(os.environ.get('SM_BT_BUDGET_MIN', '200')) * 60; n = 0
    for u in todo:
        if time.time() - t0 > budget: break
        try: raw = core.http_get(u, tries=2, backoff=3)
        except Exception: raw = None
        out = {'ok': False}
        if raw:
            try: cats, hold = sm.parse(raw); out = {'ok': True, 'cats': cats, 'hold': hold}
            except Exception as e: out = {'ok': False, 'err': str(e)[:100]}
        json.dump(out, open(os.path.join(SD, key(u)), 'w')); n += 1; time.sleep(0.2)
        if n % 250 == 0: sb.log('fetched', n, 'of', len(todo), f'{time.time()-t0:.0f}s')
    left = len(todo) - n
    open(os.path.join(sb.RES, 'smart_fetch_status.txt'), 'w').write(f'needed {len(need)} fetched now {n} left {left}\n')
    # SAST months for the promoter filter (same cache names as promoter_bt.py)
    m = pd.Timestamp('2014-07-01')
    while m < pd.Timestamp.today():
        e = m + pd.offsets.MonthEnd(0)
        cached(f'sast_{m:%Y%m}.json', lambda m=m, e=e: api('corporate-sast-reg29', index='equities', from_date=m.strftime('%d-%m-%Y'), to_date=e.strftime('%d-%m-%Y')))
        m = m + pd.offsets.MonthBegin(1)
    sb.log('fetch done; left', left); sys.exit(0)

# ───────────── flags per signal day ─────────────
INVRX = sm.investors(c); FOREIGN = sm.FOREIGN
P = {}
for u in need:
    p = os.path.join(SD, key(u))
    if os.path.exists(p):
        j = json.load(open(p))
        if j.get('ok'): P[u] = j
sb.log('parsed filings', len(P), 'of', len(need))
def tracked(u):
    out = {}
    for h in P[u]['hold']:
        w = sm.who(h['holder'], INVRX)
        if w: out[w] = out.get(w, 0) + float(h['pct'])
    return out
TR = {u: tracked(u) for u in P}
def moves(s, D):
    q = [x for x in FIL.get(s, []) if x[1] <= D and x[2] in P]
    if len(q) < 2: return None
    a, b = TR[q[-1][2]], TR[q[-2][2]]
    mv = {}
    for w in set(a) | set(b):
        now, prev = a.get(w, 0), b.get(w, 0)
        mv[w] = 'NEW' if prev == 0 else 'EXIT' if now == 0 else 'ADD' if now - prev >= .3 else 'CUT' if prev - now >= .3 else 'HOLD'
    mfa, mfb = P[q[-1][2]]['cats'].get('mf'), P[q[-2][2]]['cats'].get('mf')
    mfc = (mfa - mfb) if isinstance(mfa, (int, float)) and isinstance(mfb, (int, float)) else None
    return mv, mfc
FL = {}
for d in SIGD:
    D = dates[d]; FL[d] = {j: moves(cols[j], D) for j in base.get(d, [])[:25]}
def flag(d, j, kind):
    m = FL.get(d, {}).get(j)
    if m is None: return False
    mv, mfc = m
    neg = lambda w: mv[w] in ('EXIT', 'CUT')
    return {'skip_exit_cut': any(neg(w) for w in mv), 'drop_exit_cut': any(neg(w) for w in mv),
            'skip_exit': any(v == 'EXIT' for v in mv.values()),
            'skip_foreign': any(neg(w) and w in FOREIGN for w in mv), 'skip_indian': any(neg(w) and w not in FOREIGN for w in mv),
            'prefer_new': any(v in ('NEW', 'ADD') for v in mv.values()),
            'skip_mf_down': mfc is not None and mfc <= -1, 'prefer_mf_up': mfc is not None and mfc >= 1}[kind]
# coverage
cov = []
for d in SIGD[::4]:
    for j in base.get(d, [])[:10]:
        m = FL[d].get(j)
        cov.append({'year': dates[d].year, 'data': m is not None, 'neg': flag(d, j, 'skip_exit_cut'), 'exit': flag(d, j, 'skip_exit'),
                    'pos': flag(d, j, 'prefer_new'), 'mfdown': flag(d, j, 'skip_mf_down'), 'tracked': bool(m and m[0])})
COV = pd.DataFrame(cov).groupby('year').mean().mul(100).round(0)
sb.log('coverage\n' + COV.to_string())

# ───────────── live MID 10 pieces (from exits_bt.py): SuperTrend exit, gold two-step, promoter filter ─────────────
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
ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
SHP = {s: [(x[1], float(x[3])) for x in q if x[3] not in (None, '')] for s, q in FIL.items()}
rows = []
for f in glob.glob(os.path.join(CD, 'sast_*.json')):
    for r in ((json.load(open(f)) or {}).get('data') or []):
        if (r.get('promoterType') or '').upper() != 'Y': continue
        if re.search(r'inter.?se|gift|transmission|family|off.?market transfer', str(r.get('acquisitionMode')), re.I): continue
        sale = (r.get('acqSaleType') or '').lower().startswith('sale')
        pct = pd.to_numeric(r.get('totSaleShare') if sale else r.get('totAcqShare'), errors='coerce')
        dd_ = pdt(r.get('timestamp') or r.get('sysTime'))
        if pd.isna(dd_): continue
        rows.append((r.get('symbol', '').strip(), dd_, -pct if sale else pct))
X = pd.DataFrame(rows, columns=['symbol', 'date', 'pct']).dropna().drop_duplicates(); XS = {s: g for s, g in X.groupby('symbol')}
sb.log('promoter data: stocks', len(SHP), 'sast rows', len(X))
PROMO = {}
def promo_bad(d):
    if d in PROMO: return PROMO[d]
    D = dates[d]; bad = set()
    for j in base.get(d, [])[:25]:
        s = cols[j]; q = [x for x in SHP.get(s, []) if x[0] <= D]
        chg = q[-1][1] - q[-2][1] if len(q) >= 2 else None
        g = XS.get(s); net = float(g[(g['date'] <= D) & (g['date'] > D - pd.Timedelta(days=90))]['pct'].sum()) if g is not None else 0.0
        if (chg is not None and chg <= -1) or net <= -1: bad.add(j)
    PROMO[d] = bad; return bad

src = inspect.getsource(sb.simulate)
src = src.replace('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]')
src = src.replace("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j]:")
src = src.replace("zone = set(r[:keep]); kept = [j for j in held if j in zone]", "zone = set(r[:keep]); kept = [j for j in held if j in zone and j not in DROPF(d)]")
assert 'GROW[d]' in src and 'STDOWN[d, j]' in src and 'DROPF(d)' in src
Cx, Ox, Hx, Lx = A.to_numpy(), O.to_numpy(), H.to_numpy(), Lo.to_numpy()
VARS = ['base', 'skip_exit_cut', 'skip_exit', 'skip_foreign', 'skip_indian', 'drop_exit_cut', 'prefer_new', 'skip_mf_down', 'prefer_mf_up']
res = []
for kind, k in itertools.product(VARS, sb.OFFSETS):
    ranks = base
    if kind.startswith('prefer'):
        ranks = dict(base)
        for d in SIGD:
            r = base.get(d, []); top = r[:20]
            good = [j for j in top if flag(d, j, kind)]
            ranks[d] = good + [j for j in r if j not in good]
    skip = kind.startswith('skip') or kind.startswith('drop')
    def block(d, kind=kind, skip=skip):
        b = set(promo_bad(d))
        if skip: b |= {j for j in base.get(d, [])[:25] if flag(d, j, kind)}
        return b
    dropf = (lambda d, kind=kind: {j for j in base.get(d, [])[:25] if flag(d, j, kind)}) if kind.startswith('drop') else (lambda d: ())
    ns = dict(sb.__dict__); ns.update(GROW=GROW, STDOWN=STDOWN, DROPF=dropf); exec(src, ns)
    sig = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) | ch
    nav, tr, nst, _ = ns['simulate'](dates, Cx, Ox, Hx, Lx, None, ranks, e, sig, 10, ('trail', .20), False, True, cash_rate=0.06, block=block, block_mode='next')
    st, y = sb.stats(nav); tr = np.array(tr)
    part = lambda a, b_: (lambda s_: (s_.iloc[-1] / s_.iloc[0]) ** (365.25 / (s_.index[-1] - s_.index[0]).days) - 1 if len(s_) > 50 else np.nan)(nav[(nav.index >= a) & (nav.index < b_)])
    res.append({'variant': kind, 'offset': k, **st, 'c2017': part('2017-07-01', '2100-01-01'), 'win_rate': np.mean(tr > 0), 'trades': len(tr)})
    sb.log(kind, k, f"{st['cagr']:.3f}", f'{time.time()-t0:.0f}s')
R = pd.DataFrame(res); R.to_csv(os.path.join(sb.RES, 'smart_runs.csv'), index=False)
Gs = R.groupby('variant', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), cmax=('cagr', 'max'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'),
        a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'), c7=('c2017', 'mean'), win=('win_rate', 'mean'), n=('trades', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
names = {'base': 'MID 10 live (no smart-money filter)', 'skip_exit_cut': 'Skip new buy if a tracked investor exited or cut last qtr', 'skip_exit': 'Skip if a tracked investor exited (below 1%)',
         'skip_foreign': 'Skip if a 🌍 foreign investor exited / cut', 'skip_indian': 'Skip if an Indian investor exited / cut', 'drop_exit_cut': 'Skip AND sell holdings when flagged (exit / cut)',
         'prefer_new': 'Prefer top-20 stocks a tracked investor newly bought / added', 'skip_mf_down': 'Skip if mutual funds cut ≥1 pt last qtr', 'prefer_mf_up': 'Prefer top-20 stocks where funds added ≥1 pt'}
L = ['# Smart-money filters on live MID 10 (gold two-step, promoter filter, weekly SuperTrend exit; after tax, delisted included, avg of 4 start days)', '',
     f'Filings parsed {len(P)} of {len(need)} needed; {len(syms)} candidate stocks. Tracked investors: {len(INVRX)} ({len(FOREIGN)} foreign). '
     'Holdings below 1% are not disclosed, so an EXIT can be a fall below 1%.', '',
     'Top-10 picks by year: % with two filings parsed / % with any tracked investor / % flagged exit-or-cut / % flagged exit / % new-or-add / % MF down ≥1 pt:', '',
     '| Year | Data % | Tracked investor % | Exit or cut % | Exit % | New / add % | MF down % |', '|---|---|---|---|---|---|---|']
L += [f'| {y} | {r["data"]:.0f} | {r["tracked"]:.0f} | {r["neg"]:.0f} | {r["exit"]:.0f} | {r["pos"]:.0f} | {r["mfdown"]:.0f} |' for y, r in COV.iterrows()]
L += ['', '| Variant | CAGR % | Range % | Max fall % avg / worst | Worst year % | 2015-20 % | 2021-now % | Jul 2017-now % | Win rate % | Trades |', '|---|---|---|---|---|---|---|---|---|---|']
L += [f"| {names[r['variant']]} | {p(r['cagr'])} | {p(r['cmin'])}–{p(r['cmax'])} | {p(r['dd'])} / {p(r['ddw'])} | {p(r['wy'])} | {p(r['a'])} | {p(r['b'])} | {p(r['c7'])} | {p(r['win'])} | {r['n']:.0f} |" for _, r in Gs.iterrows()]
open(os.path.join(sb.RES, 'smart_summary.md'), 'w').write('\n'.join(L) + '\n'); sb.log('done', time.time() - t0)
