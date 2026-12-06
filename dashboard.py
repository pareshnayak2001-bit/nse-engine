#!/usr/bin/env python3
"""Phone dashboard: one self-contained web page (no outside scripts) built after the evening run from the files in state/.
  Market mood + MID 10 market rule (stocks / gold), breadth tiles and charts, MID 10 holdings with stop distance,
  recent alerts and promoter warnings, paper portfolios vs NIFTY 500, sector strength.
Output: state/dashboard.html (kept in the private repo) and, when the Google secrets are set, the page is written into
the hidden tab '🌐 DASHBOARD' of the main sheet (SHEET_ID), where the small Apps Script web app (dashboard/WebApp.gs) serves it
to PARESH's phone. The web app is deployed 'Only myself', so the page stays private.
DASHBOARD_OUT=path: write the page there as well (preview)."""
import os, json, html, datetime as dt
import pandas as pd, numpy as np
import core

MAIN = 'mid10'; TAB = '🌐 DASHBOARD'; CHUNK = 40_000
esc = lambda x: html.escape(str(x))
GREEN, RED, AMBER, GREY = '#2f9e44', '#e03131', '#f08c00', '#868e96'

def num(v):
    try:
        v = float(v); return None if np.isnan(v) else v
    except Exception: return None

def heat(v, lo, hi):
    """Red (lo) → amber → green (hi) background, as rgba so it works in light and dark mode."""
    v = num(v)
    if v is None: return 'transparent'
    x = min(1.0, max(0.0, (v - lo) / (hi - lo))) if hi != lo else 0.5
    if lo > hi: x = min(1.0, max(0.0, (lo - v) / (lo - hi)))
    r, g, b = (224, 49, 49) if x < 0.5 else (47, 158, 68)
    a = 0.12 + 0.5 * abs(x - 0.5) * 2
    if 0.4 <= x <= 0.6: r, g, b, a = 240, 140, 0, 0.22
    return f'rgba({r},{g},{b},{a:.2f})'

def pct(v, d=1, lo=-10, hi=10, sign=True):
    v = num(v)
    if v is None: return '<td>—</td>'
    return f'<td style="background:{heat(v, lo, hi)}">{v:+.{d}f}%</td>' if sign else f'<td style="background:{heat(v, lo, hi)}">{v:.{d}f}%</td>'

def tv(s): return f'<a href="https://www.tradingview.com/chart/?symbol=NSE:{esc(s)}">{esc(s)}</a>'

