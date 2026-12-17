#!/usr/bin/env python3
"""Watch-only tab "🏦 BSE-ONLY": stocks that trade on BSE but are not listed on NSE (main board or SME), matched by ISIN.
Daily: fetches new BSE equity bhavcopies (official bseindia.com archives, last ~420 calendar days kept in data/bse/),
builds split/bonus-adjusted closes, and lists BSE-only stocks with price >= 50 and 20-day median traded value >= Rs 1 Cr,
with the Calm Trend checks and momentum rank. Not part of any paper portfolio (the backtest gave no clear reason to add them)."""
import os, io, sys, glob, time, zipfile, datetime as dt, urllib.request, urllib.error
import numpy as np, pandas as pd
import core, outputs

TAB = '🏦 BSE-ONLY'
UA = {'User-Agent': core.UA['User-Agent'], 'Referer': 'https://www.bseindia.com/'}
B = 'https://www.bseindia.com/download/BhavCopy/Equity/'

def _get(url, tries=3):
    for a in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (a + 1))
        except Exception: time.sleep(5 * (a + 1))
    return None

def fetch(c, days=420):
    d0 = dt.date.today() - dt.timedelta(days=days); out = os.path.join(c['data']['path'], 'bse'); os.makedirs(out, exist_ok=True)
    new = 0; d = d0
    while d <= dt.date.today():
        if d.weekday() < 5:
            f = os.path.join(out, f'{d:%Y%m%d}.csv.gz'); miss = os.path.join(out, f'{d:%Y%m%d}.none')
            if not os.path.exists(f) and not (os.path.exists(miss) and d < dt.date.today() - dt.timedelta(days=3)):
                urls = [B + f'BhavCopy_BSE_CM_0_0_0_{d:%Y%m%d}_F_0000.CSV'] if d >= dt.date(2024, 7, 8) else [B + f'EQ_ISINCODE_{d:%d%m%y}.zip']
                raw = None
                for u in urls:
                    r = _get(u); time.sleep(0.4)
                    if not r or r.lstrip()[:15].lower().startswith(b'<!doctype') or r.lstrip()[:5].lower() == b'<html': continue
                    if u.endswith('.zip'):
                        try: z = zipfile.ZipFile(io.BytesIO(r)); r = z.read(z.namelist()[0])
                        except Exception: continue
                    raw = r; break
                if raw:
                    x = pd.read_csv(io.BytesIO(raw), dtype=str, on_bad_lines='skip', encoding_errors='replace'); x.columns = [k.strip() for k in x.columns]
                    if 'FinInstrmId' in x.columns:
                        x = x[x['FinInstrmTp'].str.strip() == 'STK']
                        y = pd.DataFrame({'code': x['FinInstrmId'], 'isin': x['ISIN'], 'sym': x['TckrSymb'], 'name': x['FinInstrmNm'], 'grp': x['SctySrs'], 'close': x['ClsPric'], 'value': x['TtlTrfVal']})
                    else:
                        x = x[x['SC_TYPE'].str.strip() == 'Q']
                        y = pd.DataFrame({'code': x['SC_CODE'], 'isin': x.get('ISIN_CODE', ''), 'sym': '', 'name': x['SC_NAME'], 'grp': x['SC_GROUP'], 'close': x['CLOSE'], 'value': x['NET_TURNOV']})
                    y = y.apply(lambda s: s.str.strip() if s.dtype == object else s)
                    y.to_csv(f, index=False, compression='gzip'); new += 1
                elif d < dt.date.today(): open(miss, 'w').write('none')
        d += dt.timedelta(days=1)
    for f in glob.glob(os.path.join(out, '*')):                          # prune old files
        if os.path.basename(f)[:8] < f'{d0:%Y%m%d}': os.remove(f)
    core.log.info('BSE bhavcopies: %d new', new); return out

def nse_isins(c=None):
    """ISINs listed on NSE (main board + SME). Cached in data/bse/nse_isins.txt for 20 hours (patterns.py and bse_watch.py both use it)."""
    cache = os.path.join((c or core.cfg())['data']['path'], 'bse', 'nse_isins.txt')
    if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 20 * 3600:
        return set(open(cache).read().split())
    s = set()
    try:
        for u, col in [('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv', 'ISIN NUMBER'),
                       ('https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv', 'ISIN_NUMBER')]:
            raw = core.http_get(u)
            if not raw: raise RuntimeError('NSE list not available: ' + u)
            d = pd.read_csv(io.BytesIO(raw), dtype=str); d.columns = [k.strip() for k in d.columns]
            s |= set(d[col].str.strip())
    except Exception:
        if os.path.exists(cache): return set(open(cache).read().split())      # keep yesterday's list
        raise
    os.makedirs(os.path.dirname(cache), exist_ok=True); open(cache, 'w').write('\n'.join(sorted(x for x in s if isinstance(x, str))))
    return s

