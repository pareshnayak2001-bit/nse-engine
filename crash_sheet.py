#!/usr/bin/env python3
"""CRASH ENGINE sheet, fully automatic: rebuilds the 'VIX+Variance of DMA CHART' table in GitHub (no GOOGLEFINANCE needed)
and writes it to the tab '🤖 VIX+Variance (auto)' in PARESH's CRASH ENGINE sheet. His own tabs are not touched.
Also saves state/crash_auto.csv; the daily email shows its last 30 rows.

Same columns and logic as the sheet:
  NIFTY 500 % above its 5/10/50/100/200/300/400/500-day average; 'DMA chg 4d' = 500-DMA % minus 4 days ago;
  SIGNAL = BUY if that change rose by >= 1.7 vs yesterday, SELL if it fell by >= 1.7.
  Dollar/INR, Dollar index, US 10-year yield, gold, silver, Brent crude (was the USO ETF): % away from their own 50-day average.
  FOREX = India's reserves monthly change (FRED/IMF, no sheet needed; the sheet's 'M FOREX' tab only as a fallback), Mean Dev = reserves - $600 bn.
  VIX = India VIX, its % change and the change of that ('double diff').
  TREND = distribution days in the last 25 sessions (NIFTY 500 down >= 0.2% on higher NSE traded value than the day before).
  GSR = gold / silver ratio (gold futures / SLV, as in the sheet) with the sheet's fear bands.
Fixed vs the sheet: its 200-DMA and 300-DMA columns compared an OLD price (115 and 145 rows back) with today's average;
here every column compares today's close with its average."""
import os, io, datetime as dt
import numpy as np, pandas as pd
import core

SHEET = '1NXK31x8q3ARKWlzmGXljYPsQCxQr9mMts3IxyU33Dzc'   # CRASH ENGINE
TAB = '🤖 VIX+Variance (auto)'
START = '2016-01-01'

def yf_close(t):
    import yfinance as yf
    y = yf.download(t, start=START, auto_adjust=False, progress=False)
    if y is None or not len(y): raise RuntimeError(f'no data for {t}')
    s = y['Close'].squeeze(); s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    return s.dropna()

def fred(series):
    raw = core.http_get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={START}')
    f = pd.read_csv(io.BytesIO(raw)); f.columns = ['date', 'v']
    return pd.Series(pd.to_numeric(f['v'], errors='coerce').values, index=pd.to_datetime(f['date'])).dropna()

def forex(gc):
    """Weekly RBI reserves from the sheet's own 'M FOREX' tab: release date (col M), change in bps (col J), reserves - 600 (col O)."""
    v = gc.open_by_key(SHEET).worksheet('M FOREX').get_values('A2:O2000')
    rows = []
    for r in v:
        try: rows.append((pd.to_datetime(r[12], dayfirst=True), float(r[9]), float(r[14])))
        except Exception: continue
    x = pd.DataFrame(rows, columns=['date', 'fx', 'mean_dev']).dropna(subset=['date'])
    x = x[(x['date'] > '2000-01-01') & (x['date'] < pd.Timestamp.today() + pd.Timedelta(days=3))]
    return x.drop_duplicates('date', keep='last').set_index('date').sort_index()

def forex_fred():
    """6 Dec 2026 (PARESH: independent of the sheets): India's reserves from FRED (IMF data, monthly, $ millions, excluding gold;
    usually 1-2 months behind). FOREX = month-on-month change in bps, Mean Dev = reserves ($ bn) - 600."""
    r = fred('TRESEGINM052N') / 1000
    # dated to the end of the month it describes (published later, so no look-ahead for an info reading)
    r.index = r.index + pd.offsets.MonthEnd(0)
    return pd.DataFrame({'fx': (10000 * r.pct_change()).round(1), 'mean_dev': (r - 600).round(2)})

