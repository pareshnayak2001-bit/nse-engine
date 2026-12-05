#!/usr/bin/env python3
"""Tight-risk breakout test (PARESH 5 Dec 2026: copy Minervini / Manas Arora style risk control for intraday + BTST).
Research only. Same data, costs, slippage and tax as btst_bt.py (4 Dec).

Setup on day d (all need strong RS = 6-month return in the top 20% of the universe, close > 50DMA > 200DMA,
within 15% of the 52-week high, NIFTY 50 above its 50DMA = market filter):
  NR7    : day d range is the smallest of the last 7 days
  INSIDE : day d high <= previous high and low >= previous low
  VCP    : 10-day high-low range <= 10% of price and 3-day range <= 4% (tightening)
  FLAG   : up >= 20% over days d-30..d-5, then the last 5 days range <= 7%
Pivot = setup high (VCP/FLAG: highest high of the tight window). Next day: buy-stop at pivot (fill at max(open, pivot) + slippage),
skipped if it opens > 3% above pivot (no chasing) or never trades above the pivot.
Stop: 'low' = setup low (VCP/FLAG: window low), or 'atr' = entry - 1 x ATR(14). Risk > 8% of price -> skipped.
Size: 1% of capital at risk per trade, max 25% of capital in one stock, max 5 open; ranked by RS.
Half booked at 2R. Holds: 'intra' (rest sold at the same day's close, MIS costs), 'btst' (rest sold next day open),
'swing' (stop to breakeven after 2R, rest exits on a close below 10DMA or after 20 days).
Daily bars can't tell whether the low came before or after the breakout on entry day:
  'worst' = any touch of the stop that day counts as stopped; 'best' = stopped on entry day only if it opened above the pivot
  and then touched the stop, or closed below the stop. The truth is in between (needs 1-minute data).
Universe: price >= 50, 20-day median value >= Rs 10 Cr, top 500 by value. Trading from 2015.
"""
import os, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb

OUT = os.path.join(HERE, 'results'); os.makedirs(OUT, exist_ok=True)
CAP = 1_000_000; KMAX = 5; RISK = 0.01; MAXW = 0.25
TRADE_FROM = pd.Timestamp('2015-01-01'); log = sb.log

def cost_frac(kind, size, slip):
    txn = 0.0000297; sebi = 0.000001
    if kind == 'deliv':
        return 0.002 + 0.00015 + 2 * txn + 2 * sebi + 0.18 * (2 * txn + 2 * sebi) + 15.93 / size + 2 * slip
    brk = min(20.0, 0.0003 * size) / size
    return 2 * brk + 0.00025 + 0.00003 + 2 * txn + 2 * sebi + 0.18 * (2 * brk + 2 * txn + 2 * sebi) + 2 * slip

def tax_rate(kind, day):
    if kind == 'intra': return 0.312
    return 0.208 if day >= pd.Timestamp('2024-07-23') else 0.156

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
dates = A.index; nd, ns = A.shape
C = A.to_numpy(); Op = O.to_numpy(); Hi = H.to_numpy(); L = Lo.to_numpy()
log('loaded', A.shape, f'{time.time()-t0:.0f}s')
med20 = TV.rolling(20, min_periods=15).median().to_numpy()
ma10 = A.rolling(10).mean().to_numpy(); ma50 = A.rolling(50).mean().to_numpy(); ma200 = A.rolling(200).mean().to_numpy()
hi252 = H.rolling(252, min_periods=150).max().to_numpy()
r6 = (A / A.shift(126) - 1).to_numpy()
prevC = np.vstack([np.full((1, ns), np.nan), C[:-1]])
tr = np.fmax(Hi - L, np.fmax(np.abs(Hi - prevC), np.abs(L - prevC)))
atr = pd.DataFrame(tr).rolling(14).mean().to_numpy()
rngd = Hi - L
nr7 = rngd <= pd.DataFrame(rngd).rolling(7).min().to_numpy()
pH = np.vstack([np.full((1, ns), np.nan), Hi[:-1]]); pL = np.vstack([np.full((1, ns), np.nan), L[:-1]])
inside = (Hi <= pH) & (L >= pL)
h10 = H.rolling(10).max().to_numpy(); l10 = Lo.rolling(10).min().to_numpy()
h3 = H.rolling(3).max().to_numpy(); l3 = Lo.rolling(3).min().to_numpy()
h5 = H.rolling(5).max().to_numpy(); l5 = Lo.rolling(5).min().to_numpy()
c30 = A.shift(30).to_numpy(); c5 = A.shift(5).to_numpy()
liq = (C >= 50) & (med20 >= 10e7)
U = np.zeros((nd, ns), bool); RS = np.full((nd, ns), np.nan)
for d in range(nd):
    m = liq[d] & np.isfinite(med20[d])
    if m.sum() < 50: continue
    idx = np.nonzero(m)[0]; o = idx[np.argsort(-med20[d, idx])][:500]; U[d, o] = True
    x = r6[d, o]; ok = np.isfinite(x)
    if ok.sum() > 20: RS[d, o[ok]] = pd.Series(x[ok]).rank(pct=True).to_numpy()
