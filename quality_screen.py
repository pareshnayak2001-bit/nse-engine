#!/usr/bin/env python3
"""✅ MY QUALITY SCREEN for the live app (state/quality_screen.csv + quality_screen_log.csv). Info only: MID 10 / GROWTH 10 are not touched.

PARESH 12 Dec 2026 (his Screener screen): "add these in my stocks list so that I can track their growth. and it spots anything good happening".
Rules, exactly as his Screener query (all from the public Screener company page, fund_app.parse):
  Market cap > Rs 500 Cr · ROCE > 13% · profit growth 3 yrs > 13% · sales growth 3 yrs > 10% · debt / equity < 0.8 ·
  cash from operations last year > 0 · pledged % of promoter holding < 5 · change in promoter holding (last quarter) > -6 pts
PASS = all rules. NEAR = misses exactly one rule (shown with the rule it misses), so he can see who is close to joining.
Pledge: NSE's pledge disclosures per company (pledges(); % of promoter shares pledged), checked for stocks that pass the other
rules, re-checked every 30 days. No filing = 0%. A stock not checked yet is not failed on pledge.
Sales growth 3Y: Screener's box; when it is blank (gaps in the consolidated years) fund_app works it out from the yearly sales
(sg3_calc = years used, 3, else 4 or 2) and the app marks it ≈.
Stocks: everything in fund_app.csv (~950) plus every other cached Screener page (the 🌱 Growth universe, all NSE >= Rs 1 Cr/day).

Tracking (state/quality_screen_state.json): the date each stock joined, its price that day (so the app shows the move since it
joined), the last result quarter seen, and a log of events (state/quality_screen_log.csv, one year kept):
  ➕ JOIN / ➖ LEAVE (with the rule it now fails; LEAVE only on real data, a missing page never removes a stock)
  🏔 HIGH52 (first new 52-week high in 30 days) · 🚀 BREAKOUT (close above its 6-month high on 1.5x value, cheap_growers.bases)
  📊 RESULTS (a NEW quarter with profit +25% and sales +15% on a year; ⚠ RESULTS_WEAK when profit falls 10%+)
  ↗ IMPROVING (newly ↗ / ↗↗ in improving.csv) · ⚖️ BUY (verdict newly BUY) · 🔄 RERATE (new re-rating signal, rerating.csv)
  🏦 INST (FII + DII up 1 pt+ in a new shareholding quarter)
Telegram: one short digest on the NEWS bot, only on days with joins / leaves / breakouts / strong results / re-rating
(52-week highs, ↗ and BUY stay in the app, so the bot is not flooded). The first run only seeds the list (no messages).
"""
import os, re, json, glob, datetime as dt
import numpy as np, pandas as pd
import core, fund_app

OUT = core.paper_path('quality_screen.csv')
LOG = core.paper_path('quality_screen_log.csv')
STATE = core.paper_path('quality_screen_state.json')
PLEDGE = core.paper_path('pledge.csv')

RULES = [  # key, label, test, shown as
    ('mcap', 'Market cap > ₹500 Cr', lambda v: v > 500, lambda v: f'₹{v:,.0f} Cr'),
    ('roce', 'ROCE > 13%', lambda v: v > 13, lambda v: f'{v:.1f}%'),
    ('pg3', 'Profit growth 3Y > 13%', lambda v: v > 13, lambda v: f'{v:.0f}%'),
    ('sg3', 'Sales growth 3Y > 10%', lambda v: v > 10, lambda v: f'{v:.0f}%'),
    ('de', 'Debt/equity < 0.8', lambda v: v < 0.8, lambda v: f'{v:.2f}'),
    ('cfo', 'Cash from operations > 0', lambda v: v > 0, lambda v: f'₹{v:,.0f} Cr'),
    ('pledge', 'Pledged < 5%', lambda v: v < 5, lambda v: f'{v:.1f}%'),
    ('prom_chg', 'Promoter change > −6', lambda v: v > -6, lambda v: f'{v:+.1f} pts'),
]
SHORT = {'mcap': 'M.cap', 'roce': 'ROCE', 'pg3': 'profit 3Y', 'sg3': 'sales 3Y', 'de': 'D/E', 'cfo': 'CFO', 'pledge': 'pledge', 'prom_chg': 'promoter'}
TG_EVENTS = ('JOIN', 'LEAVE', 'BREAKOUT', 'RESULTS', 'RERATE')
COOL = {'HIGH52': 30, 'BREAKOUT': 20, 'IMPROVING': 20, 'BUY': 20, 'RERATE': 45}


