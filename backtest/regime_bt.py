#!/usr/bin/env python3
"""When to be in stocks vs cash: tests market-timing ("crash") signals built from NSE data since 2013.
Signals (computed at each close, acted on at the next close; checked daily or only on Fridays):
  nifty200    NIFTY 50 above / below its 200-day average
  br200_X     % of the 500 most-traded stocks above their 200-day average below X% -> risk off
  br50_X      same with the 50-day average
  r4_X        Stockbee 4% ratio: 10-day sum of stocks up >=4% / stocks down >=4% (500 most traded) below X
  nhnl        20-day sum of (new 52-week highs - new 52-week lows) below 0
  dd_X        NIFTY 50 more than X% below its 52-week high AND below its 200-day average
  combo_K     risk off when at least K of [nifty200, br200_40, nhnl, r4_0.8] are bearish
Risk off -> 50% or 0% in stocks. Cash earns 6%/yr. Applied to (a) NIFTY 500 index (price; 0.1% per switch; no tax)
and (b) the MID+SMALL 20 and MID 10 Calm Trend portfolios (after tax, rebalance day 1; an exposure change triggers a re-rank).
Also lists every NIFTY 500 fall of 15%+ and how much of it each signal avoided."""
import os, sys, json, math, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import core, stop_bt as sb

RES = sb.RES; CASH = 0.06

def breadth(A, H, Lo, TV):
    Cf = A.ffill(limit=5)
    adv = TV.rolling(20, min_periods=15).median()
    n = Cf.notna().rolling(260, min_periods=1).sum()
    top = adv.where((n >= 200) & (Cf >= 20)).rank(axis=1, ascending=False) <= 500
    d200 = Cf.rolling(200, min_periods=180).mean(); d50 = Cf.rolling(50, min_periods=45).mean()
    r = Cf.pct_change(fill_method=None)
    hi = Cf.rolling(252, min_periods=200).max(); lo = Cf.rolling(252, min_periods=200).min()
    cnt = top.sum(axis=1).replace(0, np.nan)
    B = pd.DataFrame(index=A.index)
    B['br200'] = 100 * ((Cf > d200) & top).sum(axis=1) / cnt
    B['br50'] = 100 * ((Cf > d50) & top).sum(axis=1) / cnt
    up = ((r >= 0.04) & top).sum(axis=1); dn = ((r <= -0.04) & top).sum(axis=1)
    B['r4'] = up.rolling(10).sum() / dn.rolling(10).sum().replace(0, np.nan)
    nh = ((Cf >= hi) & top).sum(axis=1); nl = ((Cf <= lo) & top).sum(axis=1)
    B['nhnl'] = (nh - nl).rolling(20).sum()
    adv_n = ((r > 0) & top).sum(axis=1); dec_n = ((r < 0) & top).sum(axis=1)
    B['adv_ratio_ema10'] = (adv_n / (adv_n + dec_n).replace(0, np.nan)).ewm(span=10, adjust=False).mean()   # Zweig
    net = (adv_n - dec_n).astype(float); B['mcclellan'] = net.ewm(span=19, adjust=False).mean() - net.ewm(span=39, adjust=False).mean()
    B['nh_pct'] = 100 * nh / cnt; B['nl_pct'] = 100 * nl / cnt
    return B

def hold_for(trigger, days):
    """True for `days` trading days after each trigger day."""
    return trigger.astype(int).rolling(days, min_periods=1).max().astype(bool)

