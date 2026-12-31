#!/usr/bin/env python3
"""🚨 MARKET MONITOR — daily market-health numbers from NSE bhavcopies, and one tested signal.
Run after run_monthly.py. Writes state/market_monitor.csv (history), the Google Sheet tab '🚨 MARKET MONITOR',
and state/market_chart.png (used by the daily email).

The ACTION signal is the rule that passed the 2015-2026 backtest (backtest-stops branch, regime_bt.py / combo_bt.py):
  % of the 500 most-traded stocks above their 200-day average < 40%  ->  🔴 MID 10 50% stocks + 50% gold; < 25% -> all gold
All other numbers are WARNINGS (shown, not acted on): NIFTY below its 200-DMA, new lows beating new highs, weak 4% ratio,
Hindenburg Omen in the last 30 days, 50/200 'death cross'. Zweig breadth thrust = strong 'safe to buy' signal.
Mutual funds: SIPs never stop. Crashes are handled by the whole-wealth plan's gold crash rule (wealth.py): the old debt-reserve rule lost in the 5 Dec 2026 dry-powder test."""
import os, io, json, math
import numpy as np, pandas as pd
import core, outputs

def compute(c):
    A, TV = core.build_panel(c); I = core.load_index(c); F = core.features(A, TV, I)
    Cf = F['C']; top = F['adv'].where((F['n'] >= 200) & (Cf >= 20)).rank(axis=1, ascending=False) <= 500
    cnt = top.sum(axis=1).replace(0, np.nan); r = Cf.pct_change(fill_method=None)
    pct = lambda m: 100 * (m & top).sum(axis=1) / cnt
    M = pd.DataFrame(index=Cf.index)
    for n in [10, 20, 50]: M[f'above_{n}dma_%'] = pct(Cf > Cf.rolling(n, min_periods=int(n * .9)).mean())
    M['above_200dma_%'] = F['br200']
    up4 = ((r >= .04) & top).sum(axis=1); dn4 = ((r <= -.04) & top).sum(axis=1)
    M['up_4%'] = up4; M['down_4%'] = dn4
    M['ratio_5d'] = up4.rolling(5).sum() / dn4.rolling(5).sum().replace(0, np.nan)
    M['ratio_10d'] = up4.rolling(10).sum() / dn4.rolling(10).sum().replace(0, np.nan)
    hi = Cf.rolling(252, min_periods=200).max(); lo = Cf.rolling(252, min_periods=200).min()
    nh = ((Cf >= hi) & top).sum(axis=1); nl = ((Cf <= lo) & top).sum(axis=1)
    M['new_highs'] = nh; M['new_lows'] = nl; M['nh_nl_20d'] = (nh - nl).rolling(20).sum()
    adv = ((r > 0) & top).sum(axis=1); dec = ((r < 0) & top).sum(axis=1)
    ema = (adv / (adv + dec).replace(0, np.nan)).ewm(span=10, adjust=False).mean()
    net = (adv - dec).astype(float); mcc = net.ewm(span=19, adjust=False).mean() - net.ewm(span=39, adjust=False).mean()
    n50 = F['nifty']; d200 = F['nifty_dma200']; d50 = n50.rolling(50, min_periods=45).mean()
    M['nifty50'] = n50; M['nifty_200dma'] = d200
    M['nifty_from_high_%'] = 100 * (n50 / n50.rolling(252, min_periods=50).max() - 1)
    omen = (100 * nh / cnt > 2.8) & (100 * nl / cnt > 2.8) & (n50 > d50) & (mcc < 0)
    M['hindenburg_30d'] = omen.astype(int).rolling(30, min_periods=1).max().astype(bool)
    M['zweig_thrust_60d'] = ((ema > .615) & (ema.rolling(10).min() < .40)).astype(int).rolling(60, min_periods=1).max().astype(bool)
    M['death_cross'] = d50 < d200
    # --- Atlas-style dashboards (Stockbee Market Monitor, MBM 2.0, Moving-average breadth) ---
    M['above_5dma_%'] = pct(Cf > Cf.rolling(5).mean())
    U = (F['n'] >= 65) & (Cf >= 10) & (F['adv'] >= 1e6)          # broad NSE universe (>= Rs 10 lakh/day, price >= 10): Stockbee counts, like Atlas
    cntU = lambda m: (m & U).sum(axis=1)
    ch = lambda n: Cf / Cf.shift(n) - 1
    q, m1, m34, d5 = ch(65), ch(22), ch(34), ch(5)
    M['sb_4up'] = cntU(r >= .04); M['sb_4dn'] = cntU(r <= -.04)
    M['sb_ratio5'] = M['sb_4up'].rolling(5).sum() / M['sb_4dn'].rolling(5).sum().replace(0, np.nan)
    M['sb_ratio10'] = M['sb_4up'].rolling(10).sum() / M['sb_4dn'].rolling(10).sum().replace(0, np.nan)
    M['sb_q25up'] = cntU(q >= .25); M['sb_q25dn'] = cntU(q <= -.25)
    M['sb_m25up'] = cntU(m1 >= .25); M['sb_m25dn'] = cntU(m1 <= -.25)
    M['sb_m50up'] = cntU(m1 >= .50); M['sb_m50dn'] = cntU(m1 <= -.50)
    M['sb_34_13up'] = cntU(m34 >= .13); M['sb_34_13dn'] = cntU(m34 <= -.13)
    nU = U.sum(axis=1).replace(0, np.nan)
    M['mbm_4adv_%'] = 100 * M['sb_4up'] / nU; M['mbm_4dec_%'] = 100 * M['sb_4dn'] / nU
    M['mbm_net_%'] = M['mbm_4adv_%'] - M['mbm_4dec_%']
    M['mbm_15up5d_%'] = 100 * cntU(d5 >= .15) / nU; M['mbm_10dn5d_%'] = 100 * cntU(d5 <= -.10) / nU
    M['nh_nl'] = nh - nl
    M['sb_q25_ratio'] = M['sb_q25up'] / M['sb_q25dn'].replace(0, np.nan)
    # Atlas MBM-style breadth on ALL liquid NSE stocks (>= 200 days of prices, price >= 20; ~1,900 stocks: closest match to Atlas)
    W = (F['n'] >= 200) & (Cf >= 20); nW = W.sum(axis=1).replace(0, np.nan)
    pw = lambda m: 100 * (m & W).sum(axis=1) / nW
    for n in [10, 20, 50, 200]: M[f'all_above_{n}_%'] = pw(Cf > Cf.rolling(n, min_periods=int(n * .9)).mean())
    M['all_n_above20'] = (Cf > Cf.rolling(20, min_periods=18).mean()) .__and__(W).sum(axis=1)
    M['all_up15_5d_%'] = pw(d5 >= .15); M['all_dn10_5d_%'] = pw(d5 <= -.10)
    hiW = Cf.rolling(252, min_periods=200).max(); loW = Cf.rolling(252, min_periods=200).min()
    M['all_nhnl_%'] = pw(Cf >= hiW) - pw(Cf <= loW)
    e10 = Cf.ewm(span=10, adjust=False).mean()
    M['all_10pct_above_10ema_%'] = pw(Cf >= 1.1 * e10); M['all_10pct_below_10ema_%'] = pw(Cf <= 0.9 * e10)
    # 9 Dec 2026 (ChartsMaze-style breadth): daily counts on all liquid stocks, turnover vs its 20-day average,
    # % of the top 500 with weekly AND monthly RSI(14) above 60 (current week / month, as chart sites show it)
    M['all_adv'] = ((r > 0) & W).sum(axis=1); M['all_dec'] = ((r < 0) & W).sum(axis=1)
    M['all_up45'] = ((r >= .045) & W).sum(axis=1); M['all_dn45'] = ((r <= -.045) & W).sum(axis=1)
    M['all_nh52'] = ((Cf >= hiW) & W).sum(axis=1); M['all_nl52'] = ((Cf <= loW) & W).sum(axis=1)
    TVf = TV.reindex_like(Cf); ta = TVf.rolling(20, min_periods=15).mean().shift(1)
    M['all_volup'] = ((TVf > ta) & W).sum(axis=1); M['all_voldn'] = ((TVf < ta) & W).sum(axis=1)
    try:
        def rsi(x):
            d = x.diff(); g = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean(); l_ = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
            return 100 - 100 / (1 + g / l_.replace(0, np.nan))
        wk, mo = Cf.index.to_period('W-FRI'), Cf.index.to_period('M')
        RW, RM = pd.DataFrame(index=Cf.index, columns=Cf.columns, dtype=float), pd.DataFrame(index=Cf.index, columns=Cf.columns, dtype=float)
        days = Cf.index[-260:]   # last ~year, day by day: weekly/monthly closes up to that day
        Wc, Mc = Cf.groupby(wk).last(), Cf.groupby(mo).last()
        for t_ in days:
            w_, m_ = Wc.loc[:t_.to_period('W-FRI')].copy(), Mc.loc[:t_.to_period('M')].copy()
            w_.iloc[-1], m_.iloc[-1] = Cf.loc[t_], Cf.loc[t_]
            RW.loc[t_], RM.loc[t_] = rsi(w_.iloc[-40:]).iloc[-1], rsi(m_.iloc[-40:]).iloc[-1]
        M['rsi_wm60_%'] = pct((RW > 60) & (RM > 60)).where(RW.notna().sum(axis=1) > 0)
    except Exception as e: core.log.warning('W&M RSI breadth: %s', e)
    ledger(M, Cf, F)
    return M.dropna(subset=['above_200dma_%'])

