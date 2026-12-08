#!/usr/bin/env python3
"""🎯 Tight setups (Manas Arora style) backtest + three quick checks for the app's new screens. Research only.

8 Dec 2026, PARESH: "this type of shares in a screen, paper trade and back test them" (MARINE: bought 450-457, stop 438),
plus a Buy/Watch/Avoid verdict, the Breadth Ledger read and "EPS rising, PE falling".

1) Tight-setup SWING SYSTEM, the exact live code (tight_setups.scan / manage): Rs 10 lakh, 1% of equity risked per trade,
   max 20% in one stock, max 10 open (best RS first), buy-stop at the pivot next session (open if it gaps above, skipped if
   it opens > 4% above the pivot), stop at the 5-day low, same-day stop-outs counted as losses. Costs 0.2% per side.
   STCG tax each 31 March on the year's net gain (15%, 20% from FY2024-25), losses carried forward. Idle cash earns 0.
   Exits: ma20 / e10 / half3r / ma50 / time20 (see tight_setups.manage). Market filters: none; Ledger label Healthy or
   better; not Soft/Broad weakness. Also 0.5% risk with 20 open. Jan 2015 to now, delisted stocks included.
2) VERDICT check (technical part): each month, liquid stocks split into BUY-tech (uptrend template + RS >= 80 + within
   15% of the 52-week high), AVOID-tech (below a falling 200-day average, or RS < 30), WATCH (the rest); and tight setups.
   Average / median next 1, 3, 6-month returns and share beating NIFTY 500.
3) BREADTH LEDGER label check: NIFTY 500's next 1 and 3-month return by the day's label.
4) EPS RISING + PE FALLING check (Screener chart data, TTM EPS; points used 60 days after their date to avoid look-ahead):
   each month, stocks with TTM EPS up vs 3 and 6 months ago, +15% vs a year ago, and P/E 10%+ lower than a year ago, vs all
   stocks with EPS data. Same forward returns.
Outputs: backtest/results/tight_summary.md, tight_runs.csv, tight_bt.json (for the app), tight_trades_best.csv.
"""
import os, sys, json, time, math, re, threading, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb
import core, tight_setups as T

RES = sb.RES; FROM = pd.Timestamp('2015-01-01'); CAP = 1_000_000.0
log = sb.log


def fy(d): return d.year if d.month >= 4 else d.year - 1


