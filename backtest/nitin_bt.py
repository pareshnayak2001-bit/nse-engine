#!/usr/bin/env python3
"""🏹 NITIN 9 backtest + fair tuning. Research only; the live system (MID 10 / GROWTH 10) is not touched.

PARESH 9 Dec 2026: a Nitin R style swing paper book (max 9 stocks), then "optimise your numbers, make it best".
Uses the exact live code (nitin_book.signals / combine / step). Rs 10 lakh, 0.2% costs per side, STCG each 31 March on the
year's net gain (15%, 20% from FY2024-25, losses carried), idle cash earns 0, delisted stocks included, Jan 2015 to now.

Fair tuning (so the "best" is not just luck on old data):
  CHOOSE   2015-2020: coordinate search, two passes over every setting, score = %/yr + 0.25 x worst fall (a 20% fall
           costs 5 points), so a version that wins only by taking huge falls is not picked.
  CHECK    2021-2023: the 5 best versions from CHOOSE are compared here; the one with the best CHECK score is the pick.
  FINAL    2024-now: shown once for the plain and the picked version, never used to choose anything.
Every version tried is counted and listed in backtest/results/nitin_runs.csv.
Outputs: nitin_summary.md, nitin_runs.csv, nitin_bt.json (app + best_params for nitin_book.py), nitin_trades_best.csv.
"""
import os, sys, json, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb
import nitin_book as N

RES = sb.RES; FROM = pd.Timestamp('2015-01-01'); log = sb.log
SEG = {'choose': ('2015-01-01', '2021-01-01'), 'check': ('2021-01-01', '2024-01-01'), 'final': ('2024-01-01', '2100-01-01')}
GRID = dict(setups=['both', 'tight', 'ep'], ep=['loose', 'strict'], sector=[0, 0.5, 0.7], stopmax=[0.05, 0.08, 0.12], risk=[0.0025, 0.005, 0.0075, 0.01],
            maxpos=[5, 7, 9], mw=[0.15, 0.20, 0.30], be=[0, 1.0, 1.5, 2.0], pyr=[0, 1.5, 2.5], exit=['ma20', 'e21', 'e10', 'ma50'], tstop=[0, 10, 20], cool=[0, 10, 30])


def fy(d): return d.year if d.month >= 4 else d.year - 1


def simulate(dates, cols, base, X, C, O, H, L, p):
    A = dict(base); setup, piv, stp, typ = N.combine(X, p); A.update(setup=setup, pivot=piv, stop=stp, typ=typ, noev=True)
    B = N.new_book('2000-01-01'); nav = np.full(len(dates), np.nan); carry = 0.0; cur = None
    start = int(np.searchsorted(dates.values, FROM.to_datetime64()))
    for i in range(start, len(dates)):
        d = dates[i]
        if cur is None: cur = fy(d)
        if fy(d) != cur:
            st, _, _ = sb.fy_rates(cur); net = B['gains'] + carry
            if net > 0: B['cash'] -= st * net; carry = 0.0
            else: carry = net
            B['gains'] = 0.0; cur = fy(d)
        N.step(B, i, d, cols, A, p)
        nav[i] = N.equity(B, i, A)
    v = pd.Series(nav[start:], index=dates[start:])
    st, _, _ = sb.fy_rates(cur)
    net = B['gains'] + carry + sum(ps['qty'] * ps['last'] - ps['cost'] for ps in B['pos'].values())
    if net > 0: v.iloc[-1] -= st * net
    return v, B['closed']