def signals(B, I, X=None):
    n = I['NIFTY50']; d200 = n.rolling(200, min_periods=180).mean(); hi = n.rolling(252, min_periods=200).max()
    d50 = n.rolling(50, min_periods=45).mean()
    bear = {'nifty200': n < d200}
    bear['cross50_200'] = d50 < d200                                   # 'death cross'
    me = n.groupby(n.index.to_period('M')).transform('last'); mlast = n.index.isin(n.groupby(n.index.to_period('M')).tail(1).index)
    m = n[mlast]; sma10 = m.rolling(10, min_periods=10).mean()
    bear['faber_10m'] = (m < sma10).reindex(n.index).ffill().astype('boolean').fillna(False).astype(bool)   # Faber: month-end close vs 10-month average
    bear['dualmom_12m'] = (n / n.shift(252) - 1) < 0.06                 # Antonacci: 12-month return below cash
    # Hindenburg Omen: many new highs AND new lows, index above its 50-day average, McClellan negative -> 30 trading days risk off
    omen = (B['nh_pct'] > 2.8) & (B['nl_pct'] > 2.8) & (n > d50) & (B['mcclellan'] < 0)
    bear['hindenburg_30d'] = hold_for(omen.fillna(False), 30)
    # Zweig breadth thrust: 10-day EMA of advancers share goes from < 0.40 to > 0.615 within 10 days -> risk ON for 60 days
    zw = (B['adv_ratio_ema10'] > 0.615) & (B['adv_ratio_ema10'].rolling(10).min() < 0.40)
    zweig_on = hold_for(zw.fillna(False), 60)
    bear['nifty200_zweig'] = (n < d200) & ~zweig_on
    for x in [30, 40, 50]: bear[f'br200_{x}'] = B['br200'] < x
    for x in [30, 40]: bear[f'br50_{x}'] = B['br50'] < x
    for x in [0.6, 0.8, 1.0]: bear[f'r4_{x}'] = B['r4'] < x
    bear['nhnl'] = B['nhnl'] < 0
    for x in [10, 15, 20]: bear[f'dd_{x}'] = (n < hi * (1 - x / 100)) & (n < d200)
    k = bear['nifty200'].astype(int) + bear['br200_40'].astype(int) + bear['nhnl'].astype(int) + bear['r4_0.8'].astype(int)
    for K in [2, 3]: bear[f'combo_{K}'] = k >= K
    if X is not None and 'PE' in X and X['PE'].notna().sum() > 1000:
        pe = X['PE'].dropna(); pe = pe[~pe.index.duplicated()]
        pct = pe.rolling(1260, min_periods=750).apply(lambda a: (a[-1] >= a).mean(), raw=True)   # percentile vs last 5 years
        pe_d = pe.reindex(n.index).ffill(); pct_d = pct.reindex(n.index).ffill()
        for q in [0.8, 0.9]: bear[f'pe_pct{int(q*100)}'] = pct_d >= q
        for a in [24, 26]: bear[f'pe_above{a}'] = pe_d > a
        bear['pe_pct80_and_nifty200'] = (pct_d >= 0.8) & (n < d200)
        k2 = (pct_d >= 0.8).astype(int) + (n < d200).astype(int) + (B['br200'] < 40).astype(int)
        bear['val_trend_breadth_2of3'] = k2 >= 2
        if 'Y10' in X and X['Y10'].notna().sum() > 60:
            y10 = X['Y10'].dropna().resample('D').ffill().reindex(n.index).ffill()
            gap = 100 / pe_d - y10                                      # earnings yield minus 10-year bond yield (%)
            gp = gap.rolling(1260, min_periods=750).apply(lambda a: (a[-1] <= a).mean(), raw=True)
            bear['yield_gap_low20'] = gp <= 0.2
            bear['yield_gap_low20_and_nifty200'] = (gp <= 0.2) & (n < d200)
    if X is not None and 'VIX' in X and X['VIX'].notna().sum() > 1000:
        vix = X['VIX'].reindex(n.index).ffill()
        bear['vix25_and_nifty200'] = (vix > 25) & (n < d200)
        bear['vix_rising'] = vix > vix.rolling(50, min_periods=40).mean() * 1.3
    return {s: v.fillna(False).astype(bool) for s, v in bear.items()}

def weekly(b):
    """Only change state on Fridays (last trading day of each week)."""
    wk = b.index.to_period('W'); last = pd.Series(b.index, index=b.index).groupby(wk).transform('max') == b.index
    return b.where(last).ffill().fillna(False).astype(bool)

