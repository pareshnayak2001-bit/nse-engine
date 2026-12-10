"""Jesse Stine 'Insider Buy Superstocks' ideas, tested on the LIVE MID 10 (PARESH 10 Dec 2026: "keep what is necessary and can
improve our results, or else leave it").
Harness = improve_bt.py live rule: mid caps (size rank 101-250, Rs 5 Cr/day), 6-month IPO rule, weekly SuperTrend(10,3) exit,
two-step breadth rule into gold (<40% -> 50% stocks, <25% -> 0%). After tax, delisted included, 0.3% cost per side, signal at
close -> fill next close, avg of 4 start days. Promoter-SELLING filter left out (same for all variants, as in improve_bt).
Only the three Stine ideas that are new to this system are tested, each with neighbouring settings (a real effect survives a
nudge; a lucky setting does not):
  A stretch exit   sell at a week's close when the stock is > X% above its 10-week average (Stine: "60% above the magic line"),
                   and do not buy it back while it is still that stretched. X = 50 / 60 / 80.
  B promoter buying  among the top-20 ranked stocks, those whose promoters net BOUGHT >= X% of the company in the open market in
                   the last 90 days (NSE SAST Reg 29, public on the signal day; family / inter-se / gift transfers excluded) move
                   to the front of the list. X = 0.25 / 0.5 / 1.
  C canary         Stine's 'canary in a coalmine': when >= X% of the 20 top-ranked momentum stocks close a week below their
                   10-week average, cut stocks to 50% (rest in gold) until the next week's check clears. X = 50 / 65.
Rules NOT tested, and why: price < Rs X, float < 10 M shares, market cap < $100 M (the illiquid operator-driven stocks our
Rs 5 Cr/day floor exists to keep out); per-stock fitted 'magic line' (curve fitting); Dow-points crash rule (points, not %);
Kelly sizing; QIP / preferential-allotment exit (no free point-in-time history of those filings).
Decision rule printed in the summary: KEEP only if, vs live, CAGR is >= 0.5 pt higher, BOTH 2015-20 and 2021-now are not worse,
the average worst fall is not > 2 pts deeper, and it still beats live at 0.5% cost per side.
"""
import os, sys, time, inspect, json, re
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
P = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}; N = 10

# ── weekly bars, SuperTrend(10,3) down (same code as improve_bt.py) and 10-week average ──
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
LD = last_day.to_numpy()
STDOWN = np.zeros((nD, nS), bool); STDOWN[LD] = ~up
SMA10 = Wc.rolling(10, min_periods=10).mean().to_numpy()
with np.errstate(invalid='ignore', divide='ignore'): DEV = wc / SMA10 - 1          # weekly distance from 10-week average

def weekly_to_daily(Wb):
    """Weekly bool (nW x nS) known at each week's last close -> daily state, held until the next week's close."""
    D = np.full((nD, nS), np.nan); D[LD] = Wb.astype(float)
    return pd.DataFrame(D).ffill().fillna(0).to_numpy().astype(bool)

# ── two-step breadth rule, non-stock part in gold (as live) ──
B = rb.breadth(A, H, Lo, TV); br = B['br200'].reindex(dates)
weak = (br < 40).fillna(False).to_numpy(); vweak = (br < 25).fillna(False).to_numpy()
E0 = np.where(vweak, 0., np.where(weak, .5, 1.))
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
def grow(defensive): return np.where(defensive, gret, 1.06 ** (days / 365.25))
mk = pd.Series(range(len(dates)), index=dates)
MONTHLY = {k: set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(k).values) for k in sb.OFFSETS}
def sig_days(e): chg = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1); return {k: MONTHLY[k] | chg for k in sb.OFFSETS}

# ── live ranks on every monthly signal day and every week's last day ──
RK = {}
need = sorted(set().union(*MONTHLY.values()) | set(int(x) for x in LD))
for n_, d in enumerate(x for x in need if dates[x] >= pd.Timestamp('2014-12-15')):
    RK[d] = [ci[s] for s in core.momentum_scores(F, dates[d], c, P).index[:60]]
    if n_ % 100 == 0: sb.log('ranked', dates[d].date(), f'{time.time()-t0:.0f}s')
RKd = sorted(RK)   # exposure-change signal days use the latest ranks known on that day

