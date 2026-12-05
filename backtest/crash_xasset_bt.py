#!/usr/bin/env python3
"""Do spikes in OTHER assets (smart money rotating) warn of an Indian fall? PARESH idea, 5 Dec 2026. Research only.
Spike = the asset's 10-day move is more than 2 standard deviations beyond its own past year of 10-day moves, in the risky direction.
Foreign markets close after India, so their move is used from the NEXT Indian day (no look-ahead).
(a) Early warning: a spike in the last 10 days. Measured on NIFTY 10%+ falls 1998-2026 by half: chance of a fall in 3 months vs normal.
(b) Exit: sell at the close of the first Indian day after the spike, back in after 20 days or when NIFTY is above its 50-DMA.
    NIFTY after tax and costs (crash_exit_bt.run); MID 10 2015-26 with GOLDBEES while out.
Writes backtest/results/crash_xasset_summary.md."""
import os, sys
os.environ['LONG'] = '1'
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crash_bt as cb, crash_exit_bt as x

def spikes(idx):
    rd = cb.rd
    def fo(s):   # foreign series -> usable from the next Indian day
        return None if s is None else s.shift(1, freq='D').reindex(idx, method='ffill', limit=7)
    def z10(s, up=True, log=True):
        ch = (np.log(s) - np.log(s.shift(10))) if log else (s - s.shift(10))
        sd = ch.rolling(252, min_periods=200).std().shift(10); mu = ch.rolling(252, min_periods=200).mean().shift(10)
        z = (ch - mu) / sd
        return z >= 2 if up else z <= -2
    S = {}
    g, sv, cu, oil = rd('gold'), rd('silver'), rd('copper'), rd('wti')
    junk = cb.splice(rd('hyg'), rd('vwehx'))
    raw = {'Gold surges': (g, True, True), 'Gold/silver ratio surges': (g / sv if g is not None and sv is not None else None, True, True),
           'Crude oil spikes': (oil, True, True), 'Copper/gold ratio drops': (cu / g if cu is not None and g is not None else None, False, True),
           'Dollar index jumps': (rd('dxy'), True, True), 'US 10y yield jumps': (rd('ust10'), True, False),
           'US 10y yield plunges (flight to safety)': (rd('ust10'), False, False),
           'Junk bonds fall (credit stress)': (junk, False, True), 'Yen strengthens (USDJPY drops)': (rd('usdjpy'), False, True),
           'AUD/JPY carry unwind': (rd('audjpy'), False, True), 'Bitcoin crashes': (rd('btc'), False, True),
           'US VIX spikes': (rd('usvix'), True, True), 'S&P 500 drops': (rd('spx'), False, True)}
    for k, (s, up, lg) in raw.items():
        if s is None: continue
        s = s[s > 0] if lg else s
        S[k] = fo(z10(s, up, lg).astype(float).where(s.shift(10).notna()))
    ok = lambda *a: all(v is not None for v in a)
    xlu, xlp, xlk, xlf, spx = rd('xlu'), rd('xlp'), rd('xlk'), rd('xlf'), rd('spx')
    more = {'Defensives beat tech (US utilities+staples vs tech)': ((xlu * xlp) ** 0.5 / xlk if ok(xlu, xlp, xlk) else None, True, True),
            'US banks lag S&P 500': (xlf / spx if ok(xlf, spx) else None, False, True),
            'Hong Kong drops': (rd('hsi'), False, True), 'Shanghai drops': (rd('shanghai'), False, True),
            'Bond volatility (MOVE) spikes': (rd('move'), True, True), 'Silver surges': (rd('silver'), True, True),
            'Platinum drops': (rd('platinum'), False, True), 'Swiss franc strengthens': (rd('usdchf'), False, True),
            'US small caps lag (Russell 2000 vs S&P)': (rd('rut') / spx if ok(rd('rut'), spx) else None, False, True),
            'Emerging markets drop': (cb.splice(rd('eem'), rd('veiex')), False, True)}
    for k, (s, up, lg) in more.items():
        if s is None: continue
        s = s.dropna(); s = s[s > 0]
        S[k] = fo(z10(s, up, lg).astype(float).where(s.shift(10).notna()))
    # Indian relative moves (same-day, Indian close)
    nb, n50, sc, mc = rd('niftybank'), rd('nifty50'), rd('smallcap_nse'), rd('midcap_nse')
    for k, a in [('Indian banks lag NIFTY', nb), ('Indian small caps lag NIFTY', sc), ('Indian midcaps lag NIFTY', mc)]:
        if a is not None and n50 is not None:
            rr = (a / n50).dropna(); S[k] = z10(rr, False).astype(float).where(rr.shift(10).notna()).reindex(idx, method='ffill', limit=5)
    # US yield curve 10y - 3m (both from Yahoo, x1 percent): inverted
    tnx, irx = rd('ust10'), rd('irx')
    if ok(tnx, irx):
        cv = (tnx - irx).dropna(); S['US curve 10y-3m inverted'] = fo((cv < 0).astype(float))
        S['US curve re-steepens after inversion (+0.5 in 20d, was inverted)'] = fo(((cv - cv.shift(20) >= 0.5) & (cv.rolling(120).min() < 0)).astype(float))
    # global breadth: % of world indices above their 200-day average
    W = {k: rd(k) for k in ['spx', 'ftse', 'dax', 'n225', 'axjo', 'bvsp', 'gsptsc', 'ks11', 'twii', 'fchi', 'mxx', 'jkse', 'hsi']}
    W = {k: v for k, v in W.items() if v is not None}
    if len(W) >= 8:
        G = pd.DataFrame({k: v[~v.index.duplicated()] for k, v in W.items()}).sort_index().ffill(limit=5)
        gb = 100 * (G > G.rolling(200, min_periods=180).mean()).sum(axis=1) / G.rolling(200, min_periods=180).mean().notna().sum(axis=1).replace(0, np.nan)
        gb = gb[G.notna().sum(axis=1) >= 8]
        S['Global breadth < 40% of world indices above 200-DMA'] = fo((gb < 40).astype(float).where(gb.notna()))
        S['Global breadth falls 30+ pts in 20 days'] = fo(((gb - gb.shift(20)) <= -30).astype(float).where(gb.notna()))
    D = pd.DataFrame(S)
    flow = ['Gold surges', 'Gold/silver ratio surges', 'Dollar index jumps', 'US 10y yield jumps', 'Junk bonds fall (credit stress)']
    D['RISK-OFF FLOW: 2+ of gold, gold/silver, dollar, US yield, junk within 5 days'] = (D[flow].fillna(0).rolling(5).max().sum(axis=1) >= 2).astype(float)
    base_cols = [c for c in raw if c in D.columns]   # the original 13 spike signals
    D['2+ different spikes within 5 days'] = (D[base_cols].fillna(0).rolling(5).max().sum(axis=1) >= 2).astype(float)
    D['3+ different spikes within 5 days'] = (D[base_cols].fillna(0).rolling(5).max().sum(axis=1) >= 3).astype(float)
    return D

