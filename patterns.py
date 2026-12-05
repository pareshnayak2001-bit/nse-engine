#!/usr/bin/env python3
"""📐 PATTERNS — info-only scanner of stocks that are tightening, for the live app's Patterns tab (state/patterns.csv).
Never trades and never changes MID 10. VCP-style breakouts lost to the momentum system in the 2015-2026 backtest
(best ~8.6%/yr vs 17-25%), so these are setups to look at on a chart, not signals.

Patterns (latest day; liquid stocks only: >= Rs 5 Cr/day median traded value, price >= 50):
  VCP setup      uptrend template, 60-day base <= 35% deep, three 20-day ranges shrinking, last 10 days <= 12%, volume drying up, close within 8% of the base high
  Volume breakout close above the prior 60-day high in the last 5 days on >= 1.5x average volume, uptrend template
  Cup & handle   rounded 12-35% cup over ~3-6 months, right side back near the left lip, short handle (<= 12% pullback) in the upper half, above the 200-day average
  Flat base      last 25 days within 15%, after a prior advance (6-month return >= 20%), above the 200-day average
  3 weeks tight  last three weekly closes within 1.5% of each other, above the 50-day average
  NR7 / inside   today's range is the narrowest of 7 days, or an inside day, in an uptrend (above 50- and 200-day averages)
  Squeeze        10-day average range < 55% of the 50-day average range, within 15% of the 52-week high, above the 50-day average
"""
import os, numpy as np, pandas as pd
import core

OUT = core.paper_path('patterns.csv')


