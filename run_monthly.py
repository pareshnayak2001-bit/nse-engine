#!/usr/bin/env python3
"""Run daily after update_data.py. It does three things:
 1. executes last signal's paper orders at today's close (the backtest buys at the close of the day AFTER the signal);
 2. marks the paper portfolio to market and appends paper_nav.csv (vs NIFTY 500 and NIFTY200 Momentum 30);
 3. on the first trading day of each month (the backtest's signal day) computes the new list, buy/sell vs current
    holdings and the market filter, logs it to paper_log.csv and sends it to Telegram / the Google Sheet (if enabled).
  python run_monthly.py           # normal daily call (cron)
  python run_monthly.py --force   # compute a signal today regardless of the date (e.g. to start paper trading)"""
import os, sys, json, glob, time, argparse
import numpy as np, pandas as pd
import core, outputs

QUEUE = []    # tonight's exits and order lists of the books that may write to Telegram; sent as ONE message (1 Jan 2027, PARESH: too many messages)
def say(c, P, text):
    if not outputs.book_on(c, P): core.log.info('[%s] paper book, not sent to Telegram: %s', P.get('id'), text.split('\n')[0]); return False
    QUEUE.append(text); return True

def label(P):
    """Book name in messages. MID 10's two halves hold the same shares, so an order must say which half trades (config label)."""
    return P.get('label') or P.get('name', P.get('id')).split(' - ')[0]

def send_queue(c):
    """If all tries fail, the evening summary (alerts.py) still names the same exits and trades."""
    if not QUEUE: return
    text = '\n\n'.join(QUEUE); QUEUE.clear()
    for i in range(3):
        try: outputs.telegram(c, text); return
        except Exception as e: core.log.error('telegram failed (try %d): %s', i + 1, e); time.sleep(5)

def load_state(c, P):
    p = core.paper_path(core.paper_file(P, 'holdings.json'))
    if os.path.exists(p): return json.load(open(p))
    return {'cash': float(c['portfolio']['capital']), 'units': {}, 'pending': None, 'start': None, 'bench0': None}

def save_state(c, s, P): json.dump(s, open(core.paper_path(core.paper_file(P, 'holdings.json')), 'w'), indent=1, default=str)

def append_csv(path, df):
    df.to_csv(path, mode='a', header=not os.path.exists(path), index=False)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--force', action='store_true'); a = ap.parse_args()
    c = core.cfg(); core.setup_logging(c, 'run_monthly')
    A, TV = core.build_panel(c); I = core.load_index(c); F = core.features(A, TV, I)
    t = F['C'].index[-1]
    # daily: save today's top-60 ranking so the collector knows which companies to watch (news, transcripts, orders)
    try:
        top = core.momentum_scores(F, t, c).head(60)
        pd.DataFrame({'date': str(t.date()), 'rank': range(1, len(top) + 1), 'symbol': top.index, 'score': top.round(3).values}).to_csv(core.paper_path('candidates.csv'), index=False)
    except Exception as e:
        core.log.warning('candidates not saved: %s', e)
    try: write_live_ref(F, t)
    except Exception as e: core.log.warning('live_ref.csv not saved: %s', e)
    try:      # 🧪 Strategy Lab (app): tonight's readings, so a tested rule can list today's stocks
        import lab_today
        lab_today.write(A, TV, F, t)
    except Exception as e: core.log.warning('lab_today.json not saved: %s', e)
    try: outputs.price_history(c, A, TV)
    except Exception as e: core.log.error('price-history sheet failed: %s', e)
    Fb = None
    books = c.get('portfolios') or [{'id': 'main', 'name': 'NSE Calm Trend Momentum', 'sheet_tab': c['outputs'].get('sheet_tab')}]
    last_real = max([i for i, P in enumerate(books) if P.get('final')], default=-1)
    for i, P in enumerate(books):
        FP = F
        if P.get('include_bse'):   # 18 Dec 2026 (PARESH chose): this book also sees young BSE-only listings (NSE Ltd); other books never do
            if Fb is None:
                Fb = F
                try:
                    X = core.bse_young(c, A.index)
                    if X is not None:
                        Cb, Tb, _ = X; Cb = Cb.drop(columns=[s for s in Cb.columns if s in A.columns]); Tb = Tb[Cb.columns]
                        Fb = core.features(pd.concat([A, Cb], axis=1), pd.concat([TV, Tb], axis=1), I)
                        core.log.info('[%s] + %d young BSE-only stocks: %s', P.get('id'), Cb.shape[1], ', '.join(Cb.columns[:10]))
                except Exception as e: core.log.warning('BSE-only stocks not added (book runs NSE-only): %s', e)
            FP = Fb
        try: run_portfolio(c, a, FP, I, t, P)
        except Exception as e: core.log.exception('portfolio %s failed: %s', P.get('id'), e)
        if i == last_real: send_queue(c)      # don't wait for the paper books
    send_queue(c)
    if SPLIT_NEWS:
        try: outputs.telegram(c, 'ℹ Split / bonus in your system stocks: ' + '; '.join(SPLIT_NEWS.values()) + '. Same value, more shares at a lower price. The books are updated. Zerodha adds the new shares by itself (bonus shares can take a few days). No action.')
        except Exception as e: core.log.error('telegram failed: %s', e)
    try:
        import tracking; tracking.write(c, F, I)   # 17 Dec 2026: 🧾 PICKS LOG / 📊 COHORTS / 📓 TRADE JOURNAL tabs
    except Exception as e: core.log.error('tracking tabs failed: %s', e)
    try: write_live_app(c)
    except Exception as e: core.log.warning('live_app.json not saved: %s', e)
    tabs = [P.get('sheet_tab') for P in (c.get('portfolios') or []) if P.get('sheet_tab')]
    tabs += [P['sheet_tab'] + ' STOPS' for P in (c.get('portfolios') or []) if P.get('sheet_tab') and (P.get('trailing_stop') or P.get('exit'))]
    try: outputs.mirror_tabs(c, tabs)
    except Exception as e: core.log.error('mirror to extra sheets failed: %s', e)

def write_live_ref(F, t):
    """state/live_ref.csv for the live price server (live/live.py, Dec 2026): for the 500 most-traded stocks (same set as the
    breadth rule) plus today's candidates, the sums of the last 199 / 49 / 19 closes, so the server can tell live whether a stock
    is above its 200 / 50 / 20-day average (today's live price counted in). Info only; the rules still run here each evening."""
    C = F['C']; top = (F['adv'].loc[t].where((F['n'].loc[t] >= 200) & (C.loc[t] >= 20)).rank(ascending=False) <= 500)
    syms = set(top[top].index)
    try: syms |= set(pd.read_csv(core.paper_path('candidates.csv'))['symbol'])
    except Exception: pass
    for f in ('holdings.json', 'holdings_mid10.json'):          # paper holdings shown in the app
        try: syms |= set(json.load(open(core.paper_path(f))).get('units', {}))
        except Exception: pass
    syms = sorted(s for s in syms if s in C.columns and pd.notna(C.loc[t, s]))
    W = C[syms].iloc[-199:]
    out = pd.DataFrame({'symbol': syms, 'close': C.loc[t, syms].round(2).values,
                        's199': W.sum(min_count=180).round(2).values, 's49': W.iloc[-49:].sum(min_count=45).round(2).values,
                        's19': W.iloc[-19:].sum(min_count=17).round(2).values, 'hi20': W.iloc[-20:].max().round(2).values,
                        'top500': [int(bool(top.get(s, False))) for s in syms],
                        # previous session's NSE close, so the app's "Today %" after the evening run is exact (8 Dec 2026)
                        'prev': C.loc[:t, syms].iloc[-2].round(2).values})
    out.insert(0, 'date', str(t.date())); out.to_csv(core.paper_path('live_ref.csv'), index=False)
    core.log.info('live_ref.csv: %d stocks (%d in the breadth set)', len(out), int(out['top500'].sum()))

APP_INDICES = [('NIFTY 50', 'NSE_INDEX|Nifty 50'), ('BANK NIFTY', 'NSE_INDEX|Nifty Bank'), ('NIFTY 500', 'NSE_INDEX|Nifty 500'),
               ('MIDCAP 150', 'NSE_INDEX|NIFTY MIDCAP 150'), ('SMALLCAP 250', 'NSE_INDEX|NIFTY SMLCAP 250'), ('INDIA VIX', 'NSE_INDEX|India VIX')]

def _entries(logp):
    """Entry date + price of each stock now held, from a paper_log csv (the BUY that opened the current holding)."""
    out = {}
    if not os.path.exists(logp): return out
    for r in pd.read_csv(logp).itertuples():
        act = str(r.action).upper()
        if act.startswith('BUY') and r.symbol not in out: out[r.symbol] = (str(r.exec_date), round(core.adj_price(r.symbol, r.exec_date, float(r.exec_price)), 2))   # restated for later splits
        elif 'SELL' in act: out.pop(r.symbol, None)
    return out