def num(x):
    try: v = float(x); return v if v == v and abs(v) != float('inf') else None
    except Exception: return None


def rd(name):
    p = core.paper_path(name)
    try: return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
    except Exception: return pd.DataFrame()


def _norm(s): return re.sub(r'\b(the|ltd|limited|co|company|corporation|corp|india|inc)\b|[^a-z0-9]', '', str(s).lower())


def pledges(syms, budget=None):
    """{symbol: % of promoter shares pledged} from NSE's pledge disclosures, one call per company
    (api/corporate-pledgedata?index=equities&symbol=X; field percPromoterShares = pledged promoter shares / promoter shares,
    the same figure as Screener's 'Pledged percentage'). Cached in state/pledge.csv; each company is re-checked every 30 days,
    at most PLEDGE_FETCH (default 150) calls a run, so the whole list fills over a few evenings. No filing = 0%."""
    budget = int(os.environ.get('PLEDGE_FETCH', '150')) if budget is None else budget
    C = {}
    if os.path.exists(PLEDGE):
        try:
            for r in pd.read_csv(PLEDGE).itertuples():
                if num(r.pledge) is not None: C[r.symbol] = (float(r.pledge), str(r.fetched), str(getattr(r, 'shp', '') or ''))
        except Exception: pass
    today = dt.date.today()
    # a 0% with no quarter date is not a real answer (the first run on 12 Dec 2026 saved 0 for every company):
    # check those again after 3 days instead of 30
    due = [s for s in syms if s not in C or (today - pd.Timestamp(C[s][1]).date()).days >= (30 if C[s][2] not in ('', 'nan', 'None') else 3)]
    due.sort(key=lambda s: s in C)            # never-checked first
    n = ok = 0
    if due and budget > 0:
        try:
            from alerts import NSE
            nse = NSE()
        except Exception as e:
            core.log.warning('pledge: NSE session failed (%s)', e); nse = None
        if nse is not None and nse.ok:
            for s in due[:budget]:
                J = nse.get('corporate-pledgedata', index='equities', symbol=s); n += 1
                rows = (J.get('data') if isinstance(J, dict) else J) if J is not None else None
                if rows is None: continue           # no answer: try again next run
                ok += 1
                best, bd = 0.0, None
                for r in rows or []:
                    v = num(str(r.get('percPromoterShares', '')).replace(',', '').strip())
                    d = pd.to_datetime(str(r.get('shp') or r.get('broadcastDt') or ''), dayfirst=True, errors='coerce')
                    if v is None: continue
                    if bd is None or (pd.notna(d) and d > bd): best, bd = v, d
                C[s] = (best, str(today), '' if bd is None or pd.isna(bd) else str(bd.date()))
                if n == 1: core.log.info('pledge: first answer for %s: %s rows%s', s, len(rows or []), (', fields ' + str(list(rows[0].keys())[:15])) if rows else '')
    if C:
        pd.DataFrame([{'symbol': s, 'pledge': v, 'fetched': f, 'shp': q} for s, (v, f, q) in C.items()]).to_csv(PLEDGE, index=False)
    core.log.info('pledge: %d companies known (%d at 5%%+); %d asked now, %d answered; %d still to check',
                  len(C), sum(v >= 5 for v, _, _ in C.values()), n, ok, len([s for s in syms if s not in C]))
    return {s: v for s, (v, _, _) in C.items()}


def universe(c):
    """fund_app.csv rows + every other cached Screener page (parsed the same way)."""
    F = rd('fund_app.csv')
    rows = {r['symbol']: r for r in F.to_dict('records')} if not F.empty else {}
    for p in glob.glob(os.path.join(c['data']['path'], 'screener', '*.html')):
        s = os.path.basename(p)[:-5]
        if s in rows or s == 'GOLDBEES': continue
        try: o = fund_app.parse(open(p, encoding='utf-8', errors='replace').read())
        except Exception: continue
        if o.get('mcap'): rows[s] = {'symbol': s, **o, 'page_age': int((dt.datetime.now().timestamp() - os.path.getmtime(p)) / 86400)}
    return rows