def build(c, gc=None):
    n5 = yf_close('^CRSLDX')                                   # NIFTY 500
    d = pd.DataFrame({'close': n5}); d = d[d.index >= START]
    for n in [5, 10, 50, 100, 200, 300, 400, 500]:
        d[f'{n} DMA'] = (100 * (d['close'] / d['close'].rolling(n).mean() - 1)).round(2)
    d['DMA chg 4d'] = (d['500 DMA'] - d['500 DMA'].shift(4)).round(2)
    k = d['DMA chg 4d'].diff()
    d['SIGNAL'] = np.where(k >= 1.7, 'BUY', np.where(k <= -1.7, 'SELL', ''))
    var50 = lambda s: (100 * (s / s.rolling(50, min_periods=40).mean() - 1)).reindex(d.index, method='ffill').round(2)
    macro = {}
    for name, t in [('Dollar/INR', 'INR=X'), ('Dollar index', 'DX-Y.NYB'), ('Gold', 'GC=F'), ('Silver', 'SI=F'), ('Crude', 'BZ=F'), ('SLV', 'SLV'), ('VIX', '^INDIAVIX')]:
        try: macro[name] = yf_close(t)
        except Exception as e: core.log.warning('crash sheet: %s failed: %s', t, e)
    try: macro['Bond yield'] = yf_close('^TNX')            # US 10-year yield x10 (the sheet used FRED DGS10 x10)
    except Exception as e:
        core.log.warning('crash sheet: ^TNX failed (%s), trying FRED', e)
        try: macro['Bond yield'] = fred('DGS10')
        except Exception as e2: core.log.warning('crash sheet: FRED DGS10 failed: %s', e2)
    d['Dollar/INR'] = var50(macro['Dollar/INR']) if 'Dollar/INR' in macro else np.nan
    F = None
    try: F = forex_fred()
    except Exception as e: core.log.warning('crash sheet: FRED reserves failed (%s); trying the sheet M FOREX tab', e)
    if F is None and gc is not None:
        try: F = forex(gc)
        except Exception as e: core.log.warning('crash sheet: M FOREX not readable: %s', e)
    if F is not None:
        F = F.reindex(F.index.union(d.index)).ffill().reindex(d.index)
        d['FOREX'] = F['fx']; d['Mean Dev'] = F['mean_dev']; d['Forex diff'] = d['Mean Dev'].diff().round(2)
    for k2 in ['Dollar index', 'Bond yield', 'Gold', 'Silver', 'Crude']:
        d[k2] = var50(macro[k2]) if k2 in macro else np.nan
    if 'VIX' in macro:
        v = macro['VIX'].reindex(d.index, method='ffill')
        d['VIX'] = v.round(2); d['VIX change %'] = (100 * v.pct_change()).round(1); d['Double diff'] = d['VIX change %'].diff().round(1)
    # distribution days (25 sessions) on total NSE traded value
    try:
        A, TV = core.build_panel(c); tv = TV.sum(axis=1).reindex(d.index)
        ch = d['close'].pct_change()
        dist = ((ch <= -0.002) & (tv > tv.shift(1)) & tv.notna()).astype(float).where(tv.notna())
        d['TREND (dist. days 25d)'] = dist.rolling(25, min_periods=5).sum()
    except Exception as e: core.log.warning('crash sheet: distribution days failed: %s', e)
    if 'Gold' in macro and 'SLV' in macro:
        g = (macro['Gold'] / macro['SLV']).reindex(d.index, method='ffill').round(0)
        d['GSR'] = g
        d['GSR risk'] = np.select([g > 90, g > 80, g > 70, g > 60], ['🔴 EXTREME FEAR', '🟠 HIGH RISK', '🟡 ELEVATED', '🟢 NORMAL'], '🟢 LOW — Silver strong')
        d.loc[g.isna(), 'GSR risk'] = ''
    cols = ['close', '5 DMA', '10 DMA', '50 DMA', '100 DMA', '200 DMA', '300 DMA', '400 DMA', '500 DMA', 'DMA chg 4d', 'SIGNAL', 'Dollar/INR',
            'FOREX', 'Forex diff', 'Mean Dev', 'Dollar index', 'Bond yield', 'Gold', 'Silver', 'Crude', 'VIX', 'VIX change %', 'Double diff',
            'TREND (dist. days 25d)', 'GSR', 'GSR risk']
    d = d.reindex(columns=cols).rename(columns={'close': 'NIFTY 500'})
    d.index.name = 'date'
    return d

