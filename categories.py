#!/usr/bin/env python3
"""🏷 CATEGORY of every share for the live app (state/categories.csv → state/categories.json). Info only, no rule uses it.

PARESH 1 Jan 2027: "we also need to put category along with the shares". Category = size + industry:
  size      rank by market value among all listed companies: Large 1-100, Mid 101-250, Small 251-500, Micro 501 and below
            (MID 10 picks its "mid caps" by traded value, so one of its holdings can be Small or Micro here)
  industry  NSE's own classification (sector > industry), read from Screener's public industry pages, which list every NSE and
            BSE company about 25 to a page (roughly 250 small pages instead of one page per stock)

Refresh: the Saturday run, or any run when the file is 9+ days old, PAUSE seconds between pages. Other runs only add stocks the
ratings already know and this file does not (new listings). A refresh that finds far fewer stocks than before is thrown away.
  python categories.py            normal run
  python categories.py refresh    read all industry pages now
"""
import os, re, sys, json, time, html as H
import pandas as pd, requests
import core

CSV, JS = core.paper_path('categories.csv'), core.paper_path('categories.json')
URL, PAUSE, MAX_MIN = 'https://www.screener.in', float(os.environ.get('CAT_PAUSE', '2.5')), 20
COLS = ['symbol', 'name', 'industry', 'sector', 'mcap', 'size', 'date']


def size_of(rank):
    return 'Large' if rank <= 100 else 'Mid' if rank <= 250 else 'Small' if rank <= 500 else 'Micro'


def parse(page):
    """One industry page -> (sector, [(symbol, name, market cap)], number of pages)."""
    crumb = {c: H.unescape(n).strip() for c, n in re.findall(r'href="/market/((?:IN\d+/)+)"[^>]*>\s*([^<]+?)\s*</a>', page)}
    sector = next((n for c, n in crumb.items() if c.count('/') == 2), '')
    heads = re.findall(r'<th data-tooltip="([^"]+)"', page)
    k = heads.index('Market Capitalization') if 'Market Capitalization' in heads else None
    rows = []
    for tr in re.findall(r'<tr data-row-company-id.*?</tr>', page, re.S):
        a = re.search(r'href="/company/([^/"]+)/[^"]*"[^>]*>\s*([^<]+?)\s*</a>', tr)
        if not a: continue
        td = [re.sub(r'<[^>]+>', '', x).strip().replace(',', '') for x in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)][2:]   # after S.No. and name
        try: m = float(td[k])
        except (TypeError, ValueError, IndexError): m = None
        rows.append((requests.utils.unquote(H.unescape(a[1])), H.unescape(a[2]), m))
    n = re.search(r'Showing page \d+ of (\d+)', page)
    return sector, rows, int(n[1]) if n else 1


def refresh():
    S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0'; t0 = time.time()

    def get(path):
        for i in range(5):
            if time.time() - t0 > MAX_MIN * 60: raise TimeoutError('industry pages took too long')
            try: r = S.get(URL + path, timeout=30)
            except requests.RequestException: r = None
            time.sleep(PAUSE)
            if r is not None and r.status_code == 200: return r.text
            time.sleep(15 * (i + 1))
        raise RuntimeError('no answer for ' + path)

    inds = dict(re.findall(r'href="(/market/(?:IN\d+/){4})"[^>]*>\s*([^<]+?)\s*</a>', get('/market/')))
    out, today = {}, str(pd.Timestamp.today().date())
    for path, name in inds.items():
        sector, rows, n = parse(get(path))
        for p in range(2, n + 1): rows += parse(get(f'{path}?page={p}'))[1]
        for s, nm, m in rows: out[s] = dict(symbol=s, name=nm, industry=H.unescape(name), sector=sector, mcap=m, date=today)
    return pd.DataFrame(out.values(), columns=COLS)


def add_known(C):
    """New listings the ratings already read (fund_app.csv) but the last refresh did not have."""
    try: F = pd.read_csv(core.paper_path('fund_app.csv'))
    except Exception: return C
    F = F[F['ind'].notna() & ~F['symbol'].isin(C['symbol'])]
    if not len(F): return C
    new = pd.DataFrame(dict(symbol=F['symbol'], name='', industry=F['ind'], sector='', mcap=F['mcap'], date=str(pd.Timestamp.today().date())))
    new['sector'] = new['industry'].map(C.drop_duplicates('industry').set_index('industry')['sector']).fillna('')
    return pd.concat([C, new], ignore_index=True)


def finish(C):
    C = C.sort_values(['mcap', 'symbol'], ascending=[False, True], na_position='last').reset_index(drop=True)
    for k in ('industry', 'sector', 'name'): C[k] = C[k].fillna('').astype(str).str.split().str.join(' ')
    C['size'] = [size_of(i + 1) if pd.notna(m) else '' for i, m in enumerate(C['mcap'])]
    return C[COLS]


def to_json(C):
    """Small file for the app: industry names once, then symbol -> [industry number, L/M/S/U (micro) or '']."""
    inds = sorted(C['industry'].unique()); ix = {x: i for i, x in enumerate(inds)}
    code = {'Large': 'L', 'Mid': 'M', 'Small': 'S', 'Micro': 'U'}
    s = {r.symbol: [ix[r.industry], code.get(r.size, '')] for r in C.itertuples()}
    try:      # BSE-only stocks: Screener lists the code, the app uses the ticker
        B = pd.read_csv(core.paper_path('universe_board.csv'), dtype=str)
        for t, b in zip(B['symbol'], B['bse_code'].fillna('').str.split('.').str[0]):
            if b in s and t not in s: s[t] = s[b]
    except Exception as e: core.log.warning('categories: BSE tickers: %s', e)
    return dict(date=str(C['date'].max()), ind=inds, s={k: v for k, v in s.items() if not k.isdigit()})


def main():
    old = pd.read_csv(CSV, dtype={'symbol': str}, keep_default_na=False, na_values={'mcap': ['']}) if os.path.exists(CSV) else None
    now = pd.Timestamp.today()
    age = (now - pd.to_datetime(old['date']).min()).days if old is not None and len(old) else 999
    C = old
    if 'refresh' in sys.argv or age >= 9 or (now.weekday() == 5 and age >= 5):
        try:
            new = refresh()
            if old is not None and len(new) < 0.9 * len(old): raise RuntimeError(f'only {len(new)} stocks, {len(old)} before')
            C = new
        except Exception as e: core.log.warning('categories: refresh failed, keeping the old list: %s', e)
    if C is None: return
    C = finish(add_known(C)); C.to_csv(CSV, index=False)
    json.dump(to_json(C), open(JS, 'w'), separators=(',', ':'), ensure_ascii=False)
    core.log.info('categories: %d stocks, %d industries, refreshed %s', len(C), C['industry'].nunique(), C['date'].min())


if __name__ == '__main__': main()
