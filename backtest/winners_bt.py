"""WINNERS STUDY (PARESH 17 Dec 2026: "why some stocks run and some doesn't ... inspect each critical element").

Question: what did NSE stocks that DOUBLED within 12 months show 6 and 3 months before, and at the start of the run, that stocks
that didn't move did not show? Research only: never trades, never touches the live engine, paper books or sheets.

Design (point in time, no look-ahead):
  * Grid = every month-end from 2015-01 to 12 months before the last price day. Universe that day: 60-day median turnover >= Rs 1 Cr,
    close >= Rs 20, at least 240 prices in the last year. Prices are split/bonus adjusted, delisted stocks included (NSE bhavcopies).
  * Outcome: "doubled" = the 5-day average close reaches 2x the start close at any time in the next 252 sessions (one-day spikes don't
    count). "Didn't move" = it never got 1.2x. Also the 12-month return and "fell 40%".
  * Factors (each read as it was known that day):
      price/volume: 3/6/12-month return (RS), distance from 52-week high and low, up-day vs down-day turnover (50 days), turnover surge,
        volatility, distance from 200-DMA, liquidity, industry-group 6-month strength (Screener industry, today's map).
      quarterly (Screener charts, each point used 60 days after its date): TTM EPS growth YoY, its acceleration (vs one quarter ago),
        earnings surprise proxy (seasonal EPS change / its own past spread: free analyst estimates with history don't exist),
        loss-to-profit turnaround, TTM sales growth + acceleration, P/E and its 6-month change, quarterly OPM change YoY.
      yearly (Screener page, FY end + 60 days): ROCE and its change, OPM change, debt/equity and its change, operating cash flow vs
        profit, share-count change (dilution), profit growth.
      holdings (Screener shareholding, quarter end + 30 days): promoter, FII, DII levels and 1-year change, shareholder-count change.
      NOT AVAILABLE FREE WITH HISTORY: promoter pledge, mutual-fund holding separately (DII is the proxy), analyst estimates.
  * Edge test, per factor: each month rank stocks into fifths; doubling rate of the best fifth vs all stocks with data ("lift"),
    in 4 periods (2015-17, 2018-19, 2020-21, 2022-25) and every year, and again inside low/mid/high volatility thirds (so a factor that
    only means "volatile small stock" is caught). Winner vs non-mover medians at -6m, -3m and the start.
Outputs: backtest/results/winners_summary.md, winners_factors.csv, winners_episodes.csv
"""
import os, sys, time, json, re, urllib.parse, random
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
dates = A.index; cols = list(A.columns); nD, nS = A.shape
sb.log('prices', nD, 'days', nS, 'symbols', dates[0].date(), dates[-1].date())

# ---------- price / volume panels ----------
Cf = A.ffill(limit=5)
TVf = TV.where(TV > 0)
r1 = Cf.pct_change(fill_method=None)
PX = {
    'ret3m': Cf / Cf.shift(63) - 1, 'ret6m': Cf / Cf.shift(126) - 1, 'ret12m': Cf / Cf.shift(252) - 1,
    'off_high': Cf / Cf.rolling(252, min_periods=200).max(), 'off_low': Cf / Cf.rolling(252, min_periods=200).min(),
    'updown_vol': (TVf.where(r1 > 0, 0).rolling(50, min_periods=30).sum() / TVf.where(r1 < 0, 0).rolling(50, min_periods=30).sum().replace(0, np.nan)).clip(0, 20),
    'vol_surge': TVf.rolling(20, min_periods=15).mean() / TVf.rolling(120, min_periods=90).mean(),
    'volatility': r1.rolling(60, min_periods=40).std(),
    'vs_200dma': Cf / Cf.rolling(200, min_periods=180).mean(),
    'liquidity': TVf.rolling(60, min_periods=40).median(),
}
nobs = Cf.notna().rolling(252, min_periods=1).sum()
C5 = Cf.rolling(5, min_periods=3).mean()
fmax = C5.iloc[::-1].rolling(252, min_periods=1).max().iloc[::-1].shift(-1) / Cf
fmin = C5.iloc[::-1].rolling(252, min_periods=1).min().iloc[::-1].shift(-1) / Cf
f12 = Cf.ffill().shift(-252) / Cf

