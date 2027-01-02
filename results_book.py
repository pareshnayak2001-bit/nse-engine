#!/usr/bin/env python3
"""📣 RESULTS JUMP 10 — PAPER book that buys strong shares after good results. Never touches MID 10 / GROWTH 10.

2 Jan 2027, PARESH chose "Start it on paper" (backtest/moreways/README.md: 25.8%/yr Jul 2010-2026 after costs + tax with gold traded a day after the signal, worst fall -25%;
behind MID 10 since 2018, and the best of 54 settings, so it has to prove itself on new results first).
Rules, same as the test:
  Signal   the share is in the top 50 by the live momentum rule (size rank 101-500, >= Rs 5 Cr/day) and its two-day move around its results board
           meeting (close of the day after against close of the day before) beats the average liquid share by 5% or more.
  Buy      next session's open, 10 places of a tenth of the book each, strongest momentum first; not if it opens locked at the upper circuit.
           No buying while the market rule is off (breadth two-step or the crash rule, as in MID 10); idle money is then in GOLDBEES.
  Sell     next open after 63 sessions, or after a week that closes with the weekly SuperTrend(10,3) down.
  Costs    0.3% a side. Idle cash earns 6% a year, like a liquid fund (as in the test; the book is only about half invested on average).
Results dates: the board-meeting notices in NSE's daily files (the test's source) + the collector's NSE feed, kept in state/results_meetings.csv.
Outputs: state/results_paper.json (book), paper_log_results10.csv, paper_nav_results10.csv, its page in state/live_app.json.
"""
import os, io, re, glob, json, zipfile, datetime as dt
import numpy as np, pandas as pd
import core

ID, TITLE = 'results10', '📣 RESULTS JUMP 10'
RULE = 'Strong shares (top 50 by momentum, mid + small caps) that beat the market by 5%+ over the two days around their results · bought at the next open · 10 places · sold after 63 trading days or when the weekly SuperTrend turns down · gold when the market rule is off · paper only'
CAPITAL, COST, JUMP, HOLD, N, CASH_RATE = 1_000_000, 0.003, 0.05, 63, 10, 0.06
START = '2027-01-01'          # first buys can come from the January 2027 results
PF = dict(id=ID, min_turnover_cr=5, size_rank=[101, 500], regime='breadth200_twostep', crash_rule={'fall': 0.07, 'days': 5, 'out_days': 20})
P = lambda f: core.paper_path(f)

# ───────────────────────── results dates ─────────────────────────
REC = re.compile(r'^\s*(\S.{1,110}?)\s+([A-Z0-9][A-Z0-9&\-]{0,14})\s+: (.*)$')
DAY = re.compile(r'(\d{1,2}[- ][A-Za-z]{3}[a-z]*[- ,]+\d{4}|[A-Z][a-z]+ \d{1,2}, \d{4})')

def notices(text, kind):
    """[(symbol, meeting date text)] of board meetings called for results, from one NSE text file (kind 'bm' = board meetings, 'an' = announcements)."""
    R, cur = [], None
    for l in text.split('\n'):
        m = REC.match(l)
        if m: cur = [m[2], m[3]]; R.append(cur)
        elif cur and len(cur[1]) < 900: cur[1] += ' ' + l.strip()
    out = []
    for s, t in R:
        u = t.lower()
        if 'result' not in u: continue
        if kind == 'bm': k = DAY.match(t)
        else: k = DAY.search(t[u.index('to be held on'):]) if 'board meeting' in u and 'to be held on' in u else None
        if k: out.append((s, k[1]))
    return out

def from_zip(raw):
    out = []; z = zipfile.ZipFile(io.BytesIO(raw))
    for n in z.namelist():
        b = os.path.basename(n).lower()
        if b[:2] in ('an', 'bm') and b.endswith('.txt'): out += notices(z.read(n).decode('latin1'), b[:2])
    return out

