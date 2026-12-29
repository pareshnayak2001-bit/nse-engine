#!/usr/bin/env python3
"""Daily data update (run after market close, e.g. 6:30 PM IST).
  python update_data.py                 # new bhavcopies + index closes since the last stored day
  python update_data.py --fundamentals  # also refresh Screener pages for the top momentum stocks (weekly)
  python update_data.py --seed-bhav DIR # first-time only: import already-downloaded bhavcopy zips (YYYYMMDD.zip)
Sources: NSE official archives (bhavcopy, daily index file); yfinance only as a fallback for a recent day whose
bhavcopy is not published yet; Screener public company pages (no login) for fundamentals."""
import os, sys, glob, time, argparse, datetime as dt, urllib.parse
import pandas as pd
import core

def weekdays(a, b):
    d = a
    while d <= b:
        if d.weekday() < 5: yield d
        d += dt.timedelta(days=1)

def last_stored(c):
    fs = sorted(glob.glob(os.path.join(c['data']['path'], 'raw', '*.csv.gz')))
    return dt.datetime.strptime(os.path.basename(fs[-1])[:8], '%Y%m%d').date() if fs else None

def seed(c, src):
    n = 0
    for f in sorted(glob.glob(os.path.join(src, '*.zip'))):
        d = dt.datetime.strptime(os.path.basename(f)[:8], '%Y%m%d').date()
        if d < dt.date.fromisoformat(c['data']['start']) or os.path.exists(core.raw_path(c, d)): continue
        core.parse_bhav_zip(open(f, 'rb').read(), d).to_csv(core.raw_path(c, d), index=False); n += 1
    core.log.info('seeded %d days from %s', n, src)

