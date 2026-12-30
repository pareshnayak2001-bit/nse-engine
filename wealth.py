#!/usr/bin/env python3
"""💰 Whole-wealth plan (PARESH, 5 Dec 2026): stock systems / Indian equity funds / US / gold, each with a ±5-point band. Targets: config.yaml
(40/35/10/15 at first; 40/25/10/25 from 30 Dec 2026, see backtest/lab/README.md). The first plan was tested 2015-now after tax in backtest/wealth_bt.py and backtest/gold_vcp.py (research branch claude/project-thread-g0g1v1):
20.0%/yr, worst month-end fall -14.8%; dry-powder cash, trend/rotation switching and VCP gold timing all lost.

What this step does (it never trades and never changes MID 10):
  1. Reads the values PARESH types into the sheet tab '💰 WEALTH INPUT' (created once with a template; the engine never
     overwrites what is typed there). Fallback: state/wealth_input.json.
  2. Gold crash rule, judged on month-end NIFTY 50 closes (as tested): a month ends 20%+ below NIFTY's all-time high ->
     move half the gold into MID 10 and the equity funds; a later month ends at a new all-time high -> move it back.
     Telegram when the rule switches on or off, with rupee amounts.
  3. Band check: shares vs targets. Telegram on the first run in March (the yearly check; also reminds to harvest the
     Rs 1.25 L tax-free gains for each person) and whenever the typed values change. MID 10 above 45% is always flagged.
  4. Writes the tab '💰 WEALTH PLAN' and state/wealth_status.json (used by the email section when wealth.email is true).
Env TEST_ALERT=true sends the current status to Telegram once."""
import os, json, hashlib, datetime as dt
import pandas as pd
import core, outputs

PARTS = [('mid10', 'Stock systems: MID 10 both halves + GROWTH 10 (real money, 50/50)'), ('funds', 'Indian equity mutual funds (all 3 people)'),
         ('us', 'US equity (S&P 500 fund / LRS)'), ('gold', 'Gold (GOLDBEES + gold funds)')]
LABEL = dict(PARTS)
SHORT = {'mid10': 'MID 10', 'funds': 'Equity funds', 'us': 'US', 'gold': 'Gold'}

def W(c):
    w = c.get('wealth', {}) or {}
    return {'targets': w.get('targets', {'mid10': 40, 'funds': 25, 'us': 10, 'gold': 25}), 'band': float(w.get('band', 5)),
            'mid10_cap': float(w.get('mid10_cap', 45)), 'crash_dd': float(w.get('crash_drawdown', 20)),
            'transition_until': str(w.get('transition_until', '2028-03-31')), 'input_tab': w.get('input_tab', '💰 WEALTH INPUT'), 'plan_tab': w.get('plan_tab', '💰 WEALTH PLAN'), 'email': bool(w.get('email', False))}

def money(x):
    x = float(x)
    return f'₹{x/1e5:,.2f} L' if abs(x) >= 1e5 else f'₹{x:,.0f}'

# ───────────────────────── inputs ─────────────────────────
def _num(s):
    s = str(s).replace('₹', '').replace(',', '').strip().lower()
    if not s: return None
    mult = 1
    for suf, m in [('cr', 1e7), ('l', 1e5), ('lakh', 1e5), ('k', 1e3)]:
        if s.endswith(suf): mult = m; s = s[: -len(suf)].strip(); break
    try: return float(s) * mult
    except ValueError: return None

def read_input(c, w):
    vals, updated, src = {}, '', None
    if outputs._on(c, 'sheet', 'GOOGLE_SA_JSON', 'SHEET_ID'):
        import gspread
        sh = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON']).open_by_key(os.environ['SHEET_ID'])
        try:
            ws = sh.worksheet(w['input_tab']); rows = ws.get_values(); src = 'sheet'
        except gspread.WorksheetNotFound:
            ws = sh.add_worksheet(w['input_tab'], rows=30, cols=4); rows = []
            tmpl = [['💰 WEALTH INPUT: type today\'s value of each part in column B (₹; 1250000, 12.5 L or 1.25 Cr all work). The engine only reads this tab.'],
                    ['Update it once a month or at least every March. Leave out emergency money, PPF and anything you are not investing for 20 years.'], [],
                    ['Part', 'Value ₹ (type here)', 'What to count']]
            tmpl += [[lab, '', hint] for (k, lab), hint in zip(PARTS, ['Current value of all MID 10 shares + any gold/cash the MID 10 rule holds',
                     'Invesco Mid, HDFC Mid, Bandhan Small, Invesco Small, HDFC Flexi, ICICI Flexi, Parag Parikh: you, Maa and Seema',
                     'Motilal S&P 500 fund, any US ETF or LRS account', 'GOLDBEES, gold funds (not jewellery)'])]
            tmpl += [['Updated on (date)', '', 'e.g. 2026-12-05']]
            ws.update(tmpl, 'A1', value_input_option='RAW'); src = 'sheet (template just created)'
        for r in rows:
            if len(r) < 2: continue
            for k, lab in PARTS:
                if r[0].strip() == lab: vals[k] = _num(r[1])
            if r[0].strip().lower().startswith('updated on'): updated = r[1].strip()
    if not any(v for v in vals.values()):
        p = core.paper_path('wealth_input.json')
        if os.path.exists(p):
            j = json.load(open(p)); vals = {k: _num(j.get(k, '')) for k, _ in PARTS}; updated = j.get('updated', ''); src = 'state/wealth_input.json'
    return vals, updated, src

