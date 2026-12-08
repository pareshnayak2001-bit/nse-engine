"""🐋 Big bulk / block deals of the day -> NEWS Telegram bot (+ a small table in the evening market email).

PARESH 9 Dec 2026, after @finallynitin's post: "That one candle in Adani Power is a bulk deal worth Rs 10,153 crore ~
today's Rs 10,230 crore FII sell figure". This finds that kind of news every evening from free, official NSE files:
  * nsearchives.nseindia.com/content/equities/bulk.csv and block.csv (today's deals; collector.py also keeps them in collect/deals/)
  * NSE's FII / DII cash figure (fii_dii.cash_log), to say how much of the FII number one deal explains
  * shares outstanding from state/fund_app.csv, for "% of the company"
What gets listed:
  * every stock where one side (buy or sell) adds up to >= min_cr (default Rs 100 Cr), with the buyers on the other side
  * any deal >= named_cr by a tracked investor / big foreign fund (config smart_money lists) or an Indian mutual fund
  * any deal in a stock of the real-money portfolio (MID 10 + MID 10 B + GROWTH 10)
High-frequency trading firms that buy and sell the same stock the same day are netted out (they are not real holders).
Info only: nothing here changes MID 10 / GROWTH 10.

  python deals_alert.py               send once per deal day (state kept in collect/deals_sent.txt), after the FII figure is out
  python deals_alert.py --preview     print the message, send nothing
  python deals_alert.py --force       send even if already sent"""
import os, io, re, json, glob, argparse, datetime as dt
import pandas as pd
import core, outputs

SENT = os.path.join(core.HERE, 'collect', 'deals_sent.txt')
OUT = os.path.join(core.HERE, 'collect', 'big_deals.json')
MF_RX = re.compile(r'MUTUAL\s*FUND|\bMF\b|\bA/C\b.*FUND|\bUTI\b', re.I)
INS_RX = re.compile(r'LIFE INSURANCE|INSURANCE CO|\bLIC\b|PROVIDENT|PENSION FUND', re.I)
# names that look like foreign funds / companies (FPIs file under their fund name)
FOREIGN_RX = re.compile(r'\b(LLC|L\.?P\.?|PLC|PTE|S\.?A\.?|SICAV|ICAV|N\.?V\.?|B\.?V\.?|GMBH|AG|INC|CORP(ORATION)?|MAURITIUS|CAYMAN|SINGAPORE|'
                        r'TRUST|ETF|MASTER FUND|OPPORTUNITIES FUND|EMERGING MARKETS?|INTERNATIONAL|GLOBAL|ASIA|PACIFIC|PARTNERS)\b', re.I)
INDIAN_RX = re.compile(r'PRIVATE TRUST|FAMILY TRUST|PRIVATE LIMITED|PVT\.? LTD|\bHUF\b|INDIA LIMITED|SECURITIES LIMITED|FINVEST|STOCK BROKING', re.I)
# proprietary / high-frequency traders: in and out the same day, not a real holder
HFT_RX = re.compile(r'GRAVITON|QE SECURITIES|ALPHAGREP|JUNOMONETA|MATHISYS|HRTI|NK SECURITIES|SILVERLEAF|IRAGE|TOWER RESEARCH|JUMP TRADING|'
                    r'QICAP|ELIXIR WEALTH|PACE STOCK|DOVETAIL|MICROCURVES|SIXTEENTH STREET|ESTEE ADVISORS|XTX|OPTIVER|CITADEL SECURITIES|'
                    r'BEEJAY|SHARE INDIA|PLUTUS|NUVAMA WEALTH|F3 ADVISORS|MANSI SHARE|HEADSTART|AARAV|BHAIJEE|SAMYAG', re.I)


def _day(s):
    try: return dt.datetime.strptime(str(s).strip().title()[:11], '%d-%b-%Y').date()
    except Exception: return None


