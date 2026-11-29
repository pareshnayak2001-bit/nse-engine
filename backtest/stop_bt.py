#!/usr/bin/env python3
"""Stop-loss x portfolio-size backtest of the live Calm Trend Momentum rule (same ranking code as the engine: core.momentum_scores).
Portfolios: MID 6 / 8 / 10 / 20 (size rank 101-250) and MID+SMALL 20 (101-500), Rs 5 Cr/day floor, keep-rank = 2 x size.
Stops: none, fixed 6/8/10/15% below entry (checked on the day's LOW, filled at the stop or at the OPEN if it gaps below),
trailing 15/20% below the highest close since entry. After a stop: 'cash' (wait for next rebalance) or 'refill'
(buy the best-ranked stock not held at the next close). Market rule: none, or NIFTY 50 below its 200-DMA -> 50% in stocks.
Monthly rebalance; 4 rebalance days per month (trading day 1, 6, 11, 16) to average out luck. Signal at close, fill at next close.
Costs 0.3% per side. Tax: STCG 15% (20% from FY2024-25), LTCG 0 before FY2018-19, then 10% (12.5% from FY2024-25) above
Rs 1 L (1.25 L), losses offset and carried forward, paid each 31 March. Delisted stocks included (NSE bhavcopies).
Trading from 2015-01-01 (2013-14 used for 12-month/200-day warm-up)."""
import os, sys, glob, json, math, time, itertools
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import core

DATA = os.path.join(HERE, '..', 'bt_data'); RES = os.path.join(HERE, 'results'); os.makedirs(RES, exist_ok=True)
TRADE_FROM = pd.Timestamp('2015-01-01'); CAP = 1_000_000.0; COST = 0.003

def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

def load():
    c = core.cfg(); c['data']['path'] = DATA; c['data']['start'] = '2013-01-01'
    os.makedirs(os.path.join(DATA, 'state'), exist_ok=True)
    files = sorted(glob.glob(os.path.join(DATA, 'raw', '*.csv.gz')))
    L = pd.concat([pd.read_csv(f, parse_dates=['date'], dtype={'SYMBOL': str}) for f in files], ignore_index=True)
    log('rows', len(L), 'days', len(files))
    for _, r in core.symbol_changes(c).iterrows():
        m = (L['SYMBOL'] == r['old']) & (L['date'] < r['eff'])
        if m.any(): L.loc[m, 'SYMBOL'] = r['new']
    L = L.sort_values('date').drop_duplicates(['date', 'SYMBOL'], keep='last')
    P = {k: L.pivot(index='date', columns='SYMBOL', values=k).sort_index().astype('float64') for k in ['OPEN', 'HIGH', 'LOW', 'CLOSE', 'TOTTRDVAL']}
    C = P['CLOSE']
    f = core.corporate_factors(c, C)
    adj = f.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    A = (C * adj).where(C > 0)
    O, H, Lo = [(P[k].reindex_like(C) * adj).where(P[k].reindex_like(C) > 0) for k in ['OPEN', 'HIGH', 'LOW']]
    I = pd.read_csv(os.path.join(DATA, 'index.csv'), index_col=0, parse_dates=True)
    I = I.reindex(C.index).ffill()
    return c, A, O, H, Lo, P['TOTTRDVAL'].reindex_like(C), I

UNIV = {'mid': {'min_turnover_cr': 5, 'size_rank': [101, 250]}, 'midsmall': {'min_turnover_cr': 5, 'size_rank': [101, 500]}}
PORTS = [('MID 6', 'mid', 6), ('MID 8', 'mid', 8), ('MID 10', 'mid', 10), ('MID 20', 'mid', 20), ('MID+SMALL 20', 'midsmall', 20)]
STOPS = [('none', None, None), ('fixed 6%', 'fixed', .06), ('fixed 8%', 'fixed', .08), ('fixed 10%', 'fixed', .10),
         ('fixed 15%', 'fixed', .15), ('trail 15%', 'trail', .15), ('trail 20%', 'trail', .20)]
OFFSETS = [0, 5, 10, 15]

def fy_rates(fy):  # fy = year in which the FY starts (FY2018-19 -> 2018)
    if fy >= 2024: return .20, .125, 125000
    if fy >= 2018: return .15, .10, 100000
    return .15, 0.0, 0.0