def write_live_app(c=None):
    """state/live_app.json for the serverless live app (live/app/index.html, Dec 2026): the paper portfolios (MID 10 and
    MOMENTUM 20) with each stock's units, entry price/date and exit level, their NAV history, today's candidates, the
    breadth reference sums (live_ref.csv), last evening's market mood / FII-DII / sectors, and each stock's Upstox
    instrument key, so the phone / Mac app needs just this one file plus the Upstox feed. Info only."""
    import gzip, re
    c = c or core.cfg()
    raw = core.http_get('https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz', timeout=120)
    txt = gzip.decompress(raw).decode('utf-8', 'replace'); keys = {}; names = {}
    for m in re.finditer(r'\{[^{}]*"segment"\s*:\s*"NSE_EQ"[^{}]*\}', txt):
        r = json.loads(m.group(0))
        if r.get('instrument_type') in ('EQ', 'BE', 'BZ', 'SM', 'ST'):
            keys.setdefault(r.get('trading_symbol'), r.get('instrument_key')); names.setdefault(r.get('trading_symbol'), r.get('name') or '')
    # NSE index keys (name -> Upstox key) for the app's 📈 sector-index RRG: browsers can't read Upstox's list (no CORS), so the app
    # reads this small file from GitHub instead (20 Dec 2026, PARESH: "complete rrg" — the RRG showed "Could not load the index list").
    try:
        ix = {}
        for m in re.finditer(r'\{[^{}]*"segment"\s*:\s*"NSE_INDEX"[^{}]*\}', txt):
            r = json.loads(m.group(0)); n = re.sub(r'\s+', ' ', str(r.get('trading_symbol') or r.get('name') or '').upper()).strip()
            k = r.get('instrument_key')
            if not k: continue
            # the app looks indices up by their long name ("NIFTY 50", "NIFTY FIN SERVICE"), which is the key's own suffix, and the short symbol
            for nm in (n, r.get('name'), k.split('|', 1)[-1]):
                nm = re.sub(r'\s+', ' ', str(nm or '').upper()).strip()
                if nm: ix.setdefault(nm, k)
        if len(ix) > 20:
            json.dump(dict(sorted(ix.items())), open(core.paper_path('nse_indices.json'), 'w'), separators=(',', ':'))
            core.log.info('nse_indices.json: %d NSE indices', len(ix))
    except Exception as e: core.log.warning('nse_indices.json not saved: %s', e)
    # every NSE stock (symbol -> [Upstox key, company name]) so the live app can search and paper trade any of them:
    # browsers can't read Upstox's own list (no CORS), but they can read this file from GitHub (Dec 2026)
    try:
        allsym = {s: [k, names.get(s, '')] for s, k in sorted(keys.items()) if s and k}
        # plus BSE-only companies (equity shares whose ISIN isn't on NSE), marked 'BSE'; a symbol that clashes gets '-BSE'
        try:
            nse_isin = {k.split('|', 1)[1] for k in keys.values() if k and '|' in k}; nb = 0
            btxt = gzip.decompress(core.http_get('https://assets.upstox.com/market-quote/instruments/exchange/BSE.json.gz', timeout=120)).decode('utf-8', 'replace')
            for m in re.finditer(r'\{[^{}]*"segment"\s*:\s*"BSE_EQ"[^{}]*\}', btxt):
                r = json.loads(m.group(0)); isin = r.get('isin') or (r.get('instrument_key') or '').split('|')[-1]; sym = r.get('trading_symbol')
                if not sym or not r.get('instrument_key') or not isin.startswith('INE') or isin[7:9] != '01' or isin in nse_isin: continue
                if r.get('instrument_type') in ('F', 'G', 'FI', 'GS', 'DB'): continue
                if sym in allsym: sym = sym + '-BSE'
                if sym not in allsym: allsym[sym] = [r['instrument_key'], r.get('name') or '', 'BSE']; nse_isin.add(isin); nb += 1
            core.log.info('nse_symbols.json: + %d BSE-only stocks', nb)
        except Exception as e: core.log.warning('BSE list not added: %s', e)
        json.dump(allsym, open(core.paper_path('nse_symbols.json'), 'w'), separators=(',', ':'))
        for s_, v_ in allsym.items():   # BSE-only holdings (NEW LISTINGS 10 can hold NSE Ltd) get their BSE Upstox key
            if len(v_) > 2 and s_ not in keys: keys[s_] = v_[0]
        core.log.info('nse_symbols.json: %d stocks (NSE + BSE-only)', len(allsym))
    except Exception as e: core.log.warning('nse_symbols.json not saved: %s', e)
    ref = pd.read_csv(core.paper_path('live_ref.csv'))
    cands = list(pd.read_csv(core.paper_path('candidates.csv'))['symbol'])[:20]
    num = lambda x: None if x is None or pd.isna(x) else float(x)
    cap = float(c['portfolio']['capital']); cfgP = {P['id']: P for P in c.get('portfolios', [])}
    def port(pid, title, rule):
        P = cfgP.get(pid, {'id': pid}); st = json.load(open(core.paper_path(core.paper_file(P, 'holdings.json'))))
        ent = _entries(os.path.join(core.HERE, core.paper_file(P, 'paper_log.csv')))
        navp = os.path.join(core.HERE, core.paper_file(P, 'paper_nav.csv'))
        nav = pd.read_csv(navp).tail(120) if os.path.exists(navp) else pd.DataFrame()
        rows = []
        for s, u in sorted((st.get('units') or {}).items()):
            d, px = ent.get(s, ((st.get('bought') or {}).get(s) or '', None))
            rows.append({'sym': s, 'key': keys.get(s), 'units': float(u), 'entry': px, 'since': d,
                         'exit': num((st.get('exit_level') or {}).get(s)), 'peak': num((st.get('peak') or {}).get(s)),
                         **({'small': ((st.get('size_rank') or {}).get(s) or 0) > P['small_day_fall_exit']['rank_over'], 'fell': (st.get('fall_sell') or {}).get(s)} if P.get('small_day_fall_exit') else {})})
        # 17 Dec 2026 (PARESH, pro-practice gaps): the real-money books' own fills of the last 120 days, so the app can compare
        # PARESH's Zerodha prices with the price the system assumed (🎯 Fills check). [exec date, symbol, BUY/SELL, price]
        fills, sigs = [], []   # sigs (30 Dec 2026, 🎯 Rule score): the same with the rule exits, X = weekly SuperTrend / results-day exit, last 400 days
        lp = os.path.join(core.HERE, core.paper_file(P, 'paper_log.csv'))
        if pid in ('mid10', 'mid10b', 'growth10') and os.path.exists(lp):
            try:
                lg = pd.read_csv(lp); when = pd.to_datetime(lg['exec_date'], errors='coerce'); act = lg['action'].astype(str).str.upper()
                kind = np.where(act.str.startswith('BUY'), 'B', np.where(act.str.startswith('SELL'), 'S', np.where(act.str.contains('-SELL'), 'X', '')))
                sigs = [[str(r.exec_date), str(r.symbol), k, float(r.exec_price)] for r, k, w in zip(lg.itertuples(), kind, when)
                        if k and w >= pd.Timestamp.now() - pd.Timedelta(days=400) and r.exec_price == r.exec_price]
                lg = pd.read_csv(lp); lg = lg[pd.to_datetime(lg['exec_date'], errors='coerce') >= pd.Timestamp.now() - pd.Timedelta(days=120)]
                fills = [[str(r.exec_date), str(r.symbol), 'S' if 'SELL' in str(r.action).upper() else 'B', float(r.exec_price)]
                         for r in lg.itertuples() if str(r.action).upper().startswith(('BUY', 'SELL')) and r.exec_price == r.exec_price]
            except Exception as e: core.log.warning('fills %s: %s', pid, e)
        return {'id': pid, 'title': title, 'rule': rule, 'final': bool(P.get('final')), 'capital': cap, 'cash': float(st.get('cash') or 0), 'fills': fills, 'sigs': sigs,
                'start': st.get('start'), 'bench0': st.get('bench0') or {}, 'exposure': float(st.get('exposure') or 1),
                'gold_units': float(st.get('gold_units') or 0), 'pending': bool(st.get('pending')), 'rows': rows,
                'targets': list((st.get('pending') or {}).get('target') or []), 'signal_date': (st.get('pending') or {}).get('signal_date'),
                # 17 Dec 2026 (PARESH, Kite basket): share in stocks after the pending rebalance (rest goes to gold) and the rule exits
                # since the last rebalance, so the app's 🔁 Rebalance page can size exact sell/buy orders on rebalance and exit days
                'pend_exposure': num((st.get('pending') or {}).get('exposure')), 'stopped': list(st.get('stopped') or []),
                'nav': nav[['date', 'paper_value_rs', 'paper_return_%', 'nifty500_return_%']].astype({'date': str}).values.tolist() if len(nav) else []}
    ports = [port('mid10', 'MID 10', 'Mid caps, top 10 · exit: weekly SuperTrend at Friday close · breadth rule with gold'),
             *([port('mid10b', 'MID 10 B', 'Second half of MID 10 · same rule, rebalanced on trading day 11')] if 'mid10b' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP['mid10b'], 'holdings.json'))) else []),
             *([port('midsmall', 'MID+SMALL 20', 'Mid + small caps (size rank 101-500, ≥ ₹5 Cr/day), top 20 · monthly rebalance · paper only')] if 'midsmall' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP['midsmall'], 'holdings.json'))) else []),
             *[port(g, t_, r_) for g, t_, r_ in [('growth10', 'GROWTH 10', 'Mid + small caps, top 50 by momentum, strong growers first (EPS +50%, sales +30%) · 10 stocks · exits: weekly SuperTrend + 5% results-day fall · 50% of stock money (real)'),
                                                  ('growth20', 'GROWTH 20', 'Same as GROWTH 10 with 20 stocks (keep while top 40) · paper only'),
                                                  # 15 Dec 2026 (PARESH): same rules with 30 stocks, paper only
                                                  ('growth30', 'GROWTH 30', 'Same as GROWTH 10 with 30 stocks (keep while top 60) · paper only'),
                                                  # 17 Dec 2026 (PARESH: "get such shares in our logic"): young listings only, paper only
                                                  ('new10', '🆕 NEW LISTINGS 10', 'Only stocks listed 1-12 months ago (before MID 10 / GROWTH 10 can hold them), all sizes, ≥ ₹10 Cr/day, best return since listing per unit of risk · new list every Friday · exits: weekly SuperTrend + breadth gold · paper only'),
                                                  ('new30', '🆕 NEW LISTINGS 30', 'Same as NEW LISTINGS 10 with up to 30 stocks, ≥ ₹3 Cr/day · holds fewer when fewer pass, never above 10% in one · new list every Friday · paper only')]
               if g in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP[g], 'holdings.json')))],
             # 30 Dec 2026 backtest on 2000-2026 (backtest/lab): paper only
             *([port('power8', 'POWER 8', 'Mid + small caps, top 8 by momentum + holders in profit (price vs the average price paid over a year) · keep while top 24 · exits: weekly SuperTrend, breadth + crash rule with gold · paper only')] if 'power8' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP['power8'], 'holdings.json'))) else []),
             # 2 Jan 2027 (PARESH: smaller companies with their own exit; backtest/sizeexit): paper only
             *([port('mid400', 'MID 10 WIDE', 'MID 10 reaching smaller companies (size rank 101-400, price from ₹20), top 10 · keep while top 20 · exits: weekly SuperTrend, and smaller shares (rank 251+) also after a 10% one-day fall · breadth + crash rule with gold · paper only')] if 'mid400' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP['mid400'], 'holdings.json'))) else []),
             # 1 Jan 2027 (PARESH): three methods averaged (vote3.py), paper only
             *([port('vote10', 'VOTE 10', 'Mid + small caps, top 10 by the average rank of three methods: momentum, holders in profit and the ranking model · keep while top 20 · exits: weekly SuperTrend, breadth + crash rule with gold · paper only')] if 'vote10' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP['vote10'], 'holdings.json'))) else []),
             *[port(f'vote{n}', f'VOTE {n}', f'Same as VOTE 10 with {n} stocks (keep while top {2 * n}) · paper only') for n in (20, 30) if f'vote{n}' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP[f'vote{n}'], 'holdings.json')))],
             # 🚀 QUALITY 10 paper portfolio (started 26 Nov 2026; PARESH 10 Dec: show it in the app, Paper tab + Today). Info only.
             *([port('q10', 'QUALITY 10', 'Mid + small caps (size rank 101-500, ≥ ₹10 Cr/day), top 10 by 60% momentum + 40% quality (ROCE, low debt, 3-yr profit + sales growth) · keep while top 20 · monthly rebalance · half cash when NIFTY < 200-DMA · paper only')] if 'q10' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP['q10'], 'holdings.json'))) else []),
             *([port('q30', 'QUALITY 30', 'Same as QUALITY 10 with 30 stocks (keep while top 60) · monthly rebalance · half cash when NIFTY < 200-DMA · paper only')] if 'q30' in cfgP and os.path.exists(core.paper_path(core.paper_file(cfgP['q30'], 'holdings.json'))) else []),
             port('main', 'MOMENTUM 20', 'All stocks ≥ ₹10 Cr/day, top 20 · monthly rebalance · half when NIFTY < 200-DMA')]
    try:      # 🏹 NITIN 9 swing paper book (nitin_book.py refreshes it again after its own evening step)
        import nitin_book
        np9 = nitin_book.app_port(keys)
        if np9: ports.append(np9)
    except Exception as e: core.log.warning('nitin9 port: %s', e)
    try:      # 📣 RESULTS JUMP 10 paper book (results_book.py refreshes it again after its own evening step)
        import results_book
        rj = results_book.app_port(keys)
        if rj: ports.append(rj)
    except Exception as e: core.log.warning('results10 port: %s', e)
    gk = keys.get('GOLDBEES')
    mood = {}
    try:
        m = json.load(open(core.paper_path('market_signal.json'))); n = m.get('numbers', {})
        mood = {'date': m.get('date'), 'signal': m.get('signal'), 'action': m.get('action'), 'mf': m.get('mf'), 'warnings': m.get('warnings', []),
                'n': {k: n.get(k) for k in ('above_200dma_%', 'above_50dma_%', 'above_20dma_%', 'new_highs', 'new_lows', 'ratio_5d', 'ratio_10d',
                                             'nifty50', 'nifty_200dma', 'nifty_from_high_%')}}
    except Exception: pass
    fii = []
    try: fii = pd.read_csv(core.paper_path('fii_dii_cash.csv')).tail(10)[['date', 'fii_net', 'dii_net']].values.tolist()
    except Exception: pass
    sectors = []
    try: sectors = pd.read_csv(core.paper_path('sector_strength.csv')).values.tolist()
    except Exception: pass
    out = {'date': str(ref['date'].iloc[0]) if len(ref) else '', 'made': pd.Timestamp.now(tz='Asia/Kolkata').strftime('%Y-%m-%d %H:%M'),
           'indices': [{'name': n, 'key': k} for n, k in APP_INDICES],
           'gold': {'sym': 'GOLDBEES', 'key': gk, 'units': ports[0]['gold_units']},
           'mid10': {'cash': ports[0]['cash'], 'exposure': ports[0]['exposure'], 'rows': ports[0]['rows']},   # older app versions
           # splits and bonuses [symbol, ex-date, price factor], coming week included: the app restates your own trades, alerts and (on the ex-date) the books
           'splits': [[r.symbol, str(r.ex_date.date()), float(r.factor)] for r in core.load_splits(c).itertuples() if (r.symbol, r.ex_date) not in core.BAD],
           'ports': ports, 'mood': mood, 'fii': fii, 'sectors': sectors,
           'cands': [{'sym': s, 'key': keys.get(s)} for s in cands],
           # breadth: [symbol, key, last close, sum of last 199 / 49 / 19 closes, 20-day high, in the 500-stock set]
           # + previous session's close (index 8, 8 Dec 2026)
           'ref': [[r.symbol, keys.get(r.symbol), num(r.close), num(r.s199), num(r.s49), num(r.s19), num(r.hi20), int(r.top500),
                    num(getattr(r, 'prev', None))]
                   for r in ref.itertuples() if keys.get(r.symbol)]}
    have = {r[0] for r in out['ref']}
    for P in ports:      # holdings outside the 500-stock list still need a key and a last close
        for r in P['rows']:
            if r['key'] and r['sym'] not in have: out['ref'].append([r['sym'], r['key'], None, None, None, None, None, 0]); have.add(r['sym'])
    json.dump(out, open(core.paper_path('live_app.json'), 'w'), separators=(',', ':'), default=str)
    miss = [r['sym'] for P in ports for r in P['rows'] if not r['key']] + [r['sym'] for r in out['cands'] if not r['key']]
    core.log.info('live_app.json: %d stocks with Upstox keys%s', len(out['ref']), f"; no key for {', '.join(miss)}" if miss else '')

