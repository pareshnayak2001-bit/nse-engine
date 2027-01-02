#!/usr/bin/env python3
"""Data for the Telegram question bot ("why is TATAELXSI in MID 10?", "market mood today?").

Every evening this writes one plain-text snapshot of the engine's own numbers:
  RULES    how MID 10 picks and sells (from config.yaml, so it follows any rule change)
  MARKET   breadth signal, breadth trend, crash-engine reading, sector strength
  MID10    holdings / pending buys with stop levels and P&L, the latest signal text, promoter & results checks, recent alerts
  PAPER    every paper portfolio's latest value vs NIFTY 500
  STOCKS   the 500 most-traded NSE stocks: price, returns, volatility, liquidity, size rank, trend checks,
           today's MID 10 rank, or the exact rule each one fails
The Google Apps Script bot (telegram_bot/AskBot.gs) reads it from the hidden tab '🤖 BOT DATA' of the main sheet (SHEET_ID)
and hands it to Gemini with the question. A copy is kept in state/bot_context.txt.
BOT_DATA_DRY_RUN=true: write the local file only."""
import os, json, datetime as dt
import numpy as np, pandas as pd
import core

TAB = '🤖 BOT DATA'
CHUNK = 40000                 # Google Sheets allows 50,000 characters per cell
MID = 'mid10'
DRY = os.environ.get('BOT_DATA_DRY_RUN', '').lower() in ('1', 'true', 'yes')


def f(x, nd=1, pct=False):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return '-'
    if x != x or x in (float('inf'), float('-inf')): return '-'
    return f'{x * (100 if pct else 1):.{nd}f}'


def read_csv(path, **k):
    try: return pd.read_csv(path, **k) if os.path.exists(path) else pd.DataFrame()
    except Exception as e:
        core.log.warning('bot data: cannot read %s: %s', path, e); return pd.DataFrame()


def rules_text(c, P):
    R = c['rule']; floor = P.get('min_turnover_cr', R['min_turnover_cr']); lo, hi = P.get('size_rank', [1, 99999])
    reg = P.get('regime', R['regime']); gold = P.get('gold')
    rest = f'the rest in {gold} (gold ETF)' if gold else 'the rest in cash'
    market = {
        'breadth200_twostep': f'Market rule (checked every evening): if under 40% of the 500 most-traded NSE stocks are above their 200-day average, '
                              f'hold only 50% in stocks and {rest}; under 25%, hold 0% stocks (all {"gold" if gold else "cash"}). At 40% or more, 100% in stocks. '
                              'On the day the rule changes, the portfolio re-ranks and trades at the next close.',
        'breadth200_40': f'Market rule (checked every evening): if under 40% of the 500 most-traded NSE stocks are above their 200-day average, hold 50% in stocks and {rest}. '
                         'On the day the rule changes, the portfolio re-ranks and trades at the next close.',
        'nifty200_half': f'Market rule: if NIFTY 50 is below its 200-day average, hold 50% in stocks and {rest}.',
    }.get(reg, 'Market rule: always 100% in stocks.')
    ts = P.get('trailing_stop')
    return '\n'.join([
        f"{P.get('name', 'MID 10')} — how the system works (a backtested, mechanical rule for paper trading; started 27 Nov 2026 with Rs 10 lakh paper money).",
        'Who can be picked (all must be true on the rebalance day):',
        f"  1. Price at least Rs {P.get('min_price', R['min_price'])} and at least 250 trading days of history.",
        f"  2. Liquidity: 20-day median traded value at least Rs {floor} crore a day.",
        f"  3. Mid cap: size rank {lo}-{hi}, where size rank = rank by 20-day median traded value among all such stocks (1-100 ~ large caps, 101-250 ~ mid caps, 251-500 ~ small caps).",
        '  4. Uptrend: close above its 200-day average AND 50-day average above the 200-day average.',
        f"  5. Close at least {int(R['near_high'] * 100)}% of its 52-week high.",
        f"  6. Not among the wildest {int(round((1 - R['max_vol_quantile']) * 100))}% by 1-year volatility (within the mid-cap list).",
        'Score: average of two z-scores, (6-month return / 1-year volatility) and (12-month return / 1-year volatility) — the NSE Momentum Index method '
        '(risk-adjusted momentum). Highest score = rank 1.',
        f"Buy: the top {P.get('top_n', R['top_n'])} by score, equal weight, on the first trading day of each month (signal at that close, trade at the next close). "
        f"A holding is kept while it still ranks within the top {P.get('keep_rank', R['keep_rank'])}; otherwise it is sold and the next best is bought.",
        (f"Trailing stop: a holding is sold at the close when it closes {int(ts * 100)}% or more below its highest close since it was bought; "
         'the money waits until the next monthly rebalance.') if ts else 'No trailing stop.',
        market,
        'Fundamentals (EPS trend, PE vs 5-year median, FII/DII, promoter holding, pledges, results dates) are INFORMATION ONLY: tests showed filters on them hurt returns, '
        'so they never change the picks.',
        'Backtest 2015-2026, after tax, with delisted stocks: about 21-23% a year, worst fall about -29% to -32%. Win rate per trade about 46-52% (winners are bigger than losers).',
    ])


