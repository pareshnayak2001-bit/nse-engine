"""Shared code: config, data store, adjusted prices, features, the rule, fundamentals."""
import os, io, re, glob, math, json, time, zipfile, logging, datetime as dt
import urllib.request, urllib.error, urllib.parse
import numpy as np, pandas as pd, yaml

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'}
log = logging.getLogger('engine')

def cfg():
    c = yaml.safe_load(open(os.path.join(HERE, 'config.yaml')))
    d = c['data']['dir']; c['data']['path'] = d if os.path.isabs(d) else os.path.join(HERE, d)
    c['data']['start'] = (dt.date.today() - dt.timedelta(days=int(c['data'].get('history_days', 600)))).isoformat()
    for sub in ['raw', 'index', 'screener', 'state']: os.makedirs(os.path.join(c['data']['path'], sub), exist_ok=True)
    return c

def setup_logging(c, name):
    os.makedirs(os.path.join(c['data']['path'], 'logs'), exist_ok=True)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s',
                        handlers=[logging.FileHandler(os.path.join(c['data']['path'], 'logs', f'{name}.log')), logging.StreamHandler()])

def http_get(url, timeout=30, tries=4, backoff=5):
    for a in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(backoff * (a + 1) * (6 if e.code == 429 else 1))
        except Exception:
            time.sleep(backoff * (a + 1))
    raise RuntimeError(f'failed after {tries} tries: {url}')

# ───────────────────────── NSE bhavcopy (official archives) ─────────────────────────
NEW_FORMAT_FROM = dt.date(2024, 7, 8)
SERIES = {'EQ': 0, 'BE': 1, 'BZ': 2}

def bhav_url(d):
    if d >= NEW_FORMAT_FROM:
        return f'https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip'
    mon = d.strftime('%b').upper()
    return f'https://nsearchives.nseindia.com/content/historical/EQUITIES/{d:%Y}/{mon}/cm{d:%d}{mon}{d:%Y}bhav.csv.zip'