# ───────────────────────── NIFTY month-end rule ─────────────────────────
def nifty_history(c):
    s = None
    try:
        import yfinance as yf
        y = yf.download('^NSEI', start='2007-01-01', auto_adjust=True, progress=False)
        if y is not None and len(y) > 1000:
            s = y['Close'].squeeze().dropna(); s.index = pd.to_datetime(s.index).tz_localize(None)
    except Exception as e: core.log.warning('wealth: yfinance NIFTY failed: %s', e)
    I = core.load_index(c)
    if 'NIFTY50' in I and I['NIFTY50'].notna().any():
        n = I['NIFTY50'].dropna(); n.index = pd.to_datetime(n.index)
        s = n if s is None else pd.concat([s[s.index < n.index[0]], n]).sort_index()
    return s

def crash_rule(s, w, state, today):
    """Month-end closes only, months that have ended (the current month's last close counts once the month is over)."""
    me = s.resample('ME').last().dropna()
    me = me[me.index < pd.Timestamp(today.replace(day=1))]          # only finished months
    ath = me.cummax(); dd = me / ath - 1
    on = bool(state.get('crash_on', False)); changed = None
    last_done = state.get('last_month')
    for d, v in dd.items():
        key = d.strftime('%Y-%m')
        if last_done and key <= last_done: continue
        if not on and v <= -w['crash_dd'] / 100: on, changed = True, ('on', key, float(v), float(me[d]), float(ath[d]))
        elif on and v >= 0: on, changed = False, ('off', key, float(v), float(me[d]), float(ath[d]))
        last_done = key
    if dd.empty: return on, None, {}
    info = {'month': dd.index[-1].strftime('%b %Y'), 'close': float(me.iloc[-1]), 'ath': float(ath.iloc[-1]), 'dd': float(dd.iloc[-1]),
            'live_close': float(s.iloc[-1]), 'live_dd': float(s.iloc[-1] / max(float(ath.iloc[-1]), float(s.max())) - 1)}
    state['crash_on'] = on; state['last_month'] = last_done
    return on, changed, info

# ───────────────────────── band check ─────────────────────────
def targets_now(w, crash_on):
    t = dict(w['targets'])
    if crash_on:                     # half the gold sits in MID 10 + equity funds, in the plan's ratio
        h = t['gold'] / 2; t['gold'] -= h; eq = t['mid10'] + t['funds']
        t['mid10'] += h * w['targets']['mid10'] / eq; t['funds'] += h * w['targets']['funds'] / eq
    return t

def bands(vals, w, crash_on):
    tot = sum(v for v in vals.values() if v); T = targets_now(w, crash_on); out = []
    for k, _ in PARTS:
        v = vals.get(k) or 0.0; sh = 100 * v / tot if tot else 0.0; t = T[k]
        lo, hi = t - w['band'], t + w['band']
        status = 'in band' if lo <= sh <= hi else ('below band' if sh < lo else 'above band')
        if k == 'mid10' and sh > w['mid10_cap']: status = f'above the {w["mid10_cap"]:.0f}% cap'
        out.append({'part': k, 'value': v, 'share': sh, 'target': t, 'lo': lo, 'hi': hi, 'status': status, 'move': t / 100 * tot - v})
    return tot, out

