#!/usr/bin/env python3
"""Daily email after the evening run: market signal (🚨 MARKET MONITOR) + chart, the 🚀 MID 10 portfolio with stop levels,
today's stop hits / rebalance orders, and a scoreboard of all paper portfolios.
Needs GitHub secrets GMAIL_USER and GMAIL_APP_PASSWORD (a Google app password); optional EMAIL_TO (default: GMAIL_USER)."""
import os, json, html, smtplib, ssl, datetime as dt
from email.message import EmailMessage
import pandas as pd
import core

MAIN = 'mid10'

def esc(x): return html.escape(str(x))

def table(hdr, rows):
    th = ''.join(f'<th style="text-align:left;padding:4px 8px;border-bottom:1px solid #ccc;font-size:12px">{esc(h)}</th>' for h in hdr)
    tr = ''.join('<tr>' + ''.join(f'<td style="padding:4px 8px;border-bottom:1px solid #eee;font-size:13px">{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<table style="border-collapse:collapse">{th and "<tr>" + th + "</tr>"}{tr}</table>'

def main():
    c = core.cfg(); core.setup_logging(c, 'daily_email')
    user, pw = os.environ.get('GMAIL_USER'), os.environ.get('GMAIL_APP_PASSWORD')
    if not user or not pw: core.log.info('daily email off (GMAIL_USER / GMAIL_APP_PASSWORD not set)'); return
    to = os.environ.get('EMAIL_TO') or user
    sigp = core.paper_path('market_signal.json'); S = json.load(open(sigp)) if os.path.exists(sigp) else {}
    n = S.get('numbers', {}); day = S.get('date', str(dt.date.today()))
    sent = core.paper_path('email_sent.txt')
    if os.path.exists(sent) and open(sent).read().strip() == day and os.environ.get('FORCE_EMAIL') != 'true':
        core.log.info('daily email for %s already sent (back-up run)', day); return
    P = {p['id']: p for p in c.get('portfolios', [])}; p10 = P.get(MAIN, {})
    A, _ = core.build_panel(c); px = A.ffill(limit=5).iloc[-1]
    st = json.load(open(core.paper_path(core.paper_file(p10, 'holdings.json')))) if p10 and os.path.exists(core.paper_path(core.paper_file(p10, 'holdings.json'))) else {}
    ts = float(p10.get('trailing_stop') or 0)
    tv = lambda s: f'<a href="https://www.tradingview.com/chart/?symbol=NSE:{esc(s)}">{esc(s)}</a>'
    parts = [f'<h2 style="margin:0 0 4px">🚨 Market: {esc(S.get("signal", "n/a"))}</h2>',
             f'<p style="margin:2px 0">{esc(S.get("action", ""))}<br>{esc(S.get("mf", ""))}</p>']
    if S.get('warnings'): parts.append('<p style="margin:4px 0;color:#8a5a00">Warnings: ' + esc('; '.join(S['warnings'])) + '</p>')
    if n:
        parts.append(table(['% stocks above 200-DMA', 'above 50-DMA', '4% ratio (10d)', 'New highs − lows (20d)', 'NIFTY 50', 'vs 200-DMA', 'From 52w high'],
                           [[n.get('above_200dma_%'), n.get('above_50dma_%'), n.get('ratio_10d'), n.get('nh_nl_20d'), f"{n.get('nifty50', 0):,.0f}",
                             f"{(n['nifty50'] / n['nifty_200dma'] - 1) * 100:+.1f}%" if n.get('nifty_200dma') else '', f"{n.get('nifty_from_high_%')}%"]]))
    has_chart = os.path.exists(core.paper_path('market_chart.png'))
    if has_chart: parts.append('<p><img src="cid:chart" style="max-width:100%"></p>')
    # MID 10
    parts.append(f'<h2 style="margin:16px 0 4px">🚀 {esc(p10.get("name", "MID 10"))}</h2>')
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
        lvl = pk * (1 - ts) if (pk and ts) else None
        rows.append([tv(s), st.get('bought', {}).get(s, ''), f'{cl:,.2f}', f'{pk:,.2f}' if pk else '', f'{lvl:,.2f}' if lvl else '',
                     f'{(cl / lvl - 1) * 100:+.1f}%' if lvl else '', f'₹{u * cl:,.0f}'])
    rows.sort(key=lambda r: float(r[5].rstrip('%')) if r[5] else 99)
    if rows:
        val = st.get('cash', 0) + sum(u * float(px.get(s)) for s, u in st['units'].items() if pd.notna(px.get(s)))
        parts.append(f"<p>Paper value ₹{val:,.0f} (cash ₹{st.get('cash', 0):,.0f}). Closest to the stop first.</p>")
        parts.append(table(['Stock', 'Bought', 'Close', 'Highest close', f'Stop ({int(ts * 100)}% below high)', 'Above stop', 'Value'], rows))
    elif not st.get('pending'): parts.append('<p>No holdings yet.</p>')
    # scoreboard
    sb = []
    for pid, p in P.items():
        f = os.path.join(core.HERE, core.paper_file(p, 'paper_nav.csv'))
        if not os.path.exists(f): continue
        r = pd.read_csv(f).iloc[-1]
        sb.append([esc(p.get('sheet_tab', pid)), esc(r['date']), f"{r['paper_return_%']:+.1f}%", f"{r['nifty500_return_%']:+.1f}%", int(r['holdings'])])
    if sb: parts += ['<h3 style="margin:16px 0 4px">Paper portfolios since start</h3>', table(['Portfolio', 'As of', 'Return', 'NIFTY 500 same period', 'Stocks'], sb)]
    sid = os.environ.get('SHEET_ID')
    if sid: parts.append(f'<p><a href="https://docs.google.com/spreadsheets/d/{esc(sid)}">Open the Google Sheet</a> (tabs 🚨 MARKET MONITOR, 🚀 MID 10, 🚀 MID 10 STOPS).</p>')
    parts.append('<p style="color:#777;font-size:11px">Mechanical output of backtested rules from the nse-engine on GitHub. Paper trading; not investment advice.</p>')
    msg = EmailMessage(); msg['Subject'] = f"NSE engine {day}: {S.get('signal', '')} | MID 10"; msg['From'] = user; msg['To'] = to
    msg.set_content('Open this email in HTML view.')
    msg.add_alternative('<div style="font-family:Arial,sans-serif;max-width:760px">' + ''.join(parts) + '</div>', subtype='html')
    if has_chart:
        msg.get_payload()[1].add_related(open(core.paper_path('market_chart.png'), 'rb').read(), 'image', 'png', cid='<chart>')
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context()) as s:
        s.login(user, pw); s.send_message(msg)
    open(sent, 'w').write(day); core.log.info('daily email sent to %s', to)

if __name__ == '__main__':
    main()