def load_deals(day=None):
    """All bulk + block deals for `day` (default: the latest day NSE has), as a DataFrame."""
    frames = []
    for kind in ('bulk', 'block'):
        try: raw = core.http_get(f'https://nsearchives.nseindia.com/content/equities/{kind}.csv', tries=2)
        except Exception: raw = None
        if raw:
            d = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False); d.columns = [c.strip() for c in d.columns]; d['kind'] = kind
            frames.append(d)
    for f in sorted(glob.glob(os.path.join(core.HERE, 'collect', 'deals', '*.csv')))[-2:]:   # collector's copy (keeps older days)
        d = pd.read_csv(f, dtype=str, keep_default_na=False); d.columns = [c.strip() for c in d.columns]; frames.append(d)
    if not frames: return pd.DataFrame(), None
    D = pd.concat(frames, ignore_index=True)
    D['day'] = D['Date'].map(_day)
    D = D.dropna(subset=['day'])
    if D.empty: return D, None
    day = day or D['day'].max()
    D = D[D['day'] == day].copy()
    D['qty'] = pd.to_numeric(D['Quantity Traded'].str.replace(',', ''), errors='coerce')
    D['price'] = pd.to_numeric(D['Trade Price / Wght. Avg. Price'].str.replace(',', ''), errors='coerce')
    D['side'] = D['Buy/Sell'].str.strip().str.upper()
    D['client'] = D['Client Name'].str.strip().str.replace(r'\s+', ' ', regex=True)
    D['symbol'] = D['Symbol'].str.strip()
    D = D.dropna(subset=['qty', 'price'])
    D = D.drop_duplicates(['symbol', 'client', 'side', 'qty', 'price', 'kind'])
    D['cr'] = D['qty'] * D['price'] / 1e7
    return D, day


def label(client, INV, FOREIGN):
    """(short name, tag) for a client: tracked investor / foreign fund / Indian MF / insurer / trader / other."""
    for k, rx in INV.items():
        if rx.search(client): return k, ('🌍' if k in FOREIGN else '⭐')
    if HFT_RX.search(client): return client.title(), '⚡'
    if MF_RX.search(client): return client.title(), '🏦'
    if INS_RX.search(client): return client.title(), '🏦'
    if FOREIGN_RX.search(client) and not INDIAN_RX.search(client): return client.title(), '🌍'
    return client.title(), ''


def my_stocks(c):
    """{symbol: 'MID 10' / 'GROWTH 10'} for the real-money portfolios (holdings, else the pending buy list)."""
    out = {}
    for pf in c.get('portfolios', []):
        if not pf.get('final'): continue
        hp = core.paper_path(core.paper_file(pf, 'holdings.json'))
        if not os.path.exists(hp): continue
        st = json.load(open(hp))
        syms = list(st.get('units', {})) or list((st.get('pending') or {}).get('target', []))
        tag = 'GROWTH 10' if 'growth' in pf['id'] else 'MID 10'
        for s in syms: out.setdefault(s, tag)
    return out


def shares_cr():
    f = core.paper_path('fund_app.csv')
    if not os.path.exists(f): return {}
    F = pd.read_csv(f, usecols=lambda x: x in ('symbol', 'shares_cr', 'mcap', 'price'))
    out = {}
    for r in F.itertuples():
        v = getattr(r, 'shares_cr', None)
        if (v is None or pd.isna(v)) and getattr(r, 'price', 0): v = r.mcap / r.price
        if v and not pd.isna(v) and v > 0: out[r.symbol] = float(v)
    return out


def fii_today(day):
    """(fii_net, dii_net) in Rs Cr for `day`, or (None, None) if NSE has not published it yet."""
    try:
        import fii_dii
        for r in fii_dii.cash_log()[::-1]:
            if r['date'] == day.isoformat(): return float(r['fii_net']), float(r['dii_net'])
    except Exception as e: core.log.info('deals: FII figure not read (%s)', e)
    return None, None