def market_text(c, F, t):
    L = []
    ms = {}
    try: ms = json.load(open(core.paper_path('market_signal.json')))
    except Exception as e: core.log.warning('bot data: no market_signal.json: %s', e)
    if ms:
        L.append(f"Market signal for {ms.get('date')}: {ms.get('signal')}")
        L.append(f"Action: {ms.get('action')}")
        if ms.get('mf'): L.append(ms['mf'])
        L.append('Warnings: ' + ('; '.join(ms.get('warnings') or []) or 'none'))
        names = {'above_10dma_%': '% of top-500 above 10-DMA', 'above_20dma_%': '% above 20-DMA', 'above_50dma_%': '% above 50-DMA', 'above_200dma_%': '% above 200-DMA',
                 'up_4%': 'stocks up 4%+ today', 'down_4%': 'stocks down 4%+ today', 'ratio_5d': '5-day up/down ratio', 'ratio_10d': '10-day up/down ratio',
                 'new_highs': '52-week new highs', 'new_lows': '52-week new lows', 'nifty50': 'NIFTY 50', 'nifty_200dma': 'NIFTY 50 200-DMA',
                 'nifty_from_high_%': 'NIFTY 50 % from its high', 'death_cross': 'NIFTY 50-DMA below 200-DMA', 'hindenburg_30d': 'Hindenburg omen in last 30 days',
                 'zweig_thrust_60d': 'Zweig breadth thrust in last 60 days', 'all_above_200_%': '% of ALL NSE stocks above 200-DMA', 'all_above_50_%': '% of ALL NSE stocks above 50-DMA',
                 'mbm_net_%': 'Market breadth momentum net %'}
        n = ms.get('numbers') or {}
        L.append('Breadth numbers: ' + '; '.join(f'{v} = {n[k]}' for k, v in names.items() if k in n))
    L.append(f"MID 10 market-rule input today ({t.date()}): {f(F['br200'].loc[t])}% of the 500 most-traded stocks above their 200-day average.")
    mm = read_csv(core.paper_path('market_monitor.csv'))
    if len(mm):
        cols = [x for x in ['date', 'above_20dma_%', 'above_50dma_%', 'above_200dma_%', 'up_4%', 'down_4%', 'new_highs', 'new_lows', 'nifty50'] if x in mm.columns]
        L.append('Breadth trend, last 10 trading days (' + ', '.join(cols) + '):')
        L += ['  ' + ', '.join(str(r[x]) for x in cols) for _, r in mm[cols].tail(10).iterrows()]
    cr = read_csv(core.paper_path('crash_auto.csv'))
    if len(cr):
        keep = [x for x in ['date', 'NIFTY 500', '200 DMA', '500 DMA', 'DMA chg 4d', 'SIGNAL', 'VIX', 'VIX change %', 'TREND (dist. days 25d)', 'Dollar/INR',
                            'Dollar index', 'Bond yield', 'Gold', 'Crude', 'GSR risk'] if x in cr.columns]
        r = cr.dropna(subset=['NIFTY 500']).iloc[-1] if 'NIFTY 500' in cr.columns else cr.iloc[-1]
        L.append('Crash engine (latest): ' + '; '.join(f'{k} = {f(r[k], 2) if isinstance(r[k], (int, float, np.floating)) else r[k]}' for k in keep))
        sig = cr['SIGNAL'].dropna().tail(1) if 'SIGNAL' in cr.columns else []
        if len(sig): L.append(f"Last crash-engine BUY/SELL signal (500-DMA 4-day change beyond ±1.7): {sig.iloc[-1]} on {cr.loc[sig.index[-1], 'date']}")
    ss = read_csv(core.paper_path('sector_strength.csv'))
    if len(ss):
        L.append('Sector strength (n stocks, average return % over 1 month = r1, 3 months = r3), strongest first:')
        L += ['  ' + ', '.join(str(r[x]) for x in ss.columns) for _, r in ss.sort_values(ss.columns[2], ascending=False).iterrows()]
    sh = read_csv(core.paper_path('sector_history.csv'))
    if len(sh):
        last = sh[sh[sh.columns[0]] == sh[sh.columns[0]].max()]
        L.append('Weekly sector map (latest week; ' + ', '.join(sh.columns) + '):')
        L += ['  ' + ', '.join(str(x) for x in r) for r in last.values.tolist()]
    return '\n'.join(L)


