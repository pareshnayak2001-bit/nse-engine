#!/usr/bin/env python3
"""🏹 NITIN 9 — a swing-trading PAPER book in the style of Nitin R (@finallynitin). Never touches MID 10 / GROWTH 10.

9 Dec 2026, PARESH: "make a paper trade system based on this logic, stocks from Nitin style, less than 10 stocks", then
"rather optimise your numbers, make it best". Nitin's open book (1 Dec 2026: BBOX, DIVISLAB, RAYMOND, INDOMIM, ANGELONE,
VEDPOWER) shows the style: tight-base (VCP) breakouts and entries a few days AFTER a results-day jump, in strong sectors,
with a tight stop at the setup low, small risk per trade, the stop moved to breakeven quickly, one add to winners and a
re-entry if stopped out while the set-up is still fine. Held days to weeks. No leverage here (max 100% invested).

Two set-ups (end of day; buy-stop at the pivot the next session, skipped if it opens more than 4% above it):
  🎯 TIGHT  the Manas-style tight base from tight_setups.scan (leader RS 80+, uptrend, near the high, 5-day range <= 7%,
           quiet volume); pivot = 5-day high, stop = 5-day low.
  📣 GAP+   "delayed results reaction": a big up day on very heavy volume (results or big news; the price/volume proxy is
           used because years of results dates are not available for the backtest) 3-15 sessions ago, every low since
           then above that day's low (the gap holds), price above the 50-day average, RS 70+, close within 5% of the
           high since the jump. Pivot = highest high since the jump, stop = 5-day low.
Filters: stop distance at most STOPMAX; the stock's industry group (state/stock_groups.csv) in the strongest part of the
market by median RS (SECTOR = minimum percentile rank, 0 = off).
Managing a trade (manage): stop first (gap below = sold at the open); stop to breakeven once the high reaches +BE R;
one add of half the first size on a close at +PYR R above the 10-day EMA; exit on a close below the trailing average
(EXIT); time stop if not +1R after TSTOP sessions. After a stop-out the stock can be bought again on a fresh set-up after
COOL sessions (0 = straight away).
The numbers in P were picked by backtest/nitin_bt.py (choose on 2015-20, check on 2021-23, final test 2024-now).
Outputs: state/nitin_paper.json (book), state/nitin_setups.csv (tonight's set-ups), Telegram portfolio bot alerts.
"""
import os, json, numpy as np, pandas as pd
import tight_setups as T

# Picked by backtest/nitin_bt.py (see backtest/results/nitin_summary.md). PLAIN = the untuned Nitin-style starting point.
PLAIN = dict(setups='both', ep='loose', sector=0.6, stopmax=0.08, risk=0.005, maxpos=9, mw=0.20, be=1.0, pyr=1.5, exit='ma20', tstop=0, cool=0)
P = dict(PLAIN)
try:      # the tuned numbers from the backtest, once it has run
    _J = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backtest', 'results', 'nitin_bt.json')))
    P.update({k: v for k, v in (_J.get('best_params') or {}).items() if k in PLAIN})
except Exception: pass
CAPITAL, COST, GAP_SKIP = 1_000_000, 0.002, 1.04
EP_CFG = {'loose': dict(gap=0.04, vol=2.5), 'strict': dict(gap=0.06, vol=3.0)}
START = '2026-11-30'          # paper book replays from 1 Dec 2026 (first session after this date)


def sector_pct(rs, liq, grp):
    """Per day, each stock's industry-group strength: percentile rank (0-1) of the group's median RS among groups with 4+
    liquid stocks. NaN = group unknown or too small (treated as passing)."""
    g = pd.Series(grp).reindex(rs.columns)
    R = rs.where(liq)
    med = R.T.groupby(g).median().T; cnt = R.notna().T.groupby(g).sum().T
    pct = med.where(cnt >= 4).rank(axis=1, pct=True)
    out = pd.DataFrame(np.nan, index=rs.index, columns=rs.columns)
    for gname in pct.columns:
        cols = g.index[g == gname]
        if len(cols): out[cols] = np.repeat(pct[gname].to_numpy()[:, None], len(cols), axis=1)
    return out