# ── B: promoter open-market buying (NSE SAST Reg 29), cached in bt_data/promoter like promoter_bt.py ──
CD = os.path.join(sb.DATA, 'promoter'); os.makedirs(CD, exist_ok=True)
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
session()
rows = []; m = pd.Timestamp('2014-07-01'); this_month = pd.Timestamp.today().to_period('M').to_timestamp()
while m < pd.Timestamp.today():
    e_ = m + pd.offsets.MonthEnd(0); pth = os.path.join(CD, f'sast_{m:%Y%m}.json')
    if os.path.exists(pth) and m < this_month: j = json.load(open(pth))
    else:
        j = api('corporate-sast-reg29', index='equities', from_date=m.strftime('%d-%m-%Y'), to_date=e_.strftime('%d-%m-%Y'))
        if j is not None: json.dump(j, open(pth, 'w'))
    for r in ((j or {}).get('data') or []):
        if (r.get('promoterType') or '').upper() != 'Y': continue
        if re.search(r'inter.?se|gift|transmission|family|off.?market|preferential|allot|esop|rights|bonus|warrant|conversion|scheme|merger|amalgam',
                     str(r.get('acquisitionMode')), re.I): continue                 # open-market money only
        sale = (r.get('acqSaleType') or '').lower().startswith('sale')
        pct = pd.to_numeric(r.get('totSaleShare') if sale else r.get('totAcqShare'), errors='coerce')
        try: d = pd.to_datetime(str(r.get('timestamp') or r.get('sysTime'))[:11], format='%d-%b-%Y')   # disclosure date = public
        except Exception: continue
        rows.append((r.get('symbol', '').strip(), d, -pct if sale else pct))
    m = m + pd.offsets.MonthBegin(1)
X = pd.DataFrame(rows, columns=['symbol', 'date', 'pct']).dropna().drop_duplicates()
sb.log('SAST promoter open-market rows', len(X), 'buys', int((X['pct'] > 0).sum()) if len(X) else 0,
       'from', X['date'].min() if len(X) else None, f'{time.time()-t0:.0f}s')
XS = {s: g.sort_values('date') for s, g in X.groupby('symbol')} if len(X) else {}
NB = {}
def net_buy(j, d):
    if (j, d) in NB: return NB[(j, d)]
    NB[(j, d)] = v = _net_buy(j, d); return v
def _net_buy(j, d):
    g = XS.get(cols[j]); D = dates[d]
    if g is None: return 0.0
    w = g[(g['date'] <= D) & (g['date'] > D - pd.Timedelta(days=90))]
    return float(w['pct'].sum())

def tilt(thr):
    out = {}
    for d, r in RK.items():
        top = r[:20]; buy = [j for j in top if net_buy(j, d) >= thr]
        out[d] = buy + [j for j in r if j not in buy]
    return out
def no_stretched(R, ST):
    return {d: [j for j in r if not ST[d, j]] for d, r in R.items()}

# ── C: canary — share of the 20 top-ranked stocks whose week closed below the 10-week average ──
below = wc < SMA10
canary_share = np.full(nW, np.nan)
for w, d in enumerate(LD):
    r = RK.get(int(d))
    if r: canary_share[w] = np.nanmean(below[w, r[:20]])
CS = pd.Series(np.nan, index=range(nD)); CS[LD] = canary_share; CS = CS.ffill().fillna(0).to_numpy()

# ── simulate: live harness with the exit mask and cash growth swapped in ──
src = inspect.getsource(sb.simulate)
for a, b in [('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)', 'if d > start and cash > 0: cash *= GROW[d]'),
             ("if stop[0] == 'trail' and cl <= lvl:", "if EXIT[d, j]:")]:
    assert a in src, a; src = src.replace(a, b)
def make(exit_mask, growv, cost):
    ns = dict(sb.__dict__); ns.update(GROW=growv, EXIT=exit_mask, COST=cost); exec(src, ns); return ns['simulate']

Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
sb.TRADE_FROM = pd.Timestamp('2015-01-01')

def variant(stretch=None, buy=None, canary=None):
    ranks = RK; exitm = STDOWN; e = E0; defensive = weak
    if buy is not None: ranks = tilt(buy)
    if stretch is not None:
        SW = DEV > stretch; ST = weekly_to_daily(np.nan_to_num(SW, nan=0).astype(bool))
        exitm = STDOWN | np.where(np.isin(np.arange(nD), LD)[:, None], ST, False); ranks = no_stretched(ranks, ST)
    if canary is not None:
        on = CS >= canary; e = np.minimum(E0, np.where(on, .5, 1.)); defensive = weak | on
    SIG = sig_days(e); full = dict(ranks)
    for d in set().union(*SIG.values()):
        if d not in full:
            i = int(np.searchsorted(RKd, d, side='right')) - 1
            full[d] = ranks[RKd[i]] if i >= 0 else []
    return full, exitm, e, grow(defensive), SIG