def mid10_text(c, F, t, P):
    L = []; px = F['C'].loc[t]
    st = {}
    try: st = json.load(open(core.paper_path(core.paper_file(P, 'holdings.json'))))
    except Exception as e: core.log.warning('bot data: no MID 10 state: %s', e)
    log = read_csv(core.paper_path(core.paper_file(P, 'paper_log.csv')))
    if not len(log): log = read_csv(os.path.join(core.HERE, core.paper_file(P, 'paper_log.csv')))
    units = st.get('units') or {}; ts = float(P.get('trailing_stop') or 0); gold = P.get('gold')
    gp = None
    if gold and gold in units:
        try: gp = core.gold_price(t, gold)
        except Exception: gp = None
    def price(s):
        if s == gold: return gp
        v = px.get(s); return None if v is None or pd.isna(v) else float(v)
    if units:
        val = st.get('cash', 0) + sum(u * (price(s) or 0) for s, u in units.items())
        L.append(f"MID 10 holdings after the {t.date()} close (paper value Rs {val:,.0f}, cash Rs {st.get('cash', 0):,.0f}, stocks share {f(st.get('exposure', 1), 0, True)}%):")
        L.append('  symbol, bought on, buy price, close, P&L %, highest close since buy, stop level, % above stop, value Rs, today\'s MID 10 rank')
        ranked = core.momentum_scores(F, t, c, P); rk = {s: i + 1 for i, s in enumerate(ranked.index)}
        for s, u in sorted(units.items()):
            cl = price(s); pk = (st.get('peak') or {}).get(s)
            buy = log[(log['symbol'] == s) & (log['action'] == 'BUY')].tail(1) if len(log) else []
            bp = float(core.adj_price(s, buy['exec_date'].iloc[-1], float(buy['exec_price'].iloc[-1]))) if len(buy) else None
            lvl = pk * (1 - ts) if (pk and ts and s != gold) else None
            L.append('  ' + ', '.join([s, (st.get('bought') or {}).get(s, '-') or '-', f(bp, 2), f(cl, 2), f((cl / bp - 1) if cl and bp else None, 1, True),
                                       f(pk, 2), f(lvl, 2), f((cl / lvl - 1) if cl and lvl else None, 1, True), f(u * cl if cl else None, 0),
                                       str(rk.get(s, 'not ranked today (fails a rule or outside the mid-cap list)'))]))
        if st.get('stopped'): L.append('Stopped out since the last rebalance (cash waits for the next one): ' + ', '.join(st['stopped']))
    else:
        L.append('MID 10 has no holdings yet.')
    pend = st.get('pending')
    if pend:
        L.append(f"Pending orders from the {pend.get('signal_date')} signal (fill at the next trading day's close), stocks share {f(pend.get('exposure'), 0, True)}%: "
                 + ', '.join(f"{s} (rank {pend.get('ranks', {}).get(s, '?')})" for s in pend.get('target', [])))
    sig = os.path.join(core.HERE, core.paper_file(P, 'latest_signal.txt'))
    if os.path.exists(sig): L += ['', 'Latest MID 10 signal message (as sent on its date; if its stop % or market rule differ from RULES, RULES is current):', open(sig).read().strip()]
    ck = read_csv(core.paper_path('stock_checks.csv'))
    if len(ck):
        L += ['', 'MID 10 stock checks (from NSE filings; promoter_% = latest quarter, *_net_90d_% = % of company bought (+) or sold (-) in 90 days, deals_30d = bulk/block deals):',
              '  ' + ', '.join(ck.columns)] + ['  ' + ', '.join('' if pd.isna(x) else str(x) for x in r) for r in ck.values.tolist()]
    al = read_csv(core.paper_path('alerts_log.csv'), dtype=str)
    if len(al):
        L += ['', 'MID 10 alerts sent in the last 30 days (date, symbol, kind, text):']
        al = al[pd.to_datetime(al['date']) >= pd.Timestamp(t) - pd.Timedelta(days=30)]
        L += ['  ' + ', '.join(str(x) for x in r) for r in al.values.tolist()] or ['  none']
    return '\n'.join(L)