def ep_scan(C, H, L, TV, rs, s50, gap, vol):
    """📣 GAP+ set-up per day: returns (setup, pivot, stop, days since the jump)."""
    Cf = C.ffill(limit=5)
    adv = TV.rolling(20, min_periods=15).median()
    liq = (adv >= T.MIN_CR * 1e7) & (Cf >= T.MIN_PX)
    rng = (H - L).replace(0, np.nan)
    ev = liq & (Cf / Cf.shift(1) - 1 >= gap) & (TV >= vol * TV.rolling(50, min_periods=40).mean().shift(1)) & ((Cf - L) / rng >= 0.5)
    ev = ev.fillna(False)
    S = pd.DataFrame(False, index=C.index, columns=C.columns); PV = pd.DataFrame(np.nan, index=C.index, columns=C.columns)
    ST = PV.copy(); K = PV.copy()
    lo5 = L.rolling(5, min_periods=3).min()
    base = liq & (Cf > s50) & (rs >= 70)
    for k in range(15, 2, -1):      # nearest jump wins (written last)
        e = ev.shift(k, fill_value=False)
        hold = L.rolling(k, min_periods=k).min() >= L.shift(k)
        piv = H.rolling(k + 1, min_periods=k + 1).max() * 1.001
        stp = lo5 * 0.999
        ok = e & hold & base & (Cf >= 0.95 * piv) & (piv / stp - 1 >= 0.015) & (piv / stp - 1 <= 0.12)
        ok = ok.fillna(False)
        S = S | ok; PV = PV.mask(ok, piv); ST = ST.mask(ok, stp); K = K.mask(ok, k)
    return S, PV, ST, K


def signals(C, H, L, TV, grp, last_only=False):
    """All inputs the book needs, as DataFrames (shared by the evening run and the backtest)."""
    Cf = C.ffill(limit=5); H = H.reindex_like(C).fillna(Cf); L = L.reindex_like(C).fillna(Cf); TV = TV.reindex_like(C).fillna(0)
    S = T.scan(C, H, L, TV, last_only=last_only)
    adv = TV.rolling(20, min_periods=15).median()
    out = dict(t_setup=S['setup'].fillna(False), t_pivot=S['pivot'], t_stop=S['stop'], rs=S['rs'], s20=S['s20'], s50=S['s50'], e10=S['e10'],
               e21=Cf.ewm(span=21, adjust=False, min_periods=21).mean())
    for name, cfg in EP_CFG.items():
        s, pv, st, k = ep_scan(C, H, L, TV, S['rs'], S['s50'], **cfg)
        out[f'ep_{name}'] = s; out[f'ep_{name}_pivot'] = pv; out[f'ep_{name}_stop'] = st; out[f'ep_{name}_k'] = k
    out['sector'] = sector_pct(S['rs'], (adv >= 1e7) & (Cf >= 20), grp)
    return out


def combine(X, p):
    """Numpy arrays for one parameter set: setup (bool), pivot, stop, typ (1 tight, 2 gap+)."""
    tp, ts = X['t_pivot'].to_numpy(), X['t_stop'].to_numpy()
    ep, epv, est = X[f"ep_{p['ep']}"].to_numpy(), X[f"ep_{p['ep']}_pivot"].to_numpy(), X[f"ep_{p['ep']}_stop"].to_numpy()
    with np.errstate(invalid='ignore', divide='ignore'):
        tr, er = tp / ts - 1, epv / est - 1
        t_ok = X['t_setup'].to_numpy() & (tr <= p['stopmax']) if p['setups'] in ('both', 'tight') else np.zeros(tp.shape, bool)
        e_ok = ep & (er <= p['stopmax']) if p['setups'] in ('both', 'ep') else np.zeros(tp.shape, bool)
        if p['sector'] > 0:
            sp = X['sector'].to_numpy(); sec = ~(sp < p['sector'])     # NaN (unknown group) passes
            t_ok &= sec; e_ok &= sec
        use_e = e_ok & (~t_ok | (er < tr))
    setup = t_ok | e_ok
    piv = np.where(use_e, epv, tp); stp = np.where(use_e, est, ts); typ = np.where(use_e, 2, 1) * setup
    return setup, piv, stp, typ


def new_book(start=START):
    return {'start': start, 'cash': float(CAPITAL), 'pos': {}, 'closed': [], 'cool': {}, 'gains': 0.0, 'done': None, 'events': []}


