#!/usr/bin/env python3
"""Crash-engine research, step 2: which free inputs warn of a NIFTY fall of 10%+ in the next 1-3 months?
Reads backtest/crash_data/*.csv (crash_fetch.py) and backtest/results/regime_breadth_daily.csv.
Writes backtest/results/crash_*.csv / .md. Research only.

Target: on day t, 'fall63' = NIFTY 50 closes at least 10% below today's close at some point in the next 63 trading days
(21 days for 'fall21'). Episodes = every time NIFTY first closes 10% below its running peak (peak resets after recovery).
Every input is turned into a 0-100 'risk percentile' using only data up to that day (expanding window), so no look-ahead."""
import os, sys, json
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, 'crash_data'); R = os.path.join(HERE, 'results')
LONG = os.environ.get('LONG') == '1'   # 30-year run: Sensex from 1997, EM fund VEIEX before 2003, FRED rupee, NSE breadth from 1996
if LONG: TRAIN = ('1998-07-01', '2011-12-31'); TEST = ('2012-01-01', '2026-12-31'); EVAL0 = '1998-07-01'
else: TRAIN = ('2007-10-01', '2016-12-31'); TEST = ('2017-01-01', '2026-12-31'); EVAL0 = '2007-10-01'
SFX = '_long' if LONG else ''

def rd(name):
    p = os.path.join(D, name + '.csv')
    if not os.path.exists(p): return None
    s = pd.read_csv(p, index_col=0, parse_dates=True).iloc[:, 0]
    return s[~s.index.duplicated(keep='last')].sort_index().astype(float)

# ───────── market series (NIFTY 50, older history from Sensex returns) ─────────
def splice(new, old):
    """Use `new` where it exists; before that, `old` scaled to join it (returns of `old`)."""
    if old is None: return new
    if new is None: return old
    old = old[old > 0]; first = new.index[0]; pre = old[old.index < first]
    return pd.concat([pre * (new.iloc[0] / old.asof(first)), new]) if len(pre) else new

def market():
    n = rd('nifty50'); s = rd('sensex')
    if s is not None:
        s = s[s > 0]; first = n.index[0]
        pre = s[s.index < first]
        if len(pre):
            scale = n.iloc[0] / s.asof(first)
            n = pd.concat([pre * scale, n])
    return n[n > 0]

def episodes(px, fall=0.10, look=126, gap=63):
    """A fall starts the first day NIFTY closes `fall` below its highest close of the last `look` days,
    after at least `gap` days without being in such a fall. Peak = that high; trough = lowest close in the next 126 days."""
    hi = px.rolling(look, min_periods=20).max(); inn = px <= hi * (1 - fall)
    out = []; last = -10**9
    for i, (d, v) in enumerate(inn.items()):
        if v:
            if i - last > gap:
                w = px.iloc[max(0, i - look + 1):i + 1]; pk = w.idxmax(); fut = px.iloc[i:i + 126]
                out.append(dict(peak=pk, hit=d, trough=fut.idxmin(), depth=round(100 * (fut.min() / px[pk] - 1), 1)))
            last = i
    return pd.DataFrame(out)

def fwd_fall(px, h, fall=0.10):
    a = px.values; n = len(a); y = np.full(n, np.nan)
    for i in range(n - 1):
        j = min(n, i + 1 + h)
        if i + h < n or j - i - 1 >= h // 2:
            y[i] = float(a[i + 1:j].min() <= a[i] * (1 - fall))
    return pd.Series(y, index=px.index)

def pct_rank(s, minp=250):
    """Expanding percentile (0-100) of today's value vs its own history up to today."""
    s = s.astype(float); v = s.values; out = np.full(len(v), np.nan); hist = []
    import bisect
    for i, x in enumerate(v):
        if np.isnan(x): continue
        if len(hist) >= minp: out[i] = 100.0 * bisect.bisect_left(hist, x) / len(hist)
        bisect.insort(hist, x)
    return pd.Series(out, index=s.index)

