#!/usr/bin/env python3
"""🎯 TIGHT SETUPS (Manas Arora style) — info + PAPER only. Never touches MID 10 / GROWTH 10.

8 Dec 2026, PARESH sent Manas Arora's MARINE trade (bought 450-457, stop 438 = about 3-4% risk): a leader that ran hard,
then rested in a tight, quiet range just under its highs. This finds that shape every evening, keeps a paper book of the
trades the rule would have taken, and is backtested with the SAME code (backtest/tight_bt.py).

Setup (end of day, all must hold):
  liquid      median traded value (20 days) >= Rs 5 Cr, price >= 50
  leader      RS rating >= 80 (12-month return, latest 3 months counted double, ranked 1-99 among liquid stocks)
  uptrend     close > 50-day average > 200-day average, 200-day average higher than a month ago
  near high   close within 15% of the 52-week high
  resting     the 60-day high was made at least 8 sessions ago and the pullback from it is 6-30% deep (a base, not a fresh run)
  tight       last 5 sessions' high-low range <= 7% of the close, and 10-day average daily range < 80% of the 50-day one
  quiet       10-day average traded value below the 50-day average (sellers gone)
  risk        pivot (5-day high) to stop (5-day low) is 1.5-7%
Trade: buy-stop at the pivot the next session (fills at the pivot, or the open if it gaps above it), stop at the 5-day low.
Exit (the rule the backtest picked is set in EXIT below): see manage().
Status in the app: 🎯 READY = set-up tonight, buy-stop for tomorrow; ✅ TRIGGERED = crossed the pivot today; 🔁 FORMING = all
but the tightness (watch); paper book = state/tight_paper.json + tight_trades.csv (Rs 10 lakh, 1% risk per trade, max 10 open).
"""
import os, json, numpy as np, pandas as pd

MIN_CR, MIN_PX, RS_MIN, NEAR_HI = 5.0, 50, 80, 0.85
BASE_N, BASE_AGE, DEPTH = 60, 8, (0.06, 0.30)
TIGHT_N, TIGHT_MAX, ATR_RATIO = 5, 0.07, 0.80
RISK = (0.015, 0.07)
CAPITAL, RISK_PER_TRADE, MAX_POS, MAX_W = 1_000_000, 0.01, 10, 0.20
COST = 0.002          # per side, brokerage + STT + charges + a little slippage
EXIT = os.environ.get('TIGHT_EXIT', 'ma50')   # the backtest's pick (8 Dec 2026: ma50 19.5%/yr after tax vs ma20 14.9%); see manage()


def rs_rating(Cf, liq):
    """IBD-style RS 1-99 per day: 40% 3-month + 20% each 6/9/12-month return, ranked among liquid stocks."""
    r = lambda k: Cf / Cf.shift(k) - 1
    raw = .4 * r(63) + .2 * r(126) + .2 * r(189) + .2 * r(252)
    return raw.where(liq).rank(axis=1, pct=True) * 98 + 1