_RD = None
def results_days():
    """{symbol: set of dates} with a results filing, from the collector's NSE announcements (last ~2 months)."""
    global _RD
    if _RD is None:
        _RD = {}
        for f in sorted(glob.glob(os.path.join(core.HERE, 'collect', 'announcements', '*.csv')))[-3:]:
            try: A = pd.read_csv(f, dtype=str)
            except Exception: continue
            m = A['category'].fillna('').str.contains('results') | (A['feed'] == 'Financial_Results') | A['subject'].fillna('').str.contains(r'financial results|outcome of board meeting', case=False)
            for sym, pub in zip(A.loc[m, 'symbol'], A.loc[m, 'pub']):
                d = pd.to_datetime(pub, format='%d-%b-%Y %H:%M:%S', errors='coerce')
                if pd.notna(d) and isinstance(sym, str): _RD.setdefault(sym, set()).add(d.date())
    return _RD

SPLIT_NEWS = {}   # {symbol: text} of the real-money books, sent as one message by main()

def clean_nav(navp, F, t):
    """One row per real trading day: a holiday that slipped in as a stand-in day (25 Dec 2026) and repeated days are dropped."""
    if not os.path.exists(navp): return
    N = pd.read_csv(navp); d = pd.to_datetime(N['date']); ix = F['C'].index
    M = N[(d < ix[0]) | d.isin(ix)].drop_duplicates('date', keep='last').sort_values('date')
    if len(M) != len(N) or list(M.index) != list(N.index): M.to_csv(navp, index=False); core.log.info('%s: removed %d repeated / holiday row(s)', os.path.basename(navp), len(N) - len(M))