def yf_fallback(c, d):
    """Bhavcopy for a recent trading day not published yet: take closes from yfinance (no adjustment info that day)."""
    try:
        import yfinance as yf
        A, _ = core.build_panel(c)
        syms = list(A.columns[A.iloc[-5:].notna().any()])
        rows = []
        for i in range(0, len(syms), 200):
            part = [s + '.NS' for s in syms[i:i + 200]]
            x = yf.download(part, start=d.isoformat(), end=(d + dt.timedelta(days=1)).isoformat(), auto_adjust=False, progress=False, threads=True)
            if x is None or x.empty: continue
            cl, vo = x['Close'], x['Volume']
            for t in cl.columns:
                v = cl[t].dropna()
                if len(v): rows.append((pd.Timestamp(d), t[:-3], float(v.iloc[-1]), float(A[t[:-3]].dropna().iloc[-1]), float(v.iloc[-1] * vo[t].fillna(0).iloc[-1])))
        # 30 Dec 2026: on a market holiday (25 Dec) Yahoo repeats the last close; that made a fake trading day in the books
        if rows and sum(abs(r[2] - r[3]) < 1e-3 * r[3] for r in rows) > 0.7 * len(rows):
            core.log.warning('%s: yfinance only repeats the last closes (market holiday); no stand-in made', d); return
        if rows:
            pd.DataFrame(rows, columns=['date', 'SYMBOL', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL']).to_csv(core.raw_path(c, d).replace('.csv.gz', '.yf.csv.gz'), index=False)
            core.log.warning('used yfinance fallback for %s (%d stocks); will be replaced by the bhavcopy when published', d, len(rows))
    except Exception as e:
        core.log.warning('yfinance fallback failed for %s: %s', d, e)

def update_prices(c):
    start = dt.date.fromisoformat(c['data']['start']); today = dt.date.today()
    # retry days that only have a yfinance stand-in; if NSE never published that day (no bhavcopy AND no index file
    # by the next day) it was a market holiday -> drop the stand-in
    for f in glob.glob(os.path.join(c['data']['path'], 'raw', '*.yf.csv.gz')):
        d = dt.datetime.strptime(os.path.basename(f)[:8], '%Y%m%d').date(); raw = core.http_get(core.bhav_url(d))
        if raw: core.parse_bhav_zip(raw, d).to_csv(core.raw_path(c, d), index=False); os.remove(f); core.log.info('replaced yfinance stand-in for %s', d)
        elif d < today and not core.http_get(f'https://nsearchives.nseindia.com/content/indices/ind_close_all_{d:%d%m%Y}.csv'):
            os.remove(f); open(core.none_path(c, d), 'w').write('holiday (no NSE files)'); core.log.warning('%s was a market holiday: removed yfinance stand-in', d)
    # one-time backfill: daily files from before High/Low/Volume were stored are re-read from NSE (last ~330 days)
    old = [f for f in glob.glob(os.path.join(c['data']['path'], 'raw', '*.csv.gz')) if '.yf.' not in f
           and os.path.basename(f)[:8] >= (today - dt.timedelta(days=330)).strftime('%Y%m%d')]
    redo = [f for f in old if 'HIGH' not in pd.read_csv(f, nrows=0).columns]
    for f in redo:
        d = dt.datetime.strptime(os.path.basename(f)[:8], '%Y%m%d').date(); raw = core.http_get(core.bhav_url(d)); time.sleep(0.5)
        if raw: core.parse_bhav_zip(raw, d).to_csv(f, index=False)
    if redo: core.log.info('backfilled High/Low/Volume for %d day(s)', len(redo))
    first = (last_stored(c) or start - dt.timedelta(days=1)) + dt.timedelta(days=1)
    n = 0
    for d in weekdays(max(first, start), today):
        if os.path.exists(core.raw_path(c, d)) or os.path.exists(core.none_path(c, d)): continue
        raw = core.http_get(core.bhav_url(d)); time.sleep(0.6)
        if raw:
            core.parse_bhav_zip(raw, d).to_csv(core.raw_path(c, d), index=False); n += 1
        elif (today - d).days > 4:
            open(core.none_path(c, d), 'w').write('no bhavcopy (holiday)')
        elif d < today or dt.datetime.now().hour >= 22:
            yf_fallback(c, d)
    core.log.info('prices: %d new day(s); last stored %s', n, last_stored(c))

def update_splits(c, days=7):
    """state/splits.csv: every NSE split and bonus with its ex-date, from the exchange's daily PR file (lists the coming week too)."""
    dp = core.state_path(c, 'splits_done.txt'); done = set(open(dp).read().split()) if os.path.exists(dp) else set()
    S = core.load_splits(); n0 = len(S); today = dt.date.today()
    for d in weekdays(today - dt.timedelta(days=days), today):
        if str(d) in done: continue
        try: raw = core.http_get(f'https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{d:%d%m%y}.zip'); B = core.parse_bc(raw) if raw else None
        except Exception as e: core.log.warning('split list %s: %s', d, e); continue
        if B is None: continue
        S = core.merge_bc(S, B, d); done.add(str(d)); time.sleep(0.5)
    core.save_splits(S); open(dp, 'w').write('\n'.join(sorted(done)[-30:]))
    core.log.info('splits / bonuses: %d on file (%+d)', len(S), len(S) - n0)

def update_index(c):
    I = core.load_index(c); today = dt.date.today()
    first = (I.index[-1].date() + dt.timedelta(days=1)) if len(I) else today - dt.timedelta(days=420)
    rows = {}
    for d in weekdays(first, today):
        raw = core.http_get(f'https://nsearchives.nseindia.com/content/indices/ind_close_all_{d:%d%m%Y}.csv'); time.sleep(0.6)
        if raw:
            v = core.parse_index_file(raw, d)
            if v: rows[pd.Timestamp(d)] = v
    if rows:
        I = pd.concat([I, pd.DataFrame.from_dict(rows, orient='index')]).sort_index(); I = I[~I.index.duplicated(keep='last')]
        I.to_csv(core.index_path(c))
    if not len(I) or (pd.Timestamp(today) - I.index[-1]).days > 5:   # fallback for the regime index
        try:
            import yfinance as yf
            y = yf.download('^NSEI', period='2y', auto_adjust=True, progress=False)['Close'].squeeze()
            I = I.combine_first(pd.DataFrame({'NIFTY50': y})); I.to_csv(core.index_path(c)); core.log.warning('index: used yfinance ^NSEI fallback')
        except Exception as e: core.log.warning('index fallback failed: %s', e)
    core.log.info('index: %d new day(s); last %s', len(rows), I.index[-1].date() if len(I) else None)

def prune(c):
    """Delete daily files older than the history window so the disk stays small."""
    cut = (dt.date.fromisoformat(c['data']['start']) - dt.timedelta(days=30)).strftime('%Y%m%d'); n = 0
    for f in glob.glob(os.path.join(c['data']['path'], 'raw', '*')):
        if os.path.basename(f)[:8] < cut: os.remove(f); n += 1
    if n: core.log.info('pruned %d old daily file(s)', n)

def update_fundamentals(c):
    import json
    A, TV = core.build_panel(c); I = core.load_index(c); F = core.features(A, TV, I); t = F['C'].index[-1]
    want = list(core.momentum_scores(F, t, c).index[:c['data']['screener_top_k']])
    hp = core.paper_path('holdings.json')
    if os.path.exists(hp): want += [s for s in json.load(open(hp)).get('units', {}) if s not in want]
    gap = c['data']['screener_gap_seconds']; n = 0
    for s in want:
        p = core.screener_path(c, s)
        if os.path.exists(p) and time.time() - os.path.getmtime(p) < 6 * 86400: continue
        q = urllib.parse.quote(s, safe='')
        for url in [f'https://www.screener.in/company/{q}/consolidated/', f'https://www.screener.in/company/{q}/']:
            time.sleep(gap)
            try: raw = core.http_get(url, tries=3, backoff=20)
            except RuntimeError as e: core.log.warning('%s', e); raw = None
            if raw and raw.count(b'<td') > 60:
                open(p, 'wb').write(raw); n += 1; break
    core.log.info('fundamentals: refreshed %d of %d pages', n, len(want))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--fundamentals', action='store_true'); ap.add_argument('--seed-bhav')
    a = ap.parse_args(); c = core.cfg(); core.setup_logging(c, 'update_data')
    if a.seed_bhav: seed(c, a.seed_bhav)
    update_prices(c)
    try: update_splits(c)
    except Exception as e: core.log.error('split list failed (the price-gap check still runs): %s', e)
    update_index(c); prune(c)
    if a.fundamentals: update_fundamentals(c)