def scan(C, H, L, TV, last_only=False):
    """C/H/L adjusted prices, TV traded value (Rs). Returns dict of DataFrames (base age/depth filled on the last row only if last_only)."""
    Cf = C.ffill(limit=5); H = H.reindex_like(C).fillna(Cf); L = L.reindex_like(C).fillna(Cf); TV = TV.reindex_like(C).fillna(0)
    adv = TV.rolling(20, min_periods=15).median()
    liq = (adv >= MIN_CR * 1e7) & (Cf >= MIN_PX)
    rs = rs_rating(Cf, (adv >= 1e7) & (Cf >= 20))
    s50 = Cf.rolling(50, min_periods=45).mean(); s200 = Cf.rolling(200, min_periods=180).mean()
    hi52 = H.rolling(252, min_periods=200).max()
    trend = (Cf > s50) & (s50 > s200) & (s200 > s200.shift(21))
    near = Cf >= NEAR_HI * hi52
    bh = H.rolling(BASE_N, min_periods=BASE_N - 5).max()
    age, depth = base_age_depth(H, L, last_only)
    th, tl = H.rolling(TIGHT_N).max(), L.rolling(TIGHT_N).min()
    tight_rng = (th - tl) / Cf
    dr = (H - L) / Cf
    atr_r = dr.rolling(10, min_periods=8).mean() / dr.rolling(50, min_periods=40).mean()
    quiet = TV.rolling(10, min_periods=8).mean() < TV.rolling(50, min_periods=40).mean()
    pivot, stop = th * 1.001, tl * 0.999
    risk = pivot / stop - 1
    base_ok = (age >= BASE_AGE) & (depth >= DEPTH[0]) & (depth <= DEPTH[1])
    forming = liq & (rs >= RS_MIN) & trend & near & base_ok
    setup = forming & (tight_rng <= TIGHT_MAX) & (atr_r < ATR_RATIO) & quiet & (risk >= RISK[0]) & (risk <= RISK[1])
    out = dict(setup=setup, forming=forming, pivot=pivot, stop=stop, risk=risk, rs=rs, depth=depth, age=age, tight=tight_rng,
               atr_r=atr_r, off_high=Cf / hi52 - 1, adv=adv, s20=Cf.rolling(20, min_periods=18).mean(), s50=s50,
               e10=Cf.ewm(span=10, adjust=False, min_periods=10).mean())
    return out


def base_age_depth(H, L, last_only=False):
    """Sessions since the 60-day high (0 = today) and the pullback from that high (lowest low after it), per day."""
    h, l = H.to_numpy(dtype='float64'), L.to_numpy(dtype='float64'); n, m = h.shape
    age = np.full((n, m), np.nan); dep = np.full((n, m), np.nan)
    rows = range(n - 1, n) if last_only else range(BASE_N - 1, n)
    for i in rows:
        w = h[i - BASE_N + 1:i + 1]; wl = l[i - BASE_N + 1:i + 1]
        ok = np.isfinite(w).sum(axis=0) >= BASE_N - 5
        a = np.nanargmax(np.where(np.isfinite(w), w, -np.inf), axis=0)
        mask = np.arange(BASE_N)[:, None] >= a[None, :]
        lo = np.nanmin(np.where(mask & np.isfinite(wl), wl, np.inf), axis=0)
        top = w[a, np.arange(m)]
        age[i] = np.where(ok, BASE_N - 1 - a, np.nan); dep[i] = np.where(ok & np.isfinite(lo), 1 - lo / top, np.nan)
    return pd.DataFrame(age, index=H.index, columns=H.columns), pd.DataFrame(dep, index=H.index, columns=H.columns)


def manage(kind, pos, o, h, l, c, ma20, ma50, e10):
    """One session for an open position. Returns (exit_price, why) or (None, None); may update pos (stop / half sold).
    kinds: 'ma20'   stop, then sell on a close below the 20-day average (from day 3)
           'e10'    stop, breakeven at +2R, then sell on a close below the 10-day EMA once +2R was reached
           'half3r' stop, sell half at +3R, rest on a close below the 20-day average
           'ma50'   stop, then sell on a close below the 50-day average (loosest)
           'time20' stop, else sell after 20 sessions"""
    pos['days'] += 1
    st = pos['stop']
    if o <= st: return o, 'stop (gap)'
    if l <= st: return st, 'stop'
    pos['peak'] = max(pos['peak'], h)
    R = pos['r']
    if kind == 'e10':
        if pos['peak'] >= pos['entry'] + 2 * R: pos['stop'] = max(pos['stop'], pos['entry'])
        if pos['peak'] >= pos['entry'] + 2 * R and c < e10: return c, 'close < 10-day EMA'
    elif kind == 'half3r':
        if not pos.get('half') and h >= pos['entry'] + 3 * R:
            pos['half'] = True; pos['stop'] = max(pos['stop'], pos['entry'])
            return ('HALF', max(o, pos['entry'] + 3 * R)), '+3R half'
        if pos['days'] >= 3 and c < ma20: return c, 'close < 20-day avg'
    elif kind == 'ma20':
        if pos['days'] >= 3 and c < ma20: return c, 'close < 20-day avg'
    elif kind == 'ma50':
        if pos['days'] >= 3 and c < ma50: return c, 'close < 50-day avg'
    elif kind == 'time20':
        if pos['days'] >= 20: return c, '20 sessions'
    return None, None