def auc(score, y):
    m = score.notna() & y.notna(); s = score[m].values; t = y[m].values
    pos = t == 1; npos, nneg = pos.sum(), (~pos).sum()
    if npos < 10 or nneg < 10: return np.nan
    r = pd.Series(s).rank().values
    return (r[pos].sum() - npos * (npos + 1) / 2) / (npos * nneg)

# ───────── inputs ─────────
def build():
    px = market(); idx = px.index[px.index >= ('1997-07-01' if LONG else '2005-01-01')]; px = px.reindex(idx)
    al = lambda s, lag=0: None if s is None else s.shift(lag, freq='D').reindex(idx, method='ffill', limit=10) if lag else s.reindex(idx, method='ffill', limit=10)
    F = pd.DataFrame(index=idx)
    ma200 = px.rolling(200).mean(); ma50 = px.rolling(50).mean()
    F['below_200dma'] = -(px / ma200 - 1) * 100
    F['ma50_under_200'] = -(ma50 / ma200 - 1) * 100
    F['off_52w_high'] = -(px / px.rolling(252).max() - 1) * 100
    F['ret_1m_fall'] = -(px / px.shift(21) - 1) * 100
    F['ret_6m_hot'] = (px / px.shift(126) - 1) * 100
    F['ret_12m_hot'] = (px / px.shift(252) - 1) * 100
    F['stretch_50dma'] = (px / ma50 - 1) * 100
    F['realised_vol_20d'] = px.pct_change().rolling(20).std() * np.sqrt(252) * 100
    iv = al(rd('indiavix'))
    if iv is not None:
        F['india_vix'] = iv; F['india_vix_jump'] = (iv / iv.rolling(50, min_periods=30).mean() - 1) * 100
        F['india_vix_low_calm'] = -iv
    uv = al(rd('usvix'))
    if uv is not None: F['us_vix'] = uv; F['us_vix_jump'] = (uv / uv.rolling(50, min_periods=30).mean() - 1) * 100
    spx = al(rd('spx'))
    if spx is not None: F['sp500_below_200dma'] = -(spx / spx.rolling(200).mean() - 1) * 100; F['sp500_1m_fall'] = -(spx / spx.shift(21) - 1) * 100
    fx = rd('fred_DEXINUS')
    INR = splice(rd('usdinr'), fx)
    for name, lab in [('usdinr', 'rupee_weak_3m'), ('dxy', 'dollar_up_3m'), ('brent', 'brent_up_3m'), ('gold', 'gold_up_3m')]:
        s = al(INR) if name == 'usdinr' else al(rd(name))
        if s is not None: F[lab] = (s / s.shift(63) - 1) * 100
    inr = al(INR)
    if inr is not None: F['rupee_vs_50dma'] = (inr / inr.rolling(50).mean() - 1) * 100
    br = al(rd('brent'))
    if br is None: br = al(rd('fred_DCOILBRENTEU'), 1)
    if br is not None: F['brent_level'] = br; F['brent_vs_50dma'] = (br / br.rolling(50).mean() - 1) * 100
    g, sv = al(rd('gold')), al(rd('silver'))
    if g is not None and sv is not None: F['gold_silver_ratio'] = g / sv
    ty = al(rd('ust10'))
    if ty is not None: F['us10y_up_3m'] = ty - ty.shift(63); F['us10y_level'] = ty
    c = al(rd('fred_T10Y2Y'), 1)
    if c is not None: F['us_curve_inverted'] = -c
    nf = al(rd('fred_NFCI'), 7)
    if nf is not None: F['us_fin_conditions'] = nf
    st = al(rd('fred_STLFSI4'), 7)
    if st is not None: F['us_fin_stress'] = st
    hy = al(rd('fred_BAMLH0A0HYM2'), 1)
    if hy is not None: F['us_junk_spread'] = hy
    hyg = al(rd('hyg'))
    if hyg is not None: F['junk_bonds_1m_fall'] = -(hyg / hyg.shift(21) - 1) * 100
    eem = al(splice(rd('eem'), rd('veiex')))
    if eem is not None: F['em_below_200dma'] = -(eem / eem.rolling(200).mean() - 1) * 100
    iy = rd('fred_INDIRLTLT01STM')
    if iy is not None:
        iy.index = iy.index + pd.offsets.MonthEnd(0) + pd.Timedelta(days=20)   # monthly, usable ~3 weeks after month end
        iy = iy.reindex(idx, method='ffill'); F['india_10y_level'] = iy; F['india_10y_up_3m'] = iy - iy.shift(63)
    pe = os.path.join(D, 'pe_nifty50.csv')
    if os.path.exists(pe):
        p = pd.read_csv(pe, parse_dates=['date']).set_index('date').sort_index(); p = p[~p.index.duplicated()]
        F['nifty_pe'] = p['pe'].reindex(idx, method='ffill', limit=10); F['nifty_pb'] = p['pb'].reindex(idx, method='ffill', limit=10)
        F['div_yield_low'] = -p['dy'].reindex(idx, method='ffill', limit=10)
        if ty is not None: F['bond_minus_earnings_yield'] = ty / 10 * 0 + (iy if iy is not None else np.nan) - 100 / F['nifty_pe']
    b = pd.read_csv(os.path.join(R, 'regime_breadth_daily.csv'), parse_dates=['date']).set_index('date')
    bl = os.path.join(D, 'breadth_long.csv')
    if LONG and os.path.exists(bl):   # NSE bhavcopy breadth before 2013 (crash_long_fetch.py)
        L = pd.read_csv(bl, parse_dates=['date']).set_index('date'); L = L[L.index < b['br200'].first_valid_index()]
        b = pd.concat([L[['br200', 'nl_pct']], b[b.index >= b['br200'].first_valid_index()]]).sort_index()
        for k in ['br50', 'mcclellan']:
            if k not in b: b[k] = np.nan
    b = b.reindex(idx, method='ffill', limit=5)
    F['breadth200_weak'] = -b['br200']; F['breadth50_weak'] = -b['br50']
    F['new_lows_pct'] = b['nl_pct']; F['mcclellan_weak'] = -b['mcclellan']
    hi = (px / px.rolling(252).max() - 1) * 100
    F['breadth_divergence'] = np.where(hi > -5, 60 - b['br200'], np.nan)   # index near its high while few stocks are above their 200-DMA
    F.loc[b['br200'].isna(), 'breadth_divergence'] = np.nan
    # the sheet's own BUY/SELL: change of the NIFTY 500 '500-DMA variance' over 4 days, SELL when that change falls >= 1.7 in a day
    n5 = al(rd('nifty500'))
    if n5 is not None:
        v500 = 100 * (n5 / n5.rolling(500, min_periods=400).mean() - 1); chg = v500 - v500.shift(4); k = chg.diff()
        F['sheet_sell_signal'] = (k <= -1.7).astype(float).where(k.notna()).rolling(5).max()
        # distribution days on NIFTY 500 volume (Yahoo volume, patchy): down >= 0.2% on higher volume, last 25 days
        vol = al(rd('nifty500_vol'))
        if vol is not None:
            r = n5.pct_change(); dd = ((r <= -0.002) & (vol > vol.shift(1))).astype(float).where(vol.notna())
            F['distribution_days_25'] = dd.rolling(25, min_periods=20).sum()
    return px, F

