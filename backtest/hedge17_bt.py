"""17 Dec 2026 (PARESH: "Do we have some hedge analysis going on? ... yes. Please add"): hedge the real-money mix with NIFTY puts or
short NIFTY futures instead of (or on top of) the current breadth -> gold rule. Research only.

Free data only: no free NIFTY option price history, so puts are priced with Black-Scholes from India VIX (from Mar 2008; before that
1.2 x the 20-day realised volatility) plus a skew add-on (+2 vol points for 5% out of the money, +4 for 10%), 6.5% rate, 1-month puts
bought at the close and rolled every ~21 trading days (or when a trigger switches on), marked to model value daily, sold back at model
value when a trigger switches off. Costs: 3% of premium per trade; futures 0.03% of notional per roll; short futures earn the 6.5% carry.
Hedge notional = h x total wealth, re-set at each roll. Hedge profits/losses are shown before tax (in India they are business income and
cannot offset share capital gains; the share portfolios themselves are after tax).

Portfolios (live machinery, 2017+, avg of start days 1/11 and 6/16): MID 10, GROWTH 10 and the 50/50 mix, each
  - live: breadth rule (<40% -> half, <25% -> none) with the outside money in gold
  - always invested, no hedge
  - always invested + hedges (always-on puts / futures; or switched on by breadth <40%, India VIX > 25, NIFTY P/E >= 25, NIFTY < 200-day avg)
Plus NIFTY 50 itself with the same hedges from 2008 (so 2008 and 2020 are inside).
"""
import os, sys, time, json, math, collections, traceback
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb, regime_bt as rb, r17_common as rc

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
F = core.features(A, TV, I)
dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}; nD, nS = A.shape
sb.TRADE_FROM = pd.Timestamp(os.environ.get('FROM', '2017-01-01'))
STDOWN, _ = rc.supertrend_down(A, H, Lo)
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
PM = {'min_turnover_cr': 5, 'size_rank': [101, 250], 'ipo_min_days': 126}
PS = {'min_turnover_cr': 5, 'size_rank': [101, 500], 'ipo_min_days': 126}
GD = os.path.join(sb.DATA, 'screener_g'); GS = {}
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
LAG = np.timedelta64(7, 'D')
def yoy(s, k, t):
    g = GS.get(s, {}).get(k)
    if g is None: return np.nan
    dts, v = g; i = np.searchsorted(dts, np.datetime64(t, 'D') - LAG, side='right') - 1
    if i < 0 or (np.datetime64(t, 'D') - dts[i]) > np.timedelta64(200, 'D'): return np.nan
    j = np.searchsorted(dts, dts[i] - np.timedelta64(330, 'D'), side='right') - 1
    if j < 0 or (dts[i] - dts[j]) > np.timedelta64(420, 'D') or v[j] <= 0: return np.nan
    return v[i] / v[j] - 1
class Ranks(dict):
    def __init__(self, kind): super().__init__(); self.kind = kind
    def get(self, d, default=None):
        if d not in self:
            t = dates[d]
            if self.kind == 'mid10': self[d] = [ci[s] for s in core.momentum_scores(F, t, c, PM).index[:60]]
            else:
                t50 = list(core.momentum_scores(F, t, c, PS).index[:50])
                gw = {s: (yoy(s, 'eps', t) >= 0.5) and (yoy(s, 'sales', t) >= 0.3) for s in t50}
                self[d] = [ci[s] for s in [s for s in t50 if gw[s]] + [s for s in t50 if not gw[s]]]
        return self[d]
RK = {'mid10': Ranks('mid10'), 'g10': Ranks('g10')}
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
BASE = {}
for key in ('mid10', 'g10'):
    for mode, e, gr in (('live', e_live, np.where(e_live < 1, gret, cash)), ('invested', np.ones(nD), cash)):
        sim = rc.make_sim(gr, STDOWN, 20); sg = sigs(e)
        out = {k: sim(dates, Cx, Ox, Hx, Lx, None, RK[key], e, sg[k], 10, ('trail', .20), False, True, cash_rate=0.06)[0] for k in sb.OFFSETS}
        BASE[(key, mode)] = [0.5 * out[0] + 0.5 * out[10], 0.5 * out[5] + 0.5 * out[15]]
        sb.log(key, mode, f'{time.time()-t0:.0f}s')
for mode in ('live', 'invested'):
    BASE[('mix', mode)] = [0.5 * BASE[('mid10', mode)][i] / BASE[('mid10', mode)][i].iloc[0] + 0.5 * BASE[('g10', mode)][i] / BASE[('g10', mode)][i].iloc[0] for i in (0, 1)]

# ───────────── market inputs (long, for the NIFTY-only test from 2008) ─────────────
CD = os.path.join(HERE, 'crash_data')
n50 = pd.read_csv(os.path.join(CD, 'nifty50_pe_1999_2026.csv'), parse_dates=['date']).set_index('date')
idx = pd.concat([n50['Close'], I['NIFTY50'].dropna()[I['NIFTY50'].dropna().index > n50.index[-1]]]).sort_index()
idx = idx[~idx.index.duplicated(keep='last')]
vix = pd.read_csv(os.path.join(CD, 'indiavix.csv'), parse_dates=['date']).set_index('date')['v']
try:
    import yfinance as yf
    v2 = yf.download('^INDIAVIX', start='2026-11-01', auto_adjust=True, progress=False)['Close'].squeeze().dropna()
    v2.index = pd.to_datetime(v2.index).tz_localize(None); vix = pd.concat([vix, v2[v2.index > vix.index[-1]]])
