#!/usr/bin/env python3
"""Short-term (BTST / intraday-from-daily-data / 2-5 day swing) backtest (PARESH 4 Dec 2026: "a system for daily gain").
Research only - does not touch MID 10, the live engine, sheets or paper portfolios.

Data: NSE bhavcopies 2013+ (OPEN/HIGH/LOW/CLOSE, delisted stocks included), split/bonus adjusted (stop_bt.load()).
Universe each day: price >= 50, 20-day median traded value >= Rs 25 Cr, top 200 by that value (liquid stocks only).
Trading from 2015-01-01. Halves: 2015-20 and 2021-now.

Entry/exit prices come from the daily file, so only these trades are possible without minute data:
  buy at close / sell next open (BTST overnight), buy close / sell next close, buy open / sell same close (intraday),
  short open / cover close (intraday short), and multi-day swings exiting at a close.
Buying "at the close" assumes the signal is known a few minutes before 3:30 PM (small look-ahead); slippage covers part of it.

Costs (Zerodha, Dec 2026): delivery - brokerage 0, STT 0.1% buy + sell, stamp 0.015% buy, NSE txn 0.00297%/side,
SEBI Rs10/Cr, GST 18% on (txn+SEBI), DP Rs15.93 per sell. Intraday (MIS) - brokerage min(Rs20, 0.03%)/order,
STT 0.025% sell, stamp 0.003% buy, txn 0.00297%/side, GST 18% on (brokerage+txn+SEBI).
Slippage 0.05%/side base (also 0.15% stress). Tax: delivery gains = STCG (15.6% before 23 Jul 2024, 20.8% after, incl. cess),
intraday = speculative income at 31.2% (30% slab + cess). Net FY loss carried forward. Rs 10 lakh, 5 slots (Rs 2 lakh/trade).
"""
import os, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import stop_bt as sb

OUT = os.path.join(HERE, 'results'); os.makedirs(OUT, exist_ok=True)
CAP = 1_000_000; K = 5
TRADE_FROM = pd.Timestamp('2015-01-01')
log = sb.log

def cost_frac(kind, size, slip):
    """Round-trip cost as a fraction of trade value (excl. slippage handled separately)."""
    txn = 0.0000297; sebi = 0.000001
    if kind == 'deliv':
        return 0.001 * 2 + 0.00015 + 2 * txn + 2 * sebi + 0.18 * (2 * txn + 2 * sebi) + 15.93 / size + 2 * slip
    brk = min(20.0, 0.0003 * size) / size
    return 2 * brk + 0.00025 + 0.00003 + 2 * txn + 2 * sebi + 0.18 * (2 * brk + 2 * txn + 2 * sebi) + 2 * slip

def tax_rate(kind, day):
    if kind == 'intra': return 0.312
    return 0.208 if day >= pd.Timestamp('2024-07-23') else 0.156

t0 = time.time()
c, A, O, H, Lo, TV, I = sb.load()
dates = A.index; nd, ns = A.shape
C = A.to_numpy(); Op = O.to_numpy(); Hi = H.to_numpy(); L = Lo.to_numpy(); V = TV.to_numpy()
log('loaded', A.shape, f'{time.time()-t0:.0f}s')

Cdf = A
med20 = TV.rolling(20, min_periods=15).median().to_numpy()
avg20 = TV.rolling(20, min_periods=15).mean().shift(1).to_numpy()
ma5 = Cdf.rolling(5).mean().to_numpy(); ma50 = Cdf.rolling(50).mean().to_numpy(); ma200 = Cdf.rolling(200).mean().to_numpy()
hi20 = Cdf.rolling(20).max().shift(1).to_numpy()
d1 = Cdf.diff(); up = d1.clip(lower=0); dn = (-d1).clip(lower=0)
rs = up.ewm(alpha=0.5, adjust=False).mean() / dn.ewm(alpha=0.5, adjust=False).mean()
rsi2 = (100 - 100 / (1 + rs)).to_numpy()
prevC = np.vstack([np.full((1, ns), np.nan), C[:-1]])
ret1 = C / prevC - 1
rng = Hi - L
clv = np.where(rng > 0, (C - L) / np.where(rng > 0, rng, 1), np.nan)
tvr = V / avg20
# liquid universe at close of day d
liq = (C >= 50) & (med20 >= 25e7)
rank = np.full((nd, ns), np.inf)
for d in range(nd):
    m = liq[d] & np.isfinite(med20[d])
    if m.any():
        idx = np.nonzero(m)[0]; o = idx[np.argsort(-med20[d, idx])]
        rank[d, o] = np.arange(1, len(o) + 1)
U = rank <= 200
Uprev = np.vstack([np.zeros((1, ns), bool), U[:-1]])
gap = Op / prevC - 1
log('features', f'{time.time()-t0:.0f}s')