def panel(c, folder=None):
    """BSE-only stocks from the stored BSE bhavcopies: (adjusted closes, traded value in Rs, meta) by BSE code, or None if too little data."""
    folder = folder or os.path.join(c['data']['path'], 'bse')
    files = sorted(glob.glob(os.path.join(folder, '*.csv.gz')))
    if len(files) < 60: core.log.warning('BSE: only %d days stored; skipping', len(files)); return None
    L = pd.concat([pd.read_csv(f, dtype={'code': str, 'isin': str, 'sym': str}).assign(date=pd.Timestamp(os.path.basename(f)[:8])) for f in files], ignore_index=True)
    L['close'] = pd.to_numeric(L['close'], errors='coerce'); L['value'] = pd.to_numeric(L['value'], errors='coerce')
    L = L.drop_duplicates(['date', 'code'], keep='last')
    meta = L.sort_values('date').groupby('code').last()
    nse = nse_isins(c)
    only = meta[meta['isin'].notna() & ~meta['isin'].isin(nse) & ~meta['isin'].str.startswith('INF') & ~meta['grp'].isin(['IF', 'IT', 'F', 'G', 'R'])].index
    L = L[L['code'].isin(only)]
    C = L.pivot(index='date', columns='code', values='close').sort_index(); TV = L.pivot(index='date', columns='code', values='value').reindex_like(C)
    r = C / C.ffill(limit=5).shift(1); f = pd.DataFrame(1.0, index=C.index, columns=C.columns)
    for (day, code), g in r.where((r < 0.78) | (r > 1.6)).stack().dropna().items():
        dd = np.abs(np.log(g) - np.log(core.RATIOS))
        if dd.min() < np.log(1.2): f.at[day, code] = core.RATIOS[dd.argmin()]
    A = C * f.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    return A, TV, meta.loc[[x for x in meta.index if x in C.columns]]

def main():
    c = core.cfg(); core.setup_logging(c, 'bse_watch')
    folder = fetch(c)
    P = panel(c, folder)
    if P is None: return
    A, TV, meta = P
    Cf = A.ffill(limit=5); ret = Cf.pct_change(fill_method=None); t = Cf.index[-1]
    adv = TV.rolling(20, min_periods=15).median().loc[t]; px = Cf.loc[t]
    n = Cf.notna().sum(); hist_ok = n >= 250
    keep = (px >= 50) & (adv >= 1e7)
    s = keep[keep].index
    vol = ret.rolling(252, min_periods=120).std().loc[t] * np.sqrt(252)
    d50 = Cf.rolling(50, min_periods=45).mean().loc[t]; d200 = Cf.rolling(200, min_periods=180).mean().loc[t]; hi = Cf.rolling(252, min_periods=120).max().loc[t]
    r6 = Cf.loc[t] / Cf.shift(126).loc[t] - 1; r12 = Cf.loc[t] / Cf.shift(252).loc[t] - 1
    z = lambda x: (x - x.mean()) / x.std()
    score = ((z((r6 / vol)[s]) + z((r12 / vol)[s])) / 2) if len(s) > 2 else pd.Series(dtype=float)
    calm = (px > d200) & (d50 > d200) & (px >= 0.75 * hi) & hist_ok
    rows = []
    from urllib.parse import quote
    for code in score.sort_values(ascending=False).index.tolist() + [x for x in s if x not in score.dropna().index]:
        m = meta.loc[code]; sym = str(m['sym']) if isinstance(m['sym'], str) and m['sym'] else code
        rows.append([len(rows) + 1, f'=HYPERLINK("https://www.tradingview.com/chart/?symbol=BSE:{quote(sym)}","{sym}")',
                     f'=HYPERLINK("https://www.screener.in/company/{code}/","Screener")', code, str(m['name'])[:40], str(m['grp']),
                     round(float(px[code]), 2), round(float(adv[code]) / 1e7, 2),
                     '≥10 Cr' if adv[code] >= 1e8 else ('≥5 Cr' if adv[code] >= 5e7 else '≥1 Cr'),
                     '' if pd.isna(d200[code]) else ('Yes' if px[code] > d200[code] else 'No'),
                     '' if pd.isna(d200[code]) else round(float((px[code] / d200[code] - 1) * 100), 1),
                     'Yes' if calm[code] else 'No', '' if pd.isna(r6[code]) else round(float(r6[code] * 100), 1),
                     '' if pd.isna(r12[code]) else round(float(r12[code] * 100), 1), '' if pd.isna(vol[code]) else round(float(vol[code] * 100), 1),
                     int(n[code])])
    hdr = ['Momentum rank (BSE-only)', 'Symbol (TradingView)', 'Screener', 'BSE code', 'Name', 'Group', 'Price', 'Rs Cr/day (20d median)', 'Liquidity',
           'Above 200DMA', '% vs 200DMA', 'Calm Trend pass (trend checks)', '6m %', '12m %', 'Vol % (1y)', 'Days of data']
    lines = [f'🏦 BSE-ONLY watch list — close {t.date()} (stocks on BSE that are not listed on NSE; matched by ISIN vs NSE main board + SME lists)',
             f'{len(rows)} stocks with price ≥ 50 and 20-day median value ≥ Rs 1 Cr; {int((adv[s] >= 1e8).sum())} at ≥ Rs 10 Cr, {int((adv[s] >= 5e7).sum())} at ≥ Rs 5 Cr',
             'Watch only — not in any paper portfolio. Backtest 2015-now: adding them changed CAGR by +0.1 (top 20) / +1.7 (Quality 10) pts but deepened the max drawdown; gains only in 2015-20.',
             'Most are BSE SME (group M/MT) stocks: thin trading, wide spreads, circuit limits. Check liquidity before any trade.']
    print('\n'.join(lines)); core.log.info('BSE-only: %d rows', len(rows))
    try:   # plain copy for the daily email (top of the list)
        import re
        pd.DataFrame([[r[0], re.search(r'"([^"]*)"\)$', r[1]).group(1), r[3], r[4], r[5], r[6], r[7], r[10], r[11], r[12], r[13]] for r in rows[:30]],
                     columns=['rank', 'symbol', 'code', 'name', 'group', 'price', 'cr_per_day', 'vs_200dma_%', 'calm', 'r6m_%', 'r12m_%']
                     ).assign(date=str(t.date())).to_csv(core.paper_path('bse_only_top.csv'), index=False)
    except Exception as e: core.log.warning('BSE-only csv not saved: %s', e)
    outputs.sheet(c, hdr, rows, lines, tab=TAB)

if __name__ == '__main__':
    main()
