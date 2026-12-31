#!/usr/bin/env python3
"""🚪 Escape plan warnings (31 Dec 2026, PARESH: "it should give indications").
The market signals are the ones MID 10 / GROWTH 10 already follow (core.exposure + core.crash_on, tested):
  breadth under 40% -> half to gold, under 25% -> all; NIFTY 50 down 7% in 5 trading days -> all gold for 20 trading days.
Every evening (called by market_monitor.py) one Telegram message when
  a signal turns on, changes or ends, and a heads-up when it gets close: breadth under 45% (or under 30% for the second step),
  NIFTY 50 down 5% in 5 trading days. A heads-up comes once, then again only after the reading has moved well away.
intraday.py adds a warning while the market is open when NIFTY is at or below the level that turns the 7% signal on.
State: state/escape_plan.json. Info only: no orders, no book changes."""
import datetime as dt, json
import core, outputs

NEAR = {'crash': (-5.0, -3.0), 'half': (45.0, 48.0), 'all': (30.0, 33.0)}      # warn at, forget at
BOOKS = 'MID 10 and GROWTH 10 send their own buy and sell list. Mutual funds stay, SIPs on.'

def read(nifty, breadth, days=5, fall=7.0, out=20):
    """nifty: daily closes (Series, oldest first); breadth: latest % of the 500 most-traded stocks above their 200-day average."""
    n = nifty.dropna(); f = 100 * (n / n.shift(days) - 1); hits = f.iloc[-(out + 1):]; hits = hits[hits <= -fall]
    step = 0 if breadth != breadth or breadth >= 40 else .5 if breadth >= 25 else 1
    S = {'date': str(n.index[-1].date()), 'nifty': round(float(n.iloc[-1]), 2), 'fall5': round(float(f.iloc[-1]), 2), 'trip': round(float(n.iloc[-days]) * (1 - fall / 100), 2),
         'breadth': round(float(breadth), 1), 'step': step, 'crash': bool(len(hits)), 'hit': str(hits.index[-1].date()) if len(hits) else None,
         'left': int(out - (len(n) - 1 - n.index.get_loc(hits.index[-1]))) if len(hits) else 0}
    S['gold'] = 1 if S['crash'] else step
    return S

def near(S, old):
    """Which signals are close. A flag stays up until the reading is well away, so a reading that hovers warns once."""
    o = (old or {}).get('near') or {}; v = {'crash': S['fall5'], 'half': S['breadth'], 'all': S['breadth']}
    return {k: bool(v[k] <= a if k == 'crash' else v[k] < a) or bool(o.get(k) and v[k] < b) for k, (a, b) in NEAR.items()}

def message(S, old):
    """Text to send, or None when nothing changed since the last run."""
    o = old or {}; g0 = o.get('gold', 0); g = S['gold']; N, on = S['near'], o.get('near') or {}; b = f"{S['breadth']:.0f}%"
    why = (f"NIFTY 50 fell 7% or more in 5 trading days (on {dt.date.fromisoformat(S['hit']):%d %b %Y}). The signal stays on for {S['left']} more trading days, longer if NIFTY falls like that again." if S['crash'] else
           f"Only {b} of the 500 most-traded stocks are above their 200-day average. " + ('Half goes back into shares at 25%, the rest at 40%.' if g == 1 else 'Go back into shares when it is 40% or more.'))
    if g > g0:
        return f"🚪🔴 ESCAPE PLAN {'ON' if not g0 else 'STEP UP'}: move {'ALL' if g == 1 else 'HALF'} of the shares you picked yourself to gold (GOLDBEES) on the next trading day.\n{why}\n{BOOKS}"
    if g < g0:
        if g: return f"🚪🟠 ESCAPE PLAN EASED: half can go back into shares on the next trading day, half stays in gold.\n{why}\n{BOOKS}"
        return f"🚪🟢 ESCAPE PLAN OFF: you can go back into shares on the next trading day.\nBreadth is {b} and NIFTY 50 is {S['fall5']:+.1f}% in 5 trading days.\n{BOOKS}"
    L = []
    if N['crash'] and not on.get('crash') and not S['crash']:
        L.append(f"NIFTY 50 is {S['fall5']:+.1f}% in 5 trading days (now {S['nifty']:,.0f}). A close at or below {S['trip']:,.0f} on the next trading day turns the signal on: all to gold.")
    if g < 1 and N['half'] and not on.get('half') and S['step'] == 0: L.append(f"{b} of the 500 most-traded stocks are above their 200-day average. Under 40% means half to gold.")
    if g < 1 and N['all'] and not on.get('all') and S['step'] == .5: L.append(f"{b} of the 500 most-traded stocks are above their 200-day average. Under 25% means all to gold.")
    return '🚪🟡 ESCAPE PLAN GETTING CLOSE. Nothing to sell yet.\n' + '\n'.join(L) if L else None

def path(): return core.paper_path('escape_plan.json')
def load():
    try: return json.load(open(path()))
    except Exception: return {}

def run(c, nifty, breadth):
    """Evening run. Returns today's reading. The state is saved only after the message went out, so a failed send is tried again."""
    old = load(); S = read(nifty, breadth); S['near'] = near(S, old); msg = message(S, old)
    if old.get('date', '') > S['date']: return old
    if msg: print(msg); outputs.telegram(c, msg)
    json.dump(S, open(path(), 'w'), indent=1); core.log.info('escape plan %s: gold %s near %s%s', S['date'], S['gold'], [k for k, v in S['near'].items() if v], ' (sent)' if msg else '')
    return S

def intraday(px, prev_day):
    """Warning while the market is open. px: live NIFTY 50, prev_day: date of the last finished session."""
    S = load()
    if not S or S.get('crash') or S.get('date') != str(prev_day) or not px or px > S['trip']: return None
    return (f"🚪🟠 ESCAPE PLAN: NIFTY 50 is at {px:,.0f}, at or below {S['trip']:,.0f}. If it closes there today, the 7% crash signal turns on tonight: "
            "all of the shares you picked yourself go to gold (GOLDBEES) on the next trading day. Nothing to sell yet; the close decides.")
