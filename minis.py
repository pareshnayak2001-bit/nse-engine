#!/usr/bin/env python3
"""Tiny charts for every stock in the live app (state/minis.csv). Info only.

PARESH 12 Dec 2026 (after ✅ My screen): "the profit chart is wonderful, can i get everywhere else too and pe".
For every stock with a Screener page (fund_app.csv + every other cached page, ~1,450 stocks):
  qp   net profit of the last 8 quarters, oldest first ("10;12;14;...")
  qs   sales of the last 8 quarters
  q    the latest quarter ("Sep 2026")
  pe   P/E at each quarter end we have prices for (close on the last trading day of the quarter / TTM EPS to that quarter),
       then today's P/E (today's close / latest TTM EPS); blank where EPS was not positive. Up to ~7 points (600 days of prices).
  pel  the matching labels ("Mar 2025;...;now")
"""
import os, re, numpy as np, pandas as pd
import core
from quality_screen import universe

OUT = core.paper_path('minis.csv')
MON = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}


def vals(h):
    out = []
    for x in str(h or '').split(';'):
        try: out.append(float(x.split(':')[1]))
        except Exception: pass
    return out


def fmt(v): return '' if v is None or v != v else (f'{v:.0f}' if abs(v) >= 100 else f'{v:.3g}')


def main():
    c = core.cfg(); core.setup_logging(c, 'minis')
    U = universe(c)
    if not U: core.log.info('minis: no fundamentals'); return
    try:
        X = core.build_ohlv(c, cal_days=int(c['data'].get('history_days', 600)))
        C = X['Close'].ffill(limit=5)
    except Exception as e:
        core.log.warning('minis: no prices (%s)', e); C = pd.DataFrame()
    rows = []
    for s, f in U.items():
        qp, qs = vals(f.get('qp_hist'))[-8:], vals(f.get('qs_hist'))[-8:]
        qd = f.get('q_date') if isinstance(f.get('q_date'), str) else ''
        pe, pel = [], []
        try: q = [float(x) for x in str(f.get('qeps') or '').split(';') if x != '']
        except Exception: q = []
        half = str(f.get('half', '0')) in ('1', '1.0')
        if q and qd and s in C and not half:
            m = re.match(r'([A-Z][a-z]{2})\s+(\d{4})', qd)
            if m:
                qe = pd.Timestamp(int(m.group(2)), MON[m.group(1)], 1) + pd.offsets.MonthEnd(0)
                px = C[s].dropna()
                for k in range(min(8, len(q) - 3) - 1, -1, -1):       # k quarters before the newest, oldest first
                    end = len(q) - k; eps = sum(q[end - 4:end])
                    d = qe - pd.DateOffset(months=3 * k) + pd.offsets.MonthEnd(0)
                    p = px[px.index <= d]
                    if not len(p) or (d - p.index[-1]).days > 10: continue
                    pe.append(p.iloc[-1] / eps if eps > 0 else None); pel.append(f"{d:%b %Y}")
                if len(px):
                    eps = sum(q[-4:]) if len(q) >= 4 else 0
                    pe.append(px.iloc[-1] / eps if eps > 0 else None); pel.append('now')
        if not qp and not pe: continue
        rows.append(dict(symbol=s, q=qd, qp=';'.join(fmt(v) for v in qp), qs=';'.join(fmt(v) for v in qs),
                         pe=';'.join('' if v is None else f'{v:.1f}' for v in pe), pel=';'.join(pel)))
    D = pd.DataFrame(rows)
    D.to_csv(OUT, index=False)
    core.log.info('minis: %d stocks (%d with P/E trend)', len(D), int((D['pe'] != '').sum()) if len(D) else 0)


if __name__ == '__main__':
    main()