# ───────── the current sheet's master score, rebuilt with real data (FII = 0 like the live sheet) ─────────
def old_score(px, F):
    T = dict(DIST_DANGER=5, DIST_WARN=3, GSR_PANIC=85, GSR_WARN=75, RUPEE_CRISIS=90, RUPEE_WARN=86, DXY_STRONG=107, DXY_WARN=103,
             YIELD_H=7.5, YIELD_W=7.0, US_YIELD_H=4.75, VAR_HOT=10, VAR_COLD=-8, CRUDE_WAR=100, CRUDE_CRISIS=120)
    idx = F.index; al = lambda s: s.reindex(idx, method='ffill', limit=10) if s is not None else pd.Series(np.nan, idx)
    ma50, ma100, ma200 = px.rolling(50).mean(), px.rolling(100).mean(), px.rolling(200).mean()
    vix = al(rd('indiavix')).fillna(15); inr = al(rd('usdinr')); dxy = al(rd('dxy')); crude = F.get('brent_level', pd.Series(75, idx)).fillna(75)
    gsr = F.get('gold_silver_ratio', pd.Series(70, idx)).fillna(70); usy = al(rd('ust10')) / 10
    iy = F.get('india_10y_level', pd.Series(6.8, idx)).fillna(6.8); pe = F.get('nifty_pe', pd.Series(22.0, idx)).fillna(22.0)
    dy = (-F['div_yield_low']).fillna(1.2) if 'div_yield_low' in F else pd.Series(1.2, idx)
    variance = (px / ma200 - 1) * 100; r = lambda n: (px / px.shift(n) - 1) * 100
    dd = (px / px.rolling(252).max() - 1) * 100; dist = F.get('distribution_days_25', pd.Series(0, idx)).fillna(0)
    vix5 = vix / vix.shift(5) - 1; vixTrend = np.where(vix5 > 0.05, 1, np.where(vix5 < -0.05, -1, 0))
    W = lambda c, a, b: np.where(c, a, b)
    # layer 1 (trend)
    s1 = W(px > ma200, 4, -5) + W((ma50 > ma100) & (ma100 > ma200), 3, W(ma50 > ma200, 1, -3))
    gap = (px / ma50 - 1) * 100; s1 = s1 + W(gap.abs() < 5, 2, W(gap > 15, -3, -1)) + W(ma200 >= ma200.shift(20), 2, -2)
    s1 = s1 + W(dist >= 5, -4, W(dist >= 3, -2, 1)) + W((vix < 15) & (variance > -3) & (variance < 8), 2, 0)
    s1 = s1 + W(vixTrend == 1, -2, W(vixTrend == -1, 1, 0)) + W(r(50) > 5, 1, W(r(50) < -10, -3, 0)) + W(dd < -20, -2, W(dd < -10, -1, 0))
    mRisk = (10 - np.clip(s1, -10, 10)) / 2
    # layer 2 (Wyckoff; volume ratio unknown -> 1)
    s2 = W(gsr < 65, 4, W(gsr < 75, 1, W(gsr < 85, -2, -5))) + W(px > ma200, 0, 0) + W(variance < -8, 5, W(variance > 10, -3, 0)) + W(variance > 12, -3, W(variance < -10, 3, 0))
    wRisk = (10 - np.clip(s2, -10, 10)) / 2
    # layer 3 (Murphy)
    s3 = W((px > ma200) & (ma50 > ma200), 3, -4) + W(ma50 < ma200, -3, 0) + W(pe < 18, 3, W(pe < 22, 1, W(pe < 26, -2, -4)))
    s3 = s3 + W(inr > 90, -5, W(inr > 86, -2, 1)) + W(iy > 7.5, -3, W(iy > 7.0, -1, 1)) + W(dxy > 107, -3, W(dxy > 103, -1, 1))
    s3 = s3 + W(variance < -2, -1, 0) + W((r(20) < 0) & (r(5) < 0) & (px < ma50), -2, 0) + W(crude > 120, -3, W(crude > 100, -1, 0))
    muRisk = (10 - np.clip(s3, -10, 10)) / 2
    # layer 4 (systemic)
    z = lambda v, m, sd: (v - m) / sd
    peZ, vixZ, divZ, gsrZ, inrZ, dxyZ = z(pe, 22, 3.8), z(vix, 14.5, 5.5), z(1.2, dy, 0.28) * -1 + 0, z(gsr, 70, 14), z(inr, 72, 8.5), z(dxy, 100, 6)
    divZ = (1.2 - dy) / 0.28; macro = np.maximum(0, inrZ * .5 + dxyZ * .5); beyg = np.maximum(0, iy - 100 / np.maximum(1, pe)); crZ = (crude - 75) / 18
    c = lambda v, hi: np.minimum(hi, np.maximum(0, v))
    sr = c(peZ, 2.5) * 2 + c(vixZ, 2) * 1.5 + c(divZ, 1.5) * 1.2 + c(macro, 2) * 1.5 + c(beyg, 1.5) * 1.2 + c(gsrZ, 2) * 1.3 + c(usy - 4, 1) + c(crZ, 1.5) * 1.2
    sysScore = np.clip(sr, 0, 10)
    minRisk = 4.0
    # layer 6 (momentum crash); VoV = 20d std of VIX % change
    vov = vix.pct_change().rolling(20).std() * np.sqrt(20)
    ms = W((r(50) > 10) & (r(5) < -2), 4, 0) + W(vov > 0.4, 2, 0) + W((variance > 8) & (variance < variance.shift(5)), 2, 0) + W((r(10) < -5) & (r(20) < -10), 3, 0)
    momScore = np.clip(ms, 0, 10)
    w1 = (pe > 26) | (dy < 0.9); w2 = (usy > 4.75) | (dxy > 107) | (inr > 90); w3 = pd.Series(False, idx)
    watch = (w1.astype(int) + w2.astype(int) + w3.astype(int)) * 3.33
    patRisk = 3.0
    master = np.clip(mRisk * .18 + wRisk * .13 + muRisk * .13 + sysScore * .20 + minRisk * .10 + momScore * .10 + watch * .08 + patRisk * .05, 0, 10)
    master = np.clip(master * .84 + 5 * .16, 0, 10)
    return pd.Series(np.asarray(master, float), index=idx)