def apply_splits(c, st, P, F, t, logp, navp):
    """Split / bonus in a holding (30 Dec 2026, BOSCHLTD 1 -> 20): more shares at the lower price, same value. Runs before anything is
    traded or valued, applies each event once (st['splits']), and if an event is found late it also corrects the NAV rows since then."""
    L = pd.read_csv(logp, dtype={'symbol': str}) if os.path.exists(logp) else pd.DataFrame(columns=['symbol', 'action', 'exec_date'])
    traded = L[L['action'].astype(str).str.contains('BUY|SELL|HOLD', na=False)].groupby('symbol')['exec_date'].max().astype(str).to_dict()
    S = None; C = F['C']
    for s in list(st['units']):
        for d, v in core.EVENTS.get(s, []):
            ds = str(d.date()); since = str((st.get('bought') or {}).get(s) or st.get('start') or '')
            if d > t or not since or ds <= since or ds in (st.get('splits') or {}).get(s, []): continue
            st.setdefault('splits', {}).setdefault(s, []).append(ds)
            if traded.get(s, '') >= ds:
                core.log.error('[%s] %s: split of %s found only after a rebalance on %s; share count NOT changed, check it by hand', P.get('id'), s, ds, traded[s]); continue
            old = float(st['units'][s]); new = old / v; st['units'][s] = new
            if s in (st.get('peak') or {}): st['peak'][s] = float(st['peak'][s]) * v
            if s in (st.get('exit_level') or {}): st['exit_level'][s] = round(float(st['exit_level'][s]) * v, 2)
            if st.get('pending') and s in st['pending'].get('last', {}) and str(st['pending']['signal_date']) < ds: st['pending']['last'][s] *= v
            ratio = f'1 share became {1 / v:g}'
            append_csv(logp, pd.DataFrame([{'signal_date': '', 'exec_date': ds, 'symbol': s, 'action': f'SPLIT/BONUS ({ratio})', 'exec_price': round(float(C.at[d, s]), 2),
                                            'weight_%': 0, 'value_rs': round(new * float(C.at[d, s]), 0), 'rank': '', 'fscore': ''}]))
            if os.path.exists(navp):
                N = pd.read_csv(navp); dd = pd.to_datetime(N['date']); m = (dd >= d) & dd.isin(C.index)
                if m.any():
                    N['paper_value_rs'] = N['paper_value_rs'].astype(float)
                    N.loc[m, 'paper_value_rs'] = (N.loc[m, 'paper_value_rs'] + (new - old) * C[s].reindex(dd[m]).to_numpy()).round(0)
                    N.loc[m, 'paper_return_%'] = ((N.loc[m, 'paper_value_rs'] / c['portfolio']['capital'] - 1) * 100).round(2); N.to_csv(navp, index=False)
            core.log.info('[%s] %s split / bonus on %s: units %.4f -> %.4f', P.get('id'), s, ds, old, new)
            if P.get('final'): SPLIT_NEWS[s] = f'{s}: {ratio} on {d:%d %b}'
            S = core.load_splits() if S is None else S      # an event only the price history shows is kept too, so the app and the P&L columns see it
            if not ((S['symbol'] == s) & ((S['ex_date'] - d).abs() <= pd.Timedelta(days=7))).any():
                S = pd.concat([S, pd.DataFrame([[s, d, v, core.PRICE_CHECK]], columns=core.SPLIT_COLS)], ignore_index=True); core.save_splits(S)
    if st.get('splits'): st['splits'] = {s: x for s, x in st['splits'].items() if s in st['units']}

