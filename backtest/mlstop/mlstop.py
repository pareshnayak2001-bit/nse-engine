"""Adaptive ML Trailing Stop [BOSWaves] (TradingView 2mgFal7W, open source, MPL 2.0) rewritten in Python from its Pine code.
down(H,L,C,...) -> bool matrix: True on days the indicator is in its red ("down") state at the close.
Each stock is computed on its own traded days only. Uses nothing later than the day itself.
"""
import numpy as np
from numba import njit, prange

@njit(cache=True, error_model='numpy')
def one(h, l, c, kl, fast, slow, atrp, mult, adapt, K, LB, PL, w):
    n = len(c); tr = np.zeros(n, np.int8); stop = np.full(n, np.nan)
    fsc = 2. / (fast + 1); ssc = 2. / (slow + 1)
    nm = np.full(n, .5)                                   # price position inside its own last PL closes
    for i in range(PL - 1, n):
        a = c[i - PL + 1:i + 1].max(); b = c[i - PL + 1:i + 1].min()
        if a > b: nm[i] = (c[i] - b) / (a - b)
    atr = np.nan; s = 0.; sl = ss = ls = sh = np.nan; t = 0; pred = .5; conf = 0.
    dist = np.empty(LB + 1); out = np.empty(LB + 1)
    for i in range(n):
        x = h[i] - l[i] if i == 0 else max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        if i < atrp:
            s += x
            if i == atrp - 1: atr = s / atrp              # Wilder's average, as ta.atr
        else: atr = (atr * (atrp - 1) + x) / atrp
        if i < kl or atr != atr: continue
        v = 0.
        for k in range(i - kl + 1, i + 1): v += abs(c[k] - c[k - 1])
        er = abs(c[i] - c[i - kl]) / v if v != 0 else 0.
        sc = (er * (fsc - ssc) + ssc) ** 2
        if w > 0 and i > LB + 2 * PL:                     # nearest-neighbour vote on what similar 5-day shapes did next
            m = 0
            for o in range(PL, LB + 1):
                q = 0.
                for k in range(PL): d = nm[i - k] - nm[i - k - o]; q += d * d
                dist[m] = np.sqrt(q); out[m] = 1. if c[i - o + PL] > c[i - o] else 0.; m += 1
            tw = 0.; ws = 0.; bull = 0
            for a_ in range(K):
                mi = a_
                for b_ in range(a_ + 1, m):
                    if dist[b_] < dist[mi]: mi = b_
                dist[a_], dist[mi] = dist[mi], dist[a_]; out[a_], out[mi] = out[mi], out[a_]
                g = 1. / (dist[a_] + .001) if dist[a_] > 0 else 1.
                ws += out[a_] * g; tw += g; bull += out[a_] > .5
            pred = ws / tw; conf = abs(bull / K - .5) * 2
        adj = (pred - .5) * w * conf
        sd = atr * mult * (1 + (1 - er) * adapt)
        rl = c[i] - sd * (1 - adj); rs = c[i] + sd * (1 + adj)
        sl = rl if sl != sl else sl + sc * (rl - sl); ss = rs if ss != ss else ss + sc * (rs - ss)
        pl, ps = ls, sh
        ls = max(sl, pl) if (pl == pl and c[i - 1] > pl) else sl
        sh = min(ss, ps) if (ps == ps and c[i - 1] < ps) else ss
        if ps == ps and c[i] > ps: t = 1
        elif pl == pl and c[i] < pl: t = -1
        tr[i] = t; stop[i] = ls if t == 1 else sh
    return tr, stop

@njit(cache=True, parallel=True, error_model='numpy')
def _all(H, L, C, kl, fast, slow, atrp, mult, adapt, K, LB, PL, w):
    nD, nS = C.shape; R = np.zeros((nD, nS), np.int8)
    for j in prange(nS):
        ix = np.nonzero(C[:, j] > 0)[0]
        if len(ix) < 60: continue
        c = C[ix, j].copy(); h = H[ix, j].copy(); l = L[ix, j].copy()
        for i in range(len(c)):
            if not h[i] >= c[i]: h[i] = c[i]
            if not l[i] <= c[i]: l[i] = c[i]
        t, _ = one(h, l, c, kl, fast, slow, atrp, mult, adapt, K, LB, PL, w)
        for i in range(len(ix)): R[ix[i], j] = t[i]
    return R

def state(H, L, C, kl=20, fast=15, slow=50, atrp=21, mult=2.5, adapt=1., K=7, LB=100, PL=5, w=.2):
    """+1 green, -1 red, 0 not ready / no trade that day."""
    return _all(H, L, C, kl, fast, slow, atrp, float(mult), float(adapt), K, LB, PL, float(w))