# ───────── evaluation helpers ─────────
def flips_per_year(w):
    w = w.dropna(); ch = (w.astype(int).diff().abs() == 1).sum(); return ch / max(1e-9, len(w) / 252)

def warn_stats(w, y63, eps, px):
    """w: 0/1 warning series. Returns hit rate on episodes, lead time, false-alarm share, time in warning, flips/yr."""
    w = w.dropna(); res = {}
    hits, leads, already = 0, [], []
    for _, e in eps.iterrows():
        win = w[(w.index >= e['hit'] - pd.Timedelta(days=92)) & (w.index <= e['hit'])]
        on = win[win == 1]
        if len(on):
            hits += 1; first = on.index[0]; leads.append(np.busday_count(first.date(), e['hit'].date()))
            already.append(100 * (px.asof(first) / px[e['peak']] - 1))
    res['falls_warned'] = f'{hits}/{len(eps)}'
    res['median_lead_days'] = float(np.median(leads)) if leads else np.nan
    res['fall_already_at_warning_%'] = round(float(np.median(already)), 1) if already else np.nan
    m = w.index.intersection(y63.dropna().index); ww, yy = w[m], y63[m]
    res['warning_days_followed_by_10%_fall_%'] = round(100 * yy[ww == 1].mean(), 1) if (ww == 1).any() else np.nan
    res['normal_days_followed_by_10%_fall_%'] = round(100 * yy[ww == 0].mean(), 1)
    # warning spells: separate spells; a spell is a false alarm if no 10% fall starts within 63 days of its first day
    spells = (ww.diff() == 1) | ((ww == 1) & (ww.shift().isna()))
    starts = ww.index[spells.fillna(False).values & (ww == 1).values]
    fa = [yy.get(s, np.nan) == 0 for s in starts]
    res['warning_spells'] = len(starts); res['false_alarm_spells_%'] = round(100 * np.mean(fa), 0) if fa else np.nan
    res['time_in_warning_%'] = round(100 * ww.mean(), 1); res['flips_per_year'] = round(flips_per_year(ww), 1)
    return res

