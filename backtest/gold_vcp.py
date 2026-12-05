"""Gold timing test (PARESH 5 Dec 2026: "enter gold through VCP breakouts, earn more").
Daily GOLDBEES (adjusted, from the engine cache saved in results/mid10_nav_0_10.csv). Only closes are available, so the
VCP is built from closes: price within 10% of its 120-day high, last 20 days' range tighter than the 40 days before it and
20-day volatility below 60-day volatility (the contraction), then a close above the highest close of the prior 20 days
(the breakout). Exits: close below the 50-day average, or 8% below entry. Out of gold = liquid fund.
Costs 0.25% per side. Tax per sale: 31.2% if held <= 12 months, 12.5% after (gold ETF). Compared with buy-and-hold and a
plain 200-day trend filter, alone and as the 15% gold part of the 40/35/10/15 plan (also with the cash + gold dry-powder rules).
Runs locally from committed results; no downloads.
"""
import os, sys, math
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, 'results'); sys.path.insert(0, HERE)
import wealth_bt as wb

g = pd.read_csv(os.path.join(RES, 'mid10_nav_0_10.csv'), index_col=0, parse_dates=True)['gold'].dropna()
_r = g.pct_change(); g = g[~((_r.abs() > .5) | (_r.shift(-1).abs() > .5))]   # one bad print around the Dec 2019 unit split
M = pd.read_csv(os.path.join(RES, 'wealth_assets_monthly.csv'), index_col=0, parse_dates=True)
liq = M['LIQ'].dropna(); lr = (liq.iloc[-1] / liq.iloc[0]) ** (1 / ((liq.index[-1] - liq.index[0]).days / 365.25)) - 1
COST = .0025

def signals(kind):
    c = g; n = len(c)
    hi120 = c.rolling(120).max(); r = c.pct_change()
    rng20 = c.rolling(20).max() / c.rolling(20).min() - 1
    rng40p = (c.shift(20).rolling(40).max() / c.shift(20).rolling(40).min() - 1)
    v20 = r.rolling(20).std(); v60 = r.rolling(60).std()
    pivot = c.shift(1).rolling(20).max(); sma50 = c.rolling(50).mean(); sma200 = c.rolling(200).mean()
    contr = (c >= 0.9 * hi120) & (rng20 < rng40p) & (v20 < v60)
    entry = (c > pivot) & contr.shift(1).fillna(False)
    return dict(entry=entry.to_numpy(), sma50=sma50.to_numpy(), sma200=sma200.to_numpy())

def run(kind):
    s = signals(kind); c = g.to_numpy(); d = g.index
    cash = 1.0; units = 0.0; basis = 0.0; ent_px = 0.0; ent_day = None; nav = []; trades = []; inv_days = 0
    start = int(np.searchsorted(d.values, np.datetime64('2015-01-01')))
    for i in range(start, len(c)):
        if i > start: cash *= (1 + lr) ** ((d[i] - d[i - 1]).days / 365.25)
        px = c[i]; held = units > 0
        if kind == 'hold': want = True
        elif kind == 'trend200': want = px > s['sma200'][i]
        elif kind == 'vcp':
            if held: want = not (px < s['sma50'][i] or px < ent_px * 0.92)
            else: want = bool(s['entry'][i])
        elif kind == 'vcp_trend':   # VCP entry, but hold while above the 200-day average (looser exit)
            if held: want = px > s['sma200'][i]
            else: want = bool(s['entry'][i]) and px > s['sma200'][i]
        if want and not held:
            units = cash * (1 - COST) / px; basis = cash; cash = 0.0; ent_px = px; ent_day = d[i]
        elif held and not want:
            proceeds = units * px * (1 - COST); gain = proceeds - basis
            rate = .125 if (d[i] - ent_day).days > 365 else .312
            cash = proceeds - max(gain, 0) * rate + (min(gain, 0) * -.312 * 0)  # losses: no credit (conservative)
            trades.append(proceeds / basis - 1); units = 0.0
        inv_days += units > 0
        nav.append(cash + units * px)
    v = pd.Series(nav, index=d[start:])
    if units > 0:   # sell at the end, after tax
        gain = units * c[-1] * (1 - COST) - basis; rate = .125 if (d[-1] - ent_day).days > 365 else .312
        v.iloc[-1] = units * c[-1] * (1 - COST) - max(gain, 0) * rate
    return v, trades, inv_days / len(v)

