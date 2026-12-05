"""Whole-wealth allocation backtest (PARESH 4 Dec 2026: "best return, most advanced system, not limited to stocks").
Research only: does not touch the live engine, paper portfolios or sheets.

Monthly simulation, Jan 2015 to now, on real fund NAVs (mfapi.in, Direct Growth plans, so fund costs and dividends are inside),
GOLDBEES, S&P 500 in rupees (SPY total return x USDINR, less 0.5%/yr for a FoF/LRS route), silver (SI=F x USDINR less 0.5%/yr)
and the live MID 10 rule (two halves + 25% band, its own after-tax daily NAV from improve_bt.py SAVE_NAV=1).
Tax at today's rules on every sale (FIFO lots): Indian equity 20% <=12 m, 12.5% after; gold/silver ETF 31.2% <=12 m, 12.5% after;
US FoF 31.2% <=24 m, 12.5% after; debt/liquid funds 31.2% always. Losses become a tax credit. MID 10 is already after tax inside.
No Rs 1.25 L exemption (conservative). Switching cost 0.25% per side for ETFs, 0.1% for funds. End value = after selling everything.
"""
import os, sys, json, math, time, re, itertools, urllib.request
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, 'results'); DATA = os.path.join(HERE, '..', 'bt_data')
os.makedirs(RES, exist_ok=True); os.makedirs(DATA, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'}
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
def get(url, tries=4):
    for t in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except Exception as e: log('fetch fail', url, e); time.sleep(5 * (t + 1))
    return None

# ---------------------------------------------------------------- data
FUNDS = {  # key: list of (must-match regexes); first scheme that matches all, Direct + Growth, not IDCW
    'nifty50':  [r'UTI', r'Nifty 50 Index'],
    'hdfc_mid': [r'HDFC', r'Mid[- ]?Cap'],
    'inv_mid':  [r'Invesco', r'Mid ?cap'],
    'small':    [r'Nippon', r'Small Cap'],
    'hdfc_flexi': [r'HDFC', r'Flexi ?Cap'],
    'ppfas':    [r'Parag Parikh', r'Flexi ?Cap'],
    'debt':     [r'HDFC|ICICI|Aditya Birla|Kotak', r'Short Term|Short Duration|Corporate Bond'],
    'goldfund': [r'SBI|Nippon|HDFC', r'Gold'],
    'liquid':   [r'HDFC', r'Liquid Fund'],
    'arb':      [r'Kotak', r'Arbitrage'],
}
BAD = r'IDCW|Dividend|Bonus|Regular|ETF|Fund of Fund|FOF|Index Fund.*Next|Next 50|Equal|Momentum|Quality|Value|Alpha|Low Vol|Discovery|Opportunities Fund - .*Retail|Hybrid|Savings|Overnight|Ultra|Money|Credit|Debt Fund.*Interval|Large ?&|Large and|Mid ?& ?Small|Midcap 150|Smallcap 250|Infra|Insurance'

BADK = {'debt': r'IDCW|Dividend|Bonus|Regular|Interval|Fixed Term|FMP|Series|Plan [A-Z]\b|Retail', 'goldfund': r'IDCW|Dividend|Regular|Silver|ETF$|Multi|Index'}

def mf_nav(code):
    j = json.loads(get(f'https://api.mfapi.in/mf/{code}'))
    s = pd.Series({pd.to_datetime(r['date'], dayfirst=True): float(r['nav']) for r in j['data']}).sort_index()
    return j['meta']['scheme_name'], s

def fetch():
    p = os.path.join(DATA, 'wealth_assets.csv')
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < 86400: return pd.read_csv(p, index_col=0, parse_dates=True)
    L = json.loads(get('https://api.mfapi.in/mf'))
    cols = {}; names = {}
    for k, pats in FUNDS.items():
        cands = [x for x in L if 'direct' in x['schemeName'].lower() and 'growth' in x['schemeName'].lower()
                 and all(re.search(q, x['schemeName'], re.I) for q in pats) and not re.search(BADK.get(k, BAD), x['schemeName'], re.I)]
        best = None
        log(k, [x['schemeName'] for x in cands[:12]])
        for x in cands[:12]:
            try: n, s = mf_nav(x['schemeCode'])
            except Exception as e: log('nav fail', x, e); continue
            if len(s) and (best is None or s.index[0] < best[1].index[0]) and s.index[-1] > pd.Timestamp.today() - pd.Timedelta(days=20): best = (n, s, x['schemeCode'])
        if best: cols[k] = best[1]; names[k] = f"{best[0]} ({best[2]}, from {best[1].index[0].date()})"
        log(k, names.get(k, 'NOT FOUND'), 'candidates', len(cands))
    import yfinance as yf
    def yc(t):
        y = yf.download(t, start='2012-01-01', auto_adjust=True, progress=False)
        s = y['Close'].squeeze(); s.index = pd.to_datetime(s.index).tz_localize(None); return s.dropna()
    fx = yc('INR=X')
    for k, t in [('spy', 'SPY'), ('silver_usd', 'SI=F'), ('goldbees', 'GOLDBEES.NS'), ('gold_usd', 'GC=F')]:
        try: cols[k] = yc(t); names[k] = t
        except Exception as e: log('yf fail', t, e)
    cols['usdinr'] = fx
    X = pd.DataFrame(cols).sort_index(); X.to_csv(p)
    json.dump(names, open(os.path.join(RES, 'wealth_sources.json'), 'w'), indent=1)
    return X

def clean(s, thr):
    """mfapi NAVs have a few bad prints: a one-day move beyond thr is treated as a data error (return set to 0)."""
    s = s.dropna(); r = s.pct_change().fillna(0.0); bad = r.abs() > thr
    if bad.any(): log('cleaned', s.name, int(bad.sum()), 'bad prints')
    r[bad] = 0.0
    return (1 + r).cumprod() * s.iloc[0]

def build():
    X = fetch()
    for k, thr in [('liquid', .01), ('debt', .02), ('arb', .02), ('nifty50', .15), ('hdfc_mid', .15), ('inv_mid', .15), ('small', .15),
                   ('hdfc_flexi', .15), ('ppfas', .15), ('goldfund', .12)]:
        if k in X: X[k] = clean(X[k].rename(k), thr).reindex(X.index)
    X = X.ffill()
    m10 = pd.read_csv(os.path.join(RES, 'mid10_nav_0_10.csv'), index_col=0, parse_dates=True)
    br = m10['br200']
    fx = X['usdinr']
    days = X.index.to_series().diff().dt.days.fillna(0)
    drag = lambda r: np.exp(-r * days.cumsum() / 365.25)
    A = pd.DataFrame(index=X.index)
    A['N50'] = X['nifty50']
    A['MID'] = (X['hdfc_mid'] / X['hdfc_mid'].dropna().iloc[0] + X['inv_mid'] / X['inv_mid'].dropna().iloc[0]) / 2
    A['SMALL'] = X['small']
    A['FLEXI'] = (X['hdfc_flexi'] / X['hdfc_flexi'].dropna().iloc[0] + X['ppfas'] / X['ppfas'].dropna().iloc[0]) / 2
    A['US'] = X['spy'] * fx * drag(0.005)
    g = X['goldfund'] if 'goldfund' in X and X['goldfund'].dropna().index[0] < pd.Timestamp('2014-01-01') else X['goldbees']; gr = g.dropna().pct_change().abs().max()
    log('goldbees max daily move', gr)
    if g.dropna().index[0] > pd.Timestamp('2014-01-01') or gr > .15: g = X['gold_usd'] * fx * drag(0.006); log('gold from GC=F x USDINR')
    A['GOLD'] = g
    if 'gold' in m10 and m10['gold'].notna().sum() > 2000: A['GOLD'] = m10['gold'].reindex(A.index).ffill(); log('gold = GOLDBEES adjusted (engine cache)')
    A['SILVER'] = X['silver_usd'] * fx * drag(0.005)
    A['DEBT'] = X['debt']; A['LIQ'] = X['liquid']; A['ARB'] = X['arb']
    A['MID10'] = m10['mid10'].reindex(A.index).ffill()
    A['MID10H'] = A['MID10'] * drag(0.08).reindex(A.index)  # stress case: live MID 10 earns 8 pts/yr less than its backtest
    A = A.ffill()
    me = A.resample('ME').last()
    me = me[me.index >= '2013-12-31']
    brm = br.resample('ME').last().reindex(me.index)
    return me, brm

# ---------------------------------------------------------------- tax-aware monthly portfolio
CLASS = {'N50': 'eq', 'MID': 'eq', 'SMALL': 'eq', 'FLEXI': 'eq', 'ARB': 'eq', 'US': 'us', 'GOLD': 'gold', 'SILVER': 'gold',
         'DEBT': 'debt', 'LIQ': 'debt', 'MID10': 'none', 'MID10H': 'none'}
COSTS = {'eq': .001, 'us': .002, 'gold': .0025, 'debt': .0005, 'none': .0}
def tax_rate(cls, months, gain):
    if cls == 'none': return 0.0
    if cls == 'debt': return .312
    if cls == 'eq': return .125 if months > 12 else .20
    if cls == 'gold': return .125 if months > 12 else .312
    if cls == 'us': return .125 if months > 24 else .312

class Port:
    def __init__(s, P):
        s.P = P; s.lots = {k: [] for k in P.columns}; s.credit = 0.0; s.cash = 0.0; s.taxpaid = 0.0; s.turn = 0.0
    def val(s, t, k=None):
        ks = [k] if k else s.lots
        return sum(sum(u for (u, c, m) in s.lots[kk]) * s.P[kk].iloc[t] for kk in ks)
    def total(s, t): return s.val(t) + s.cash
    def sell(s, k, amt, t):
        px = s.P[k].iloc[t]; need = amt / px; got = 0.0; tax = 0.0; cls = CLASS[k]
        while need > 1e-12 and s.lots[k]:
            u, c, m = s.lots[k][0]; take = min(u, need); cost = c * take / u
            gain = take * px - cost; r = tax_rate(cls, t - m, gain)
            tax += gain * r
            if take >= u - 1e-12: s.lots[k].pop(0)
            else: s.lots[k][0] = (u - take, c - cost, m)
            need -= take; got += take * px
        proceeds = got * (1 - COSTS[cls]); s.turn += got
        if tax < 0: s.credit += -tax; tax = 0
        else:
            use = min(s.credit, tax); s.credit -= use; tax -= use
        s.taxpaid += tax; s.cash += proceeds - tax
    def buy(s, k, amt, t):
        amt = min(amt, s.cash)
        if amt <= 0: return
        px = s.P[k].iloc[t]; s.cash -= amt; s.turn += amt
        s.lots[k].append((amt * (1 - COSTS[CLASS[k]]) / px, amt, t))
    def rebalance(s, w, t, band=0.0, partial=False):
        tot = s.total(t)
        cur = {k: s.val(t, k) / tot for k in s.lots}
        if band and max(abs(cur[k] - w.get(k, 0)) for k in s.lots) < band:
            s.invest_cash(w, t); return False
        for k in s.lots:
            x = cur[k] - w.get(k, 0)
            if x > 1e-4: s.sell(k, x * tot, t)
        tot = s.total(t)
        for k in s.lots:
            x = w.get(k, 0) * tot - s.val(t, k)
            if x > 1: s.buy(k, x, t)
        return True
    def invest_cash(s, w, t):
        """new money goes to the most underweight sleeves first (no selling)"""
        if s.cash <= 1: return
        tot = s.total(t); gap = {k: max(0.0, w.get(k, 0) * tot - s.val(t, k)) for k in s.lots}; G = sum(gap.values())
        cash = s.cash
        if G <= 0: gap = dict(w); G = sum(gap.values())
        for k, x in gap.items():
            if x > 0: s.buy(k, cash * x / G, t)
    def liquidate(s, t):
        for k in s.lots:
            v = s.val(t, k)
            if v > 0: s.sell(k, v, t)
        return s.cash

def simulate(P, wfn, start='2015-01-31', end=None, freq='monthly', band=0.0, contrib=None):
    """wfn(t) -> target weights from data up to month t. freq: monthly | april (yearly in April) | band.
    contrib: None (lump sum Rs 10 L) or function(month index from start) -> rupees added that month."""
    i0 = int(np.searchsorted(P.index, pd.Timestamp(start))); i1 = len(P) if end is None else int(np.searchsorted(P.index, pd.Timestamp(end), 'right'))
    po = Port(P); po.cash = 1_000_000.0 if contrib is None else 0.0
    vals = []; flows = []
    for t in range(i0, i1):
        add = 0.0 if contrib is None else contrib(t - i0)
        po.cash += add; flows.append(add)
        w = wfn(t)
        if t == i0 or freq == 'monthly': po.rebalance(w, t, band)
        elif freq == 'april' and P.index[t].month == 3: po.rebalance(w, t, band)
        else: po.invest_cash(w, t)
        vals.append(po.total(t))
    v = pd.Series(vals, index=P.index[i0:i1])
    fin = po.liquidate(i1 - 1)
    return v, fin, po.taxpaid, pd.Series(flows, index=v.index), po.turn

def stats_lump(v, fin):
    yrs = (v.index[-1] - v.index[0]).days / 365.25 + 1 / 12
    cagr = (fin / 1_000_000) ** (1 / yrs) - 1
    dd = (v / v.cummax() - 1).min()
    r = v.pct_change().dropna(); vol = r.std() * math.sqrt(12)
    y = v.resample('YE').last(); y = pd.concat([pd.Series([1_000_000.0], index=[v.index[0] - pd.offsets.MonthEnd(1)]), y]).pct_change().dropna()
    return {'cagr': cagr, 'maxdd': dd, 'vol': vol, 'worst_year': y.min(), 'calmar': cagr / abs(dd) if dd < 0 else np.nan}

def xirr(flows, dates, final):
    cf = list(-flows.values) + [final]; ds = list(dates) + [dates[-1]]
    t = np.array([(d - ds[0]).days / 365.25 for d in ds])
    lo, hi = -0.9, 1.0
    f = lambda r: sum(c / (1 + r) ** tt for c, tt in zip(cf, t))
    for _ in range(100):
        mid = (lo + hi) / 2
        if f(mid) > 0: lo = mid
        else: hi = mid
    return mid

# ---------------------------------------------------------------- strategies
def main():
    t0 = time.time()
    P, br = build()
    log('assets', list(P.columns), 'from', P.index[0].date(), 'to', P.index[-1].date())
    P.to_csv(os.path.join(RES, 'wealth_assets_monthly.csv'))
    R = P.pct_change()
    def mom(k, t, n): return P[k].iloc[t] / P[k].iloc[t - n] - 1
    def sma_ok(k, t, n=10): return P[k].iloc[t] >= P[k].iloc[t - n + 1:t + 1].mean()
    def vol(k, t, n=12): return R[k].iloc[t - n + 1:t + 1].std() * math.sqrt(12)

    CORE_PLAN = {'MID': .33, 'SMALL': .16, 'FLEXI': .35, 'US': .09, 'DEBT': .07}  # his SIP plan v3 (1.1 L/month)
    def mix(*parts):
        out = {}
        for wgt, d in parts:
            for k, x in d.items(): out[k] = out.get(k, 0) + wgt * x
        return out
    CORE_G = mix((.85, {'MID': .33 / .93, 'SMALL': .16 / .93, 'FLEXI': .35 / .93, 'US': .09 / .93}), (.10, {'GOLD': 1}), (.05, {'DEBT': 1}))
    S = {}
    S['A NIFTY 50 index fund only'] = (lambda t: {'N50': 1}, 'april', 0)
    S['B Your SIP fund plan (static, yearly rebalance)'] = (lambda t: CORE_PLAN, 'april', .05)
    S['C SIP plan with 10% gold'] = (lambda t: CORE_G, 'april', .05)
    S['D MID 10 only (100%)'] = (lambda t: {'MID10': 1}, 'april', 0)
    for x in [20, 30, 40, 50]:
        S[f'E Fund plan + gold, with {x}% in MID 10'] = (lambda t, x=x: mix((1 - x / 100, CORE_G), (x / 100, {'MID10': 1})), 'april', .05)
    # trend-following (Faber 10-month) on each fund sleeve; a sleeve below its 10-month average sits in the liquid fund
    def trend(base, n=10, safe='LIQ'):
        def f(t):
            w = {}
            for k, x in base.items():
                kk = k if (k in ('MID10', 'DEBT', 'LIQ') or sma_ok(k, t, n)) else safe
                w[kk] = w.get(kk, 0) + x
            return w
        return f
    for n in [8, 10, 12]:
        S[f'F 70/30 + trend filter on fund sleeves ({n}-month avg)'] = (trend(mix((.7, CORE_G), (.3, {'MID10': 1})), n), 'monthly', .0)
    # dual momentum rotation across asset classes: hold the 2 best of 5 by n-month return if they beat the liquid fund
    def rotate(n, top=2, uni=('N50', 'MID', 'SMALL', 'US', 'GOLD')):
        def f(t):
            sc = {k: mom(k, t, n) for k in uni}; cash = mom('LIQ', t, n)
            best = sorted(sc, key=sc.get, reverse=True)[:top]
            w = {}
            for k in best:
                kk = k if sc[k] > cash else 'LIQ'; w[kk] = w.get(kk, 0) + 1 / top
            return w
        return f
    for n in [6, 9, 12]:
        S[f'G Asset rotation: best 2 of India L/M/S, US, gold ({n}-month)'] = (rotate(n), 'monthly', 0)
    for n in [6, 12]:
        S[f'H 30% MID 10 + 70% asset rotation ({n}-month)'] = (lambda t, n=n: mix((.7, rotate(n)(t)), (.3, {'MID10': 1})), 'monthly', 0)
    # risk parity (inverse 12-month volatility) across India equity, US, gold, debt
    def rp(uni=('FLEXI', 'MID', 'US', 'GOLD', 'DEBT')):
        def f(t):
            iv = {k: 1 / max(vol(k, t), .02) for k in uni}; s = sum(iv.values()); return {k: x / s for k, x in iv.items()}
        return f
    S['I Risk parity: India flexi+mid, US, gold, debt'] = (rp(), 'monthly', .05)
    S['J 30% MID 10 + 70% risk parity'] = (lambda t: mix((.7, rp()(t)), (.3, {'MID10': 1})), 'monthly', .05)
    # volatility targeting on the 70/30 mix: scale to 14%/yr using last 6 months, rest in liquid fund
    base73 = mix((.7, CORE_G), (.3, {'MID10': 1}))
    def vt(target=.14, n=6):
        def f(t):
            r = sum(R[k].iloc[t - n + 1:t + 1] * x for k, x in base73.items()); v = r.std() * math.sqrt(12)
            s = min(1.0, target / v) if v > 0 else 1.0
            w = {k: x * s for k, x in base73.items()}; w['LIQ'] = w.get('LIQ', 0) + 1 - s; return w
        return f
    S['K 70/30 + volatility target 14%'] = (vt(), 'monthly', .05)
    # breadth rule on the fund core: % of top-500 stocks above 200-DMA < 40 -> equity funds halved into gold (same rule as MID 10)
    def breadth_core(t):
        b = br.iloc[t]; w = dict(base73)
        if pd.notna(b) and b < 40:
            for k in ('MID', 'SMALL', 'FLEXI'):
                w['GOLD'] = w.get('GOLD', 0) + w[k] / 2; w[k] /= 2
        return w
    S['L 70/30 + breadth rule on fund core (into gold)'] = (breadth_core, 'monthly', .0)
    S['M 70/30 rebalanced only on 10-pt drift'] = (lambda t: base73, 'monthly', .10)
    S['N 60% MID 10 / 25% India funds / 15% gold'] = (lambda t: {'MID10': .6, 'FLEXI': .1, 'MID': .1, 'SMALL': .05, 'GOLD': .15}, 'april', .05)
    S['O 40% MID 10 / 35% funds / 10% US / 15% gold'] = (lambda t: {'MID10': .4, 'FLEXI': .15, 'MID': .12, 'SMALL': .08, 'US': .10, 'GOLD': .15}, 'april', .05)
    S['P 40/35/10/15 + silver 5% (from gold)'] = (lambda t: {'MID10': .4, 'FLEXI': .15, 'MID': .12, 'SMALL': .08, 'US': .10, 'GOLD': .10, 'SILVER': .05}, 'april', .05)

    S['Q 40% MID 10 / 30% funds / 10% US / 15% gold / 5% debt'] = (lambda t: {'MID10': .4, 'FLEXI': .12, 'MID': .12, 'SMALL': .06, 'US': .10, 'GOLD': .15, 'DEBT': .05}, 'april', .05)
    # DRY POWDER (PARESH 5 Dec): keep a reserve in the liquid fund, deploy it in thirds when NIFTY 50 is 10/20/30% below its
    # all-time high (month-end), rebuild the reserve once NIFTY makes a new high. Deterministic from the price path.
    PLAN_O = {'MID10': .4, 'FLEXI': .15, 'MID': .12, 'SMALL': .08, 'US': .10, 'GOLD': .15}
    n50 = P['N50']; n50dd = n50 / n50.cummax() - 1
    def tiers(t, levels):
        i = t
        while i > 0 and n50dd.iloc[i] < 0: i -= 1      # back to the last all-time high
        worst = n50dd.iloc[i:t + 1].min()
        if n50dd.iloc[t] >= 0: return 0.0
        return sum(1 for l in levels if worst <= -l) / len(levels)
    def drypow(res, levels, base=PLAN_O, eq=('MID10', 'FLEXI', 'MID', 'SMALL')):
        def f(t):
            dep = tiers(t, levels) * res; w = {k: x * (1 - res) for k, x in base.items()}
            es = sum(base[k] for k in eq)
            for k in eq: w[k] += dep * base[k] / es
            w['LIQ'] = res - dep; return w
        return f
    S['DP0 Plan O checked monthly (5-pt band), for comparison'] = (lambda t: PLAN_O, 'monthly', .05)
    S['DP1 10% reserve, deploy at NIFTY -10/-20/-30%'] = (drypow(.10, (.10, .20, .30)), 'monthly', .03)
    S['DP2 15% reserve, deploy at NIFTY -10/-20/-30%'] = (drypow(.15, (.10, .20, .30)), 'monthly', .03)
    S['DP3 20% reserve, deploy at NIFTY -10/-20/-30%'] = (drypow(.20, (.10, .20, .30)), 'monthly', .03)
    S['DP4 15% reserve, deploy all at NIFTY -20%'] = (drypow(.15, (.20,)), 'monthly', .03)
    S['DP5 15% reserve, deploy at NIFTY -5/-10/-15%'] = (drypow(.15, (.05, .10, .15)), 'monthly', .03)
    # gold as the dry powder: no cash; when NIFTY is 20% below its high, half the gold moves into equity until a new high
    def goldpow(t):
        w = dict(PLAN_O)
        if tiers(t, (.20,)) > 0:
            w['GOLD'] = .075
            for k in ('MID10', 'FLEXI', 'MID', 'SMALL'): w[k] += .075 * PLAN_O[k] / .75
        return w
    S['DP6 No cash; half the gold into equity at NIFTY -20%'] = (goldpow, 'monthly', .03)
    def combo(res, levels):
        def f(t):
            base = goldpow(t); return drypow(res, levels, base=base)(t)
        return f
    S['DP7 Both: 5% cash at -10/-20/-30% + half gold at -20%'] = (combo(.05, (.10, .20, .30)), 'monthly', .03)
    S['DP8 Both: 10% cash at -10/-20/-30% + half gold at -20%'] = (combo(.10, (.10, .20, .30)), 'monthly', .03)
    S['DP9 Both: 10% cash all at -20% + half gold at -20%'] = (combo(.10, (.20,)), 'monthly', .03)
    if os.environ.get('WEALTH_ONLY'): S = {k: v for k, v in S.items() if re.match(os.environ['WEALTH_ONLY'], k)}
    for nm in list(S):
        if nm.startswith(('D ', 'E Fund plan + gold, with 30', 'O ', 'Q ', 'N ')):
            f, fr, bd = S[nm]
            S['STRESS (MID 10 -8 pts/yr) ' + nm] = (lambda t, f=f: {('MID10H' if k == 'MID10' else k): x for k, x in f(t).items()}, fr, bd)
    rows = []; navs = {}
    TAG = os.environ.get('TAG', '')
    windows = [('full', '2015-01-31', None), ('2015-20', '2015-01-31', '2020-12-31'), ('2021-now', '2020-12-31', None)]
    for name, (f, fr, band) in S.items():
        r = {'strategy': name}
        for wn, a, b in windows:
            v, fin, tax, _, turn = simulate(P, f, a, b, fr, band)
            st = stats_lump(v, fin)
            if wn == 'full':
                r.update(st); r['tax_on_10L'] = tax; r['turnover_x'] = turn / 1e6 / ((v.index[-1] - v.index[0]).days / 365.25); navs[name] = v
            else: r['cagr_' + wn] = st['cagr']; r['dd_' + wn] = st['maxdd']
        # rolling 5-year start dates (every 6 months)
        c5 = []
        for a in pd.date_range('2015-01-31', P.index[-1] - pd.DateOffset(years=5), freq='6ME'):
            v, fin, *_ = simulate(P, f, a, a + pd.DateOffset(years=5), fr, band); c5.append(stats_lump(v, fin)['cagr'])
        r['worst_5y'] = min(c5); r['median_5y'] = float(np.median(c5))
        # SIP mode: Rs 1.1 L/month from Jan 2015, +5% each year, rebalanced the same way
        v, fin, tax, fl, _ = simulate(P, f, '2015-01-31', None, fr, band, contrib=lambda i: 110000 * 1.05 ** (i // 12))
        r['sip_xirr'] = xirr(fl, v.index, fin); r['sip_final_cr'] = fin / 1e7; r['sip_paid_cr'] = fl.sum() / 1e7
        rows.append(r); log(name, f"{r['cagr']*100:.1f}%", f'{time.time()-t0:.0f}s')
    T = pd.DataFrame(rows); T.to_csv(os.path.join(RES, f'wealth_summary{TAG}.csv'), index=False)
    pd.DataFrame(navs).to_csv(os.path.join(RES, f'wealth_navs{TAG}.csv'))
    # simple asset stats
    arows = []
    for k in P.columns:
        s = P[k][P.index >= '2014-12-31'].dropna()
        if len(s) < 24: continue
        yrs = (s.index[-1] - s.index[0]).days / 365.25
        arows.append({'asset': k, 'from': s.index[0].date(), 'cagr_pre_tax': (s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1,
                      'maxdd_monthly': (s / s.cummax() - 1).min(), 'vol': s.pct_change().std() * math.sqrt(12)})
    AS = pd.DataFrame(arows)
    C = P[[k for k in P.columns]].pct_change()[P.index >= '2015-01-31'].corr().round(2)
    p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
    L = [f'# Whole-wealth allocation backtest ({P.index[0].date()} data, trading Jan 2015 to {P.index[-1].date()}, monthly, after tax at today\'s rules)', '',
         'Lump sum Rs 10 L; end value after selling everything and paying tax. Max fall is month-end (daily falls are deeper).', '',
         '| Strategy | %/yr after tax | 2015-20 | 2021-now | worst fall | worst year | vol | worst 5-yr start | median 5-yr | SIP XIRR | SIP end Rs Cr | turnover x/yr |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|']
    L += [f"| {r.strategy} | {p(r.cagr)} | {p(r['cagr_2015-20'])} | {p(r['cagr_2021-now'])} | {p(r.maxdd)} | {p(r.worst_year)} | {p(r.vol)} | {p(r.worst_5y)} | {p(r.median_5y)} | {p(r.sip_xirr)} | {r.sip_final_cr:.2f} | {r.turnover_x:.2f} |"
          for _, r in T.iterrows()]
    L += ['', '## Assets (pre-tax, Jan 2015 to now)', '', '| asset | from | %/yr | worst monthly fall | vol |', '|---|---|---|---|---|']
    L += [f"| {r.asset} | {r['from']} | {p(r.cagr_pre_tax)} | {p(r.maxdd_monthly)} | {p(r.vol)} |" for _, r in AS.iterrows()]
    L += ['', '## Monthly return correlations', '', '```\n' + C.to_string() + '\n```']
    try: L += ['', '## Sources', '', '```', open(os.path.join(RES, 'wealth_sources.json')).read(), '```']
    except Exception: pass
    open(os.path.join(RES, f'wealth_summary{TAG}.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))

if __name__ == '__main__':
    main()