mk = pd.Series(range(nD), index=dates)
ME = [int(v) for v in mk.groupby([dates.year, dates.month]).max().values]
ME = [d for d in ME if dates[d] >= pd.Timestamp('2014-06-01')]
rows = []
for d in ME:
    ok = (PX['liquidity'].iloc[d] >= 1e7) & (Cf.iloc[d] >= 20) & (nobs.iloc[d] >= 240)
    syms = ok[ok].index
    if not len(syms): continue
    df = pd.DataFrame({'sym': syms, 'd': d, 'date': dates[d]})
    for k, P in PX.items(): df[k] = P.iloc[d].reindex(syms).to_numpy()
    has_fwd = d + 252 < nD
    for k, P in [('fmax', fmax), ('fmin', fmin), ('f12', f12)]:
        df[k] = P.iloc[d].reindex(syms).to_numpy() if has_fwd else np.nan
    rows.append(df)
PN = pd.concat(rows, ignore_index=True)
PN['mi'] = PN['d'].map({d: i for i, d in enumerate(ME)})
sb.log('panel rows', len(PN), 'month-ends', PN['d'].nunique())

# ---------- Screener pages + charts (cached in bt_data, filled over several runs) ----------
SD = os.path.join(sb.DATA, 'screener'); WD = os.path.join(sb.DATA, 'screener_w'); os.makedirs(SD, exist_ok=True); os.makedirs(WD, exist_ok=True)
GAP = float(os.environ.get('SCREENER_GAP', '3'))
def get(url):
    time.sleep(GAP)
    try: return core.http_get(url, tries=3, backoff=20)
    except Exception: return None
CHARTS = [('pe', 'Price+to+Earning-Median+PE-EPS'), ('sales', 'Market+Cap+to+Sales-Median+Market+Cap+to+Sales-Sales'),
          ('margin', 'GPM-OPM-NPM-Quarter+Sales')]
def fetch(sym):
    hp, wp = os.path.join(SD, sym + '.html'), os.path.join(WD, sym + '.json')
    saved = os.path.exists(hp); have_w = os.path.exists(wp)
    if (saved or os.path.exists(hp + '.none')) and have_w: return
    q = urllib.parse.quote(sym, safe=''); out = {}
    for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
        raw = get(url)
        if not raw: continue
        if not saved and raw.count(b'<td') > 60: open(hp, 'wb').write(raw); saved = True
        if not have_w and not out.get('EPS'):
            m = re.search(rb'data-company-id="(\d+)"', raw)
            if m:
                cid = m.group(1).decode()
                for key, qq in CHARTS:
                    r = get(f'https://www.screener.in/api/company/{cid}/chart/?q={qq}&days=4000&consolidated={cons}')
                    try: j = json.loads(r) if r else {}
                    except Exception: j = {}
                    for ds in j.get('datasets', []):
                        met = str(ds.get('metric') or ds.get('label') or '')
                        if met and met not in out:
                            out[met] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
        if saved and (have_w or out.get('EPS')): break
    if not saved: open(hp + '.none', 'w').write('none')
    if not have_w and out: json.dump(out, open(wp, 'w'))
    elif not have_w: open(wp + '.none', 'w').write('none')

want = sorted(set(PN.loc[PN['date'] >= pd.Timestamp('2015-01-01'), 'sym']))
random.Random(7).shuffle(want)          # random order, so a partly filled cache is still a fair sample
done = lambda s: (os.path.exists(os.path.join(SD, s + '.html')) or os.path.exists(os.path.join(SD, s + '.html.none'))) and \
                 (os.path.exists(os.path.join(WD, s + '.json')) or os.path.exists(os.path.join(WD, s + '.json.none')))
todo = [s for s in want if not done(s)]
sb.log('symbols in universe', len(want), 'to download', len(todo))
deadline = t0 + 60 * float(os.environ.get('FETCH_MIN', '200'))
if todo and os.environ.get('NO_FETCH') != '1':
    with ThreadPoolExecutor(int(os.environ.get('THREADS', '2'))) as ex:
        for i, _ in enumerate(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo)):
            if i % 100 == 0: sb.log('fetched', i, f'{time.time()-t0:.0f}s')
sb.log('still missing', sum(not done(s) for s in want))

