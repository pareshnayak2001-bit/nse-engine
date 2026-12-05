#!/usr/bin/env python3
"""Crash exit + re-entry rules (research only). PARESH 5 Dec 2026: "not predicting; how to come out on the first day of a crash and re-enter".
Uses the 30-year data of crash_bt.py (LONG=1). Signals use today's close and the switch happens at that same close (check at ~3:20 PM, sell/buy
before the close; DELAY=1 tests acting one day later). While out: NIFTY test earns 6.5%/yr cash; MID 10 test holds GOLDBEES (as its current switch).
Costs 0.25% per switch (each way). NIFTY test: tax 20% on gains realised within a year of entry, 12.5% after (buy-and-hold pays 12.5% once at the end).
Writes backtest/results/crash_exit_summary.md."""
import os, sys, itertools
os.environ['LONG'] = '1'
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crash_bt as cb, contextlib, io

COST = 0.0025; CASH = 0.065; DELAY = int(os.environ.get('DELAY', '0'))

def signals():
    with contextlib.redirect_stdout(io.StringIO()): px, F, P, y63, y21, eps, old = cb.main()
    score = cb.new_score(P)
    r1 = px.pct_change() * 100; r5 = (px / px.shift(5) - 1) * 100
    br = -F['breadth200_weak']; iv = F.get('india_vix'); ivj = F.get('india_vix_jump')
    ma20, ma50 = px.rolling(20).mean(), px.rolling(50).mean()
    EX = {'1-day fall >= 3%': r1 <= -3, '1-day fall >= 4%': r1 <= -4, '1-day fall >= 5%': r1 <= -5,
          '5-day fall >= 7%': r5 <= -7, '5-day fall >= 10%': r5 <= -10,
          'Stress score >= 80': score >= 80,
          'India VIX 40% above its 50-day avg': ivj >= 40,
          'Breadth < 30%': br < 30, 'Breadth down 20 pts in 10 days': (br - br.shift(10)) <= -20,
          '1-day >= 3% OR 5-day >= 7%': (r1 <= -3) | (r5 <= -7)}
    RE = {'NIFTY above 20-DMA': px > ma20, 'NIFTY above 50-DMA': px > ma50,
          'Breadth thrust (+15 pts in 10 days)': (br - br.shift(10)) >= 15,
          'Stress score < 65': score < 65, 'After 20 days': None, 'After 60 days': None}
    return px, F, EX, RE

def positions(idx, ex, re, re_name, min_out=5):
    """1 = invested, 0 = out. Exit after an exit signal; back in when the re-entry rule holds (at least `min_out` days out)."""
    ex = ex.reindex(idx).fillna(False).values; rv = None if re is None else re.reindex(idx).fillna(False).values
    n_days = int(re_name.split()[1]) if re is None else None
    pos = np.ones(len(idx)); state = 1; out_days = 0
    for i in range(len(idx)):
        if state == 1 and ex[i]: state = 0; out_days = 0
        elif state == 0:
            out_days += 1
            if out_days >= (n_days or min_out) and (rv is None or rv[i]): state = 1
        pos[i] = state
    return pd.Series(pos, index=idx).shift(1 + DELAY).fillna(1)   # pos[t] applies to the return from close t-1 to close t

def run(r_in, r_out, pos, tax=True):
    """Daily NAV with switching costs and tax on realised gains at each exit."""
    nav = 1.0; navs = []; basis_nav = 1.0; entry_i = 0; prev = 1; taxpaid = 0
    ri, ro, p = r_in.values, r_out.values, pos.values
    for i in range(len(p)):
        if p[i] != prev:
            nav *= (1 - COST)
            if tax and p[i] == 0:   # selling: tax the gain since entry
                g = nav - basis_nav
                if g > 0: t = g * (0.20 if i - entry_i < 252 else 0.125); nav -= t
            if p[i] == 1: basis_nav = nav; entry_i = i
            prev = p[i]
        nav *= 1 + (ri[i] if p[i] == 1 else ro[i]); navs.append(nav)
    s = pd.Series(navs, index=pos.index)
    if tax and p[-1] == 1 and s.iloc[-1] > basis_nav: s.iloc[-1] -= (s.iloc[-1] - basis_nav) * 0.125
    return s

def stats(nav, pos, px, halves):
    yrs = len(nav) / 252; cagr = 100 * (nav.iloc[-1] ** (1 / yrs) - 1); dd = 100 * (nav / nav.cummax() - 1).min()
    h = []
    for a, b in halves:
        x = nav[(nav.index >= a) & (nav.index <= b)]; h.append(100 * ((x.iloc[-1] / x.iloc[0]) ** (252 / len(x)) - 1))
    ch = pos.diff().fillna(0); exits = pos.index[ch == -1]; reent = pos.index[ch == 1]
    whips, missed = 0, []
    for e in exits:
        nxt = reent[reent > e]
        if len(nxt):
            gap = 100 * (px.asof(nxt[0]) / px.asof(e) - 1)   # positive = re-bought higher than sold (a whipsaw / missed rebound)
            if gap > 0: whips += 1; missed.append(gap)
    return dict(cagr=round(cagr, 1), maxdd=round(dd, 1), h1=round(h[0], 1), h2=round(h[1], 1), exits=len(exits),
                per_yr=round(len(exits) / yrs, 1), whipsaw_pct=round(100 * whips / max(1, len(exits))), avg_missed=round(np.mean(missed), 1) if missed else 0.0,
                out_pct=round(100 * (1 - pos.mean())))