ni = I['NIFTY50']; mkt = (ni > ni.rolling(50).mean()).to_numpy()
with np.errstate(invalid='ignore'):
    base = U & (RS >= 0.8) & (C > ma50) & (ma50 > ma200) & (C >= 0.85 * hi252) & mkt[:, None]
    SET = {
        'NR7':    (base & nr7, Hi, L),
        'INSIDE': (base & inside, Hi, L),
        'VCP':    (base & ((h10 - l10) <= 0.10 * C) & ((h3 - l3) <= 0.04 * C), h10, l3),
        'FLAG':   (base & (c5 / c30 - 1 >= 0.20) & ((h5 - l5) <= 0.07 * C), h5, l5),
    }
log('setups', {k: int(v[0][:].sum()) for k, v in SET.items()}, f'{time.time()-t0:.0f}s')
start = int(np.searchsorted(dates.values, TRADE_FROM.to_datetime64()))

def outcome(j, e, pivot, setup_low, stopm, hold, fill, slip):
    """Returns (gross_return, exit_day, entry, risk_frac) or None."""
    if e >= nd or not np.isfinite(Op[e, j]) or not np.isfinite(Hi[e, j]): return None
    if Hi[e, j] < pivot or Op[e, j] > pivot * 1.03: return None
    entry = max(Op[e, j], pivot) * (1 + slip)
    stop = setup_low if stopm == 'low' else entry - atr[e - 1, j]
    if not np.isfinite(stop) or stop >= entry: return None
    rf = (entry - stop) / entry
    if rf > 0.08 or rf < 0.003: return None
    tgt = entry + 2 * (entry - stop)
    hit = L[e, j] <= stop
    if fill == 'best': hit = (Op[e, j] >= pivot and L[e, j] <= stop) or C[e, j] <= stop
    sx = stop * (1 - slip)
    if hit: return sx / entry - 1, e, entry, rf
    part = 0.0
    if Hi[e, j] >= tgt: part = 0.5
    def blend(px): return part * (tgt * (1 - slip) / entry - 1) + (1 - part) * (px / entry - 1)
    if hold == 'intra': return blend(C[e, j] * (1 - slip)), e, entry, rf
    if hold == 'btst':
        if e + 1 >= nd or not np.isfinite(Op[e + 1, j]): return None
        return blend(Op[e + 1, j] * (1 - slip)), e + 1, entry, rf
    stp = entry if part else stop
    for k in range(e + 1, min(e + 21, nd)):
        if not np.isfinite(C[k, j]): return blend(C[k - 1, j] * (1 - slip)), k - 1, entry, rf
        if Op[k, j] <= stp: return blend(Op[k, j] * (1 - slip)), k, entry, rf
        if L[k, j] <= stp: return blend(stp * (1 - slip)), k, entry, rf
        if not part and Hi[k, j] >= tgt: part = 0.5; stp = entry
        if C[k, j] < ma10[k, j] or k == min(e + 20, nd - 1): return blend(C[k, j] * (1 - slip)), k, entry, rf
    return None

