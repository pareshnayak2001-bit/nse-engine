"""Quality breakout check (PARESH 10 Dec 2026, Skipper-type stocks: "these quality stocks ... breakout logic u can build which u think is best").
Event study, research only. Does NOT change MID 10 / GROWTH 10.

Question: when a stock with rising earnings and a de-rated P/E breaks out of a base on volume, did it beat NIFTY 500 over the next
3 / 6 / 12 months? And does waiting for the breakout add anything over simply holding the same quality stocks?

Data: NSE bhavcopies from 2013 (delisted stocks included), split/bonus adjusted. Screener chart data per stock for TTM EPS and P/E
(points dated when results were published; a 7-day extra lag is used, same as growth_bt.py). Events from 2018 (EPS history starts ~2017).
Entry = the close of the day AFTER the breakout (the alert comes after the close). Returns before tax and costs (a 0.3% round trip
is shown as a note). Stocks delisted later keep their last price.
Not testable point in time for free: FII/DII holding trend, order book, peer P/E. Those stay info-only tags in the live list.
"""
import os, sys, time, json, re, urllib.parse, threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb

t0 = time.time()
def load_yf():
    """Fallback when NSE's old bhavcopy archive refuses GitHub runners (10 Dec 2026: every pre-2024 file failed).
    yfinance daily prices (split-adjusted) for today's NSE symbols. Survivorship caveat: stocks delisted since are missing."""
    os.makedirs(sb.DATA, exist_ok=True); pk = os.path.join(sb.DATA, 'yf_prices.pkl')
    if os.path.exists(pk): return pd.read_pickle(pk)
    import yfinance as yf
    syms = sorted(json.load(open(os.path.join(HERE, '..', 'state', 'nse_symbols.json'))).keys())
    parts = {k: [] for k in ('Close', 'High', 'Low', 'Volume')}
    for i in range(0, len(syms), 150):
        ch = syms[i:i + 150]
        try: y = yf.download([s + '.NS' for s in ch], start='2016-01-01', auto_adjust=True, progress=False, group_by='column', threads=True)
        except Exception as e: sb.log('yf batch failed', i, e); continue
        for k in parts:
            if k in y: x = y[k].copy(); x.columns = [str(cc).replace('.NS', '') for cc in x.columns]; parts[k].append(x)
        sb.log('yf', i + len(ch), '/', len(syms))
    P = {k: pd.concat(v, axis=1).sort_index() for k, v in parts.items()}
    P = {k: v.loc[:, ~v.columns.duplicated()] for k, v in P.items()}
    ix = {}
    for t, k in [('^CRSLDX', 'NIFTY500'), ('^NSEI', 'NIFTY50')]:
        y = yf.download(t, start='2016-01-01', auto_adjust=True, progress=False)
        if y is not None and len(y): ix[k] = y['Close'].squeeze()
    P['I'] = pd.DataFrame(ix)
    pd.to_pickle(P, pk); return P

import glob as _g
if len(_g.glob(os.path.join(sb.DATA, 'raw', '*.csv.gz'))) > 2000:
    c, A, O, H, Lo, TV, I = sb.load(); SRC = 'NSE bhavcopies (delisted included)'
else:
    c = core.cfg(); P_ = load_yf(); A = P_['Close'].where(P_['Close'] > 0); A.index = pd.to_datetime(A.index).tz_localize(None)
    A = A.loc[:, A.notna().sum() > 260]
    H, Lo, V = [P_[k].reindex(columns=A.columns).set_axis(A.index) for k in ('High', 'Low', 'Volume')]
    TV = A * V; I = P_['I'].copy(); I.index = pd.to_datetime(I.index).tz_localize(None); I = I.reindex(A.index).ffill()
    SRC = 'yfinance (today\'s NSE symbols, delisted stocks missing)'
dates = A.index; nD = len(dates)
FROM = pd.Timestamp(os.environ.get('FROM', '2018-01-01'))
Cf = A.ffill(limit=5); Hf = H.ffill(limit=5).reindex_like(A).fillna(Cf); Lf = Lo.ffill(limit=5).reindex_like(A).fillna(Cf)
Cx = A.ffill()                                                   # exit price: last traded price, also for later-delisted stocks
adv = TV.rolling(20, min_periods=15).median()
liq = (adv >= 3e7) & (Cf >= 50)                                  # >= Rs 3 Cr a day, price >= 50
s200 = Cf.rolling(200, min_periods=180).mean()
vr = TV / TV.shift(1).rolling(50, min_periods=40).mean()         # day's traded value vs its 50-day average
hi252 = Hf.rolling(252, min_periods=200).max()
idx = I['NIFTY500'] if 'NIFTY500' in I and I['NIFTY500'].notna().mean() > .8 else I['NIFTY50']
idx = idx.ffill()
sb.log('loaded', A.shape, f'{time.time()-t0:.0f}s', 'index', idx.name)

