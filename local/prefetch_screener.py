#!/usr/bin/env python3
"""One-time rebuild of the Screener page cache (data/screener) on a new machine: the app scripts' stocks first,
then the growth-list universe (all stocks >= Rs 1 Cr/day). Polite 8 s gap, same as the engine."""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core, fund_app
c = core.cfg(); core.setup_logging(c, 'prefetch_screener')
want = list(fund_app.pick().keys())
for f in ['state/holdings_mid10.json', 'state/holdings_mid10b.json', 'state/holdings_growth10.json', 'state/holdings_growth20.json']:
    if os.path.exists(f):
        d = json.load(open(f)); want += list(d.get('units') or {}) + list((d.get('pending') or {}).get('target') or [])
A, TV = core.build_panel(c); C = A.ffill()
adv = TV.iloc[-20:].median() if TV is not None else None
px = C.iloc[-1]
U = adv[(adv >= 1e7) & (px.reindex(adv.index) >= 20)].sort_values(ascending=False).index.tolist()
want += U
seen, n = set(), 0
for s in want:
    if s in seen: continue
    seen.add(s); p = core.screener_path(c, s)
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < 14 * 86400: continue
    core._screener_page(c, s, max_age_days=14); n += 1
    if n % 50 == 0: core.log.info('prefetch: %d fetched, %d/%d checked', n, len(seen), len(set(want)))
core.log.info('prefetch done: %d fetched of %d', n, len(seen))