def run_portfolio(c, a, F, I, t, P):
    cost = c['portfolio']['cost_per_side']; px = F['C'].loc[t]; st = load_state(c, P)
    logp, navp = (os.path.join(core.HERE, core.paper_file(P, f)) for f in ('paper_log.csv', 'paper_nav.csv'))
    clean_nav(navp, F, t); apply_splits(c, st, P, F, t, logp, navp)

    # 0) a new portfolio can start from a past signal date (config seed_signal), so it fills at the following close like the backtest
    sd = P.get('seed_signal')
    if sd and not st['start'] and not st['pending'] and not st['units']:
        sd = pd.Timestamp(sd)
        if sd in F['C'].index and sd <= t:
            core.log.info('[%s] seeding from the %s signal', P.get('id'), sd.date()); make_signal(c, F, sd, P, st, navp)
            if P.get('seed_fill_same_day') and st['pending']: st['pending']['fill_same_day'] = True   # 15 Dec 2026 (PARESH): buy at the seed day's own close
            save_state(c, st, P)

    # 1) execute pending orders at today's close (only if the signal came from an earlier day)
    if st['pending'] and (pd.Timestamp(st['pending']['signal_date']) < t or (st['pending'].get('fill_same_day') and pd.Timestamp(st['pending']['signal_date']) == t)):
        p = st['pending']; units = {k: float(v) for k, v in st['units'].items()}
        gsym = P.get('gold'); gpx = core.gold_price(t, gsym) if gsym else None; gu = float(st.get('gold_units', 0) or 0)
        if gu and not gpx: gpx = float(st.get('gold_px') or 0)
        value = st['cash'] + gu * (gpx or 0) + sum(u * px.get(s, np.nan) if pd.notna(px.get(s)) else u * p['last'].get(s, 0) for s, u in units.items())
        tgt = [s for s in p['target'] if pd.notna(px.get(s))]
        w = p['exposure'] / max(len(tgt), int(P.get('min_slots') or 0)) if tgt else 0   # min_slots: a short list never puts more than 1/min_slots in one stock, the rest stays in cash
        new_units, traded, rows = {}, 0.0, []
        band = float(P.get('rebalance_band') or 0)   # 4 Dec 2026 (PARESH chose): leave a holding alone unless it is > band away from its equal share
        goals, held_extra = {}, 0.0
        for s in set(units) | set(tgt):
            price = px.get(s) if pd.notna(px.get(s)) else p['last'].get(s, np.nan)
            cur = units.get(s, 0.0) * price; goal = value * w * (1 - cost) if s in tgt else 0.0
            if band and s in units and s in tgt and goal > 0 and abs(cur / goal - 1) <= band:
                held_extra += cur - goal; goal = cur
            goals[s] = (price, cur, goal)
        if held_extra > 0:   # kept holdings above their share: new buys share what is left, so cash never goes below zero
            nb = [s for s in tgt if s not in units]; tot = sum(goals[s][2] for s in nb)
            f = max(0.0, 1 - held_extra / tot) if tot else 1.0
            for s in nb: goals[s] = (goals[s][0], goals[s][1], goals[s][2] * f)
        for s in set(units) | set(tgt):
            price, cur, goal = goals[s]
            traded += abs(goal - cur)
            if goal > 0: new_units[s] = goal / price
            act = 'BUY' if s in tgt and s not in units else ('SELL' if s not in tgt else 'HOLD/REBALANCE')
            rows.append({'signal_date': p['signal_date'], 'exec_date': t.date(), 'symbol': s, 'action': act, 'exec_price': round(float(price), 2),
                         'weight_%': round(100 * w, 2) if s in tgt else 0, 'value_rs': round(goal, 0),
                         'rank': p['ranks'].get(s, ''), 'fscore': p['fscores'].get(s, '')})
        invested = sum(new_units[s] * (px.get(s) if pd.notna(px.get(s)) else p['last'][s]) for s in new_units)
        st['cash'] = value - invested - traded * cost; st['units'] = new_units; st['pending'] = None
        if gsym and gpx:   # the part not in stocks goes into the gold ETF (old gold counted in value above, so it is 'sold' into cash first)
            gval = value * (1 - p['exposure']) * (1 - cost); st['cash'] -= gval + abs(gval - gu * gpx) * cost
            if abs(gval - gu * gpx) > 1:
                rows.append({'signal_date': p['signal_date'], 'exec_date': t.date(), 'symbol': gsym, 'action': 'BUY' if gval > gu * gpx else 'SELL' if gval < 1 else 'HOLD/REBALANCE',
                             'exec_price': round(gpx, 2), 'weight_%': round(100 * (1 - p['exposure']), 2), 'value_rs': round(gval, 0), 'rank': 'gold', 'fscore': ''})
            st['gold_units'] = gval / gpx; st['gold_px'] = gpx
        elif gsym: core.log.warning('[%s] gold price not available; the non-stock part stays in cash', P.get('id'))
        st['exposure'] = p['exposure']
        old_peak = st.get('peak', {})
        st['peak'] = {s: max(float(old_peak.get(s, 0) or 0), float(px.get(s))) if s in units and s in old_peak else float(px.get(s) if pd.notna(px.get(s)) else p['last'].get(s))
                      for s in new_units}
        if P.get('small_day_fall_exit'):   # size rank on the day a share was picked; it stays with the holding, so its exit rule does not change midway
            st['size_rank'] = {s: (st.get('size_rank') or {}).get(s) if s in units else (p.get('size_rank') or {}).get(s) for s in new_units}
        st['bought'] = {s: str(t.date()) for s in new_units if s not in units} | {s: st.get('bought', {}).get(s, '') for s in new_units if s in units}
        if not st['start']:
            st['start'] = str(t.date()); st['bench0'] = {k: float(I[k].dropna().iloc[-1]) for k in ['NIFTY500', 'MOM30'] if k in I and I[k].notna().any()}
        append_csv(logp, pd.DataFrame(rows).sort_values(['action', 'symbol']))
        core.log.info('executed paper orders at %s close: %d holdings', t.date(), len(new_units))

    # 1b) trailing stop (config trailing_stop, e.g. 0.15): sell at today's close when it is that far below the highest close since buying;
    #     the cash waits for the next rebalance (as in the 2015-2026 backtest)
    ts = P.get('trailing_stop')
    if P.get('exit') == 'supertrend_weekly':   # 29 Nov 2026 (PARESH chose): sell when the weekly SuperTrend(10,3) is down at a week's close
        ts = None
        try:
            STW = core.weekly_supertrend(c); stops = []
            miss = [s for s in st['units'] if s not in STW and s in F['C'].columns]   # BSE-only holdings: SuperTrend from closes
            if miss and P.get('include_bse'): STW.update(core.weekly_supertrend_close(F['C'][miss]))
            st['exit_level'] = {s: round(STW[s]['level'], 2) for s in st['units'] if s in STW}
            for s in list(st['units']):
                w = STW.get(s); cl = px.get(s)
                if not w or w['up'] or pd.isna(cl) or str(w['week_end']) <= str(st.get('bought', {}).get(s, '')): continue
                u = st['units'].pop(s); st['cash'] += u * float(cl) * (1 - cost); st.get('peak', {}).pop(s, None); st['exit_level'].pop(s, None)
                st.setdefault('stopped', []).append(s)
                stops.append({'signal_date': '', 'exec_date': t.date(), 'symbol': s, 'action': 'EXIT-SELL (weekly SuperTrend down)', 'exec_price': round(float(cl), 2),
                              'weight_%': 0, 'value_rs': round(u * float(cl), 0), 'rank': '', 'fscore': ''})
            for s in st['units']:
                if pd.notna(px.get(s)): st.setdefault('peak', {})[s] = max(float(st.get('peak', {}).get(s, px[s])), float(px[s]))
            if stops:
                append_csv(logp, pd.DataFrame(stops))
                msg = f"🔴 {label(P)}: weekly SuperTrend turned down (week to {STW[stops[0]['symbol']]['week_end']}); sold at the {t.date()} close: " + \
                      ', '.join(f"{r['symbol']} @ {r['exec_price']}" for r in stops) + '. Sell yours on the next trading day if you still hold it. Cash waits for the next rebalance.'
                core.log.info(msg)
                try: say(c, P, msg)
                except Exception as e: core.log.error('telegram failed: %s', e)
        except Exception as e: core.log.exception('[%s] weekly SuperTrend exit failed: %s', P.get('id'), e)
    # 1c) results-day crash exit (6 Dec 2026, GROWTH 10/20; backtest/growth_bt.py PROTECT: 33.6%/yr vs 32.5%, better in both halves,
    #     worst fall -28.0% vs -28.9%): sell at the close when a holding falls >= results_gap_exit in a day within 3 trading days of a results filing
    rg = float(P.get('results_gap_exit') or 0)
    if rg and st['units']:
        try:
            i = F['C'].index.get_loc(t); prev = F['C'].iloc[i - 1]; win = {d.date() for d in F['C'].index[max(0, i - 2):i + 1]}
            RD = results_days(); stops = []
            for s in list(st['units']):
                cl, pc = px.get(s), prev.get(s)
                if pd.isna(cl) or pd.isna(pc) or st.get('bought', {}).get(s) == str(t.date()) or not (RD.get(s, set()) & win): continue
                if float(cl) / float(pc) - 1 <= -rg:
                    u = st['units'].pop(s); st['cash'] += u * float(cl) * (1 - cost); st.get('peak', {}).pop(s, None); (st.get('exit_level') or {}).pop(s, None)
                    st.setdefault('stopped', []).append(s)
                    stops.append({'signal_date': '', 'exec_date': t.date(), 'symbol': s, 'action': f'EXIT-SELL (fell {100 * (1 - float(cl) / float(pc)):.1f}% after results)',
                                  'exec_price': round(float(cl), 2), 'weight_%': 0, 'value_rs': round(u * float(cl), 0), 'rank': '', 'fscore': ''})
            if stops:
                append_csv(logp, pd.DataFrame(stops))
                msg = f"🔴 {label(P)}: results-day fall of {int(rg * 100)}%+; sold at the {t.date()} close: " + ', '.join(f"{r['symbol']} @ {r['exec_price']}" for r in stops) + '. Sell yours on the next trading day if you still hold it. Cash waits for the next rebalance.'
                core.log.info(msg)
                try: say(c, P, msg)
                except Exception as e: core.log.error('telegram failed: %s', e)
        except Exception as e: core.log.exception('[%s] results exit failed: %s', P.get('id'), e)
    # 1d) smaller shares only (2 Jan 2027, MID 10 WIDE, paper; backtest/sizeexit): a share picked at a size rank above rank_over that falls
    #     `fall` or more in one day is sold at the next day's close (later if it is locked at its lower limit or not traded); cash waits
    sf = P.get('small_day_fall_exit') or {}
    if sf and st['units']:
        try:
            i = F['C'].index.get_loc(t); pv = F['C'].iloc[i - 1]; due = {s: d for s, d in (st.get('fall_sell') or {}).items() if s in st['units']}; stops = []
            if any(d < str(t.date()) for d in due.values()):
                X = core.build_ohlv(c, cal_days=20); hi, lo = (X[k].loc[t] if t in X[k].index else pd.Series(dtype=float) for k in ('High', 'Low'))
                for s in [s for s, d in due.items() if d < str(t.date())]:
                    cl = px.get(s)
                    if pd.isna(cl) or pd.isna(hi.get(s)) or (hi[s] == lo[s] and float(cl) < float(pv[s])): core.log.info('[%s] %s: no buyers on %s, sale waits', P.get('id'), s, t.date()); continue
                    u = st['units'].pop(s); st['cash'] += u * float(cl) * (1 - cost); due.pop(s); st.get('peak', {}).pop(s, None); (st.get('exit_level') or {}).pop(s, None)
                    st.setdefault('stopped', []).append(s)
                    stops.append({'signal_date': '', 'exec_date': t.date(), 'symbol': s, 'action': f"EXIT-SELL (smaller share fell {100 * float(sf['fall']):g}%+ in a day)",
                                  'exec_price': round(float(cl), 2), 'weight_%': 0, 'value_rs': round(u * float(cl), 0), 'rank': '', 'fscore': ''})
            for s in st['units']:
                if s in due or st.get('bought', {}).get(s) == str(t.date()) or ((st.get('size_rank') or {}).get(s) or 0) <= sf['rank_over'] or pd.isna(px.get(s)) or pd.isna(pv.get(s)): continue
                if float(px[s]) < float(pv[s]) * (1 - float(sf['fall'])): due[s] = str(t.date()); core.log.info('[%s] %s fell %.1f%% today: sold at the next close', P.get('id'), s, 100 * (1 - float(px[s]) / float(pv[s])))
            st['fall_sell'] = due
            if stops:
                append_csv(logp, pd.DataFrame(stops)); msg = f"{label(P)}: smaller share sold after a big one-day fall: " + ', '.join(f"{r['symbol']} @ {r['exec_price']}" for r in stops); core.log.info(msg)
                try: say(c, P, msg)
                except Exception as e: core.log.error('telegram failed: %s', e)
        except Exception as e: core.log.exception('[%s] one-day-fall exit failed: %s', P.get('id'), e)
    if ts and st['units']:
        stops, peaks = [], st.setdefault('peak', {})
        for s in list(st['units']):
            cl = px.get(s)
            if pd.isna(cl): continue
            pk = max(float(peaks.get(s, cl)), float(cl))
            if st.get('bought', {}).get(s) != str(t.date()) and cl <= pk * (1 - ts):
                u = st['units'].pop(s); st['cash'] += u * float(cl) * (1 - cost); peaks.pop(s, None); st.setdefault('stopped', []).append(s)
                stops.append({'signal_date': '', 'exec_date': t.date(), 'symbol': s, 'action': f'STOP-SELL ({int(ts*100)}% trail)', 'exec_price': round(float(cl), 2),
                              'weight_%': 0, 'value_rs': round(u * float(cl), 0), 'rank': '', 'fscore': ''})
            else: peaks[s] = pk
        if stops:
            append_csv(logp, pd.DataFrame(stops))
            msg = f"🔴 {label(P)}: trailing stop hit at {t.date()} close: " + ', '.join(f"{r['symbol']} @ {r['exec_price']}" for r in stops) + '. Sell yours on the next trading day if you still hold it. Cash waits for the next rebalance.'
            core.log.info(msg)
            try: say(c, P, msg)
            except Exception as e: core.log.error('telegram failed: %s', e)

    # 2) mark to market
    gu = float(st.get('gold_units', 0) or 0)
    if gu:
        g = core.gold_price(t, P.get('gold', 'GOLDBEES'))
        if g: st['gold_px'] = g
    if st['units'] or gu:
        value = st['cash'] + gu * float(st.get('gold_px') or 0) + sum(u * (px.get(s) if pd.notna(px.get(s)) else 0) for s, u in st['units'].items())
        b = {k: (float(I[k].dropna().iloc[-1]) / st['bench0'][k] - 1) * 100 for k in (st['bench0'] or {}) if k in I}
        row = {'date': t.date(), 'paper_value_rs': round(value, 0), 'paper_return_%': round((value / c['portfolio']['capital'] - 1) * 100, 2),
               'nifty500_return_%': round(b.get('NIFTY500', np.nan), 2), 'mom30_return_%': round(b.get('MOM30', np.nan), 2), 'holdings': len(st['units'])}
        if not os.path.exists(navp) or str(t.date()) not in set(pd.read_csv(navp)['date'].astype(str)): append_csv(navp, pd.DataFrame([row]))

    # 3) signal day?
    prev = F['C'].index[-2] if len(F['C'].index) > 1 else t
    weekly = P.get('rebalance') == 'weekly'   # 1 Jan 2027 (PARESH: "new listings doesn't get updated automatically"): new list at every week's last close
    k = int(P.get('rebalance_day') or 1)   # k-th trading day of the month (4 Dec 2026: MID 10 half B rebalances on day 11)
    idx = F['C'].index; nth = int(((idx.year == t.year) & (idx.month == t.month) & (idx <= t)).sum())
    signal_day = (week_end(t, prev) if weekly else nth == k if k > 1 else t.month != prev.month) or a.force or bool(st.get('held_signal'))   # 17 Dec 2026: a held rebalance retries next day
    # a portfolio with regime_daily re-ranks on the day its market rule changes (as in the backtest)
    regime_change = bool(P.get('regime_daily')) and st.get('start') and not st.get('pending') and core.exposure(F, t, c, P) != st.get('exposure', core.exposure(F, t, c, P))
    if signal_day or regime_change:
        if regime_change and not signal_day: core.log.info('[%s] market rule changed -> exposure %s', P.get('id'), core.exposure(F, t, c, P))
        make_signal(c, F, t, P, st, navp)
    else:
        core.log.info('[%s] %s is not a signal day (trading day %d of the month); nothing to rebalance', P.get('id'), t.date(), k)
    if (ts or P.get('exit')) and (st['units'] or st.get('gold_units')):
        try: stop_tab(c, P, st, px, t, ts)
        except Exception as e: core.log.error('stop tab failed: %s', e)
    save_state(c, st, P)