def paper_text(c):
    L = ['Paper portfolios (latest row: date, value Rs, return %, NIFTY 500 return % over the same time, Momentum 30 return %, holdings):']
    for P in c.get('portfolios') or []:
        nav = read_csv(os.path.join(core.HERE, core.paper_file(P, 'paper_nav.csv')))
        if not len(nav): nav = read_csv(core.paper_path(core.paper_file(P, 'paper_nav.csv')))
        if len(nav):
            r = nav.iloc[-1]
            L.append(f"  {P.get('sheet_tab', P['id'])}: {r['date']}, Rs {f(r['paper_value_rs'], 0)}, {f(r['paper_return_%'], 2)}%, NIFTY 500 {f(r['nifty500_return_%'], 2)}%, "
                     f"Momentum 30 {f(r['mom30_return_%'], 2)}%, {r['holdings']} holdings (since {nav['date'].iloc[0]})")
        else:
            L.append(f"  {P.get('sheet_tab', P['id'])}: no paper value yet")
    return '\n'.join(L)


def stocks_text(c, F, t, P, top=500):
    """One line per stock for the 500 most-traded stocks plus anything MID 10 holds or is about to buy."""
    R = c['rule']; Cl = F['C']; px = Cl.loc[t]; adv = F['adv'].loc[t]
    floor = P.get('min_turnover_cr', R['min_turnover_cr']); lo, hi = P.get('size_rank', [1, 99999])
    base = (px >= R['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna()
    el = base & (adv >= floor * 1e7)
    srank = adv[el].rank(ascending=False, method='first')
    mid = el & el.index.isin(srank[(srank >= lo) & (srank <= hi)].index)
    v = F['vol'].loc[t]; vcap = v[mid].quantile(R['max_vol_quantile'])
    ranked = core.momentum_scores(F, t, c, P); mrank = {s: i + 1 for i, s in enumerate(ranked.index)}
    score = ranked.to_dict()
    sec = read_csv(core.paper_path('sectors.csv'))
    sector = dict(zip(sec['symbol'], sec['sector'])) if len(sec) else {}
    st = {}
    try: st = json.load(open(core.paper_path(core.paper_file(P, 'holdings.json'))))
    except Exception: pass
    extra = set(st.get('units') or {}) | set((st.get('pending') or {}).get('target', []))
    allrank = adv[(px >= 20) & (F['n'].loc[t] >= 200)].rank(ascending=False, method='first')
    syms = list(allrank.sort_values().index[:top]) + [s for s in extra if s in px.index and s not in allrank.sort_values().index[:top]]
    c1 = Cl.iloc[-1] / Cl.iloc[-2] - 1; c5 = Cl.iloc[-1] / Cl.iloc[-6] - 1; c21 = Cl.iloc[-1] / Cl.iloc[-22] - 1
    lines = [f"All figures after the {t.date()} close. Columns: symbol | sector | close Rs | 1-day % | 1-week % | 1-month % | 6-month % | 12-month % | 1-yr volatility % | "
             f"Rs crore/day (20-day median) | size rank (by liquidity; MID 10 uses {lo}-{hi}) | % vs 200-DMA | 50-DMA above 200-DMA | % of 52-week high | "
             f"MID 10 status today (rank among the {len(ranked)} mid caps that pass every rule, and score; or the rules it fails)",
             f"Volatility cap today for MID 10: {f(vcap, 0, True)}% (the wildest {int(round((1 - R['max_vol_quantile']) * 100))}% of mid caps are skipped).",
             f"The 500 most-traded stocks, most traded first ({len(syms)} lines):"]
    for s in syms:
        cl = px.get(s); d200 = F['dma200'].loc[t].get(s); d50 = F['dma50'].loc[t].get(s); h52 = F['hi52'].loc[t].get(s)
        if s in mrank:
            status = f"MID 10 rank {mrank[s]} (score {score[s]:.2f})" + (' — in the MID 10 top 10' if mrank[s] <= P.get('top_n', 10) else '')
        else:
            why = []
            if not (cl >= R['min_price']): why.append(f"price under Rs {R['min_price']}")
            if not (F['n'].loc[t].get(s, 0) >= 250) or pd.isna(F['r12m'].loc[t].get(s)): why.append('under 1 year of history')
            if not (adv.get(s, 0) >= floor * 1e7): why.append(f'liquidity under Rs {floor} Cr/day')
            if s in srank.index and not (lo <= srank[s] <= hi): why.append(f"not a mid cap (size rank {int(srank[s])}; {'large cap' if srank[s] < lo else 'small cap'})")
            if not (cl > d200): why.append('below its 200-DMA')
            if not (d50 > d200): why.append('50-DMA below 200-DMA')
            if not (cl >= R['near_high'] * h52): why.append(f"more than {int(round((1 - R['near_high']) * 100))}% below its 52-week high")
            if mid.get(s, False) and not (v.get(s) <= vcap): why.append('too volatile (top 10% of mid caps)')
            status = 'not eligible: ' + ('; '.join(why) or 'no data')
        lines.append(' | '.join([s, str(sector.get(s, '-')), f(cl, 2), f(c1.get(s), 1, True), f(c5.get(s), 1, True), f(c21.get(s), 1, True),
                                 f(F['r6m'].loc[t].get(s), 0, True), f(F['r12m'].loc[t].get(s), 0, True), f(v.get(s), 0, True), f(adv.get(s, np.nan) / 1e7, 0),
                                 str(int(srank[s])) if s in srank.index else '-', f((cl / d200 - 1) if d200 else None, 1, True),
                                 'yes' if d50 > d200 else 'no', f(cl / h52 if h52 else None, 0, True), status]))
    return '\n'.join(lines)


def write_sheet(sections):
    path, sid = os.environ.get('GOOGLE_SA_JSON'), os.environ.get('SHEET_ID')
    if not path or not sid: core.log.info('bot data: no GOOGLE_SA_JSON / SHEET_ID, sheet not written'); return False
    import gspread
    sh = gspread.service_account(filename=path).open_by_key(sid)
    rows = [['section', 'text (read by the Telegram question bot; written by the nse-engine on GitHub every weekday evening)']]
    for name, text in sections:
        for i in range(0, max(1, len(text)), CHUNK): rows.append([name, text[i:i + CHUNK]])
    try: ws = sh.worksheet(TAB)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(TAB, rows=len(rows) + 5, cols=2)
        try: ws.hide()
        except Exception as e: core.log.warning('bot data: could not hide the tab: %s', e)
    ws.clear()
    if ws.row_count < len(rows): ws.resize(rows=len(rows) + 5)
    ws.update(rows, 'A1', value_input_option='RAW')
    core.log.info('bot data: %d rows written to tab %s', len(rows), TAB); return True


def main():
    c = core.cfg(); core.setup_logging(c, 'bot_data')
    P = {p['id']: p for p in c.get('portfolios', [])}.get(MID) or {}
    A, TV = core.build_panel(c); I = core.load_index(c); F = core.features(A, TV, I); t = F['C'].index[-1]
    now = dt.datetime.now().strftime('%d %b %Y %H:%M')
    sections = [('INFO', f'Snapshot written {now} IST from the nse-engine; prices are NSE closing prices of {t:%a %d %b %Y}. '
                         'Sources: NSE bhavcopy, NSE filings, Screener (fundamentals), Yahoo (macro).')]
    for name, fn in [('RULES', lambda: rules_text(c, P)), ('MARKET', lambda: market_text(c, F, t)), ('MID10', lambda: mid10_text(c, F, t, P)),
                     ('PAPER', lambda: paper_text(c)), ('STOCKS', lambda: stocks_text(c, F, t, P))]:
        try: sections.append((name, fn()))
        except Exception as e:
            core.log.exception('bot data: section %s failed: %s', name, e); sections.append((name, f'(this part could not be built today: {e})'))
    text = '\n\n'.join(f'=== {n} ===\n{x}' for n, x in sections)
    open(core.paper_path('bot_context.txt'), 'w').write(text)
    core.log.info('bot data: %d characters (%s)', len(text), ', '.join(f'{n} {len(x)}' for n, x in sections))
    if not DRY: write_sheet(sections)


if __name__ == '__main__':
    main()