def run(setup, stopm, hold, fill, slip):
    sig, PIV, SL = SET[setup]; kind = 'intra' if hold == 'intra' else 'deliv'
    nav = CAP; navs = np.full(nd, np.nan); pos = []; T = []
    fy_gain = 0.0; carry = 0.0; cur = None
    for d in range(start, nd):
        t = dates[d]; fy = t.year if t.month >= 4 else t.year - 1
        if cur is None: cur = fy
        if fy != cur:
            net = fy_gain + carry
            if net > 0: nav -= net * tax_rate(kind, t); carry = 0.0
            else: carry = net
            fy_gain = 0.0; cur = fy
        keep = []
        for p in pos:
            if p[0] <= d: nav += p[1]; fy_gain += p[1]
            else: keep.append(p)
        pos = keep
        # entries today from yesterday's setups
        y = d - 1; row = np.nonzero(sig[y])[0]
        if len(row) and len(pos) < KMAX:
            row = row[np.argsort(-RS[y, row])]
            held = {p[2] for p in pos}; used = sum(p[3] for p in pos)
            for j in row:
                if len(pos) >= KMAX: break
                if j in held: continue
                o = outcome(j, d, PIV[y, j], SL[y, j], stopm, hold, fill, slip)
                if o is None: continue
                g, ex, entry, rf = o
                alloc = min(nav * RISK / rf, nav * MAXW, nav - used)
                if alloc < 10000: break
                net = g - cost_frac(kind, alloc, slip) + 2 * slip   # slippage already inside prices
                if abs(g) > 0.4: continue
                pnl = alloc * net; T.append((t, net, g / rf, alloc / nav))
                if ex <= d: nav += pnl; fy_gain += pnl
                else: pos.append((ex, pnl, j, alloc)); used += alloc
        navs[d] = nav
        if nav < 0.05 * CAP: break
    nv = pd.Series(navs, index=dates).iloc[start:].ffill()
    T = pd.DataFrame(T, columns=['date', 'ret', 'R', 'w'])
    def cagr(a, b):
        x = nv[(nv.index >= a) & (nv.index < b)].dropna()
        if len(x) < 50: return np.nan
        return (x.iloc[-1] / x.iloc[0]) ** (365.25 / (x.index[-1] - x.index[0]).days) - 1
    end = dates[-1] + pd.Timedelta(days=1)
    yr = nv.resample('YE').last(); yr = pd.concat([pd.Series([CAP], index=[yr.index[0] - pd.Timedelta(days=365)]), yr]).pct_change().dropna()
    return {'setup': setup, 'stop': stopm, 'hold': hold, 'entry_day_fill': fill, 'slip_%': slip * 100, 'trades': len(T),
            'trades_yr': round(len(T) / ((dates[-1] - dates[start]).days / 365.25), 1),
            'win_%': 100 * (T['ret'] > 0).mean() if len(T) else np.nan, 'avg_net_%': 100 * T['ret'].mean() if len(T) else np.nan,
            'avg_R': T['R'].mean() if len(T) else np.nan,
            'cagr_%': 100 * cagr(dates[start], end), 'cagr_2015_20_%': 100 * cagr(pd.Timestamp('2015-01-01'), pd.Timestamp('2021-01-01')),
            'cagr_2021_now_%': 100 * cagr(pd.Timestamp('2021-01-01'), end), 'max_fall_%': 100 * (nv / nv.cummax() - 1).min(),
            'worst_year_%': 100 * yr.min(), 'final_L': nv.iloc[-1] / 1e5}

rows = []
for slip in (0.0005, 0.0015):
    for fill in ('worst', 'best'):
        for setup in SET:
            for stopm in ('low', 'atr'):
                for hold in ('intra', 'btst', 'swing'):
                    r = run(setup, stopm, hold, fill, slip); rows.append(r)
                    log(f"{slip*100:.2f} {fill:5s} {setup:6s} {stopm:3s} {hold:5s} n={r['trades']:5d} win={r['win_%']:.0f} net={r['avg_net_%']:.2f} R={r['avg_R']:.2f} cagr={r['cagr_%']:.1f} h1={r['cagr_2015_20_%']:.1f} h2={r['cagr_2021_now_%']:.1f} dd={r['max_fall_%']:.0f}")
R = pd.DataFrame(rows).round(2)
R.to_csv(os.path.join(OUT, 'tight_summary.csv'), index=False)
nix = ni.loc[dates[start]:].dropna(); nifty = 100 * ((nix.iloc[-1] / nix.iloc[0]) ** (365.25 / (nix.index[-1] - nix.index[0]).days) - 1)
with open(os.path.join(OUT, 'tight_summary.md'), 'w') as f:
    f.write(f'# Tight-risk breakout test {dates[start].date()} to {dates[-1].date()} (NIFTY 50 {nifty:.1f}%/yr)\n\n')
    f.write(R.sort_values('cagr_%', ascending=False).to_string(index=False))
log('done', f'{time.time()-t0:.0f}s')