def main():
    c = core.cfg(); core.setup_logging(c, 'quality_screen')
    U = universe(c)
    if not U: core.log.info('quality screen: no fundamentals yet'); return
    cand = []                       # pledge is checked only for stocks that pass (or nearly pass) the other 7 rules
    for s_, f_ in U.items():
        bad = sum(1 for k, _, test, _ in RULES if k != 'pledge' and (num(f_.get(k)) is None or not test(num(f_.get(k)))))
        if bad <= 1: cand.append(s_)
    cand = sorted(set(cand) | {s_ for s_, o_ in (json.load(open(STATE)).get('stocks', {}) if os.path.exists(STATE) else {}).items() if o_.get('since')})
    PL = pledges(cand)
    B = rd('universe_board.csv'); B = B.drop_duplicates('symbol').set_index('symbol') if not B.empty else pd.DataFrame()
    I = rd('improving.csv'); I = I.drop_duplicates('symbol').set_index('symbol') if not I.empty else pd.DataFrame()
    V = rd('verdicts.csv'); V = V.drop_duplicates('symbol').set_index('symbol') if not V.empty else pd.DataFrame()
    R = rd('rerating.csv'); R = R.drop_duplicates('symbol').set_index('symbol') if not R.empty else pd.DataFrame()
    today = str(B['date'].iloc[0]) if 'date' in B and len(B) else str(dt.date.today())
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    first = not st.get('stocks')
    S = st.setdefault('stocks', {})
    if st.get('date') == today: first = first or st.get('first') is True   # re-run on the same day: same seeding mode
    rows, ev = [], []
    def event(s, kind, text):
        o = S.setdefault(s, {}); last = o.setdefault('ev', {})
        cd = COOL.get(kind)
        if cd and last.get(kind) and (pd.Timestamp(today) - pd.Timestamp(last[kind])).days < cd: return
        last[kind] = today
        if not first: ev.append(dict(date=today, symbol=s, event=kind, detail=text))

    for s, f in U.items():
        vals = {k: num(f.get(k)) for k, *_ in RULES}
        vals['pledge'] = PL.get(s)                    # None = not checked yet: not failed on it
        fails, unknown = [], []
        for k, lab, test, fmt in RULES:
            v = vals[k]
            if v is None: unknown.append(k)
            elif not test(v): fails.append(k)
        if vals['mcap'] is None or vals['mcap'] <= 500: continue
        hard_unknown = [k for k in unknown if k != 'pledge']
        npass = len(RULES) - len(fails) - len(unknown)
        o = S.get(s, {}); was_in = bool(o.get('since'))
        status = 'PASS' if not fails and (not hard_unknown or was_in) else 'NEAR' if len(fails) == 1 and not hard_unknown else ''
        b = B.loc[s] if s in B.index else None
        px = num(b['close']) if b is not None else num(f.get('price'))
        if status == 'PASS' and not was_in:
            o = S.setdefault(s, {}); o.update(since=today, entry_px=px, seed=first)
            event(s, 'JOIN', f"joined: ROCE {vals['roce']:.0f}%, profit 3Y {vals['pg3']:.0f}%, sales 3Y {vals['sg3']:.0f}%, D/E {vals['de']:.2f}")
        elif status != 'PASS' and was_in and fails:
            why = ', '.join(f"{SHORT[k]} {dict((r[0], r[3]) for r in RULES)[k](vals[k])}" for k in fails) or 'data'
            o.setdefault('spells', []).append([o.get('since'), today]); o['since'] = None
            o.setdefault('ev', {})['LEAVE'] = today
            if not first: ev.append(dict(date=today, symbol=s, event='LEAVE', detail=f'left: {why}'))
        if not status and not (S.get(s) or {}).get('since'): continue
        o = S.setdefault(s, {})
        inq = bool(o.get('since'))
        # ── good news (members and near-misses; events logged only for members) ──
        flags = []
        if b is not None and str(b.get('h52', '')) in ('1', '1.0', 'True'): flags.append('high52')
        qd, qp, qs = f.get('q_date'), num(f.get('qp_g')), num(f.get('qs_g'))
        newq = qd and isinstance(qd, str) and o.get('last_q') and o.get('last_q') != qd
        strong_q = qp is not None and qs is not None and qp >= 25 and qs >= 15
        if strong_q: flags.append('results')
        lev = str(I.loc[s].get('level', '')) if s in I.index else ''
        if lev in ('YES', 'STRONG'): flags.append('imp')
        vd = str(V.loc[s].get('verdict', '')) if s in V.index else ''
        if vd == 'BUY': flags.append('buy')
        rr = str(R.loc[s].get('status', '')) if s in R.index else ''
        if rr == 'SIGNAL': flags.append('rerate')
        inst = (num(f.get('fii_chg')) or 0) + (num(f.get('dii_chg')) or 0)
        shp = f"{f.get('fii')}|{f.get('dii')}"
        if inq:
            if 'high52' in flags: event(s, 'HIGH52', 'new 52-week high')
            if newq and strong_q: event(s, 'RESULTS', f'strong {qd} results: profit {qp:+.0f}%, sales {qs:+.0f}% on a year')
            elif newq and qp is not None and qp <= -10: event(s, 'RESULTS_WEAK', f'weak {qd} results: profit {qp:+.0f}% on a year')
            if 'imp' in flags and o.get('imp') not in ('YES', 'STRONG'): event(s, 'IMPROVING', '↗ improving: ' + str(I.loc[s].get('why', ''))[:120])
            if vd == 'BUY' and o.get('vd') != 'BUY': event(s, 'BUY', '⚖️ verdict turned BUY: ' + str(V.loc[s].get('timing', '')))
            if rr == 'SIGNAL' and o.get('rr') != 'SIGNAL': event(s, 'RERATE', f"🔄 P/E re-rating ({R.loc[s].get('pe_before', '')} → {R.loc[s].get('pe_now', '')})")
            if o.get('shp') and o['shp'] != shp and inst >= 1: event(s, 'INST', f'FII + DII up {inst:+.1f} pts last quarter')
        if isinstance(qd, str) and qd: o['last_q'] = qd
        o.update(imp=lev, vd=vd, rr=rr, shp=shp)
        last = o.get('ev', {})
        recent = [k for k, d in last.items() if (pd.Timestamp(today) - pd.Timestamp(d)).days <= 7 and k != 'LEAVE']
        fmt = dict((r[0], r[3]) for r in RULES)
        rows.append(dict(symbol=s, status=status or 'OUT', fails='; '.join(f'{SHORT[k]} {fmt[k](vals[k])}' for k in fails) + ('; ' if fails and hard_unknown else '') + '; '.join(f'{SHORT[k]} n/a' for k in hard_unknown),
                         npass=npass, since=o.get('since') or '', entry_px=o.get('entry_px') or '', seed=int(bool(o.get('seed'))),
                         chg_since=round(100 * (px / o['entry_px'] - 1), 1) if px and o.get('entry_px') and o.get('since') else '',
                         price=px or '', mcap=vals['mcap'], roce=vals['roce'], pg3=vals['pg3'], sg3=vals['sg3'], sg3_calc=f.get('sg3_calc') if num(f.get('sg3_calc')) else '', de=round(vals['de'], 2) if vals['de'] is not None else '',
                         cfo=vals['cfo'], pledge='' if vals['pledge'] is None else round(vals['pledge'], 1), prom=f.get('prom', ''), prom_chg=vals['prom_chg'],
                         fii=f.get('fii', ''), inst=round(inst, 2), pe=f.get('pe', ''), eps_g=f.get('eps_g', ''), qs_g=qs if qs is not None else '', qp_g=qp if qp is not None else '',
                         q_date=qd or '', qs_hist=f.get('qs_hist', ''), qp_hist=f.get('qp_hist', ''), roce3=f.get('roce3', ''),
                         rs=b.get('rs', '') if b is not None else '', vs200=b.get('vs200', '') if b is not None else '', off_high=b.get('off_high', '') if b is not None else '',
                         r100=b.get('r100', '') if b is not None else '', cr_day=b.get('cr_day', '') if b is not None else '',
                         flags=' '.join(flags), recent=' '.join(sorted(set(recent))), ind=f.get('ind') if isinstance(f.get('ind'), str) else '', about=str(f.get('about') or '')[:200] if str(f.get('about')) != 'nan' else '', date=today))
    D = pd.DataFrame(rows)
    if D.empty: core.log.info('quality screen: none'); return
    # 🚀 breakout over the 6-month high (same test as 🪙 Cheap growers) for members and near-misses
    try:
        import cheap_growers
        BS = cheap_growers.bases(c, [s for s in D['symbol'] if s in B.index])
    except Exception as e: core.log.warning('quality screen bases: %s', e); BS = {}
    for k in ('base_high', 'to_base', 'bo_date', 'bo_level'):
        D[k] = D['symbol'].map(lambda s: BS.get(s, {}).get(k, ''))
    recent_bo = lambda r: r['bo_date'] != '' and (pd.Timestamp(today) - pd.Timestamp(r['bo_date'])).days <= 7
    for i, r in D.iterrows():
        if recent_bo(r):
            D.at[i, 'flags'] = (r['flags'] + ' breakout').strip()
            if r['status'] == 'PASS' or S.get(r['symbol'], {}).get('since'): event(r['symbol'], 'BREAKOUT', f"🚀 closed above its 6-month high {r['bo_level']} on {r['bo_date']}")
    D = D[D['status'] != 'OUT']
    D['o'] = D['status'].map({'PASS': 0, 'NEAR': 1})
    D = D.sort_values(['o', 'roce'], ascending=[True, False]).drop(columns='o')
    for k in D.columns:
        if D[k].dtype.kind == 'f': D[k] = D[k].round(2)
    D.to_csv(OUT, index=False)
    # history: daily count, and the event log (one year)
    hist = st.setdefault('hist', [])
    n_in = int((D['status'] == 'PASS').sum())
    hist[:] = [h for h in hist if h[0] != today] + [[today, n_in, int((D['status'] == 'NEAR').sum())]]
    hist[:] = hist[-400:]
    st.update(date=today, first=first, pledge_known=sum(1 for x in PL if x in U), rules=[r[1] for r in RULES])
    json.dump(st, open(STATE, 'w'), separators=(',', ':'))
    L = rd('quality_screen_log.csv')
    if ev:
        L = pd.concat([L, pd.DataFrame(ev)], ignore_index=True)
    if not L.empty:
        L = L.drop_duplicates(['date', 'symbol', 'event'], keep='last')
        L = L[pd.to_datetime(L['date']) >= pd.Timestamp(today) - pd.Timedelta(days=366)]
        L.to_csv(LOG, index=False)
    elif first: pd.DataFrame(columns=['date', 'symbol', 'event', 'detail']).to_csv(LOG, index=False)
    core.log.info('quality screen: %d pass, %d near (%d stocks checked, pledge %s); %d events today%s', n_in, int((D['status'] == 'NEAR').sum()),
                  len(U), f'{sum(1 for x in D.symbol if x in PL)} of {len(D)} checked', len(ev), ' (first run: seeded, no alerts)' if first else '')
    # Telegram digest (NEWS bot): only the big events, at most 12 lines
    T = [e for e in ev if e['event'] in TG_EVENTS]
    if T and os.environ.get('QUALITY_TG', '1') != '0':
        icon = {'JOIN': '➕', 'LEAVE': '➖', 'BREAKOUT': '🚀', 'RESULTS': '📊', 'RERATE': '🔄'}
        T.sort(key=lambda e: TG_EVENTS.index(e['event']))
        lines = [f"{icon[e['event']]} {e['symbol']}: {e['detail']}" for e in T[:12]]
        if len(T) > 12: lines.append(f'… and {len(T) - 12} more in the app (Lists → 📌 Mine & daily → ✅ My screen)')
        try:
            import outputs
            outputs.telegram(c, f'✅ My quality screen ({n_in} stocks), {today}\n' + '\n'.join(lines) + '\nInfo only.', bot='news')
        except Exception as e: core.log.warning('quality screen telegram: %s', e)


if __name__ == '__main__':
    main()