LEDGER = ['Broad weakness', 'Soft', 'Mixed', 'Healthy', 'Broad strength']

def ledger(M, Cf, F):
    """📒 Breadth Ledger-style read (8 Dec 2026, PARESH sent Manas Arora's 'The Breadth Ledger'). Liquid NSE stocks
    (>= Rs 1 Cr/day, >= 130 days of prices, price >= 20; ~1,000 stocks like the Ledger's ~990): new closing highs minus new
    closing lows over 1, 3 and 6 months and 52 weeks, monthly thrust (up 25%+ in 20 sessions minus down 25%+), % above the
    50-day average, and a five-step label. Points: % above 50-day (>=60 +2, >=50 +1, <40 -1, <25 -2), net 1-month and
    net 6-month highs as a share of stocks (>=+5% +2, >0 +1, <0 -1, <=-5% -2), thrust (>0 +1, <0 -1).
    Total >=5 Broad strength, 2..4 Healthy, -1..1 Mixed, -4..-2 Soft, <=-5 Broad weakness. Info only: breadth judges risk,
    not direction, and MID 10 keeps its own tested 200-day rule."""
    LU = (F['n'] >= 130) & (Cf >= 20) & (F['adv'] >= 1e7); nL = LU.sum(axis=1).replace(0, np.nan)
    cnt = lambda m: (m & LU).sum(axis=1)
    for k, n in [('1m', 21), ('3m', 63), ('6m', 126), ('52w', 252)]:
        hi = Cf.rolling(n, min_periods=int(n * .8)).max(); lo = Cf.rolling(n, min_periods=int(n * .8)).min()
        M[f'led_nh{k}'] = cnt(Cf >= hi); M[f'led_nl{k}'] = cnt(Cf <= lo); M[f'led_net{k}'] = M[f'led_nh{k}'] - M[f'led_nl{k}']
    m20 = Cf / Cf.shift(20) - 1
    M['led_thrust'] = cnt(m20 >= .25) - cnt(m20 <= -.25)
    M['led_above50_%'] = 100 * cnt(Cf > Cf.rolling(50, min_periods=45).mean()) / nL
    M['led_n'] = nL
    M['led_score'] = ledger_score(M['led_above50_%'], 100 * M['led_net1m'] / nL, 100 * M['led_net6m'] / nL, M['led_thrust'])
    M['led_label'] = M['led_score'].map(ledger_label)