def build(c, day=None):
    """The day's notable deals as a dict (also written to collect/big_deals.json for the app / email)."""
    cfg = c.get('deals_alert') or {}
    min_cr, named_cr, mine_cr = cfg.get('min_cr', 100), cfg.get('named_cr', 5), cfg.get('mine_cr', 1)
    D, day = load_deals(day)
    if D.empty: return None
    try:
        import smart_money; INV = smart_money.investors(c); FOREIGN = smart_money.FOREIGN
    except Exception: INV, FOREIGN = {}, set()
    D['who'], D['tag'] = zip(*D['client'].map(lambda x: label(x, INV, FOREIGN)))
    # net out same-day in-and-out trading by the same client
    g = D.groupby(['symbol', 'who', 'tag', 'side']).agg(qty=('qty', 'sum'), cr=('cr', 'sum'), n=('client', 'nunique'), kind=('kind', 'first'),
                                                         name=('Security Name', 'first')).reset_index()
    rows = []
    for (s, w, t), x in g.groupby(['symbol', 'who', 'tag']):
        b = x[x.side == 'BUY']; se = x[x.side == 'SELL']
        bq, sq = b['qty'].sum(), se['qty'].sum(); bc, sc = b['cr'].sum(), se['cr'].sum()
        if bq and sq:   # both sides: keep only the net, mark as trader
            if min(bq, sq) / max(bq, sq) > 0.8: continue
            side = 'BUY' if bq > sq else 'SELL'; q = abs(bq - sq); cr = abs(bc - sc); t = t or '⚡'
        else:
            side = 'BUY' if bq else 'SELL'; q = bq or sq; cr = bc or sc
        rows.append({'symbol': s, 'who': w, 'tag': t, 'side': side, 'qty': q, 'cr': cr, 'n': int(x['n'].max()),
                     'kind': x['kind'].iloc[0], 'name': x['name'].iloc[0]})
    if not rows: return {'day': day.isoformat(), 'stocks': [], 'mine': []}
    R = pd.DataFrame(rows); R['price'] = R['cr'] * 1e7 / R['qty']
    SH, MY = shares_cr(), my_stocks(c)
    R['pct'] = R.apply(lambda r: 100 * r['qty'] / (SH[r['symbol']] * 1e7) if r['symbol'] in SH else None, axis=1)
    fii, dii = fii_today(day)

    def party(r):
        return {'who': r['who'], 'tag': r['tag'], 'cr': round(r['cr'], 1), 'qty': int(r['qty']), 'price': round(r['price'], 2),
                'pct': None if pd.isna(r['pct']) else round(r['pct'], 2), 'funds': r['n']}
    stocks = []
    for s, x in R.groupby('symbol'):
        sell, buy = x[x.side == 'SELL'].sort_values('cr', ascending=False), x[x.side == 'BUY'].sort_values('cr', ascending=False)
        big = max(sell['cr'].sum(), buy['cr'].sum()) >= min_cr
        named = (x['tag'].isin(['⭐', '🌍', '🏦']) & (x['cr'] >= named_cr)).any()
        mine = s in MY and x['cr'].max() >= mine_cr
        if not (big or named or mine): continue
        stocks.append({'symbol': s, 'name': x['name'].iloc[0], 'kind': x['kind'].iloc[0], 'mine': MY.get(s, ''),
                       'sell_cr': round(sell['cr'].sum(), 1), 'buy_cr': round(buy['cr'].sum(), 1), 'big': bool(big),
                       'sell': [party(r) for _, r in sell.head(4).iterrows()], 'buy': [party(r) for _, r in buy.head(4).iterrows()]})
    stocks.sort(key=lambda z: -max(z['sell_cr'], z['buy_cr']))
    fs = R[(R.tag == '🌍') & (R.side == 'SELL')]['cr'].sum(); fb = R[(R.tag == '🌍') & (R.side == 'BUY')]['cr'].sum()
    res = {'day': day.isoformat(), 'fii_net': fii, 'dii_net': dii, 'foreign_deal_net': round(fb - fs, 1), 'stocks': stocks,
           'built': dt.datetime.now().isoformat(timespec='minutes')}
    try:
        os.makedirs(os.path.dirname(OUT), exist_ok=True); json.dump(res, open(OUT, 'w'), indent=1)
    except Exception: pass
    return res


def _cr(v): return f'₹{abs(v):,.0f} Cr' if abs(v) >= 10 else f'₹{abs(v):,.1f} Cr'
def _who(p): return f"{p['tag']} {p['who']}".strip() + (f" ({p['funds']} funds)" if p['funds'] > 1 else '')