except Exception as ex: print('vix update fail', ex)
pe = n50['PE']
def market(dts):
    S = idx.reindex(idx.index.union(dts)).ffill().reindex(dts)
    rv = 100 * 1.2 * np.log(S / S.shift(1)).rolling(20).std() * math.sqrt(252)
    V = vix.reindex(vix.index.union(dts)).ffill(limit=5).reindex(dts)
    V = V.where(V.notna() & (dts >= vix.index[0]), rv).bfill()
    P_ = pe.reindex(pe.index.union(dts)).ffill().reindex(dts)
    d200 = S.rolling(200, min_periods=150).mean()
    return S.to_numpy(), V.to_numpy(), P_.to_numpy(), (S < d200).to_numpy()

def bs_put(S, K, sig, T, r=0.065):
    if T <= 0: return max(K - S, 0.0)
    sig = max(sig, 0.05); d1 = (math.log(S / K) + (r + sig * sig / 2) * T) / (sig * math.sqrt(T)); d2 = d1 - sig * math.sqrt(T)
    N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    return K * math.exp(-r * T) * N(-d2) - S * N(-d1)

def overlay(V, S, VX, on, kind, h, otm=0.05, roll=21):
    """V: base wealth path (array, starts at 1). on: bool array, hedge wanted that day. Returns hedged wealth path and total hedge cost/profit."""
    n = len(V); W = np.empty(n); u = 1.0 / V[0]; units = 0.0; K = 0.0; age = 0; hedged = False; pnl = 0.0
    skew = 0.02 if otm <= 0.05 else 0.04
    for t in range(n):
        if t > 0 and hedged and kind == 'fut':
            g = -units * (S[t] - S[t - 1]) + units * S[t - 1] * (1.065 ** (1 / 252) - 1); pnl += g; u += g / V[t]
        val = 0.0
        if hedged and kind == 'put':
            T = max(roll - age, 0) / 252; val = units * bs_put(S[t], K, VX[t] / 100 + skew, T)
        Wt = u * V[t] + val
        want = bool(on[t]); expire = hedged and age >= roll
        if hedged and (expire or not want):           # close / settle
            if kind == 'put':
                proceeds = val * (1 - 0.03 if not expire else 1.0); pnl += proceeds; u += proceeds / V[t]
            else:
                pnl -= units * S[t] * 0.0003; u -= units * S[t] * 0.0003 / V[t]
            hedged = False; units = 0.0; Wt = u * V[t]
        if want and not hedged:                       # open / roll
            units = h * Wt / S[t]; age = 0; hedged = True
            if kind == 'put':
                K = S[t] * (1 - otm); prem = units * bs_put(S[t], K, VX[t] / 100 + skew, roll / 252) * 1.03
                pnl -= prem; u -= prem / V[t]; val = prem / 1.03
            else:
                pnl -= units * S[t] * 0.0003; u -= units * S[t] * 0.0003 / V[t]
            Wt = u * V[t] + (val if kind == 'put' else 0.0)
        W[t] = Wt; age += 1
    return W, pnl

def stats(W, dts):
    s = pd.Series(W, index=dts); st_, _ = sb.stats(s)
    yr = lambda y: rc.year_ret(s, y)
    return {'cagr': st_['cagr'], 'dd': st_['maxdd'], 'wy': st_['worst_year'], 'y2020': yr(2020), 'y2022': yr(2022), 'y2008': yr(2008),
            'dd20': (lambda x: (x / x.cummax() - 1).min() if len(x) else np.nan)(s[(s.index >= '2020-01-01') & (s.index < '2020-07-01')]),
            'dd08': (lambda x: (x / x.cummax() - 1).min() if len(x) else np.nan)(s[(s.index >= '2007-10-01') & (s.index < '2009-07-01')])}

def hedges(dts, brk):
    S, VX, P_, below = market(dts)
    allon = np.ones(len(dts), bool)
    vxon = np.zeros(len(dts), bool); st = False      # India VIX > 25 on, off below 20
    for i, v in enumerate(VX):
        st = (v > 25) if not st else (v > 20); vxon[i] = st
    return S, [
        ('Always: 1-month puts 5% out of the money, 100% of wealth', allon, 'put', 1.0, 0.05),
        ('Always: 1-month puts 10% out of the money, 100% of wealth', allon, 'put', 1.0, 0.10),
        ('Always: short NIFTY futures, 30% of wealth', allon, 'fut', 0.3, 0),
        ('Breadth < 40%: short NIFTY futures, 50% of wealth', brk, 'fut', 0.5, 0),
        ('Breadth < 40%: short NIFTY futures, 100% of wealth', brk, 'fut', 1.0, 0),
        ('Breadth < 40%: 5% OTM puts, 100% of wealth', brk, 'put', 1.0, 0.05),
        ('India VIX > 25 (off < 20): 5% OTM puts, 100%', vxon, 'put', 1.0, 0.05),
        ('India VIX > 25 (off < 20): short futures, 100%', vxon, 'fut', 1.0, 0),
        ('NIFTY P/E >= 25: 10% OTM puts, 100%', np.nan_to_num(P_, nan=0) >= 25, 'put', 1.0, 0.10),
        ('NIFTY below 200-day avg: short futures, 50%', below, 'fut', 0.5, 0),
    ]