def parse_bhav_zip(raw, d):
    z = zipfile.ZipFile(io.BytesIO(raw)); x = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str)
    x.columns = [c.strip() for c in x.columns]
    if 'TckrSymb' in x.columns:
        x = x.rename(columns={'TckrSymb': 'SYMBOL', 'SctySrs': 'SERIES', 'ClsPric': 'CLOSE', 'PrvsClsgPric': 'PREVCLOSE', 'TtlTrfVal': 'TOTTRDVAL',
                              'HghPric': 'HIGH', 'LwPric': 'LOW', 'TtlTradgVol': 'TOTTRDQTY'})
    x = x[['SYMBOL', 'SERIES', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL', 'HIGH', 'LOW', 'TOTTRDQTY', 'ISIN']].copy()
    for c in ['SYMBOL', 'SERIES', 'ISIN']: x[c] = x[c].fillna('').str.strip()
    x = x[x['SERIES'].isin(SERIES) & ~x['ISIN'].str.startswith('INF') & ~x['SYMBOL'].str.contains(r'-RE\d*$', regex=True)]   # no ETFs/MF units/rights entitlements
    for c in ['CLOSE', 'PREVCLOSE', 'TOTTRDVAL', 'HIGH', 'LOW', 'TOTTRDQTY']: x[c] = pd.to_numeric(x[c], errors='coerce')
    x = x.assign(p=x['SERIES'].map(SERIES)).sort_values('p').drop_duplicates('SYMBOL')
    x.insert(0, 'date', pd.Timestamp(d))
    return x[['date', 'SYMBOL', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL', 'HIGH', 'LOW', 'TOTTRDQTY']]

def raw_path(c, d): return os.path.join(c['data']['path'], 'raw', f'{d:%Y%m%d}.csv.gz')
def none_path(c, d): return os.path.join(c['data']['path'], 'raw', f'{d:%Y%m%d}.none')

def symbol_changes(c):
    p = os.path.join(c['data']['path'], 'symbolchange.csv')
    if not os.path.exists(p) or time.time() - os.path.getmtime(p) > 7 * 86400:
        raw = http_get('https://nsearchives.nseindia.com/content/equities/symbolchange.csv')
        if raw: open(p, 'wb').write(raw)
    s = pd.read_csv(p, dtype=str, encoding='latin-1'); s.columns = [x.strip() for x in s.columns]
    s = s.rename(columns={s.columns[1]: 'old', s.columns[2]: 'new', s.columns[3]: 'eff'})
    s['old'] = s['old'].str.strip(); s['new'] = s['new'].str.strip()
    s['eff'] = pd.to_datetime(s['eff'].str.strip(), format='%d-%b-%Y', errors='coerce')
    return s.dropna(subset=['eff']).sort_values('eff')

def build_panel(c):
    """Split/bonus-adjusted closes (A) and traded value (TV, Rs) for every NSE equity traded in the last `history_days` (kept small so it runs in 1 GB RAM)."""
    cut = c['data']['start'].replace('-', '')
    files = [f for f in sorted(glob.glob(os.path.join(c['data']['path'], 'raw', '*.csv.gz'))) if os.path.basename(f)[:8] >= cut]
    L = pd.concat([pd.read_csv(f, parse_dates=['date'], usecols=['date', 'SYMBOL', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL'],
                               dtype={'SYMBOL': str, 'CLOSE': 'float32', 'PREVCLOSE': 'float32', 'TOTTRDVAL': 'float64'}) for f in files], ignore_index=True)
    for _, r in symbol_changes(c).iterrows():
        m = (L['SYMBOL'] == r['old']) & (L['date'] < r['eff'])
        if m.any(): L.loc[m, 'SYMBOL'] = r['new']
    L = L[~L['SYMBOL'].astype(str).str.contains(r'-RE\d*$', regex=True)]
    L = L.sort_values('date').drop_duplicates(['date', 'SYMBOL'], keep='last')
    C = L.pivot(index='date', columns='SYMBOL', values='CLOSE').sort_index()
    PC = L.pivot(index='date', columns='SYMBOL', values='PREVCLOSE').reindex_like(C)
    TV = L.pivot(index='date', columns='SYMBOL', values='TOTTRDVAL').reindex_like(C)
    f = corporate_factors(c, C)
    A = C * f.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    return A.where(A > 0), TV

RATIOS = np.array([1/2, 1/3, 1/4, 1/5, 1/10, 2/3, 2/5, 3/4, 1/6, 1/20, 3/5, 2, 3, 4, 5, 10])

def corporate_factors(c, C):
    """Split/bonus factors. NSE bhavcopies are unadjusted (PREVCLOSE too), so an overnight gap beyond the 20% price
    band is checked against Yahoo's split-adjusted series (exact factor, or 'real move'); stocks Yahoo lacks are
    snapped to the nearest standard ratio when the leftover move fits inside the band. Decisions are cached."""
    cp = state_path(c, 'corporate_actions.csv')
    known = pd.read_csv(cp, parse_dates=['date']) if os.path.exists(cp) else pd.DataFrame(columns=['date', 'symbol', 'gap', 'factor', 'source'])
    r = C / C.ffill(limit=5).shift(1)
    cand = r.where((r < 0.78) | (r > 1.6)).stack().dropna()
    seen = set(zip(pd.to_datetime(known['date']), known['symbol']))
    todo = [(d, s, g) for (d, s), g in cand.items() if (d, s) not in seen]
    if todo:
        syms = sorted({s for _, s, _ in todo}); yr = {}
        try:
            import yfinance as yf
            for i in range(0, len(syms), 100):
                part = [s + '.NS' for s in syms[i:i + 100]]
                y = yf.download(part, start=c['data']['start'], auto_adjust=True, progress=False, threads=True)
                if y is None or y.empty: continue
                cl = y['Close'] if isinstance(y.columns, pd.MultiIndex) else y[['Close']].rename(columns={'Close': part[0]})
                for k in cl.columns: yr[k[:-3]] = cl[k] / cl[k].ffill(limit=5).shift(1)
        except Exception as e:
            log.warning('yfinance check for corporate actions failed (%s); using standard-ratio snapping', e)
        rows = []
        for d, s, g in todo:
            m = yr[s].get(d, np.nan) if s in yr else np.nan
            if pd.notna(m) and m > 0:
                rows.append((d, s, g, g / m if abs(np.log(g / m)) > np.log(1.25) else 1.0, 'yahoo'))
            else:
                dd = np.abs(np.log(g) - np.log(RATIOS))
                rows.append((d, s, g, RATIOS[dd.argmin()] if dd.min() < np.log(1.2) else 1.0, 'ratio'))
        known = pd.concat([known, pd.DataFrame(rows, columns=known.columns)], ignore_index=True)
        known.to_csv(cp, index=False)
        log.info('corporate actions: checked %d new gap(s)', len(rows))
    f = pd.DataFrame(1.0, index=C.index, columns=C.columns); ev = {}
    for _, k in known[known['factor'] != 1.0].iterrows():
        if k['date'] in f.index and k['symbol'] in f.columns:
            f.at[k['date'], k['symbol']] = k['factor']
            if k['source'] != 'ratio': ev[(k['symbol'], k['date'])] = float(k['factor'])   # a guessed ratio is good enough for a chart, not for a book's share count
    # 30 Dec 2026: NSE's own split / bonus list (state/splits.csv) beats the price-gap guess, and catches small bonuses (1:4, 1:5) that never look like a gap
    for k in load_splits(c).itertuples():
        if k.symbol not in C.columns or str(k.purpose).startswith(PRICE_CHECK): continue
        x = C[k.symbol]; after = x.index[(x.index >= k.ex_date) & x.notna()]; before = x[x.index < k.ex_date].dropna()
        if not len(after) or not len(before): continue
        d = after[0]; left = float(x[d]) / float(before.iloc[-1]) / k.factor        # the day's real move once the split is taken out
        if not 0.65 < left < 1.5:
            log.warning('%s: NSE lists "%s" for %s but the price does not fit (%.2f -> %.2f); ignored', k.symbol, k.purpose, k.ex_date.date(), before.iloc[-1], x[d]); BAD.add((k.symbol, k.ex_date)); continue
        f.at[d, k.symbol] = k.factor; ev[(k.symbol, d)] = float(k.factor)
    EVENTS.clear(); AS_OF['day'] = C.index[-1]
    for (s, d), v in sorted(ev.items()): EVENTS.setdefault(s, []).append((d, v))
    return f

# ───────────────────────── splits and bonuses (30 Dec 2026: BOSCHLTD 1 share -> 20 left the books with the old share count) ─────────────────────────
EVENTS = {}                       # {symbol: [(first trading day on the new price, price factor)]}, filled by corporate_factors
BAD = set()                       # listed by NSE but the price never moved (withdrawn, wrong entry): nobody uses these
PRICE_CHECK = 'price check'       # purpose text of an event NSE's list did not have but the price history shows (Yahoo)
EQUITY_SERIES = {'EQ', 'BE', 'BZ', 'SM', 'ST', 'SZ'}

def split_factor_of(purpose):
    """Price factor of an NSE corporate-action text: 'BONUS 3:1' -> 0.25, 'FVSPLT FRM RS 10 TO RS 2' -> 0.2, anything else -> None."""
    p = re.sub(r'\s+', ' ', str(purpose).upper()); out = 1.0
    if re.search(r'NCRPS|PREF|DEB|NCD|DVR', p): return None         # a bonus of another security leaves the share count alone
    for a, b in re.findall(r'BONUS[^0-9]{0,12}(\d+)\s*:\s*(\d+)', p): out *= int(b) / (int(a) + int(b))
    m = re.search(r'(?:FV ?SPL|SPLIT)\D*(\d+(?:\.\d+)?)\D+?TO\D*(\d+(?:\.\d+)?)', p)
    if m and float(m[1]) > 0 and float(m[2]) > 0: out *= float(m[2]) / float(m[1])
    return out if abs(out - 1) > 1e-9 else None

def parse_bc(raw):
    """Splits and bonuses in one day's NSE 'PR' zip (its bc*.csv lists that day's and the next week's ex-dates)."""
    z = zipfile.ZipFile(io.BytesIO(raw)); n = [x for x in z.namelist() if re.match(r'bc\d+\.csv$', os.path.basename(x), re.I)]
    if not n: return None
    x = pd.read_csv(io.BytesIO(z.read(n[0])), dtype=str).fillna(''); x.columns = [k.strip().upper() for k in x.columns]
    for k in x: x[k] = x[k].str.strip()
    x = x[x['SERIES'].isin(EQUITY_SERIES)].drop_duplicates(['SYMBOL', 'EX_DT', 'PURPOSE'])
    iso = pd.to_datetime(x['EX_DT'], format='%Y-%m-%d', errors='coerce')           # NSE wrote dd/mm/yyyy until mid-2026
    x = x.assign(factor=x['PURPOSE'].map(split_factor_of), ex_date=iso.fillna(pd.to_datetime(x['EX_DT'], format='%d/%m/%Y', errors='coerce'))).dropna(subset=['factor', 'ex_date'])
    return pd.DataFrame([{'symbol': s, 'ex_date': d, 'factor': g['factor'].prod(), 'purpose': ' + '.join(sorted(g['PURPOSE']))}
                         for (s, d), g in x.groupby(['SYMBOL', 'ex_date'])], columns=SPLIT_COLS)

SPLIT_COLS = ['symbol', 'ex_date', 'factor', 'purpose']
def load_splits(c=None):
    p = paper_path('splits.csv')
    S = pd.read_csv(p, parse_dates=['ex_date']) if os.path.exists(p) else pd.DataFrame(columns=SPLIT_COLS)
    if c is not None and len(S):                                     # follow renamed symbols, like the price files
        for _, r in symbol_changes(c).iterrows():
            m = (S['symbol'] == r['old']) & (S['ex_date'] < r['eff'])
            if m.any(): S.loc[m, 'symbol'] = r['new']
    return S

def save_splits(S):
    S = S.drop_duplicates(['symbol', 'ex_date'], keep='last').sort_values(['ex_date', 'symbol'])
    S.assign(ex_date=pd.to_datetime(S['ex_date']).dt.strftime('%Y-%m-%d'), factor=S['factor'].astype(float).round(8)).to_csv(paper_path('splits.csv'), index=False)

def merge_bc(S, B, d):
    """Add day d's list to the store. Dates after d are taken from this newest list only, so a postponed split does not stay behind."""
    return pd.concat([S[pd.to_datetime(S['ex_date']) <= pd.Timestamp(d)], B], ignore_index=True).drop_duplicates(['symbol', 'ex_date'], keep='last')

def adj_price(sym, since, price, until=None):
    """A price paid on day `since`, restated for the splits / bonuses that came after it (up to day `until`), so it compares with today's price."""
    if price is None or pd.isna(price): return price
    p = paper_path('splits.csv'); k = os.path.getmtime(p) if os.path.exists(p) else None
    if _ADJ.get('at') != k: _ADJ.update(at=k, m={s: list(zip(g['ex_date'], g['factor'])) for s, g in load_splits().groupby('symbol')})
    a = pd.to_datetime(since, errors='coerce'); b = pd.Timestamp(until) if until is not None else AS_OF.get('day', pd.Timestamp.now())
    if pd.isna(a): return price
    for d, v in _ADJ['m'].get(sym, []):
        if a < d <= b and (sym, d) not in BAD: price = float(price) * v
    return price
_ADJ = {}
AS_OF = {}                        # {'day': last day of the loaded prices}: a split that starts tomorrow does not touch today's numbers

def adjust_position(ps, sym, t):
    """Swing paper books (tight setups, NITIN 9): restate one open position for splits since it was bought. Each event is applied once."""
    for d, v in EVENTS.get(sym, []):
        ds = str(d.date())
        if not str(ps['date']) < ds <= str(pd.Timestamp(t).date()) or ds in ps.get('splits', []): continue
        for k in ('qty', 'qty0'):
            if k in ps: ps[k] = int(round(ps[k] / v))
        for k in ('entry', 'stop', 'stop0', 'r', 'peak', 'last'):
            if ps.get(k) is not None: ps[k] = ps[k] * v
        ps.setdefault('splits', []).append(ds); log.info('%s: %s split / bonus applied to the open position', sym, ds)

# ───────────────────────── NSE daily index closes ─────────────────────────
IDX = {'nifty 50': 'NIFTY50', 'nifty 500': 'NIFTY500', 'nifty200 momentum 30': 'MOM30'}

def index_path(c): return os.path.join(c['data']['path'], 'index', 'index.csv')

def load_index(c):
    p = index_path(c)
    return pd.read_csv(p, index_col=0, parse_dates=True) if os.path.exists(p) else pd.DataFrame(columns=list(IDX.values()))

def parse_index_file(raw, d):
    x = pd.read_csv(io.BytesIO(raw)); x.columns = [k.strip() for k in x.columns]
    close = [k for k in x.columns if k.lower().startswith('closing')][0]; out = {}
    for _, r in x.iterrows():
        k = str(r[x.columns[0]]).strip().lower()
        if k in IDX: out[IDX[k]] = pd.to_numeric(r[close], errors='coerce')
    return out

# ───────────────────────── features and the rule ─────────────────────────
def features(A, TV, I):
    Cf = A.ffill(limit=5); r = Cf.pct_change(fill_method=None); F = {'C': Cf, 'TV': TV}
    for k, n in [('r6m', 126), ('r12m', 252)]: F[k] = Cf / Cf.shift(n) - 1
    F['vol'] = r.rolling(252, min_periods=200).std() * math.sqrt(252)
    F['dma50'] = Cf.rolling(50, min_periods=45).mean(); F['dma200'] = Cf.rolling(200, min_periods=180).mean()
    F['hi52'] = Cf.rolling(252, min_periods=200).max()
    F['adv'] = TV.rolling(20, min_periods=15).median()
    F['n'] = Cf.notna().rolling(260, min_periods=1).sum()
    # 30 Dec 2026 (POWER 8, paper): price vs the average price paid over the last year (value-weighted), i.e. how far today's holders are in profit
    F['vwap'] = Cf / ((Cf * TV).rolling(252, min_periods=200).sum() / TV.where(Cf.notna()).rolling(252, min_periods=200).sum())
    n50 = I['NIFTY50'].reindex(Cf.index).ffill()
    F['nifty'] = n50; F['nifty_dma200'] = n50.rolling(200, min_periods=180).mean()
    # market breadth: % of the 500 most-traded stocks (>= 200 days of prices, price >= 20) above their 200-day average
    top = F['adv'].where((F['n'] >= 200) & (Cf >= 20)).rank(axis=1, ascending=False) <= 500
    F['br200'] = 100 * ((Cf > F['dma200']) & top).sum(axis=1) / top.sum(axis=1).replace(0, np.nan)
    return F

def z(s): s = s.replace([np.inf, -np.inf], np.nan); return (s - s.mean()) / s.std()

def size_ranks(F, t, c, p=None):
    """Size rank on day t (1 = most traded, 20-day median traded value) among the stocks a portfolio may rank: price floor
    (rule.min_price, or the portfolio's own min_price), a year of prices, liquidity floor."""
    R = c['rule']; p = p or {}; rfloor = p.get('size_rank_floor_cr', p.get('min_turnover_cr', R['min_turnover_cr']))      # size ranks can be taken among a wider set (e.g. >= Rs 1 Cr), then the floor applied
    el = (F['C'].loc[t] >= p.get('min_price', R['min_price'])) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (F['adv'].loc[t] >= rfloor * 1e7)
    return F['adv'].loc[t][el].rank(ascending=False, method='first')

def momentum_scores(F, t, c, p=None):
    """p = one entry of config 'portfolios' (optional): its own liquidity floor and size bucket
    (size_rank [lo, hi] = rank by 20-day median traded value among eligible stocks; 1-100 ~ large, 101-250 ~ mid, 251-500 ~ small)."""
    R = c['rule']; p = p or {}
    floor = p.get('min_turnover_cr', R['min_turnover_cr'])
    base = (F['C'].loc[t] >= p.get('min_price', R['min_price'])) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna()
    rk = size_ranks(F, t, c, p); el = pd.Series(F['C'].columns.isin(rk.index), index=F['C'].columns)
    if p.get('size_rank'):
        lo, hi = p['size_rank']; el = el & el.index.isin(rk[(rk >= lo) & (rk <= hi)].index)
    el = el & (F['adv'].loc[t] >= floor * 1e7)
    v = F['vol'].loc[t][el]; C = F['C'].loc[t][el]
    s = (z(F['r6m'].loc[t][el] / v) + z(F['r12m'].loc[t][el] / v)) / 2       # NSE Momentum Index method
    ok = (C > F['dma200'].loc[t][el]) & (F['dma50'].loc[t][el] > F['dma200'].loc[t][el]) \
        & (C >= R['near_high'] * F['hi52'].loc[t][el]) & (v <= v.quantile(R['max_vol_quantile']))
    if p.get('rank') == 'holders_profit':                                    # POWER 8: momentum rank + holders-in-profit rank, both within the whole size range
        s = s.rank(pct=True) + F['vwap'].loc[t][el].rank(pct=True)
    s = s.where(ok).dropna()
    if p.get('rank') == 'vote3':                                             # VOTE 10 (paper): average rank of momentum, holders in profit and the ranking model
        import vote3; s = vote3.scores(F, t, s, rk)
    if p.get('ipo_min_days'):
        s = pd.concat([s, ipo_scores(F, t, c, p, base & (F['adv'].loc[t] >= floor * 1e7))])
    return s.sort_values(ascending=False)

def bse_young(c, index):
    """18 Dec 2026 (PARESH chose: NSE Ltd + other BSE-only stocks in the NEW LISTINGS 10 paper book): young BSE-only listings from the
    stored BSE bhavcopies (bse_watch.py), as extra columns for the NSE panel. Only stocks first traded after the BSE store's 5th
    day (so they really are new listings), price >= 50, >= Rs 10 Cr/day median. Returns (closes, traded value Rs, {symbol: isin})
    on `index`, or None. A symbol that clashes with an NSE one gets '-BSE'."""
    import bse_watch
    try: bse_watch.fetch(c)          # today's BSE bhavcopy (the BSE-only tab step runs later in the evening job)
    except Exception as e: log.warning('BSE fetch failed, using stored days: %s', e)
    P = bse_watch.panel(c)
    if P is None: return None
    Ab, TVb, meta = P
    first = Ab.apply(lambda x: x.first_valid_index())
    young = first[first > Ab.index[min(5, len(Ab) - 1)]].index
    adv = TVb[young].iloc[-20:].median(); last = Ab[young].ffill(limit=5).iloc[-1]
    ok = [k for k in young if last.get(k, 0) >= 50 and adv.get(k, 0) >= 1e8]
    if not ok: return None
    names = {}
    for k in ok:
        sym = meta.at[k, 'sym'] if isinstance(meta.at[k, 'sym'], str) and meta.at[k, 'sym'].strip() else str(k)
        names[k] = sym.strip()
    Cb = Ab[ok].rename(columns=names).reindex(index); Tb = TVb[ok].rename(columns=names).reindex(index)
    return Cb, Tb, {names[k]: str(meta.at[k, 'isin']) for k in ok}

def weekly_supertrend_close(C, period=10, mult=3.0):
    """Weekly SuperTrend from closes only (BSE-only stocks: the BSE store keeps no daily high/low), same rules as weekly_supertrend."""
    C = C.ffill(limit=5); d = C.index; wk = d.to_period('W-FRI'); last = pd.Series(d, index=d).groupby(wk).max()
    Wc = C.groupby(wk).last(); Wh = C.groupby(wk).max(); Wl = C.groupby(wk).min()
    if d[-1].weekday() != 4: Wc, Wh, Wl, last = Wc.iloc[:-1], Wh.iloc[:-1], Wl.iloc[:-1], last.iloc[:-1]
    pc = Wc.shift(1)
    tr = np.fmax(np.fmax((Wh - Wl).to_numpy(), (Wh - pc).abs().to_numpy()), (Wl - pc).abs().to_numpy())
    atr = pd.DataFrame(tr, index=Wc.index, columns=Wc.columns).ewm(alpha=1 / period, adjust=False, min_periods=period).mean().to_numpy()
    hl2 = ((Wh + Wl) / 2).to_numpy(); wc = Wc.to_numpy(); ub0, lb0 = hl2 + mult * atr, hl2 - mult * atr
    n, m = wc.shape
    if n == 0: return {}
    fu, fl = ub0[0].copy(), lb0[0].copy(); up = np.ones(m, bool)
    for w in range(1, n):
        pcw = wc[w - 1]
        fu = np.where(np.isnan(fu) | (ub0[w] < fu) | (pcw > fu), ub0[w], fu)
        fl = np.where(np.isnan(fl) | (lb0[w] > fl) | (pcw < fl), lb0[w], fl)
        nu = np.where(up, ~(wc[w] < fl), wc[w] > fu)
        up = np.where(np.isnan(wc[w]) | np.isnan(atr[w]), up, nu)
    we = last.iloc[-1].date()
    return {s: {'up': bool(up[i]), 'level': float(fl[i] if up[i] else fu[i]), 'week_end': we} for i, s in enumerate(Wc.columns) if not np.isnan(atr[-1][i])}

def new_listing_scores(F, t, c, p):
    """🆕 NEW LISTINGS 10 (17 Dec 2026, PARESH: "NSE Ltd gave me 45%, get such shares in our logic"; backtest/newlist_bt.py):
    ONLY young listings, min_age..249 trading days since listing (before MID 10 / GROWTH 10 can hold them), all sizes.
    Score = return since day 5 after listing (max 6 months) / volatility since listing. Filters: price >= 50, liquidity floor
    (default Rs 10 Cr/day), above its 50-day (or since-listing) average, within 25% of the high since listing, not above the
    regular stocks' 90% volatility cut, return > 0; strong=True also needs close above the listing-day close and within 10%
    of the high since listing. NSE only."""
    R = c['rule']; C = F['C']; d = C.index.get_loc(t); floor = p.get('min_turnover_cr', 10)
    if 'nl_first' not in F:
        nn = C.notna().to_numpy(); first = nn.argmax(axis=0); first = np.where(nn.any(axis=0), first, len(C))
        F['nl_first'] = pd.Series(first, index=C.columns)
        r = C.pct_change(fill_method=None)
        F['nl_vol'] = r.rolling(252, min_periods=20).std() * math.sqrt(252)
        F['nl_hi'] = C.rolling(252, min_periods=1).max(); F['nl_ma'] = C.rolling(50, min_periods=15).mean()
    first = F['nl_first']; age = d - first
    ct = C.loc[t]; adv = F['adv'].loc[t]; vs = F['nl_vol'].loc[t]
    el = (first > 5) & (age >= int(p.get('min_age', 21))) & (age < 250) & (ct >= R['min_price']) & (adv >= floor * 1e7) & vs.notna()
    if not el.any(): return pd.Series(dtype=float)
    base = (C.loc[t] >= R['min_price']) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (adv >= floor * 1e7)
    vcut = F['vol'].loc[t][base].quantile(R['max_vol_quantile'])
    out = {}
    for s in el[el].index:
        j = C.columns.get_loc(s); f0 = int(first[s]); k0 = max(min(f0 + 5, d - 15), d - 126)
        p0 = C.iat[k0, j]; ret = ct[s] / p0 - 1 if p0 and p0 > 0 else np.nan
        ok = np.isfinite(ret) and ret > 0 and ct[s] > F['nl_ma'].at[t, s] and ct[s] >= R['near_high'] * F['nl_hi'].at[t, s] and vs[s] <= vcut
        if ok and p.get('strong'): ok = ct[s] > C.iat[f0, j] and ct[s] >= 0.9 * F['nl_hi'].at[t, s]
        if ok: out[s] = ret / vs[s]
    return pd.Series(out, dtype=float).sort_values(ascending=False)

def ipo_scores(F, t, c, p, regular):
    """Recent listings (ipo_min_days..249 trading days old) that the 1-year rule can't score yet (29 Nov 2026, PARESH; backtest/ipo_bt.py).
    Score = return since listing (from day 5, max 6 months) / volatility since listing, put on the regular stocks' 6m z scale.
    Same filters: price, liquidity floor, size rank (ranked together with regular stocks), above 50-day average (min 20 days),
    within 25% of the high since listing, not above the regular 90% volatility cut."""
    R = c['rule']; C = F['C']; d = C.index.get_loc(t); floor = p.get('min_turnover_cr', R['min_turnover_cr'])
    if 'first' not in F:
        nn = C.notna().to_numpy(); first = nn.argmax(axis=0); first = np.where(nn.any(axis=0), first, len(C))
        F['first'] = pd.Series(first, index=C.columns)
        r = C.pct_change(fill_method=None)
        F['vol_short'] = r.rolling(252, min_periods=40).std() * math.sqrt(252)
        F['hi_since'] = C.rolling(252, min_periods=1).max(); F['ma_short'] = C.rolling(50, min_periods=20).mean()
    first = F['first']; age = d - first
    ct = C.loc[t]; adv = F['adv'].loc[t]; vs = F['vol_short'].loc[t]
    el = (first > 5) & (age >= p['ipo_min_days']) & (age < 250) & (ct >= R['min_price']) & (adv >= floor * 1e7) & vs.notna()
    if not el.any(): return pd.Series(dtype=float)
    idx = el[el].index; k0 = np.maximum(np.minimum(first[idx].to_numpy() + 5, d - 20), d - 126)
    base_px = C.to_numpy()[k0, [C.columns.get_loc(x) for x in idx]]
    ret = pd.Series(ct[idx].to_numpy() / base_px - 1, index=idx); v = vs[idx]
    vcut = F['vol'].loc[t][regular].quantile(R['max_vol_quantile'])
    ok = ret.notna() & (ct[idx] > F['ma_short'].loc[t][idx]) & (ct[idx] >= R['near_high'] * F['hi_since'].loc[t][idx]) & (v <= vcut)
    if p.get('size_rank'):
        lo, hi = p['size_rank']; rk = pd.concat([adv[regular], adv[idx]]).rank(ascending=False, method='first')
        ok = ok & rk[idx].between(lo, hi)
    x6 = (F['r6m'].loc[t] / F['vol'].loc[t])[regular]
    return ((ret / v - x6.mean()) / x6.std())[ok]

def exposure(F, t, c, p=None):
    """Share of capital in stocks. Market rule per portfolio (config 'regime', else rule.regime):
    nifty200_half = NIFTY 50 below its 200-DMA -> 50%; breadth200_40 = under 40% of the 500 most-traded stocks above
    their 200-DMA -> 50% (2015-2026 backtest: MID 10 kept its return and the biggest fall shrank from -36% to -29%); none = 100%."""
    reg = (p or {}).get('regime', c['rule']['regime'])
    if reg == 'nifty200_half':
        a, b = F['nifty'].loc[t], F['nifty_dma200'].loc[t]
        return 1.0 if (pd.isna(b) or a > b) else 0.5
    if reg == 'breadth200_40':
        v = F['br200'].loc[t]
        return 1.0 if (pd.isna(v) or v >= 40) else 0.5
    if reg == 'breadth200_twostep':   # 29 Nov 2026 test (with the rest in gold): 22.9%/yr vs 21.1%, same -29% worst fall, better in both halves
        v = F['br200'].loc[t]
        e = 1.0 if (pd.isna(v) or v >= 40) else 0.5 if v >= 25 else 0.0
        return 0.0 if crash_on(F, t, p) else e
    return 0.0 if crash_on(F, t, p) else 1.0

def crash_on(F, t, p=None):
    """17 Dec 2026 (PARESH chose; backtest/r17_long.py + combo17_bt.py): crash rule. When NIFTY 50 has fallen >= `fall` (7%) over
    `days` (5) trading days at any close in the last `out_days` (20) sessions, the book holds no stocks (all in gold).
    MID 10 2005-now 21.2%/yr vs 20.7, worst fall -29% vs -47% (2008 -7% vs -31%); 50/50 mix 2017-now with the cash-flow skip
    37.8% vs 35.2%, better in both halves."""
    cr = (p or {}).get('crash_rule')
    if not cr: return False
    n = F['nifty'].loc[:t].dropna()
    k = int(cr.get('days', 5)); w = int(cr.get('out_days', 20)) + 1
    if len(n) < k + w: return False
    f = (n / n.shift(k) - 1).iloc[-w:]
    return bool((f <= -float(cr.get('fall', 0.07))).any())

def op_cash(cf, sym, asof):
    """Yearly cash from operations usable on `asof` (year-end + 92 days) from a Screener cash-flow table. Where Screener differs from the
    company's own filed accounts, state/cfo_fix.csv (symbol, year as 'Mar 2026', cfo in Rs Cr, source link) wins (1 Jan 2027, PARESH: DIACABS)."""
    cols = list(cf.columns); v = _row(cf, cols, 'Cash from Operating')
    p = os.path.join(HERE, 'state', 'cfo_fix.csv')
    if os.path.exists(p):
        fx = pd.read_csv(p)
        for r in fx[fx['symbol'] == sym].itertuples():
            if r.year in cols: v[r.year] = float(r.cfo)
    avail = pd.Series([pd.Timestamp(int(k[-4:]), MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92) for k in cols], index=cols)
    return v[(avail <= pd.Timestamp(asof)).to_numpy() & v.notna().to_numpy()]

def cfo_negative(c, sym, asof):
    """17 Dec 2026 (PARESH chose; backtest/r17_fund.py): latest annual cash from operations usable on `asof` (year-end + 92 days)
    is negative. GROWTH 10 does not BUY such a stock: 38.2%/yr vs 36.1, both halves better. None = no data (not skipped)."""
    from bs4 import BeautifulSoup
    html = _screener_page(c, sym)
    if not html: return None
    cf = _table(BeautifulSoup(html, 'lxml'), 'cash-flow')
    if cf is None or cf.empty: return None
    v = op_cash(cf, sym, asof)
    if v.empty: return None
    return bool(v.iloc[-1] < 0)

def weak_cash_debt(c, sym, asof):
    """1 Jan 2027 (PARESH chose after SBC fell 40% in 3 days; backtest/risky/): operations used up cash (last year, or last 3 years
    added up) AND debt above equity (or net worth gone), from yearly accounts usable on `asof` (year-end + 92 days). MID 10 does not
    BUY such a stock: 33.3%/yr vs 32.2, worst fall about the same; only 12 shares decided it, so treat it as free, not as a gain.
    Lenders and brokers are exempt (borrowing is their business). Returns the reason, '' = fine, None = accounts missing (not skipped)."""
    from bs4 import BeautifulSoup
    html = _screener_page(c, sym)
    if not html: return None
    q = quality_from_html(html, asof)
    if not q: return None
    if q['fin'] or '/market/IN05/' in html: return ''        # IN05 = Screener's Financial Services (brokers report 'Sales', so q['fin'] misses them)
    cf = _table(BeautifulSoup(html, 'lxml'), 'cash-flow')
    if cf is None or cf.empty or pd.isna(q['de']): return None
    v = op_cash(cf, sym, asof).tail(3)
    if v.empty: return None
    last, total = v.iloc[-1] < 0, len(v) == 3 and v.sum() < 0
    if not (last or total) or 0 <= q['de'] <= 1: return ''
    return ('weak cash and high debt: operations used ₹%.0f Cr %s, ' % ((-v.iloc[-1], 'last year') if last else (-v.sum(), 'over 3 years'))
            + ('net worth below zero' if q['de'] < 0 else 'debt %.1f times equity' % q['de']))

_gold = {}
def gold_price(t, sym='GOLDBEES'):
    """Close of the gold ETF on or before day t (yfinance; NSE bhavcopy files here leave ETFs out). None if not available."""
    if sym not in _gold:
        try:
            import yfinance as yf
            y = yf.download(sym + '.NS', period='3mo', auto_adjust=False, progress=False)['Close'].squeeze().dropna()
            y.index = pd.to_datetime(y.index).tz_localize(None); _gold[sym] = y
        except Exception as e:
            log.warning('gold price %s failed: %s', sym, e); _gold[sym] = pd.Series(dtype=float, index=pd.DatetimeIndex([]))   # an empty list with dates, so a Yahoo outage can't stop a rebalance
    y = _gold[sym]; y = y[y.index <= pd.Timestamp(t)]
    return float(y.iloc[-1]) if len(y) else None

def pick(ranked, held, c, fscore=None, p=None, block=(), tax_keep=()):
    """Apply the optional Piotroski filter (only where fundamentals exist), then top-N with the keep-rank buffer.
    A portfolio entry may set its own top_n / keep_rank. `block`: stocks not to BUY (holdings are kept); the next-ranked comes up."""
    R = dict(c['rule']); R.update({k: v for k, v in (p or {}).items() if k in ('top_n', 'keep_rank')})
    if fscore is not None and R.get('piotroski_min', 0):
        f = fscore.reindex(ranked.index)
        ranked = ranked[f.isna() | (f >= R['piotroski_min'])]
    names = list(ranked.index); zone = set(names[:R['keep_rank']])
    keep = [s for s in held if s in zone] + [s for s in held if s not in zone and s in tax_keep]   # tax_keep: see run_monthly tax_hold_days
    return (keep + [s for s in names if s not in keep and s not in block])[:R['top_n']], ranked

# ───────────────────────── Quality blend (quality10 backtest, variant E) ─────────────────────────
def quality_from_html(html, asof):
    """Point-in-time annual quality figures from a Screener page: the last fiscal year usable on `asof` (year-end + 92 days).
    Returns dict roce, roe, de, np_cagr3, sales_cagr3, fin (bank/financial) or {}."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, 'lxml')
    pl, bs, ra = (_table(s, k) for k in ['profit-loss', 'balance-sheet', 'ratios'])
    if pl is None or pl.empty: return {}
    cols = list(pl.columns)
    bank = _row(pl, cols, 'Revenue').notna().any() and not _row(pl, cols, 'Sales').notna().any()
    m = re.search(r'title="Broad Sector">([^<]*)<', html)
    d = pd.DataFrame({'sales': _row(pl, cols, 'Sales', 'Revenue'), 'np': _row(pl, cols, 'Net Profit'), 'eqcap': _row(bs, cols, 'Equity Capital'),
                      'reserves': _row(bs, cols, 'Reserves'), 'borrow': _row(bs, cols, 'Borrowings', 'Borrowing'), 'roce': _row(ra, cols, 'ROCE')})
    d['avail'] = [pd.Timestamp(int(k[-4:]), MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92) for k in cols]
    d = d.dropna(subset=['np']).sort_values('avail').reset_index(drop=True)
    eq = d['eqcap'] + d['reserves']; prev = lambda x, k=1: x.shift(k)
    d['roe'] = 100 * d['np'] / ((eq + prev(eq).fillna(eq)) / 2)
    d['de'] = d['borrow'] / eq
    g = lambda x: np.where((x > 0) & (prev(x, 3) > 0), (x / prev(x, 3)) ** (1 / 3) - 1, np.nan)
    d['np_cagr3'] = g(d['np']); d['sales_cagr3'] = g(d['sales'])
    d = d[d['avail'] <= pd.Timestamp(asof)]
    if d.empty: return {}
    a = d.iloc[-1]
    return {'roce': float(a['roce']) if pd.notna(a['roce']) else float(a['roe']), 'roe': float(a['roe']), 'de': float(a['de']),
            'np_cagr3': float(a['np_cagr3']), 'sales_cagr3': float(a['sales_cagr3']),
            'fin': bool(bank or (m and m.group(1).strip() == 'Financial Services'))}

def quality_table(c, syms, asof, fetch_top=0, max_age_days=90):
    """Quality figures for `syms`; fetches missing/stale Screener pages for the first `fetch_top` symbols."""
    out = {}
    for i, s in enumerate(syms):
        p = screener_path(c, s)
        if i < fetch_top and (not os.path.exists(p) or time.time() - os.path.getmtime(p) > max_age_days * 86400):
            try: _screener_page(c, s, max_age_days=max_age_days)
            except Exception as e: log.warning('screener fetch %s: %s', s, e)
        if os.path.exists(p):
            try:
                q = quality_from_html(open(p, encoding='utf-8', errors='replace').read(), asof)
                if q: out[s] = q
            except Exception as e: log.warning('quality parse failed for %s: %s', s, e)
    return pd.DataFrame(out).T if out else pd.DataFrame(columns=['roce', 'roe', 'de', 'np_cagr3', 'sales_cagr3', 'fin'])

def blend_quality(c, ranked, asof, p):
    """Re-rank the Calm Trend list: (1-w) x momentum percentile + w x quality percentile (quality = mean percentile of
    ROCE (ROE for financials), low D/E (skipped for financials), 3y profit CAGR, 3y sales CAGR; no data = 0.5)."""
    if ranked.empty: return ranked, pd.DataFrame()
    w = float(p.get('quality_weight', 0.4))
    Q = quality_table(c, list(ranked.index), asof, fetch_top=int(p.get('fundamentals_top_k', 120)))
    Q = Q.reindex(ranked.index)
    fin = Q['fin'].fillna(False).astype(bool)
    num = lambda k: pd.to_numeric(Q[k], errors='coerce')
    parts = [num('roce').rank(pct=True), (-num('de')).where(~fin).rank(pct=True), num('np_cagr3').rank(pct=True), num('sales_cagr3').rank(pct=True)]
    q = pd.concat(parts, axis=1).mean(axis=1).fillna(0.5)
    score = (1 - w) * ranked.rank(pct=True) + w * q.rank(pct=True)
    return score.sort_values(ascending=False), Q

def growth_series(c, sym, max_age_days=6):
    """TTM EPS and TTM sales history from Screener's chart data (public, no login), each point dated when the result was
    published. Returns {'eps': [(date, v)], 'sales': [(date, v)]} (empty lists if unknown). Cached in data/screener."""
    cp = os.path.join(c['data']['path'], 'screener', sym + '.growth.json')
    fresh = False
    if os.path.exists(cp):
        try: old = json.load(open(cp))
        except Exception: old = {}
        fresh = time.time() - os.path.getmtime(cp) <= (max_age_days if old.get('eps') else 0.5) * 86400   # an empty answer is asked again the next day
    if not fresh:
        out = {'eps': [], 'sales': []}
        try:
            html = _screener_page(c, sym)
            m = re.search(r'data-company-id="(\d+)"', html)
            if m:
                for key, q, metric in [('eps', 'Price+to+Earning-Median+PE-EPS', 'EPS'), ('sales', 'Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales', 'Sales')]:
                    for cflag in ['&consolidated=true', '']:   # '' = standalone; Screener answers consolidated=false with an empty list (2 Jan 2027)
                        time.sleep(c['data'].get('screener_gap_seconds', 8))
                        try: j = json.loads(http_get(f'https://www.screener.in/api/company/{m.group(1)}/chart/?q={q}&days=1825{cflag}', tries=3, backoff=20) or b'{}')
                        except Exception: j = {}
                        for d in j.get('datasets', []):
                            if d.get('metric') == metric or (key == 'sales' and d.get('metric') not in ('Market Cap to Sales',) and 'Median' not in str(d.get('label', ''))):
                                v = [[x[0], float(x[1])] for x in d.get('values', []) if x[1] is not None]
                                if v and not out[key]: out[key] = v
                        if out[key]: break
        except Exception as e: log.warning('growth data %s: %s', sym, e)
        os.makedirs(os.path.dirname(cp), exist_ok=True); json.dump(out, open(cp, 'w'))
    try: return json.load(open(cp))
    except Exception: return {'eps': [], 'sales': []}

def yoy_growth(series, asof, lag_days=7):
    """Latest value known by asof (7-day lag) vs the value about a year earlier; None if unknown or the base is not positive."""
    if not series: return None
    t = pd.Timestamp(asof) - pd.Timedelta(days=lag_days)
    pts = [(pd.Timestamp(d), v) for d, v in series if pd.Timestamp(d) <= t]
    if not pts or (t - pts[-1][0]).days > 200: return None
    d1, v1 = pts[-1]; prev = [(d, v) for d, v in pts if d <= d1 - pd.Timedelta(days=330)]
    if not prev or (d1 - prev[-1][0]).days > 420 or prev[-1][1] <= 0: return None
    return v1 / prev[-1][1] - 1

def growth_first(c, ranked, asof, p):
    """GROWTH 10 / 20 paper portfolios (6 Dec 2026, PARESH; backtest/growth_bt.py): among the top `growth_pool` (50) of the
    momentum list, stocks with TTM EPS up >= growth_eps (50%) and TTM sales up >= growth_sales (30%) vs a year earlier go
    first (in momentum order), then the rest of the list. 2018-now: 32.7%/yr vs MID 10 28.8%, but 2018-20 weaker on the
    survivorship-safe test, so paper only."""
    if ranked.empty: return ranked, pd.DataFrame()
    pool = list(ranked.index[:int(p.get('growth_pool', 50))]); rows = {}
    for s in pool:
        g = growth_series(c, s); rows[s] = {'eps_g': yoy_growth(g.get('eps'), asof), 'sales_g': yoy_growth(g.get('sales'), asof)}
    if p.get('growth_check_quarters'):   # 6 Dec 2026 (PARESH): the latest 4 quarters must agree (TTM EPS up vs the 4 quarters a year
        import fund_app                    # earlier); GREAVESCOT showed +50% on the chart but -24% and a loss quarter in its results
        for s in pool:
            try: rows[s]['q_eps_g'] = fund_app.parse(_screener_page(c, s)).get('eps_g')
            except Exception as e: log.warning('quarter EPS check %s: %s', s, e); rows[s]['q_eps_g'] = None
    G = pd.DataFrame(rows).T
    qok = lambda s: not p.get('growth_check_quarters') or rows[s].get('q_eps_g') is None or rows[s]['q_eps_g'] > 0
    ok = lambda s: (rows[s]['eps_g'] or -9) >= float(p.get('growth_eps', 0.5)) and (rows[s]['sales_g'] or -9) >= float(p.get('growth_sales', 0.3)) and qok(s)
    first = [s for s in pool if ok(s)]
    order = first + [s for s in ranked.index if s not in first]
    log.info('[%s] growth first: %d of top %d are strong growers: %s', p.get('id'), len(first), len(pool), ', '.join(first[:15]))
    if p.get('growth_check_quarters'):
        out_ = [s for s in pool if s not in first and (rows[s]['eps_g'] or -9) >= float(p.get('growth_eps', 0.5)) and (rows[s]['sales_g'] or -9) >= float(p.get('growth_sales', 0.3))]
        if out_: log.info('[%s] not counted as growers (latest 4 quarters disagree): %s', p.get('id'), ', '.join(f"{s} ({rows[s]['q_eps_g']:+.0f}%)" for s in out_))
    return pd.Series(np.arange(len(order), 0, -1, dtype=float), index=order), G

# ───────────────────────── Screener fundamentals (public pages, no login) ─────────────────────────
MON = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}

def _num(x):
    try: return float(str(x).replace(',', '').replace('%', '').strip())
    except ValueError: return np.nan

def _table(soup, sid):
    sec = soup.find('section', id=sid)
    if sec is None or sec.find('table') is None: return None
    df = pd.read_html(io.StringIO(str(sec.find('table'))))[0]
    df.iloc[:, 0] = df.iloc[:, 0].astype(str).str.replace('\xa0', ' ').str.replace('+', '').str.strip()
    df = df.set_index(df.columns[0]); keep = {}
    for col in df.columns:
        m = re.match(r'^([A-Z][a-z]{2}) (\d{4})(\s*\(S\))?$', re.sub(r'\s+', ' ', str(col)).strip())
        if m and m.group(1) in MON: keep.setdefault(f'{m.group(1)} {m.group(2)}', col)
    out = df[list(keep.values())].map(_num); out.columns = list(keep); return out

def _row(df, cols, *names):
    if df is not None:
        for n in names:
            for r in df.index:
                if str(r).lower().startswith(n.lower()): return df.loc[r].reindex(cols)
    return pd.Series(np.nan, index=cols)

def fscore_from_html(html, asof):
    """8-point Piotroski F-score from the latest fiscal year usable on `asof` (year-end + 92 days)."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, 'lxml')
    pl, bs, cf = (_table(s, k) for k in ['profit-loss', 'balance-sheet', 'cash-flow'])
    if pl is None or pl.empty: return np.nan
    cols = list(pl.columns)
    d = pd.DataFrame({'sales': _row(pl, cols, 'Sales', 'Revenue'), 'np': _row(pl, cols, 'Net Profit'), 'opm': _row(pl, cols, 'OPM', 'Financing Margin'),
                      'eqcap': _row(bs, cols, 'Equity Capital'), 'borrow': _row(bs, cols, 'Borrowings', 'Borrowing'),
                      'ta': _row(bs, cols, 'Total Assets'), 'cfo': _row(cf, cols, 'Cash from Operating')})
    d['avail'] = [pd.Timestamp(int(k[-4:]), MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92) for k in cols]
    d = d[d['avail'] <= pd.Timestamp(asof)].dropna(subset=['np'])
    if len(d) < 2: return np.nan
    a, b = d.iloc[-1], d.iloc[-2]
    roa = lambda r: r['np'] / r['ta'] if r['ta'] else np.nan
    lev = lambda r: (r['borrow'] if pd.notna(r['borrow']) else 0) / r['ta'] if r['ta'] else np.nan
    tr = lambda r: r['sales'] / r['ta'] if r['ta'] else np.nan
    return float(sum([a['np'] > 0, a['cfo'] > 0, roa(a) > roa(b), a['cfo'] > a['np'], lev(a) <= lev(b),
                      a['eqcap'] <= b['eqcap'] * 1.001, a['opm'] > b['opm'], tr(a) > tr(b)]))

def screener_path(c, sym): return os.path.join(c['data']['path'], 'screener', sym + '.html')

def fscores(c, syms, asof):
    out = {}
    for s in syms:
        p = screener_path(c, s)
        if os.path.exists(p):
            try: out[s] = fscore_from_html(open(p, encoding='utf-8', errors='replace').read(), asof)
            except Exception as e: log.warning('fscore parse failed for %s: %s', s, e)
    return pd.Series(out, dtype=float)

def state_path(c, name): return os.path.join(c['data']['path'], 'state', name)   # cache-only state (rebuildable)

def paper_file(p, name):
    """Per-portfolio file names: the main portfolio keeps the original names, others get a suffix."""
    if p.get('id', 'main') == 'main': return name
    stem, ext = os.path.splitext(name); return f"{stem}_{p['id']}{ext}"

def paper_path(name):
    """Paper-portfolio state that must persist: kept in the repo's state/ folder and committed after each run."""
    os.makedirs(os.path.join(HERE, 'state'), exist_ok=True); return os.path.join(HERE, 'state', name)

# ───────────────────────── info columns: TTM EPS streak and PE vs 5-year median (Screener chart data) ─────────────────────────
_BSE_IDS = None
def _bse_id(sym):
    """BSE code of a BSE-only board stock (universe_board.csv bse_code), else None."""
    global _BSE_IDS
    if _BSE_IDS is None:
        _BSE_IDS = {}
        try:
            b = pd.read_csv(paper_path('universe_board.csv'), dtype=str)
            if 'bse_code' in b:
                _BSE_IDS = {r.symbol: r.bse_code.split('.')[0] for r in b.itertuples() if isinstance(r.bse_code, str) and r.bse_code.strip()}
        except Exception: pass
    return _BSE_IDS.get(sym)

def _screener_page(c, sym, max_age_days=30, url_id=None, fetch=True):
    """url_id: Screener's id when it is not the NSE symbol (BSE-only stocks use their BSE code, e.g. NSE Ltd = 544937; looked up
    from the board when not given). fetch=False: only what is already saved, no download."""
    url_id = url_id or _bse_id(sym)
    p = screener_path(c, sym)
    if fetch and (not os.path.exists(p) or time.time() - os.path.getmtime(p) > max_age_days * 86400):
        q = urllib.parse.quote(str(url_id or sym), safe='')
        for url in [f'https://www.screener.in/company/{q}/consolidated/', f'https://www.screener.in/company/{q}/']:
            time.sleep(c['data'].get('screener_gap_seconds', 8))
            try: raw = http_get(url, tries=3, backoff=20)
            except RuntimeError: raw = None
            if raw and raw.count(b'<td') > 60: open(p, 'wb').write(raw); break
    return open(p, encoding='utf-8', errors='replace').read() if os.path.exists(p) else ''

def pe_eps_info(c, sym, fetch=True):
    """Returns {'eps_up4': 'Yes'/'No'/'', 'eps_streak': n, 'pe': x, 'pe_median5y': y} from Screener's chart data (5 years).
    TTM EPS points carry the date each result was published, so this is what was known at the time.
    fetch=False: only what is already saved, no download."""
    cp = os.path.join(c['data']['path'], 'screener', sym + '.chart.json')
    if not fetch and not os.path.exists(cp): return {}
    if fetch and (not os.path.exists(cp) or time.time() - os.path.getmtime(cp) > 6 * 86400):
        html = _screener_page(c, sym)
        m = re.search(r'data-company-id="(\d+)"', html)
        if not m: return {}
        j = None
        for cflag in ['&consolidated=true', '']:   # '' = standalone; Screener answers consolidated=false with an empty list (2 Jan 2027)
            time.sleep(c['data'].get('screener_gap_seconds', 8))
            try:
                raw = http_get(f'https://www.screener.in/api/company/{m.group(1)}/chart/?q=Price+to+Earning-Median+PE-EPS&days=1825{cflag}', tries=3, backoff=20)
                j = json.loads(raw) if raw else None
            except Exception: j = None
            if any(d.get('values') for d in (j or {}).get('datasets', [])): break
        if not j: return {}
        json.dump(j, open(cp, 'w'))
    j = json.load(open(cp)); out = {}
    for d in j.get('datasets', []):
        v = [x for x in d.get('values', []) if x[1] is not None]
        if d.get('metric') == 'EPS' and v:
            e = [float(x[1]) for x in v]; e = [x for i, x in enumerate(e) if i == 0 or x != e[i - 1]]   # drop repeated (unchanged) points
            n = 0
            for i in range(len(e) - 1, 0, -1):
                if e[i] > e[i - 1]: n += 1
                else: break
            out['eps_streak'] = n; out['eps_up4'] = 'Yes' if n >= 4 else 'No'
        elif d.get('metric') == 'Price to Earning' and v: out['pe'] = float(v[-1][1])
        elif 'Median' in str(d.get('label', '')) and v: out['pe_median5y'] = float(v[-1][1])
    return out


def fii_dii_info(c, sym, fetch=True):
    """Latest FII / DII holding from Screener's quarterly shareholding table, with change vs last quarter and vs a year ago.
    Returns {'fii': '20.4% (+0.2 / +1.0)', 'dii': ...} (strings for the sheet) or {}."""
    html = _screener_page(c, sym, fetch=fetch)
    i = html.find('id="quarterly-shp"')
    if i < 0: return {}
    t = html[i:html.find('</table>', i)]; out = {}
    for row in re.findall(r'<tr[^>]*>([\s\S]*?)</tr>', t):
        cells = [re.sub(r'<[^>]+>', '', x).replace('&nbsp;', ' ').strip() for x in re.findall(r'<td[^>]*>([\s\S]*?)</td>', row)]
        if len(cells) < 2: continue
        lab = cells[0].replace('+', '').strip().lower()
        key = 'fii' if lab.startswith('fii') else ('dii' if lab.startswith('dii') else None)
        if not key: continue
        v = [_num(x.replace('%', '')) for x in cells[1:]]
        v = [x for x in v if x is not None and x == x]
        if not v: continue
        f = lambda b: '—' if b is None else f'{v[-1] - b:+.1f}'
        out[key] = f'{v[-1]:.1f}% ({f(v[-2] if len(v) > 1 else None)} / {f(v[-5] if len(v) > 4 else None)})'
    return out


_WST = {}
def weekly_supertrend(c, period=10, mult=3.0):
    """Weekly SuperTrend(period, mult) on split-adjusted NSE High/Low/Close (Wilder ATR, TradingView method), last COMPLETED week only
    (the current week counts once its Friday close is in; after a Friday holiday the week counts from the next run).
    Returns {symbol: {'up': bool, 'level': SuperTrend line, 'week_end': date of that week's last close}}."""
    key = (tuple(sorted(glob.glob(os.path.join(c['data']['path'], 'raw', '*.csv.gz')))[-3:]), period, mult)   # 1 Jan 2027: read the prices once per evening, not once per book
    if key not in _WST:
        X = build_ohlv(c, cal_days=int(c['data'].get('history_days', 600)))
        _WST.clear(); _WST[key] = weekly_supertrend_frames(X['Close'], X['High'], X['Low'], period, mult)
    return dict(_WST[key])

def weekly_supertrend_frames(C, Hh, Ll, period=10, mult=3.0):
    """weekly_supertrend on daily Close/High/Low frames already loaded (same rules, same output)."""
    C, Hh, Ll = C.ffill(limit=5), Hh.ffill(limit=5), Ll.ffill(limit=5)
    d = C.index; wk = d.to_period('W-FRI'); last = pd.Series(d, index=d).groupby(wk).max()
    Wc, Wh, Wl = C.groupby(wk).last(), Hh.groupby(wk).max(), Ll.groupby(wk).min()
    if d[-1].weekday() != 4: Wc, Wh, Wl, last = Wc.iloc[:-1], Wh.iloc[:-1], Wl.iloc[:-1], last.iloc[:-1]
    pc = Wc.shift(1)
    tr = np.fmax(np.fmax((Wh - Wl).to_numpy(), (Wh - pc).abs().to_numpy()), (Wl - pc).abs().to_numpy())
    atr = pd.DataFrame(tr, index=Wc.index, columns=Wc.columns).ewm(alpha=1 / period, adjust=False, min_periods=period).mean().to_numpy()
    hl2 = ((Wh + Wl) / 2).to_numpy(); wc = Wc.to_numpy(); ub0, lb0 = hl2 + mult * atr, hl2 - mult * atr
    n, m = wc.shape; fu, fl = ub0[0].copy(), lb0[0].copy(); up = np.ones(m, bool)
    for w in range(1, n):
        pcw = wc[w - 1]
        fu = np.where(np.isnan(fu) | (ub0[w] < fu) | (pcw > fu), ub0[w], fu)
        fl = np.where(np.isnan(fl) | (lb0[w] > fl) | (pcw < fl), lb0[w], fl)
        nu = np.where(up, ~(wc[w] < fl), wc[w] > fu)
        up = np.where(np.isnan(wc[w]) | np.isnan(atr[w]), up, nu)
    we = last.iloc[-1].date()
    return {s: {'up': bool(up[i]), 'level': float(fl[i] if up[i] else fu[i]), 'week_end': we} for i, s in enumerate(Wc.columns) if not np.isnan(atr[-1][i])}

def build_ohlv(c, cal_days=230):
    """Split/bonus-adjusted daily High, Low, Close and Volume (shares) for the last `cal_days` calendar days."""
    cut = (dt.date.today() - dt.timedelta(days=cal_days + 5)).strftime('%Y%m%d')
    files = [f for f in sorted(glob.glob(os.path.join(c['data']['path'], 'raw', '*.csv.gz'))) if os.path.basename(f)[:8] >= cut]
    L = pd.concat([pd.read_csv(f, parse_dates=['date']) for f in files], ignore_index=True)
    for _, r in symbol_changes(c).iterrows():
        m = (L['SYMBOL'] == r['old']) & (L['date'] < r['eff'])
        if m.any(): L.loc[m, 'SYMBOL'] = r['new']
    L = L.sort_values('date').drop_duplicates(['date', 'SYMBOL'], keep='last')
    P = {k: L.pivot(index='date', columns='SYMBOL', values=k).sort_index() for k in ['CLOSE', 'HIGH', 'LOW', 'TOTTRDQTY', 'OPEN'] if k in L}
    f = corporate_factors(c, P['CLOSE'])
    adj = f.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    out = {'Close': P['CLOSE'] * adj}
    if 'HIGH' in P: out['High'] = P['HIGH'] * adj.reindex_like(P['HIGH'])
    if 'LOW' in P: out['Low'] = P['LOW'] * adj.reindex_like(P['LOW'])
    if 'TOTTRDQTY' in P: out['Volume'] = P['TOTTRDQTY'] / adj.reindex_like(P['TOTTRDQTY'])
    if 'OPEN' in P: out['Open'] = P['OPEN'] * adj.reindex_like(P['OPEN'])
    return out
