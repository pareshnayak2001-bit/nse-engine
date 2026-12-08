#!/usr/bin/env python3
"""Daily email after the evening run: market signal (🚨 MARKET MONITOR) + chart, the 🚀 MID 10 portfolio with stop levels,
today's stop hits / rebalance orders, and a scoreboard of all paper portfolios.
Needs GitHub secrets GMAIL_USER and GMAIL_APP_PASSWORD (a Google app password); optional EMAIL_TO (default: GMAIL_USER)."""
import os, sys, json, html, smtplib, ssl, datetime as dt
from email.message import EmailMessage
import pandas as pd
import core

MAIN = 'mid10'
REAL = [('mid10', 50), ('growth10', 50)]   # 6 Dec 2026 PARESH: real-money split of the stock money (GROWTH 20 back to paper)
SHEET1 = '1-6nFFNL4SI3A9lkqSQiO_U8I1ki5UjOcTtgMTYyqJPk'   # NIFTY ML PRO_12 (🏆 POWER TOP 100 PICKS)
SHEET2 = '1DvvpEfkcD3eZ4auhIsdhRqiFcD2_wdgJXFnXk8K5ljw'   # NIFTY ML PRO_13 (🥇 TOP 100, back-up for sheet 3)
SEND_AFTER = (20, 15)    # IST: wait until the sheets' own evening runs are done (sheet 3 finishes ~7:55 PM)
WATCH_N = 150

def _f(x):
    try: return float(str(x).replace('₹', '').replace(',', '').replace('%', '').replace('+', '').strip())
    except Exception: return None

def _fresh(rows, px, col):
    """Share of listed prices that match the latest NSE close (within 1%): tells if that sheet ran today."""
    ok = n = 0
    for sym, r in rows.items():
        v = _f(r.get(col)); cl = px.get(sym)
        if v and cl and not pd.isna(cl): n += 1; ok += abs(v / cl - 1) < 0.01
    return (ok / n) if n else None

def sheet_lists():
    """Read the 3 Google Sheets' own final lists (read-only): 🥇 TOP 100 (sheet 3, else sheet 2) and 🏆 POWER TOP 100 (sheet 1)."""
    out = {'top100': {}, 'top100_from': '', 'top100_note': '', 'power': {}, 'power_note': ''}
    path, sid = os.environ.get('GOOGLE_SA_JSON'), os.environ.get('SHEET_ID')
    if not path or not os.path.exists(path): return out
    import gspread
    gc = gspread.service_account(filename=path)
    best = None
    for name, k in [('sheet 3 (NIFTY ML PRO_14)', sid), ('sheet 2 (NIFTY ML PRO_13)', SHEET2)]:
        if not k: continue
        try: v = gc.open_by_key(k).values_get("'🥇 TOP 100'!A1:S110").get('values', [])
        except Exception as e: core.log.warning('email: %s TOP 100 not readable: %s', name, e); continue
        note = v[1][0] if len(v) > 1 and v[1] else ''
        try: ut = pd.to_datetime(note.split('·')[0].replace('Updated', '').replace('IST', '').strip(), format='%d-%b-%Y, %I:%M %p')
        except Exception: ut = pd.Timestamp(0)
        if best is None or ut > best[0]: best = (ut, name, v, note)
    if best:
        _, out['top100_from'], v, out['top100_note'] = best
        for r in v[4:]:
            if len(r) < 2 or not r[1].strip(): continue
            rk = _f(str(r[0]).replace('★', ''))
            if rk is None: continue
            g = lambda i: r[i] if len(r) > i else ''
            out['top100'][r[1].strip()] = {'rank': int(rk), 'sector': g(3), 'price': g(4), 'score': g(6), 'agree': g(7), 'when': g(18)}
    try:
        v = gc.open_by_key(SHEET1).values_get("'🏆 POWER TOP 100 PICKS'!A1:AB110").get('values', [])
        out['power_note'] = v[2][0] if len(v) > 2 and v[2] else ''
        for r in v[5:]:
            if len(r) < 3 or not str(r[0]).strip().isdigit(): continue
            g = lambda i: r[i] if len(r) > i else ''
            out['power'][r[1].strip()] = {'rank': int(r[0]), 'action': g(2), 'rs': g(12), 'price': g(13), 'sector': g(27)}
    except Exception as e: core.log.warning('email: sheet 1 POWER TOP 100 not readable: %s', e)
    return out

def watch150(c, F, t, mid10):
    """One ranked list: the engine's tested momentum rank + the sheets' TOP 100 + POWER TOP 100. MID 10 first."""
    eng = core.momentum_scores(F, t, c, {'min_turnover_cr': 5})
    er = {s: i + 1 for i, s in enumerate(eng.index)}
    L = sheet_lists()
    px = F['C'].loc[t]
    syms = set(list(er)[:WATCH_N]) | set(L['top100']) | set(L['power']) | set(mid10)
    rows = []
    for s in syms:
        e, a, b = er.get(s), L['top100'].get(s, {}), L['power'].get(s, {})
        pts = (40 * (1 - (e - 1) / WATCH_N) if e and e <= WATCH_N else 0) + (30 * (1 - (a['rank'] - 1) / 100) if a else 0) + (30 * (1 - (b['rank'] - 1) / 100) if b else 0)
        n = sum([bool(e and e <= WATCH_N), bool(a), bool(b)])
        cl, d200, hi = px.get(s), F['dma200'].loc[t].get(s), F['hi52'].loc[t].get(s)
        c20 = F['C'][s].iloc[-21] if s in F['C'] and len(F['C']) > 21 else None
        below = bool(cl and d200 and not pd.isna(d200) and cl < d200)
        if s in mid10: tier, v = 0, '🟢 BUY (MID 10)'
        elif below: tier, v = 4, '⚪ WEAK (below 200-DMA)'
        elif n == 3 or (n == 2 and e and e <= 50): tier, v = 1, '🔵 STRONG (' + str(n) + ' systems agree)'
        elif n == 2: tier, v = 2, '🟡 WATCH (2 systems)'
        else: tier, v = 3, '🟡 WATCH'
        rows.append(dict(sym=s, tier=tier, pts=pts, verdict=v, sector=a.get('sector') or b.get('sector') or '',
                         close=cl, from_hi=(100 * (cl / hi - 1) if cl and hi and not pd.isna(hi) else None),
                         m1=(100 * (cl / c20 - 1) if cl and c20 and not pd.isna(c20) else None),
                         eng=e, top100=a.get('rank'), power=b.get('rank'), action=b.get('action', ''), agree=a.get('agree', ''), when=a.get('when', '')))
    rows.sort(key=lambda r: (r['tier'], -r['pts'], r['eng'] or 999))
    keep = [r for r in rows if r['tier'] < 4][:WATCH_N]
    keep += [r for r in rows if r['tier'] == 4][:max(0, WATCH_N - len(keep))]
    fr = {'top100': _fresh(L['top100'], px, 'price'), 'power': _fresh(L['power'], px, 'price')}
    return keep, L, fr