def hysteresis(score, on, off, hold=3):
    """Warning starts when score >= on for `hold` days in a row, ends when score < off for `hold` days in a row."""
    out = np.full(len(score), np.nan); state = 0; up = dn = 0
    for i, v in enumerate(score.values):
        if np.isnan(v): continue
        up = up + 1 if v >= on else 0; dn = dn + 1 if v < off else 0
        if state == 0 and up >= hold: state = 1
        elif state == 1 and dn >= hold: state = 0
        out[i] = state
    return pd.Series(out, index=score.index)

def overlay(px, w, cut=0.5, cash_rate=0.065):
    """NIFTY with `cut` moved to cash (6.5%/yr) on warning days (acting next day). Returns CAGR and max fall."""
    r = px.pct_change().fillna(0); ww = w.shift(1).fillna(0)
    rr = r * (1 - cut * ww) + (cash_rate / 252) * cut * ww
    nav = (1 + rr).cumprod(); yrs = len(nav) / 252
    return round(100 * (nav.iloc[-1] ** (1 / yrs) - 1), 1), round(100 * (nav / nav.cummax() - 1).min(), 1)

def main():
    px, F = build()
    ev = px.index >= EVAL0; pxe = px[ev]
    y63 = fwd_fall(px, 63); y21 = fwd_fall(px, 21)
    eps = episodes(px[px.index >= ('1997-07-01' if LONG else '2007-01-01')]); eps = eps[eps['hit'] >= EVAL0].reset_index(drop=True)
    eps.to_csv(os.path.join(R, f'crash_episodes{SFX}.csv'), index=False)
    P = F.apply(lambda s: pct_rank(s.dropna()).reindex(F.index) if s.notna().sum() > 300 else pd.Series(np.nan, F.index))
    P['sheet_sell_signal'] = F['sheet_sell_signal'] * 100 if 'sheet_sell_signal' in F else np.nan
    old = old_score(px, F); P['current_sheet_score'] = pct_rank(old.dropna()).reindex(F.index); F['current_sheet_score'] = old
    tr = (P.index >= TRAIN[0]) & (P.index <= TRAIN[1]); te = (P.index >= TEST[0]) & (P.index <= TEST[1])
    rows = []
    for k in P.columns:
        a_tr, a_te = auc(P.loc[tr, k], y63[tr]), auc(P.loc[te, k], y63[te])
        rows.append(dict(input=k, start=str(F[k].first_valid_index())[:10] if F[k].notna().any() else '',
                         auc63_2008_16=round(a_tr, 3), auc63_2017_26=round(a_te, 3),
                         auc21_2008_16=round(auc(P.loc[tr, k], y21[tr]), 3), auc21_2017_26=round(auc(P.loc[te, k], y21[te]), 3),
                         top20pct_hit63=round(100 * y63[ev & (P[k] >= 80)].mean(), 1), base63=round(100 * y63[ev].mean(), 1)))
    T = pd.DataFrame(rows).sort_values('auc63_2008_16', ascending=False); T.to_csv(os.path.join(R, f'crash_inputs{SFX}.csv'), index=False)
    print(T.to_string(index=False))
    return px, F, P, y63, y21, eps, old