# ---------- quarterly chart series -> point-in-time values ----------
LAG = np.timedelta64(int(os.environ.get('LAG', '60')), 'D')
def series(v):
    if not v or len(v) < 2: return None
    d = np.array(pd.to_datetime([x[0] for x in v]).values.astype('datetime64[D]')); y = np.array([x[1] for x in v], float)
    o = np.argsort(d); d, y = d[o], y[o]
    keep = np.r_[True, np.diff(y) != 0]            # daily step series -> change points (one per quarter)
    return d[keep], y[keep]
CH = {}
for s in want:
    p = os.path.join(WD, s + '.json')
    if not os.path.exists(p): continue
    try: j = json.load(open(p))
    except Exception: continue
    g = {}
    for name, key in [('EPS', 'eps'), ('Sales', 'sales'), ('OPM', 'opm'), ('Quarter Sales', 'qsales')]:
        v = j.get(name)
        if v is None and key == 'sales':
            v = next((j[k] for k in j if 'Sales' in k and 'Median' not in k and 'Cap' not in k and k != 'Quarter Sales'), None)
        sr = series(v)
        if sr is not None: g[key] = sr
    if g: CH[s] = g
sb.log('chart data for', len(CH), 'of', len(want))

def at(sr, T, stale=260):
    """value known at dates T (array datetime64[D]) = last change point on or before T - LAG, if not stale."""
    d, y = sr; i = np.searchsorted(d, T - LAG, side='right') - 1
    out = np.where(i >= 0, y[np.clip(i, 0, None)], np.nan)
    age = (T - d[np.clip(i, 0, None)]).astype(float)
    return np.where((i >= 0) & (age <= stale), out, np.nan), i

def growth(sr, T, back=365):
    a, _ = at(sr, T); b, _ = at(sr, T - np.timedelta64(back, 'D'), stale=260 + back)
    return np.where(b > 0, a / b - 1, np.nan), a, b

QF = ['eps_growth', 'eps_accel', 'eps_surprise', 'turnaround', 'sales_growth', 'sales_accel', 'pe', 'pe_change_6m', 'opm_change_q']
for k in QF: PN[k] = np.nan
for s, idx in PN.groupby('sym').indices.items():
    g = CH.get(s)
    if not g: continue
    T = PN['date'].to_numpy()[idx].astype('datetime64[D]')
    px = PN.iloc[idx]['d'].map(lambda d: Cf.iat[d, Cf.columns.get_loc(s)]).to_numpy()
    if 'eps' in g:
        eg, ea, eb = growth(g['eps'], T)
        eg_prev, _, _ = growth(g['eps'], T - np.timedelta64(91, 'D'))
        PN.loc[PN.index[idx], 'eps_growth'] = np.clip(eg, -1, 5)
        PN.loc[PN.index[idx], 'eps_accel'] = np.clip(eg - eg_prev, -3, 3)
        PN.loc[PN.index[idx], 'turnaround'] = np.where(np.isnan(ea) | np.isnan(eb), np.nan, ((eb <= 0) & (ea > 0)).astype(float))
        # surprise proxy: latest quarterly change of TTM EPS (= this quarter minus same quarter last year) / spread of the last 8 changes
        d, y = g['eps']; dy = np.diff(y); dd = d[1:]
        sue = np.full(len(T), np.nan)
        for n, t in enumerate(T):
            i = np.searchsorted(dd, t - LAG, side='right') - 1
            if i >= 6 and (t - dd[i]).astype(float) <= 260:
                sd = np.std(dy[max(0, i - 8):i])
                if sd > 0: sue[n] = np.clip(dy[i] / sd, -5, 5)
        PN.loc[PN.index[idx], 'eps_surprise'] = sue
        pe = np.where(ea > 0, px / ea, np.nan)
        pe_old_eps, _ = at(g['eps'], T - np.timedelta64(182, 'D'))
        d_old = np.clip(PN.iloc[idx]['d'].to_numpy() - 126, 0, None)
        px_old = Cf.iloc[d_old, Cf.columns.get_loc(s)].to_numpy()
        pe_old = np.where(pe_old_eps > 0, px_old / pe_old_eps, np.nan)
        PN.loc[PN.index[idx], 'pe'] = np.clip(pe, 0, 300)
        PN.loc[PN.index[idx], 'pe_change_6m'] = np.clip(pe / pe_old - 1, -1, 5)
    if 'sales' in g:
        sg, _, _ = growth(g['sales'], T); sg_prev, _, _ = growth(g['sales'], T - np.timedelta64(91, 'D'))
        PN.loc[PN.index[idx], 'sales_growth'] = np.clip(sg, -1, 5); PN.loc[PN.index[idx], 'sales_accel'] = np.clip(sg - sg_prev, -3, 3)
    if 'opm' in g:
        a, _ = at(g['opm'], T); b, _ = at(g['opm'], T - np.timedelta64(365, 'D'), stale=625)
        PN.loc[PN.index[idx], 'opm_change_q'] = np.clip(a - b, -50, 50)