def week_end(t, prev):
    """Is t the evening for a weekly list? Friday, or the next trading day when Friday was a holiday."""
    return t.weekday() == 4 or (t.isocalendar()[:2] != prev.isocalendar()[:2] and prev.weekday() != 4)

def stop_tab(c, P, st, px, t, ts):
    """Daily table of holdings with their trailing-stop level (tab '<sheet_tab> STOPS')."""
    from urllib.parse import quote
    lab = f'Stop at ({int(ts*100)}% below high)' if ts else 'Exit level (weekly SuperTrend, checked at Friday close)'
    hdr = ['Symbol (TradingView)', 'Bought', 'Close', 'Highest close since buy', lab, '% above stop', 'Value Rs']
    rows = []
    for s, u in sorted(st['units'].items()):
        cl = px.get(s); pk = st.get('peak', {}).get(s)
        lvl = pk * (1 - ts) if (ts and pk) else (st.get('exit_level') or {}).get(s)
        if pd.isna(cl) or not pk or not lvl: continue
        rows.append([f'=HYPERLINK("https://www.tradingview.com/chart/?symbol=NSE:{quote(s)}","{s}")', st.get('bought', {}).get(s, ''), round(float(cl), 2), round(pk, 2), round(lvl, 2),
                     round((float(cl) / lvl - 1) * 100, 1), round(u * float(cl), 0)])
    rows.sort(key=lambda r: r[5])
    gv = float(st.get('gold_units', 0) or 0) * float(st.get('gold_px') or 0)
    val = st['cash'] + gv + sum(u * float(px.get(s)) for s, u in st['units'].items() if pd.notna(px.get(s)))
    lines = [f"{P.get('name')} — stop levels after the {t.date()} close", f"Paper value Rs {val:,.0f}, cash Rs {st['cash']:,.0f}" + (f", gold ({P.get('gold')}) Rs {gv:,.0f}" if gv else '') + f", {len(st['units'])} holdings",
             'Stopped out since last rebalance: ' + (', '.join(st.get('stopped', [])) or '—'), ('A stock is sold at the close when it ends a day at or below its stop level.' if ts else 'A stock is sold when its weekly SuperTrend(10,3) turns down at a week\'s close (Friday); the level moves once a week.')]
    outputs.sheet(c, hdr, rows, lines, tab=P['sheet_tab'] + ' STOPS')

def resize(st, px, holds, expo, n, band):
    """{symbol: % of its equal share now} for kept holdings that are more than the band away from that share (the book trims or tops them up)."""
    val = lambda s: st['units'][s] * float(px.get(s)) if pd.notna(px.get(s)) else 0.0
    total = float(st['cash']) + float(st.get('gold_units') or 0) * float(st.get('gold_px') or 0) + sum(val(s) for s in st['units'])
    share = total * expo / max(1, n)
    if not band or share <= 0: return {}
    return {s: round(100 * val(s) / share) for s in holds if val(s) and abs(val(s) / share - 1) > band}

def order_text(P, t, px, sells, buys, holds, size, expo, n, blocked, warn):
    """The Telegram order list of a real-money book: what to sell, buy and resize, nothing else."""
    p = lambda s: f'{s} (₹{float(px[s]):,.2f})' if pd.notna(px.get(s)) else s
    L = [f"🛒 {label(P)}: trades for the next trading day (list of {t:%a %d %b})"]
    if sells: L.append(f'🔴 SELL ({len(sells)}): ' + ', '.join(map(p, sells)))
    if buys: L.append(f'🟢 BUY ({len(buys)}): ' + ', '.join(map(p, buys)))
    if size: L.append(f'⚖ RESIZE to an equal share: ' + ', '.join(f"{s} ({'trim' if v > 100 else 'add'}, now {v}% of its share)" for s, v in size.items()))
    rest = [s for s in holds if s not in size]
    if rest: L.append(f'HOLD ({len(rest)}): ' + ', '.join(rest))
    L.append(f'Each stock: {expo * 100 / max(1, n):.0f}% of this book.' + (f" Market rule: only {expo * 100:.0f}% in stocks, {100 - expo * 100:.0f}% in {P.get('gold') or 'cash'}." if expo < 1 else ''))
    if blocked: L.append('Skipped: ' + '; '.join(f'{s} ({w})' for s, w in blocked.items()))
    if P.get('label'): L.append('Only this half trades. The other half keeps its own shares, also of the same stock.')
    return '\n'.join(L + ['⚠ ' + w for w in warn] + ['Trade near the close. Full table: app or Sheet.'])

