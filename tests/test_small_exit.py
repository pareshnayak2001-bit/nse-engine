"""MID 10 WIDE: own price floor, and the one-day-fall exit for smaller shares only (2 Jan 2027).  Run: python tests/test_small_exit.py"""
import json, os, subprocess, sys, tempfile, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, core, outputs, run_monthly as M
CF = core.cfg(); PP = {p['id']: p for p in CF['portfolios']}; W = PP['mid400']

def test_config():
    assert not W.get('final') and not outputs.book_on(CF, W)                                          # paper, never on Telegram
    assert [i for i, p in PP.items() if 'min_price' in p or 'small_day_fall_exit' in p] == ['mid400']      # no other book changed

def test_price_floor():
    d = pd.bdate_range('2026-01-01', periods=3); S = ['A30', 'B15', 'C60']; f = lambda *v: pd.DataFrame([v] * 3, index=d, columns=S, dtype=float)
    F = {'C': f(30, 15, 60), 'n': f(260, 260, 260), 'r12m': f(1, 1, 1), 'adv': f(9e7, 9e7, 8e7)}
    assert list(core.size_ranks(F, d[-1], CF, PP['mid10']).index) == ['C60'] and core.size_ranks(F, d[-1], CF, W).to_dict() == {'A30': 1, 'C60': 2}

def test_exit():
    """BIG (rank 180) and SMALL, LOCK, DIP (rank 300+) are held. BIG and SMALL fall 12%, LOCK 20% and is then locked for a day, DIP 9%."""
    T = tempfile.mkdtemp(); os.makedirs(T + '/state'); core.HERE = T; core.paper_path = lambda f: os.path.join(T, 'state', f); sent = []; outputs.telegram = lambda c, x: sent.append(x) or True
    d = pd.to_datetime(['2027-01-11', '2027-01-12', '2027-01-13', '2027-01-14']); S = ['BIG', 'SMALL', 'LOCK', 'DIP']
    C = pd.DataFrame([[100] * 4, [88, 88, 80, 91], [88, 90, 64, 91], [88, 90, 66, 70]], index=d, columns=S, dtype=float); H, L = C + 1, C - 1; H.at[d[2], 'LOCK'] = L.at[d[2], 'LOCK'] = 64
    core.build_ohlv = lambda c, cal_days=0: {'High': H, 'Low': L}; core.weekly_supertrend = lambda c: {}; core.EVENTS = {}; core.gold_price = lambda *a: None; M.stop_tab = lambda *a: None
    st = {'cash': 0., 'units': {s: 1000. for s in S}, 'pending': None, 'start': '2027-01-04', 'bench0': {}, 'exposure': 1.0, 'bought': {s: '2027-01-04' for s in S}, 'size_rank': {'BIG': 180, 'SMALL': 300, 'LOCK': 390, 'DIP': 320}}
    json.dump(st, open(core.paper_path('holdings_mid400.json'), 'w')); P = {k: v for k, v in W.items() if k not in ('regime_daily', 'seed_signal')}; left = []
    for t in (d[1], d[1], d[2], d[3]):      # the engine runs more than once an evening: the second run of a day must not sell
        M.run_portfolio(CF, types.SimpleNamespace(force=False), {'C': C.loc[:t]}, {}, t, P); left.append(sorted(json.load(open(core.paper_path('holdings_mid400.json')))['units']))
    assert left == [sorted(S), sorted(S), ['BIG', 'DIP', 'LOCK'], ['BIG', 'DIP']], left                   # BIG never sold; LOCK waits one day for a buyer
    st = json.load(open(core.paper_path('holdings_mid400.json'))); k = 1 - CF['portfolio']['cost_per_side']
    assert abs(st['cash'] - (90000 + 66000) * k) < 1e-6 and st['stopped'] == ['SMALL', 'LOCK'] and st['fall_sell'] == {'DIP': '2027-01-14'} and not sent, st
    g = pd.read_csv(T + '/paper_log_mid400.csv'); assert list(g['exec_price']) == [90, 66] and g['action'].str.startswith('EXIT-SELL').all()

if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'): f(); print('ok', k)