def write_ledger(M):
    """state/breadth_ledger.json for the app's 📒 Breadth Ledger card: the label for every session we have (strip + counts),
    and the last 60 sessions' numbers (session log + chart)."""
    L = M[[k for k in M.columns if k.startswith('led_')]].dropna(subset=['led_score'])
    if L.empty: return
    keep = ['led_nh1m', 'led_nl1m', 'led_net1m', 'led_nh3m', 'led_nl3m', 'led_net3m', 'led_nh6m', 'led_nl6m', 'led_net6m',
            'led_nh52w', 'led_nl52w', 'led_net52w', 'led_thrust', 'led_above50_%', 'led_n', 'led_score']
    J = {'date': str(L.index[-1].date()), 'label': L['led_label'].iloc[-1], 'score': int(L['led_score'].iloc[-1]),
         'score5': int(L['led_score'].iloc[-6]) if len(L) > 5 else None,
         'strip': [[str(d.date()), lab, int(sc)] for d, lab, sc in zip(L.index[-375:], L['led_label'].iloc[-375:], L['led_score'].iloc[-375:])],
         'log': [{'date': str(d.date()), **{k.replace('led_', ''): (None if pd.isna(r[k]) else round(float(r[k]), 1)) for k in keep}} for d, r in L.iloc[-250:].iterrows()],
         'nifty_vs50': round(float(100 * (M['nifty50'].iloc[-1] / M['nifty50'].iloc[-50:].mean() - 1)), 1),
         'nifty_off_high': round(float(M['nifty_from_high_%'].iloc[-1]), 1)}
    json.dump(J, open(core.paper_path('breadth_ledger.json'), 'w'), separators=(',', ':'))
    core.log.info('breadth ledger %s: %s (score %s)', J['date'], J['label'], J['score'])

