#!/usr/bin/env python3
"""PARESH's India VIX rule (5 Dec 2026), research only: exit when VIX jumps suddenly (not gradually), re-enter when VIX
halves from its peak or falls N points from it. NIFTY 2008-2026 (after costs + tax) and MID 10 2015-2026 (out = GOLDBEES).
Switch at the signal-day close (DELAY=1: next close). Writes backtest/results/crash_vix_summary.md."""
import os, sys, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crash_exit_bt as x

def vix_positions(idx, v, exit_sig, re_rule, min_out=3):
    """Out after exit_sig; track the VIX peak while out; back in when re_rule(peak, vix) holds (at least min_out days out)."""
    e = exit_sig.reindex(idx).fillna(False).values; vv = v.reindex(idx).ffill().values
    pos = np.ones(len(idx)); state = 1; peak = 0; od = 0
    for i in range(len(idx)):
        if state == 1 and e[i]: state = 0; peak = vv[i]; od = 0
        elif state == 0:
            od += 1; peak = max(peak, vv[i])
            if od >= min_out and re_rule(peak, vv[i]): state = 1
        pos[i] = state
    return pd.Series(pos, index=idx).shift(1 + x.DELAY).fillna(1)

def main():
    px, F, EX, RE = x.signals(); v = F['india_vix'].dropna()
    d2 = v - v.shift(2); d3 = v - v.shift(3); lo3 = v.shift(1).rolling(3).min(); lo5 = v.shift(1).rolling(5).min()
    EXITS = {
        'PARESH: VIX > 20 after a 2-day jump of 5+ pts (from < 18)': (v > 20) & (d2 >= 5) & (v.shift(2) < 18),
        'VIX up 5+ pts in 2 days': d2 >= 5,
        'VIX up 4+ pts in 2 days': d2 >= 4,
        'VIX up 6+ pts in 3 days': d3 >= 6,
        'VIX crosses 20 from below 15 within 3 days': (v > 20) & (lo3 < 15),
        'VIX crosses 20 from below 16 within 5 days': (v > 20) & (lo5 < 16),
        'VIX up 30%+ in 2 days': v / v.shift(2) - 1 >= 0.30,
        'VIX up 40%+ in 3 days': v / v.shift(3) - 1 >= 0.40}
    REENTRY = {'VIX halves from peak': lambda p, c: c <= p / 2,
               'VIX 8 pts below peak': lambda p, c: c <= p - 8,
               'VIX halves OR 8 pts below peak (PARESH)': lambda p, c: c <= p / 2 or c <= p - 8,
               'VIX 6 pts below peak': lambda p, c: c <= p - 6,
               'VIX 10 pts below peak': lambda p, c: c <= p - 10,
               'VIX 30% below peak': lambda p, c: c <= p * 0.7,
               'VIX back under 16': lambda p, c: c < 16}
    L = ['# India VIX spike exit + VIX-calm re-entry (PARESH rule and neighbours)', '',
         ('Switch at the signal-day close.' if x.DELAY == 0 else 'Switch one day after the signal.') + ' Costs 0.25% per switch. '
         'NIFTY: 2008-03 to 2026-12, after tax, out = cash 6.5%. MID 10: out = GOLDBEES. Whipsaw = bought back higher than sold.', '']
    idx = px.index[px.index >= '2008-04-01']; r = px.pct_change().reindex(idx).fillna(0); rc = pd.Series(x.CASH / 252, idx)
    H = [('2008-04-01', '2016-12-31'), ('2017-01-01', '2026-12-31')]; one = pd.Series(1.0, idx)
    bh = x.stats(x.run(r, rc, one), one, px, H); rows = [dict(exit='Buy and hold', reentry='', **bh)]
    for (en, e), (rn, rr) in itertools.product(EXITS.items(), REENTRY.items()):
        p = vix_positions(idx, v, e, rr); rows.append(dict(exit=en, reentry=rn, **x.stats(x.run(r, rc, p), p, px, H)))
    T = pd.DataFrame(rows); T['beats_both_halves'] = (T['h1'] > bh['h1']) & (T['h2'] > bh['h2'])
    cols = ['exit', 'reentry', 'cagr', 'maxdd', 'h1', 'h2', 'per_yr', 'whipsaw_pct', 'avg_missed', 'out_pct', 'beats_both_halves']
    sfx = '_delay' if x.DELAY else ''
    T.to_csv(os.path.join(x.cb.R, f'crash_vix_nifty{sfx}.csv'), index=False)
    L += [f'## NIFTY 2008-2026 (halves 2008-16 / 2017-26). Buy and hold {bh["cagr"]}%/yr, max fall {bh["maxdd"]}%, halves {bh["h1"]} / {bh["h2"]}',
          f'Beat buy-and-hold in both halves: {int(T.beats_both_halves.sum())} of {len(T)-1}', '',
          T.sort_values('cagr', ascending=False)[cols].to_markdown(index=False), '']
    m = pd.read_csv(os.path.join(x.cb.R, 'mid10_nav_0_10.csv'), parse_dates=['date']).set_index('date')
    rm = m['mid10'].pct_change().fillna(0); rg = m['gold'].pct_change().fillna(0); rg[rg.abs() > 0.5] = 0
    MH = [('2015-01-01', '2020-12-31'), ('2021-01-01', '2026-12-31')]; one = pd.Series(1.0, m.index)
    base = x.stats(x.run(rm, rg, one, tax=False), one, px, MH); rows = [dict(exit='MID 10 as it is', reentry='', **base)]
    for (en, e), (rn, rr) in itertools.product(EXITS.items(), REENTRY.items()):
        p = vix_positions(m.index, v, e, rr); rows.append(dict(exit=en, reentry=rn, **x.stats(x.run(rm, rg, p, tax=False), p, px, MH)))
    M = pd.DataFrame(rows); M['beats_both_halves'] = (M['h1'] > base['h1']) & (M['h2'] > base['h2'])
    M.to_csv(os.path.join(x.cb.R, f'crash_vix_mid10{sfx}.csv'), index=False)
    L += [f'## MID 10 2015-2026 (halves 2015-20 / 2021-26). MID 10 now {base["cagr"]}%/yr, max fall {base["maxdd"]}%, halves {base["h1"]} / {base["h2"]}',
          f'Beat MID 10 in both halves: {int(M.beats_both_halves.sum())} of {len(M)-1}', '',
          M.sort_values('cagr', ascending=False)[cols].to_markdown(index=False)]
    open(os.path.join(x.cb.R, f'crash_vix_summary{sfx}.md'), 'w').write('\n'.join(L))
    print('\n'.join(L[:6])); print(T.sort_values('cagr', ascending=False).head(14)[cols].to_string(index=False))
    print(M.sort_values('cagr', ascending=False).head(10)[cols].to_string(index=False))
    print(T[T.exit.str.startswith('PARESH')][cols].to_string(index=False)); print(M[M.exit.str.startswith('PARESH')][cols].to_string(index=False))

if __name__ == '__main__':
    main()