def index_run(px, bear, off_level):
    e = np.where(bear.shift(1).fillna(False).values, off_level, 1.0)   # act at the next close
    r = px.pct_change().fillna(0).values; c = (1 + CASH) ** (1 / 252) - 1
    sw = np.abs(np.diff(np.r_[1.0, e])) * 0.001
    nav = np.cumprod(1 + e * r + (1 - e) * c - sw)
    return pd.Series(nav, index=px.index), int((np.diff(e) != 0).sum())

def falls(px, min_fall=0.15):
    """Peak-to-trough falls of at least min_fall (peak = running high; trough = lowest point before recovering to the peak)."""
    out = []; peak_i = 0; trough_i = 0; in_fall = False; v = px.values
    for i in range(1, len(v)):
        if v[i] >= v[peak_i]:
            if in_fall and v[trough_i] / v[peak_i] - 1 <= -min_fall: out.append((px.index[peak_i], px.index[trough_i], v[trough_i] / v[peak_i] - 1))
            peak_i = i; trough_i = i; in_fall = False
        elif v[i] < v[trough_i] or not in_fall:
            if v[i] < v[trough_i] or trough_i == peak_i: trough_i = i
            in_fall = v[trough_i] / v[peak_i] - 1 < 0
    if in_fall and v[trough_i] / v[peak_i] - 1 <= -min_fall: out.append((px.index[peak_i], px.index[trough_i], v[trough_i] / v[peak_i] - 1))
    return out