def simulate(D, kind, filt, risk=0.01, maxpos=10, mw=0.20):
    dates = D['dates']; C, O, H, L = D['C'], D['O'], D['H'], D['L']
    setup, piv, stp, rs = D['setup'], D['pivot'], D['stop'], D['rs']; s20, s50, e10 = D['s20'], D['s50'], D['e10']; lab = D['score']
    cash = CAP; pos = {}; nav = np.full(len(dates), np.nan); trades = []
    gains = 0.0; carry = 0.0; cur_fy = None; inv = 0
    start = int(np.searchsorted(dates.values, FROM.to_datetime64()))
    for i in range(start, len(dates)):
        d = dates[i]
        if cur_fy is None: cur_fy = fy(d)
        if fy(d) != cur_fy:      # 31 March: pay STCG on the year's net gain
            st, _, _ = sb.fy_rates(cur_fy); net = gains + carry
            if net > 0: cash -= st * net; carry = 0.0
            else: carry = net
            gains = 0.0; cur_fy = fy(d)
        for j, p in list(pos.items()):
            h = H[i, j]
            if not np.isfinite(h):
                p['stale'] = p.get('stale', 0) + 1
                if p['stale'] >= 10:      # suspended / delisted: out at the last price
                    px = p['last']; cash += p['qty'] * px * (1 - T.COST); g = p['qty'] * (px * (1 - T.COST) - p['entry'] * (1 + T.COST)) + p.get('realised', 0)
                    gains += g; trades.append((p['i'], i, j, p['entry'], px, g, (px - p['entry']) / p['r'], 'no prices', lab[p['i'] - 1])); del pos[j]
                continue
            p['stale'] = 0; o = O[i, j] if np.isfinite(O[i, j]) else C[i - 1, j]; c = C[i, j]; p['last'] = c
            ex, why = T.manage(kind, p, o, h, L[i, j], c, s20[i, j], s50[i, j], e10[i, j])
            if isinstance(ex, tuple):
                q = p['qty'] // 2; cash += q * ex[1] * (1 - T.COST); g = q * (ex[1] * (1 - T.COST) - p['entry'] * (1 + T.COST)); gains += g
                p['qty'] -= q; p['realised'] = p.get('realised', 0) + g; continue
            if ex is not None:
                cash += p['qty'] * ex * (1 - T.COST); g = p['qty'] * (ex * (1 - T.COST) - p['entry'] * (1 + T.COST))
                gains += g; trades.append((p['i'], i, j, p['entry'], ex, g + p.get('realised', 0), (ex - p['entry']) / p['r'], why, lab[p['i'] - 1])); del pos[j]
        eq = cash + sum(p['qty'] * (C[i, j] if np.isfinite(C[i, j]) else p['last']) for j, p in pos.items())
        ok_mkt = filt == 'none' or (np.isfinite(lab[i - 1]) and (lab[i - 1] >= 2 if filt == 'healthy' else lab[i - 1] >= -1))
        if ok_mkt and len(pos) < maxpos:
            js = np.where(setup[i - 1])[0]
            cand = sorted((-rs[i - 1, j], j) for j in js if j not in pos and np.isfinite(H[i, j]) and H[i, j] >= piv[i - 1, j])
            for _, j in cand:
                if len(pos) >= maxpos: break
                pv, sp = piv[i - 1, j], stp[i - 1, j]; o = O[i, j] if np.isfinite(O[i, j]) else pv
                if o > pv * 1.04: continue
                ent = max(pv, o); r = ent - sp
                if r <= 0: continue
                qty = int(min(eq * risk / r, eq * mw / ent, cash / (ent * (1 + T.COST))))
                if qty <= 0: continue
                cash -= qty * ent * (1 + T.COST)
                if L[i, j] <= sp:
                    cash += qty * sp * (1 - T.COST); g = qty * (sp * (1 - T.COST) - ent * (1 + T.COST)); gains += g
                    trades.append((i, i, j, ent, sp, g, -1.0, 'stop same day', lab[i - 1])); continue
                pos[j] = dict(i=i, entry=ent, stop=sp, r=r, qty=qty, peak=H[i, j], days=0, last=C[i, j])
        inv += bool(pos)
        nav[i] = cash + sum(p['qty'] * (C[i, j] if np.isfinite(C[i, j]) else p['last']) for j, p in pos.items())
    v = pd.Series(nav[start:], index=dates[start:])
    st, _, _ = sb.fy_rates(cur_fy); open_gain = sum(p['qty'] * ((C[len(dates) - 1, j] if np.isfinite(C[len(dates) - 1, j]) else p['last']) - p['entry']) for j, p in pos.items())
    net = gains + carry + open_gain
    if net > 0: v.iloc[-1] -= st * net      # sell everything at the end, after tax
    return v, trades, inv / max(1, len(dates) - start)


def tstats(v, trades):
    s, y = sb.stats(v)
    R = np.array([t[6] for t in trades]) if trades else np.array([])
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    return dict(cagr=s['cagr'], a=s['cagr_2015_20'], b=s['cagr_2021_now'], maxdd=s['maxdd'], worst_year=s['worst_year'],
                trades=len(trades), per_year=len(trades) / yrs, win=float((R > 0).mean()) if len(R) else np.nan,
                avg_win_r=float(R[R > 0].mean()) if (R > 0).any() else np.nan, avg_loss_r=float(R[R <= 0].mean()) if (R <= 0).any() else np.nan,
                exp_r=float(R.mean()) if len(R) else np.nan), y


def fwd_table(groups, Cx, dates, bench, days):
    """groups: name -> list of (day index, column index array). Returns rows of forward-return stats."""
    out = []
    bi = bench.reindex(dates).ffill().to_numpy()
    for name, items in groups.items():
        row = {'group': name, 'obs': int(sum(len(js) for _, js in items))}
        for h in (21, 63, 126):
            rr, ex = [], []
            for i, js in items:
                if i + h >= len(dates) or not len(js): continue
                a = Cx[i + h, js] / Cx[i, js] - 1; a = a[np.isfinite(a)]
                rr.append(a); ex.append(a - (bi[i + h] / bi[i] - 1))
            if rr:
                a = np.concatenate(rr); e = np.concatenate(ex)
                row[f'avg{h}'] = float(np.mean(a)); row[f'med{h}'] = float(np.median(a)); row[f'beat{h}'] = float((e > 0).mean())
        out.append(row)
    return out