def from_collector(files):
    out = []
    for f in files:
        try: A = pd.read_csv(f, dtype=str)
        except Exception: continue
        A = A[(A['feed'] == 'Board_Meetings') & A['symbol'].notna() & A['subject'].fillna('').str.contains('result', case=False)]
        for s, x, p in zip(A['symbol'], A['subject'], A['pub']):
            k = re.search(r'Meeting Date: (\S+)', x)
            if k: out.append((s, k[1], p))
    return out

def rows(pairs, seen):
    d = pd.DataFrame(pairs, columns=['symbol', 'meeting']); d['meeting'] = pd.to_datetime(d['meeting'], errors='coerce', format='mixed', dayfirst=True)
    d['notice'] = pd.to_datetime(seen, errors='coerce', format='mixed', dayfirst=True).normalize() if not isinstance(seen, list) else pd.to_datetime(pd.Series(seen), errors='coerce', format='mixed', dayfirst=True).dt.normalize()
    d = d.dropna(); return d[(d.meeting >= d.notice) & (d.meeting < d.notice + pd.Timedelta(days=60))]

def meetings(days, back=45):
    """Results meetings known so far. Reads the NSE daily files of the last `back` sessions that were not read yet (one small file a day)."""
    p, q = P('results_meetings.csv'), P('results_meetings_days.json')
    M = pd.read_csv(p, parse_dates=['meeting', 'notice']) if os.path.exists(p) else pd.DataFrame(columns=['symbol', 'meeting', 'notice'])
    done = set(json.load(open(q))) if os.path.exists(q) else set(); new = [M] if len(M) else []; bad = 0
    for d in days[-back:]:
        k = f'{d:%Y-%m-%d}'
        if k in done: continue
        if bad >= 4: break          # NSE not answering: the next run reads the rest
        try: raw = core.http_get(f'https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{d:%d%m%y}.zip', tries=2); x = from_zip(raw) if raw else None
        except Exception as e: core.log.warning('results dates %s: %s', k, e); x = None
        if x is None: bad += 1; continue
        done.add(k); new.append(rows(x, d))
    c = from_collector(sorted(glob.glob(os.path.join(core.HERE, 'collect', 'announcements', '*.csv')))[-3:])
    if c: new.append(rows([(a, b) for a, b, _ in c], [z for _, _, z in c]))
    if new: M = pd.concat(new, ignore_index=True)
    M = M.sort_values('notice').drop_duplicates(['symbol', 'meeting']).sort_values(['meeting', 'symbol'])
    M = M[M['meeting'] >= days[-1] - pd.Timedelta(days=150)]
    M.to_csv(p, index=False); json.dump(sorted(done)[-120:], open(q, 'w')); return M

def rename(c, M):
    for _, r in core.symbol_changes(c).iterrows(): M.loc[(M['symbol'] == r['old']) & (M['meeting'] < r['eff']), 'symbol'] = r['new']
    return M

# ───────────────────────── signals ─────────────────────────
def first_meetings(M, D):
    """{session index of the day AFTER the results: [symbols]}; a second meeting within 20 sessions of the last one is the same results."""
    out, last = {}, {}
    for s, m in sorted(zip(M['symbol'], M['meeting']), key=lambda x: x[1]):
        i = int(np.searchsorted(D.values, np.datetime64(m)))
        if i - last.get(s, -99) <= 20: continue
        last[s] = i; out.setdefault(i + 1, []).append(s)
    return out

def signals(c, F, D, FM, i):
    """Shares to buy at the open after session i: [(symbol, jump)], strongest momentum first."""
    syms = [s for s in FM.get(i, []) if s in F['C'].columns]
    if i < 2 or not syms: return []
    t = D[i]; C = F['C']; r = C.iloc[i] / C.iloc[i - 2] - 1
    el = (F['n'].iloc[i] >= 250) & (C.iloc[i] >= 20) & (F['adv'].iloc[i] >= 5e7); r = r - r[el].mean()
    top = list(core.momentum_scores(F, t, c, PF).index[:50])
    return [(s, float(r[s])) for s in top if s in syms and r[s] >= JUMP]