# ───────────────────────── live: evening scan + paper book ─────────────────────────
def main():
    import core
    c = core.cfg(); core.setup_logging(c, 'tight_setups')
    O = core.build_ohlv(c, cal_days=420)
    C, H, L, V = O['Close'], O['High'], O['Low'], O['Volume']
    TV = (C * V.reindex_like(C)).fillna(0)
    t = C.index[-1]
    if len(C) < 260: core.log.warning('tight setups: only %d days', len(C)); return
    S = scan(C, H, L, TV, last_only=False)   # full frames: needed for the paper book's day-by-day checks
    last = {k: v.iloc[-1] for k, v in S.items()}; prev = {k: S[k].iloc[-2] for k in ('setup', 'pivot', 'stop')}
    Cf = C.ffill(limit=5); px = Cf.iloc[-1]; hi = H.reindex_like(C).iloc[-1]
    rows = []
    trig = prev['setup'].fillna(False) & (hi >= prev['pivot'])
    for s in C.columns:
        st = 'TRIGGERED' if trig.get(s, False) else 'READY' if bool(last['setup'].get(s, False)) else 'FORMING' if bool(last['forming'].get(s, False)) else ''
        if not st: continue
        P = prev if st == 'TRIGGERED' else last
        rows.append(dict(symbol=s, status=st, close=round(float(px[s]), 2), pivot=round(float(P['pivot'][s]), 2), stop=round(float(P['stop'][s]), 2),
                         risk=round(100 * float(P['pivot'][s] / P['stop'][s] - 1), 1), rs=int(last['rs'][s]) if pd.notna(last['rs'][s]) else '',
                         depth=round(100 * float(last['depth'][s]), 1), base_days=int(last['age'][s]) if pd.notna(last['age'][s]) else '',
                         tight=round(100 * float(last['tight'][s]), 1), atr_r=round(float(last['atr_r'][s]), 2) if pd.notna(last['atr_r'][s]) else '',
                         off_high=round(100 * float(last['off_high'][s]), 1), cr_day=round(float(last['adv'][s]) / 1e7, 1), date=str(t.date())))
    D = pd.DataFrame(rows)
    if D.empty: D = pd.DataFrame(columns=['symbol', 'status', 'close', 'pivot', 'stop', 'risk', 'rs', 'depth', 'base_days', 'tight', 'atr_r', 'off_high', 'cr_day', 'date'])
    order = {'TRIGGERED': 0, 'READY': 1, 'FORMING': 2}
    D = D.assign(o=D['status'].map(order)).sort_values(['o', 'rs'], ascending=[True, False]).drop(columns='o')
    D.to_csv(core.paper_path('tight_setups.csv'), index=False)
    core.log.info('tight setups %s: %s', t.date(), D['status'].value_counts().to_dict())
    try: paper(C, H, L, O.get('Open', C), S, t)
    except Exception as e: core.log.error('tight paper failed: %s', e)