def eps_pe_groups(U, Cx, dates, ci, months, liq, GD, gap, minutes):
    """EPS rising + PE falling vs all-with-data (Screener chart TTM EPS, used 60 days after its date)."""
    os.makedirs(GD, exist_ok=True)
    def fetch(sym):
        p = os.path.join(GD, sym + '.json')
        if os.path.exists(p): return
        out = {}
        q = urllib.parse.quote(sym, safe='')
        for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
            time.sleep(gap)
            try: raw = core.http_get(url, tries=3, backoff=20)
            except Exception: raw = None
            if not raw: continue
            m = re.search(rb'data-company-id="(\d+)"', raw)
            if not m: continue
            time.sleep(gap)
            try: j = json.loads(core.http_get(f'https://www.screener.in/api/company/{m.group(1).decode()}/chart/?q=Price+to+Earning-Median+PE-EPS&days=4000&consolidated={cons}', tries=3, backoff=20) or b'{}')
            except Exception: j = {}
            for ds in j.get('datasets', []):
                if ds.get('metric') == 'EPS': out['eps'] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
            if out.get('eps'): break
        json.dump(out, open(p, 'w'))
    todo = sorted(s for s in U if not os.path.exists(os.path.join(GD, s + '.json')))
    log('eps/pe: to download', len(todo), 'of', len(U))
    dl = time.time() + 60 * minutes
    with ThreadPoolExecutor(2) as ex:
        for k, _ in enumerate(ex.map(lambda s: None if time.time() > dl else fetch(s), todo)):
            if k % 200 == 0: log('eps fetched', k)
    LAG = pd.Timedelta(days=60)
    E = {}
    for s in U:
        p = os.path.join(GD, s + '.json')
        if not os.path.exists(p): continue
        v = (json.load(open(p)) or {}).get('eps') or []
        if len(v) >= 8: E[s] = pd.Series([x[1] for x in v], index=pd.to_datetime([x[0] for x in v]) + LAG).sort_index()
    log('eps series for', len(E), 'stocks')
    G = {'EPS rising + P/E falling': [], 'EPS rising (any P/E)': [], 'EPS rising + P/E falling + above 200-day avg': [], 'All with EPS data': []}
    s200 = D_s200
    for i in months:
        d = dates[i]; a, b, c_, all_ = [], [], [], []
        for s, e in E.items():
            j = ci.get(s)
            if j is None or not liq[i, j]: continue
            k = e.index.searchsorted(d, side='right') - 1
            if k < 0: continue
            def at(off):
                kk = e.index.searchsorted(d - pd.Timedelta(days=off), side='right') - 1
                return e.iloc[kk] if kk >= 0 else np.nan
            e0, e3, e6, e12 = e.iloc[k], at(91), at(182), at(365)
            all_.append(j)
            if not (np.isfinite(e12) and e0 > 0 and e12 > 0 and e0 > e3 > e6 and e0 >= 1.15 * e12): continue
            b.append(j)
            i12 = i - 252
            if i12 < 0 or not np.isfinite(Cx[i12, j]): continue
            pe0, pe12 = Cx[i, j] / e0, Cx[i12, j] / e12
            if pe0 <= 0.9 * pe12:
                a.append(j)
                if Cx[i, j] > s200[i, j]: c_.append(j)
        G['EPS rising + P/E falling'].append((i, np.array(a, dtype=int))); G['EPS rising (any P/E)'].append((i, np.array(b, dtype=int)))
        G['EPS rising + P/E falling + above 200-day avg'].append((i, np.array(c_, dtype=int))); G['All with EPS data'].append((i, np.array(all_, dtype=int)))
    return G, len(E)