# ── breakout events: first close above the prior L-day high (the base high), above the 200-day average, liquid ──
EV = {}
for L in (60, 120, 250):
    pv = Hf.shift(1).rolling(L, min_periods=int(L * .9)).max()
    lo = Lf.shift(1).rolling(L, min_periods=int(L * .9)).min()
    depth = 1 - lo / pv
    cross = (Cf > pv) & (Cf.shift(1) <= pv.shift(1))
    for vm in (1.5, 2.0):
        e = cross & (vr >= vm) & (Cf > s200) & liq & (depth <= .40)
        e = e.loc[dates >= FROM]
        st, dd = np.nonzero(e.to_numpy().T)
        rows = []; lastd = {}
        for j, d in sorted(zip(st, dd), key=lambda x: x[1]):
            s = A.columns[j]; d0 = e.index[d]; di = dates.get_loc(d0)
            if s in lastd and di - lastd[s] < 60: continue     # one event per stock per ~3 months
            lastd[s] = di
            rows.append((s, di, float(pv.iat[di, j]), float(depth.iat[di, j]), float(vr.iat[di, j])))
        EV[(L, vm)] = pd.DataFrame(rows, columns=['sym', 'di', 'pivot', 'depth', 'vr'])
        sb.log('events', L, vm, len(rows))

# monthly control sample: liquid, above the 200-day average, within 25% of the 52-week high (a "base near highs", no breakout needed)
me = sorted(set(int(v) for v in pd.Series(range(nD), index=dates).groupby([dates.year, dates.month]).max().values if dates[v] >= FROM))
ctrl = []
for di in me:
    ok = (liq.iloc[di] & (Cf.iloc[di] > s200.iloc[di]) & (Cf.iloc[di] >= .75 * hi252.iloc[di])).fillna(False)
    ctrl += [(s, di) for s in ok[ok].index]
CT = pd.DataFrame(ctrl, columns=['sym', 'di'])
sb.log('control samples', len(CT))

# ── Screener TTM EPS + P/E history for every stock that appears ──
U = sorted(set(EV[(120, 1.5)]['sym']) | set(EV[(60, 1.5)]['sym']) | set(EV[(250, 1.5)]['sym']) | set(CT['sym']))
GD = os.path.join(sb.DATA, 'screener_pe'); os.makedirs(GD, exist_ok=True)
GG = os.path.join(sb.DATA, 'screener_g')                         # growth_bt.py cache (EPS only) if this runner has it
GAP = float(os.environ.get('SCREENER_GAP', '2'))
def get(url):
    time.sleep(GAP)
    try: return core.http_get(url, tries=3, backoff=20)
    except Exception: return None
def fetch(sym):
    p = os.path.join(GD, sym + '.json')
    if os.path.exists(p): return
    out = {}; q = urllib.parse.quote(sym, safe='')
    for url, cons in [(f'https://www.screener.in/company/{q}/consolidated/', 'true'), (f'https://www.screener.in/company/{q}/', 'false')]:
        raw = get(url)
        if not raw: continue
        m = re.search(rb'data-company-id="(\d+)"', raw)
        if not m: continue
        r = get(f'https://www.screener.in/api/company/{m.group(1).decode()}/chart/?q=Price+to+Earning-Median+PE-EPS&days=4000&consolidated={cons}')
        try: j = json.loads(r) if r else {}
        except Exception: j = {}
        for ds in j.get('datasets', []):
            k = {'EPS': 'eps', 'Price to Earning': 'pe'}.get(str(ds.get('metric')))
            if k: out[k] = [[x[0], float(x[1])] for x in ds.get('values', []) if x[1] is not None]
        if out.get('eps'): break
    json.dump(out, open(p, 'w'))
todo = [s for s in U if not os.path.exists(os.path.join(GD, s + '.json'))]
sb.log('symbols', len(U), 'to download', len(todo))
deadline = time.time() + 60 * float(os.environ.get('FETCH_MIN', '170'))
with ThreadPoolExecutor(int(os.environ.get('THREADS', '2'))) as ex:
    for i, _ in enumerate(ex.map(lambda s: None if time.time() > deadline else fetch(s), todo)):
        if i % 200 == 0: sb.log('fetched', i, f'{time.time()-t0:.0f}s')