def simulate(dates, Cx, Ox, Hx, Lx, cols, ranks, expo, sig_days, N, stop, refill, regime, cash_rate=0.0, block=None, block_mode='next'):
    """Daily simulation with numpy arrays. ranks: dict day-index -> list of column indices (best first, up to 60)."""
    keep = 2 * N; cash = CAP; pos = {}  # col -> dict(u, cost, entry_px, entry_day, peak)
    nav = np.empty(len(dates)); trades = []; nstops = 0; pending = None; refill_q = []
    st_cf = 0.0; lt_cf = 0.0; fy_st = 0.0; fy_lt = 0.0; tax_paid = 0.0
    blocked = set(); last_px = {}; stale = {}
    start = int(np.searchsorted(dates.values, TRADE_FROM.to_datetime64()))
    def sell(j, px, d, why):
        nonlocal cash, fy_st, fy_lt, nstops
        p = pos.pop(j); proceeds = p['u'] * px * (1 - COST); cash += proceeds
        g = proceeds - p['cost']
        if (dates[d] - dates[p['entry_day']]).days > 365: fy_lt += g
        else: fy_st += g
        trades.append(proceeds / p['cost'] - 1)
        if why == 'stop': nstops += 1
    def buy(j, amt, d):
        nonlocal cash
        px = Cx[d, j]
        if not (px > 0) or amt <= 0: return
        amt = min(amt, cash)
        if amt <= 0: return
        u = amt * (1 - COST) / px; cash -= amt
        if j in pos:
            p = pos[j]; p['u'] += u; p['cost'] += amt
        else:
            pos[j] = {'u': u, 'cost': amt, 'entry': px, 'day': d, 'entry_day': d, 'peak': px}
    for d in range(start, len(dates)):
        if cash_rate and d > start and cash > 0: cash *= (1 + cash_rate) ** ((dates[d] - dates[d - 1]).days / 365.25)
        # 1) pay tax after FY end (first trading day of April)
        if d > start and dates[d].month == 4 and dates[d - 1].month == 3:
            fy = dates[d].year - 1; sr, lr, ex = fy_rates(fy)
            st = fy_st + st_cf; lt = fy_lt + lt_cf
            if st < 0 and lt > 0: m = min(-st, lt); st += m; lt -= m   # short-term losses also offset long-term gains
            st_cf = min(st, 0.0); lt_cf = min(lt, 0.0)
            tax = max(st, 0.0) * sr + max(lt - ex, 0.0) * lr
            cash -= tax; tax_paid += tax; fy_st = fy_lt = 0.0
        # 2) execute pending rebalance / refills at today's close
        if pending is not None:
            target, ex_ = pending; pending = None
            value = cash + sum(p['u'] * (Cx[d, j] if Cx[d, j] > 0 else last_px.get(j, 0)) for j, p in pos.items())
            w = ex_ / N
            for j in list(pos):
                if j not in target:
                    px = Cx[d, j] if Cx[d, j] > 0 else last_px.get(j, 0); sell(j, px, d, 'rebal')
            for j in target:
                goal = value * w; px = Cx[d, j]
                if not (px > 0): continue
                cur = pos[j]['u'] * px if j in pos else 0.0
                if cur > goal * 1.02 and j in pos:   # trim (treat as partial sale at avg cost)
                    p = pos[j]; frac = (cur - goal) / cur; pr = p['u'] * frac * px * (1 - COST); cb = p['cost'] * frac
                    cash += pr; g = pr - cb
                    if (dates[d] - dates[p['entry_day']]).days > 365: fy_lt += g
                    else: fy_st += g
                    p['u'] *= (1 - frac); p['cost'] -= cb
            for j in target:
                goal = value * w; px = Cx[d, j]
                if not (px > 0): continue
                cur = pos[j]['u'] * px if j in pos else 0.0
                if goal > cur * 1.02 + 1: buy(j, goal - cur, d)
            blocked = set()
        elif refill_q:
            for amt in refill_q:
                cand = [j for j in ranks.get(d - 1, []) if j not in pos and j not in blocked]
                if cand: buy(cand[0], amt, d)
            refill_q = []
        # 3) stops on today's prices (positions bought before today)
        if stop is not None:
            for j in list(pos):
                p = pos[j]
                if p['day'] >= d: continue
                hi, lo, op, cl = Hx[d, j], Lx[d, j], Ox[d, j], Cx[d, j]
                if not (cl > 0): continue
                lvl = p['entry'] * (1 - stop[1]) if stop[0] == 'fixed' else p['peak'] * (1 - stop[1])
                if stop[0] == 'trail' and cl <= lvl:   # trailing: on close
                    amt_before = cash; sell(j, cl, d, 'stop'); blocked.add(j)
                    if refill: refill_q.append(cash - amt_before)
                    continue
                if stop[0] == 'fixed' and lo > 0 and lo <= lvl:
                    px = op if (op > 0 and op < lvl) else lvl
                    amt_before = cash; sell(j, px, d, 'stop'); blocked.add(j)
                    if refill: refill_q.append(cash - amt_before)
                    continue
                if cl > p['peak']: p['peak'] = cl
        # 4) delisted / stale holdings: sold at last close after 10 days without a price
        for j in list(pos):
            if Cx[d, j] > 0: last_px[j] = Cx[d, j]; stale[j] = 0
            else:
                stale[j] = stale.get(j, 0) + 1
                if stale[j] >= 10: sell(j, last_px.get(j, pos[j]['entry']), d, 'delist')
        nav[d] = cash + sum(p['u'] * (Cx[d, j] if Cx[d, j] > 0 else last_px.get(j, 0)) for j, p in pos.items())
        # 5) signals at today's close
        if d in sig_days:
            r = ranks.get(d, []); held = [j for j in pos]
            zone = set(r[:keep]); kept = [j for j in held if j in zone]
            if block is None: target = (kept + [j for j in r if j not in kept])[:N]
            else:   # entry filter: new buys only (holdings are never sold by it); blocked -> next ranked, or slot left in cash
                bad = block(d); target = list(kept); slots = N - len(kept)
                for j in r:
                    if slots <= 0: break
                    if j in kept: continue
                    if j in bad:
                        if block_mode == 'cash': slots -= 1
                        continue
                    target.append(j); slots -= 1
            pending = (set(target), expo[d] if regime else 1.0)
    nav = pd.Series(nav[start:], index=dates[start:])
    return nav, trades, nstops, tax_paid