def make_signal(c, F, t, P, st, navp):
        px = F['C'].loc[t]
        ranked = core.new_listing_scores(F, t, c, P) if P.get('rank') == 'new_listings' else core.momentum_scores(F, t, c, P)
        mom_rank = {s: i + 1 for i, s in enumerate(ranked.index)}
        Q = None
        if P.get('rank') == 'blend_quality':
            ranked, Q = core.blend_quality(c, ranked, t, P)
        elif P.get('rank') == 'growth_first':
            ranked, Q = core.growth_first(c, ranked, t, P)
        fs = core.fscores(c, list(ranked.index[:max(80, 3 * c['rule']['keep_rank'])]), t)
        blocked, reviewed = {}, {}
        # 17 Dec 2026 (PARESH, GROWTH 10 fixes): data guard. If Screener growth data or the NSE promoter check is missing, the
        # rebalance is HELD (holdings unchanged), Telegram says why, and it retries each evening; after retry_days it goes ahead.
        dg = P.get('data_guard') or {}; hold_why, warn, no_promo = [], [], []
        if dg and P.get('rank') == 'growth_first' and Q is not None and len(Q):
            miss = [s for s in Q.index if pd.isna(pd.to_numeric(Q.at[s, 'eps_g'], errors='coerce')) and pd.isna(pd.to_numeric(Q.at[s, 'sales_g'], errors='coerce'))]
            if len(miss) > float(dg.get('max_missing', 0.4)) * len(Q):
                hold_why.append(f'Screener growth data missing for {len(miss)} of the top {len(Q)} ({", ".join(miss[:8])}{"…" if len(miss) > 8 else ""})')
            elif miss: warn.append(f'Screener growth data missing for {len(miss)} of the top {len(Q)}: ' + ', '.join(miss[:10]) + ' (they rank as non-growers)')
        pf = P.get('promoter_filter')
        if pf:   # 29 Nov 2026 test: skip NEW buys with a promoter warning, next-ranked comes up (MID 10 22.8%/yr vs 21.1%)
            try:
                import alerts
                cand = [s for s in ranked.index[:3 * int(P.get('top_n', 10))] if s not in st['units']]
                blocked = alerts.promoter_flags(cand, float(pf.get('holding_drop', 1)), float(pf.get('net_sold', 1)), missing=no_promo)
            except Exception as e:
                core.log.error('promoter filter failed (no stock skipped): %s', e); hold_why.append(f'NSE promoter check failed ({str(e)[:80]})')
            if blocked and pf.get('ai_review'):   # 6 Dec 2026 (PARESH): share-count check + Gemini scores each flagged stock; a KEEP lifts the skip
                try:
                    import promoter_ai
                    reviewed = promoter_ai.review(c, blocked, pf.get('ai_review') if isinstance(pf.get('ai_review'), dict) else {})
                    kept = {s: v for s, v in reviewed.items() if v.get('keep')}
                    blocked = {s: w for s, w in blocked.items() if s not in kept}
                except Exception as e: core.log.error('promoter AI review failed (plain rule stands): %s', e)
        if P.get('cfo_filter'):   # 17 Dec 2026 (PARESH chose): don't BUY a stock whose latest annual operating cash flow is negative
            for s in [x for x in ranked.index[:3 * int(P.get('top_n', 10))] if x not in st['units'] and x not in blocked]:
                try:
                    if core.cfo_negative(c, s, t): blocked[s] = 'negative operating cash flow (latest year)'
                except Exception as e: core.log.warning('cash-flow check %s: %s', s, e)
        if P.get('rebalance') == 'weekly':   # a stock just sold on its weekly trend must not come straight back in the same evening's list
            try:
                new = [s for s in ranked.index if s not in st['units'] and s not in blocked]; W = core.weekly_supertrend(c)
                miss = [s for s in new if s not in W]
                if miss and P.get('include_bse'): W.update(core.weekly_supertrend_close(F['C'].loc[:t, miss]))
                for s in new:
                    if s in W and not W[s]['up']: blocked[s] = 'weekly trend is down'
            except Exception as e: core.log.warning('[%s] weekly trend check for new buys failed: %s', P.get('id'), e)
        no_accts = []
        if P.get('weak_cash_debt_filter'):   # 1 Jan 2027 (PARESH chose): don't BUY a stock with weak cash AND debt above equity (SBC type)
            for s in [x for x in ranked.index[:3 * int(P.get('top_n', 10))] if x not in st['units'] and x not in blocked]:
                try: why = core.weak_cash_debt(c, s, t)
                except Exception as e: why = None; core.log.warning('cash and debt check %s: %s', s, e)
                if why: blocked[s] = why
                elif why is None: no_accts.append(s)
        if dg and hold_why:
            h = st.get('held_signal') or {'since': str(t.date()), 'tries': 0}
            h['tries'] = int(h.get('tries', 0)) + 1; h['why'] = hold_why
            if h['tries'] <= int(dg.get('retry_days', 3)):
                st['held_signal'] = h
                msg = (f"⚠ {P.get('name', P.get('id')).split(' - ')[0]}: rebalance ON HOLD ({t.date()}), holdings unchanged. " + '; '.join(hold_why) +
                       f". Retrying tomorrow evening (try {h['tries']} of {int(dg.get('retry_days', 3))}); after that it goes ahead with the data it has.")
                core.log.warning(msg)
                try:
                    if h.get('told') != str(t.date()) and say(c, P, msg): h['told'] = str(t.date())      # the engine runs 2-3 times an evening: say it once
                except Exception as e: core.log.error('telegram failed: %s', e)
                return
            warn.append(f"Data was missing on {h['tries'] - 1} evening(s) since {h['since']} (" + '; '.join(hold_why) + '); going ahead with the data available')
        st.pop('held_signal', None)
        # 17 Dec 2026 (backtest/pro_bt.py, PARESH's tax item): a holding that would leave only on rank, 305-365 days after it was
        # bought, is kept until it turns long-term (LTCG 12.5% vs STCG 20%). MID 10 30.3 vs 30.0%/yr, GROWTH 10 31.8 vs 31.6, both halves.
        thd = int(P.get('tax_hold_days') or 0); tax_keep = set()
        if thd:
            for s, b in (st.get('bought') or {}).items():
                try: age = (t - pd.Timestamp(b)).days
                except Exception: continue
                if s in st['units'] and 365 - thd <= age <= 365: tax_keep.add(s)
        target, ranked_f = core.pick(ranked, list(st['units']), c, fs, P, block=set(blocked), tax_keep=tax_keep)
        kept_tax = [s for s in tax_keep if s in target and s not in list(ranked_f.index)[:int(P.get('keep_rank', 20))]]
        expo = core.exposure(F, t, c, P)
        st['stopped'] = []
        held = set(st['units'])
        sells, buys, holds = sorted(held - set(target)), [s for s in target if s not in held], sorted([s for s in target if s in held], key=lambda s: list(ranked_f.index).index(s))
        try:
            import tracking; tracking.log_picks(P, t, target, ranked_f, px, buys)   # 17 Dec 2026: append-only 🧾 PICKS LOG
        except Exception as e: core.log.error('picks log failed: %s', e)
        if dg and set(no_promo) & set(buys): warn.append('No NSE shareholding data for new buy ' + ', '.join(s for s in buys if s in no_promo) + ' (promoter check not possible; look at Screener before buying)')
        if set(no_accts) & set(buys): warn.append('No cash and debt figures for new buy ' + ', '.join(s for s in buys if s in no_accts) + ' (look at Screener before buying)')
        ranks = {s: i + 1 for i, s in enumerate(ranked_f.index)}
        told = (st.get('pending') or {}).get('signal_date') == str(t.date()) and (st['pending'] or {}).get('target') == target   # a second run on the same evening
        st['pending'] = {'signal_date': str(t.date()), 'target': target, 'exposure': expo, 'ranks': {s: ranks.get(s, '') for s in target},
                         'fscores': {s: (None if pd.isna(fs.get(s, np.nan)) else int(fs[s])) for s in target}, 'last': {s: float(px[s]) for s in set(target) | held if pd.notna(px.get(s))}}
        if P.get('small_day_fall_exit'): sz = core.size_ranks(F, t, c, P); st['pending']['size_rank'] = {s: int(sz[s]) for s in target if s in sz.index}
        n50, d200 = F['nifty'].loc[t], F['nifty_dma200'].loc[t]
        nav = pd.read_csv(navp).iloc[-1].to_dict() if os.path.exists(navp) else None
        lines = [f'{P.get("name", "NSE Calm Trend Momentum")} — signal {t.date()} (trade at the next trading day\'s close)',
                 (f'Market filter: {F["br200"].loc[t]:.0f}% of the 500 most-traded stocks above their 200-DMA (under 40% → half cash) → invest {int(expo * 100)}% in stocks'
                  if P.get('regime') == 'breadth200_40' else
                  f'Market filter: {F["br200"].loc[t]:.0f}% of the 500 most-traded stocks above their 200-DMA (under 40% → 50% stocks, under 25% → 0%) → invest {int(expo * 100)}% in stocks'
                  + (f', {100 - int(expo * 100)}% in {P["gold"]}' if P.get('gold') and expo < 1 else '')
                  + (' — CRASH RULE ON: NIFTY 50 fell 7%+ in 5 days within the last 20 sessions → no stocks until it clears' if core.crash_on(F, t, P) else '')
                  if P.get('regime') == 'breadth200_twostep' else f'Market filter: NIFTY 50 {n50:,.0f} vs 200-DMA {d200:,.0f} → invest {int(expo * 100)}% in stocks'),
                 f'Piotroski filter: {"F-score >= " + str(c["rule"]["piotroski_min"]) if c["rule"].get("piotroski_min") else "off"}; '
                 f'{len(ranked)} stocks pass the trend rules, {len(ranked_f)} after the filter',
                 f'Each holding: {expo * 100 / max(1, len(target), int(P.get("min_slots") or 0)):.1f}% of capital']
        if pf or P.get('cfo_filter'): lines.append(('Promoter + cash-flow filters' if P.get('cfo_filter') else 'Promoter + cash and debt filters' if P.get('weak_cash_debt_filter') else 'Promoter filter') + ' (new buys): ' + ('; '.join(f'{s} skipped ({w})' for s, w in blocked.items()) or 'no stock skipped'))
        if kept_tax: lines.append('Kept for long-term tax (12 months near, would have left on rank): ' + ', '.join(kept_tax))
        lines += ['⚠ ' + w_ for w_ in warn]
        if reviewed:
            import promoter_ai
            lines += ['Promoter review (share count + Gemini score of all conditions):'] + ['  ' + promoter_ai.line(s, v) for s, v in reviewed.items()]
        if nav: lines.append(f"Paper since {st['start']}: {nav['paper_return_%']:+.1f}% vs NIFTY 500 {nav['nifty500_return_%']:+.1f}%, Momentum 30 {nav['mom30_return_%']:+.1f}%")
        lines += ['', f'SELL ({len(sells)}): ' + (', '.join(sells) or '—'), f'BUY ({len(buys)}): ' + (', '.join(buys) or '—'), f'HOLD ({len(holds)}): ' + (', '.join(holds) or '—'), '',
                  'Rank  Symbol  Price  6m%  12m%  Vol%  F-score  Rs Cr/day  EPS-up-4-qtrs  PE-vs-5y-median']
        hdr = ['Rank', 'Symbol', 'Action', 'Price', '6m %', '12m %', 'Vol %', 'F-score', 'Rs Cr/day', 'EPS up 4 qtrs in a row', 'PE vs 5y median', 'FII % (chg 1q / 4q)', 'DII % (chg 1q / 4q)']; rows = []
        info = {}; fetch = P.get('info_fetch', True)   # false = only saved Screener pages (each download waits 8 s)
        for s in target:      # info only — does not change the rule
            try: info[s] = core.pe_eps_info(c, s, fetch)
            except Exception as e: core.log.warning('pe/eps info %s: %s', s, e); info[s] = {}
            try: info[s].update(core.fii_dii_info(c, s, fetch))
            except Exception as e: core.log.warning('fii/dii %s: %s', s, e)
        def pe_txt(d):
            if d.get('pe') and d.get('pe_median5y'):
                x = d['pe'] / d['pe_median5y'] - 1
                return f"{d['pe']:.0f} vs {d['pe_median5y']:.0f} ({x * 100:+.0f}%)" + (' ⚠ stretched' if x > 0.5 else '')
            return 'n/a (loss/no data)' if d else ''
        for s in target:
            f_ = st['pending']['fscores'].get(s); act = 'BUY' if s in buys else 'HOLD'
            r = [ranks.get(s, ''), s, act, round(float(px[s]), 2), round(float(F['r6m'].loc[t][s]) * 100, 0), round(float(F['r12m'].loc[t][s]) * 100, 0),
                 round(float(F['vol'].loc[t][s]) * 100, 0), '' if f_ is None else f_, round(float(F['adv'].loc[t][s]) / 1e7, 0),
                 (info[s].get('eps_up4', '') + (f" ({info[s]['eps_streak']})" if 'eps_streak' in info[s] else '')), pe_txt(info[s]),
                 info[s].get('fii', ''), info[s].get('dii', '')]
            rows.append(r); lines.append('  '.join(str(x) for x in [r[0], r[1], r[3], r[4], r[5], r[6], r[7], r[8], 'EPS4:' + str(r[9]), 'PE:' + str(r[10])]))
        if Q is not None and P.get('rank') == 'growth_first' and len(Q):   # GROWTH 10/20: show the growth that put a stock first
            hdr += ['TTM EPS growth %', 'TTM sales growth %']
            gv = lambda s_, k: (lambda v: '' if v is None or v != v else round(float(v) * 100, 0))(Q[k].get(s_) if s_ in Q.index else None)
            for r in rows: r += [gv(r[1], 'eps_g'), gv(r[1], 'sales_g')]
        elif Q is not None and len(Q):      # quality portfolio: show the fundamentals that went into the rank
            hdr += ['Momentum rank', 'ROCE % (ROE % if financial)', 'D/E', '3y profit CAGR %', '3y sales CAGR %']
            def qv(s_, k, mult=1, nd=1):
                try:
                    v = float(Q.at[s_, k]) * mult
                    return '' if v != v else round(v, nd)
                except Exception: return ''
            for r in rows:
                s_ = r[1]; fin = bool(Q.at[s_, 'fin']) if s_ in Q.index and Q.at[s_, 'fin'] == Q.at[s_, 'fin'] else False
                r += [mom_rank.get(s_, ''), qv(s_, 'roe' if fin else 'roce'), '' if fin else qv(s_, 'de', nd=2), qv(s_, 'np_cagr3', 100), qv(s_, 'sales_cagr3', 100)]
        lines += ['', 'Mechanical output of a backtested rule for paper trading — not investment advice.']
        text = '\n'.join(lines); print(text)
        # sheet version: symbol opens TradingView, extra column opens Screener; SELLs listed too
        def links(sym):
            from urllib.parse import quote
            tv = 'https://www.tradingview.com/chart/?symbol=NSE:' + quote(sym.replace('&', '_').replace('-', '_'))
            sc = 'https://www.screener.in/company/' + quote(sym, safe='') + '/'
            return f'=HYPERLINK("{tv}","{sym}")', f'=HYPERLINK("{sc}","Screener")'
        hdr = ['Rank', 'Symbol (TradingView)', 'Screener'] + hdr[2:]
        rows = [[r[0], *links(r[1]), *r[2:]] for r in rows]
        rows += [['', *links(s_), 'SELL', round(float(px[s_]), 2) if pd.notna(px.get(s_)) else ''] + [''] * (len(hdr) - 5) for s_ in sells]
        open(os.path.join(core.HERE, core.paper_file(P, 'latest_signal.txt')), 'w').write(text)
        # weekly paper books: one short message, and only when the list changes
        if P.get('rebalance') == 'weekly': text = '' if told or not (sells or buys) else f"{P.get('name').split(' - ')[0]} (paper), new weekly list {t.date()}. SELL: {', '.join(sells) or 'none'}. BUY: {', '.join(buys) or 'none'}. Done at the next trading day's close."
        # real-money books: a short order list, once per evening, and only when there is something to trade (the full table is in the Sheet and the app)
        key = None
        if P.get('final'):
            size = resize(st, px, holds, expo, max(len(target), int(P.get('min_slots') or 0)), float(P.get('rebalance_band') or 0))
            moved = bool(sells or buys or size or expo != st.get('exposure', expo))
            todo = [f"{w} {', '.join(x)}" for w, x in (('SELL', sells), ('BUY', buys), ('RESIZE', list(size))) if x] + ([f'{expo * 100:.0f}% in stocks'] if expo != st.get('exposure', expo) else [])
            st['list_note'] = {'date': str(t.date()), 'trades': ('only ' + label(P).split(' ', 2)[2] + ': ' if P.get('label') and todo else '') + '; '.join(todo)}      # alerts.py says it in the evening summary
            key = f"{t.date()}|{','.join(sells)}|{','.join(buys)}|{expo}"
            text = '' if not moved or st.get('told') == key else order_text(P, t, px, sells, buys, holds, size, expo, max(len(target), int(P.get('min_slots') or 0)), blocked, warn)
        try:
            if text and say(c, P, text) and key: st['told'] = key
        except Exception as e: core.log.error('telegram failed: %s', e)
        status = (FINAL_LINE if P.get('final') else PAPER_LINE)
        try: outputs.sheet(c, hdr, rows, [status] + lines[:5], tab=P.get('sheet_tab'))
        except Exception as e: core.log.error('sheet failed: %s', e)

# 7 Dec 2026 (PARESH: "tag the list as final"): the decided system = config portfolios with final: true
FINAL_LINE = '✅ FINAL SYSTEM · REAL MONEY: 50% MID 10 (two halves) + 50% GROWTH 10. Decided 7 Dec 2026.'
PAPER_LINE = '📄 PAPER ONLY · not part of the final system (comparison / info).'

if __name__ == '__main__':
    main()