# ───────────────────────── the book ─────────────────────────
def new_book(start=START): return {'start': start, 'done': start, 'cash': float(CAPITAL), 'gold_units': 0.0, 'pos': {}, 'closed': [], 'signals': [], 'log': [], 'nav': [], 'exposure': 1.0}

def value(B, i, X):
    g = X['gold'](X['D'][i]) if B['gold_units'] else 0
    if g: B['gold_px'] = g
    return B['cash'] + B['gold_units'] * float(B.get('gold_px') or 0) + sum(p['qty'] * p['last'] for p in B['pos'].values())

def step(B, i, X):
    """One session. X: D dates, C/H/L prices, T traded, ci column index, sig(i), expo(i), st(i), open(i) = open / close, gold(date)."""
    D, C, T, H, L, ci = X['D'], X['C'], X['T'], X['H'], X['L'], X['ci']; ds = str(D[i].date()); e = X['expo'](i - 1)
    def log(s, a, px, q, why=''): B['log'].append({'signal_date': str(D[i - 1].date()), 'exec_date': ds, 'symbol': s, 'action': a + (f' ({why})' if why else ''), 'exec_price': round(float(px), 2), 'weight_%': '', 'value_rs': round(q * float(px)), 'rank': '', 'fscore': ''})
    sig = X['sig'](i - 1); sells = [s for s, p in B['pos'].items() if p.get('out')]
    op = X['open'](i) if sells or (sig and e >= 1) else {}      # may raise when NSE's file can't be read: nothing of the day is booked then
    B['cash'] *= (1 + CASH_RATE) ** ((D[i] - D[i - 1]).days / 365.25); v0 = value(B, i - 1, X)
    for s, p in list(B['pos'].items()):
        j = ci.get(s); ok = j is not None and T[i, j]
        if not p.get('out') or not (ok or p.get('stale', 0) >= 10): continue
        px = C[i, j] * op.get(s, 1.) if ok else p['last']; got = p['qty'] * px * (1 - COST); B['cash'] += got; del B['pos'][s]
        B['closed'].append({'symbol': s, 'in': p['date'], 'entry': round(p['entry'], 2), 'out': ds, 'exit': round(float(px), 2), 'why': p['out'], 'pnl': round(got - p['cost']), 'pnl_pct': round(100 * (got / p['cost'] - 1), 1), 'days': p['days'] + 1, 'jump': p['jump']})
        log(s, 'SELL', px, p['qty'], p['out'])
    if e >= 1 and B['gold_units']: sell_gold(B, i, X)
    for s, jump in sig:
        note = None
        if e < 1: note = 'not bought: market rule off'
        elif s in B['pos']: note = 'already held'
        elif len(B['pos']) >= N: note = 'not bought: 10 places full'
        else:
            j = ci[s]; o = C[i, j] * op.get(s, np.nan)
            if not (T[i, j] and np.isfinite(o)): note = 'not bought: no trade'
            elif H[i, j] <= L[i, j] * 1.002 and C[i, j] / C[i - 1, j] - 1 > .015: note = 'not bought: locked at the upper circuit'
            else:
                q = int(min(v0 / N, B['cash']) * (1 - COST) / o)
                if q <= 0: note = 'not bought: no cash'
                else:
                    cost = q * o * (1 + COST); B['cash'] -= cost; B['pos'][s] = {'date': ds, 'qty': q, 'entry': float(o), 'cost': cost, 'last': float(o), 'days': -1, 'jump': round(100 * jump, 1)}; log(s, 'BUY', o, q); note = 'bought'
        B['signals'].append([str(D[i - 1].date()), s, round(100 * jump, 1), note])
    if e < 1 and B['cash'] > CAPITAL * .01:
        g = X['gold'](D[i])
        if g: q = B['cash'] * (1 - COST) / g; B['gold_units'] += q; B['gold_px'] = g; B['cash'] = 0.0; log('GOLDBEES', 'BUY', g, q, 'market rule off')
    W = X['st'](i) if B['pos'] else {}
    for s, p in B['pos'].items():
        j = ci.get(s); p['days'] += 1
        if j is not None and T[i, j]: p['stale'] = 0; p['last'] = float(C[i, j])
        else: p['stale'] = p.get('stale', 0) + 1
        w = W.get(s)
        if w: p['exit'] = round(w['level'], 2)
        if p.get('out'): continue
        if w and not w['up'] and str(w['week_end']) >= p['date']: p['out'] = 'weekly SuperTrend down'
        elif p['days'] >= HOLD - 1: p['out'] = f'{HOLD} trading days over'
        elif p['stale'] >= 20: p['out'] = 'no trading'
    B['exposure'] = X['expo'](i); B['value'] = value(B, i, X); B['done'] = ds