GS = {}
for s in U:
    p = os.path.join(GD, s + '.json')
    if not os.path.exists(p): continue
    j = json.load(open(p)); g = {}
    for k in ('eps', 'pe'):
        v = j.get(k) or []
        if len(v) >= 2: g[k] = (np.array(pd.to_datetime([x[0] for x in v]).values.astype('datetime64[D]')), np.array([x[1] for x in v]))
    if 'eps' in g: GS[s] = g
sb.log('EPS history for', len(GS), 'of', len(U))
LAG = np.timedelta64(7, 'D')

def at(s, k, t, back_days=0, max_age=200):
    g = GS.get(s, {}).get(k)
    if g is None: return np.nan
    dts, v = g; tt = np.datetime64(t, 'D') - LAG - np.timedelta64(back_days, 'D')
    i = np.searchsorted(dts, tt, side='right') - 1
    if i < 0 or (tt - dts[i]) > np.timedelta64(max_age, 'D'): return np.nan
    return v[i]

def tags(s, di):
    """Point-in-time quality tests on day index di. P/E = Screener P/E on the last point before the lag, moved with price since."""
    t = dates[di]
    e0, e1, e2 = at(s, 'eps', t), at(s, 'eps', t, 365), at(s, 'eps', t, 730)
    g1 = e0 / e1 - 1 if e1 and e1 > 0 and e0 == e0 else np.nan
    up2 = (e0 > e1 > e2 > 0) if all(x == x for x in (e0, e1, e2)) else False
    pe0, pe1 = at(s, 'pe', t, 0, 30), at(s, 'pe', t, 365, 30)
    peg = pe0 / (100 * g1) if pe0 == pe0 and g1 == g1 and g1 > 0 else np.nan
    der = pe0 / pe1 - 1 if pe0 == pe0 and pe1 == pe1 and pe1 > 0 and pe0 > 0 else np.nan
    eps_ok = (g1 == g1) and g1 >= .20 and e0 > 0
    cheap = (pe0 == pe0) and 0 < pe0 <= 45 and ((der == der and der <= -.15) or (peg == peg and peg <= 1.0))
    return dict(has=e0 == e0, g1=g1, up2=up2, pe=pe0, der=der, peg=peg, eps_ok=eps_ok, skipper=eps_ok and up2 and cheap, cheap_only=cheap)

def fwd(s, di, h):
    j = A.columns.get_loc(s); a = di + 1; b = min(di + 1 + h, nD - 1)
    if a >= nD or b - a < h * .9: return np.nan, np.nan
    p0, p1 = Cx.iat[a, j], Cx.iat[b, j]
    r = p1 / p0 - 1; ri = idx.iat[b] / idx.iat[a] - 1
    return r, r - ri

HZ = {'3m': 63, '6m': 126, '12m': 252}
def enrich(df):
    out = []
    for r in df.itertuples():
        d = tags(r.sym, r.di); d.update(r._asdict())
        for k, h in HZ.items(): d[k], d[k + '_x'] = fwd(r.sym, r.di, h)
        if 'pivot' in df:   # failed breakout: a close back below 95% of the base high within the next 15 trading days
            j = A.columns.get_loc(r.sym); seg = Cf.iloc[r.di + 1:r.di + 16, j]
            d['failed'] = bool((seg < .95 * r.pivot).any()) if len(seg) else np.nan
            d['peak6'] = Cf.iloc[r.di + 1:r.di + 127, j].max() / Cf.iat[min(r.di + 1, nD - 1), j] - 1 if r.di + 1 < nD else np.nan
        d['date'] = dates[r.di]; d['year'] = dates[r.di].year
        out.append(d)
    return pd.DataFrame(out)

R = {k: enrich(v) for k, v in EV.items()}
CTe = enrich(CT)
sb.log('enriched', f'{time.time()-t0:.0f}s')

def stats(df, name):
    if df is None or not len(df): return dict(group=name, n=0)
    o = dict(group=name, n=len(df))
    for k in HZ:
        x = df[k + '_x'].dropna(); r = df[k].dropna()
        o[f'{k} avg'] = round(100 * r.mean(), 1) if len(r) else np.nan
        o[f'{k} vs N500'] = round(100 * x.mean(), 1) if len(x) else np.nan
        o[f'{k} median vs N500'] = round(100 * x.median(), 1) if len(x) else np.nan
        o[f'{k} beat %'] = round(100 * (x > 0).mean()) if len(x) else np.nan
    if 'failed' in df: o['failed %'] = round(100 * df['failed'].mean())
    if 'peak6' in df: o['best gain in 6m (median)'] = round(100 * df['peak6'].median(), 1)
    return o