def step(B, i, d, cols, A, p):
    """One session for book B (dict) on day index i. A = dict of numpy arrays C, O, H, L, s20, s50, e10, e21, setup, pivot,
    stop, typ, rs. Writes events to B['events'] (date, symbol, action, price, note) for alerts and the app."""
    C, O, H, L = A['C'], A['O'], A['H'], A['L']; ds = str(pd.Timestamp(d).date())
    ci = A['ci']
    def ev(s, act, px, note=''):
        if not A.get('noev'): B['events'].append([ds, s, act, round(float(px), 2), note])
    def close_pos(s, ps, px, why):
        B['cash'] += ps['qty'] * px * (1 - COST)
        pnl = ps['qty'] * px * (1 - COST) - ps['cost']; B['gains'] += pnl
        r = (px - ps['entry']) / ps['r']
        B['closed'].append({'symbol': s, 'type': ps['type'], 'in': ps['date'], 'entry': round(ps['entry'], 2), 'out': ds, 'exit': round(float(px), 2),
                            'why': why, 'pnl': round(float(pnl)), 'r': round(float(r), 2), 'days': ps['days'], 'added': ps['added']})
        if why.startswith('stop') or why == 'breakeven': B['cool'][s] = ds
        ev(s, 'EXIT', px, f"{why}, {r:+.1f}R, ₹{pnl:,.0f}"); del B['pos'][s]
    # 1) manage open positions
    for s, ps in list(B['pos'].items()):
        j = ci.get(s)
        if j is None or not np.isfinite(H[i, j]):
            ps['stale'] = ps.get('stale', 0) + 1
            if ps['stale'] >= 10: close_pos(s, ps, ps['last'], 'no prices')
            continue
        ps['stale'] = 0; ps['days'] += 1
        o = O[i, j] if np.isfinite(O[i, j]) else C[i - 1, j]; h, l, c = H[i, j], L[i, j], C[i, j]; ps['last'] = float(c)
        st = ps['stop']; e0, R = ps['entry'], ps['r']
        if o <= st: close_pos(s, ps, o, 'breakeven' if ps['be'] and st >= e0 else 'stop (gap)'); continue
        if l <= st: close_pos(s, ps, st, 'breakeven' if ps['be'] and st >= e0 else 'stop'); continue
        ps['peak'] = max(ps['peak'], float(h))
        if p['be'] and not ps['be'] and ps['peak'] >= e0 + p['be'] * R:
            ps['be'] = True; ps['stop'] = max(st, e0 * (1 + 2 * COST)); ev(s, 'STOP→BE', ps['stop'], f"+{p['be']:g}R reached")
        x = p['exit']
        if x == 'ma20' and ps['days'] >= 3 and c < A['s20'][i, j]: close_pos(s, ps, c, 'close < 20-day avg'); continue
        if x == 'e21' and ps['days'] >= 3 and c < A['e21'][i, j]: close_pos(s, ps, c, 'close < 21-day EMA'); continue
        if x == 'ma50' and ps['days'] >= 3 and c < A['s50'][i, j]: close_pos(s, ps, c, 'close < 50-day avg'); continue
        if x == 'e10' and ps['peak'] >= e0 + 2 * R and c < A['e10'][i, j]: close_pos(s, ps, c, 'close < 10-day EMA'); continue
        if p['tstop'] and ps['days'] >= p['tstop'] and ps['peak'] < e0 + R: close_pos(s, ps, c, f"not working after {p['tstop']} days"); continue
        if p['pyr'] and not ps['added'] and c >= e0 + p['pyr'] * R and c > A['e10'][i, j]:
            eq = equity(B, i, A)
            q = int(min(ps['qty0'] * 0.5, max(0, eq * p['mw'] - ps['qty'] * c) / c, B['cash'] / (c * (1 + COST))))
            if q > 0:
                B['cash'] -= q * c * (1 + COST); ps['cost'] += q * c * (1 + COST); ps['qty'] += q; ps['added'] = True
                ps['stop'] = max(ps['stop'], e0 * (1 + 2 * COST)); ps['be'] = True
                ev(s, 'ADD', c, f"+{q} shares at +{(c - e0) / R:.1f}R, stop now ₹{ps['stop']:.2f}")
    # 2) new entries: yesterday's set-ups whose pivot traded today
    if len(B['pos']) >= p['maxpos']: return
    js = np.where(A['setup'][i - 1])[0]
    cand = sorted((-(A['rs'][i - 1, j] if np.isfinite(A['rs'][i - 1, j]) else 0), j) for j in js
                  if cols[j] not in B['pos'] and np.isfinite(H[i, j]) and H[i, j] >= A['pivot'][i - 1, j] and cooled(B, cols[j], i, A, p))
    if not cand: return
    eq = equity(B, i, A)
    for _, j in cand:
        if len(B['pos']) >= p['maxpos']: break
        s = cols[j]; pv, sp = float(A['pivot'][i - 1, j]), float(A['stop'][i - 1, j]); o = O[i, j] if np.isfinite(O[i, j]) else pv
        if o > pv * GAP_SKIP: continue
        ent = max(pv, float(o)); r = ent - sp
        if r <= 0: continue
        qty = int(min(eq * p['risk'] / r, eq * p['mw'] / ent, B['cash'] / (ent * (1 + COST))))
        if qty <= 0: continue
        typ = 'TIGHT' if A['typ'][i - 1, j] == 1 else 'GAP+'
        B['cash'] -= qty * ent * (1 + COST)
        ps = {'date': ds, 'type': typ, 'entry': ent, 'stop': sp, 'stop0': sp, 'r': r, 'qty': qty, 'qty0': qty, 'cost': qty * ent * (1 + COST),
              'peak': float(H[i, j]), 'days': 0, 'be': False, 'added': False, 'last': float(C[i, j])}
        B['pos'][s] = ps
        ev(s, 'BUY', ent, f"{typ}, stop ₹{sp:.2f} ({100 * r / ent:.1f}% risk), {qty} shares")
        if L[i, j] <= sp: close_pos(s, ps, sp, 'stop (same day)')


