"""Shared pieces for the 17 Dec 2026 research batch (r17_fund.py, r17_long.py). Research only: nothing here touches the live engine.

make_sim(): the live MID 10 machinery from stop_bt.simulate (weekly SuperTrend(10,3) exit at Friday close, 25% re-weight band,
keep 2N, 0.3%/side, after tax, delisted stocks sold at last price) plus optional extras:
  FIX    fixed stop from the entry price, checked on the close (7% / 10% tests)
  UPL/DNL upper / lower circuit-locked days: no buy on a locked-up day (bought the next day it trades free), no sale on a
         locked-down day (sold the next day it trades free)
  BLOCKF(d) -> set of columns not to BUY on signal day d (holdings stay; the next-ranked stock comes in)
  HREC   dict to record every day's position values (for the combined-holdings cap check)
"""
import os, re, sys, inspect
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb


def supertrend_down(A, H, Lo):
    dates = A.index; nD, nS = A.shape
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
    ST = np.zeros((nD, nS), bool); ST[last_day.to_numpy()] = ~up
    return ST, last_day.to_numpy()


def circuit_locks(A, H, Lo):
    """Close at the day's high (low) and the day's move sits on an NSE price band (2/5/10/20%) -> locked up (down)."""
    C = A.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
    prev = A.ffill(limit=5).shift(1).to_numpy()
    with np.errstate(invalid='ignore', divide='ignore'):
        r = C / prev - 1
        onb = lambda x: np.zeros_like(x, bool) | np.any([np.abs(x - b) < 0.0035 for b in (0.02, 0.05, 0.10, 0.20)], axis=0)
        up = (C >= Hx * 0.9995) & onb(r) & (r > 0)
        dn = (C <= Lx * 1.0005) & onb(-r) & (r < 0)
    return np.nan_to_num(up, nan=0).astype(bool), np.nan_to_num(dn, nan=0).astype(bool)


SRC = inspect.getsource(sb.simulate)
REPL = [
    ('if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)',
     'if d > start and cash > 0: cash *= GROW[d]\n'
     '        if RETRY:\n'
     '            rj = RETRY[:]; RETRY.clear()\n'
     '            for j_, a_ in rj:\n'
     '                if j_ not in pos: buy(j_, a_, d)'),
    ('    blocked = set(); last_px = {}; stale = {}', '    blocked = set(); last_px = {}; stale = {}; DEFER = set(); RETRY = []'),
    ('        px = Cx[d, j]\n        if not (px > 0) or amt <= 0: return',
     '        px = Cx[d, j]\n        if not (px > 0) or amt <= 0: return\n        if UPL is not None and UPL[d, j]: RETRY.append((j, amt)); return'),
    ("if stop[0] == 'trail' and cl <= lvl:", "if STDOWN[d, j] or (j in DEFER) or (FIX and cl <= p['entry'] * (1 - FIX)):"),
    ("                    amt_before = cash; sell(j, cl, d, 'stop'); blocked.add(j)",
     "                    if DNL is not None and DNL[d, j]: DEFER.add(j); continue\n"
     "                    DEFER.discard(j); amt_before = cash; sell(j, cl, d, 'stop'); blocked.add(j)"),
    ("                    px = Cx[d, j] if Cx[d, j] > 0 else last_px.get(j, 0); sell(j, px, d, 'rebal')",
     "                    if DNL is not None and DNL[d, j]: DEFER.add(j); continue\n"
     "                    px = Cx[d, j] if Cx[d, j] > 0 else last_px.get(j, 0); sell(j, px, d, 'rebal')"),
    ("        nav[d] = cash + sum(",
     "        if HREC is not None: HREC[d] = {j: p['u'] * (Cx[d, j] if Cx[d, j] > 0 else last_px.get(j, 0)) for j, p in pos.items()}\n"
     "        nav[d] = cash + sum("),
    ('            target = (kept + [j for j in r if j not in kept])[:N]',
     '            bl = BLOCKF(d) if BLOCKF is not None else ()\n'
     '            target = (kept + [j for j in r if j not in kept and j not in bl])[:N]'),
    ('keep = 2 * N;', 'keep = KEEP;'),
    ('if cur > goal * 1.02 and j in pos:', 'if cur > goal * 1.25 and j in pos:'),
    ('if goal > cur * 1.02 + 1:', 'if goal > cur * 1.25 + 1:'),
]
for a, b in REPL:
    assert a in SRC, a
    SRC = SRC.replace(a, b)


def make_sim(GROW, STDOWN, keep, FIX=0.0, UPL=None, DNL=None, BLOCKF=None, HREC=None):
    ns = dict(sb.__dict__)
    ns.update(GROW=GROW, STDOWN=STDOWN, KEEP=keep, FIX=FIX, UPL=UPL, DNL=DNL, BLOCKF=BLOCKF, HREC=HREC)
    exec(SRC, ns)
    return ns['simulate']


def gold_series(dates, path):
    """GOLDBEES (2009+) spliced with COMEX gold x USDINR before it; cached at path."""
    if not os.path.exists(path):
        import yfinance as yf
        dl = lambda t: (lambda s: s.set_axis(pd.to_datetime(s.index).tz_localize(None)))(yf.download(t, start='2000-01-01', auto_adjust=True, progress=False)['Close'].squeeze().dropna())
        g = dl('GC=F'); x = dl('INR=X'); syn = (g * x.reindex(g.index).ffill()).dropna()
        try:
            gb = dl('GOLDBEES.NS')
            if len(gb) > 1000:
                k = gb.index[0] + pd.Timedelta(days=30); s0 = syn[syn.index <= k].iloc[-1]; b0 = gb[gb.index >= k].iloc[0]
                syn = pd.concat([syn[syn.index < k] * b0 / s0, gb[gb.index >= k]])
        except Exception as e: print('goldbees fail', e)
        syn.name = 'gold'; syn.to_frame().to_csv(path)
    G = pd.read_csv(path, index_col=0, parse_dates=True)['gold']
    G = G[~G.index.duplicated()].reindex(G.index.union(dates)).ffill().reindex(dates)
    return G


def part_cagr(nav, a, b):
    s = nav[(nav.index >= pd.Timestamp(a)) & (nav.index < pd.Timestamp(b))]
    if len(s) < 50: return np.nan
    return (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1


def year_ret(nav, y):
    s = nav[nav.index.year == y]
    p = nav[nav.index.year < y]
    if len(s) < 20: return np.nan
    base = p.iloc[-1] if len(p) else s.iloc[0]
    return s.iloc[-1] / base - 1


def fmt(x, k=1):
    return '' if x is None or (isinstance(x, float) and not np.isfinite(x)) else f'{100 * x:.{k}f}'