if __name__ == '__main__':
    t0 = time.time()
    c, A, O, H, Lo, TV, I = sb.load(); log('panel', A.shape)
    adv = TV.rolling(20, min_periods=15).median()
    keep = adv.max() >= 1e7
    A, O, H, Lo, TV, adv = [x.loc[:, keep] for x in (A, O, H, Lo, TV, adv)]
    log('kept', A.shape)
    S = T.scan(A, H, Lo, TV); log('scan done', f'{time.time() - t0:.0f}s', 'setups', int(S['setup'].sum().sum()))
    Cf = A.ffill(limit=5)
    import market_monitor as mm
    M = pd.DataFrame(index=A.index); mm.ledger(M, Cf, {'n': Cf.notna().rolling(260, min_periods=1).sum(), 'adv': adv})
    dates = A.index; cols = list(A.columns); ci = {s: k for k, s in enumerate(cols)}
    D = dict(dates=dates, C=Cf.to_numpy(), O=O.to_numpy(), H=H.reindex_like(A).to_numpy(), L=Lo.reindex_like(A).to_numpy(),
             setup=S['setup'].fillna(False).to_numpy(), pivot=S['pivot'].to_numpy(), stop=S['stop'].to_numpy(), rs=np.nan_to_num(S['rs'].to_numpy()),
             s20=S['s20'].to_numpy(), s50=S['s50'].to_numpy(), e10=S['e10'].to_numpy(), score=M['led_score'].to_numpy())
    # sanity: MARINE (PARESH's example) over the last 15 sessions
    if 'MARINE' in ci:
        j = ci['MARINE']; mrows = []
        for i in range(len(dates) - 15, len(dates)):
            mrows.append(f"| {dates[i].date()} | {D['C'][i, j]:.1f} | {'✅' if D['setup'][i, j] else ''} | {'yes' if S['forming'].iat[i, j] else ''} | {S['rs'].iat[i, j]:.0f} | {100 * S['tight'].iat[i, j]:.1f} | {S['atr_r'].iat[i, j]:.2f} | {100 * S['depth'].iat[i, j]:.0f} | {S['age'].iat[i, j]:.0f} | {D['pivot'][i, j]:.1f} | {D['stop'][i, j]:.1f} |")
    else: mrows = []
    bench = I['NIFTY500'].dropna()
    rows = []; best = None; series = {}
    b = bench[bench.index >= FROM]; bs, _ = sb.stats(b / b.iloc[0] * CAP)
    rows.append(dict(name='NIFTY 500 (price, no tax)', exit='', filter='', cagr=bs['cagr'], a=bs['cagr_2015_20'], b=bs['cagr_2021_now'], maxdd=bs['maxdd'], worst_year=bs['worst_year']))
    runs = [(k, f, .01, 10) for k in ('ma20', 'e10', 'half3r', 'ma50', 'time20') for f in ('none', 'healthy', 'notweak')] + [('ma20', 'none', .005, 20), ('ma50', 'none', .005, 20)]
    for kind, filt, risk, mp in runs:
        v, tr, inv = simulate(D, kind, filt, risk, mp); st, y = tstats(v, tr)
        nm = f'{kind} · {filt} · {risk * 100:.1f}% risk · max {mp}'
        rows.append(dict(name=nm, exit=kind, filter=filt, risk=risk, maxpos=mp, invested=inv, **st)); series[nm] = (v, tr, y)
        log(nm, f"{st['cagr'] * 100:.1f}%/yr", f"dd {st['maxdd'] * 100:.0f}", 'trades', st['trades'], f"win {st['win'] * 100:.0f}%")
        if best is None or st['cagr'] > best[1]['cagr']: best = (nm, st)
    R = pd.DataFrame(rows); R.to_csv(os.path.join(RES, 'tight_runs.csv'), index=False)
    v, tr, y = series[best[0]]
    TR = pd.DataFrame([dict(symbol=cols[t[2]], entry_day=str(dates[t[0]].date()), exit_day=str(dates[t[1]].date()), entry=round(t[3], 2), exit=round(t[4], 2),
                            pnl=round(t[5]), r=round(t[6], 2), why=t[7], ledger=t[8]) for t in tr])
    TR.to_csv(os.path.join(RES, 'tight_trades_best.csv'), index=False)
    # win rate by the Ledger label on entry (best run)
    lab_rows = []
    if len(TR):
        TR['lab'] = TR['ledger'].map(lambda s: mm.ledger_label(s) if pd.notna(s) else '')
        for l_, g in TR.groupby('lab'): lab_rows.append((l_, len(g), (g['r'] > 0).mean(), g['r'].mean()))
    log('sims done', f'{time.time() - t0:.0f}s')

    # 2) verdict check, 3) ledger check, 4) EPS/PE check
    mk = pd.Series(range(len(dates)), index=dates)
    months = [int(x) for x in mk.groupby([dates.year, dates.month]).nth(0).values if dates[x] >= FROM]
    Cx = A.ffill().to_numpy()
    s200 = Cf.rolling(200, min_periods=180).mean(); s200r = (s200 > s200.shift(21)).to_numpy(); s200 = s200.to_numpy(); D_s200 = s200
    rs, s50 = D['rs'], D['s50']; hi52 = H.reindex_like(A).rolling(252, min_periods=200).max().to_numpy()
    liq = ((adv >= 5e7) & (Cf >= 50)).to_numpy()
    G = {'BUY (tech)': [], 'WATCH': [], 'AVOID (tech)': [], 'Tight setup': [], 'All liquid': []}
    for i in months:
        cl = D['C'][i]; l_ = liq[i] & np.isfinite(cl)
        buy = l_ & (cl > s50[i]) & (s50[i] > s200[i]) & s200r[i] & (rs[i] >= 80) & (cl >= .85 * hi52[i])
        avoid = l_ & (((cl < s200[i]) & ~s200r[i]) | ((rs[i] < 30) & (rs[i] > 0)))
        G['BUY (tech)'].append((i, np.where(buy)[0])); G['AVOID (tech)'].append((i, np.where(avoid & ~buy)[0]))
        G['WATCH'].append((i, np.where(l_ & ~buy & ~avoid)[0])); G['All liquid'].append((i, np.where(l_)[0]))
        G['Tight setup'].append((i, np.where(D['setup'][i])[0]))
    VR = fwd_table(G, Cx, dates, bench, None); log('verdict check done')
    sc = M['led_score']; lab = sc.map(mm.ledger_label); bi = bench.reindex(dates).ffill()
    LR = []
    for l_ in mm.LEDGER[::-1]:
        idx = [k for k in range(len(dates)) if dates[k] >= FROM and lab.iloc[k] == l_]
        row = {'label': l_, 'days': len(idx)}
        for h in (21, 63):
            f = [bi.iloc[k + h] / bi.iloc[k] - 1 for k in idx if k + h < len(dates)]
            row[f'avg{h}'] = float(np.mean(f)) if f else np.nan; row[f'up{h}'] = float(np.mean(np.array(f) > 0)) if f else np.nan
        LR.append(row)
    log('ledger check done')
    try:
        U = sorted({cols[j] for i in months for j in np.where(liq[i])[0]})
        EG, n_eps = eps_pe_groups(U, Cx, dates, ci, months, liq, os.path.join(sb.DATA, 'screener_g'), float(os.environ.get('SCREENER_GAP', '2')), float(os.environ.get('FETCH_MIN', '150')))
        ER = fwd_table(EG, Cx, dates, bench, None)
    except Exception as e:
        log('eps/pe check failed', e); ER, n_eps = [], 0

    # report
    P = lambda x: '' if x is None or (isinstance(x, float) and not np.isfinite(x)) else f'{x * 100:.1f}'
    md = ['# 🎯 Tight setups (Manas Arora style) — backtest, Jan 2015 to now, after costs and tax', '',
          f'Data: NSE bhavcopies incl. delisted stocks, {A.shape[1]} stocks. Rs 10 lakh, 1% risk per trade unless shown. Run {time.strftime("%d %b %Y")}.', '',
          '## 1) The swing system', '', '| Version | %/yr | 2015-20 | 2021-now | worst fall | worst year | trades/yr | win rate | avg win (R) | avg loss (R) | per trade (R) | time invested |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        md.append(f"| {r['name']} | {P(r['cagr'])} | {P(r['a'])} | {P(r['b'])} | {P(r['maxdd'])} | {P(r['worst_year'])} | {r.get('per_year', 0):.0f} | {P(r.get('win'))} | "
                  f"{r.get('avg_win_r', np.nan):.2f} | {r.get('avg_loss_r', np.nan):.2f} | {r.get('exp_r', np.nan):.2f} | {P(r.get('invested'))} |")
    md += ['', f'Best version: **{best[0]}**. For comparison: live MID 10 (two halves) tested 26.6%/yr, GROWTH 10 32.4%/yr (different test files, same data).', '',
           '### Best version: win rate by the Breadth Ledger label on the entry day', '', '| Label | trades | win rate | avg R |', '|---|---|---|---|']
    md += [f'| {a} | {n} | {w * 100:.0f}% | {r:.2f} |' for a, n, w, r in lab_rows]
    md += ['', '### Best version by year', '', '| Year | return |', '|---|---|'] + [f'| {d.year} | {x * 100:.1f}% |' for d, x in y.items()]
    if mrows:
        md += ['', '### Sanity check: MARINE last 15 sessions', '', '| day | close | setup | forming | RS | 5-day range % | range vs normal | pullback % | days since high | pivot | stop |', '|---|---|---|---|---|---|---|---|---|---|---|'] + mrows
    md += ['', '## 2) Verdict check (technical part), monthly, next returns', '', '| Group | stock-months | 1M avg | 1M median | beat NIFTY 500 (1M) | 3M avg | 3M median | beat (3M) | 6M avg | beat (6M) |', '|---|---|---|---|---|---|---|---|---|---|']
    md += [f"| {r['group']} | {r['obs']} | {P(r.get('avg21'))} | {P(r.get('med21'))} | {P(r.get('beat21'))} | {P(r.get('avg63'))} | {P(r.get('med63'))} | {P(r.get('beat63'))} | {P(r.get('avg126'))} | {P(r.get('beat126'))} |" for r in VR]
    md += ['', '## 3) Breadth Ledger label vs NIFTY 500 next returns', '', '| Label | days | next 1M avg | 1M up | next 3M avg | 3M up |', '|---|---|---|---|---|---|']
    md += [f"| {r['label']} | {r['days']} | {P(r.get('avg21'))} | {P(r.get('up21'))} | {P(r.get('avg63'))} | {P(r.get('up63'))} |" for r in LR]
    md += ['', f'## 4) EPS rising + P/E falling ({n_eps} stocks with Screener TTM EPS history; points used 60 days late)', '',
           '| Group | stock-months | 1M avg | beat (1M) | 3M avg | 3M median | beat (3M) | 6M avg | beat (6M) |', '|---|---|---|---|---|---|---|---|---|']
    md += [f"| {r['group']} | {r['obs']} | {P(r.get('avg21'))} | {P(r.get('beat21'))} | {P(r.get('avg63'))} | {P(r.get('med63'))} | {P(r.get('beat63'))} | {P(r.get('avg126'))} | {P(r.get('beat126'))} |" for r in ER]
    open(os.path.join(RES, 'tight_summary.md'), 'w').write('\n'.join(md) + '\n')
    J = dict(date=time.strftime('%Y-%m-%d'), best=best[0], runs=[{k: (None if isinstance(v, float) and not np.isfinite(v) else (round(v, 4) if isinstance(v, float) else v)) for k, v in r.items()} for r in rows],
             yearly={str(d.year): round(float(x), 4) for d, x in y.items()}, by_label=[dict(label=a, n=int(n), win=round(float(w), 3), r=round(float(r), 2)) for a, n, w, r in lab_rows],
             verdict=VR, ledger=LR, eps_pe=ER, eps_n=n_eps)
    def clean(x):
        if isinstance(x, dict): return {k: clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)): return [clean(v) for v in x]
        if isinstance(x, (float, np.floating)): return None if not np.isfinite(x) else round(float(x), 4)
        if isinstance(x, np.integer): return int(x)
        return x
    json.dump(clean(J), open(os.path.join(RES, 'tight_bt.json'), 'w'), indent=1)
    log('done', f'{time.time() - t0:.0f}s')