def cooled(B, s, i, A, p):
    """True if the stock may be bought again (COOL sessions after its last stop-out)."""
    d = B['cool'].get(s)
    if not d or not p['cool']: return True
    return i - int(np.searchsorted(A['dates'], np.datetime64(d))) >= p['cool']


def equity(B, i, A):
    C, ci = A['C'], A['ci']
    return B['cash'] + sum(ps['qty'] * (C[i, ci[s]] if s in ci and np.isfinite(C[i, ci[s]]) else ps['last']) for s, ps in B['pos'].items())


def arrays(C, O, H, L, X, p):
    Cf = C.ffill(limit=5)
    setup, piv, stp, typ = combine(X, p)
    return dict(C=Cf.to_numpy(), O=O.reindex_like(C).to_numpy(), H=H.reindex_like(C).to_numpy(), L=L.reindex_like(C).to_numpy(),
                s20=X['s20'].to_numpy(), s50=X['s50'].to_numpy(), e10=X['e10'].to_numpy(), e21=X['e21'].to_numpy(), rs=X['rs'].to_numpy(),
                setup=setup, pivot=piv, stop=stp, typ=typ, dates=C.index.values, ci={s: k for k, s in enumerate(C.columns)})


# ───────────────────────── live: evening run ─────────────────────────
def groups():
    import core
    try: return pd.read_csv(core.paper_path('stock_groups.csv')).set_index('symbol')['grp'].to_dict()
    except Exception: return {}


def main():
    import core, outputs
    c = core.cfg(); core.setup_logging(c, 'nitin_book')
    O = core.build_ohlv(c, cal_days=420)
    C, H, L, V = O['Close'], O['High'], O['Low'], O['Volume']
    TV = (C * V.reindex_like(C)).fillna(0); Op = O.get('Open', C)
    if len(C) < 260: core.log.warning('nitin: only %d days', len(C)); return
    t = C.index[-1]
    X = signals(C, H, L, TV, groups())
    cols = list(C.columns)
    pth = core.paper_path('nitin_paper.json')
    B = json.load(open(pth)) if os.path.exists(pth) else new_book()
    B.setdefault('params', P)
    A = arrays(C, Op, H, L, X, B['params'])      # the book keeps the numbers it started with
    for s, ps in B['pos'].items(): core.adjust_position(ps, s, t)
    replay(B, C, A, cols)
    D = summarise(B, C, A, X, cols)
    D.to_csv(core.paper_path('nitin_setups.csv'), index=False)
    B['events'] = B['events'][-400:]
    try:      # daily value vs NIFTY 500 for the app's chart
        I = core.load_index(c)['NIFTY500'].dropna()
        n0 = I[I.index <= pd.Timestamp(B['start'])]; n0 = float(n0.iloc[-1]) if len(n0) else None
        B['bench0'] = {'NIFTY500': n0} if n0 else {}
        n1 = float(I.iloc[-1]) if len(I) else None
    except Exception: n1 = n0 = None
    nav = [r for r in B.get('nav', []) if r[0] != str(t.date())]
    nav.append([str(t.date()), B['equity'], round(100 * (B['equity'] / CAPITAL - 1), 2), round(100 * (n1 / n0 - 1), 2) if n0 and n1 else None])
    B['nav'] = nav[-400:]
    json.dump(B, open(pth, 'w'), indent=1, default=float)
    try: patch_app(D)
    except Exception as e: core.log.warning('nitin: live_app.json not updated: %s', e)
    core.log.info('nitin: equity %s, %d open, %d closed, %d set-ups', B['equity'], len(B['pos']), len(B['closed']), len(D))
    alert(c, B, D, t, pth)