def main():
    px, F, EX, RE = signals()
    L = ['# Crash exit + re-entry rules (after costs; NIFTY test also after tax)', '',
         ('Switch at the signal day close.' if DELAY == 0 else 'Switch one day after the signal.') + ' Whipsaw = re-bought higher than sold. Missed = average % NIFTY rose between such an exit and re-entry.', '']
    # ── NIFTY 1998-2026 ──
    idx = px.index[px.index >= '1998-07-01']; r = px.pct_change().reindex(idx).fillna(0); rc = pd.Series(CASH / 252, idx)
    halves = [('1998-07-01', '2011-12-31'), ('2012-01-01', '2026-12-31')]
    one = pd.Series(1.0, idx); bh = stats(run(r, rc, one), one, px, halves)
    rows = [dict(exit='Buy and hold', reentry='', **bh)]
    ma200 = px.rolling(200).mean(); p200 = (px > ma200).astype(float).reindex(idx).shift(1).fillna(1)
    rows.append(dict(exit='NIFTY below 200-DMA (classic)', reentry='above 200-DMA', **stats(run(r, rc, p200), p200, px, halves)))
    for (en, e), (rn, rr) in itertools.product(EX.items(), RE.items()):
        if e.reindex(idx).notna().sum() < 1000: continue
        pos = positions(idx, e, rr, rn); rows.append(dict(exit=en, reentry=rn, **stats(run(r, rc, pos), pos, px, halves)))
    T = pd.DataFrame(rows); T['beats_bh_both_halves'] = (T['h1'] > bh['h1']) & (T['h2'] > bh['h2'])
    T.to_csv(os.path.join(cb.R, f'crash_exit_nifty{"_delay" if DELAY else ""}.csv'), index=False)
    cols = ['exit', 'reentry', 'cagr', 'maxdd', 'h1', 'h2', 'per_yr', 'whipsaw_pct', 'avg_missed', 'out_pct', 'beats_bh_both_halves']
    L += [f'## NIFTY, Jul 1998 to Dec 2026 (halves 1998-2011 / 2012-2026). Buy and hold: {bh["cagr"]}%/yr, max fall {bh["maxdd"]}%', '',
          'Top 15 by return, then the rest by max fall:', '', T.sort_values('cagr', ascending=False).head(15)[cols].to_markdown(index=False), '',
          'Lowest max fall:', '', T.sort_values('maxdd', ascending=False).head(10)[cols].to_markdown(index=False), '']
    # ── MID 10 2015-2026 (its NAV already includes the breadth -> gold switch) ──
    m = pd.read_csv(os.path.join(cb.R, 'mid10_nav_0_10.csv'), parse_dates=['date']).set_index('date')
    rm = m['mid10'].pct_change().fillna(0); rg = m['gold'].pct_change().fillna(0); rg[rg.abs() > 0.5] = 0
    mid_h = [('2015-01-01', '2020-12-31'), ('2021-01-01', '2026-12-31')]; one = pd.Series(1.0, m.index)
    base = stats(run(rm, rg, one, tax=False), one, px, mid_h)
    rows = [dict(exit='MID 10 as it is (breadth -> gold switch)', reentry='', **base)]
    for (en, e), (rn, rr) in itertools.product(EX.items(), RE.items()):
        pos = positions(m.index, e, rr, rn); rows.append(dict(exit=en, reentry=rn, **stats(run(rm, rg, pos, tax=False), pos, px, mid_h)))
    M = pd.DataFrame(rows); M['beats_both_halves'] = (M['h1'] > base['h1']) & (M['h2'] > base['h2'])
    M['beats_both_and_lower_dd'] = M['beats_both_halves'] & (M['maxdd'] > base['maxdd'])
    M.to_csv(os.path.join(cb.R, f'crash_exit_mid10{"_delay" if DELAY else ""}.csv'), index=False)
    mcols = ['exit', 'reentry', 'cagr', 'maxdd', 'h1', 'h2', 'per_yr', 'whipsaw_pct', 'avg_missed', 'out_pct', 'beats_both_halves']
    L += [f'## MID 10, 2015 to Dec 2026, out = GOLDBEES, costs only (MID 10 gains are mostly short-term and taxed anyway). '
          f'MID 10 now: {base["cagr"]}%/yr, max fall {base["maxdd"]}%, 2015-20 {base["h1"]}%, 2021-26 {base["h2"]}%', '',
          M.sort_values('cagr', ascending=False).head(15)[mcols].to_markdown(index=False), '',
          f'Rules that beat MID 10 in both halves AND lower its max fall: {int(M["beats_both_and_lower_dd"].sum())} of {len(M)-1}', '',
          M[M['beats_both_and_lower_dd']][mcols].to_markdown(index=False) if M['beats_both_and_lower_dd'].any() else '(none)']
    open(os.path.join(cb.R, f'crash_exit_summary{"_delay" if DELAY else ""}.md'), 'w').write('\n'.join(L)); print('\n'.join(L))

if __name__ == '__main__':
    main()