def shift_prev(x):
    return np.vstack([np.full((1, ns), np.nan), x[:-1]])
ma200p, ma50p = shift_prev(ma200), shift_prev(ma50)

# Strategy definitions: (name, kind, signal day-matrix, score (higher=better), entry, exit)
# entry 'close' (signal at close d) or 'open' (signal at open d). exit: 'o1' next open, 'c1' next close, 'id' same close,
# 'mr' first close above 5-day avg (max 5 days), 'h3' close after 3 days. side +1 long / -1 short.
with np.errstate(invalid='ignore'):
    S = [
        ('BTST strong close (+2%, near high, vol 1.5x)', 'deliv', U & (ret1 >= .02) & (clv >= .9) & (tvr >= 1.5) & (C > ma50), tvr, 'close', 'o1', 1),
        ('BTST strong close -> sell next close',          'deliv', U & (ret1 >= .02) & (clv >= .9) & (tvr >= 1.5) & (C > ma50), tvr, 'close', 'c1', 1),
        ('BTST 20-day breakout (vol 2x, >200DMA)',        'deliv', U & (C > hi20) & (tvr >= 2) & (C > ma200), tvr, 'close', 'o1', 1),
        ('Breakout -> hold 3 days',                       'deliv', U & (C > hi20) & (tvr >= 2) & (C > ma200), tvr, 'close', 'h3', 1),
        ('BTST sharp fall in uptrend (-3%, near low)',    'deliv', U & (ret1 <= -.03) & (clv <= .2) & (C > ma200), -ret1, 'close', 'o1', 1),
        ('RSI(2)<10 in uptrend -> sell next open',        'deliv', U & (rsi2 < 10) & (C > ma200), -rsi2, 'close', 'o1', 1),
        ('RSI(2)<10 in uptrend -> exit above 5DMA (swing)', 'deliv', U & (rsi2 < 10) & (C > ma200), -rsi2, 'close', 'mr', 1),
        ('RSI(2)<5 in uptrend -> exit above 5DMA (swing)',  'deliv', U & (rsi2 < 5) & (C > ma200), -rsi2, 'close', 'mr', 1),
        ('Intraday: buy gap-down >2% in uptrend',         'intra', Uprev & (gap <= -.02) & (prevC > ma200p), -gap, 'open', 'id', 1),
        ('Intraday: buy gap-up >2% (continuation)',       'intra', Uprev & (gap >= .02) & (prevC > ma50p), gap, 'open', 'id', 1),
        ('Intraday: short gap-up >2% (fade)',             'intra', Uprev & (gap >= .02), gap, 'open', 'id', -1),
        ('Control: buy any 5 liquid uptrend stocks close->open', 'deliv', U & (C > ma200), -rank, 'close', 'o1', 1),
    ]
start = int(np.searchsorted(dates.values, TRADE_FROM.to_datetime64()))
BAD = 0.25   # a single-trade move beyond 25% is treated as a data error and skipped

def exit_of(d, j, ex):
    if ex == 'o1': return (d + 1, Op[d + 1, j]) if d + 1 < nd else None
    if ex == 'c1': return (d + 1, C[d + 1, j]) if d + 1 < nd else None
    if ex == 'id': return (d, C[d, j])
    if ex == 'h3': return (d + 3, C[d + 3, j]) if d + 3 < nd else None
    if ex == 'mr':
        for k in range(1, 6):
            if d + k >= nd: return None
            if C[d + k, j] > ma5[d + k, j] or k == 5: return (d + k, C[d + k, j])

