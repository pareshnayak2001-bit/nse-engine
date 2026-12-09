#!/usr/bin/env python3
"""🏷 BADGES — small warning marks for every stock row in the live app (state/badges.csv). Info only; nothing trades on them.
Added 9 Dec 2026 (ChartsMaze-style marks, our own names). All free NSE public data:
  asm      Long/short-term Additional Surveillance (ASM) stage           nseindia.com/api/reportASM
  band     price band (circuit limit) cut or raised in the last 7 days    nsearchives eq_band_changes_DDMMYYYY.csv
  results  results board meeting in the next 14 days                     board-meeting list + event calendar
  sast     promoter buy / sale disclosure (SAST Reg 29) in the last 30 days, family transfers left out
  insider  insider-trading disclosure filed (Reg 7(2)) in the last 14 days (NSE gives no free buy/sell detail)
  deal     bulk / block deal in the last 10 trading days (buy or sell, Rs Cr)
"""
import os, io, re, glob, datetime as dt
import pandas as pd
import core, alerts, deals_alert

OUT = core.paper_path('badges.csv')


def asm(nse):
    out = {}
    j = nse.get('reportASM') or {}
    for k, lab in (('longterm', 'LT-ASM'), ('shortterm', 'ST-ASM')):
        for r in ((j.get(k) or {}).get('data') or []):
            s = (r.get('symbol') or '').strip()
            if s: out[s] = (lab + ' ' + str(r.get('asmSurvIndicator') or r.get('stage') or '').replace('Stage', '').strip()).strip()
    return out


def bands(today):
    out = {}
    for k in range(0, 10):
        d = today - dt.timedelta(days=k)
        if d.weekday() >= 5: continue
        try: raw = core.http_get(f'https://nsearchives.nseindia.com/content/equities/eq_band_changes_{d:%d%m%Y}.csv', tries=1)
        except Exception: raw = None
        if not raw: continue
        try: x = pd.read_csv(io.BytesIO(raw), dtype=str); x.columns = [c.strip().lower() for c in x.columns]
        except Exception: continue
        sc = next((c for c in x.columns if 'symbol' in c), None); fc = next((c for c in x.columns if c.startswith('from')), None); tc = next((c for c in x.columns if c.startswith('to')), None)
        if not (sc and fc and tc): continue
        for s, f, t in zip(x[sc].str.strip(), pd.to_numeric(x[fc], errors='coerce'), pd.to_numeric(x[tc], errors='coerce')):
            if s and s not in out and pd.notna(f) and pd.notna(t) and f != t: out[s] = f"band {'cut' if t < f else 'raised'} {f:g}→{t:g}% ({d:%d %b})"
    return out


def results(nse, today):
    out = {}
    for j in [nse.get('corporate-board-meetings', index='equities'), nse.get('event-calendar')]:
        for r in (j or []):
            s = (r.get('bm_symbol') or r.get('symbol') or '').strip(); d = alerts.pdate(r.get('bm_date') or r.get('date'))
            txt = f"{r.get('bm_purpose') or r.get('purpose') or ''} {r.get('bm_desc') or ''}"
            if s and d and today <= d <= today + dt.timedelta(days=14) and re.search(r'result|financial statement|quarter ended|half year', txt, re.I):
                if s not in out or d < out[s]: out[s] = d
    return {s: f'results {d:%d %b}' for s, d in out.items()}


def sast(nse, today):
    class _All:
        def __contains__(self, x): return True
    X = alerts.sast(nse, _All(), today, days=30)
    out = {}
    if len(X):
        for s, g in X[X['promoter']].groupby('symbol'):
            sold = g[g['sale']]; bought = g[~g['sale']]
            out[s] = 'promoter ' + ' + '.join(x for x, f in [('sold', len(sold)), ('bought', len(bought))] if f) + f" ({g['date'].max():%d %b})"
    return out


def insider(today):
    out = {}
    for f in sorted(glob.glob(os.path.join(core.HERE, 'collect', 'announcements', '*.csv')))[-2:]:
        a = pd.read_csv(f, dtype=str).fillna('')
        a = a[a['subject'].str.contains(r'Regulation 7\s*\(2\)|Reg\.? ?7\(2\)|Insider Trading', case=False)]
        for s, pb in zip(a['symbol'], a['pub']):
            d = pd.to_datetime(pb, errors='coerce')
            if s and pd.notna(d) and d.date() >= today - dt.timedelta(days=14): out[s] = f'insider filing {d:%d %b}'
    return out


def deals():
    out = {}
    try:
        frames = []
        for f in sorted(glob.glob(os.path.join(core.HERE, 'collect', 'deals', '*.csv')))[-2:]:
            frames.append(pd.read_csv(f, dtype=str, keep_default_na=False))
        if frames:
            A = pd.concat(frames, ignore_index=True); A.columns = [c.strip() for c in A.columns]
            A['day'] = A['Date'].map(deals_alert._day); A = A.dropna(subset=['day'])
            days = sorted(A['day'].unique())[-10:]; A = A[A['day'].isin(days)]
            A['cr'] = pd.to_numeric(A['Quantity Traded'].str.replace(',', ''), errors='coerce') * pd.to_numeric(A['Trade Price / Wght. Avg. Price'].str.replace(',', ''), errors='coerce') / 1e7
            A['side'] = A['Buy/Sell'].str.strip().str.upper(); A['symbol'] = A['Symbol'].str.strip()
            for s, g in A.groupby('symbol'):
                b, sl = g.loc[g['side'].str.startswith('B'), 'cr'].sum(), g.loc[g['side'].str.startswith('S'), 'cr'].sum()
                if b + sl >= 1: out[s] = f"deals ₹{b:,.0f} Cr bought / ₹{sl:,.0f} Cr sold ({max(g['day']):%d %b})"
    except Exception as e: core.log.warning('badges deals: %s', e)
    return out


def main():
    c = core.cfg(); core.setup_logging(c, 'badges')
    today = dt.date.today(); nse = alerts.NSE()
    parts = {}
    for k, f in [('asm', lambda: asm(nse)), ('band', lambda: bands(today)), ('results', lambda: results(nse, today)),
                 ('sast', lambda: sast(nse, today)), ('insider', lambda: insider(today)), ('deal', deals)]:
        try: parts[k] = f()
        except Exception as e: core.log.warning('badges %s: %s', k, e); parts[k] = {}
    syms = sorted(set().union(*[set(v) for v in parts.values()]))
    B = pd.DataFrame([{'symbol': s, **{k: parts[k].get(s, '') for k in parts}} for s in syms], columns=['symbol'] + list(parts))
    B['date'] = str(today)
    B.to_csv(OUT, index=False)
    core.log.info('badges: %s', {k: len(v) for k, v in parts.items()})


if __name__ == '__main__':
    main()