sb.log('quarterly factors done', f'{time.time()-t0:.0f}s')

# ---------- yearly records + shareholding + industry from the Screener page ----------
from bs4 import BeautifulSoup
def shp_table(soup, sid):
    div = soup.find(id=sid)
    if div is None or div.find('table') is None: return None
    df = pd.read_html(__import__('io').StringIO(str(div.find('table'))))[0]
    df.iloc[:, 0] = df.iloc[:, 0].astype(str).str.replace('\xa0', ' ').str.replace('+', '').str.strip()
    df = df.set_index(df.columns[0]); keep = {}
    for col in df.columns:
        m = re.match(r'^([A-Z][a-z]{2}) (\d{4})', re.sub(r'\s+', ' ', str(col)).strip())
        if m and m.group(1) in core.MON: keep.setdefault(f'{m.group(1)} {m.group(2)}', col)
    return df[list(keep.values())].map(core._num).set_axis(list(keep), axis=1)
def mend(k, days): return (pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=days)).to_datetime64()
ALAG = int(os.environ.get('ALAG', '60'))
def page(html):
    s = BeautifulSoup(html, 'lxml')
    pl, bs, cf, ra = (core._table(s, k) for k in ['profit-loss', 'balance-sheet', 'cash-flow', 'ratios'])
    out = {}
    if pl is not None and not pl.empty:
        cl = list(pl.columns)
        d = pd.DataFrame({'sales': core._row(pl, cl, 'Sales', 'Revenue'), 'np': core._row(pl, cl, 'Net Profit'), 'opm': core._row(pl, cl, 'OPM', 'Financing Margin'),
                          'eps': core._row(pl, cl, 'EPS'), 'eqcap': core._row(bs, cl, 'Equity Capital'), 'res': core._row(bs, cl, 'Reserves'),
                          'borrow': core._row(bs, cl, 'Borrowings', 'Borrowing'), 'cfo': core._row(cf, cl, 'Cash from Operating'), 'roce': core._row(ra, cl, 'ROCE')})
        bank = core._row(pl, cl, 'Revenue').notna().any() and not core._row(pl, cl, 'Sales').notna().any()
        eq = d['eqcap'] + d['res']
        d['roe'] = 100 * d['np'] / ((eq + eq.shift(1).fillna(eq)) / 2)
        if bank: d['roce'] = d['roe']
        else: d['roce'] = d['roce'].fillna(d['roe'])
        d['de'] = np.nan if bank else (d['borrow'].fillna(0) / eq).where(eq > 0, 5.0)
        sh = (d['np'] / d['eps']).where((d['eps'] > 0) & (d['np'] > 0))
        y = pd.DataFrame({'avail': [mend(k, ALAG) for k in cl]})
        y['roce'] = d['roce'].to_numpy(); y['roce_change'] = (d['roce'] - d['roce'].shift(1)).to_numpy()
        y['opm_change_y'] = (d['opm'] - d['opm'].shift(1)).to_numpy()
        y['debt_equity'] = d['de'].to_numpy(); y['debt_change'] = (d['de'] - d['de'].shift(1)).to_numpy()
        y['cfo_to_profit'] = (d['cfo'] / d['np']).where(d['np'] > 0).clip(-3, 3).to_numpy()
        y['cfo_positive'] = np.where(d['cfo'].isna(), np.nan, (d['cfo'] > 0).astype(float))
        y['dilution'] = (sh / sh.shift(1) - 1).clip(-0.5, 2).to_numpy()
        y['profit_growth_y'] = (d['np'] / d['np'].shift(1) - 1).where(d['np'].shift(1) > 0).clip(-1, 5).to_numpy()
        out['y'] = y.dropna(subset=['roce', 'opm_change_y', 'cfo_to_profit'], how='all').sort_values('avail')
    q = shp_table(s, 'quarterly-shp'); yy = shp_table(s, 'yearly-shp')
    tabs = [t for t in (yy, q) if t is not None and not t.empty]
    if tabs:
        rec = {}
        for t in tabs:
            for k in t.columns:
                r = {}
                for key, lab in [('prom', 'Promoters'), ('fii', 'FIIs'), ('dii', 'DIIs'), ('nsh', 'No. of Shareholders')]:
                    v = core._row(t, [k], lab).iloc[0]
                    if pd.notna(v): r[key] = v
                if r: rec[mend(k, 30)] = r
        out['h'] = pd.DataFrame.from_dict(rec, orient='index').sort_index()
    mk_ = {}
    for code, name in re.findall(r'<a[^>]*href="/market/((?:IN\d+/)*IN\d+)/?"[^>]*>\s*([^<]{2,80}?)\s*</a>', html):
        mk_.setdefault(code, re.sub(r'\s+', ' ', name).replace('&amp;', '&').strip())
    if mk_:
        deep = sorted(mk_, key=lambda k: k.count('IN'))
        lvl = [k for k in deep if k.count('IN') == 3] or deep
        out['ind'] = mk_[lvl[-1]]
    return out