def run(name, kind, sig, score, entry, ex, side, slip):
    nav = CAP; navs = np.full(nd, np.nan); open_pos = []  # (exit_day, ret_net, alloc)
    trades = []; fy_gain = 0.0; carry = 0.0; cur_fy = None; tax_paid = 0.0; invested_days = 0
    gross = []
    for d in range(start, nd):
        t = dates[d]; fy = t.year if t.month >= 4 else t.year - 1
        if cur_fy is None: cur_fy = fy
        if fy != cur_fy:          # settle tax for the finished FY
            net = fy_gain + carry
            if net > 0: tx = net * tax_rate(kind, t); nav -= tx; tax_paid += tx; carry = 0.0
            else: carry = net
            fy_gain = 0.0; cur_fy = fy
        # close positions exiting today
        still = []
        for p in open_pos:
            if p[0] <= d:
                pnl = p[2] * p[1]; nav += pnl; fy_gain += pnl
            else: still.append(p)
        open_pos = still
        free = K - len(open_pos)
        if free > 0:
            row = np.nonzero(sig[d] & np.isfinite(score[d]))[0]
            if len(row):
                row = row[np.argsort(-score[d, row])]
                held = {p[3] for p in open_pos}
                for j in row:
                    if free == 0: break
                    if j in held: continue
                    px = Op[d, j] if entry == 'open' else C[d, j]
                    e = exit_of(d, j, ex)
                    if e is None or not np.isfinite(px) or px <= 0 or not np.isfinite(e[1]): continue
                    r = side * (e[1] / px - 1)
                    if abs(r) > BAD: continue
                    alloc = nav / K
                    rn = r - cost_frac(kind, alloc, slip)
                    gross.append(r); trades.append((t, r - cost_frac(kind, CAP / K, slip), e[0] - d))   # stats at Rs 2 lakh/trade
                    if ex == 'id':                     # same-day: settle now
                        pnl = alloc * rn; nav += pnl; fy_gain += pnl
                    else: open_pos.append((e[0], rn, alloc, j, px, side))
                    free -= 1
        if open_pos or (trades and trades[-1][0] == t): invested_days += 1
        if nav <= 0.05 * CAP: navs[d] = nav; break      # ruined: stop trading
        navs[d] = nav + sum(p[2] * p[5] * (C[d, p[3]] / p[4] - 1) for p in open_pos if np.isfinite(C[d, p[3]]))   # marked to close
    nv = pd.Series(navs, index=dates).iloc[start:].ffill()
    T = pd.DataFrame(trades, columns=['date', 'ret', 'days'])
    def cagr(a, b):
        x = nv[(nv.index >= a) & (nv.index < b)]
        if len(x) < 50: return np.nan
        yrs = (x.index[-1] - x.index[0]).days / 365.25
        return (x.iloc[-1] / x.iloc[0]) ** (1 / yrs) - 1
    yr = nv.resample('YE').last().pct_change()
    yr.iloc[0] = nv.resample('YE').last().iloc[0] / nv.iloc[0] - 1
    dd = (nv / nv.cummax() - 1).min()
    return {'strategy': name, 'type': 'intraday' if kind == 'intra' else ('swing' if ex in ('mr', 'h3') else 'BTST/overnight'),
            'slippage_side_%': slip * 100, 'trades': len(T), 'trades_per_year': len(T) / ((dates[-1] - dates[start]).days / 365.25),
            'win_rate_%': 100 * (T['ret'] > 0).mean() if len(T) else np.nan,
            'avg_gross_%': 100 * np.mean(gross) if gross else np.nan, 'avg_net_%': 100 * T['ret'].mean() if len(T) else np.nan,
            'cagr_after_tax_%': 100 * cagr(dates[start], dates[-1] + pd.Timedelta(days=1)),
            'cagr_2015_20_%': 100 * cagr(pd.Timestamp('2015-01-01'), pd.Timestamp('2021-01-01')),
            'cagr_2021_now_%': 100 * cagr(pd.Timestamp('2021-01-01'), dates[-1] + pd.Timedelta(days=1)),
            'max_fall_%': 100 * dd, 'worst_year_%': 100 * yr.min(), 'tax_paid_L': tax_paid / 1e5,
            'final_value_L': nv.iloc[-1] / 1e5}, T.assign(strategy=name, slip=slip)

rows = []; allT = []
for slip in (0.0005, 0.0015):
    for s in S:
        r, T = run(*s, slip=slip); rows.append(r); allT.append(T)
        log(f"{slip*100:.2f}% {r['strategy'][:45]:45s} n={r['trades']:5d} win={r['win_rate_%']:.1f} gross={r['avg_gross_%']:.3f} net={r['avg_net_%']:.3f} cagr={r['cagr_after_tax_%']:.1f} h1={r['cagr_2015_20_%']:.1f} h2={r['cagr_2021_now_%']:.1f} dd={r['max_fall_%']:.1f}")
R = pd.DataFrame(rows).round(2)
R.to_csv(os.path.join(OUT, 'btst_summary.csv'), index=False)
pd.concat(allT).to_csv(os.path.join(OUT, 'btst_trades.csv.gz'), index=False)
ni = I['NIFTY50'].loc[dates[start]:].dropna()
nifty = 100 * ((ni.iloc[-1] / ni.iloc[0]) ** (365.25 / (ni.index[-1] - ni.index[0]).days) - 1)
with open(os.path.join(OUT, 'btst_summary.md'), 'w') as f:
    f.write(f'# Short-term (BTST / intraday / swing) test, {dates[start].date()} to {dates[-1].date()}\n\n')
    f.write(f'Liquid top-200 stocks (>= Rs 25 Cr/day), 5 slots of Rs 2 lakh, full Zerodha costs, tax. NIFTY 50 price CAGR {nifty:.1f}%.\n\n')
    f.write(R.to_string(index=False))
log('done', f'{time.time()-t0:.0f}s')