# ───────────────────────── tiny SVG charts ─────────────────────────
def line_chart(dates, series, lo=None, hi=None, bands=(), zero=False, h=170, fmt='{:.0f}'):
    """series: [(label, values, colour)]. bands: [(y, colour)] dashed guide lines."""
    W, L, R, T, B = 420, 38, 6, 8, 18
    vals = [v for _, ys, _ in series for v in ys if num(v) is not None]
    if not vals or len(dates) < 2: return ''
    lo = min(vals) if lo is None else lo; hi = max(vals) if hi is None else hi
    if hi == lo: hi = lo + 1
    n = len(dates)
    X = lambda i: L + (W - L - R) * i / (n - 1)
    Y = lambda v: T + (h - T - B) * (1 - (v - lo) / (hi - lo))
    g = [f'<svg viewBox="0 0 {W} {h}" class="chart" role="img">']
    for k in range(5):   # grid
        v = lo + (hi - lo) * k / 4; y = Y(v)
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/><text x="{L - 4}" y="{y + 3:.1f}" class="ax" text-anchor="end">{fmt.format(v)}</text>')
    for y0, col in bands:
        if lo <= y0 <= hi: g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(y0):.1f}" y2="{Y(y0):.1f}" stroke="{col}" stroke-dasharray="4 3" stroke-width="1.2"/>')
    if zero and lo < 0 < hi: g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" class="zero"/>')
    for i in sorted({0, n // 3, 2 * n // 3, n - 1}):
        d = pd.Timestamp(dates[i]); g.append(f'<text x="{X(i):.1f}" y="{h - 5}" class="ax" text-anchor="{"start" if i == 0 else "end" if i == n - 1 else "middle"}">{d:%d %b}</text>')
    for lab, ys, col in series:
        pts, seg = [], []
        for i, v in enumerate(ys):
            v = num(v)
            if v is None:
                if len(seg) > 1: pts.append(seg)
                seg = []; continue
            seg.append(f'{X(i):.1f},{Y(min(hi, max(lo, v))):.1f}')
        if len(seg) > 1: pts.append(seg)
        for s in pts: g.append(f'<polyline points="{" ".join(s)}" fill="none" stroke="{col}" stroke-width="1.8" stroke-linejoin="round"/>')
    g.append('</svg>')
    legend = ''.join(f'<span><i style="background:{col}"></i>{esc(lab)}</span>' for lab, _, col in series)
    return '<div class="legend">' + legend + '</div>' + ''.join(g)

def bar_chart(dates, ys, h=120, fmt='{:.0f}'):
    """Green bars above zero, red below (e.g. new highs − new lows)."""
    W, L, R, T, B = 420, 38, 6, 8, 18
    v = [num(x) or 0 for x in ys]
    if len(v) < 2: return ''
    m = max(1.0, max(abs(x) for x in v)); n = len(v); bw = (W - L - R) / n
    Y = lambda x: T + (h - T - B) * (1 - (x + m) / (2 * m))
    g = [f'<svg viewBox="0 0 {W} {h}" class="chart" role="img">',
         f'<line x1="{L}" x2="{W - R}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" class="zero"/>',
         f'<text x="{L - 4}" y="{Y(m) + 6:.1f}" class="ax" text-anchor="end">{fmt.format(m)}</text>',
         f'<text x="{L - 4}" y="{Y(-m):.1f}" class="ax" text-anchor="end">{fmt.format(-m)}</text>']
    for i, x in enumerate(v):
        y0, y1 = sorted((Y(0), Y(x)))
        g.append(f'<rect x="{L + i * bw + 0.5:.1f}" y="{y0:.1f}" width="{max(1, bw - 1):.1f}" height="{max(0.5, y1 - y0):.1f}" fill="{GREEN if x >= 0 else RED}"/>')
    for i in sorted({0, n // 2, n - 1}):
        g.append(f'<text x="{L + (i + .5) * bw:.1f}" y="{h - 5}" class="ax" text-anchor="{"start" if i == 0 else "end" if i == n - 1 else "middle"}">{pd.Timestamp(dates[i]):%d %b}</text>')
    return ''.join(g) + '</svg>'

def gauge(v, marks=((25, 'all gold'), (40, '50% gold'))):
    """Horizontal 0-100 bar for '% of top-500 stocks above their 200-day average' with the rule's lines."""
    v = num(v)
    if v is None: return ''
    col = RED if v < 25 else AMBER if v < 40 else GREEN
    m = ''.join(f'<div class="mark" style="left:{x}%"><span class="{"lft" if i == 0 else "rgt"}">{x}%: {esc(t)}</span></div>' for i, (x, t) in enumerate(marks))
    return f'<div class="gauge"><div class="fill" style="width:{v:.0f}%;background:{col}"></div>{m}<div class="val" style="left:{v:.0f}%">{v:.0f}%</div></div>'

# ───────────────────────── sections ─────────────────────────
def regime_text(br, P):
    gold = P.get('gold')
    if br is None: return 'n/a', GREY, ''
    if P.get('regime') == 'breadth200_twostep':
        if br < 25: return f'0% stocks · 100% {gold or "cash"}', RED, f'Under 25% of the top-500 stocks are above their 200-day average.'
        if br < 40: return f'50% stocks · 50% {gold or "cash"}', AMBER, f'Under 40% of the top-500 stocks are above their 200-day average.'
        return '100% stocks', GREEN, f'{br - 40:.0f} points above the 40% line (50% goes to {gold or "cash"} below 40%, all of it below 25%).'
    if br < 40: return '50% stocks · 50% cash', AMBER, 'Under 40% of the top-500 stocks are above their 200-day average.'
    return '100% stocks', GREEN, f'{br - 40:.0f} points above the 40% line (half cash below it).'

def mid10_section(c, P, st, px, day):
    ts = float(P.get('trailing_stop') or 0); out = []
    stop_lab = 'Exit (weekly SuperTrend)' if P.get('exit') else f'Stop ({int(ts * 100)}% off high)'
    logp = os.path.join(core.HERE, core.paper_file(P, 'paper_log.csv'))
    L = pd.read_csv(logp) if os.path.exists(logp) else pd.DataFrame(columns=['exec_date', 'symbol', 'action', 'exec_price'])
    buys = L[L['action'].astype(str).str.upper() == 'BUY'].groupby('symbol')['exec_price'].last().to_dict() if len(L) else {}
    gv = float(st.get('gold_units', 0) or 0) * float(st.get('gold_px') or 0)
    rows, val = [], st.get('cash', 0) + gv
    for s, u in st.get('units', {}).items():
        cl = num(px.get(s)) if px is not None else None
        pk = num(st.get('peak', {}).get(s)); lvl = num(st.get('exit_level', {}).get(s)) if P.get('exit') else (pk * (1 - ts) if (pk and ts) else None)
        if cl is None: cl = pk
        val += u * (cl or 0)
        rows.append(dict(s=s, cl=cl, pk=pk, lvl=lvl, dist=(cl / lvl - 1) * 100 if (cl and lvl) else None,
                         pl=(cl / buys[s] - 1) * 100 if (cl and buys.get(s)) else None, v=u * (cl or 0), since=st.get('bought', {}).get(s, '')))
    today = L[L['exec_date'].astype(str) == day] if len(L) else L
    if len(today):
        out.append('<div class="note"><b>Done at today\'s close:</b> ' + ', '.join(f'{esc(r.action)} {tv(r.symbol)} @ {r.exec_price}' for r in today.itertuples()) + '</div>')
    if rows:
        rows.sort(key=lambda r: r['dist'] if r['dist'] is not None else 99)
        inv = sum(r['v'] for r in rows)
        out.append(f'<div class="kpis"><div><small>Paper value</small><b>₹{val:,.0f}</b></div><div><small>In stocks</small><b>₹{inv:,.0f}</b></div>'
                   + (f'<div><small>Gold ({esc(P.get("gold"))})</small><b>₹{gv:,.0f}</b></div>' if gv else '') + f'<div><small>Cash</small><b>₹{st.get("cash", 0):,.0f}</b></div></div>')
        tr = []
        for r in rows:
            d = r['dist']; dc = heat(d, 2, 15) if d is not None else 'transparent'
            tr.append(f'<tr><td class="l">{tv(r["s"])}<br><small>since {esc(r["since"])}</small></td><td>{r["cl"]:,.1f}</td>' if r['cl'] else f'<tr><td class="l">{tv(r["s"])}</td><td>—</td>')
            tr[-1] += (f'<td>{r["lvl"]:,.1f}</td>' if r['lvl'] else '<td>—</td>') + (f'<td style="background:{dc}"><b>{d:.1f}%</b></td>' if d is not None else '<td>—</td>') + pct(r['pl'], 1, -15, 15) + '</tr>'
        out.append(f'<table><tr><th class="l">Stock</th><th>Close</th><th>{stop_lab}</th><th>Above exit</th><th>P/L</th></tr>{"".join(tr)}</table>')
        out.append('<p class="hint">' + ('Closest to the exit first. Exit = weekly SuperTrend line: a stock is sold when a week closes with SuperTrend turned down. Red = within 2–5% of it.'
                   + (f' Also sold at the close if it falls {int(float(P["results_gap_exit"]) * 100)}% or more in a day right after its results.' if P.get('results_gap_exit') else '')
                   if P.get('exit') else 'Closest to the stop first. Red = within 2–5% of the stop; it sells at the close if a day ends at or below the stop.') + '</p>')
    pend = st.get('pending')
    if pend:
        sells = sorted(set(st.get('units', {})) - set(pend['target']))
        last = pend.get('last', {})
        out.append(f'<div class="note"><b>Orders for the next trading day\'s close</b> (signal {esc(pend["signal_date"])}, {int(float(pend.get("exposure", 1)) * 100)}% in stocks)</div>')
        tr = ''.join(f'<tr><td>{pend["ranks"].get(s, "")}</td><td class="l">{tv(s)}</td><td>{num(last.get(s)) or 0:,.1f}</td><td>{"HOLD" if s in st.get("units", {}) else "BUY"}</td></tr>'
                     for s in pend['target'])
        out.append(f'<table><tr><th>Rank</th><th class="l">Stock</th><th>Signal price</th><th></th></tr>{tr}</table>')
        if sells: out.append('<p>SELL: ' + ', '.join(tv(s) for s in sells) + '</p>')
        if not st.get('units'): out.append('<p class="hint">Paper start: these 10 are bought at the next close; the stop table appears here after that.</p>')
    if st.get('stopped'): out.append('<p class="hint">Stopped out since the last rebalance: ' + ', '.join(tv(s) for s in st['stopped']) + ' (cash waits for the next rebalance).</p>')
    return out, (sorted(st.get('units', {})) or list((pend or {}).get('target', [])))

def alerts_section(day):
    out = []
    lp = core.paper_path('alerts_log.csv')
    L = pd.read_csv(lp, dtype=str) if os.path.exists(lp) else pd.DataFrame(columns=['date', 'text'])
    L = L[pd.to_datetime(L['date'], errors='coerce') >= pd.Timestamp(day) - pd.Timedelta(days=14)].iloc[::-1]
    if len(L):
        out.append('<ul class="alerts">' + ''.join(f'<li><small>{pd.Timestamp(r.date):%d %b}</small> {esc(r.text)}</li>' for r in L.head(25).itertuples()) + '</ul>')
    else: out.append('<p class="hint">No alerts in the last 14 days.</p>')
    cp = core.paper_path('stock_checks.csv')
    if os.path.exists(cp):
        K = pd.read_csv(cp, dtype={'next_results': str}).fillna({'next_results': ''})
        tr = []
        for _, r in K.iterrows():
            flags = []
            p0, p1 = num(r.get('promoter_%')), num(r.get('promoter_prev_%'))
            if p0 is not None and p1 is not None and p0 - p1 <= -0.5: flags.append(f'promoter holding {p1:.1f}→{p0:.1f}%')
            if (num(r.get('promoter_net_90d_%')) or 0) <= -0.01: flags.append(f'promoters sold {abs(num(r.get("promoter_net_90d_%"))):.2f}% (90d)')
            if (num(r.get('holder_net_90d_%')) or 0) <= -0.01: flags.append(f'5%+ holders sold {abs(num(r.get("holder_net_90d_%"))):.2f}% (90d)')
            if (num(r.get('pledge_filings_90d')) or 0) > 0: flags.append(f'{int(num(r["pledge_filings_90d"]))} pledge filing(s)')
            good = (num(r.get('promoter_net_90d_%')) or 0) >= 0.01
            nr = r['next_results']; nrc = ''
            if nr:
                dd = (pd.Timestamp(nr) - pd.Timestamp(day)).days
                nrc = f'<span class="pill" style="background:{"rgba(240,140,0,.35)" if 0 <= dd <= 7 else "rgba(134,142,150,.2)"}">{pd.Timestamp(nr):%d %b}</span>'
            flag = ('<span class="pill bad">⚠ ' + esc('; '.join(flags)) + '</span>') if flags else ('<span class="pill good">promoters buying</span>' if good else '<span class="pill ok">none</span>')
            tr.append(f'<tr><td class="l">{tv(r["symbol"])}</td><td>{nrc or "—"}</td><td class="l">{flag}</td></tr>')
        out.append(f'<table><tr><th class="l">Stock</th><th>Next results</th><th class="l">Promoter warning</th></tr>{"".join(tr)}</table>')
        out.append('<p class="hint">Information only: the tested rule never sells on news. A warning = promoter holding down ≥0.5 pts, promoters / 5%+ holders net sellers, or a pledge filing.</p>')
    return out

def performance_section(c):
    rows, chart = [], ''
    P = {p['id']: p for p in c.get('portfolios', [])}
    for pid in [MAIN] + [k for k in P if k != MAIN]:
        p = P[pid]; f = os.path.join(core.HERE, core.paper_file(p, 'paper_nav.csv'))
        if not os.path.exists(f): rows.append(f'<tr><td class="l">{esc(p.get("sheet_tab", pid))}</td><td colspan="4" class="hint">starts with its first fill</td></tr>'); continue
        N = pd.read_csv(f).dropna(subset=['paper_value_rs'])
        if N.empty: continue
        last = N.iloc[-1]; r, b = num(last['paper_return_%']), num(last['nifty500_return_%'])
        v = N['paper_value_rs'].astype(float); dd = float((v / v.cummax().clip(lower=1e6) - 1).min() * 100)
        rows.append(f'<tr><td class="l">{esc(p.get("sheet_tab", pid))}<br><small>since {esc(N["date"].iloc[0])}</small></td>' + pct(r, 1, -8, 8) + pct(b, 1, -8, 8)
                    + pct((r or 0) - (b or 0), 1, -4, 4) + pct(min(0.0, dd), 1, -15, 0) + '</tr>')
        if pid == MAIN or (not chart and len(N) >= 2):
            if len(N) >= 2:
                chart = (f'<h3>{esc(p.get("sheet_tab", pid))} vs NIFTY 500 (return since start, %)</h3>'
                         + line_chart(N['date'].tolist(), [(p.get('sheet_tab', pid), N['paper_return_%'].tolist(), '#1c7ed6'), ('NIFTY 500', N['nifty500_return_%'].tolist(), GREY)],
                                      zero=True, h=150, fmt='{:.1f}'))
    out = [f'<table><tr><th class="l">Paper portfolio</th><th>Return</th><th>NIFTY 500</th><th>Ahead by</th><th>Worst fall</th></tr>{"".join(rows)}</table>', chart,
           '<p class="hint">Paper trading after 0.3% costs per trade, before tax. A few weeks prove nothing; the real test is 12+ months.</p>']
    return out

def sector_section(held):
    hp, sp = core.paper_path('sector_history.csv'), core.paper_path('sector_strength.csv')
    if os.path.exists(hp):
        S = pd.read_csv(hp); S = S[S['date'] == S['date'].max()].sort_values('rank'); asof = S['date'].iloc[0]
    elif os.path.exists(sp):
        S = pd.read_csv(sp).sort_values('r3', ascending=False).reset_index(drop=True); S['rank'] = S.index + 1; asof = ''
    else: return []
    sec = {}
    try: sec = pd.read_csv(core.paper_path('sectors.csv')).set_index('symbol')['sector'].to_dict()
    except Exception: pass
    mine = {}
    for s in held: mine.setdefault(sec.get(s, ''), []).append(s)
    tr = []
    for _, r in S.iterrows():
        mv = (r['rank_week_ago'] - r['rank']) if 'rank_week_ago' in S and pd.notna(r.get('rank_week_ago')) else None
        mvc = '' if mv is None else ('▲' if mv > 0 else '▼' if mv < 0 else '=') + (f'{abs(int(mv))}' if mv else '')
        tr.append(f'<tr><td>{int(r["rank"])}</td><td class="l">{esc(r["sector"])}' + (f'<br><small class="mine">{esc(", ".join(mine.get(r["sector"], [])))}</small>' if mine.get(r['sector']) else '')
                  + '</td>' + (pct(r.get('r1w'), 1, -4, 4) if 'r1w' in S else '') + pct(r['r1'], 1, -8, 8) + pct(r['r3'], 1, -15, 15) + (f'<td>{mvc}</td>' if 'rank_week_ago' in S else '') + '</tr>')
    hdr = '<th>#</th><th class="l">Sector</th>' + ('<th>1 wk</th>' if 'r1w' in S else '') + '<th>1 mth</th><th>3 mth</th>' + ('<th>Move</th>' if 'rank_week_ago' in S else '')
    return [f'<p class="hint">Median stock return per sector, ranked by 3 months{(" · " + esc(asof)) if asof else ""}. Blue names = your MID 10 stocks.</p>',
            f'<table>{hdr and "<tr>" + hdr + "</tr>"}{"".join(tr)}</table>']

CSS = """
:root{--bg:#f4f6f8;--card:#fff;--fg:#1d2329;--mute:#6b7580;--line:#e3e7eb;--link:#1c64c8}
@media (prefers-color-scheme:dark){:root{--bg:#101418;--card:#1a2027;--fg:#e8ecef;--mute:#9aa5b1;--line:#2b333c;--link:#74b4ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif}
main{max-width:720px;margin:0 auto;padding:10px 12px 40px}a{color:var(--link);text-decoration:none}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin:10px 0}
h1{font-size:18px;margin:4px 0}h2{font-size:16px;margin:0 0 8px}h3{font-size:13px;margin:12px 0 4px;color:var(--mute);font-weight:600}
small,.hint{color:var(--mute);font-size:12px}.hint{margin:6px 0 0}
nav{display:flex;gap:6px;overflow-x:auto;padding:4px 0;position:sticky;top:0;background:var(--bg);z-index:2}
nav a{flex:none;padding:5px 10px;border:1px solid var(--line);border-radius:16px;background:var(--card);font-size:12px;color:var(--fg)}
.sig{font-size:20px;font-weight:700}.big{font-size:17px;font-weight:700;padding:8px 10px;border-radius:8px;color:#fff;display:inline-block;margin:6px 0}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}.tiles div{border-radius:8px;padding:6px;text-align:center}.tiles b{display:block;font-size:18px}
.kpis{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}.kpis div{flex:1 1 40%;border:1px solid var(--line);border-radius:8px;padding:6px 8px}.kpis b{display:block;font-size:15px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:5px 4px;border-bottom:1px solid var(--line);text-align:right;vertical-align:top}
th{font-size:11px;color:var(--mute);font-weight:600}.l{text-align:left}
.chart{width:100%;height:auto;display:block}.chart .grid{stroke:var(--line)}.chart .zero{stroke:var(--mute);stroke-width:1}.chart .ax{fill:var(--mute);font-size:10px}
.legend{display:flex;flex-wrap:wrap;gap:10px;font-size:11px;color:var(--mute)}.legend i{display:inline-block;width:10px;height:3px;margin-right:4px;vertical-align:middle}
.gauge{position:relative;height:22px;border-radius:6px;background:var(--line);margin:30px 0 26px}.gauge .fill{height:100%;border-radius:6px;opacity:.85}
.gauge .mark{position:absolute;top:-4px;bottom:-4px;border-left:2px dashed var(--fg)}.gauge .mark span{position:absolute;top:28px;white-space:nowrap;font-size:10px;color:var(--mute)}.gauge .mark .lft{right:4px}.gauge .mark .rgt{left:4px}
.gauge .val{position:absolute;top:-20px;transform:translateX(-50%);font-weight:700;font-size:12px}
.note{margin:6px 0;padding:6px 8px;border-radius:8px;background:rgba(28,126,214,.1)}
.warn{margin:6px 0 0;padding:6px 8px;border-radius:8px;background:rgba(240,140,0,.15)}
.pill{display:inline-block;padding:1px 7px;border-radius:10px;font-size:12px}.pill.bad{background:rgba(224,49,49,.25)}.pill.good{background:rgba(47,158,68,.25)}.pill.ok{background:rgba(134,142,150,.18)}
.alerts{padding-left:18px;margin:4px 0}.alerts li{margin:3px 0}.mine{color:var(--link)!important}
"""

def build(c):
    P = {p['id']: p for p in c.get('portfolios', [])}; p10 = P.get(MAIN, {})
    sigp = core.paper_path('market_signal.json'); S = json.load(open(sigp)) if os.path.exists(sigp) else {}
    n = S.get('numbers', {}); day = S.get('date', str(dt.date.today()))
    hp = core.paper_path(core.paper_file(p10, 'holdings.json')); st = json.load(open(hp)) if os.path.exists(hp) else {}
    px = None
    if st.get('units'):
        try: A, _ = core.build_panel(c); px = A.ffill(limit=5).iloc[-1]
        except Exception as e: core.log.warning('dashboard: prices not available (%s); using the highest closes', e)
    H = pd.read_csv(core.paper_path('market_monitor.csv')).tail(130) if os.path.exists(core.paper_path('market_monitor.csv')) else pd.DataFrame()
    br = num(n.get('above_200dma_%')); reg, rcol, rwhy = regime_text(br, p10)
    sig = S.get('signal', 'n/a')
    body = [f'<h1>📱 Stock dashboard</h1><small>After the {pd.Timestamp(day):%a %d %b %Y} close · updated {dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))):%d %b %H:%M} IST</small>',
            '<nav><a href="#mood">Mood</a><a href="#breadth">Breadth</a><a href="#mid10">MID 10</a><a href="#growth10">GROWTH 10</a><a href="#growth20">GROWTH 20</a><a href="#alerts">Alerts</a><a href="#perf">Performance</a><a href="#sectors">Sectors</a></nav>']
    # mood + rule
    m = [f'<div class="card" id="mood"><h2>Market mood</h2><div class="sig">{esc(sig)}</div><p style="margin:4px 0">{esc(S.get("action", ""))}<br><small>{esc(S.get("mf", ""))}</small></p>',
         '<h3>MID 10 market rule (top-500 stocks above their 200-day average)</h3>', gauge(br),
         f'<div class="big" style="background:{rcol}">{esc(reg)}</div><p class="hint">{esc(rwhy)}</p>']
    if S.get('warnings'): m.append('<div class="warn">⚠ ' + '<br>⚠ '.join(esc(w) for w in S['warnings']) + '</div>')
    if n.get('nifty50'):
        d200 = num(n.get('nifty_200dma'))
        m.append(f'<div class="kpis" style="margin-top:8px"><div><small>NIFTY 50</small><b>{n["nifty50"]:,.0f}</b></div>'
                 + (f'<div><small>vs 200-day avg</small><b style="color:{GREEN if n["nifty50"] >= d200 else RED}">{(n["nifty50"] / d200 - 1) * 100:+.1f}%</b></div>' if d200 else '')
                 + f'<div><small>From 52-week high</small><b>{num(n.get("nifty_from_high_%")) or 0:+.1f}%</b></div>'
                 + f'<div><small>New highs − lows (20d)</small><b>{num(n.get("nh_nl_20d")) or 0:+.0f}</b></div></div>')
    body.append(''.join(m) + '</div>')
    # breadth
    b = ['<div class="card" id="breadth"><h2>Market breadth</h2><h3>% of the 500 most-traded stocks above their average</h3><div class="tiles">']
    for k, lab in [('above_10dma_%', '10-day'), ('above_20dma_%', '20-day'), ('above_50dma_%', '50-day'), ('above_200dma_%', '200-day')]:
        b.append(f'<div style="background:{heat(n.get(k), 20, 80)}"><small>{lab}</small><b>{num(n.get(k)) or 0:.0f}%</b></div>')
    b.append('</div><h3>All NSE stocks (~1,900)</h3><div class="tiles">')
    for k, lab in [('all_above_10_%', '10-day'), ('all_above_20_%', '20-day'), ('all_above_50_%', '50-day'), ('all_above_200_%', '200-day')]:
        b.append(f'<div style="background:{heat(n.get(k), 20, 80)}"><small>{lab}</small><b>{num(n.get(k)) or 0:.0f}%</b></div>')
    b.append('</div>')
    if len(H) > 5:
        d = H['date'].tolist()
        b.append('<h3>All NSE stocks above their 10 / 20 / 50 / 200-day average (%)</h3>')
        b.append(line_chart(d, [('10-day', H.get('all_above_10_%', []).tolist(), '#f59f00'), ('20-day', H.get('all_above_20_%', []).tolist(), '#ae3ec9'),
                                ('50-day', H.get('all_above_50_%', []).tolist(), '#1c7ed6'), ('200-day', H.get('all_above_200_%', []).tolist(), '#2f9e44')],
                            lo=0, hi=100, bands=((20, RED), (80, GREEN))))
        b.append('<p class="hint">Under 20% = washout (often near a bottom), over 80% = stretched.</p>')
        b.append('<h3>Top-500 stocks above their 200-day average (%) · the MID 10 rule</h3>')
        b.append(line_chart(d, [('% above 200-day', H['above_200dma_%'].tolist(), '#2f9e44')], lo=0, hi=100, bands=((40, AMBER), (25, RED)), h=140))
        b.append('<p class="hint">Amber line 40% (below it: 50% gold), red line 25% (below it: all gold).</p>')
        b.append('<h3>NIFTY 50 vs its 200-day average</h3>')
        b.append(line_chart(d, [('NIFTY 50', H['nifty50'].tolist(), '#1c7ed6'), ('200-day average', H['nifty_200dma'].tolist(), GREY)], h=150, fmt='{:,.0f}'))
        b.append('<h3>New 52-week highs − new lows (each day)</h3>' + bar_chart(d, H['nh_nl'].tolist()))
    b.append('</div>'); body.append(''.join(b))
    # MID 10
    mid, held = (['<p>MID 10 is not set up.</p>'], [])
    try: mid, held = mid10_section(c, p10, st, px, day)
    except Exception as e: core.log.warning('dashboard MID 10 failed: %s', e)
    body.append(f'<div class="card" id="mid10"><h2>🚀 MID 10 holdings <small>· 60% of stock money</small></h2>{"".join(mid)}</div>')
    # 6 Dec 2026 (PARESH): real money also in GROWTH 10 and GROWTH 20 (20% each of the stock money)
    for gid, share in (('growth10', 20), ('growth20', 20)):
        if gid not in P: continue
        gp = core.paper_path(core.paper_file(P[gid], 'holdings.json')); gst = json.load(open(gp)) if os.path.exists(gp) else {}
        gpx = px
        if gst.get('units') and gpx is None:
            try: A, _ = core.build_panel(c); gpx = px = A.ffill(limit=5).iloc[-1]
            except Exception: pass
        try: gm, _ = mid10_section(c, P[gid], gst, gpx, day)
        except Exception as e: core.log.warning('dashboard %s failed: %s', gid, e); gm = ['<p class="hint">Not available today.</p>']
        if not gst: gm = ['<p class="hint">First buy list comes with the 7 Dec evening run.</p>']
        body.append(f'<div class="card" id="{gid}"><h2>🌱 {"GROWTH " + gid[6:]} holdings <small>· {share}% of stock money</small></h2>{"".join(gm)}</div>')
    for sec_id, title, fn in [('alerts', '🔔 Alerts and promoter warnings', lambda: alerts_section(day)), ('perf', '📈 Paper portfolios vs NIFTY 500', lambda: performance_section(c)),
                              ('sectors', '🗺 Sector strength', lambda: sector_section(held))]:
        try: part = fn()
        except Exception as e: core.log.warning('dashboard %s failed: %s', sec_id, e); part = ['<p class="hint">Not available today.</p>']
        body.append(f'<div class="card" id="{sec_id}"><h2>{title}</h2>{"".join(part)}</div>')
    body.append('<p class="hint" style="text-align:center">Built by the nse-engine after each evening run. Paper trading only; information, not advice.</p>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Stock dashboard</title><style>{CSS}</style></head><body><main>{"".join(body)}</main></body></html>')

def publish(c, page):
    """Write the page into the hidden tab of the main sheet, CHUNK characters per row in column A (a cell holds at most 50,000)."""
    path, sid = os.environ.get('GOOGLE_SA_JSON'), os.environ.get('SHEET_ID')
    if not path or not sid: core.log.info('dashboard: Google secrets not set; page kept in state/ only'); return False
    import gspread
    sh = gspread.service_account(filename=path).open_by_key(sid)
    parts = [page[i:i + CHUNK] for i in range(0, len(page), CHUNK)]
    try: ws = sh.worksheet(TAB)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(TAB, rows=len(parts) + 5, cols=2)
        try: ws.hide()
        except Exception as e: core.log.info('dashboard: could not hide the tab: %s', e)
    if ws.row_count < len(parts) + 2: ws.resize(rows=len(parts) + 5, cols=2)
    ws.batch_clear(['A:B'])
    ws.update([[p, ''] for p in parts] + [['', f'updated {dt.datetime.now():%Y-%m-%d %H:%M}']], 'A1', value_input_option='RAW')
    core.log.info('dashboard: %d KB written to the %s tab (%d cells)', len(page.encode()) // 1024, TAB, len(parts)); return True

def main():
    c = core.cfg(); core.setup_logging(c, 'dashboard')
    page = build(c)
    open(core.paper_path('dashboard.html'), 'w').write(page)
    if os.environ.get('DASHBOARD_OUT'): open(os.environ['DASHBOARD_OUT'], 'w').write(page)
    core.log.info('dashboard built (%d KB)', len(page.encode()) // 1024)
    if not os.environ.get('DASHBOARD_OUT'): publish(c, page)

if __name__ == '__main__':
    main()