def message(res, max_stocks=8):
    if not res or not res['stocks']: return None
    day = dt.date.fromisoformat(res['day'])
    L = [f"🐋 Big deals · {day:%a %d %b}"]
    fii, dii, fn = res.get('fii_net'), res.get('dii_net'), res.get('foreign_deal_net') or 0
    if fii is not None:
        L.append(f"FII cash {'+' if fii >= 0 else '−'}{_cr(fii)} · DII {'+' if dii >= 0 else '−'}{_cr(dii)}")
        if abs(fn) >= 100:
            share = fn / fii * 100 if fii and (fn * fii) > 0 else None
            rest = fii - fn
            L.append(f"Foreign-fund bulk/block deals: net {'+' if fn >= 0 else '−'}{_cr(fn)}"
                     + (f" ≈ {share:.0f}% of the FII figure. Without them FIIs were {'+' if rest >= 0 else '−'}{_cr(rest)}." if share else '.'))
    else:
        L.append('(NSE FII/DII figure not out yet)')
    big = [s for s in res['stocks'] if s['big'] or s['sell'] and s['sell'][0]['tag'] in '⭐🌍🏦' or s['buy'] and s['buy'][0]['tag'] in '⭐🌍🏦']
    for s in big[:max_stocks]:
        L.append('')
        L.append(f"{'✅ ' if s['mine'] else ''}{s['symbol']} · {s['name'][:28]} · {s['kind']}" + (f" · in {s['mine']}" if s['mine'] else ''))
        for side, emo in (('sell', '🔴 SELL'), ('buy', '🟢 BUY')):
            for i, p in enumerate(s[side][:3]):
                pct = f" · {p['pct']:.2f}% of co." if p['pct'] else ''
                L.append(f"  {emo if i == 0 else '      '} {_cr(p['cr'])} @ ₹{p['price']:,.2f}{pct} · {_who(p)[:60]}")
            if not s[side] and s['kind'] == 'bulk' and max(s['sell_cr'], s['buy_cr']) >= 100:
                L.append(f"  {emo}: no single {side}er above 0.5% (spread across the market)")
    mine = [s for s in res['stocks'] if s['mine'] and s not in big[:max_stocks]]
    if mine:
        L += ['', '✅ Your stocks (MID 10 / GROWTH 10):']
        for s in mine:
            p = (s['sell'] + s['buy'])[0]
            L.append(f"  {s['symbol']}: {'🔴 sell' if p in s['sell'] else '🟢 buy'} {_cr(p['cr'])} · {_who(p)[:50]}")
    more = len(res['stocks']) - len(big[:max_stocks]) - len(mine)
    L += ['', ('+ %d smaller fund deals in the 🧠 SMART MONEY tab. ' % more if more > 0 else '') +
          'Source: NSE bulk/block deals. ⚡ = trading firm, 🌍 = foreign fund, 🏦 = Indian MF/insurer, ⭐ = tracked investor. Info only.']
    return '\n'.join(L)


def email_section(E, c, day):
    """Small table for the evening market email (daily_email.py); empty if no deals for `day` yet."""
    try: res = build(c, dt.date.fromisoformat(day))
    except Exception as e: core.log.info('deals email section skipped: %s', e); return []
    if not res or not res['stocks'] or res['day'] != day: return []
    rows = []
    for s in res['stocks'][:10]:
        for side, col in (('sell', '#f8b4b4'), ('buy', '#b6e3b6')):
            if s[side]:
                p = s[side][0]
                rows.append([E.esc(s['symbol']) + (' ✅' if s['mine'] else ''), E.badge(side.upper(), col), E.esc(f"{p['cr']:,.0f}"),
                             E.esc(f"{p['pct']:.2f}%" if p['pct'] else ''), E.esc(_who(p)[:45])])
    fii = res.get('fii_net')
    note = (f"FII cash net ₹{fii:,.0f} Cr; foreign-fund deals net ₹{res['foreign_deal_net']:,.0f} Cr." if fii is not None else '')
    return ['<h3 style="margin:16px 0 4px">🐋 Big bulk / block deals today</h3>', f'<p style="margin:0 0 4px;font-size:12px">{E.esc(note)}</p>',
            E.table(['Stock', 'Side', '₹ Cr', '% of co.', 'Who (biggest)'], rows)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--preview', action='store_true'); ap.add_argument('--force', action='store_true')
    ap.add_argument('--day'); a = ap.parse_args()
    c = core.cfg()
    res = build(c, dt.date.fromisoformat(a.day) if a.day else None)
    msg = message(res)
    if a.preview: print(msg or 'no notable deals'); return
    if not res: core.log.info('deals: no deals file'); return
    sent = open(SENT).read().split() if os.path.exists(SENT) else []
    if res['day'] in sent and not a.force: core.log.info('deals: %s already sent', res['day']); return
    late = dt.datetime.now().hour >= 21   # don't wait for the FII figure past 9 PM IST
    if res.get('fii_net') is None and not late and not a.force: core.log.info('deals: waiting for the FII figure'); return
    if msg: outputs.telegram(c, msg, bot='news', fallback=False)
    open(SENT, 'w').write(' '.join((sent + [res['day']])[-30:]))
    core.log.info('deals: %s sent (%d stocks)', res['day'], len(res['stocks']) if res else 0)


if __name__ == '__main__':
    main()
