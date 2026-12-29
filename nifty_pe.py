#!/usr/bin/env python3
"""NIFTY 50 P/E for the live app's Risk tab (info only, no rule uses it): state/nifty_pe.csv (history) -> state/nifty_pe.json (what the app reads).

Source: NSE's daily index file ind_close_all_DDMMYYYY.csv, which carries closing value, P/E, P/B and dividend yield for every index.
NSE changed the P/E on 31 Mar 2021 from standalone to consolidated earnings (niftyindices.com press release of 23 Feb 2021), so values
before and after are NOT like for like: every average, range and percentile here uses only 31 Mar 2021 onwards. Older values are kept
for the chart alone, drawn separately.

  python nifty_pe.py                                           nightly: add the missing days, rebuild the json
  python nifty_pe.py --backfill 2013-01-01 2021-03-30 --weekly   one-off history (one reading a week)
"""
import argparse, datetime as dt, io, json, os, time
import pandas as pd
import core

CHANGE = '2021-03-31'                      # first day on consolidated earnings
CSV, OUT = core.paper_path('nifty_pe.csv'), core.paper_path('nifty_pe.json')
COLS = ['date', 'close', 'pe', 'pb', 'dy']
URL = 'https://nsearchives.nseindia.com/content/indices/ind_close_all_{:%d%m%Y}.csv'


def parse(raw, d):
    """One NSE index file -> [date, close, pe, pb, dy] for the NIFTY 50, or None when it is missing or not believable."""
    x = pd.read_csv(io.BytesIO(raw)); x.columns = [k.strip().lower() for k in x.columns]
    r = x[x.iloc[:, 0].astype(str).str.strip().str.lower().isin(['nifty 50', 'cnx nifty', 's&p cnx nifty'])]   # the index's names over the years
    if not len(r): return None
    def v(start):
        k = [c for c in x.columns if c.startswith(start)]
        return pd.to_numeric(r.iloc[0][k[0]], errors='coerce') if k else float('nan')
    close, pe = v('closing'), v('p/e')
    if not (close > 0 and 5 < pe < 60): return None
    return [d.isoformat(), float(close), float(pe), float(v('p/b')), float(v('div'))]


def load():
    if not os.path.exists(CSV): return pd.DataFrame(columns=COLS)
    return pd.read_csv(CSV).drop_duplicates('date', keep='last').sort_values('date').reset_index(drop=True)


def fetch(days, get=core.http_get, pause=0.6):
    """Oldest first. Stops at the first network failure, so the next run carries on from there and no day is skipped."""
    rows = []
    for d in days:
        try: raw = get(URL.format(d))
        except Exception as e: core.log.warning('nifty_pe: stopped at %s: %s', d, e); break
        time.sleep(pause)
        if raw:                            # no file = market holiday, or today's file is not out yet
            r = parse(raw, d)
            if r: rows.append(r)
            else: core.log.warning('nifty_pe: no usable NIFTY 50 P/E in the file of %s', d)
    return rows


def weekly(a, b, get=core.http_get, pause=0.4):
    """One reading a week: Friday, or the last earlier trading day of that week."""
    rows, mon = [], a - dt.timedelta(days=a.weekday())
    while mon <= b:
        for k in range(4, -1, -1):
            d = mon + dt.timedelta(days=k)
            if not a <= d <= b: continue
            r = fetch([d], get, pause)
            if r: rows += r; break
        mon += dt.timedelta(days=7)
    return rows


def weekdays(a, b): return [a + dt.timedelta(days=i) for i in range((b - a).days + 1) if (a + dt.timedelta(days=i)).weekday() < 5]


def save(H, rows):
    if rows: H = pd.concat([H, pd.DataFrame(rows, columns=COLS)] if len(H) else [pd.DataFrame(rows, columns=COLS)])
    H = H.drop_duplicates('date', keep='last').sort_values('date').reset_index(drop=True); H.to_csv(CSV, index=False)
    return H


def summary(H):
    N = H[H['date'] >= CHANGE]; L = N.iloc[-1]; pe = N['pe']
    out = {'date': L['date'], 'pe': L['pe'], 'pb': L['pb'], 'dy': L['dy'], 'close': L['close'], 'since': N['date'].iloc[0], 'days': len(N),
           'median': round(pe.median(), 2), 'p25': round(pe.quantile(.25), 2), 'p75': round(pe.quantile(.75), 2),
           'min': pe.min(), 'min_date': N.loc[pe.idxmin(), 'date'], 'max': pe.max(), 'max_date': N.loc[pe.idxmax(), 'date'],
           'pct': round(100 * (pe < L['pe']).mean())}       # % of days since the change with a lower P/E than today
    y = (pd.Timestamp(L['date']) - pd.DateOffset(years=1)).date().isoformat(); P = N[N['date'] <= y]
    if len(P):                                               # price up because earnings grew, or because the P/E went up?
        p = P.iloc[-1]
        out['yr'] = {'from': p['date'], 'pe': p['pe'], 'price': round(100 * (L['close'] / p['close'] - 1), 1),
                     'eps': round(100 * ((L['close'] / L['pe']) / (p['close'] / p['pe']) - 1), 1)}
    out['new'] = N[['date', 'pe']].values.tolist(); out['old'] = H[H['date'] < CHANGE][['date', 'pe']].values.tolist()
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--backfill', nargs=2, metavar=('FROM', 'TO')); ap.add_argument('--weekly', action='store_true')
    a = ap.parse_args(); core.setup_logging(core.cfg(), 'nifty_pe'); H = load(); today = dt.date.today()
    if a.backfill:
        f, t = map(dt.date.fromisoformat, a.backfill); rows = weekly(f, t) if a.weekly else fetch(weekdays(f, t), pause=0.4)
    else:
        first = dt.date.fromisoformat(H['date'].iloc[-1]) + dt.timedelta(days=1) if len(H) else dt.date.fromisoformat(CHANGE)
        rows = fetch(weekdays(first, today))
    H = save(H, rows)
    if not (H['date'] >= CHANGE).any(): core.log.warning('nifty_pe: no data yet'); return
    j = summary(H); json.dump(j, open(OUT, 'w'), separators=(',', ':'))
    core.log.info('nifty_pe: %d new day(s); %s P/E %.2f, higher than %d%% of %d days', len(rows), j['date'], j['pe'], j['pct'], j['days'])


if __name__ == '__main__':
    main()