def ledger_score(a50, n1, n6, th):
    p = lambda s, hi2, hi1, lo1, lo2: np.select([s >= hi2, s >= hi1, s <= lo2, s < lo1], [2, 1, -2, -1], 0)
    sc = p(a50, 60, 50, 40, 25) + p(n1, 5, 1e-9, 0, -5) + p(n6, 5, 1e-9, 0, -5) + np.sign(th.fillna(0))
    return pd.Series(sc, index=a50.index).where(a50.notna())

def ledger_label(s):
    if pd.isna(s): return ''
    return LEDGER[4] if s >= 5 else LEDGER[3] if s >= 2 else LEDGER[2] if s >= -1 else LEDGER[1] if s >= -4 else LEDGER[0]

def verdict(row):
    warn = []
    if row['nifty50'] < row['nifty_200dma']: warn.append('NIFTY below its 200-day average')
    if row['nh_nl_20d'] < 0: warn.append('more new lows than new highs (20 days)')
    if row['ratio_10d'] < 0.8: warn.append('4% decliners beat advancers (10-day ratio under 0.8)')
    if row['hindenburg_30d']: warn.append('Hindenburg Omen in the last 30 days')
    if row['death_cross']: warn.append('NIFTY 50-day average below 200-day (death cross)')
    if row['above_200dma_%'] < 25:
        sig, act = '🔴🔴 RISK OFF (deep)', 'MID 10: 0% stocks, 100% gold (GOLDBEES) (under 25% of stocks above their 200-day average).'
    elif row['above_200dma_%'] < 40:
        sig, act = '🔴 RISK OFF', 'MID 10: 50% stocks, 50% gold (GOLDBEES) (rule triggered: under 40% of stocks above their 200-day average).'
    elif warn:
        sig, act = '🟡 CAUTION', 'Stock system: stay fully invested (the tested rule has not triggered). Watch the warnings.'
    else:
        sig, act = '🟢 RISK ON', 'Stock system: fully invested.'
    mf = 'Mutual funds: keep all SIPs running.'
    if row['nifty_from_high_%'] <= -15: mf += ' NIFTY is 15%+ below its high: the gold crash rule (💰 WEALTH PLAN tab) moves half the gold into equity if a month ends 20%+ below the all-time high.'
    if row['zweig_thrust_60d']: warn.append('(positive) Zweig breadth thrust in the last 60 days: historically a strong "safe to buy" sign')
    return sig, act, mf, warn

def chart(M, path):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    m = M.iloc[-250:]
    fig, ax = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True, gridspec_kw={'height_ratios': [1.2, 1]})
    ax[0].plot(m.index, m['nifty50'], color='#1f4e79', lw=1.6, label='NIFTY 50'); ax[0].plot(m.index, m['nifty_200dma'], color='#c55a11', lw=1.2, ls='--', label='200-day average')
    ax[0].legend(loc='upper left', fontsize=8, framealpha=.85); ax[0].set_title('NIFTY 50 and market breadth (last 12 months)', fontsize=11); ax[0].grid(alpha=.25)
    ax[1].plot(m.index, m['above_200dma_%'], color='#2e7d32', lw=1.6, label='% stocks above 200-DMA')
    ax[1].plot(m.index, m['above_50dma_%'], color='#7f7f7f', lw=1, label='% above 50-DMA')
    ax[1].axhline(40, color='#c62828', lw=1, ls=':'); ax[1].text(m.index[0], 41, 'risk-off line 40%', color='#c62828', fontsize=8)
    ax[1].set_ylim(0, 100); ax[1].legend(loc='upper left', fontsize=8, framealpha=.85); ax[1].grid(alpha=.25)
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)