def action_lines(B, tot, w, march):
    off = [b for b in B if b['status'] != 'in band']
    if not off: return ['All four parts are inside their bands: nothing to do.']
    L = []
    if march: L.append('Yearly March check: bring every part back to its target.')
    else: L.append('Outside a band (the tested rule acts in March, so this is information until then):')
    build = str(dt.date.today()) <= w['transition_until']      # build-up phase: new money only, never sell
    for b in B:
        if abs(b['move']) < max(1000, 0.005 * tot): continue
        verb = 'add' if b['move'] > 0 else 'no new money for now, above target by' if build else 'take out'
        L.append(f"  • {SHORT[b['part']]}: {b['share']:.1f}% now, target {b['target']:.1f}% → {verb} {money(abs(b['move']))}")
    us = next(b for b in B if b['part'] == 'us')
    if us['status'] == 'below band': L.append('  US: if the S&P 500 fund SIP is still closed, use a yearly LRS buy of VT, or hold the extra in equity funds for now.')
    if str(dt.date.today()) <= w['transition_until'] and any(b['part'] == 'funds' and b['move'] < 0 for b in off):
        L.append(f"Build-up phase (until {w['transition_until']}): do NOT sell funds to fix this. Send new money (gold and US SIPs, any lump sums) to the parts below target.")
    else:
        L.append('Sell the part above its band first (oldest units, over 1 year, to pay 12.5% not 20%), then buy the ones below.')
    return L

# ───────────────────────── main ─────────────────────────
def main():
    c = core.cfg(); core.setup_logging(c, 'wealth'); w = W(c)
    today = dt.date.today(); sp = core.paper_path('wealth_state.json')
    state = json.load(open(sp)) if os.path.exists(sp) else {}
    s = nifty_history(c)
    if s is None or len(s) < 60: core.log.error('wealth: no NIFTY history'); return
    seeded = bool(state.get('_seeded'))
    on, changed, info = crash_rule(s, w, state, today)
    if not seeded: changed = None        # first run replays history quietly, so only future switches alert
    state['_seeded'] = True
    try: vals, updated, src = read_input(c, w)
    except Exception as e: core.log.error('wealth: input read failed: %s', e); vals, updated, src = {}, '', None
    have = sum(1 for k, _ in PARTS if vals.get(k)) >= 2
    tot, B = bands(vals, w, on) if have else (0.0, [])
    march = today.month == 3
    first_march_run = march and state.get('march_done') != str(today.year)
    h = hashlib.sha1(json.dumps({k: vals.get(k) for k, _ in PARTS}, sort_keys=True).encode()).hexdigest()[:12] if have else ''
    input_changed = have and h != state.get('input_hash')
    msgs = []
    if changed:
        kind, mon, ddv, cl, ath = changed; gv = next((b['value'] for b in B if b['part'] == 'gold'), 0) if have else 0
        m10 = w['targets']['mid10'] / (w['targets']['mid10'] + w['targets']['funds'])
        if kind == 'on':
            m = [f'🟡 Gold crash rule ON: NIFTY 50 ended {pd.Timestamp(mon).strftime("%b %Y")} at {cl:,.0f}, {abs(ddv)*100:.1f}% below its high of {ath:,.0f}.',
                 'Move HALF of your gold into equity, in the plan\'s ' + f"{w['targets']['mid10']}:{w['targets']['funds']} ratio:"]
            m += [f'  • Sell gold {money(gv/2)} → MID 10 {money(gv/2*m10)} (split across both halves) + equity funds {money(gv/2*(1-m10))}'] if gv else ['  • Type your values in the 💰 WEALTH INPUT tab to get rupee amounts.']
            m += ['SIPs continue as usual. The rule switches off when NIFTY ends a month at a new high.']
        else:
            m = [f'🟢 Gold crash rule OFF: NIFTY 50 ended {pd.Timestamp(mon).strftime("%b %Y")} at a new high ({cl:,.0f}).',
                 f"Move gold back up to its {w['targets']['gold']}% target at your next" ' convenient date (the March check also does it).']
        msgs.append('\n'.join(m))
    if have and (first_march_run or input_changed or os.environ.get('TEST_ALERT') == 'true'):
        head = '💰 Wealth plan check (March)' if first_march_run else '💰 Wealth plan: values updated'
        L = [f'{head}: total {money(tot)}' + (f' (as of {updated})' if updated else '')]
        L += [f"  {SHORT[b['part']]}: {b['share']:.1f}% (target {b['target']:.1f}%, band {b['lo']:.0f}-{b['hi']:.0f}%) {'✅' if b['status']=='in band' else '⚠ ' + b['status']}" for b in B]
        L += action_lines(B, tot, w, march)
        if first_march_run: L += ['Before 31 March: book up to ₹1.25 L of long-term equity gains for each of you three (sell and buy back the same day). Set the 5% SIP step-up for April. Fill PPF ₹1.5 L each before 5 April.']
        msgs.append('\n'.join(L))
    elif first_march_run and not have:
        msgs.append('💰 March wealth check: please type today\'s values into the 💰 WEALTH INPUT tab; the engine will send the band check after the next run.')
    for m in msgs:
        try: outputs.telegram(c, m)
        except Exception as e: core.log.error('wealth telegram failed: %s', e)
    if have: state['input_hash'] = h
    if first_march_run and have: state['march_done'] = str(today.year)
    json.dump(state, open(sp, 'w'), indent=1)
    status = {'date': str(today), 'crash_on': on, 'nifty': info, 'total': tot, 'updated': updated, 'source': src,
              'parts': B, 'actions': action_lines(B, tot, w, march) if have else [], 'targets': targets_now(w, on), 'plan': w['targets']}
    json.dump(status, open(core.paper_path('wealth_status.json'), 'w'), indent=1, default=float)
    # sheet tab
    P_ = w['targets']
    lines = [f"💰 WEALTH PLAN: {P_['mid10']}% stock systems / {P_['funds']}% Indian equity funds / {P_['us']}% US / {P_['gold']}% gold (±{w['band']:.0f}-point bands, checked every March; stock systems never above {w['mid10_cap']:.0f}%)",
             f"Gold crash rule: {'🟡 ON: half the gold sits in MID 10 + equity funds' if on else '🟢 off'} · NIFTY 50 {info.get('live_close', 0):,.0f}, "
             f"{abs(info.get('live_dd', 0))*100:.1f}% below its high (rule judged on month-end closes; switches on at -{w['crash_dd']:.0f}%, off at a new high)",
             (f"Your values (as of {updated or 'date not typed'}): total {money(tot)}" if have else f"Type your values in the '{w['input_tab']}' tab to see your shares."),
             'This mix 2000-2026 after tax: 18.4%/yr, worst fall -31%. Plan on 13-15%/yr live.']
    rows = [[SHORT[b['part']], round(b['value']), f"{b['share']:.1f}%", f"{b['target']:.1f}%", f"{b['lo']:.0f}-{b['hi']:.0f}%", b['status'],
             ('add ' if b['move'] > 0 else 'above by ') + money(abs(b['move']))] for b in B]
    try: outputs.sheet(c, ['Part', 'Value ₹', 'Share now', 'Target', 'Band', 'Status', 'To reach target'], rows,
                       lines + [''] + (status['actions'] or []), tab=w['plan_tab'])
    except Exception as e: core.log.error('wealth sheet failed: %s', e)
    core.log.info('wealth: crash_on=%s total=%s parts=%s', on, tot, [(b['part'], round(b['share'], 1)) for b in B])