YF = ['roce', 'roce_change', 'opm_change_y', 'debt_equity', 'debt_change', 'cfo_to_profit', 'cfo_positive', 'dilution', 'profit_growth_y']
HF = ['promoter', 'promoter_change_1y', 'fii', 'fii_change_1y', 'dii', 'dii_change_1y', 'shareholders_change_1y']
for k in YF + HF: PN[k] = np.nan
PN['industry'] = ''
npages = 0
for s, idx in PN.groupby('sym').indices.items():
    p = os.path.join(SD, s + '.html')
    if not os.path.exists(p): continue
    try: pg = page(open(p, encoding='utf-8', errors='replace').read())
    except Exception as ex_:
        sb.log('parse failed', s, str(ex_)[:80]); continue
    npages += 1
    T = PN['date'].to_numpy()[idx].astype('datetime64[D]'); ix = PN.index[idx]
    if 'ind' in pg: PN.loc[ix, 'industry'] = pg['ind']
    y = pg.get('y')
    if y is not None and len(y):
        av = y['avail'].to_numpy().astype('datetime64[D]'); i = np.searchsorted(av, T, side='right') - 1
        okk = (i >= 0) & ((T - av[np.clip(i, 0, None)]).astype(float) <= 450)
        for k in YF:
            v = y[k].to_numpy(float)[np.clip(i, 0, None)]; PN.loc[ix, k] = np.where(okk, v, np.nan)
    h = pg.get('h')
    if h is not None and len(h):
        av = h.index.to_numpy().astype('datetime64[D]')
        def hv(key, TT, stale=200):
            if key not in h: return np.full(len(TT), np.nan)
            col = h[key].to_numpy(float); i = np.searchsorted(av, TT, side='right') - 1
            return np.where((i >= 0) & ((TT - av[np.clip(i, 0, None)]).astype(float) <= stale), col[np.clip(i, 0, None)], np.nan)
        T1 = T - np.timedelta64(365, 'D')
        for key, lvl_, chg in [('prom', 'promoter', 'promoter_change_1y'), ('fii', 'fii', 'fii_change_1y'), ('dii', 'dii', 'dii_change_1y')]:
            a, b = hv(key, T), hv(key, T1, 300)
            PN.loc[ix, lvl_] = a; PN.loc[ix, chg] = a - b
        a, b = hv('nsh', T), hv('nsh', T1, 300)
        PN.loc[ix, 'shareholders_change_1y'] = np.clip(np.where(b > 0, a / b - 1, np.nan), -1, 5)
sb.log('pages parsed', npages, f'{time.time()-t0:.0f}s')

# industry-group 6-month strength (median 6M return of the group, ranked across groups that month; >= 4 stocks)
PN['group_strength'] = np.nan
g = PN[PN['industry'] != ''].groupby(['d', 'industry'])['ret6m'].agg(['median', 'count']).reset_index()
g = g[g['count'] >= 4]
g['gs'] = g.groupby('d')['median'].rank(pct=True)
PN = PN.merge(g[['d', 'industry', 'gs']], on=['d', 'industry'], how='left')
PN['group_strength'] = PN.pop('gs')

