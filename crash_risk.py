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

TICKERS = {'nifty50': '^NSEI', 'sensex': '^BSESN', 'usvix': '^VIX', 'usdinr': 'INR=X', 'eem': 'EEM'}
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
    json.dump(out, open(core.paper_path('crash_risk.json'), 'w'), indent=1)
    core.log.info('crash risk: %s score %.1f level %s early %s', out['date'], out['score'], out['level'], early)
    print(json.dumps({k: v for k, v in out.items() if k != 'history'}, indent=1))

if __name__ == '__main__':
    main()