def stats(nav, bench=None):
    yrs = (nav.index[-1] - nav.index[0]).days / 365.25
    cagr = (nav.iloc[-1] / nav.iloc[0]) ** (1 / yrs) - 1
    dd = (nav / nav.cummax() - 1).min()
    r = nav.pct_change().dropna(); sh = r.mean() / r.std() * math.sqrt(252) if r.std() > 0 else np.nan
    y = nav.resample('YE').last(); y = pd.concat([pd.Series([nav.iloc[0]], index=[nav.index[0]]), y]).pct_change().dropna()
    def part(a, b):
        s = nav[(nav.index >= a) & (nav.index < b)]
        if len(s) < 50: return np.nan
        return (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1
    return {'cagr': cagr, 'maxdd': dd, 'sharpe': sh, 'worst_year': y.min(), 'cagr_2015_20': part('2015-01-01', '2021-01-01'),
            'cagr_2021_now': part('2021-01-01', '2100-01-01')}, y

if __name__ == '__main__':
    t0 = time.time()
    c, A, O, H, Lo, TV, I = load(); log('panel', A.shape)
    F = core.features(A, TV, I)
    dates = A.index; cols = list(A.columns); ci = {s: i for i, s in enumerate(cols)}
    Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
    expo = np.array([1.0 if (pd.isna(b) or a > b) else 0.5 for a, b in zip(F['nifty'].values, F['nifty_dma200'].values)])
    start = int(np.searchsorted(dates.values, (TRADE_FROM - pd.Timedelta(days=10)).to_datetime64()))
    ranks = {}
    rp = os.path.join(DATA, 'ranks_v1.json')
    if os.path.exists(rp): ranks = {k: {int(d): v for d, v in x.items()} for k, x in json.load(open(rp)).items()}
    else:
        for u, P in UNIV.items():
            ranks[u] = {}
            for d in range(start, len(dates)):
                s = core.momentum_scores(F, dates[d], c, P)
                ranks[u][d] = [ci[x] for x in s.index[:60]]
                if d % 250 == 0: log('ranks', u, dates[d].date(), len(ranks[u][d]))
        json.dump(ranks, open(rp, 'w'))
    log('ranks done', time.time() - t0)
    del F
    # signal days: k-th trading day of each month
    mk = pd.Series(range(len(dates)), index=dates)
    sig = {}
    for k in OFFSETS:
        g = mk.groupby([dates.year, dates.month]).nth(k)
        sig[k] = set(int(v) for v in g.values)
    bench = I['NIFTY500'].dropna(); bench = bench[bench.index >= TRADE_FROM]
    rows = []; yearly = {}
    b_st, b_y = stats(bench / bench.iloc[0] * CAP)
    rows.append({'portfolio': 'NIFTY 500 (price, no tax)', 'stop': '', 'after_stop': '', 'market_rule': '', 'offset': 'all', **b_st, 'win_rate': np.nan, 'trades': 0, 'stops': 0})
    n50 = I['NIFTY50'].dropna(); n50 = n50[n50.index >= TRADE_FROM]; s50, _ = stats(n50)
    rows.append({'portfolio': 'NIFTY 50 (price, no tax)', 'stop': '', 'after_stop': '', 'market_rule': '', 'offset': 'all', **s50, 'win_rate': np.nan, 'trades': 0, 'stops': 0})
    for (pname, u, N), (sname, styp, sl), regime in itertools.product(PORTS, STOPS, [True, False]):
        for refill in ([False] if styp is None else [False, True]):
            for k in OFFSETS:
                nav, tr, ns, tax = simulate(dates, Cx, Ox, Hx, Lx, cols, ranks[u], expo, sig[k], N, None if styp is None else (styp, sl), refill, regime)
                st, y = stats(nav)
                key = (pname, sname, 'refill' if refill else 'cash', 'NIFTY<200DMA half' if regime else 'always 100%')
                rows.append({'portfolio': pname, 'stop': sname, 'after_stop': key[2] if styp else '', 'market_rule': key[3], 'offset': k, **st,
                             'win_rate': np.mean(np.array(tr) > 0) if tr else np.nan, 'trades': len(tr), 'stops': ns, 'tax_paid': tax})
                if k == 0: yearly[' | '.join(key)] = y
        log(pname, sname, 'regime' if regime else 'no-regime', f'{time.time()-t0:.0f}s')
    R = pd.DataFrame(rows); R.to_csv(os.path.join(RES, 'stop_runs.csv'), index=False)
    g = R[R['offset'] != 'all'].groupby(['portfolio', 'stop', 'after_stop', 'market_rule'], sort=False)
    S = g.agg(cagr=('cagr', 'mean'), cagr_min=('cagr', 'min'), cagr_max=('cagr', 'max'), maxdd=('maxdd', 'mean'), maxdd_worst=('maxdd', 'min'),
              worst_year=('worst_year', 'mean'), sharpe=('sharpe', 'mean'), cagr_2015_20=('cagr_2015_20', 'mean'), cagr_2021_now=('cagr_2021_now', 'mean'),
              win_rate=('win_rate', 'mean'), trades=('trades', 'mean'), stops=('stops', 'mean')).reset_index()
    S = pd.concat([R[R['offset'] == 'all'].drop(columns=['offset']), S], ignore_index=True)
    S.to_csv(os.path.join(RES, 'stop_summary.csv'), index=False)
    pd.DataFrame(yearly).to_csv(os.path.join(RES, 'stop_yearly_offset0.csv'))
    pct = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
    lines = ['# Stop-loss x portfolio-size backtest (after tax, delisted included, average of 4 rebalance days)', '',
             f'Data {dates[0].date()} to {dates[-1].date()}, trading from {TRADE_FROM.date()}. Run took {time.time()-t0:.0f}s.', '',
             '| Portfolio | Stop | After stop | Market rule | CAGR % | CAGR range % | Max fall % (avg / worst) | Worst year % | 2015-20 % | 2021-now % | Win rate % | Stops |',
             '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for _, r in S.iterrows():
        lines.append(f"| {r['portfolio']} | {r['stop']} | {r['after_stop']} | {r['market_rule']} | {pct(r['cagr'])} | {pct(r.get('cagr_min'))}–{pct(r.get('cagr_max'))} | "
                     f"{pct(r['maxdd'])} / {pct(r.get('maxdd_worst'))} | {pct(r['worst_year'])} | {pct(r['cagr_2015_20'])} | {pct(r['cagr_2021_now'])} | {pct(r['win_rate'])} | {'' if pd.isna(r['stops']) else int(r['stops'])} |")
    open(os.path.join(RES, 'stop_summary.md'), 'w').write('\n'.join(lines) + '\n')
    log('done', time.time() - t0)