def atlas_charts(M):
    """Charts drawn like the Atlas/Chartink dashboards PARESH uses: 1) Above 10/20/50/200 MA (2x2 filled areas),
    2) 15% up & 10% down in 5 days | Net new highs - new lows | 10% above / below the 10-day EMA, 3) 20-day SMA count."""
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as mdates
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'axes.edgecolor': '#d9dde6', 'axes.labelcolor': '#5b6478',
                         'xtick.color': '#5b6478', 'ytick.color': '#5b6478', 'axes.grid': True, 'grid.color': '#e6e9f0', 'grid.linewidth': .8})
    last = M.index[-1]; sub = f"{last:%d %b}, 3:30pm"; out = []
    def style(a, title, legend=None):
        a.set_title(title + '\n', loc='left', fontsize=12, fontweight='bold', color='#1b2033')
        a.text(0, 1.02, sub, transform=a.transAxes, fontsize=9, color='#6b7489')
        for sp in ['top', 'right']: a.spines[sp].set_visible(False)
        a.xaxis.set_major_formatter(mdates.DateFormatter('%b %-d')); a.tick_params(labelsize=8)
        if legend: a.legend(handles=legend, loc='upper left', fontsize=8, frameon=False, ncol=len(legend), bbox_to_anchor=(0, 1.0))
    from matplotlib.patches import Patch
    m = M.iloc[-62:]; x = m.index
    fig, ax = plt.subplots(2, 2, figsize=(10, 6.4))
    for a, k, t, col in [(ax[0, 0], 'all_above_10_%', 'Above 10MA', '#f7cd8c'), (ax[0, 1], 'all_above_20_%', 'Above 20MA', '#cfe2a8'),
                         (ax[1, 0], 'all_above_50_%', 'Above 50MA', '#97d2f1'), (ax[1, 1], 'all_above_200_%', 'Above 200MA', '#e69ab4')]:
        v = m[k]; lo = max(0, np.floor(v.min() / 10) * 10 - 10)
        a.fill_between(x, lo, v, color=col, alpha=.95, lw=0); a.set_ylim(lo, min(100, np.ceil(v.max() / 10) * 10 + 5)); a.set_xlim(x[0], x[-1])
        style(a, f'{t}  ·  {v.iloc[-1]:.1f}%')
    fig.tight_layout(h_pad=2.2); p = core.paper_path('chart_ma4.png'); fig.savefig(p, dpi=100, facecolor='white'); plt.close(fig); out.append(p)
    fig, ax = plt.subplots(1, 3, figsize=(13, 4))
    a = ax[0]; up, dn = m['all_up15_5d_%'], -m['all_dn10_5d_%']           # gainers above zero, losers mirrored below zero
    a.fill_between(x, 0, up, color='#9bd29b', lw=0); a.fill_between(x, 0, dn, color='#e6958f', lw=0); a.axhline(0, color='#9aa3b5', lw=.8)
    style(a, '15% up & 10% down', [Patch(color='#9bd29b', label='+15% in 5d (up)'), Patch(color='#e6958f', label='-10% in 5d (down)')])
    a = ax[1]; v = m['all_nhnl_%']; a.fill_between(x, 0, v, color='#93cff0', lw=0); a.axhline(0, color='#9aa3b5', lw=.8); style(a, 'Net NH NL')
    a = ax[2]; a.fill_between(x, 0, m['all_10pct_above_10ema_%'], color='#6cbfe9', lw=0); a.fill_between(x, 0, -m['all_10pct_below_10ema_%'], color='#e2729b', lw=0)
    a.axhline(0, color='#9aa3b5', lw=.8)
    style(a, '10% +/- from 10DEMA', [Patch(color='#6cbfe9', label='10%+ above 10ema (up)'), Patch(color='#e2729b', label='10%+ below 10ema (down)')])
    for a in ax: a.set_xlim(x[0], x[-1]); a.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
    fig.tight_layout(); p = core.paper_path('chart_velocity.png'); fig.savefig(p, dpi=100, facecolor='white'); plt.close(fig); out.append(p)
    fig, ax = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True, gridspec_kw={'height_ratios': [1.3, 1]})
    a = ax[0]; bw = np.diff(mdates.date2num(x)).min() * .85 if len(x) > 1 else 1
    gap = np.r_[np.diff(mdates.date2num(x)), 1]; bw = np.minimum(gap, 3) * .8          # bars fill weekends instead of leaving holes
    a.bar(x, m['sb_4up'], color='#9bd29b', width=bw, align='edge'); a.bar(x, -m['sb_4dn'], color='#e6958f', width=bw, align='edge'); a.axhline(0, color='#9aa3b5', lw=.8)
    style(a, 'Stockbee Market Monitor · stocks up / down 4% in a day', [Patch(color='#9bd29b', label='4% up'), Patch(color='#e6958f', label='4% down')])
    a = ax[1]; a.plot(x, m['sb_ratio5'], color='#6cbfe9', lw=1.8); a.plot(x, m['sb_ratio10'], color='#f0a050', lw=1.8)
    a.axhline(1, color='#9aa3b5', lw=.8, ls=':'); a.axhspan(1.5, max(2.5, float(m['sb_ratio5'].max()) + .2), color='#e8f5e9', zorder=0); a.axhspan(0, .7, color='#fdecea', zorder=0)
    a.set_ylim(0, max(2.5, float(m['sb_ratio5'].max()) + .2)); a.set_title('5-day and 10-day ratio (green zone above 1.5 = strong buying, red under 0.7 = heavy selling)', loc='left', fontsize=9, color='#5b6478')
    a.legend(handles=[Patch(color='#6cbfe9', label='5-day ratio'), Patch(color='#f0a050', label='10-day ratio')], loc='upper left', fontsize=8, frameon=False, ncol=2)
    for b_ in ax:
        for sp in ['top', 'right']: b_.spines[sp].set_visible(False)
        b_.set_xlim(x[0], x[-1]); b_.xaxis.set_major_formatter(mdates.DateFormatter('%b %-d')); b_.tick_params(labelsize=8)
    fig.tight_layout(); p = core.paper_path('chart_stockbee.png'); fig.savefig(p, dpi=100, facecolor='white'); plt.close(fig); out.append(p)
    q = M['sb_q25_ratio'].dropna(); q = q[q.index >= q.index[-1] - pd.Timedelta(days=560)]
    if len(q) > 20:
        fig, a = plt.subplots(figsize=(10, 3.6))
        a.fill_between(q.index, 0, q.clip(upper=60), color='#7cc0ea', lw=0); a.set_xlim(q.index[0], q.index[-1]); a.set_ylim(bottom=0)
        a.axhline(1, color='#9aa3b5', lw=.8, ls=':')
        style(a, f'Q25 primary breadth ratio  ·  {q.iloc[-1]:.2f}  (stocks up 25%+ in a quarter ÷ stocks down 25%+)')
        a.xaxis.set_major_locator(mdates.MonthLocator(interval=2)); a.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
        fig.tight_layout(); p = core.paper_path('chart_q25.png'); fig.savefig(p, dpi=100, facecolor='white'); plt.close(fig); out.append(p)
    m2 = M.iloc[-105:]; x2 = m2.index
    fig, a = plt.subplots(figsize=(7, 4.2))
    a.plot(x2, M['all_n_above20'].rolling(20).mean().loc[x2], color='#7cc0ea', lw=2); a.plot(x2, m2['all_n_above20'], color='#f6cd8b', lw=1.8)
    a.set_xlim(x2[0], x2[-1]); style(a, '20-day SMA', [Patch(color='#7cc0ea', label='20-dma of stocks abv 20-dma'), Patch(color='#f6cd8b', label='no of stocks abv 20-dma')])
    a.xaxis.set_major_locator(mdates.MonthLocator()); a.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    fig.tight_layout(); p = core.paper_path('chart_sma20.png'); fig.savefig(p, dpi=100, facecolor='white'); plt.close(fig); out.append(p)
    return out

