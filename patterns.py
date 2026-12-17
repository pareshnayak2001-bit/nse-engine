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
  9 Dec 2026: Near resistance, Shakeout 200 EMA, Gap filling, IPO setup, Accumulation, Highest volume (year / quarter)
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

    # Resistance breakout: a flat ceiling hit at least 3 separate times in ~6 months, cleared in the last 3 days on more volume
    va50 = V.iloc[-53:-3].mean()
    for s in C.columns[(ok & (px > s50)).fillna(False)]:
        h = H[s].iloc[-123:-3].values
        if np.isnan(h).sum() > 10: continue
        res = np.nanmax(h); near = np.where(h >= .975 * res)[0]
        touches = 1 + int((np.diff(near) > 5).sum()) if len(near) else 0
        if touches < 3 or near[0] > len(h) - 20: continue
        c3 = Cf[s].iloc[-3:]
        if c3.max() > res and px[s] <= 1.06 * res and V[s].iloc[-3:].max() >= 1.3 * va50[s]:
            add(s, 'Resistance breakout', res, f'cleared a level touched {touches} times since {C.index[-123 + int(near[0])]:%d %b} on {V[s].iloc[-3:].max() / va50[s]:.1f}x volume')

    # RS new high before price: relative strength vs NIFTY 500 at a 52-week high while the price is still below its own high
    try:
        I = core.load_index(core.cfg())['NIFTY500'].reindex(C.index).ffill()
        rs = Cf.div(I, axis=0); rs_hi = rs.rolling(250, min_periods=200).max().iloc[-1]
        rsn = ok & (rs.iloc[-1] >= .995 * rs_hi) & (px <= .97 * hi52) & (px > s200n)
        for s in rsn[rsn.fillna(False)].index:
            add(s, 'RS high before price', hi52[s], f'beating NIFTY 500 more than any time in a year, while price is {100 * (1 - px[s] / hi52[s]):.0f}% below its high')
    except Exception as e:
        core.log.warning('RS line: %s', e)

    # Flag / pennant: a 20%+ run in about 3 weeks, then 5-12 quiet days within 12% holding the upper half, on less volume
    for k in range(5, 13):
        top_ = H.iloc[-k:].max(); bot_ = L.iloc[-k:].min()
        pole = Cf.iloc[-k - 1] / Cf.iloc[-k - 16] - 1; frng = (top_ - bot_) / top_
        fl = ok & (pole >= .20) & (frng <= .12) & (bot_ >= Cf.iloc[-k - 16] + .5 * (Cf.iloc[-k - 1] - Cf.iloc[-k - 16])) & (V.iloc[-k:].mean() < V.iloc[-k - 15:-k].mean()) & (px > s50)
        for s in fl[fl.fillna(False)].index:
            if not any(r['symbol'] == s and r['pattern'] == 'Flag / pennant' for r in rows):
                add(s, 'Flag / pennant', top_[s], f'+{pole[s] * 100:.0f}% pole, then {k} days within {frng[s] * 100:.0f}% on lighter volume', tight=round(100 * float(frng[s]), 1), days=k)

    # Gap-up on results / news: last 10 days, the low stayed above the previous day's high, close +4% or more on 2x volume, gap still held
    ann = set()
    try:
        import glob as _g
        for f in sorted(_g.glob(os.path.join(core.HERE, 'collect', 'announcements', '*.csv')))[-2:]:
            a = pd.read_csv(f, dtype=str).fillna('')
            a = a[a['category'].str.contains('results') | a['subject'].str.contains('Financial Result', case=False)]
            for sy, pb in zip(a['symbol'], a['pub']):
                d = pd.to_datetime(pb, errors='coerce')
                if sy and pd.notna(d): ann.add((sy, d.normalize()))
    except Exception: pass
    ch = Cf.pct_change(fill_method=None)
    for k in range(1, 11):
        i = n - k; va = V.iloc[i - 50:i].mean()
        gp = ok & (L.iloc[i] > H.iloc[i - 1]) & (ch.iloc[i] >= .04) & (V.iloc[i] >= 2 * va) & (px > H.iloc[i - 1])
        for s in gp[gp.fillna(False)].index:
            if any(r['symbol'] == s and r['pattern'] == 'Gap-up' for r in rows): continue
            day = C.index[i].normalize(); res_ = any((s, day - pd.Timedelta(days=dd)) in ann for dd in range(0, 4))
            add(s, 'Gap-up', H[s].iloc[i - 1], f"{'results ' if res_ else ''}gap-up {C.index[i]:%d %b}: +{ch.iloc[i][s] * 100:.0f}% on {V.iloc[i][s] / va[s]:.1f}x volume, gap still open", days=k - 1)

    # Weekly inside bar: this week's high and low inside last week's, in an uptrend
    wH, wL = H.resample('W-FRI').max(), L.resample('W-FRI').min()
    if len(wH) >= 3:
        wi = ok & (wH.iloc[-1] <= wH.iloc[-2]) & (wL.iloc[-1] >= wL.iloc[-2]) & (px > s50) & (px > s200n)
        for s in wi[wi.fillna(False)].index:
            add(s, 'Weekly inside bar', wH[s].iloc[-2], f'this week inside last week ({(wH[s].iloc[-2] - wL[s].iloc[-2]) / wH[s].iloc[-2] * 100:.0f}% range)')

    # Volume surge: today 3x+ the 50-day volume and up 3%+
    vs = ok & (V.iloc[-1] >= 3 * V.iloc[-51:-1].mean()) & (ch.iloc[-1] >= .03)
    for s in vs[vs.fillna(False)].index:
        add(s, 'Volume surge', H[s].iloc[-1], f'{V[s].iloc[-1] / V[s].iloc[-51:-1].mean():.1f}x normal volume, +{ch.iloc[-1][s] * 100:.1f}% today')

    # ── 9 Dec 2026 (ChartsMaze-style watch screens; info only — the scorecard in backtest/results/entry_bt.json says which have any edge) ──
    # Near resistance: a flat ceiling touched 3+ separate times in ~6 months, price within 5% below it, not broken yet
    for s in C.columns[(ok & (px > s50)).fillna(False)]:
        h = H[s].iloc[-123:-1].values
        if np.isnan(h).sum() > 10: continue
        res = np.nanmax(h); near = np.where(h >= .975 * res)[0]
        touches = 1 + int((np.diff(near) > 5).sum()) if len(near) else 0
        if touches >= 3 and near[0] <= len(h) - 20 and .95 * res <= px[s] < res:
            add(s, 'Near resistance', res, f'{100 * (res / px[s] - 1):.1f}% below a ceiling touched {touches} times since {C.index[-123 + int(near[0])]:%d %b}')
    # Shakeout 200 EMA: was above the 200-day EMA a month ago, closed below it in the last 5 days, back above today
    e200 = Cf.ewm(span=200, adjust=False, min_periods=180).mean()
    lowr = (Cf / e200).iloc[-6:-1].min()
    so = ok & (lowr < .99) & (px > e200.iloc[-1]) & (Cf.iloc[-26] > e200.iloc[-26])
    for s in so[so.fillna(False)].index:
        add(s, 'Shakeout 200 EMA', H[s].iloc[-6:].max(), f'dipped to {100 * (lowr[s] - 1):.1f}% under the 200-day EMA, back above it today')
    # Gap filling: a gap-up of the last 20 days (low above the previous high) that the price has come back to
    for k in range(2, 21):
        i = n - k; g = H.iloc[i - 1]
        gf = ok & (L.iloc[i] > 1.01 * g) & (Cf.iloc[i] >= 1.03 * Cf.iloc[i - 1]) & (L.iloc[-1] <= 1.02 * g) & (px >= .97 * g)
        for s in gf[gf.fillna(False)].index:
            if not any(r['symbol'] == s and r['pattern'] == 'Gap filling' for r in rows):
                add(s, 'Gap filling', g[s], f'back at the {C.index[i]:%d %b} gap ({g[s]:.1f}); a hold here keeps the gap as support', days=k - 1)
    # IPO setups: listed within about a year, a flat ceiling since listing (2+ touches) or a tight last 10 days, near the high
    nd = Cf.notna().sum(); hs = H.iloc[-1:].max()
    for s in C.columns[(ok & (nd >= 20) & (nd <= 250)).fillna(False)]:
        h = H[s].dropna().values; l = L[s].dropna().values
        if len(h) < 20: continue
        res = np.nanmax(h[:-1]); near = np.where(h[:-1] >= .975 * res)[0]; touches = 1 + int((np.diff(near) > 3).sum()) if len(near) else 0
        t10 = (np.nanmax(h[-10:]) - np.nanmin(l[-10:])) / np.nanmax(h[-10:])
        if px[s] < .85 * res or px[s] > 1.03 * res: continue
        kind = [x for x, f in [('flat ceiling (%d touches)' % touches, touches >= 2 and px[s] < res), ('tight %.0f%% last 10 days' % (100 * t10), t10 <= .10)] if f]
        if kind: add(s, 'IPO setup', res, f'listed {int(nd[s])} days ago; ' + ' + '.join(kind), tight=round(100 * float(t10), 1))
    # Accumulation (volume footprint): up-day volume 1.5x down-day volume over 50 days, in a base near the high, above the 200-day average
    upv = V.where(ch > 0, 0).iloc[-50:].sum(); dnv = V.where(ch < 0, 0).iloc[-50:].sum(); ud = upv / dnv.replace(0, np.nan)
    acc = ok & (ud >= 1.5) & (px > s200n) & (px >= .75 * hi52) & (rng(-25, None) <= .20)
    for s in acc[acc.fillna(False)].index:
        add(s, 'Accumulation', H[s].iloc[-25:].max(), f'up-day volume {ud[s]:.1f}x down-day volume over 50 days, base {100 * rng(-25, None)[s]:.0f}% deep', tight=round(float(ud[s]), 2))
    # Highest volume: the biggest volume day of the year (or quarter) in the last 5 days, on an up day
    for lab, w in (('year', 250), ('quarter', 63)):
        vm = V.iloc[-w:].max()
        for k in range(1, 6):
            hv = ok & (V.iloc[-k] >= vm) & (ch.iloc[-k] > 0)
            for s in hv[hv.fillna(False)].index:
                if not any(r['symbol'] == s and r['pattern'] == 'Highest volume' for r in rows):
                    add(s, 'Highest volume', H[s].iloc[-k], f'biggest volume of the {lab} on {C.index[-k]:%d %b} (+{100 * ch.iloc[-k][s]:.1f}%)', days=k - 1)

    P = pd.DataFrame(rows)
    if P.empty: P = pd.DataFrame(columns=['symbol', 'pattern', 'close', 'pivot', 'to_pivot', 'detail', 'r6', 'cr_day', 'date', 'tight', 'days'])
    P['hits'] = P.groupby('symbol')['symbol'].transform('count')
    P.sort_values(['pattern', 'hits', 'r6'], ascending=[True, False, False]).to_csv(OUT, index=False)
    core.log.info('patterns %s: %s', t.date(), P['pattern'].value_counts().to_dict())
    try: board(C, V, Cf)
    except Exception as e: core.log.error('universe board failed: %s', e)