rows = []
for (L, vm), df in R.items():
    lab = f'{L}-day base, {vm}x volume'
    rows.append(stats(df, f'All breakouts · {lab}'))
    k = df[df['has']]
    rows.append(stats(k, f'  with EPS data · {lab}'))
    rows.append(stats(k[k['eps_ok']], f'  EPS +20% · {lab}'))
    rows.append(stats(k[k['skipper']], f'  ⭐ Skipper-type (EPS +20%, 2 yrs rising, P/E de-rated or PEG<=1) · {lab}'))
    rows.append(stats(k[k['eps_ok'] & ~k['skipper']], f'  EPS +20% but not cheap · {lab}'))
k = CTe[CTe['has']]
rows.append(stats(k, 'CONTROL monthly: all base-near-high stocks (no breakout needed)'))
rows.append(stats(k[k['eps_ok']], 'CONTROL monthly: EPS +20%, near highs'))
rows.append(stats(k[k['skipper']], 'CONTROL monthly: ⭐ Skipper-type, near highs (no breakout needed)'))
S = pd.DataFrame(rows)
os.makedirs(sb.RES, exist_ok=True)
S.to_csv(os.path.join(sb.RES, 'breakout_summary.csv'), index=False)

main = R[(120, 1.5)]; mk_ = main[main['has']]
Y = []
for y, g in mk_.groupby('year'):
    for lab, gg in [('all', g), ('skipper', g[g['skipper']]), ('eps20', g[g['eps_ok']])]:
        x = gg['6m_x'].dropna(); Y.append(dict(year=y, group=lab, n=len(gg), **{'6m vs N500': round(100 * x.mean(), 1) if len(x) else np.nan,
                                                                              'beat %': round(100 * (x > 0).mean()) if len(x) else np.nan}))
Yd = pd.DataFrame(Y); Yd.to_csv(os.path.join(sb.RES, 'breakout_yearly.csv'), index=False)
cols = ['sym', 'date', 'pivot', 'vr', 'g1', 'pe', 'der', 'peg', '3m_x', '6m_x', '12m_x', 'failed']
mk_[mk_['skipper']][cols].to_csv(os.path.join(sb.RES, 'breakout_skipper_events.csv'), index=False)

# halves: 2018-2021 vs 2022-now
H2 = []
for lab, m in [('2018-21', main['year'] <= 2021), ('2022-now', main['year'] >= 2022)]:
    g = main[m & main['has']]
    for nm, gg in [('All breakouts', g), ('EPS +20%', g[g['eps_ok']]), ('Skipper-type', g[g['skipper']])]: H2.append(stats(gg, f'{lab} · {nm}'))
    k2 = CTe[(CTe['year'] <= 2021) == (lab == '2018-21')]; k2 = k2[k2['has']]
    H2.append(stats(k2[k2['skipper']], f'{lab} · CONTROL Skipper-type (no breakout)'))
H2 = pd.DataFrame(H2)

def md(df):
    c_ = list(df.columns); out = ['| ' + ' | '.join(map(str, c_)) + ' |', '|' + '---|' * len(c_)]
    for r in df.itertuples(index=False): out.append('| ' + ' | '.join('' if (isinstance(v, float) and v != v) else str(v) for v in r) + ' |')
    return '\n'.join(out)
keep = ['group', 'n', '3m vs N500', '6m vs N500', '6m median vs N500', '6m beat %', '12m vs N500', '12m beat %', 'failed %', 'best gain in 6m (median)']
txt = [f'# Quality breakout check ({dates[0].date()} data, events {FROM.date()} to {dates[-1].date()})', '',
       'Event study, research only. Returns from the close the day AFTER the breakout, before tax and costs; "vs N500" = stock return minus NIFTY 500 over the same days.',
       f'Prices: {SRC}. EPS/P/E history found for {len(GS)} of {len(U)} stocks. Base = prior L-day high, base no deeper than 40%, close above 200-day average, >= Rs 3 Cr/day.', '',
       '## All variants', md(S[[k for k in keep if k in S]]), '', '## Halves (120-day base, 1.5x volume)', md(H2[[k for k in keep if k in H2]]), '',
       '## By year (120-day base, 1.5x volume, 6 months vs NIFTY 500)', (md(Yd.pivot(index='year', columns='group', values='6m vs N500').reset_index()) if len(Yd) else '(no data)'), '',
       'Caveats: Screener P/E points may switch to new EPS at quarter end rather than publish date (small look-ahead in the P/E test). ',
       'Stocks Screener no longer lists have no EPS data, so quality groups lean toward survivors (compare with the "with EPS data" rows). ',
       'Overlapping events in the same months are not independent, so treat differences under ~3 points as noise.',
       f'Runtime {time.time()-t0:.0f}s']
open(os.path.join(sb.RES, 'breakout_summary.md'), 'w').write('\n'.join(txt))
print('\n'.join(txt))