def main():
    with __import__('contextlib').redirect_stdout(__import__('io').StringIO()): px, F, P, y63, y21, eps, old = cb.main()
    idx = px.index[px.index >= '1998-07-01']; D = spikes(px.index)
    halves = [('1998-07-01', '2011-12-31'), ('2012-01-01', '2026-12-31')]
    r = px.pct_change().reindex(idx).fillna(0); rc = pd.Series(x.CASH / 252, idx); one = pd.Series(1.0, idx)
    bh = x.stats(x.run(r, rc, one), one, px, halves)
    m = pd.read_csv(os.path.join(cb.R, 'mid10_nav_0_10.csv'), parse_dates=['date']).set_index('date')
    rm = m['mid10'].pct_change().fillna(0); rg = m['gold'].pct_change().fillna(0); rg[rg.abs() > 0.5] = 0
    MH = [('2015-01-01', '2020-12-31'), ('2021-01-01', '2026-12-31')]; m1 = pd.Series(1.0, m.index)
    mb = x.stats(x.run(rm, rg, m1, tax=False), m1, px, MH)
    ma50 = px > px.rolling(50).mean()
    rows = []
    for k in D.columns:
        sig = D[k] == 1; first = D[k].reindex(idx).first_valid_index()
        if first is None: continue
        warn = sig.astype(float).rolling(10, min_periods=1).max().where(D[k].notna())
        row = {'signal': k, 'data_from': f'{first:%Y}', 'spikes_per_yr': round(sig[idx].sum() / (len(idx[idx >= first]) / 252), 1)}
        for i, (a, b) in enumerate(halves):
            mm = (idx >= a) & (idx <= b) & warn.reindex(idx).notna().values
            w = warn.reindex(idx)[mm]; yy = y63.reindex(idx)[mm]
            row[f'fall3m_after_warning_h{i+1}_%'] = round(100 * yy[w == 1].mean(), 0) if (w == 1).sum() > 20 else np.nan
            row[f'fall3m_other_days_h{i+1}_%'] = round(100 * yy[w == 0].mean(), 0)
        ws = cb.warn_stats(warn.reindex(idx), y63, eps[eps.hit >= first], px)
        row.update({'falls_warned': ws['falls_warned'], 'median_lead_days': ws['median_lead_days'], 'false_alarm_spells_%': ws['false_alarm_spells_%']})
        for rn, rr in [('20d', None), ('50dma', ma50)]:
            pos = x.positions(idx, sig.reindex(idx).fillna(False), rr, 'After 20 days' if rr is None else 'x')
            s = x.stats(x.run(r, rc, pos), pos, px, halves)
            row[f'NIFTY exit+{rn}: cagr/maxdd/h1/h2'] = f"{s['cagr']}/{s['maxdd']}/{s['h1']}/{s['h2']}"
            row[f'NIFTY exit+{rn} beats both'] = bool(s['h1'] > bh['h1'] and s['h2'] > bh['h2'])
            pm = x.positions(m.index, sig.reindex(m.index).fillna(False), None if rr is None else rr, 'After 20 days' if rr is None else 'x')
            sm = x.stats(x.run(rm, rg, pm, tax=False), pm, px, MH)
            row[f'MID10 exit+{rn}: cagr/maxdd/h1/h2'] = f"{sm['cagr']}/{sm['maxdd']}/{sm['h1']}/{sm['h2']}"
            row[f'MID10 exit+{rn} beats both'] = bool(sm['h1'] > mb['h1'] and sm['h2'] > mb['h2'])
        rows.append(row)
    T = pd.DataFrame(rows); T.to_csv(os.path.join(cb.R, 'crash_xasset.csv'), index=False)
    L = ['# Cross-asset spikes as crash warnings / exits (1998-2026, halves 1998-2011 and 2012-2026)', '',
         f'NIFTY buy and hold: {bh["cagr"]}/{bh["maxdd"]}/{bh["h1"]}/{bh["h2"]} (CAGR/max fall/half 1/half 2). '
         f'MID 10 now: {mb["cagr"]}/{mb["maxdd"]}/{mb["h1"]}/{mb["h2"]} (halves 2015-20 / 2021-26).', '',
         'A useful warning has fall-after-warning clearly above other days in BOTH halves.', '',
         T[['signal', 'data_from', 'spikes_per_yr', 'fall3m_after_warning_h1_%', 'fall3m_other_days_h1_%', 'fall3m_after_warning_h2_%',
            'fall3m_other_days_h2_%', 'falls_warned', 'median_lead_days', 'false_alarm_spells_%']].to_markdown(index=False), '',
         '## As an exit rule', '', T[['signal'] + [c for c in T.columns if c.startswith('NIFTY') or c.startswith('MID10')]].to_markdown(index=False)]
    open(os.path.join(cb.R, 'crash_xasset_summary.md'), 'w').write('\n'.join(L)); print('\n'.join(L))

if __name__ == '__main__':
    main()