# ───────── new score ─────────
# one input per family, picked on 2007-2016 only (AUC >= 0.58 for both 1- and 3-month falls); 2017-2026 is the out-of-sample check
FAMILIES = {'trend': 'below_200dma', 'volatility': 'realised_vol_20d', 'global fear': 'us_vix',
            'rupee': 'rupee_weak_3m', 'emerging markets': 'em_below_200dma'}
LABELS = {'below_200dma': 'NIFTY vs its 200-day average', 'realised_vol_20d': 'NIFTY daily swings (20-day)',
          'us_vix': 'US VIX (global fear)', 'rupee_weak_3m': 'Rupee move vs dollar (3 months)',
          'em_below_200dma': 'Emerging markets vs 200-day average', 'breadth_divergence': 'NIFTY near high but few stocks above 200-DMA'}
LEVELS = [(0, 'LOW'), (50, 'NORMAL'), (65, 'ELEVATED'), (80, 'HIGH')]

def new_score(P, extra=()):
    cols = list(FAMILIES.values()) + list(extra)
    return P[cols].mean(axis=1, skipna=True).where(P[list(FAMILIES.values())].notna().sum(axis=1) >= 3).rolling(5, min_periods=3).mean()

def level(v): return [lab for t, lab in LEVELS if v >= t][-1]