def sector_map():
    """NSE 'Industry' for ~750 NIFTY Total Market stocks; cached in state/ for a week."""
    import time
    p = core.paper_path('sectors.csv')
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < 7 * 86400:
        return pd.read_csv(p).set_index('symbol')['sector'].to_dict()
    sec = {}
    for url in ['https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv', 'https://www.niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv',
                'https://nsearchives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv']:
        try:
            x = pd.read_csv(io.BytesIO(core.http_get(url, tries=3))); x.columns = [k.strip() for k in x.columns]
            for _, r in x.iterrows(): sec.setdefault(str(r['Symbol']).strip(), str(r['Industry']).strip())
        except Exception as e: core.log.warning('sector list %s failed: %s', url, e)
    if sec: pd.DataFrame({'symbol': list(sec), 'sector': list(sec.values())}).to_csv(p, index=False)
    elif os.path.exists(p): return pd.read_csv(p).set_index('symbol')['sector'].to_dict()
    return sec

def sector_chart(c):
    """Median 1-month and 3-month return of each sector's stocks (>= 4 stocks with prices), sorted by 3 months."""
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    sec = sector_map()
    if not sec: core.log.warning('sector chart: no sector list'); return None
    A, TV = core.build_panel(c); C = A.ffill(limit=5); t = C.index[-1]
    r1, r3 = C.loc[t] / C.shift(21).loc[t] - 1, C.loc[t] / C.shift(63).loc[t] - 1
    r1w = C.loc[t] / C.shift(5).loc[t] - 1
    d = pd.DataFrame({'sector': pd.Series(sec), 'r1': r1, 'r3': r3, 'r1w': r1w}).dropna()
    g = d.groupby('sector').agg(n=('r3', 'size'), r1=('r1', 'median'), r3=('r3', 'median'), r1w=('r1w', 'median'))
    g = g[g['n'] >= 4].sort_values('r3') * [1, 100, 100, 100]
    g[['n', 'r1', 'r3']].round(2).to_csv(core.paper_path('sector_strength.csv'))
    # history for the weekly sector map in the email (rank 1 = strongest by 3-month median return)
    hp = core.paper_path('sector_history.csv')
    t5 = C.index[-6]; r3p = (C.loc[t5] / C.shift(63).loc[t5] - 1)
    gp = pd.DataFrame({'sector': pd.Series(sec), 'r3': r3p}).dropna().groupby('sector')['r3'].median().reindex(g.index)
    h = g.round(2).reset_index().assign(date=str(t.date()), rank=lambda x: x['r3'].rank(ascending=False, method='first').astype(int),
                                         rank_week_ago=gp.rank(ascending=False, method='first').values)
    old = pd.read_csv(hp) if os.path.exists(hp) else pd.DataFrame()
    if len(old): old = old[old['date'] != str(t.date())]
    pd.concat([old, h], ignore_index=True).to_csv(hp, index=False)
    fig, a = plt.subplots(figsize=(10, max(5, .32 * len(g) + 1.2)))
    y = np.arange(len(g)); h = .38
    col3 = ['#57bb8a' if v >= 0 else '#e67c73' for v in g['r3']]; col1 = ['#a8dcc0' if v >= 0 else '#f2b8b2' for v in g['r1']]
    a.barh(y + h / 2, g['r3'], height=h, color=col3, label='3 months'); a.barh(y - h / 2, g['r1'], height=h, color=col1, label='1 month')
    a.set_yticks(y); a.set_yticklabels([f'{s}  ({int(n)})' for s, n in zip(g.index, g['n'])], fontsize=8)
    for yy, v in zip(y, g['r3']): a.text(v + (.3 if v >= 0 else -.3), yy + h / 2, f'{v:+.1f}%', va='center', ha='left' if v >= 0 else 'right', fontsize=7, color='#333')
    a.axvline(0, color='#9aa3b5', lw=.8); a.grid(axis='x', color='#e6e9f0'); a.set_axisbelow(True)
    for sp in ['top', 'right']: a.spines[sp].set_visible(False)
    a.set_title(f'Sector strength · median stock return (strongest at top) · {t:%d %b}', loc='left', fontsize=12, fontweight='bold', color='#1b2033')
    from matplotlib.patches import Patch
    a.legend(handles=[Patch(color='#57bb8a', label='3 months (dark; red if negative)'), Patch(color='#a8dcc0', label='1 month (light)')], loc='lower right', fontsize=8, frameon=False)
    fig.tight_layout(); p = core.paper_path('chart_sectors.png'); fig.savefig(p, dpi=100, facecolor='white'); plt.close(fig)
    return p