def paper(C, H, L, Op, S, t):
    """Paper book: replays every session since the start date (idempotent), so a missed evening is caught up next run."""
    import core
    p = core.paper_path('tight_paper.json')
    B = json.load(open(p)) if os.path.exists(p) else {'start': str(t.date()), 'cash': CAPITAL, 'open': {}, 'closed': [], 'done': None, 'exit': EXIT}
    kind = B.get('exit', EXIT)
    Cf = C.ffill(limit=5); H = H.reindex_like(C).fillna(Cf); L = L.reindex_like(C).fillna(Cf); Op = Op.reindex_like(C).fillna(Cf.shift(1))
    days = [d for d in C.index if d > pd.Timestamp(B['start']) and (B['done'] is None or d > pd.Timestamp(B['done']))]
    for s, ps in B['open'].items(): core.adjust_position(ps, s, t)
    for d in days:
        i = C.index.get_loc(d)
        # 1) manage open positions
        for s, ps in list(B['open'].items()):
            if s not in C.columns or pd.isna(Cf.iat[i, C.columns.get_loc(s)]): continue
            j = C.columns.get_loc(s); o = Op.iat[i, j]
            ex, why = manage(kind, ps, o, H.iat[i, j], L.iat[i, j], Cf.iat[i, j], S['s20'].iat[i, j], S['s50'].iat[i, j], S['e10'].iat[i, j])
            if isinstance(ex, tuple):
                q = ps['qty'] // 2; B['cash'] += q * ex[1] * (1 - COST); ps['qty'] -= q; ps['realised'] = ps.get('realised', 0) + q * (ex[1] * (1 - COST) - ps['entry'] * (1 + COST))
                continue
            if ex is not None:
                B['cash'] += ps['qty'] * ex * (1 - COST)
                pnl = ps.get('realised', 0) + ps['qty'] * (ex * (1 - COST) - ps['entry'] * (1 + COST))
                B['closed'].append({'symbol': s, 'in': ps['date'], 'entry': round(ps['entry'], 2), 'out': str(d.date()), 'exit': round(float(ex), 2), 'why': why,
                                    'pnl': round(pnl), 'r': round((ex - ps['entry']) / ps['r'], 2), 'days': ps['days']})
                del B['open'][s]
        # 2) new entries: yesterday's setups whose pivot traded today
        cand = []
        for j in np.where(S['setup'].iloc[i - 1].fillna(False).values)[0]:
            s = C.columns[j]
            if s in B['open'] or H.iat[i, j] < S['pivot'].iat[i - 1, j]: continue
            cand.append((-(S['rs'].iat[i - 1, j] or 0), s, j))
        eq = B['cash'] + sum(ps['qty'] * Cf.at[d, s] for s, ps in B['open'].items() if pd.notna(Cf.at[d, s]))
        for _, s, j in sorted(cand):
            if len(B['open']) >= MAX_POS: break
            piv, stp = float(S['pivot'].iat[i - 1, j]), float(S['stop'].iat[i - 1, j]); ent = max(piv, float(Op.iat[i, j]))
            if ent <= stp: continue
            r = ent - stp; qty = int(min(eq * RISK_PER_TRADE / r, eq * MAX_W / ent, B['cash'] / (ent * (1 + COST))))
            if qty <= 0: continue
            B['cash'] -= qty * ent * (1 + COST)
            if L.iat[i, j] <= stp:   # bought and hit the stop the same day (order of moves unknown: counted as a loss)
                B['cash'] += qty * stp * (1 - COST)
                B['closed'].append({'symbol': s, 'in': str(d.date()), 'entry': round(ent, 2), 'out': str(d.date()), 'exit': round(stp, 2), 'why': 'stop (same day)',
                                    'pnl': round(qty * (stp * (1 - COST) - ent * (1 + COST))), 'r': -1.0, 'days': 0})
                continue
            B['open'][s] = {'date': str(d.date()), 'entry': ent, 'stop': stp, 'stop0': stp, 'r': r, 'qty': qty, 'peak': float(H.iat[i, j]), 'days': 0}
        B['done'] = str(d.date())
    eq = B['cash'] + sum(ps['qty'] * Cf[s].iloc[-1] for s, ps in B['open'].items() if s in Cf and pd.notna(Cf[s].iloc[-1]))
    B['equity'] = round(float(eq)); B['as_of'] = str(t.date())
    B['open_view'] = [{'symbol': s, 'in': ps['date'], 'entry': round(ps['entry'], 2), 'stop': round(ps['stop'], 2), 'qty': ps['qty'],
                       'last': round(float(Cf[s].iloc[-1]), 2), 'pnl_pct': round(100 * (Cf[s].iloc[-1] / ps['entry'] - 1), 1)} for s, ps in B['open'].items() if s in Cf]
    json.dump(B, open(core.paper_path('tight_paper.json'), 'w'), indent=1, default=float)
    if B['closed']: pd.DataFrame(B['closed']).to_csv(core.paper_path('tight_trades.csv'), index=False)
    core.log.info('tight paper: equity %s, %d open, %d closed', B['equity'], len(B['open']), len(B['closed']))


if __name__ == '__main__':
    main()