def report():
    px, F, P, y63, y21, eps, old = main()
    ev = P.index >= EVAL0; tr = (P.index >= TRAIN[0]) & (P.index <= TRAIN[1]); te = (P.index >= TEST[0]) & (P.index <= TEST[1])
    S = {'NEW score': new_score(P), 'NEW score + breadth': new_score(P, ['breadth_divergence']),
         'Current sheet score (rebuilt)': old}
    L = ['# Crash engine backtest (free data, ' + ('Sensex/NIFTY 50, Jul 1998' if LONG else 'NIFTY 50, Oct 2007') + ' to Dec 2026)', '',
         f'10%+ NIFTY falls in this period: {len(eps)} ({sum(eps.hit < TEST[0])} in the first half, {sum(eps.hit >= TEST[0])} in the second). '
         f'On an average day the chance of a 10% fall within 3 months is {100*y63[ev].mean():.0f}%. Halves: {TRAIN[0][:4]}-{TRAIN[1][:4]} and {TEST[0][:4]}-{TEST[1][:4]}.', '',
         ('' if LONG else '**Verdict (5 Dec 2026):** no free input predicts a 10% fall in advance reliably. Every score mostly lights up once a fall is already '
         'about 8-11% under way. The current sheet score is worse than a coin toss since 2017 (AUC 0.36) and its BUY/SELL flips ~30 times a year '
         'with 83% false alarms. The NEW 5-input stress score ranks 1-month risk well in both halves (AUC 0.77 / 0.73) and changes level ~1.5 times '
         'a year, so it is kept as an info gauge. On MID 10 it helps only at one threshold (65/55: +1.2 pts/yr) and not at its neighbours '
         '(60/50: -0.5, 70/55: -0.1, 75/60: -0.1), so MID 10 is unchanged. The only input that came BEFORE falls is breadth divergence '
         '(NIFTY near its high while under half of stocks are above their 200-DMA): 4 of 10 falls since 2014, ~3 months ahead, but 70-80% false-alarm spells; shown as an early-warning flag.'), '',
         ('Data (30-year run): Sensex from Jul 1997, NIFTY 50 from Sep 2007, US VIX and S&P 500 from 1990, emerging markets = Vanguard VEIEX before EEM (2003), rupee from Dec 2003 only (FRED unreachable), India VIX from 2008, NSE bhavcopy breadth from 1996 (built here; matches the 2013+ series at 0.99 correlation). The rebuilt sheet score needs India VIX, so it only means something from 2008. P/E, India bond yield and FII flows are not tested. ' if LONG else '') + 'Data: Yahoo (NIFTY 50 from 2007 with Sensex before, India VIX, INR, DXY, gold, silver, Brent, US 10y, US VIX, S&P 500, HYG, EEM) and NSE bhavcopy breadth (2013+). '
         'FRED and niftyindices P/E were blocked from GitHub, and no free FII history exists, so P/E, India bond yield and FII flows are not tested '
         '(the rebuilt sheet score uses P/E 22, FII 0 and India 10y 6.8 as neutral values).', '',
         '## How well each score ranks risky days (AUC: 0.5 = coin toss, 1.0 = perfect)', '',
         '| Score | 3-month fall, 1st half | 3-month fall, 2nd half | 1-month fall, 1st half | 1-month fall, 2nd half |', '|---|---|---|---|---|']
    for k, s in S.items():
        L.append(f'| {k} | {auc(s[tr], y63[tr]):.2f} | {auc(s[te], y63[te]):.2f} | {auc(s[tr], y21[tr]):.2f} | {auc(s[te], y21[te]):.2f} |')
    L += ['', '## Calibration: chance of a 10% fall in the next 3 months by NEW score level', '', '| Level | Score | Days % | 1st half % | 2nd half % | All % |', '|---|---|---|---|---|---|']
    ns = S['NEW score']; edges = [t for t, _ in LEVELS] + [101]
    for i, (t, lab) in enumerate(LEVELS):
        m = ev & (ns >= t) & (ns < edges[i + 1])
        L.append(f'| {lab} | {t}-{edges[i+1]-1} | {100*m.sum()/ns[ev].notna().sum():.0f} | {100*y63[m & tr].mean():.0f} | {100*y63[m & te].mean():.0f} | {100*y63[m].mean():.0f} |')
    # warnings
    W = {'NEW score HIGH (on >= 75 for 3 days, off < 60 for 3 days)': hysteresis(ns, 75, 60),
         'NEW score ELEVATED+ (on >= 65, off < 55)': hysteresis(ns, 65, 55),
         'NEW + breadth HIGH (on >= 75, off < 60)': hysteresis(S['NEW score + breadth'], 75, 60),
         'Current sheet: ELEVATED or worse (score >= 5.5)': (old >= 5.5).astype(float).where(old.notna()),
         'Current sheet BUY/SELL: SELL in last 5 days': F['sheet_sell_signal'],
         'NIFTY below 200-day average': (px < px.rolling(200).mean()).astype(float),
         'Early warning: NIFTY within 5% of 52w high and breadth < 50% (3 days)': hysteresis(((-F['off_52w_high'] > -5) & (-F['breadth200_weak'] < 50)).astype(float).where(F['breadth200_weak'].notna()) * 100, 50, 50)}
    L += ['', '## Warnings: hit rate, false alarms, lead time, flips', '',
          '| Warning | Falls warned | Median lead (days before -10%) | Fall already at warning % | Warning days followed by 10% fall % | Other days % | Spells | False-alarm spells % | Time in warning % | Flips/yr | NIFTY, half to cash: CAGR % / max fall % |',
          '|---|---|---|---|---|---|---|---|---|---|---|']
    base = overlay(px[ev], pd.Series(0, px[ev].index))
    for k, w in W.items():
        w = w[ev]; r = warn_stats(w, y63, eps, px); o = overlay(px[ev], w.fillna(0))
        L.append(f"| {k} | {r['falls_warned']} | {r['median_lead_days']:.0f} | {r['fall_already_at_warning_%']} | {r['warning_days_followed_by_10%_fall_%']} | {r['normal_days_followed_by_10%_fall_%']} | {r['warning_spells']} | {r['false_alarm_spells_%']} | {r['time_in_warning_%']} | {r['flips_per_year']} | {o[0]} / {o[1]} |")
    L.append(f'| Stay invested | | | | | | | | | | {base[0]} / {base[1]} |')
    # MID 10 overlay: warning moves half of what is in stocks to GOLDBEES (on top of the existing breadth rule)
    try:
        m = pd.read_csv(os.path.join(R, 'mid10_nav_0_10.csv'), parse_dates=['date']).set_index('date')
        rm = m['mid10'].pct_change().fillna(0); rg = m['gold'].pct_change().fillna(0); rg[rg.abs() > 0.5] = 0   # GOLDBEES 1:100 split, Dec 2019
        def mo(w):
            ww = w.reindex(m.index, method='ffill').shift(1).fillna(0); nav = (1 + rm * (1 - .5 * ww) + rg * .5 * ww).cumprod()
            yrs = len(nav) / 252; h = nav[nav.index >= '2021-01-01']
            return f"{100*(nav.iloc[-1]**(1/yrs)-1):.1f} / {100*(nav/nav.cummax()-1).min():.1f} / {100*((nav[nav.index<'2021-01-01'].iloc[-1]/nav.iloc[0])**(252/len(nav[nav.index<'2021-01-01']))-1):.1f} / {100*((h.iloc[-1]/h.iloc[0])**(252/len(h))-1):.1f}"
        L += ['', '## MID 10 (backtest NAV, already has its breadth->gold rule): extra switch of half the stocks to gold on warning', '',
              '| Extra rule | CAGR % / max fall % / 2015-20 % / 2021-26 % |', '|---|---|', f'| none (MID 10 today) | {mo(pd.Series(0.0, m.index))} |']
        for k in list(W)[:3] + [list(W)[3]]: L.append(f'| {k} | {mo(W[k])} |')
    except Exception as e: L.append(f'MID 10 overlay skipped: {e}')
    L += ['', '## Each input on its own (AUC)', '', pd.read_csv(os.path.join(R, f'crash_inputs{SFX}.csv')).to_markdown(index=False)]
    open(os.path.join(R, f'crash_summary{SFX}.md'), 'w').write('\n'.join(L)); print('\n'.join(L[:60]))
    return px, F, P, S, ns

if __name__ == '__main__':
    report()