def board(C, V, Cf):
    """🌐 ALL ~900 (live app Lists tab): every NIFTY Total Market stock + recent IPOs + the engine's lists, with 1/2/5/10/30/100-day
    returns, distance from the 200-day average and the 52-week high, big-volume days in the last 10 sessions and a 0-100 score
    (best first). Score = percentile blend: 100-day return 30%, 30-day 25%, 10-day 10%, above 200-day average 15%, near 52-week
    high 10%, volume behind the moves 10%. A sorting aid only (info); MID 10 keeps its own tested rule."""
    import filings_ai
    U = filings_ai.universe()
    syms = [x for x in U if x in C.columns]
    c, v = Cf[syms], V.reindex(columns=syms)
    # 17 Dec 2026 (PARESH: "why am I not getting stocks like NSE"): liquid BSE-only stocks (NSE Ltd lists only on BSE) join the board,
    # scored on the same scale. Price >= 50, 20-day median value >= Rs 10 Cr, 20+ days of trading. Info only.
    bse, isin = {}, {}
    try:
        import bse_watch
        P = bse_watch.panel(core.cfg())
        if P is not None:
            A, TV, meta = P
            A = A.reindex(c.index).ffill(limit=5); TV = TV.reindex(c.index)
            adv = TV.iloc[-20:].median(); n_ = A.notna().sum(); last = A.iloc[-1]
            ok_ = (last >= 50) & (adv >= 1e8) & (n_ >= 20) & A.iloc[-3:].notna().all()
            for code in ok_[ok_.fillna(False)].index:
                sym = str(meta.at[code, 'sym']).strip() if isinstance(meta.at[code, 'sym'], str) and meta.at[code, 'sym'].strip() else str(code)
                if sym in c.columns or sym in Cf.columns: sym = f'{sym}-BSE'
                bse[sym] = code; isin[sym] = str(meta.at[code, 'isin'])
                c = c.assign(**{sym: A[code]}); v = v.assign(**{sym: TV[code] / A[code]})
            syms = list(c.columns)
            core.log.info('universe board: +%d BSE-only stocks (%s)', len(bse), ', '.join(list(bse)[:8]))
    except Exception as e: core.log.warning('universe board: BSE-only stocks skipped (%s)', e)
    px = c.iloc[-1]
    R = {f'r{k}': 100 * (px / c.iloc[-1 - k] - 1) for k in (1, 2, 5, 10, 30, 100) if len(c) > k}
    s200 = c.rolling(200, min_periods=120).mean().iloc[-1]
    hi52 = c.rolling(252, min_periods=20).max().iloc[-1]          # 20: young listings get "from high" too (since listing)
    v50 = v.iloc[-60:-10].mean()
    rel = v.iloc[-10:] / v50                                     # volume vs the 50 days before
    chg = c.pct_change().iloc[-10:]
    big = rel.where(rel >= 2.5)
    up_vol = (rel.where(chg > 0).sum() - rel.where(chg < 0).sum()) / 10   # volume on up days minus down days
    B = pd.DataFrame({'symbol': syms, 'close': px.round(2), **{k: r.round(1) for k, r in R.items()},
                      'vs200': (100 * (px / s200 - 1)).round(1), 'off_high': (100 * (px / hi52 - 1)).round(1)}).set_index('symbol')
    bd = []
    for s in syms:
        b = big[s].dropna()
        if len(b):
            d = b.idxmax(); bd.append(f"{b.max():.1f}x {'▲' if chg.loc[d, s] > 0 else '▼'} {d:%d %b}" + (f' (+{len(b) - 1} more)' if len(b) > 1 else ''))
        else: bd.append('')
    B['bigvol'] = bd
    # RS rating 1-99 (IBD-style: 12-month return with the latest 3 months counted twice), new highs / lows today
    r_ = lambda k: px / c.iloc[-1 - k] - 1 if len(c) > k else pd.Series(np.nan, index=syms)
    # 6 Dec 2026 (PARESH): recent IPOs had no RS (no price 3-12 months back) and fell out of every scan. A stock listed
    # >= 40 trading days uses its return since listing for each period it has not lived through yet.
    first = c.apply(lambda x: x.first_valid_index()); age = c.notna().sum()
    p0 = pd.Series({s_: c.at[first[s_], s_] if pd.notna(first[s_]) else np.nan for s_ in syms})
    since = px / p0 - 1
    rk = lambda k: r_(k).where(r_(k).notna() | (age < 40), since)
    rsr = .4 * rk(63) + .2 * rk(126) + .2 * rk(189) + .2 * rk(min(252, len(c) - 2))
    B['rs'] = (rsr.rank(pct=True) * 98 + 1).round(0)
    B['r20'] = (100 * r_(20)).round(1)
    for k, n_ in [('h1m', 21), ('h6m', 126), ('h52', 252)]:
        B[k] = (px >= c.rolling(n_, min_periods=min(n_, 60)).max().iloc[-1] * .9999).astype(int)
    B['l52'] = (px <= c.rolling(252, min_periods=60).min().iloc[-1] * 1.0001).astype(int)
    # 📒 Breadth Ledger lists (8 Dec 2026): 3-month highs, 1/3/6-month lows, and 60/90-day gains for the "broad momentum" tool
    B['h3m'] = (px >= c.rolling(63, min_periods=50).max().iloc[-1] * .9999).astype(int)
    for k, n_ in [('l1m', 21), ('l3m', 63), ('l6m', 126)]:
        B[k] = (px <= c.rolling(n_, min_periods=min(n_, 60)).min().iloc[-1] * 1.0001).astype(int)
    for k in (60, 90):
        B[f'r{k}'] = (100 * r_(k)).round(1)
    B['p3m'] = c.iloc[-64].round(2) if len(c) > 64 else np.nan          # price 3 months / 1 year ago, for P/E then vs now
    B['p1y'] = c.iloc[-253].round(2) if len(c) > 253 else np.nan
    # for the app's Minervini / Darvas screens: price vs 50/150/200-day averages, 200-day slope, distance from the 52w low, volume dry-up
    ma = lambda n_: c.rolling(n_, min_periods=int(n_ * .6)).mean()
    s200s = ma(200)
    B['vs50'] = (100 * (px / ma(50).iloc[-1] - 1)).round(1); B['vs150'] = (100 * (px / ma(150).iloc[-1] - 1)).round(1)
    B['up200'] = (100 * (s200s.iloc[-1] / s200s.iloc[-22] - 1)).round(2) if len(c) > 22 else np.nan
    B['from_low'] = (100 * (px / c.rolling(252, min_periods=60).min().iloc[-1] - 1)).round(1)
    B['dry'] = (v.iloc[-10:].mean() / v.iloc[-60:-10].mean()).round(2)
    B['cr_day'] = ((c * v).iloc[-20:].median() / 1e7).round(1)
    # 17 Dec 2026: young listings (no 200-day average yet) were marked down on every trend check. age = trading days of prices;
    # vs_list / up_list = price vs the average since listing and how that average moved in a month: the app's Strength uses
    # them in place of the 200-day checks until a stock has 200 days.
    B['age'] = age.astype(int)
    em = c.expanding(min_periods=20).mean()
    B['vs_list'] = (100 * (px / em.iloc[-1] - 1)).round(1)
    B['up_list'] = (100 * (em.iloc[-1] / em.iloc[-22] - 1)).round(2) if len(c) > 22 else np.nan
    B['exch'] = ['BSE' if s in bse else 'NSE' for s in B.index]
    B['bse_code'] = [bse.get(s, '') for s in B.index]; B['isin'] = [isin.get(s, '') for s in B.index]   # app: live price via BSE_EQ|isin
    pr = lambda x: x.rank(pct=True).fillna(0)
    r100 = B.get('r100', B['r30']).where(B.get('r100', B['r30']).notna() | (age < 40), 100 * since)   # young: return since listing
    v200 = B['vs200'].where(B['vs200'].notna(), B['vs_list'])
    sc = .30 * pr(r100) + .25 * pr(B['r30']) + .10 * pr(B['r10']) + .15 * pr(v200) + .10 * pr(B['off_high']) + .10 * pr(up_vol)
    B['score'] = (100 * sc).round(0).astype(int)
    B['why'] = [U.get(s, 'bse-only' if s in bse else '') for s in B.index]
    B['date'] = str(C.index[-1].date())
    B = B.sort_values('score', ascending=False).reset_index()
    B.to_csv(core.paper_path('universe_board.csv'), index=False)
    core.log.info('universe board: %d stocks (top: %s)', len(B), ', '.join(B['symbol'].head(5)))


if __name__ == '__main__':
    main()