RULE = 'Nitin R style swing book · max 9 · tight-base breakouts, stop at the 5-day low, breakeven at +1.5R, one add, sell below the 50-day avg · paper only'


def app_port(keys=None):
    """The book as a portfolio for the live app's Today and Paper tabs (same shape as run_monthly.port)."""
    import core
    pth = core.paper_path('nitin_paper.json')
    if not os.path.exists(pth): return None
    B = json.load(open(pth))
    if keys is None:
        try: keys = {s: v[0] for s, v in json.load(open(core.paper_path('nse_symbols.json'))).items()}
        except Exception: keys = {}
    try: tg = list(pd.read_csv(core.paper_path('nitin_setups.csv')).query('held != "yes"')['symbol'])[:12]
    except Exception: tg = []
    rows = [{'sym': s, 'key': keys.get(s), 'units': float(ps['qty']), 'entry': round(ps['entry'], 2), 'since': ps['date'], 'exit': round(ps['stop'], 2),
             'peak': None, 'last': round(float(ps.get('last') or 0), 2) or None, 'stop0': round(ps['stop0'], 2), 'r': round(ps['r'], 2), 'type': ps['type'], 'be': ps['be'], 'added': ps['added']}
            for s, ps in sorted(B['pos'].items())]
    return {'id': 'nitin9', 'title': 'NITIN 9', 'rule': RULE, 'final': False, 'capital': float(CAPITAL), 'cash': float(B['cash']), 'start': B['start'],
            'bench0': B.get('bench0') or {}, 'exposure': 1.0, 'gold_units': 0.0, 'pending': False, 'rows': rows, 'targets': [], 'setups': tg, 'signal_date': None,
            'nav': [[d, v, r, n] for d, v, r, n in B.get('nav', [])][-120:]}


def patch_app(D=None):
    """Put the fresh book into state/live_app.json (written earlier in the evening by run_monthly) without a full rebuild."""
    import core
    p = core.paper_path('live_app.json')
    if not os.path.exists(p): return
    J = json.load(open(p)); P_ = app_port()
    if not P_: return
    J['ports'] = [q for q in J.get('ports', []) if q.get('id') != 'nitin9'] + [P_]
    json.dump(J, open(p, 'w'), separators=(',', ':'))


def reset(code):
    """Start the book again from the next session (PARESH 9 Dec 2026: a reset button with confirmation and a code).
    The old book is kept as state/nitin_paper_<date>.json."""
    import core, outputs
    if str(code).strip() != '1234': raise SystemExit('wrong reset code')
    c = core.cfg(); pth = core.paper_path('nitin_paper.json')
    last = None
    if os.path.exists(pth):
        B = json.load(open(pth)); last = B.get('done') or B.get('as_of')
        os.replace(pth, core.paper_path(f"nitin_paper_until_{last or 'start'}.json"))
    start = last or str(pd.Timestamp.today().date())
    B = new_book(start); B['params'] = P; B['equity'] = CAPITAL; B['as_of'] = start; B['open_view'] = []; B['done'] = start
    B['events'] = [[start, '—', 'RESET', 0, 'book reset to ₹10 lakh; new trades from the next session']]
    json.dump(B, open(pth, 'w'), indent=1, default=float)
    patch_app()
    try: outputs.book_alert(c, {'id': 'nitin9'}, f"🏹 NITIN 9 paper book reset to ₹10 lakh (old book saved). New trades start after {start}.")
    except Exception: pass