def sell_gold(B, i, X):
    """Gold is sold for the morning's buys at the last known close, so the book never counts money twice."""
    g = X['gold'](X['D'][i - 1]) or B.get('gold_px')
    if g: B['cash'] += B['gold_units'] * g * (1 - COST); B['log'].append({'signal_date': str(X['D'][i - 1].date()), 'exec_date': str(X['D'][i].date()), 'symbol': 'GOLDBEES', 'action': 'SELL (market rule on)', 'exec_price': round(g, 2), 'weight_%': '', 'value_rs': round(B['gold_units'] * g), 'rank': '', 'fscore': ''}); B['gold_units'] = 0.0

def opens(d):
    """{symbol: open / close} of day d from NSE's bhavcopy (the engine's stored daily files keep no open price)."""
    raw = core.http_get(core.bhav_url(d.date()), tries=3)
    if not raw: raise RuntimeError(f'no opening prices for {d.date()}')
    z = zipfile.ZipFile(io.BytesIO(raw)); x = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str); x.columns = [k.strip() for k in x.columns]
    x = x.rename(columns={'TckrSymb': 'SYMBOL', 'SctySrs': 'SERIES', 'OpnPric': 'OPEN', 'ClsPric': 'CLOSE'}); x = x[x['SERIES'].str.strip().isin(core.SERIES)]
    return dict(zip(x['SYMBOL'].str.strip(), pd.to_numeric(x['OPEN'], errors='coerce') / pd.to_numeric(x['CLOSE'], errors='coerce')))

def inputs(c, M, A, TV, I, Q):
    F = core.features(A, TV, I); D = A.index; FM = first_meetings(M, D); cols = list(A.columns)
    fr = lambda k: Q[k].reindex(index=D, columns=cols); Cf = F['C']; memo = {}
    def st(i):
        t = D[i]
        if t not in memo: memo.clear(); memo[t] = core.weekly_supertrend_frames(*[fr(k).loc[:t] for k in ('Close', 'High', 'Low')])
        return memo[t]
    return dict(D=D, C=Cf.to_numpy(float), T=fr('Close').notna().to_numpy(), open=lambda i: opens(D[i]), H=fr('High').to_numpy(float), L=fr('Low').to_numpy(float), ci={s: k for k, s in enumerate(cols)},
                sig=lambda i: signals(c, F, D, FM, i), expo=lambda i: core.exposure(F, D[i], c, PF), st=st, gold=core.gold_price, FM=FM)

def run(B, X):
    """Every session after the last one done (a skipped evening is caught up)."""
    D = X['D']
    for i in range(1, len(D)):
        if str(D[i].date()) <= B['done']: continue
        step(B, i, X); yield i