VAR = {
    'MID 10 live': {},
    'A stretch exit >50% above 10-wk avg': {'stretch': .50},
    'A stretch exit >60% above 10-wk avg (Stine)': {'stretch': .60},
    'A stretch exit >80% above 10-wk avg': {'stretch': .80},
    'B promoter net buying >=0.25% first': {'buy': .25},
    'B promoter net buying >=0.5% first': {'buy': .50},
    'B promoter net buying >=1% first': {'buy': 1.0},
    'C canary: >=50% of top 20 below 10-wk avg -> 50% stocks': {'canary': .50},
    'C canary: >=65% of top 20 below 10-wk avg -> 50% stocks': {'canary': .65},
}
if os.environ.get('ONLY'): VAR = {k: v for i, (k, v) in enumerate(VAR.items()) if str(i) in os.environ['ONLY'].split(',')}
rows = []; yearly = {}
for cost in (0.003, 0.005):
    for name, kw in VAR.items():
        ranks, exitm, e, gv, SIG = variant(**kw); sim = make(exitm, gv, cost)
        for k in sb.OFFSETS:
            nav, tr, nst, tax = sim(dates, Cx, Ox, Hx, Lx, None, ranks, e, SIG[k], N, ('trail', .20), False, True, cash_rate=0.06)
            st, y = sb.stats(nav)
            rows.append({'v': name, 'cost': cost, 'offset': k, **st, 'win': np.mean(np.array(tr) > 0) if tr else np.nan,
                         'trades': len(tr), 'exits': nst, 'tax': tax})
            if k == 0 and cost == 0.003: yearly[name] = y
        sb.log(name, cost, f'{time.time()-t0:.0f}s')

R = pd.DataFrame(rows); R.to_csv(os.path.join(sb.RES, 'stine_runs.csv'), index=False)
pd.DataFrame(yearly).to_csv(os.path.join(sb.RES, 'stine_yearly.csv'))
S_ = R.groupby(['cost', 'v'], sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), dd=('maxdd', 'mean'), ddw=('maxdd', 'min'),
        wy=('worst_year', 'mean'), sh=('sharpe', 'mean'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'),
        win=('win', 'mean'), trades=('trades', 'mean'), exits=('exits', 'mean')).reset_index()
base = S_[S_.v == 'MID 10 live'].set_index('cost')
def verdict(r):
    if r.v == 'MID 10 live': return 'baseline'
    b3, b5 = base.loc[0.003], base.loc[0.005]
    r5 = S_[(S_.v == r.v) & (S_.cost == 0.005)].iloc[0]
    ok = (r.cagr - b3.cagr >= .005 and r.a >= b3.a - 1e-9 and r.b >= b3.b - 1e-9 and r.dd >= b3.dd - .02 and r5.cagr > b5.cagr)
    return 'KEEP' if ok else 'drop'
S3 = S_[S_.cost == 0.003].copy(); S3['verdict'] = [verdict(r) for r in S3.itertuples()]
S5 = S_[S_.cost == 0.005]
bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= sb.TRADE_FROM]; bst, _ = sb.stats(bench)
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = [f'# Jesse Stine ideas on live MID 10 ({sb.TRADE_FROM.date()} to {dates[-1].date()}; SuperTrend exit, two-step gold, IPO rule; after tax, delisted included, avg of 4 start days)', '',
     f"NIFTY 500 index: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%. SAST promoter open-market rows: {len(X)}. Run took {time.time()-t0:.0f}s.", '',
     'KEEP = CAGR >= +0.5 pt vs live, 2015-20 AND 2021-now not worse, avg worst fall not > 2 pts deeper, still better at 0.5% cost. '
     'Trust a KEEP only if its neighbouring settings point the same way.', '',
     '| Variant | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | Sharpe | win rate | trades | exits | %/yr at 0.5% cost | verdict |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for r in S3.itertuples():
    r5 = S5[S5.v == r.v].iloc[0]
    L.append(f"| {r.v} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {r.sh:.2f} | {p(r.win)} | "
             f"{r.trades:.0f} | {r.exits:.0f} | {p(r5.cagr)} | {r.verdict} |")
open(os.path.join(sb.RES, 'stine_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
