#!/usr/bin/env python3
"""Market stress score (info only) for the live app's Risk tab: writes state/crash_risk.json.
Rule tested in backtest/crash_bt.py (results: backtest/results/crash_summary.md, Dec 2026).

Score 0-100 = average of 5 risk percentiles (each vs its own history since 2005, so 80 = riskier than 80% of past days),
smoothed over 5 days: NIFTY vs 200-DMA, NIFTY 20-day swings, US VIX, rupee 3-month move, emerging markets vs 200-DMA.
Level LOW < 50 <= NORMAL < 65 <= ELEVATED < 80 <= HIGH; a level change needs 3 days in a row (fewer flips).
Early warning (separate): NIFTY within 5% of its 52-week high while under 50% of the 500 most-traded stocks are above their
200-DMA, 3 days in a row. In the test this is the only input that came BEFORE falls (4 of 10 falls since 2014, ~3 months ahead).
The score itself describes stress now; it does not predict a fall. MID 10 rules are unchanged."""
import os, sys, json, tempfile, datetime as dt
import numpy as np, pandas as pd
import core
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backtest'))
import crash_bt as cb

TICKERS = {'nifty50': '^NSEI', 'sensex': '^BSESN', 'usvix': '^VIX', 'usdinr': 'INR=X', 'eem': 'EEM', 'indiavix': '^INDIAVIX',
           'gold': 'GC=F', 'silver': 'SI=F', 'dxy': 'DX-Y.NYB', 'ust10': '^TNX', 'hyg': 'HYG'}
MEANING = {'LOW': 'Calm. 2007-2026: a 10% NIFTY fall within a month followed only ~2% of such days (5% on an average day).',
           'NORMAL': 'Usual ups and downs. 2007-2026: a 10% fall within a month followed ~6% of such days. No action.',
           'ELEVATED': 'Some stress. 2007-2026: a 10% fall within a month followed ~6% of such days, about average. No action.',
           'HIGH': 'Market under stress now, usually because a fall is already under way. Before 2017 falls often went deeper; '
                   'since 2017 such days were more often near the bottom. Not a sell signal; follow the MID 10 rules.'}

def fetch(folder):
    import yfinance as yf
    for name, t in TICKERS.items():
        y = yf.download(t, start='2000-01-01', auto_adjust=False, progress=False)
        s = y['Close'].squeeze(); s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
        s.dropna().rename('v').rename_axis('date').to_csv(os.path.join(folder, f'{name}.csv'))

def breadth(c, px):
    """% of the 500 most-traded NSE stocks above their 200-DMA (same rule as the MID 10 market filter), last 30 days."""
    A, TV = core.build_panel(c); Cf = A.ffill(limit=5)
    dma = Cf.rolling(200, min_periods=180).mean(); adv = TV.rolling(20, min_periods=15).median(); n = Cf.notna().rolling(260, min_periods=1).sum()
    top = adv.where((n >= 200) & (Cf >= 20)).rank(axis=1, ascending=False) <= 500
    return (100 * ((Cf > dma) & top).sum(axis=1) / top.sum(axis=1).replace(0, np.nan)).dropna().tail(30)

def vix_rule(v):
    """PARESH 5 Dec 2026 chose this as an INFO alert only (backtest/crash_vix_bt.py): 'exit' when India VIX jumps 5+ points in 2 days,
    'back in' when VIX is 10+ points below its peak since that exit. Replayed from 2008 so no state file is needed."""
    v = v.dropna(); jump = (v - v.shift(2)) >= 5
    state, peak, since, events = 'IN', 0.0, None, []
    for d, x in v.items():
        if state == 'IN' and jump[d]: state, peak, since = 'OUT', x, d; events.append((d, 'EXIT', x))
        elif state == 'OUT':
            peak = max(peak, x)
            if (d - since).days >= 3 and x <= peak - 10: state = 'IN'; events.append((d, 'BACK IN', x))
    return state, peak, since, events

