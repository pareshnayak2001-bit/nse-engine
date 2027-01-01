#!/usr/bin/env python3
"""🚨 Intraday emergency check for the real-money stocks, MID 10 and since 1 Jan 2027 GROWTH 10 (29 Nov 2026, PARESH asked): runs ~11:30 AM and ~2:30 PM IST on weekdays.
Live price (Yahoo, ~15 min delayed): down >= 12% vs yesterday's close, or >= 20% vs the close 3 sessions ago -> Telegram.
Today's NSE announcements with red-flag words (same list as alerts.py) -> Telegram.
Never sells: the weekly SuperTrend exit stays the rule. Each alert is sent once (state/intraday_sent.json)."""
import os, json, datetime as dt
import numpy as np, pandas as pd
import core, outputs, alerts

def escape_check(c):
    """🚪 31 Dec 2026 (PARESH): NIFTY 50 at or below the level that turns the 7% crash signal on -> one Telegram message a day."""
    try:
        import yfinance as yf, escape_plan
        today = dt.date.today(); sp = core.paper_path('intraday_sent.json'); sent = json.load(open(sp)) if os.path.exists(sp) else {}
        if f'escape|{today}' in sent: return
        y = yf.download('^NSEI', period='10d', interval='1d', auto_adjust=False, progress=False)['Close'].squeeze().dropna()
        if len(y) < 2 or y.index[-1].date() != today: return          # market closed
        msg = escape_plan.intraday(float(y.iloc[-1]), y.index[-2].date()); core.log.info('escape: NIFTY %.0f%s', float(y.iloc[-1]), ' -> warning' if msg else '')
        if msg: outputs.telegram(c, msg); sent[f'escape|{today}'] = str(today); json.dump(sent, open(sp, 'w'), indent=1)
    except Exception as e: core.log.warning('escape check: %s', e)

def main():
    c = core.cfg(); core.setup_logging(c, 'intraday'); escape_check(c)
    owners = {}
    for name, ids in alerts.GROUPS:      # the same real-money books as the evening alerts
        for s in alerts.watched(c, ids)[2]: owners.setdefault(s, []).append(name)
    syms = sorted(owners); tag = lambda s: f"{s} [{' + '.join(owners[s])}]"
    if not syms: core.log.info('intraday: no stocks'); return
    today = dt.date.today(); sp = core.paper_path('intraday_sent.json')
    sent = json.load(open(sp)) if os.path.exists(sp) else {}
    sent = {k: v for k, v in sent.items() if v >= str(today - dt.timedelta(days=10))}
    new = []
    def alert(key, text):
        if key not in sent: new.append(text); sent[key] = str(today)
    import yfinance as yf
    tick = {s: s + '.NS' for s in syms}
    y = yf.download(list(tick.values()), period='10d', interval='1d', auto_adjust=False, progress=False, group_by='ticker', threads=True)
    live_day = None; SPL = {s: list(zip(g['ex_date'], g['factor'])) for s, g in core.load_splits().groupby('symbol')}
    for s, tk in tick.items():
        try:
            cl = (y[tk]['Close'] if isinstance(y.columns, pd.MultiIndex) else y['Close']).dropna()
            if len(cl) < 5: continue
            if cl.index[-1].date() != today: continue          # market closed / no live bar yet
            live_day = today
            for d0, v in SPL.get(s, []):          # split / bonus in these days and Yahoo has not restated the older closes yet: not a crash
                k = next((i for i in range(1, len(cl)) if cl.index[i].tz_localize(None).normalize() >= d0 > cl.index[i - 1].tz_localize(None).normalize()), None)
                if k and abs(np.log(cl.iloc[k] / cl.iloc[k - 1] / v)) < abs(np.log(cl.iloc[k] / cl.iloc[k - 1])): cl = pd.concat([cl.iloc[:k] * v, cl.iloc[k:]])
            now, prev, p3 = float(cl.iloc[-1]), float(cl.iloc[-2]), float(cl.iloc[-4])
            r1, r3 = now / prev - 1, now / p3 - 1
            core.log.info('%s %.2f (%+.1f%% today, %+.1f%% 3d)', s, now, 100 * r1, 100 * r3)
            if r1 <= -alerts.CRASH_1D or r3 <= -alerts.CRASH_3D:
                alert(f'crash|{s}|{today}', f"🚨 {tag(s)} is down {100*r1:+.1f}% today ({100*r3:+.1f}% in 3 days), now ₹{now:,.2f}. Check the news. "
                      "Sell only for serious news (fraud, regulator, auditor quits, default); a plain dip waits for the Friday rule."
                      + (' GROWTH 10 also sells at the close if it falls 5% or more within 3 trading days of results.' if 'GROWTH 10' in owners[s] else ''))
        except Exception as e: core.log.warning('price %s: %s', s, e)
    nse = alerts.NSE()
    try:
        A = nse.get('corporate-announcements', index='equities', from_date=alerts.F(today), to_date=alerts.F(today)) or []
        for a in A if isinstance(A, list) else []:
            s = str(a.get('symbol', '')).strip()
            if s not in syms: continue
            txt = f"{a.get('desc', '')} {a.get('attchmntText', '')}"
            if alerts.RED_FLAG.search(txt):
                alert('rf|' + str(a.get('attchmntFile') or txt[:80]), f"🚨 {tag(s)}: red-flag filing today: {txt.strip()[:200]} {a.get('attchmntFile', '')} "
                      "Read it; if it is real fraud / regulator action / auditor resignation / default, selling now is common sense.")
    except Exception as e: core.log.warning('announcements: %s', e)
    core.log.info('intraday: %d new alerts (%s)', len(new), 'market open' if live_day else 'no live prices today')
    if new:
        try: outputs.telegram(c, f"🚨 INTRADAY CHECK {dt.datetime.now():%d %b %H:%M}\n" + '\n'.join(new))
        except Exception as e: core.log.error('telegram failed: %s', e)
    json.dump(sent, open(sp, 'w'), indent=1)

if __name__ == '__main__':
    main()