OUT = ['# Hedge test: NIFTY puts / short NIFTY futures vs the breadth -> gold rule', '',
       'Puts priced with Black-Scholes from India VIX + skew (no free option price history). Hedge P&L before tax; share portfolios after tax. '
       'Avg of 2 start-day pairs. "hedge cost %/yr" = average yearly hedge profit (negative = cost) as % of starting wealth.', '']
rows = []
for name, key in (('50/50 real-money mix', 'mix'), ('MID 10', 'mid10'), ('GROWTH 10', 'g10')):
    OUT += [f'## {name} ({sb.TRADE_FROM.date()} to {dates[-1].date()})', '', '| version | %/yr | worst fall | worst year | 2020 | fall H1 2020 | 2022 | hedge P&L %/yr |', '|---|---|---|---|---|---|---|---|']
    def add(lab, Ws):
        S_ = [stats(w, d_) for w, d_ in Ws]; m = {k: np.nanmean([x[k] for x in S_]) for k in S_[0]}
        rows.append({'port': name, 'v': lab, **m})
        return m
    for lab, mode in (('LIVE: breadth rule, outside money in gold', 'live'), ('Always invested, no hedge', 'invested')):
        m = add(lab, [(b.to_numpy() / b.iloc[0], b.index) for b in BASE[(key, mode)]])
        OUT.append(f"| {lab} | {rc.fmt(m['cagr'])} | {rc.fmt(m['dd'])} | {rc.fmt(m['wy'])} | {rc.fmt(m['y2020'])} | {rc.fmt(m['dd20'])} | {rc.fmt(m['y2022'])} | |")
    for i_h in range(10):
        Ws = []; pn = []
        for b in BASE[(key, 'invested')]:
            dts = b.index; brk = weak[dates.get_indexer(dts)]
            S, HL = hedges(dts, brk); lab, on, kind, h, otm = HL[i_h]
            W, p = overlay(b.to_numpy() / b.iloc[0], S, market(dts)[1], on, kind, h, otm); Ws.append((W, dts)); pn.append(p / ((dts[-1] - dts[0]).days / 365.25))
        m = add(lab, Ws)
        OUT.append(f"| {lab} | {rc.fmt(m['cagr'])} | {rc.fmt(m['dd'])} | {rc.fmt(m['wy'])} | {rc.fmt(m['y2020'])} | {rc.fmt(m['dd20'])} | {rc.fmt(m['y2022'])} | {rc.fmt(np.mean(pn))} |")
    OUT.append(''); sb.log(name, f'{time.time()-t0:.0f}s')

# NIFTY 50 alone from 2008 (before tax), the same hedges; breadth trigger from the bhavcopy panel only exists from 2014, so it is left out
try:
    dts = idx.index[(idx.index >= '2008-01-01')]
    S, VX, P_, below = market(dts); base = S / S[0]
    OUT += ['## NIFTY 50 alone, Jan 2008 to now (price index, before tax), so 2008 and 2020 are inside', '',
            '| version | %/yr | worst fall | fall Oct07-Jun09 | 2008 | 2020 | fall H1 2020 | hedge P&L %/yr |', '|---|---|---|---|---|---|---|---|']
    m = stats(base, dts); OUT.append(f"| NIFTY 50, no hedge | {rc.fmt(m['cagr'])} | {rc.fmt(m['dd'])} | {rc.fmt(m['dd08'])} | {rc.fmt(m['y2008'])} | {rc.fmt(m['y2020'])} | {rc.fmt(m['dd20'])} | |")
    _, HL = hedges(dts, np.zeros(len(dts), bool))
    for lab, on, kind, h, otm in HL:
        if lab.startswith('Breadth'): continue
        W, p = overlay(base, S, VX, on, kind, h, otm); m = stats(W, dts)
        OUT.append(f"| {lab} | {rc.fmt(m['cagr'])} | {rc.fmt(m['dd'])} | {rc.fmt(m['dd08'])} | {rc.fmt(m['y2008'])} | {rc.fmt(m['y2020'])} | {rc.fmt(m['dd20'])} | {rc.fmt(p / ((dts[-1] - dts[0]).days / 365.25))} |")
except Exception: traceback.print_exc()
pd.DataFrame(rows).to_csv(os.path.join(sb.RES, 'hedge17_runs.csv'), index=False)
OUT += ['', f'Run took {time.time()-t0:.0f}s.']
open(os.path.join(sb.RES, 'hedge17_summary.md'), 'w').write('\n'.join(OUT) + '\n'); print('\n'.join(OUT))