def email_section(esc):
    """Small HTML block for daily_email.py (only used when config wealth.email is true)."""
    p = core.paper_path('wealth_status.json')
    if not os.path.exists(p): return ''
    S = json.load(open(p)); n = S.get('nifty', {})
    rule = '🟡 ON: half the gold is in MID 10 + equity funds' if S.get('crash_on') else '🟢 off'
    h = [f'<h2 style="margin:16px 0 4px">💰 Whole-wealth plan</h2>',
         f'<p style="margin:2px 0">Gold crash rule: <b>{esc(rule)}</b> · NIFTY 50 {abs(n.get("live_dd", 0))*100:.1f}% below its high (switches on at -20% on a month-end close)</p>']
    if S.get('parts'):
        bg = lambda st: '#d9f2d9' if st == 'in band' else '#ffe0b3'
        h.append('<table border="1" cellpadding="4" cellspacing="0" style="border-collapse:collapse;font:13px Arial">'
                 '<tr style="background:#eee"><th>Part</th><th>Value</th><th>Share</th><th>Target</th><th>Status</th></tr>' +
                 ''.join(f'<tr><td>{esc(SHORT[b["part"]])}</td><td align="right">{esc(money(b["value"]))}</td><td align="right">{b["share"]:.1f}%</td>'
                         f'<td align="right">{b["target"]:.1f}%</td><td bgcolor="{bg(b["status"])}">{esc(b["status"])}</td></tr>' for b in S['parts']) + '</table>')
        h.append(f'<p style="margin:2px 0;font-size:12px;color:#555">Total {esc(money(S["total"]))}, values as of {esc(S.get("updated") or "?")}. '
                 'Bands are ±5 points; act only in March (or when the gold rule switches).</p>')
    else: h.append('<p style="margin:2px 0;font-size:12px;color:#555">Type your values in the 💰 WEALTH INPUT tab to see your shares.</p>')
    return ''.join(h)

if __name__ == '__main__':
    main()