# ---------- analysis ----------
FACT = {  # name -> (label, group)
    'ret3m': ('3-month return', 'price'), 'ret6m': ('6-month return (RS)', 'price'), 'ret12m': ('12-month return (RS)', 'price'),
    'off_high': ('Close / 52-week high', 'price'), 'off_low': ('Close / 52-week low', 'price'),
    'updown_vol': ('Up-day vs down-day turnover, 50d', 'price'), 'vol_surge': ('Turnover 20d vs 120d', 'price'),
    'volatility': ('Daily volatility, 60d', 'price'), 'vs_200dma': ('Close / 200-DMA', 'price'), 'liquidity': ('Turnover (size proxy)', 'price'),
    'group_strength': ('Industry group 6M strength', 'price'),
    'eps_growth': ('TTM EPS growth YoY', 'quarterly'), 'eps_accel': ('EPS growth acceleration', 'quarterly'),
    'eps_surprise': ('Earnings surprise proxy', 'quarterly'), 'turnaround': ('Loss to profit (turnaround)', 'quarterly'),
    'sales_growth': ('TTM sales growth YoY', 'quarterly'), 'sales_accel': ('Sales growth acceleration', 'quarterly'),
    'pe': ('P/E (TTM)', 'quarterly'), 'pe_change_6m': ('P/E change over 6 months', 'quarterly'), 'opm_change_q': ('Quarterly OPM change YoY', 'quarterly'),
    'roce': ('ROCE (last year)', 'yearly'), 'roce_change': ('ROCE change', 'yearly'), 'opm_change_y': ('Yearly OPM change', 'yearly'),
    'debt_equity': ('Debt / equity', 'yearly'), 'debt_change': ('Debt / equity change', 'yearly'), 'cfo_to_profit': ('Operating cash flow / profit', 'yearly'),
    'cfo_positive': ('Operating cash flow > 0', 'yearly'), 'dilution': ('Share count change (dilution)', 'yearly'),
    'profit_growth_y': ('Yearly profit growth', 'yearly'),
    'promoter': ('Promoter holding', 'holdings'), 'promoter_change_1y': ('Promoter holding change 1y', 'holdings'),
    'fii': ('FII holding', 'holdings'), 'fii_change_1y': ('FII holding change 1y', 'holdings'), 'dii': ('DII (MF+insurers) holding', 'holdings'),
    'dii_change_1y': ('DII holding change 1y', 'holdings'), 'shareholders_change_1y': ('No. of shareholders change 1y', 'holdings'),
}
STUDY = PN[(PN['date'] >= pd.Timestamp('2015-01-01')) & PN['fmax'].notna()].copy()
STUDY['hit'] = (STUDY['fmax'] >= 2).astype(float)
STUDY['flat'] = (STUDY['fmax'] < 1.2).astype(float)
STUDY['crash'] = (STUDY['fmin'] <= 0.6).astype(float)
STUDY['yr'] = STUDY['date'].dt.year
PER = [('2015-17', 2015, 2017), ('2018-19', 2018, 2019), ('2020-21', 2020, 2021), ('2022-25', 2022, 2025)]
STUDY['per'] = ''
for n, a, b in PER: STUDY.loc[STUDY['yr'].between(a, b), 'per'] = n
STUDY['vt'] = STUDY.groupby('d')['volatility'].transform(lambda x: pd.qcut(x.rank(method='first'), 3, labels=False) if x.notna().sum() >= 9 else np.nan)
STUDY['st'] = STUDY.groupby('d')['liquidity'].transform(lambda x: pd.qcut(x.rank(method='first'), 3, labels=False) if x.notna().sum() >= 9 else np.nan)

def quint(df, k):
    r = df.groupby('d')[k].rank(pct=True)
    return np.ceil(r * 5).clip(1, 5)