def st(v):
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    part = lambda a, b: (lambda s: (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1)(v[(v.index >= a) & (v.index < b)])
    return dict(cagr=(v.iloc[-1] / v.iloc[0]) ** (1 / yrs) - 1, dd=(v / v.cummax() - 1).min(), a=part('2015-01-01', '2021-01-01'), b=part('2021-01-01', '2100-01-01'))

rows = []; series = {}
for k, name in [('hold', 'Buy and hold GOLDBEES'), ('trend200', 'Hold only above 200-day average'), ('vcp', 'VCP breakout entry, exit below 50-day avg or -8%'),
                ('vcp_trend', 'VCP breakout entry, exit below 200-day avg')]:
    v, tr, inv = run(k); x = st(v); series[k] = v
    rows.append(dict(name=name, **x, trades=len(tr), win=np.mean(np.array(tr) > 0) if tr else np.nan, invested=inv))

# plug each gold version into the 40/35/10/15 plan as its gold part (tax already inside the series)
P = M.copy()
for k, v in series.items():
    m = v.resample('ME').last(); P['G_' + k] = m.reindex(P.index); wb.CLASS['G_' + k] = 'none'
PLAN = {'MID10': .4, 'FLEXI': .15, 'MID': .12, 'SMALL': .08, 'US': .10}
prow = []
for k in series:
    for nm, f in [('plan', lambda t, k=k: {**PLAN, 'G_' + k: .15})]:
        v, fin, *_ = wb.simulate(P, f, '2015-01-31', None, 'april', .05); s1 = wb.stats_lump(v, fin)
        a_ = wb.stats_lump(*wb.simulate(P, f, '2015-01-31', '2020-12-31', 'april', .05)[:2])['cagr']
        b_ = wb.stats_lump(*wb.simulate(P, f, '2020-12-31', None, 'april', .05)[:2])['cagr']
        prow.append(dict(gold=k, cagr=s1['cagr'], dd=s1['maxdd'], a=a_, b=b_))

# PARESH "combine both": cash reserve + gold dry powder, on the plan with buy-and-hold gold
n50dd = P['N50'] / P['N50'].cummax() - 1
def tiers(t, levels):
    i = t
    while i > 0 and n50dd.iloc[i] < 0: i -= 1
    if n50dd.iloc[t] >= 0: return 0.0
    w = n50dd.iloc[i:t + 1].min(); return sum(1 for l in levels if w <= -l) / len(levels)
O = {**PLAN, 'GOLD': .15}; EQ = ('MID10', 'FLEXI', 'MID', 'SMALL')
def goldpow(t, gk='GOLD'):
    w = {**PLAN, gk: .15}
    if tiers(t, (.20,)) > 0:
        w[gk] = .075
        for k in EQ: w[k] += .075 * PLAN[k] / .75
    return w
def combo(res, levels, gold_rule=True):
    def f(t):
        base = goldpow(t) if gold_rule else dict(O); dep = tiers(t, levels) * res
        w = {k: x * (1 - res) for k, x in base.items()}; es = sum(base[k] for k in EQ)
        for k in EQ: w[k] += dep * base[k] / es
        w['LIQ'] = res - dep; return w
    return f
crow = []
for nm, f, fr, bd in [('Plan as is (yearly check)', lambda t: O, 'april', .05),
                      ('Gold dry powder only (half the gold in at NIFTY -20%)', goldpow, 'monthly', .03),
                      ('Cash 10% only (in at -10/-20/-30%)', combo(.10, (.10, .20, .30), False), 'monthly', .03),
                      ('Both: 5% cash (-10/-20/-30%) + gold dry powder', combo(.05, (.10, .20, .30)), 'monthly', .03),
                      ('Both: 10% cash (-10/-20/-30%) + gold dry powder', combo(.10, (.10, .20, .30)), 'monthly', .03),
                      ('Both: 10% cash all at -20% + gold dry powder', combo(.10, (.20,)), 'monthly', .03)]:
    v, fin, *_ = wb.simulate(P, f, '2015-01-31', None, fr, bd); s1 = wb.stats_lump(v, fin)
    a_ = wb.stats_lump(*wb.simulate(P, f, '2015-01-31', '2020-12-31', fr, bd)[:2])['cagr']
    b_ = wb.stats_lump(*wb.simulate(P, f, '2020-12-31', None, fr, bd)[:2])['cagr']
    vs, fs, _, fl, _ = wb.simulate(P, f, '2015-01-31', None, fr, bd, contrib=lambda i: 110000 * 1.05 ** (i // 12))
    crow.append(dict(name=nm, cagr=s1['cagr'], dd=s1['maxdd'], a=a_, b=b_, wy=s1['worst_year'], sip=fs / 1e7))

p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
L = ['# Gold timing (VCP) and combined dry powder, after tax, Jan 2015 to now', '', '## Gold alone (daily, GOLDBEES)', '',
     '| Gold version | %/yr after tax | 2015-20 | 2021-now | worst fall | trades | win rate | time in gold |', '|---|---|---|---|---|---|---|---|']
L += [f"| {r['name']} | {p(r['cagr'])} | {p(r['a'])} | {p(r['b'])} | {p(r['dd'])} | {r['trades']} | {p(r['win'])} | {p(r['invested'])} |" for r in rows]
L += ['', '## Same gold versions as the 15% gold part of the 40/35/10/15 plan', '', '| Gold part | %/yr | 2015-20 | 2021-now | worst fall |', '|---|---|---|---|---|']
L += [f"| {r['gold']} | {p(r['cagr'])} | {p(r['a'])} | {p(r['b'])} | {p(r['dd'])} |" for r in prow]
L += ['', '## Cash reserve + gold dry powder combined (plan with buy-and-hold gold)', '', '| Version | %/yr | 2015-20 | 2021-now | worst fall | worst year | SIP end Rs Cr |', '|---|---|---|---|---|---|---|']
L += [f"| {r['name']} | {p(r['cagr'])} | {p(r['a'])} | {p(r['b'])} | {p(r['dd'])} | {p(r['wy'])} | {r['sip']:.2f} |" for r in crow]
open(os.path.join(RES, 'gold_vcp_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