def replay(B, C, A, cols):
    for d in C.index:
        if d <= pd.Timestamp(B['start']) or (B['done'] and d <= pd.Timestamp(B['done'])): continue
        step(B, C.index.get_loc(d), d, cols, A, B['params'])
        B['done'] = str(d.date())


def summarise(B, C, A, X, cols):
    """Adds equity / open_view to B; returns tonight's set-ups table."""
    i = len(C) - 1; t = C.index[-1]
    Cf = C.ffill(limit=5)
    B['equity'] = round(float(equity(B, i, A))); B['as_of'] = str(t.date())
    B['open_view'] = [{'symbol': s, 'type': ps['type'], 'in': ps['date'], 'entry': round(ps['entry'], 2), 'stop': round(ps['stop'], 2),
                       'stop0': round(ps['stop0'], 2), 'r_rs': round(ps['r'], 2), 'qty': ps['qty'], 'added': ps['added'], 'be': ps['be'],
                       'last': round(float(Cf[s].iloc[-1]), 2) if s in Cf else ps['last'],
                       'r_now': round((float(Cf[s].iloc[-1]) - ps['entry']) / ps['r'], 2) if s in Cf else None,
                       'pnl_pct': round(100 * (float(Cf[s].iloc[-1]) / ps['entry'] - 1), 1) if s in Cf else None} for s, ps in B['pos'].items()]
    # tonight's set-ups (buy-stop for tomorrow)
    rows = []
    for j in np.where(A['setup'][i])[0]:
        s = cols[j]; sec = X['sector'].iat[i, j]
        rows.append(dict(symbol=s, type='TIGHT' if A['typ'][i, j] == 1 else 'GAP+', close=round(float(A['C'][i, j]), 2), pivot=round(float(A['pivot'][i, j]), 2),
                         stop=round(float(A['stop'][i, j]), 2), risk=round(100 * float(A['pivot'][i, j] / A['stop'][i, j] - 1), 1),
                         rs=int(A['rs'][i, j]) if np.isfinite(A['rs'][i, j]) else '', sector_rank=round(100 * float(sec)) if pd.notna(sec) else '',
                         held='yes' if s in B['pos'] else '', date=str(t.date())))
    D = pd.DataFrame(rows, columns=['symbol', 'type', 'close', 'pivot', 'stop', 'risk', 'rs', 'sector_rank', 'held', 'date'])
    return D.sort_values('rs', ascending=False)


def alert(c, B, D, t, pth):
    import core, outputs
    # Telegram (portfolio bot): today's trades + tomorrow's set-ups, once per day
    new = [e for e in B['events'] if e[0] == str(t.date())]
    if B.get('alerted') == str(t.date()): return
    icon = {'BUY': '🟢 BUY', 'EXIT': '🔴 SELL', 'ADD': '➕ ADD', 'STOP→BE': '🛡 stop to breakeven'}
    lines = [f"🏹 NITIN 9 paper book · {t:%d %b}", f"Equity ₹{B['equity']:,} ({100 * (B['equity'] / CAPITAL - 1):+.1f}%), {len(B['pos'])} open of {B['params']['maxpos']}"]
    if new: lines += [''] + [f"{icon.get(a, a)} {s} ₹{px:,.2f} · {note}" for _, s, a, px, note in new]
    free = B['params']['maxpos'] - len(B['pos'])
    rd = D[D['held'] == ''].sort_values('rs', ascending=False).head(max(free, 0) + 2)
    if len(rd) and free > 0:
        lines += ['', f"Tomorrow's buy-stops ({free} free slots):"] + [f"• {r.symbol} {r.type}: above ₹{r.pivot:,.2f}, stop ₹{r.stop:,.2f} ({r.risk}% risk)" for r in rd.itertuples()]
    if new or (len(rd) and free > 0):
        lines.append('\nPaper only. Real money stays on MID 10 / GROWTH 10.')
        try: outputs.book_alert(c, {'id': 'nitin9'}, '\n'.join(lines)); B['alerted'] = str(t.date()); json.dump(B, open(pth, 'w'), indent=1, default=float)
        except Exception as e: core.log.error('nitin telegram failed: %s', e)


if __name__ == '__main__':
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == '--reset': reset(sys.argv[2])
    else: main()