res = []
for k, (lab, grp) in FACT.items():
    D = STUDY[STUDY[k].notna()].copy()
    if len(D) < 2000 or D['d'].nunique() < 24: res.append({'factor': k, 'label': lab, 'group': grp, 'rows': len(D)}); continue
    if k in ('turnaround', 'cfo_positive'):
        D['q'] = np.where(D[k] > 0.5, 5, 1)
    else:
        D['q'] = quint(D, k)
    base = D['hit'].mean(); r5, r1_ = D.loc[D['q'] == 5, 'hit'].mean(), D.loc[D['q'] == 1, 'hit'].mean()
    top = 5 if r5 >= r1_ else 1                     # the better end of this factor
    T_ = D[D['q'] == top]
    o = {'factor': k, 'label': lab, 'group': grp, 'rows': len(D), 'months': D['d'].nunique(), 'from': D['date'].min().strftime('%Y-%m'),
         'best_end': 'high' if top == 5 else 'low', 'base_rate': base, 'best_rate': T_['hit'].mean(), 'worst_rate': D.loc[D['q'] == (6 - top), 'hit'].mean(),
         'lift': T_['hit'].mean() / base if base else np.nan,
         'best_12m': T_['f12'].median(), 'all_12m': D['f12'].median(),
         'best_fall40': T_['crash'].mean(), 'all_fall40': D['crash'].mean(), 'best_flat': T_['flat'].mean(), 'all_flat': D['flat'].mean()}
    for n, _, _ in PER:
        P_ = D[D['per'] == n]
        o['lift_' + n] = (P_.loc[P_['q'] == top, 'hit'].mean() / P_['hit'].mean()) if len(P_) > 300 and P_['hit'].mean() > 0 else np.nan
    yl = []
    for y_, P_ in D.groupby('yr'):
        if len(P_) > 200 and P_['hit'].mean() > 0: yl.append(P_.loc[P_['q'] == top, 'hit'].mean() > P_['hit'].mean())
    o['years_better'] = f'{sum(yl)}/{len(yl)}'; o['years_frac'] = (sum(yl) / len(yl)) if yl else np.nan
    vl = []
    for v_, P_ in D[D['vt'].notna()].groupby('vt'):
        if P_['hit'].mean() > 0: vl.append(P_.loc[P_['q'] == top, 'hit'].mean() / P_['hit'].mean())
    o['lift_same_vol'] = np.nanmean(vl) if vl else np.nan
    o['lift_vol_terciles'] = '/'.join(f'{x:.2f}' for x in vl)
    sl = []
    for v_, P_ in D[D['st'].notna()].groupby('st'):
        if P_['hit'].mean() > 0: sl.append(P_.loc[P_['q'] == top, 'hit'].mean() / P_['hit'].mean())
    o['lift_same_size'] = np.nanmean(sl) if sl else np.nan
    res.append(o)
R = pd.DataFrame(res)
pcols = ['lift_' + n for n, _, _ in PER]
def verdict(r):
    if pd.isna(r.get('lift')): return 'too little data'
    pl = [r[c_] for c_ in pcols if pd.notna(r[c_])]
    if r['lift'] >= 1.3 and len(pl) >= 3 and min(pl) >= 1.1 and r['lift_same_vol'] >= 1.2 and r['lift_same_size'] >= 1.15 and r['years_frac'] >= 0.75: return 'EDGE'
    if r['lift'] >= 1.2 and len(pl) >= 3 and min(pl) >= 1.0 and r['lift_same_vol'] >= 1.1: return 'weak edge'
    return 'no edge'
R['verdict'] = R.apply(verdict, axis=1)
R['_o'] = R['verdict'].map({'EDGE': 0, 'weak edge': 1, 'no edge': 2}).fillna(3)
R = R.sort_values(['_o', 'lift'], ascending=[True, False]).drop(columns='_o')
R.to_csv(os.path.join(sb.RES, 'winners_factors.csv'), index=False, float_format='%.4f')

# winner episodes (first doubling start per stock, then 12 months skipped) vs non-mover episodes, factor medians at -6m/-3m/start
def episodes(mask):
    out = []
    for s, D in STUDY[mask].sort_values('d').groupby('sym'):
        last = -99
        for mi in D['mi']:
            if mi >= last + 12: out.append((s, mi)); last = mi
    return out
EW, EC = episodes(STUDY['hit'] == 1), episodes(STUDY['flat'] == 1)
key = PN.set_index(['sym', 'mi'])
def frame(ep, lag):
    ix = [(s, mi - lag) for s, mi in ep]
    return key.reindex(ix)
med = []
for k, (lab, grp) in FACT.items():
    o = {'factor': k, 'label': lab}
    for lag, tag in [(6, '-6m'), (3, '-3m'), (0, 'start')]:
        o['win ' + tag] = frame(EW, lag)[k].median(); o['flat ' + tag] = frame(EC, lag)[k].median()
    med.append(o)
M = pd.DataFrame(med)
W0 = frame(EW, 0).reset_index(); W0['date'] = [ME[mi] for mi in W0['mi']]; W0['date'] = dates[W0['date']]
W0['max_gain_12m'] = W0['fmax'] - 1
W0.drop(columns=['d', 'mi', 'fmin', 'f12', 'fmax'], errors='ignore').to_csv(os.path.join(sb.RES, 'winners_episodes.csv'), index=False, float_format='%.3f')