def esc(x): return html.escape(str(x))

class Badge(str):
    """A coloured value. Inside table() it becomes a cell background (bgcolor: tiny HTML, survives Gmail);
    used on its own it renders as a coloured span."""
    def __new__(cls, txt, bg):
        o = super().__new__(cls, f'<span style="background:{bg};padding:1px 5px;font-weight:bold">{txt}</span>'); o.txt, o.bg = txt, bg; return o

def badge(txt, bg, fg='#111'):
    return Badge(txt, bg)

def tint(v, lo, hi):
    """red (v<=lo) -> yellow -> green (v>=hi)"""
    if v is None or pd.isna(v): return '#eeeeee'
    f = min(1, max(0, (v - lo) / (hi - lo) if hi != lo else .5))
    if f < .5: r, g = 248, int(105 + 150 * f / .5)
    else: r, g = int(255 - 150 * (f - .5) / .5), int(255 - 50 * (f - .5) / .5)
    return f'#{r:02x}{g:02x}7a'

def cpct(v, d=1, lo=-10, hi=10):
    return '' if v is None or pd.isna(v) else badge(f'{v:+.{d}f}%', tint(v, lo, hi))

def table(hdr, rows):
    """Compact HTML (Gmail cuts emails over ~102 KB): attributes instead of per-cell styles."""
    td = lambda c: f'<td bgcolor="{c.bg}"><b>{c.txt}</b></td>' if isinstance(c, Badge) else f'<td>{c}</td>'
    th = ''.join(f'<th bgcolor="#eeeeee" align="left">{esc(h)}</th>' for h in hdr)
    tr = ''.join('<tr>' + ''.join(td(c) for c in r) + '</tr>' for r in rows)
    return (f'<table border="1" cellpadding="3" cellspacing="0" bordercolor="#dddddd" style="border-collapse:collapse;font-size:12px">'
            f'{th and "<tr>" + th + "</tr>"}{tr}</table>')

def alerts_section(day):
    """🔔 today's alerts (alerts.py) + one check row per MID 10 stock: results date, promoter holding, pledges, insider filings, deals, stop distance."""
    out = ['<h3 style="margin:16px 0 4px">🔔 Alerts and checks (MID 10 stocks)</h3>']
    lp = core.paper_path('alerts_log.csv')
    L = pd.read_csv(lp, dtype=str) if os.path.exists(lp) else pd.DataFrame(columns=['date', 'text'])
    today = L[L['date'] == day]
    if len(today): out.append('<p style="margin:2px 0">' + '<br>'.join(esc(x) for x in today['text']) + '</p>')
    else: out.append('<p style="margin:2px 0;color:#555">No new alerts today (each alert is also sent once on Telegram).</p>')
    cp = core.paper_path('stock_checks.csv')
    if not os.path.exists(cp): return out
    K = pd.read_csv(cp, dtype={'next_results': str}).fillna({'next_results': ''})
    green, red, amber, grey = '#7bd389', '#f8857a', '#ffe08a', '#eeeeee'
    def nb(v, bad):   # count cell: 0 = plain, >0 coloured
        v = int(v) if pd.notna(v) else 0
        return badge(str(v), red if bad else green) if v else '0'
    rows = []
    for _, r in K.iterrows():
        nr = r['next_results']; soon = ''
        if nr:
            dd = (pd.Timestamp(nr) - pd.Timestamp(day)).days
            soon = badge(pd.Timestamp(nr).strftime('%d %b'), amber if dd <= 7 else grey)
        ch = (r['promoter_%'] - r['promoter_prev_%']) if pd.notna(r.get('promoter_%')) and pd.notna(r.get('promoter_prev_%')) else None
        prom = '' if pd.isna(r.get('promoter_%')) else f"{r['promoter_%']:.1f}%"
        chc = '' if ch is None else badge(f'{ch:+.2f}', red if ch <= -0.5 else green if ch >= 0.5 else grey)
        sd = r.get('stop_dist_%')
        sdc = '' if pd.isna(sd) else badge(f'{sd:.1f}%', red if sd <= 2 else amber if sd <= 5 else green)
        pn, hn = r.get('promoter_net_90d_%', 0) or 0, r.get('holder_net_90d_%', 0) or 0
        netc = lambda v: badge(f'{v:+.2f}%', green if v > 0 else red) if abs(v) >= 0.01 else '0'
        rows.append([f'<a href="https://www.tradingview.com/chart/?symbol=NSE:{esc(r["symbol"])}">{esc(r["symbol"])}</a>', soon or '—', prom, chc,
                     netc(pn), netc(hn), nb(r['pledge_filings_90d'], True),
                     str(int(r['insider_filings_90d'])), f"{int(r['deals_30d_buy'])} / {int(r['deals_30d_sell'])}", sdc])
    out.append(table(['Stock', 'Next results', 'Promoter holding (latest qtr)', 'Change vs qtr before', 'Promoter net buy/sell 90d', 'Big holders (5%+) net 90d', 'Pledge filings 90d',
                      'Insider filings 90d', 'Bulk/block buy / sell 30d', 'Above stop'], rows))
    out.append('<p style="margin:2px 0;font-size:12px;color:#555">Information only: none of this changes the tested rule (it never sells on news). '
               'Red = worth a look before adding money: promoter holding down ≥0.5 pts (selling or new shares), promoters or 5%+ holders net sellers (% of the company, SAST filings), a pledge filing, or within 2% of the stop. '
               'Sources: NSE board meetings, SAST disclosures, shareholding patterns, announcements, bulk/block deals.</p>')
    return out