def main():
    c = core.cfg(); core.setup_logging(c, 'crash_sheet')
    path = os.environ.get('GOOGLE_SA_JSON'); gc = None
    if path and os.path.exists(path):
        import gspread; gc = gspread.service_account(filename=path)
    d = build(c, gc)
    d.to_csv(core.paper_path('crash_auto.csv'))
    core.log.info('crash sheet: %d rows, last %s', len(d), d.index[-1].date())
    print(d.tail(5).to_string())
    if gc is None: core.log.info('crash sheet: no Google key, tab not written'); return
    import gspread
    sh = gc.open_by_key(SHEET)
    out = d.copy(); out.insert(0, 'Date', [x.strftime('%d/%m/%Y') for x in out.index])
    vals = [[('' if (isinstance(x, float) and (np.isnan(x) or np.isinf(x))) else (x.item() if hasattr(x, 'item') else x)) for x in r] for r in out.itertuples(index=False)]
    head = [f'🤖 Auto-updated by GitHub every weekday evening (last: {d.index[-1]:%d %b %Y}). Same columns as VIX+Variance of DMA CHART; no GOOGLEFINANCE needed. '
            'Oldest at top, newest at the bottom.']
    try: ws = sh.worksheet(TAB)
    except gspread.WorksheetNotFound: ws = sh.add_worksheet(TAB, rows=len(vals) + 50, cols=len(out.columns) + 2)
    if ws.row_count < len(vals) + 10: ws.add_rows(len(vals) + 10 - ws.row_count)
    ws.clear()
    ws.update([head, list(out.columns)] + vals, 'A1', value_input_option='USER_ENTERED')
    try: ws.freeze(rows=2, cols=1)
    except Exception: pass
    try:   # red -> yellow -> green colour scale on the 500 DMA column (old rules on this tab are replaced, not stacked)
        col = list(out.columns).index('500 DMA')
        meta = sh.fetch_sheet_metadata({'fields': 'sheets(properties.sheetId,conditionalFormats)'})
        n = next((len(x.get('conditionalFormats', [])) for x in meta['sheets'] if x['properties']['sheetId'] == ws.id), 0)
        reqs = [{'deleteConditionalFormatRule': {'sheetId': ws.id, 'index': 0}} for _ in range(n)]
        rgb = lambda h: {'red': int(h[0:2], 16) / 255, 'green': int(h[2:4], 16) / 255, 'blue': int(h[4:6], 16) / 255}
        reqs.append({'addConditionalFormatRule': {'index': 0, 'rule': {
            'ranges': [{'sheetId': ws.id, 'startRowIndex': 2, 'startColumnIndex': col, 'endColumnIndex': col + 1}],
            'gradientRule': {'minpoint': {'type': 'PERCENTILE', 'value': '5', 'color': rgb('e67c73')},
                             'midpoint': {'type': 'PERCENTILE', 'value': '50', 'color': rgb('ffd666')},
                             'maxpoint': {'type': 'PERCENTILE', 'value': '95', 'color': rgb('57bb8a')}}}}})
        sh.batch_update({'requests': reqs})
    except Exception as e: core.log.warning('crash sheet: colour scale failed: %s', e)
    core.log.info('crash sheet: tab %s written (%d rows)', TAB, len(vals))

if __name__ == '__main__':
    main()