FLOW = [('gold', 'Gold surge', True, True), ('gsr', 'Gold/silver ratio surge', True, True), ('dxy', 'Dollar index jump', True, True),
        ('ust10', 'US 10-year yield jump', True, False), ('hyg', 'Junk-bond drop (credit stress)', False, True)]

def risk_off_flow(S):
    """Info only (backtest/crash_xasset_bt.py): a 'spike' = 10-day move beyond 2 SD of its past year. 2+ of these 5 within 5 days:
    1998-2011 a 10% NIFTY fall followed within 3 months 41% of the time (33% other days); 2012-2026 18% (8%). Not a sell rule."""
    if S.get('gold') is not None and S.get('silver') is not None: S['gsr'] = (S['gold'] / S['silver']).dropna()
    hits = []
    for k, name, up, lg in FLOW:
        s = S.get(k)
        if s is None or len(s.dropna()) < 300: continue
        s = s.dropna(); ch = (np.log(s) - np.log(s.shift(10))) if lg else (s - s.shift(10))
        z = (ch - ch.rolling(252, min_periods=200).mean().shift(10)) / ch.rolling(252, min_periods=200).std().shift(10)
        sig = (z >= 2) if up else (z <= -2)
        last5 = sig[sig.index > sig.index[-1] - pd.Timedelta(days=7)]
        if last5.any(): hits.append(name)
    on = len(hits) >= 2
    return {'on': on, 'count': len(hits), 'which': hits,
            'text': (f"ON: {', '.join(hits)} in the last week. Money moving to safety. 2012-2026: a 10% NIFTY fall followed within 3 months "
                     f"18% of the time after this (8% normally); many false alarms. Info only.") if on else
                    (f"Off ({len(hits)} of 5 safety-move signals this week{': ' + hits[0] if hits else ''}).")}

def held_level(score, hold=3):
    lev = None; run = 0; prev = None; out = []
    for v in score.dropna().values:
        l = cb.level(v); run = run + 1 if l == prev else 1; prev = l
        if lev is None or (l != lev and run >= hold): lev = l
        out.append(lev)
    return pd.Series(out, index=score.dropna().index)