def seg_stats(v, a, b):
    s = v[(v.index >= a) & (v.index < b)]
    if len(s) < 50: return np.nan, np.nan
    cg = (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1
    return cg, (s / s.cummax() - 1).min()


def evaluate(v, tr):
    out = {}
    for k, (a, b) in SEG.items():
        cg, dd = seg_stats(v, a, b); out[f'{k}_cagr'] = cg; out[f'{k}_dd'] = dd; out[f'{k}_score'] = cg + 0.25 * dd
    s, y = sb.stats(v)
    R = np.array([t['r'] for t in tr]) if tr else np.array([])
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    out.update(cagr=s['cagr'], maxdd=s['maxdd'], worst_year=s['worst_year'], trades=len(tr), per_year=len(tr) / yrs,
               win=float((R > 0).mean()) if len(R) else np.nan, avg_win_r=float(R[R > 0].mean()) if (R > 0).any() else np.nan,
               avg_loss_r=float(R[R <= 0].mean()) if (R <= 0).any() else np.nan, exp_r=float(R.mean()) if len(R) else np.nan,
               be_exits=float(np.mean([t['why'] == 'breakeven' for t in tr])) if tr else np.nan,
               tight_share=float(np.mean([t['type'] == 'TIGHT' for t in tr])) if tr else np.nan)
    return out, y


if __name__ == '__main__':
    t0 = time.time()
    c, A_, O, H, Lo, TV, I = sb.load(); log('panel', A_.shape)
    adv = TV.rolling(20, min_periods=15).median(); keep = adv.max() >= 1e7
    A_, O, H, Lo, TV = [x.loc[:, keep] for x in (A_, O, H, Lo, TV)]
    grp = pd.read_csv(os.path.join(HERE, '..', 'state', 'stock_groups.csv')).set_index('symbol')['grp'].to_dict()
    log('kept', A_.shape, 'groups known for', sum(s in grp for s in A_.columns))
    X = N.signals(A_, H, Lo, TV, grp); log('signals done', f'{time.time() - t0:.0f}s', 'tight', int(X['t_setup'].to_numpy().sum()),
                                           'gap+ loose', int(X['ep_loose'].to_numpy().sum()), 'strict', int(X['ep_strict'].to_numpy().sum()))
    dates = A_.index; cols = list(A_.columns)
    base = N.arrays(A_, O, H, Lo, X, N.PLAIN)
    cache = {}
    def run(p):
        key = json.dumps(p, sort_keys=True)
        if key not in cache:
            v, tr = simulate(dates, cols, base, X, A_, O, H, Lo, p); m, y = evaluate(v, tr)
            cache[key] = (p, m, y, v, tr)
            log(f"#{len(cache)}", {k: p[k] for k in GRID}, f"choose {m['choose_cagr'] * 100:.1f}% dd {m['choose_dd'] * 100:.0f}", f"all {m['cagr'] * 100:.1f}%", f'{time.time() - t0:.0f}s')
        return cache[key]
    plain = run(dict(N.PLAIN))
    cur = dict(N.PLAIN)
    for ps in range(2):                         # coordinate search on CHOOSE (2015-20)
        for k, vals in GRID.items():
            best = max((run({**cur, k: v_}) for v_ in vals), key=lambda r: r[1]['choose_score'])
            cur = dict(best[0])
        log('pass', ps + 1, 'done', cur)
    ranked = sorted(cache.values(), key=lambda r: -r[1]['choose_score'])
    top = ranked[:5]
    pick = max(top, key=lambda r: r[1]['check_score'])
    log('pick', pick[0])

    # outputs
    rows = [dict(**{k: r[0][k] for k in GRID}, **r[1]) for r in cache.values()]
    pd.DataFrame(rows).to_csv(os.path.join(RES, 'nitin_runs.csv'), index=False)
    TR = pd.DataFrame(pick[4]); TR.to_csv(os.path.join(RES, 'nitin_trades_best.csv'), index=False)
    bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= FROM]
    bv = bench / bench.iloc[0] * 1e6; bm, by = evaluate(bv, [])
    P_ = lambda x: '–' if x is None or (isinstance(x, float) and not np.isfinite(x)) else f'{x * 100:.1f}'
    desc = lambda p: (f"{p['setups']}/{p['ep']} gap · sector≥{p['sector']} · stop≤{p['stopmax'] * 100:.0f}% · risk {p['risk'] * 100:.2f}% · max {p['maxpos']} · "
                      f"max {p['mw'] * 100:.0f}%/stock · BE {p['be']}R · add {p['pyr']}R · exit {p['exit']} · time {p['tstop']} · cool {p['cool']}")
    def line(name, m):
        return (f"| {name} | {P_(m['choose_cagr'])} | {P_(m['choose_dd'])} | {P_(m['check_cagr'])} | {P_(m['check_dd'])} | {P_(m['final_cagr'])} | {P_(m['final_dd'])} | "
                f"{P_(m['cagr'])} | {P_(m['maxdd'])} | {P_(m['worst_year'])} | {m['per_year']:.0f} | {P_(m['win'])} | {m['avg_win_r']:.2f} / {m['avg_loss_r']:.2f} | {P_(m.get('be_exits'))} |")
    H_ = ('| Version | 2015-20 %/yr | fall | 2021-23 %/yr | fall | 2024-now %/yr | fall | whole %/yr | worst fall | worst year | trades/yr | win | avg win / loss R | breakeven exits |\n'
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    md = ['# 🏹 NITIN 9 swing book: backtest and fair tuning (after costs and tax)', '',
          f'Jan 2015 to {dates[-1].date()}, NSE data incl. delisted stocks ({A_.shape[1]} stocks), Rs 10 lakh, 0.2% costs per side, STCG tax. '
          f'{len(cache)} versions tried. Run {time.strftime("%d %b %Y")}.', '',
          'Chosen on 2015-20 (score = %/yr + 0.25 x worst fall), checked on 2021-23 among the top 5, 2024-now is the untouched final test.', '',
          '## Plain vs picked', '', H_,
          line('NIFTY 500 (price, no tax)', {**bm, 'per_year': 0, 'avg_win_r': np.nan, 'avg_loss_r': np.nan}),
          line('Plain Nitin-style: ' + desc(plain[0]), plain[1]), line('⭐ Picked: ' + desc(pick[0]), pick[1]), '',
          'For comparison (whole period, other test files): live MID 10 26.6%/yr, GROWTH 10 32.4%/yr, Tight (Manas) 19.5%/yr (-35% fall).', '',
          '## Top 5 on 2015-20 (the pick is the best of these on 2021-23)', '', H_] + [line(desc(r[0]), r[1]) for r in top]
    md += ['', '## What each setting did (one change from the pick, whole period)', '', '| Setting | value | whole %/yr | worst fall | 2015-20 | 2021-23 | 2024-now |', '|---|---|---|---|---|---|---|']
    for k, vals in GRID.items():
        for v_ in vals:
            r = run({**pick[0], k: v_}); m = r[1]
            md.append(f"| {k} | {v_}{' ⭐' if v_ == pick[0][k] else ''} | {P_(m['cagr'])} | {P_(m['maxdd'])} | {P_(m['choose_cagr'])} | {P_(m['check_cagr'])} | {P_(m['final_cagr'])} |")
    md += ['', '## Picked version by year', '', '| Year | picked | plain | NIFTY 500 |', '|---|---|---|---|']
    md += [f'| {d.year} | {P_(x)} | {P_(plain[2].get(d))} | {P_(by.get(d))} |' for d, x in pick[2].items()]
    if len(TR):
        md += ['', '## Picked version: trades by set-up type', '', '| Type | trades | win | avg R |', '|---|---|---|---|']
        md += [f"| {t} | {len(g)} | {(g['r'] > 0).mean() * 100:.0f}% | {g['r'].mean():.2f} |" for t, g in TR.groupby('type')]
    md += ['', f'Versions tried in total (incl. the one-change table): {len(cache)}.']
    open(os.path.join(RES, 'nitin_summary.md'), 'w').write('\n'.join(md) + '\n')
    def clean(x):
        if isinstance(x, dict): return {k: clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)): return [clean(v) for v in x]
        if isinstance(x, (float, np.floating)): return None if not np.isfinite(x) else round(float(x), 4)
        if isinstance(x, np.integer): return int(x)
        return x
    J = dict(date=time.strftime('%Y-%m-%d'), tried=len(cache), best_params=pick[0], plain_params=plain[0],
             plain=plain[1], best=pick[1], nifty500=bm, top5=[dict(params=r[0], **r[1]) for r in top],
             yearly={str(d.year): [x, plain[2].get(d), by.get(d)] for d, x in pick[2].items()})
    json.dump(clean(J), open(os.path.join(RES, 'nitin_bt.json'), 'w'), indent=1)
    # preview of the live book: the picked numbers replayed from 1 Dec 2026 on the same data (what the app will show)
    try:
        Bk = N.new_book(); Bk['params'] = pick[0]
        Ap = N.arrays(A_, O, H, Lo, X, pick[0]); N.replay(Bk, A_, Ap, cols); Dp = N.summarise(Bk, A_, Ap, X, cols)
        json.dump(Bk, open(os.path.join(RES, 'nitin_paper_preview.json'), 'w'), indent=1, default=float); Dp.to_csv(os.path.join(RES, 'nitin_setups_preview.csv'), index=False)
        log('preview', Bk['equity'], len(Bk['pos']), 'open', len(Dp), 'set-ups')
    except Exception as e: log('preview failed', e)
    log('done', f'{time.time() - t0:.0f}s')
