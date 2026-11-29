#!/usr/bin/env python3
"""⭐ QUALITY LIST — info-only watch tab of 'good companies' (rules in quality_rules.py; top-500 most traded, >= Rs 3 Cr/day).
Never trades. Backtest 2015-2026 (backtest/quality_bt.py): momentum on this list made 17.9%/yr (STRICT top 10) vs MID 10 22.9%,
with a smaller worst fall (-27% vs -32%), so the live portfolio stays MID 10.
Daily: price / trend / momentum columns. Saturday (or REFRESH_QUALITY=1): refresh up to 120 stale Screener pages and re-judge,
saved to state/quality_list.csv (committed)."""
import os, datetime as dt, numpy as np, pandas as pd
import core, outputs, quality_rules as qr

TAB = '⭐ QUALITY LIST'
STATE = os.path.join(core.HERE, 'state', 'quality_list.csv')
NAMED = ['LT', 'ITC', 'AJAXENGG']

def links(sym):
    from urllib.parse import quote
    tv = 'https://www.tradingview.com/chart/?symbol=NSE:' + quote(sym.replace('&', '_').replace('-', '_'))
    return f'=HYPERLINK("{tv}","{sym}")', f'=HYPERLINK("https://www.screener.in/company/{quote(sym, safe="")}/consolidated/","Screener")'

def refresh(c, adv, budget=120):
    """Re-judge the 600 most-traded stocks from cached Screener pages, fetching up to `budget` missing/older-than-90-day pages."""
    S = pd.read_csv(STATE).set_index('symbol') if os.path.exists(STATE) else pd.DataFrame()
    cand = [s for s in adv.sort_values(ascending=False).index[:600] if adv[s] >= 3e7]
    old = lambda s: (not os.path.exists(core.screener_path(c, s))) or (dt.datetime.now().timestamp() - os.path.getmtime(core.screener_path(c, s)) > 90 * 86400)
    n = 0
    for s in sorted(cand, key=lambda s: os.path.getmtime(core.screener_path(c, s)) if os.path.exists(core.screener_path(c, s)) else 0):
        if n >= budget or not old(s): continue
        try: core._screener_page(c, s, max_age_days=90); n += 1
        except Exception as e: core.log.warning('screener %s: %s', s, e)
    rows = {}
    for s in set(cand) | set(S.index):
        p = core.screener_path(c, s)
        if not os.path.exists(p): continue
        try: r = qr.latest(open(p, encoding='utf-8', errors='replace').read(), dt.date.today())
        except Exception as e: core.log.warning('quality parse %s: %s', s, e); continue
        if r: rows[s] = {'list': 'STRICT' if r['strict'] else ('BROAD' if r['broad'] else 'not in list'), **{k: r[k] for k in ['fy', 'roce3', 'de', 'np_cagr3', 'sales_cagr3', 'cfo_np', 'fin']}}
    N = pd.DataFrame(rows).T
    if not S.empty: N = pd.concat([N, S[~S.index.isin(N.index)][[k for k in S.columns if k in ['list', 'fy', 'roce3', 'de', 'np_cagr3', 'sales_cagr3', 'cfo_np', 'fin']]]])
    if N.empty: core.log.warning('quality refresh: nothing judged, list kept'); return
    N.index.name = 'symbol'; N.reset_index().to_csv(STATE, index=False)
    core.log.info('quality list refreshed: fetched %d pages, %d judged, STRICT %d, BROAD %d', n, len(N), (N['list'] == 'STRICT').sum(), (N['list'] == 'BROAD').sum())

def main():
    c = core.cfg(); core.setup_logging(c, 'quality_list')
    A, TV = core.build_panel(c); Cf = A.ffill(limit=5)
    adv = TV.rolling(20, min_periods=15).median().iloc[-1]
    if dt.date.today().weekday() == 5 or os.environ.get('REFRESH_QUALITY') == '1': refresh(c, adv)
    S = pd.read_csv(STATE)
    rank = adv.rank(ascending=False)
    t = Cf.index[-1]; C = Cf.iloc[-1]
    d200 = Cf.rolling(200, min_periods=180).mean().iloc[-1]; hi = Cf.rolling(252, min_periods=200).max().iloc[-1]
    r6, r12 = C / Cf.iloc[-127] - 1, C / Cf.iloc[-253] - 1
    vol = Cf.pct_change(fill_method=None).iloc[-252:].std() * np.sqrt(252)
    M = S[S['list'].isin(['STRICT', 'BROAD'])].copy()
    M = M[M['symbol'].map(lambda s: s in C.index and rank.get(s, 9999) <= 500 and adv.get(s, 0) >= 3e7 and C.get(s, 0) >= 50)]
    z = lambda x: (x - x.mean()) / x.std()
    sy = M['symbol']; mom = (z((r6 / vol)[sy]) + z((r12 / vol)[sy])) / 2
    M['mom'] = mom.values; M['up'] = (C[sy] > d200[sy]).values
    M = M.sort_values(['up', 'mom'], ascending=False)
    pct = lambda x: '' if pd.isna(x) else round(100 * float(x), 1)
    hdr = ['#', 'Symbol (TradingView)', 'Screener', 'List', 'Momentum rank in list', 'Above 200-DMA', 'Close', 'From 52w high %', '6m %', '12m %',
           'ROCE 3y avg %', 'Debt/equity', 'Profit growth 3y %/yr', 'Sales growth 3y %/yr', 'Cash flow / profit %', 'Rs Cr/day', 'Latest annual']
    rows = []
    for i, (_, r) in enumerate(M.iterrows(), 1):
        s = r['symbol']
        rows.append([i, *links(s), r['list'], i if r['up'] else '', 'Yes' if r['up'] else 'No', round(float(C[s]), 2), pct(C[s] / hi[s] - 1), pct(r6[s]), pct(r12[s]),
                     '' if pd.isna(r['roce3']) else round(float(r['roce3']), 1), '' if pd.isna(r['de']) else round(float(r['de']), 2),
                     pct(r['np_cagr3']), pct(r['sales_cagr3']), pct(r['cfo_np']), round(float(adv[s]) / 1e7, 0), r['fy']])
    named = S.set_index('symbol')
    note = '; '.join(f"{s}: {named.at[s, 'list'] if s in named.index else 'no data'}" for s in NAMED)
    lines = [f'⭐ QUALITY LIST — {int((M["list"] == "STRICT").sum())} STRICT + {int((M["list"] == "BROAD").sum())} BROAD companies. Prices to {t.date()}. INFO ONLY, never trades.',
             'STRICT = profit every year, ROCE >= 15% (ROE for banks), debt/equity <= 0.5, profit growth >= 8%/yr, sales >= 5%/yr, cash flow >= 70% of profit. '
             'BROAD = ROCE >= 12%, debt/equity <= 1, growth > 0, cash flow >= 50%. Plus top-500 traded, >= Rs 3 Cr/day. Fundamentals refreshed Saturdays.',
             'Backtest 2015-2026 after tax: momentum top 10 on STRICT list 17.9%/yr (worst fall -27%) vs MID 10 22.9% (-32%) and NIFTY 500 11.2%. '
             'Holding the whole list: ~10%/yr. Verdict: safer but less return; MID 10 stays the live portfolio.',
             f'Your examples — {note}. L&T fails on debt (L&T Finance, D/E 1.15) and ROCE 14%; ITC is only BROAD (slow growth); Ajax too new and too small.']
    outputs.sheet(c, hdr, rows, lines, tab=TAB)

if __name__ == '__main__':
    main()