if __name__ == '__main__':
    t0 = time.time()
    c, A, O, H, Lo, TV, I = sb.load(); sb.log('panel', A.shape)
    B = breadth(A, H, Lo, TV); B.to_csv(os.path.join(RES, 'regime_breadth_daily.csv'))
    xp = os.path.join(sb.DATA, 'extra.csv')
    X = pd.read_csv(xp, index_col=0, parse_dates=True) if os.path.exists(xp) else None
    if X is not None: sb.log('extra data', {k: int(X[k].notna().sum()) for k in X.columns})
    bear = signals(B, I, X)
    p500 = I['NIFTY500'].dropna(); p500 = p500[p500.index >= sb.TRADE_FROM]
    dates = A.index; start = sb.TRADE_FROM
    rows = []; fl = falls(p500)
    hold, _ = index_run(p500, pd.Series(False, index=p500.index), 1.0)
    variants = [('stay invested', None, 'daily', 1.0)]
    for s in bear:
        for freq in ['daily', 'weekly']:
            for off in [0.5, 0.0]: variants.append((s, s, freq, off))
    fall_rows = []
    for name, s, freq, off in variants:
        if s is None: b = pd.Series(False, index=p500.index)
        else:
            b = bear[s].reindex(p500.index).fillna(False)
            if freq == 'weekly': b = weekly(b)
        nav, sw = index_run(p500, b, off); st, _ = sb.stats(nav)
        avoided = []
        for pk, tr, f in fl:
            seg = nav[(nav.index >= pk) & (nav.index <= tr)]; sf = seg.iloc[-1] / seg.iloc[0] - 1 if len(seg) > 1 else 0
            avoided.append(1 - sf / f if f else np.nan)
            fall_rows.append({'signal': name, 'check': freq, 'risk_off_stocks_%': int(off * 100), 'peak': pk.date(), 'trough': tr.date(), 'nifty500_fall_%': round(100 * f, 1), 'strategy_fall_%': round(100 * sf, 1)})
        rows.append({'applied_to': 'NIFTY 500', 'signal': name, 'check': freq, 'risk_off_stocks_%': int(off * 100), **st, 'switches_per_year': sw / ((p500.index[-1] - p500.index[0]).days / 365.25),
                     'time_risk_off_%': 100 * b.mean(), 'avg_fall_avoided_%': 100 * np.nanmean(avoided) if avoided else np.nan})
    sb.log('index variants done', len(variants))
    # momentum portfolios: same simulator as the stop-loss test, rebalance day 1
    rk = json.load(open(os.path.join(sb.DATA, 'ranks_v1.json'))); ranks = {u: {int(d): v for d, v in x.items()} for u, x in rk.items()}
    Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy()
    mk = pd.Series(range(len(dates)), index=dates); monthly = set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(0).values)
    keep_sig = [k for k in ['nifty200', 'nifty200_zweig', 'faber_10m', 'cross50_200', 'dualmom_12m', 'br200_40', 'br50_30', 'r4_0.8', 'nhnl', 'dd_10',
                            'hindenburg_30d', 'combo_2', 'combo_3', 'pe_pct80', 'pe_pct80_and_nifty200', 'val_trend_breadth_2of3',
                            'yield_gap_low20_and_nifty200', 'vix25_and_nifty200'] if k in bear]
    for pname, u, N in [('MID+SMALL 20', 'midsmall', 20), ('MID 10', 'mid', 10)]:
        for s in [None] + keep_sig:
            for freq in (['daily'] if s is None else ['daily', 'weekly']):
                for off in ([1.0] if s is None else [0.5, 0.0]):
                    if s is None: e = np.ones(len(dates)); sig = monthly
                    else:
                        b = bear[s].reindex(dates).fillna(False)
                        if freq == 'weekly': b = weekly(b)
                        e = np.where(b.values, off, 1.0)
                        ch = set(int(i) for i in np.nonzero(np.diff(e) != 0)[0] + 1)
                        sig = monthly | ch
                    nav, tr, ns, tax = sb.simulate(dates, Cx, Ox, Hx, Lx, None, ranks[u], e, sig, N, None, False, True, cash_rate=CASH)
                    st, _ = sb.stats(nav)
                    rows.append({'applied_to': pname, 'signal': s or 'stay invested (no market rule)', 'check': freq, 'risk_off_stocks_%': int(off * 100), **st,
                                 'switches_per_year': np.nan, 'time_risk_off_%': np.nan if s is None else 100 * np.mean(e < 1), 'avg_fall_avoided_%': np.nan})
        sb.log(pname, 'done', f'{time.time()-t0:.0f}s')
    R = pd.DataFrame(rows); R.to_csv(os.path.join(RES, 'regime_summary.csv'), index=False)
    pd.DataFrame(fall_rows).to_csv(os.path.join(RES, 'regime_falls.csv'), index=False)
    pct = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
    L = ['# Market-timing ("crash") signals: stocks vs cash', '', f'NIFTY 500 falls of 15%+ since 2015: ' + '; '.join(f'{a.date()} to {b.date()} ({100*f:.0f}%)' for a, b, f in fl), '',
         '| Applied to | Signal | Check | Stocks when risk-off % | CAGR % | Max fall % | Worst year % | Sharpe | 2015-20 % | 2021-now % | Time risk-off % | Switches/yr | Avg fall avoided % |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for _, r in R.iterrows():
        f1 = lambda x: '' if pd.isna(x) else f'{x:.1f}'
        L.append(f"| {r['applied_to']} | {r['signal']} | {r['check']} | {r['risk_off_stocks_%']} | {pct(r['cagr'])} | {pct(r['maxdd'])} | {pct(r['worst_year'])} | {r['sharpe']:.2f} | "
                 f"{pct(r['cagr_2015_20'])} | {pct(r['cagr_2021_now'])} | {f1(r['time_risk_off_%'])} | {f1(r['switches_per_year'])} | {f1(r['avg_fall_avoided_%'])} |")
    last = B.dropna().iloc[-1]
    L += ['', f"Latest ({B.dropna().index[-1].date()}): % above 200-DMA {last['br200']:.0f}, above 50-DMA {last['br50']:.0f}, 4% ratio (10d) {last['r4']:.2f}, NH-NL (20d) {last['nhnl']:.0f}. "
          'Bearish now: ' + ', '.join(s for s, v in bear.items() if bool(v.iloc[-1]))]
    open(os.path.join(RES, 'regime_summary.md'), 'w').write('\n'.join(L) + '\n')
    sb.log('done', time.time() - t0)