def main():
    c = core.cfg(); core.setup_logging(c, 'crash_risk')
    with tempfile.TemporaryDirectory() as tmp:
        fetch(tmp); cb.D = tmp
        px = cb.market(); idx = px.index[px.index >= '2005-01-01']; px = px.reindex(idx)
        al = lambda n: cb.rd(n).reindex(idx, method='ffill', limit=10)
        F = pd.DataFrame(index=idx)
        F['below_200dma'] = -(px / px.rolling(200).mean() - 1) * 100
        F['realised_vol_20d'] = px.pct_change().rolling(20).std() * np.sqrt(252) * 100
        F['us_vix'] = al('usvix')
        inr = al('usdinr'); F['rupee_weak_3m'] = (inr / inr.shift(63) - 1) * 100
        eem = al('eem'); F['em_below_200dma'] = -(eem / eem.rolling(200).mean() - 1) * 100
        iv = cb.rd('indiavix')
        flow = risk_off_flow({k: cb.rd(k) for k in ['gold', 'silver', 'dxy', 'ust10', 'hyg']})
    P = F.apply(lambda s: cb.pct_rank(s.dropna()).reindex(F.index))
    score = cb.new_score(P); lev = held_level(score)
    early, br_now = None, None
    try:
        br = breadth(c, px); hi = (px / px.rolling(252).max() - 1) * 100
        cond = (hi.reindex(br.index) > -5) & (br < 50); early = bool(cond.tail(3).all()) if len(cond) >= 3 else None
        br_now = round(float(br.iloc[-1]), 1)
    except Exception as e: core.log.warning('crash risk: breadth failed: %s', e)
    t = score.dropna().index[-1]; last = F.loc[t]
    plain = {'below_200dma': f"NIFTY {-last['below_200dma']:+.1f}% vs 200-day average",
             'realised_vol_20d': f"{last['realised_vol_20d']:.0f}% yearly swing size",
             'us_vix': f"US VIX {last['us_vix']:.1f}",
             'rupee_weak_3m': f"Rupee {'weaker' if last['rupee_weak_3m'] > 0 else 'stronger'} by {abs(last['rupee_weak_3m']):.1f}% in 3 months",
             'em_below_200dma': f"Emerging markets {-last['em_below_200dma']:+.1f}% vs 200-day average"}
    drivers = sorted([{'name': cb.LABELS[k], 'risk_pct': round(float(P.loc[t, k]), 0), 'value': plain[k]} for k in cb.FAMILIES.values()],
                     key=lambda d: -d['risk_pct'])
    hist = score.dropna().tail(260)
    out = {'date': f'{t:%Y-%m-%d}', 'score': round(float(score[t]), 1), 'level': lev.iloc[-1], 'raw_level': cb.level(score[t]),
           'meaning': MEANING[lev.iloc[-1]], 'drivers': drivers,
           'early_warning': early, 'breadth200': br_now,
           'early_warning_text': ('ON: NIFTY is near its high but fewer than half of stocks are above their 200-day average. '
                                  'Since 2014 this came before 4 of 10 falls of 10%+, about 3 months ahead, with many false alarms.') if early else
                                 ('Off: rally is broad (or NIFTY is not near its high).' if early is False else 'Not available today (breadth data missing).'),
           'levels': {'LOW': '<50', 'NORMAL': '50-64', 'ELEVATED': '65-79', 'HIGH': '80+'},
           'history': [[f'{d:%Y-%m-%d}', round(float(v), 1)] for d, v in hist.items()],
           'note': 'Info only. Backtest 2007-2026: this score describes stress now; no free input reliably predicts a 10% fall in advance. '
                   'MID 10 keeps its breadth/gold rule.'}
    try:
        st, pk, since, ev = vix_rule(iv); last = iv.dropna().index[-1]; vx = float(iv.dropna().iloc[-1])
        txt = (f'OUT since {since:%d %b %Y}: India VIX jumped 5+ points in 2 days. Back-in signal when VIX <= {pk - 10:.1f} (peak {pk:.1f} - 10). Info only.'
               if st == 'OUT' else f'IN: no sudden VIX jump. Exit signal if India VIX rises 5+ points in 2 days (now {vx:.1f}). Info only.')
        out['vix_rule'] = {'state': st, 'vix': round(vx, 2), 'peak': round(pk, 2) if st == 'OUT' else None,
                           'since': f'{since:%Y-%m-%d}' if st == 'OUT' else None, 'text': txt,
                           'last_events': [[f'{d:%Y-%m-%d}', e, round(float(x), 1)] for d, e, x in ev[-6:]]}
        if ev and ev[-1][0] == last:   # the rule fired today: one Telegram message (double runs send once)
            sp = core.paper_path('crash_vix_sent.txt'); key = f'{last:%Y-%m-%d} {ev[-1][1]}'
            if not (os.path.exists(sp) and open(sp).read().strip() == key):
                import outputs
                msg = (f'⚡ India VIX spike: {vx:.1f} (up 5+ points in 2 days). VIX-rule says EXIT. '
                       f'Back-in when VIX is 10 points below its peak. INFO ONLY: MID 10 rules unchanged.') if ev[-1][1] == 'EXIT' else \
                      (f'✅ India VIX {vx:.1f} is now 10+ points below its peak {pk:.1f}. VIX-rule says BACK IN. INFO ONLY: MID 10 rules unchanged.')
                if outputs.telegram(c, msg, bot='news'): open(sp, 'w').write(key)
    except Exception as e: core.log.warning('crash risk: VIX rule failed: %s', e)
    out['risk_off_flow'] = flow
    json.dump(out, open(core.paper_path('crash_risk.json'), 'w'), indent=1)
    core.log.info('crash risk: %s score %.1f level %s early %s', out['date'], out['score'], out['level'], early)
    print(json.dumps({k: v for k, v in out.items() if k != 'history'}, indent=1))

if __name__ == '__main__':
    main()