def main():
    c = core.cfg(); core.setup_logging(c, 'market_monitor')
    M = compute(c); last = M.iloc[-1]; t = M.index[-1]
    sig, act, mf, warn = verdict(last)
    hist = M.iloc[-400:].copy(); hist.index.name = 'date'
    hist.round(2).to_csv(core.paper_path('market_monitor.csv'))
    try: write_ledger(M)
    except Exception as e: core.log.warning('breadth ledger failed: %s', e)
    esc = None                                    # 🚪 escape plan warnings; they replace the plain RISK OFF message (same rule), so nothing is sent twice
    try:
        import escape_plan; esc = escape_plan.run(c, M['nifty50'], last['above_200dma_%'])
        if esc['crash']: act = f"MID 10 / GROWTH 10: 0% stocks, 100% gold (GOLDBEES) (crash rule: NIFTY 50 fell 7%+ in 5 trading days, {esc['hit']})."
    except Exception as e: core.log.error('escape plan failed: %s', e)
    prev = core.paper_path('market_signal.json'); old = json.load(open(prev)) if os.path.exists(prev) else {}
    now = {'date': str(t.date()), 'signal': sig, 'action': act, 'mf': mf, 'warnings': warn,
           'numbers': {k: (None if pd.isna(v) else v if isinstance(v, str) else (bool(v) if isinstance(v, (bool, np.bool_)) else round(float(v), 2))) for k, v in last.items()}}
    json.dump(now, open(prev, 'w'), indent=1)
    try: chart(M, core.paper_path('market_chart.png'))
    except Exception as e: core.log.warning('chart failed: %s', e)
    try: atlas_charts(M)
    except Exception as e: core.log.warning('atlas charts failed: %s', e)
    try: sector_chart(c)
    except Exception as e: core.log.warning('sector chart failed: %s', e)
    text = '\n'.join([f'🚨 MARKET MONITOR {t.date()}: {sig}', act, mf] + (['Warnings: ' + '; '.join(warn)] if warn else []))
    print(text)
    if os.environ.get('TEST_ALERT') == 'true':
        try: outputs.telegram(c, 'Test alert from your NSE engine ✅\n' + text)
        except Exception as e: core.log.error('telegram test failed: %s', e)
    if old.get('signal') and old['signal'] != sig and not (esc and 'RISK OFF' in old['signal'] + sig):
        try: outputs.telegram(c, 'Market signal changed: ' + old['signal'] + ' → ' + text)
        except Exception as e: core.log.error('telegram failed: %s', e)
    f = lambda v, d=1: '' if pd.isna(v) else round(float(v), d)
    lines = [f'🚨 MARKET MONITOR — {t.date()} close:  {sig}', act, mf,
             'Warnings: ' + ('; '.join(warn) if warn else 'none'),
             'Tested rule (2015-2026): under 40% of the 500 most-traded stocks above their 200-DMA → MID 10 50% stocks + 50% gold; under 25% → all gold. Everything else is a warning only.']
    hdr = ['Date', 'Signal', '% above 10-DMA', '% above 20-DMA', '% above 50-DMA', '% above 200-DMA', '4% up', '4% down', '5-day ratio', '10-day ratio',
           'New 52w highs', 'New 52w lows', 'NH-NL (20 days)', 'NIFTY 50', 'NIFTY 200-DMA', 'NIFTY from 52w high %', 'Hindenburg (30d)', 'Zweig thrust (60d)', 'Death cross',
           '% above 5-DMA', 'Stockbee 4% bull', '4% bear', 'SB 5-day ratio', 'SB 10-day ratio', 'Q25 bull', 'Q25 bear', 'M25 bull', 'M25 bear', 'M50 bull', 'M50 bear',
           '34/13 bull', '34/13 bear', 'MBM net breadth %', '+15% in 5d %', '-10% in 5d %']
    rows = []
    for d, r in hist.iloc[::-1].iloc[:120].iterrows():
        s = verdict(r)[0]
        rows.append([str(d.date()), s, f(r['above_10dma_%']), f(r['above_20dma_%']), f(r['above_50dma_%']), f(r['above_200dma_%']), int(r['up_4%']), int(r['down_4%']),
                     f(r['ratio_5d'], 2), f(r['ratio_10d'], 2), int(r['new_highs']), int(r['new_lows']), int(r['nh_nl_20d']) if pd.notna(r['nh_nl_20d']) else '',
                     f(r['nifty50'], 0), f(r['nifty_200dma'], 0), f(r['nifty_from_high_%']), 'YES' if r['hindenburg_30d'] else '', 'YES' if r['zweig_thrust_60d'] else '', 'YES' if r['death_cross'] else '',
                     f(r['above_5dma_%'])] + [int(r[k]) if pd.notna(r[k]) else '' for k in ['sb_4up', 'sb_4dn']] + [f(r['sb_ratio5'], 2), f(r['sb_ratio10'], 2)]
                    + [int(r[k]) if pd.notna(r[k]) else '' for k in ['sb_q25up', 'sb_q25dn', 'sb_m25up', 'sb_m25dn', 'sb_m50up', 'sb_m50dn', 'sb_34_13up', 'sb_34_13dn']]
                    + [f(r['mbm_net_%'], 2), f(r['mbm_15up5d_%'], 2), f(r['mbm_10dn5d_%'], 2)])
    try: outputs.sheet(c, hdr, rows, lines, tab='🚨 MARKET MONITOR')
    except Exception as e: core.log.error('sheet failed: %s', e)
    try: outputs.mirror_tabs(c, ['🚨 MARKET MONITOR'])
    except Exception as e: core.log.error('mirror failed: %s', e)

if __name__ == '__main__':
    main()
