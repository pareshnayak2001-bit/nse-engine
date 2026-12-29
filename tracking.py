#!/usr/bin/env python3
"""Tracking tabs (17 Dec 2026, PARESH's queue item 5 + 6). Info only: nothing here changes a pick.

 🧾 PICKS LOG       append-only record of every list the engine produced: MID 10 (both halves), GROWTH 10, and a "MID 30" (the top 30
                    of the MID 10 ranking on each MID 10 signal day). One row per stock per signal: date, list, rank, symbol, price,
                    action. Also NEMOTRON 30 (nemotron.py, weekly) and RERATING 15 (rerating.py, new re-rating signals by day). Rows are never rewritten, so the record can't be tidied up after the fact.  -> state/picks_log.csv
 📊 COHORTS         every signal date's list followed as a group: equal-weight return since the signal close vs NIFTY 500 over the
                    same days, % of stocks beating it, and the 1 / 3 / 6-month marks once reached.  -> state/cohorts.csv
 📓 TRADE JOURNAL   every real-money paper trade (MID 10 A + B, GROWTH 10) as a round trip: bought, sold, why, days held, return %
                    (open trades marked to today's close).  -> state/trade_journal.csv

Called from run_monthly.py: log_picks() inside make_signal, write() after all portfolios have run."""
import os, json
import numpy as np, pandas as pd
import core, outputs

PICKS = 'picks_log.csv'
LABEL = {'mid10': 'MID 10', 'mid10b': 'MID 10 B', 'growth10': 'GROWTH 10'}
REAL = ('mid10', 'mid10b', 'growth10')
COLS = ['signal_date', 'list', 'rank', 'symbol', 'price', 'action', 'logged']

def log_picks(P, t, target, ranked_f, px, buys):
    """Append the signal's list (and MID 30 for the MID 10 day-1 signal). Rows already logged for the same date + list are skipped."""
    pid = P.get('id')
    if pid not in LABEL: return
    path = core.paper_path(PICKS); d = str(pd.Timestamp(t).date())
    old = pd.read_csv(path, dtype=str) if os.path.exists(path) else pd.DataFrame(columns=COLS)
    have = set(zip(old['signal_date'], old['list']))
    ranks = {s: i + 1 for i, s in enumerate(ranked_f.index)}
    price = lambda s: round(float(px[s]), 2) if s in px.index and pd.notna(px[s]) else ''
    now = pd.Timestamp.now(tz='Asia/Kolkata').strftime('%Y-%m-%d %H:%M')
    rows = []
    if (d, LABEL[pid]) not in have:
        rows += [[d, LABEL[pid], ranks.get(s, ''), s, price(s), 'BUY' if s in buys else 'HOLD', now] for s in target]
    if pid == 'mid10' and (d, 'MID 30') not in have:
        rows += [[d, 'MID 30', i + 1, s, price(s), '', now] for i, s in enumerate(ranked_f.index[:30])]
    if rows:
        pd.DataFrame(rows, columns=COLS).to_csv(path, mode='a', header=not os.path.exists(path), index=False)
        core.log.info('picks log: +%d rows (%s)', len(rows), d)

def cohorts(C, n5):
    path = core.paper_path(PICKS)
    if not os.path.exists(path): return pd.DataFrame()
    L = pd.read_csv(path, dtype={'symbol': str}); L['price'] = pd.to_numeric(L['price'], errors='coerce')
    t = C.index[-1]; out = []
    for (d, lst), g in L.groupby(['signal_date', 'list'], sort=False):
        d0 = pd.Timestamp(d)
        if d0 not in C.index: continue
        i0 = C.index.get_loc(d0)
        if lst == 'RERATING 15': g = g.assign(price=[C.iat[i0, C.columns.get_loc(s)] if s in C.columns else np.nan for s in g['symbol']])   # its price is that day's close: take it split-adjusted
        row = {'signal_date': d, 'list': lst, 'stocks': len(g)}
        g = g.assign(price=[p if lst == 'RERATING 15' else core.adj_price(s, d, p) for s, p in zip(g['symbol'], g['price'])])   # splits since the signal day
        def ret(i):
            r = [C.iat[i, C.columns.get_loc(s)] / p - 1 for s, p in zip(g['symbol'], g['price']) if s in C.columns and p > 0 and pd.notna(C.iat[i, C.columns.get_loc(s)])]
            b = n5.iloc[i] / n5.iloc[i0] - 1
            return (np.mean(r) if r else np.nan), b, (np.mean([x > b for x in r]) if r else np.nan)
        r, b, w = ret(len(C.index) - 1)
        row.update({'days': len(C.index) - 1 - i0, 'return_%': r * 100, 'nifty500_%': b * 100, 'excess_%': (r - b) * 100, 'beat_%': w * 100})
        for lab, k in (('1M', 21), ('3M', 63), ('6M', 126)):
            if i0 + k < len(C.index):
                r_, b_, _ = ret(i0 + k); row[f'{lab} excess_%'] = (r_ - b_) * 100
        out.append(row)
    return pd.DataFrame(out)