def main():
    c = core.cfg(); core.setup_logging(c, 'results_book'); A, TV = core.build_panel(c); I = core.load_index(c); t = A.index[-1]; core.AS_OF['day'] = t
    Q = core.build_ohlv(c, cal_days=int(c['data'].get('history_days', 600))); M = rename(c, meetings(A.index)); X = inputs(c, M, A, TV, I, Q)
    p = P('results_paper.json'); B = json.load(open(p)) if os.path.exists(p) else new_book(); n5 = I['NIFTY500'].dropna()
    if not B.get('bench0'): b = n5[n5.index <= pd.Timestamp(B['start'])]; B['bench0'] = {'NIFTY500': float(b.iloc[-1])} if len(b) else {}
    for s, ps in B['pos'].items(): core.adjust_position(ps, s, t)
    b0 = B['bench0'].get('NIFTY500')
    it = run(B, X)
    while True:
        keep = json.dumps(B, default=float)
        try: i = next(it, None)
        except Exception as x: B = json.loads(keep); core.log.error('results book stopped after %s, the next run tries again: %s', B['done'], x); break
        if i is None: break
        d = X['D'][i]; b = n5[n5.index <= d]
        B['nav'].append([B['done'], round(B['value']), round(100 * (B['value'] / CAPITAL - 1), 2), round(100 * (float(b.iloc[-1]) / b0 - 1), 2) if b0 and len(b) else None, len(B['pos'])])
    B['next'] = [[s, round(100 * j, 1)] for s, j in X['sig'](len(A) - 1) if s not in B['pos']] if B['exposure'] >= 1 else []; B['signal_date'] = str(t.date())
    B['results_soon'] = int(((M['meeting'] > t) & (M['meeting'] <= t + pd.Timedelta(days=14))).sum())
    json.dump(B, open(p, 'w'), indent=1, default=float)
    pd.DataFrame(B['log'], columns=['signal_date', 'exec_date', 'symbol', 'action', 'exec_price', 'weight_%', 'value_rs', 'rank', 'fscore']).to_csv(os.path.join(core.HERE, f'paper_log_{ID}.csv'), index=False)
    pd.DataFrame([[d, v, r, n, '', h] for d, v, r, n, h in B['nav']], columns=['date', 'paper_value_rs', 'paper_return_%', 'nifty500_return_%', 'mom30_return_%', 'holdings']).to_csv(os.path.join(core.HERE, f'paper_nav_{ID}.csv'), index=False)
    patch_app(); core.log.info('results book: value %s, %d held, buys next open: %s; %d results meetings in the next 14 days', round(B.get('value', CAPITAL)), len(B['pos']), B['next'] or 'none', B['results_soon'])

# ───────────────────────── live app ─────────────────────────
def app_port(keys=None):
    """The book as a portfolio for the app's Paper tab (same shape as run_monthly.port)."""
    if not os.path.exists(P('results_paper.json')): return None
    B = json.load(open(P('results_paper.json')))
    if keys is None:
        try: keys = {s: v[0] for s, v in json.load(open(P('nse_symbols.json'))).items()}
        except Exception: keys = {}
    rows = [{'sym': s, 'key': keys.get(s), 'units': float(p['qty']), 'entry': round(p['entry'], 2), 'since': p['date'], 'exit': p.get('exit'), 'peak': None, 'last': round(p['last'], 2), 'jump': p['jump'], 'left': max(HOLD - 1 - p['days'], 0), 'out': p.get('out')} for s, p in sorted(B['pos'].items())]
    return {'id': ID, 'title': TITLE, 'rule': RULE, 'final': False, 'capital': float(CAPITAL), 'cash': float(B['cash']), 'start': B['start'], 'bench0': B.get('bench0') or {}, 'exposure': float(B['exposure']),
            'gold_units': float(B['gold_units']), 'pending': bool(B.get('next')), 'rows': rows, 'targets': [s for s, _ in B.get('next') or []], 'signal_date': B.get('signal_date'), 'results_soon': B.get('results_soon'),
            'recent': B['signals'][-12:][::-1], 'closed': B['closed'][-20:][::-1], 'nav': [r[:4] for r in B['nav']][-120:]}

def patch_app():
    """Put the fresh book into state/live_app.json (written earlier in the evening by run_monthly) without a full rebuild."""
    p = P('live_app.json'); b = app_port()
    if not b or not os.path.exists(p): return
    J = json.load(open(p)); J['ports'] = [q for q in J.get('ports', []) if q.get('id') != ID] + [b]; json.dump(J, open(p, 'w'), separators=(',', ':'), default=str)

if __name__ == '__main__': main()