def sector_section(day, held, has_png):
    """Weekly (Friday) sector map: strongest sectors by 3-month median stock return, this week's move and rank change."""
    hp = core.paper_path('sector_history.csv')
    if not os.path.exists(hp): return []
    Hs = pd.read_csv(hp); Hs = Hs[Hs['date'] == Hs['date'].max()].sort_values('rank')
    sec = {}
    try: sec = pd.read_csv(core.paper_path('sectors.csv')).set_index('symbol')['sector'].to_dict()
    except Exception: pass
    mine = {}
    for s in held: mine.setdefault(sec.get(s, ''), []).append(s)
    rows = []
    for _, r in Hs.iterrows():
        mv = (r['rank_week_ago'] - r['rank']) if pd.notna(r.get('rank_week_ago')) else None
        mvc = '' if mv is None else badge(('▲' if mv > 0 else '▼' if mv < 0 else '=') + (f' {abs(int(mv))}' if mv else ''), '#7bd389' if mv >= 3 else '#f8857a' if mv <= -3 else '#eeeeee')
        rows.append([str(int(r['rank'])), esc(r['sector']), str(int(r['n'])), cpct(r.get('r1w'), 1, -4, 4), cpct(r['r1'], 1, -8, 8), cpct(r['r3'], 1, -15, 15), mvc,
                     esc(', '.join(mine.get(r['sector'], [])))])
    out = [f'<h3 style="margin:16px 0 4px">🗺 Weekly sector strength map · {esc(Hs["date"].iloc[0])}</h3>',
           '<p style="margin:2px 0;font-size:12px;color:#555">Median return of each sector\'s stocks (NIFTY Total Market). Ranked by 3 months; '
           '▲/▼ = places moved since last week. Information only: the sector-leadership backtest added nothing to MID 10, momentum already picks the strong groups.</p>']
    out.append(table(['#', 'Sector', 'Stocks', '1 week', '1 month', '3 months', 'Rank move', 'Your MID 10 stocks'], rows))
    return out

def scorecard(P):
    """Monthly scorecard (first trading day of the month): each paper portfolio vs NIFTY 500 since its start, month by month."""
    rows, mon = [], {}
    for pid, p in P.items():
        f = os.path.join(core.HERE, core.paper_file(p, 'paper_nav.csv'))
        if not os.path.exists(f): continue
        N = pd.read_csv(f, parse_dates=['date']).dropna(subset=['paper_value_rs'])
        if N.empty: continue
        v = pd.concat([pd.Series([1.0], index=[N['date'].iloc[0] - pd.Timedelta(days=1)]), N.set_index('date')['paper_value_rs'] / 1_000_000])
        b = pd.concat([pd.Series([1.0], index=[v.index[0]]), 1 + N.set_index('date')['nifty500_return_%'].fillna(0) / 100])
        me, be = v.resample('ME').last(), b.resample('ME').last()
        mr, br = (me / me.shift(1).fillna(1.0) - 1) * 100, (be / be.shift(1).fillna(1.0) - 1) * 100
        for d, x in mr.items(): mon.setdefault(d, {})[p.get('sheet_tab', pid)] = (x, br.get(d))
        tot, btot = (v.iloc[-1] - 1) * 100, (b.iloc[-1] - 1) * 100
        dd = (v / v.cummax() - 1).min() * 100
        lp = os.path.join(core.HERE, core.paper_file(p, 'paper_log.csv'))
        stops = int(pd.read_csv(lp)['action'].astype(str).str.startswith('STOP').sum()) if os.path.exists(lp) else 0
        ahead = sum(1 for d in mr.index if pd.notna(br.get(d)) and mr[d] > br[d])
        last = mr.index[-1]
        rows.append([esc(p.get('sheet_tab', pid)), esc(N['date'].iloc[0].date()), cpct(tot, 1, -10, 10), cpct(btot, 1, -10, 10), cpct(tot - btot, 1, -5, 5),
                     cpct(mr[last], 1, -5, 5), cpct(br.get(last), 1, -5, 5), f'{ahead} of {len(mr)}', cpct(dd, 1, -20, 0), str(stops)])
    if not rows: return []
    out = ['<h3 style="margin:16px 0 4px">📅 Monthly scorecard: paper portfolios vs NIFTY 500</h3>',
           table(['Portfolio', 'Started', 'Return since start', 'NIFTY 500 same period', 'Ahead by', 'Last month', 'NIFTY 500 last month', 'Months ahead', 'Biggest fall', 'Stops hit'], rows),
           '<p style="margin:2px 0;font-size:12px;color:#555">Paper trading after 0.3% costs per trade, before tax. A few months prove little: the backtest had losing years '
           '(MID 10 worst year about −20%). The real test is whether MID 10 keeps beating NIFTY 500 over 12+ months.</p>']
    return out

def save_watch150():
    """Write state/watch150.csv (the live app's 🎯 Top 150) without sending the email; used when the email already went out."""
    import io, csv
    c = core.cfg(); core.setup_logging(c, 'daily_email')
    P = {p['id']: p for p in c.get('portfolios', [])}; p10 = P.get(MAIN, {})
    A, TV = core.build_panel(c); F = core.features(A, TV, core.load_index(c)); t = F['C'].index[-1]
    hp = core.paper_path(core.paper_file(p10, 'holdings.json')) if p10 else ''
    st = json.load(open(hp)) if hp and os.path.exists(hp) else {}
    mid10 = list(st['pending']['target']) if st.get('pending') else sorted(st.get('units', {}))
    W, L, fr = watch150(c, F, t, mid10)
    b = io.StringIO(); w = csv.writer(b)
    w.writerow(['rank', 'symbol', 'verdict', 'sector', 'close', 'from_52w_high_%', '1m_%', 'engine_rank', 'top100_rank', 'power_rank', 'power_action', 'frameworks_agree', 'when_to_buy', 'tradingview', 'screener'])
    for i, r in enumerate(W, 1):
        w.writerow([i, r['sym'], r['verdict'], r['sector'], round(r['close'], 2) if r['close'] else '', round(r['from_hi'], 1) if r['from_hi'] is not None else '',
                    round(r['m1'], 1) if r['m1'] is not None else '', r['eng'] or '', r['top100'] or '', r['power'] or '', r['action'], r['agree'], r['when'],
                    f"https://www.tradingview.com/chart/?symbol=NSE:{r['sym']}", f"https://www.screener.in/company/{r['sym']}/consolidated/"])
    open(core.paper_path('watch150.csv'), 'w', encoding='utf-8').write(b.getvalue()); core.log.info('watch150.csv: %d rows', len(W))

