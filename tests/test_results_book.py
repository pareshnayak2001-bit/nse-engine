"""RESULTS JUMP 10 paper book: dates, buys, exits, market rule.  Run: python tests/test_results_book.py"""
import os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, results_book as R

def world(n=90, sig=None, off=(), down=(), lock=()):
    D = pd.bdate_range('2027-01-01', periods=n); S = [f'S{i}' for i in range(14)]; C = np.full((n, 14), 100.); H, L = C + 1, C - 1
    for i, j in lock: C[i, j] = H[i, j] = L[i, j] = 105.
    wk = lambda i: max(k for k in range(i + 1) if D[k].weekday() == 4)
    return dict(D=D, C=C, T=np.ones((n, 14), bool), H=H, L=L, ci={s: k for k, s in enumerate(S)}, sig=lambda i: (sig or {}).get(i, []), expo=lambda i: .5 if i in off else 1.,
                st=lambda i: {s: {'up': s not in down, 'level': 80., 'week_end': D[wk(i)].date()} for s in S}, open=lambda i: {s: .99 for s in S}, gold=lambda d: 50.)
def play(X):
    B = R.new_book(); [0 for _ in R.run(B, X)]; return B

def test_notices():
    bm = 'Infosys Limited                INFY           : 14-Jan-2027 To consider the financial results for the quarter\nABC Limited    ABC   : 15-Jan-2027 Fund raising\n'
    assert R.notices(bm, 'bm') == [('INFY', '14-Jan-2027')]
    an = 'XYZ Limited      XYZ   : XYZ Limited has informed the Exchange that the board meeting is to be held on January 21, 2027 to consider\n the quarterly results\n'
    assert R.notices(an, 'an') == [('XYZ', 'January 21, 2027')]
    D = pd.bdate_range('2027-01-01', periods=40); M = pd.DataFrame({'symbol': ['A', 'A', 'B'], 'meeting': pd.to_datetime(['2027-01-12', '2027-01-13', '2027-01-16'])})
    F = R.first_meetings(M, D); assert D[[k for k, v in F.items() if 'A' in v][0]] == pd.Timestamp('2027-01-13') and sum('A' in v for v in F.values()) == 1
    assert D[[k for k, v in F.items() if 'B' in v][0]] == pd.Timestamp('2027-01-19')      # a Saturday meeting counts from Monday

def test_buy_hold_sell():
    B = play(world(sig={4: [('S1', .08)]})); b, s = B['log']
    assert b['action'] == 'BUY' and b['exec_date'] == str(world()['D'][5].date()) and b['exec_price'] == 99.0
    assert s['action'].startswith('SELL (63') and s['exec_date'] == str(world()['D'][5 + 63].date()), s
    c = B['closed'][0]; assert c['pnl'] < 0 and abs(c['pnl_pct'] + .6) < .05      # same price in and out: only costs lost
    assert B['value'] > 1e6      # idle cash earns 6% a year

def test_places_rule_and_locks():
    many = {4: [(f'S{i}', .06) for i in range(12)]}; B = play(world(n=8, sig=many)); assert len(B['pos']) == 10 and [x[3] for x in B['signals']].count('not bought: 10 places full') == 2
    B = play(world(n=8, sig=many, off=range(3, 8))); assert not B['pos'] and B['gold_units'] > 0 and B['cash'] < 1 and B['exposure'] == .5
    B = play(world(n=12, sig={8: [('S1', .06)]}, off=(3, 4))); assert list(B['pos']) == ['S1'] and B['gold_units'] == 0
    B = play(world(n=8, sig={4: [('S3', .06)]}, lock=[(5, 3)])); assert not B['pos'] and 'locked' in B['signals'][0][3]

def test_weekly_exit_and_catch_up():
    X = world(n=30, sig={4: [('S2', .06)]}, down=('S2',)); B = play(X); assert B['closed'][0]['why'] == 'weekly SuperTrend down' and pd.Timestamp(B['closed'][0]['out']).weekday() == 0
    Y = copy.copy(X); B2 = R.new_book()
    for i in R.run(B2, dict(Y, D=X['D'][:12])): pass
    for i in R.run(B2, Y): pass
    assert B2 == B, 'two part runs give the same book as one'

if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'): f(); print('ok', k)