def journal(C, c):
    rows = []
    PP = {p['id']: p for p in c.get('portfolios', [])}
    for pid in REAL:
        if pid not in PP: continue
        lp = os.path.join(core.HERE, core.paper_file(PP[pid], 'paper_log.csv'))
        if not os.path.exists(lp): continue
        L = pd.read_csv(lp, dtype={'symbol': str})
        L = L[L['action'].astype(str).str.contains('BUY|SELL', na=False) & (L['symbol'] != PP[pid].get('gold', 'GOLDBEES'))].copy(); L['exec_price'] = pd.to_numeric(L['exec_price'], errors='coerce')
        openp = {}
        for r in L.itertuples():
            a = str(r.action)
            if a.startswith('BUY'):
                if r.symbol not in openp: openp[r.symbol] = {'bought': r.exec_date, 'buy': r.exec_price, 'rank': r.rank}
            elif 'SELL' in a and r.symbol in openp:
                o = openp.pop(r.symbol)
                u = a.upper(); o['buy'] = round(core.adj_price(r.symbol, o['bought'], o['buy'], r.exec_date), 2)
                why = ('weekly SuperTrend exit' if 'SUPERTREND' in u else 'results-day fall' if 'RESULTS' in u else 'trailing stop' if 'STOP' in u else 'rebalance (left the list)')
                rows.append({'portfolio': LABEL[pid], 'symbol': r.symbol, 'bought': o['bought'], 'buy_price': o['buy'], 'sold': r.exec_date, 'sell_price': r.exec_price, 'why_sold': why,
                             'days': (pd.Timestamp(r.exec_date) - pd.Timestamp(o['bought'])).days, 'return_%': (r.exec_price / o['buy'] - 1) * 100, 'entry_rank': o['rank']})
        for s, o in openp.items():
            o['buy'] = round(core.adj_price(s, o['bought'], o['buy']), 2)
            cl = C[s].dropna().iloc[-1] if s in C.columns and C[s].notna().any() else np.nan
            rows.append({'portfolio': LABEL[pid], 'symbol': s, 'bought': o['bought'], 'buy_price': o['buy'], 'sold': 'open', 'sell_price': cl, 'why_sold': '',
                         'days': (C.index[-1] - pd.Timestamp(o['bought'])).days, 'return_%': (cl / o['buy'] - 1) * 100, 'entry_rank': o['rank']})
    return pd.DataFrame(rows)

def write(c, F, I):
    C = F['C']; n5 = I['NIFTY500'].reindex(C.index).ffill()
    R = cohorts(C, n5); J = journal(C, c)
    rnd = lambda D: D.round(2) if len(D) else D
    if len(R): rnd(R).to_csv(core.paper_path('cohorts.csv'), index=False)
    if len(J): rnd(J).to_csv(core.paper_path('trade_journal.csv'), index=False)
    f = lambda x: '' if x is None or (isinstance(x, float) and not np.isfinite(x)) else (round(x, 1) if isinstance(x, float) else x)
    try:
        if os.path.exists(core.paper_path(PICKS)):
            L = pd.read_csv(core.paper_path(PICKS), dtype=str).fillna('').iloc[::-1].head(1500)
            outputs.sheet(c, COLS, L.values.tolist(), ['🧾 PICKS LOG — every list the engine produced, newest first. Append-only (state/picks_log.csv); rows are never edited.',
                          'MID 30 = top 30 of the MID 10 ranking on each MID 10 day-1 signal; RERATING 15 = new re-rating signals (P/E +15% in a month after EPS growth, above the 200-day average). Tracking only, not portfolios.'], tab='🧾 PICKS LOG')
        if len(R):
            hdr = ['signal_date', 'list', 'stocks', 'days', 'return_%', 'nifty500_%', 'excess_%', 'beat_%', '1M excess_%', '3M excess_%', '6M excess_%']
            R2 = R.reindex(columns=hdr).iloc[::-1]
            def avg(g, k):   # weighted by stocks: RERATING 15 has days with 1 signal and days with 5; the other lists have equal sizes
                g = g[g[k].notna()]; return np.average(g[k], weights=g['stocks']) if len(g) else np.nan
            summ = pd.DataFrame({l: {'n': len(g), 'ex': avg(g, 'excess_%'), 'beat': avg(g, 'beat_%')} for l, g in R.groupby('list')}).T
            outputs.sheet(c, hdr, [[f(x) for x in r] for r in R2.values.tolist()],
                          ['📊 COHORTS — each signal date\'s list followed as a group (equal weight, from the signal-day close, no costs) vs NIFTY 500.',
                           'So far: ' + '; '.join(f"{k}: {int(v.n)} cohorts, avg {v.ex:+.1f} pts vs NIFTY 500, {v.beat:.0f}% of stocks beat it" for k, v in summ.iterrows())], tab='📊 COHORTS')
        if len(J):
            hdr = ['portfolio', 'symbol', 'bought', 'buy_price', 'sold', 'sell_price', 'why_sold', 'days', 'return_%', 'entry_rank']
            done = J[J['sold'] != 'open']
            line = (f"Closed trades: {len(done)}, win rate {100 * (done['return_%'] > 0).mean():.0f}%, avg win {done.loc[done['return_%'] > 0, 'return_%'].mean():+.1f}%, "
                    f"avg loss {done.loc[done['return_%'] <= 0, 'return_%'].mean():+.1f}%") if len(done) else 'No closed trades yet.'
            outputs.sheet(c, hdr, [[f(x) for x in r] for r in J.reindex(columns=hdr).values.tolist()],
                          ['📓 TRADE JOURNAL — real-money system (MID 10 A + B, GROWTH 10) paper trades, open ones at today\'s close.', line], tab='📓 TRADE JOURNAL')
    except Exception as e: core.log.error('tracking tabs failed: %s', e)
    core.log.info('tracking: %d cohorts, %d journal rows', len(R), len(J))