# ---------- report ----------
yrs = STUDY.groupby('yr').agg(stocks=('sym', 'nunique'), rate=('hit', 'mean'))
cov = {g_: R.loc[R['group'] == g_, 'rows'].max() for g_ in ['price', 'quarterly', 'yearly', 'holdings']}
L = [f'# What NSE stocks that doubled in 12 months had in common ({time.strftime("%d %b %Y")})', '',
     f'Study months {STUDY["date"].min():%b %Y} to {STUDY["date"].max():%b %Y} (start of the 12-month window). Universe each month: turnover >= Rs 1 Cr/day, price >= Rs 20. '
     f'{len(STUDY):,} stock-months, {STUDY["sym"].nunique():,} stocks, doubling rate {STUDY["hit"].mean():.1%} of stock-months. '
     f'Winner runs (first start per stock, then 12 months skipped): {len(EW):,}; non-mover runs: {len(EC):,}.',
     f'Data with history: prices {cov["price"]:,} rows; quarterly charts {len(CH):,} stocks ({cov["quarterly"]:,} rows); yearly/holdings pages {npages:,} stocks '
     f'({cov["yearly"]:,} / {cov["holdings"]:,} rows). Universe stocks {len(want):,}. Results used 60 days after quarter/year end, holdings 30 days.',
     'No free history: promoter pledge, mutual-fund holding on its own (DII used), analyst estimates (surprise = own-trend proxy). Prices start 2013 (bhavcopy cache), '
     'quarterly charts about Dec 2015, holdings mostly 2017+ (yearly) and the last 12 quarters.', '',
     '**How to read**: each month stocks are split into fifths by the factor. *best rate* = how often the better fifth doubled; *lift* = that / all stocks. '
     'Lift by period must hold in every period; *same-vol lift* repeats it inside low/mid/high volatility thirds, so "it is just a volatile small stock" '
     'does not count. EDGE = lift >= 1.3, every period >= 1.1, same-vol >= 1.2, same-size (turnover thirds) >= 1.15, better in >= 75% of years.', '',
     '| Factor | best end | rows | base | best | lift | ' + ' | '.join(n for n, _, _ in PER) + ' | same-vol | same-size | years | fell 40%: best vs all | verdict |',
     '|' + '---|' * (12 + len(PER) - 1)]
fmt = lambda x, p='.2f': '' if pd.isna(x) else format(x, p)
for _, r in R.iterrows():
    if pd.isna(r.get('lift')): L.append(f'| {r["label"]} | | {int(r["rows"]):,} | | | | ' + ' | ' * len(PER) + f' | | | | {r["verdict"]} |'); continue
    L.append(f'| {r["label"]} | {r["best_end"]} | {int(r["rows"]):,} | {r["base_rate"]:.1%} | {r["best_rate"]:.1%} | **{r["lift"]:.2f}** | '
             + ' | '.join(fmt(r[c_]) for c_ in pcols) + f' | {fmt(r["lift_same_vol"])} | {fmt(r["lift_same_size"])} | {r["years_better"]} | {r["best_fall40"]:.0%} vs {r["all_fall40"]:.0%} | {r["verdict"]} |')
L += ['', '## Winners vs stocks that did not move: median value 6 months before, 3 months before, and at the start', '',
      '| Factor | win -6m | flat -6m | win -3m | flat -3m | win start | flat start |', '|---|---|---|---|---|---|---|']
for _, r in M.iterrows():
    L.append(f'| {r["label"]} | ' + ' | '.join(fmt(r[c_], '.3g') for c_ in ['win -6m', 'flat -6m', 'win -3m', 'flat -3m', 'win start', 'flat start']) + ' |')
L += ['', '## Doubling rate by start year', '', '| Year | stocks | doubled |', '|---|---|---|'] + [f'| {y_} | {int(r["stocks"])} | {r["rate"]:.1%} |' for y_, r in yrs.iterrows()]
L += ['', f'Run time {(time.time()-t0)/60:.0f} min.']
open(os.path.join(sb.RES, 'winners_summary.md'), 'w').write('\n'.join(L))
sb.log('done', f'{time.time()-t0:.0f}s')