MAX_HTML = 95_000   # Gmail clips the message body at ~102 KB; past that the rest (and its colours) is hidden

def main():
    c = core.cfg(); core.setup_logging(c, 'daily_email')
    user, pw = os.environ.get('GMAIL_USER'), os.environ.get('GMAIL_APP_PASSWORD')
    if not user or not pw: core.log.info('daily email off (GMAIL_USER / GMAIL_APP_PASSWORD not set)'); return
    to = os.environ.get('EMAIL_TO') or user
    sigp = core.paper_path('market_signal.json'); S = json.load(open(sigp)) if os.path.exists(sigp) else {}
    n = S.get('numbers', {}); day = S.get('date', str(dt.date.today()))
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    if (now.hour, now.minute) < SEND_AFTER and os.environ.get('FORCE_EMAIL') != 'true':
        core.log.info('daily email waits for the %02d:%02d IST run (sheets finish their evening runs first)', *SEND_AFTER); return
    sent = core.paper_path('email_sent.txt')
    if os.path.exists(sent) and open(sent).read().strip() == day and os.environ.get('FORCE_EMAIL') != 'true':
        core.log.info('daily email for %s already sent (back-up run)', day)
        if not os.path.exists(core.paper_path('watch150.csv')):
            try: save_watch150()
            except Exception as e: core.log.warning('watch150.csv: %s', e)
        return
    P = {p['id']: p for p in c.get('portfolios', [])}; p10 = P.get(MAIN, {})
    A, TV = core.build_panel(c); px = A.ffill(limit=5).iloc[-1]
    F = core.features(A, TV, core.load_index(c)); t = F['C'].index[-1]
    st = json.load(open(core.paper_path(core.paper_file(p10, 'holdings.json')))) if p10 and os.path.exists(core.paper_path(core.paper_file(p10, 'holdings.json'))) else {}
    ts = float(p10.get('trailing_stop') or 0)
    tv = lambda s: f'<a href="https://www.tradingview.com/chart/?symbol=NSE:{esc(s)}">{esc(s)}</a>'
    parts = [f'<h2 style="margin:0 0 4px">🚨 Market: {esc(S.get("signal", "n/a"))}</h2>',
             f'<p style="margin:2px 0">{esc(S.get("action", ""))}<br>{esc(S.get("mf", ""))}</p>']
    if S.get('warnings'): parts.append('<p style="margin:4px 0;color:#8a5a00">Warnings: ' + esc('; '.join(S['warnings'])) + '</p>')
    if n:
        fv = lambda v, d=1: None if v is None else float(v)
        parts.append(table(['% stocks above 200-DMA', 'above 50-DMA', '4% ratio (10d)', 'New highs − lows (20d)', 'NIFTY 50', 'vs 200-DMA', 'From 52w high'],
                           [[badge(f"{n.get('above_200dma_%')}%", tint(fv(n.get('above_200dma_%')), 30, 70)), badge(f"{n.get('above_50dma_%')}%", tint(fv(n.get('above_50dma_%')), 30, 70)),
                             badge(n.get('ratio_10d'), tint(fv(n.get('ratio_10d')), .6, 1.6)), badge(n.get('nh_nl_20d'), tint(fv(n.get('nh_nl_20d')), -100, 100)),
                             f"{n.get('nifty50', 0):,.0f}", cpct((n['nifty50'] / n['nifty_200dma'] - 1) * 100, 1, -5, 5) if n.get('nifty_200dma') else '',
                             cpct(fv(n.get('nifty_from_high_%')), 1, -20, 0)]]))
    has_chart = os.path.exists(core.paper_path('market_chart.png'))
    if has_chart: parts.append('<p><img src="cid:chart" style="max-width:100%"></p>')
    # breadth charts in the Atlas/Chartink style (all ~1,900 liquid NSE stocks)
    atlas = [(k, core.paper_path(f'chart_{k}.png')) for k in ['ma4', 'velocity', 'stockbee', 'sma20']]   # Q25 chart dropped (same numbers as the Q25 columns below); sectors: weekly section
    atlas = [(k, f) for k, f in atlas if os.path.exists(f)]
    if atlas:
        parts.append('<h3 style="margin:16px 0 4px">📊 Market breadth (all NSE stocks)</h3>')
        parts.append('<p style="margin:2px 0;font-size:12px;color:#555">How to read: most stocks above their 10/20/50/200-day averages = healthy; under 20% = washout (often near a bottom); '
                     'red spikes (many stocks −10% in 5 days, many below their 10-day average) = panic selling; new highs beating new lows = trend is strong.</p>')
    for k, f in atlas:
        parts.append(f'<p><img src="cid:{k}" style="max-width:100%"></p>')
        if k == 'stockbee':
            try:
                H = pd.read_csv(core.paper_path('market_monitor.csv')).tail(10).iloc[::-1]
                cols = [('sb_4up', '4% bull', 0, 1), ('sb_4dn', '4% bear', 0, -1), ('sb_ratio5', '5-day ratio', 2, 1), ('sb_ratio10', '10-day ratio', 2, 1),
                        ('sb_q25up', 'Q25 bull', 0, 1), ('sb_q25dn', 'Q25 bear', 0, -1), ('sb_m25up', 'M25 bull', 0, 1), ('sb_m25dn', 'M25 bear', 0, -1),
                        ('sb_m50up', 'M50 bull', 0, 1), ('sb_m50dn', 'M50 bear', 0, -1), ('sb_34_13up', '34/13 bull', 0, 1), ('sb_34_13dn', '34/13 bear', 0, -1)]
                cols = [x for x in cols if x[0] in H.columns]
                def sbcell(k, d, w, v):
                    if pd.isna(v): return ''
                    if k in ('sb_ratio5', 'sb_ratio10'): bg = tint(v, .7, 1.5)
                    else:
                        lo, hi = H[k].min(), H[k].max()
                        bg = tint(v, lo, hi) if w > 0 else tint(v, hi, lo)
                        if lo == hi: bg = '#eeeeee'
                    return badge(f'{v:.{d}f}' if d else f'{int(round(v))}', bg)
                parts.append(table(['Date'] + [lab for _, lab, _, _ in cols], [[esc(r['date'])] + [sbcell(k, d, w, r[k]) for k, _, d, w in cols] for _, r in H.iterrows()]))
                parts.append('<p style="margin:2px 0;font-size:12px;color:#555">Stockbee: bull columns green when high, bear columns green when low (within these 10 days). '
                             'Ratios: green above 1.5, red under 0.7. Q25/M25/M50 = up or down 25% in a quarter, 25% in a month, 50% in a month; 34/13 = 13% in 34 days.</p>')
            except Exception as e: core.log.warning('stockbee table failed: %s', e)
    # other readings in one coloured table (today vs 5 days ago)
    mp = core.paper_path('market_monitor.csv')
    if os.path.exists(mp):
        H = pd.read_csv(mp)
        if 'sb_ratio10' in H.columns and len(H) > 6:
            t0, t5 = H.iloc[-1], H.iloc[-6]
            spec = [
                    ('% stocks above 5-day average', 'above_5dma_%', 1, 25, 75, 'under 25 oversold, over 75 overbought'),
                    ('Hindenburg Omen in last 30 days', 'hindenburg_30d', None, None, None, 'warning sign of a top'),
                    ('Zweig breadth thrust in last 60 days', 'zweig_thrust_60d', None, None, None, 'rare, strong "safe to buy" sign')]
            rows = []
            for name, k, d, lo, hi, how in spec:
                if k not in H.columns: continue
                v, v5 = t0[k], t5[k]
                if d is None:
                    on = str(v).lower() in ('true', '1', '1.0')
                    good = (k == 'zweig_thrust_60d')
                    rows.append([esc(name), badge('YES' if on else 'no', ('#7bd389' if good else '#f8857a') if on else '#eeeeee'), '', esc(how)]); continue
                if k in ('sb_q25up', 'sb_34_13up'):
                    other = t0[k.replace('up', 'dn')]; col = tint(v - other, -100, 100)
                elif k in ('sb_q25dn', 'sb_34_13dn'):
                    other = t0[k.replace('dn', 'up')]; col = tint(other - v, -100, 100)
                else: col = tint(v, lo, hi)
                fmt = (lambda z: f'{z:.{d}f}') if d else (lambda z: f'{int(round(z))}')
                rows.append([esc(name), badge(fmt(v), col), fmt(v5) if pd.notna(v5) else '', esc(how)])
            parts.append('<h3 style="margin:16px 0 4px">📋 Other breadth readings</h3>')
            parts.append(table(['Reading', 'Today', '5 days ago', 'How to read'], rows))
    # MID 10
    if (c.get('wealth') or {}).get('email'):
        try:
            import wealth; parts.append(wealth.email_section(esc))
        except Exception as e: core.log.error('wealth email section failed: %s', e)
    # 6 Dec 2026 (PARESH): real money split 50% MID 10 / 50% GROWTH 10; one section each
    for pid_, share_ in REAL:
        if pid_ not in P: continue
        p10_ = P[pid_]; hp_ = core.paper_path(core.paper_file(p10_, 'holdings.json'))
        st_ = st if pid_ == MAIN else (json.load(open(hp_)) if os.path.exists(hp_) else {})
        ts_ = float(p10_.get('trailing_stop') or 0)
        def _sec(p10, st, ts, share):
            parts.append(f'<h2 style="margin:16px 0 4px">{"🌱" if "growth" in p10.get("id", "") else "🚀"} {esc(dict(mid10="MID 10", growth10="GROWTH 10", growth20="GROWTH 20").get(p10.get("id"), p10.get("name", "MID 10")))} <span style="font-size:13px;color:#555">· {share}% of stock money</span> <span style="font-size:12px;background:#e6f4ea;color:#137333;border-radius:8px;padding:1px 7px">✅ FINAL · real money</span></h2>')
            logp = os.path.join(core.HERE, core.paper_file(p10, 'paper_log.csv'))
            if os.path.exists(logp):
                L = pd.read_csv(logp); L = L[L['exec_date'].astype(str) == day]
                if len(L): parts.append('<p><b>Done at today\'s close:</b><br>' + '<br>'.join(f"{esc(r.action)} {tv(r.symbol)} @ {r.exec_price}" for r in L.itertuples()) + '</p>')
            sp = os.path.join(core.HERE, core.paper_file(p10, 'latest_signal.txt'))
            if st.get('pending'):
                pend = st['pending']
                parts.append(f"<p><b>Orders for the next trading day's close (signal {esc(pend['signal_date'])}):</b><br>" +
                             'BUY / HOLD: ' + ', '.join(tv(s) for s in pend['target']) + '<br>SELL: ' + (', '.join(tv(s) for s in sorted(set(st.get('units', {})) - set(pend['target']))) or '—') + '</p>')
            rows = []
            for s, u in sorted(st.get('units', {}).items()):
                cl = px.get(s); pk = st.get('peak', {}).get(s)
                if pd.isna(cl): continue
                lvl = pk * (1 - ts) if (pk and ts) else (st.get('exit_level') or {}).get(s)
                rows.append([tv(s), st.get('bought', {}).get(s, ''), f'{cl:,.2f}', f'{pk:,.2f}' if pk else '', f'{lvl:,.2f}' if lvl else '',
                             (cl / lvl - 1) * 100 if lvl else None, f'₹{u * cl:,.0f}'])
            rows.sort(key=lambda r: r[5] if r[5] is not None else 99)
            for r in rows: r[5] = cpct(r[5], 1, 2, 20) if r[5] is not None else ''
            if rows:
                gv = float(st.get('gold_units', 0) or 0) * float(st.get('gold_px') or 0)
                val = st.get('cash', 0) + gv + sum(u * float(px.get(s)) for s, u in st['units'].items() if pd.notna(px.get(s)))
                parts.append(f"<p>Paper value ₹{val:,.0f} (cash ₹{st.get('cash', 0):,.0f}" + (f", gold {esc(p10.get('gold', ''))} ₹{gv:,.0f}" if gv else '') + "). Closest to the stop first.</p>")
                parts.append(table(['Stock', 'Bought', 'Close', 'Highest close', f'Stop ({int(ts * 100)}% below high)' if ts else 'Exit: weekly SuperTrend (Friday close)', 'Above it', 'Value'], rows))
            elif not st.get('pending'): parts.append('<p>No holdings yet.</p>')
        _sec(p10_, st_, ts_, share_)
    held_syms = sorted(st.get('units', {})) or list((st.get('pending') or {}).get('target', []))
    try: parts += alerts_section(day)
    except Exception as e: core.log.warning('alerts section failed: %s', e)
    weekly = pd.Timestamp(day).weekday() == 4 or os.environ.get('FORCE_WEEKLY') == 'true'
    sec_png = core.paper_path('chart_sectors.png'); has_sec = False   # the coloured table says the same as the old bar chart
    if weekly:
        try: parts += sector_section(day, held_syms, has_sec)
        except Exception as e: core.log.warning('sector section failed: %s', e)
    # 🆕 new listings + NSE Ltd (BSE) — written by watchlists.py
    nse_png = core.paper_path('chart_nseltd.png'); has_nse = os.path.exists(nse_png)
    ip = core.paper_path('ipo_tracker.csv')
    if os.path.exists(ip) or has_nse:
        parts.append('<h2 style="margin:16px 0 4px">🆕 NSE Ltd + new listings (IPOs of the last 12 months)</h2>')
        parts.append('<p style="margin:2px 0;font-size:12px;color:#555">Watch only. These are not in MID 10 yet because the momentum rule needs about a year of prices; '
                     'NSE Ltd trades only on BSE (an exchange cannot list on itself). 🚀 = closing at its highest since listing (IPO-base breakout), '
                     '📈 = above its first-10-day high, 🔻 = below issue price.</p>')
        if has_nse: parts.append('<p><img src="cid:nseltd" style="max-width:100%"></p>')
        if os.path.exists(ip):
            I = pd.read_csv(ip)
            I['o'] = I['signal'].fillna('').map(lambda f: 0 if '🚀' in f else 1 if '📈' in f else 3 if '🔻' in f else 2)
            I.loc[I['exch'] == 'BSE', 'o'] = -1
            I = I.sort_values(['o', 'gain_pct'], ascending=[True, False])
            shown = I.head(30)
            fb = lambda f: badge(esc(f), '#7bd389' if '🚀' in f else '#c8ecc4' if '📈' in f else '#f8857a') if isinstance(f, str) and f else ''
            num = lambda v, d=2: '' if pd.isna(v) else f'{v:,.{d}f}'
            ir = [[f'<a href="https://www.tradingview.com/chart/?symbol={r["exch"]}:{esc(r["symbol"])}">{esc(r["symbol"])}</a> '
                   f'<a href="https://www.screener.in/company/{esc(r["symbol"])}/">🔍</a>', esc(r['exch']), esc(r['listed']), int(r['days']),
                   num(r['issue']), num(r['close']), cpct(r['gain_pct'], 0, -30, 80) if pd.notna(r['gain_pct']) else '',
                   cpct(r['list_gain_pct'], 0, -20, 50) if pd.notna(r['list_gain_pct']) else '', cpct(r['from_high_pct'], 1, -30, 0),
                   badge(num(r['cr_day'], 1), tint(r['cr_day'], 2, 50)) if pd.notna(r['cr_day']) else '', fb(r['signal'])] for _, r in shown.iterrows()]
            parts.append(table(['Stock (📈 · 🔍)', 'Exch', 'Listed', 'Days', 'Issue ₹', 'Close ₹', 'Gain vs issue*', 'Listing-day gain', 'From high', '₹ Cr/day', 'Signal'], ir))
            parts.append(f'<p style="margin:2px 0;font-size:12px;color:#555">Showing {len(shown)} of {len(I)} (breakouts first). *NSE Ltd: gain vs its first BSE close. '
                         'Full list: tab 🆕 IPO TRACKER in sheet 3.</p>')
    # one watch list of up to 150 from the engine + all 3 sheets
    mid10 = list(st['pending']['target']) if st.get('pending') else sorted(st.get('units', {}))
    W, csv_bytes, wr = [], None, []
    try: W, L, fr = watch150(c, F, t, mid10)
    except Exception as e: core.log.error('watch list failed: %s', e); L, fr = {}, {}
    if W:
        scr = lambda s: f'<a href="https://www.screener.in/company/{esc(s)}/">🔍</a>'
        pc = lambda x, d=1: '' if x is None or pd.isna(x) else f'{x:+.{d}f}%'
        nstrong = sum(r['tier'] == 1 for r in W)
        fresh = lambda x: 'not read' if x is None else ('✅ updated today' if x >= .6 else '⚠ looks stale (prices are not today\'s close; open the sheet\'s Auto-Run)')
        reg = (L.get('top100_note', '').split('Regime:')[1].split('·')[0].strip() if 'Regime:' in L.get('top100_note', '') else '')
        parts.append(f'<h2 style="margin:16px 0 4px">🎯 Today\'s verdict and WATCH {len(W)}</h2>')
        parts.append('<p style="margin:2px 0"><b>Buy:</b> only the 🟢 MID 10 stocks, on the dates the engine says (that is the tested system). '
                     f'<b>Monitor:</b> the rest. 🔵 STRONG ({nstrong} stocks) means the engine and your sheets agree, so these are the likeliest next MID 10 entries. '
                     '🟡 WATCH = one or two systems. ⚪ = trend broken, avoid.</p>')
        # the sheets' own regime (untested NNH override) is not shown: the engine's tested breadth rule is the one market signal
        parts.append(f'<p style="margin:2px 0;font-size:12px;color:#555">Sources: engine momentum rank (all stocks ≥ ₹5 Cr/day) · 🥇 TOP 100 from {esc(L.get("top100_from") or "n/a")}: {fresh(fr.get("top100"))} · '
                     f'🏆 POWER TOP 100 from sheet 1: {fresh(fr.get("power"))}</p>')
        vbg = {0: '#7bd389', 1: '#9ec5fe', 2: '#ffe08a', 3: '#fff3c4', 4: '#e0e0e0'}
        wr = [[str(i), tv(r['sym']) + ' ' + scr(r['sym']), badge(esc(r['verdict']), vbg[r['tier']]), esc(r['sector']), f"{r['close']:,.2f}" if r['close'] else '',
               cpct(r['from_hi'], 1, -25, 0), cpct(r['m1'], 1, -10, 10), r['eng'] or '', r['top100'] or '', (str(r['power']) + ' ' + esc(r['action'])) if r['power'] else '', esc(r['when'])]
              for i, r in enumerate(W, 1)]
        whdr = ['#', 'Stock (📈 TradingView · 🔍 Screener)', 'Verdict', 'Sector', 'Close', 'From 52w high', '1 month', 'Engine rank', 'TOP 100 rank', 'POWER rank / action', 'When to buy (sheet)']
        parts.append('@@WATCH@@')
        import io, csv
        b = io.StringIO(); w = csv.writer(b)
        w.writerow(['rank', 'symbol', 'verdict', 'sector', 'close', 'from_52w_high_%', '1m_%', 'engine_rank', 'top100_rank', 'power_rank', 'power_action', 'frameworks_agree', 'when_to_buy', 'tradingview', 'screener'])
        for i, r in enumerate(W, 1):
            w.writerow([i, r['sym'], r['verdict'], r['sector'], round(r['close'], 2) if r['close'] else '', round(r['from_hi'], 1) if r['from_hi'] is not None else '',
                        round(r['m1'], 1) if r['m1'] is not None else '', r['eng'] or '', r['top100'] or '', r['power'] or '', r['action'], r['agree'], r['when'],
                        f"https://www.tradingview.com/chart/?symbol=NSE:{r['sym']}", f"https://www.screener.in/company/{r['sym']}/consolidated/"])
        csv_bytes = '\ufeff' + b.getvalue()
        try: open(core.paper_path('watch150.csv'), 'w', encoding='utf-8').write(b.getvalue())   # also read by the live app (Lists tab)
        except Exception as e: core.log.warning('watch150.csv: %s', e)
    # BSE-only top 10 (watch only)
    bp = core.paper_path('bse_only_top.csv')
    if os.path.exists(bp):
        B = pd.read_csv(bp, dtype={'code': str}).head(10)
        if len(B):
            from urllib.parse import quote
            br = [[str(r['rank']), f'<a href="https://www.tradingview.com/chart/?symbol=BSE:{quote(str(r["symbol"]))}">{esc(r["symbol"])}</a> '
                   f'<a href="https://www.screener.in/company/{esc(r["code"])}/">🔍</a>', esc(str(r['name'])[:30]), esc(r['group']), f"{r['price']:,.2f}",
                   badge(f"{r['cr_per_day']:.1f}", tint(r['cr_per_day'], 1, 10)), cpct(r['vs_200dma_%'], 1, -10, 30),
                   badge('Yes', '#7bd389') if r['calm'] == 'Yes' else badge('No', '#eeeeee'), cpct(r['r6m_%'], 0, -20, 60), cpct(r['r12m_%'], 0, -20, 100)]
                  for _, r in B.iterrows()]
            parts.append(f'<h3 style="margin:16px 0 4px">🏦 BSE-ONLY top 10 (not listed on NSE) · close {esc(B["date"].iloc[0])}</h3>')
            parts.append('<p style="margin:2px 0;font-size:12px;color:#555">Watch only, ranked by the same momentum rule. Backtest: adding these did not improve the system '
                         'and deepened falls. Most trade thinly, so check ₹ Cr/day before any trade.</p>')
            parts.append(table(['#', 'Stock (📈 · 🔍)', 'Name', 'Group', 'Price', '₹ Cr/day', 'vs 200-DMA', 'Trend OK', '6 months', '12 months'], br))
    # scoreboard
    sb = []
    for pid, p in P.items():
        f = os.path.join(core.HERE, core.paper_file(p, 'paper_nav.csv'))
        if not os.path.exists(f): continue
        r = pd.read_csv(f).iloc[-1]
        sb.append([esc(p.get('sheet_tab', pid)), esc(r['date']), cpct(r['paper_return_%'], 1, -5, 5), cpct(r['nifty500_return_%'], 1, -5, 5), int(r['holdings'])])
    monthly = os.environ.get('FORCE_SCORECARD') == 'true'
    try:
        H_ = pd.read_csv(core.paper_path('market_monitor.csv'))['date'].astype(str)
        monthly = monthly or (len(H_) > 1 and H_.iloc[-1] == day and H_.iloc[-1][:7] != H_.iloc[-2][:7])
    except Exception: pass
    sc = []
    if monthly:
        try: sc = scorecard(P)
        except Exception as e: core.log.warning('scorecard failed: %s', e)
    if sc: parts += sc
    elif sb: parts += ['<h3 style="margin:16px 0 4px">Paper portfolios since start</h3>', table(['Portfolio', 'As of', 'Return', 'NIFTY 500 same period', 'Stocks'], sb)]
    try:   # 🐋 big bulk/block deals of the day (deals_alert.py; empty until NSE posts the day's file)
        import deals_alert; parts += deals_alert.email_section(sys.modules[__name__], c, day)
    except Exception as e: core.log.warning('deals section failed: %s', e)
    if monthly or os.environ.get('FORCE_SMART') == 'true':   # 🧠 smart money (smart_money.py, weekly refresh), monthly in the email
        try:
            import smart_money; parts += smart_money.email_section(sys.modules[__name__])
        except Exception as e: core.log.warning('smart money section failed: %s', e)
    sid = os.environ.get('SHEET_ID')
    if sid: parts.append(f'<p><a href="https://docs.google.com/spreadsheets/d/{esc(sid)}">Open the Google Sheet</a> (only if you want more detail: 🚨 MARKET MONITOR, 🚀 MID 10, 🚀 MID 10 STOPS).</p>')
    # CRASH ENGINE sheet, last 30 rows (built in GitHub by crash_sheet.py)
    cp = core.paper_path('crash_auto.csv')
    if os.path.exists(cp):
        X = pd.read_csv(cp).dropna(subset=['NIFTY 500', '500 DMA']).tail(30).iloc[::-1]
        # column, label, decimals, +1 = higher is better (green), -1 = higher is worse (red)
        spec = [('500 DMA', '500 DMA %', 2, 1), ('DMA chg 4d', '500 DMA chg 4d', 2, 1), ('SIGNAL', 'Signal', None, 0),
                ('Dollar/INR', 'USD/INR vs 50d %', 2, -1), ('FOREX', 'Forex reserves chg', 1, 1), ('Mean Dev', 'Reserves − $600bn', 1, 1),
                ('Dollar index', 'Dollar index vs 50d %', 2, -1), ('Bond yield', 'US 10Y vs 50d %', 2, -1), ('Crude', 'Crude vs 50d %', 2, -1),
                ('Gold', 'Gold vs 50d %', 2, -1), ('Silver', 'Silver vs 50d %', 2, 1), ('VIX', 'India VIX', 2, -1), ('VIX change %', 'VIX chg %', 1, -1),
                ('TREND (dist. days 25d)', 'Distribution days (25d)', 0, -1), ('GSR', 'Gold/Silver ratio', 0, -1), ('GSR risk', 'GSR risk', None, 0)]
        spec = [x for x in spec if x[0] in X.columns]
        rng = {k: (X[k].min(), X[k].max()) for k, _, d, _ in spec if d is not None}
        def cell(k, d, way, v):
            if pd.isna(v): return ''
            if k == 'SIGNAL': return badge(esc(v), '#7bd389' if v == 'BUY' else '#f8857a') if v in ('BUY', 'SELL') else ''
            if k == 'GSR risk':
                bg = '#f8857a' if 'EXTREME' in v else '#ffb27a' if 'HIGH' in v else '#ffe08a' if 'ELEVATED' in v else '#7bd389'
                return badge(esc(v), bg)
            lo, hi = rng[k]
            if way < 0: lo, hi = hi, lo
            txt = f'{v:,.{d}f}' if d else f'{int(round(v)):,}'
            return badge(txt, tint(v, lo, hi) if lo != hi else '#eeeeee')
        rows = [[esc(r['date']), f"{r['NIFTY 500']:,.0f}"] + [cell(k, d, w, r[k]) for k, _, d, w in spec] for _, r in X.iterrows()]
        parts.append('<h3 style="margin:16px 0 4px">🚨 CRASH ENGINE: 500 DMA + macro (last 30 days, newest first)</h3>')
        parts.append('<p style="margin:2px 0;font-size:12px;color:#555">Each column is coloured within these 30 days: <b>green = good for stocks, red = bad</b> '
                     '(so a rising VIX, dollar, crude, gold or US yield shows red; rising NIFTY vs its 500-DMA, reserves or silver shows green). '
                     'Macro columns are % away from their own 50-day average. Full history: tab 🤖 VIX+Variance (auto) in your CRASH ENGINE sheet.</p>')
        parts.append('<div style="overflow-x:auto">' + table(['Date', 'NIFTY 500'] + [lab for _, lab, _, _ in spec], rows) + '</div>')
    # fit under Gmail's clip limit: show as many WATCH rows as fit (all 150 are always in the attached CSV)
    if '@@WATCH@@' in parts:
        i = parts.index('@@WATCH@@'); base = len(''.join(p for p in parts if p != '@@WATCH@@').encode()) + 3000
        k = len(wr)
        while k > 20 and base + len(table(whdr, wr[:k]).encode()) > MAX_HTML: k -= 10
        note = '' if k >= len(wr) else (f'<p style="margin:2px 0;font-size:12px;color:#555">Top {k} shown (email size limit); '
                                         f'all {len(wr)} with links are in the attached watch150 CSV.</p>')
        parts[i] = table(whdr, wr[:k]) + note
    parts.append('<p style="color:#777;font-size:11px">Mechanical output of backtested rules from the nse-engine on GitHub. Paper trading; not investment advice.</p>')
    msg = EmailMessage(); msg['Subject'] = f"NSE engine {day}: {S.get('signal', '')} | MID 10"; msg['From'] = user; msg['To'] = to
    msg.set_content('Open this email in HTML view.')
    body = '<div style="font-family:Arial,sans-serif;max-width:760px">' + ''.join(parts) + '</div>'
    core.log.info('daily email HTML size: %.0f KB (Gmail clips above ~102 KB)', len(body.encode()) / 1024)
    msg.add_alternative(body, subtype='html')
    if has_chart:
        msg.get_payload()[1].add_related(open(core.paper_path('market_chart.png'), 'rb').read(), 'image', 'png', cid='<chart>')
    if has_nse: msg.get_payload()[1].add_related(open(nse_png, 'rb').read(), 'image', 'png', cid='<nseltd>')
    for k, f in atlas:
        msg.get_payload()[1].add_related(open(f, 'rb').read(), 'image', 'png', cid=f'<{k}>')
    if has_sec: msg.get_payload()[1].add_related(open(sec_png, 'rb').read(), 'image', 'png', cid='<sectors>')
    pv = os.environ.get('EMAIL_PREVIEW')
    if pv:   # write the email as a web page (images next to it) instead of sending
        import shutil; os.makedirs(pv, exist_ok=True)
        imgs = {'chart': core.paper_path('market_chart.png'), 'nseltd': nse_png, 'sectors': sec_png, **dict(atlas)}
        page = body
        for k, f in imgs.items():
            if f'cid:{k}"' in page and os.path.exists(f): shutil.copy(f, os.path.join(pv, f'{k}.png')); page = page.replace(f'cid:{k}"', f'{k}.png"')
        open(os.path.join(pv, 'daily_email.html'), 'w').write(f'<html><head><meta charset="utf-8"><title>{esc(msg["Subject"])}</title></head><body>'
                                                         f'<p style="font:12px Arial;color:#777">Subject: {esc(msg["Subject"])} · HTML size {len(body.encode())/1024:.0f} KB</p>{page}</body></html>')
        core.log.info('preview written to %s (not sent)', pv); return
    if csv_bytes: msg.add_attachment(csv_bytes, subtype='csv', filename=f'watch150_{day}.csv')
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context()) as s:
        s.login(user, pw); s.send_message(msg)
    open(sent, 'w').write(day); core.log.info('daily email sent to %s', to)

if __name__ == '__main__':
    main()