def main():
    c = core.cfg(); core.setup_logging(c, 'patterns')
    O = core.build_ohlv(c, cal_days=420)
    C, H, L, V = O['Close'], O['High'], O['Low'], O['Volume']
    H = H.reindex_like(C).fillna(C); L = L.reindex_like(C).fillna(C); V = V.reindex_like(C)
    t = C.index[-1]; n = len(C)
    if n < 210: core.log.warning('patterns: only %d days of data', n); return
    Cf = C.ffill(limit=5)
    last = lambda X: X.iloc[-1]
    s50, s150, s200 = last(Cf.rolling(50, min_periods=45).mean()), last(Cf.rolling(150, min_periods=135).mean()), Cf.rolling(200, min_periods=180).mean()
    s200n, s200o = last(s200), s200.iloc[-22]
    hi52, lo52 = last(Cf.rolling(252, min_periods=200).max()), last(Cf.rolling(252, min_periods=200).min())
    px = last(Cf)
    adv = last((C * V).rolling(20, min_periods=15).median())
    ok = (adv >= 5e7) & (px >= 50)
    trend = (px > s50) & (s50 > s150) & (s150 > s200n) & (s200n > s200o) & (px >= 1.25 * lo52) & (px >= 0.75 * hi52)
    r6 = px / Cf.iloc[-127] - 1
    v50 = V.iloc[-51:-1].mean(); v10 = V.iloc[-10:].mean()
    rng = lambda a, b: (H.iloc[a:b].max() - L.iloc[a:b].min()) / H.iloc[a:b].max()
    rows = []
    add = lambda s, pat, pivot, detail, **k: rows.append(dict(symbol=s, pattern=pat, close=round(float(px[s]), 2), pivot=round(float(pivot), 2) if pivot else '',
                                                             to_pivot=round(100 * (pivot / px[s] - 1), 1) if pivot else '', detail=detail,
                                                             r6=round(100 * float(r6[s]), 1) if pd.notna(r6[s]) else '', cr_day=round(float(adv[s]) / 1e7, 1), date=str(t.date()), **k))

    # VCP setup + breakout
    piv = H.iloc[-61:-1].max(); blo = L.iloc[-61:-1].min(); depth = (piv - blo) / piv
    r1, r2, r3 = rng(-60, -40), rng(-40, -20), rng(-20, None); r10 = rng(-10, None)
    setup = ok & trend & (depth <= .35) & (r1 > r2) & (r2 > r3) & (r10 <= .12) & (v10 < v50) & (px <= piv) & (px >= .92 * piv)
    for s in setup[setup.fillna(False)].index:
        add(s, 'VCP setup', piv[s], f'base {depth[s] * 100:.0f}% deep, ranges {r1[s] * 100:.0f}% → {r2[s] * 100:.0f}% → {r3[s] * 100:.0f}%, volume {v10[s] / v50[s]:.1f}x', tight=round(100 * float(r10[s]), 1))
    for k in range(1, 6):
        i = n - k; pv = H.iloc[i - 60:i].max(); va = V.iloc[i - 50:i].mean()
        bo = ok & trend & (C.iloc[i] > pv) & (V.iloc[i] >= 1.5 * va) & (px >= .97 * pv) & (px <= 1.10 * pv)
        for s in bo[bo.fillna(False)].index:
            if not any(r['symbol'] == s and r['pattern'] == 'Volume breakout' for r in rows):
                add(s, 'Volume breakout', pv[s], f'broke out {C.index[i].date()} on {V.iloc[i][s] / va[s]:.1f}x volume', days=k - 1)

    # Cup & handle (heuristic)
    W = 130
    for s in C.columns[(ok & (px > s200n)).fillna(False)]:
        h = H[s].iloc[-W:].values; l = L[s].iloc[-W:].values; cl = Cf[s].iloc[-W:].values
        if np.isnan(h).sum() > 10: continue
        li = int(np.nanargmax(h[:W - 35])); lip = h[li]
        if li > W - 45: continue
        bi = li + int(np.nanargmin(l[li:W - 10])); bot = l[bi]; d = 1 - bot / lip
        if not (.12 <= d <= .35) or bi - li < 15 or (W - bi) < 20: continue
        rh_i = bi + int(np.nanargmax(h[bi:])); rh = h[rh_i]
        if rh < .90 * lip or rh > 1.05 * lip: continue
        hd = W - 1 - rh_i
        if not (4 <= hd <= 20): continue
        hl = np.nanmin(l[rh_i:]); hdep = 1 - hl / rh
        if hdep > .12 or hl < bot + (lip - bot) / 2 or cl[-1] < hl: continue
        add(s, 'Cup & handle', max(lip, rh), f'cup {d * 100:.0f}% deep over {W - li} days, handle {hdep * 100:.0f}% over {hd} days', tight=round(100 * hdep, 1))

    # Flat base
    f25 = rng(-25, None)
    flat = ok & (f25 <= .15) & (r6 >= .20) & (px > s200n)
    for s in flat[flat.fillna(False)].index:
        if not any(r['symbol'] == s and r['pattern'].startswith('VCP') for r in rows):
            add(s, 'Flat base', H[s].iloc[-25:].max(), f'25 days within {f25[s] * 100:.1f}% after +{r6[s] * 100:.0f}% in 6 months', tight=round(100 * float(f25[s]), 1))

    # 3 weeks tight
    wk = Cf.resample('W-FRI').last().iloc[-3:]
    if len(wk) == 3:
        sp = (wk.max() - wk.min()) / wk.max()
        tw = ok & (sp <= .015) & (px > s50)
        for s in tw[tw.fillna(False)].index:
            add(s, '3 weeks tight', H[s].iloc[-15:].max(), f'last 3 weekly closes within {sp[s] * 100:.1f}%', tight=round(100 * float(sp[s]), 2))

    # NR7 / inside day
    R = (H - L).iloc[-7:]
    nr7 = R.iloc[-1] <= R.min()
    inside = (H.iloc[-1] <= H.iloc[-2]) & (L.iloc[-1] >= L.iloc[-2])
    up = ok & (px > s50) & (px > s200n)
    for s in up[(up & (nr7 | inside)).fillna(False)].index:
        kind = ' + '.join(x for x, f in [('NR7', nr7[s]), ('inside day', inside[s])] if f)
        add(s, 'NR7 / inside', H[s].iloc[-1], f'{kind}: today\'s range {R.iloc[-1][s] / px[s] * 100:.1f}%', tight=round(100 * float(R.iloc[-1][s] / px[s]), 2))

    # Squeeze
    ar = (H - L) / Cf
    sq_ = ar.iloc[-10:].mean() / ar.iloc[-50:].mean()
    sq = ok & (sq_ < .55) & (px >= .85 * hi52) & (px > s50)
    for s in sq[sq.fillna(False)].index:
        add(s, 'Squeeze', hi52[s], f'daily range shrank to {sq_[s] * 100:.0f}% of normal, {100 * (1 - px[s] / hi52[s]):.1f}% below 52-week high', tight=round(100 * float(sq_[s]), 0))

    P = pd.DataFrame(rows)
    if P.empty: P = pd.DataFrame(columns=['symbol', 'pattern', 'close', 'pivot', 'to_pivot', 'detail', 'r6', 'cr_day', 'date', 'tight', 'days'])
    P['hits'] = P.groupby('symbol')['symbol'].transform('count')
    P.sort_values(['pattern', 'hits', 'r6'], ascending=[True, False, False]).to_csv(OUT, index=False)
    core.log.info('patterns %s: %s', t.date(), P['pattern'].value_counts().to_dict())


if __name__ == '__main__':
    main()
