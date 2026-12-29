"""Splits and bonuses in the paper books (30 Dec 2026, BOSCHLTD 1 share -> 20).  Run: python tests/test_splits.py"""
import os, sys, tempfile, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core, run_monthly as rm

def setup():
    core.HERE = tempfile.mkdtemp(); core._ADJ.clear(); core.EVENTS.clear(); core.AS_OF.clear()
    c = {'data': {'path': os.path.join(core.HERE, 'data')}, 'portfolio': {'capital': 1000.0, 'cost_per_side': 0.0}}
    os.makedirs(os.path.join(c['data']['path'], 'state')); core.symbol_changes = lambda c: pd.DataFrame(columns=['old', 'new', 'eff'])
    return c

def panel(c, raw, start='2026-12-21'):
    C = pd.DataFrame(raw, index=pd.bdate_range(start, periods=len(next(iter(raw.values()))))).astype(float)
    pd.DataFrame(columns=['date', 'symbol', 'gap', 'factor', 'source']).to_csv(core.state_path(c, 'corporate_actions.csv'), index=False)
    f = core.corporate_factors(c, C); return {'C': C * f.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)}

def splits(*rows): core.save_splits(pd.DataFrame(rows, columns=core.SPLIT_COLS).assign(ex_date=lambda d: pd.to_datetime(d['ex_date'])))

def test_text():
    f = core.split_factor_of
    assert f('BONUS 3:1') == 0.25 and abs(f('FVSPLT FRM RS 10 TO RS 2') - 0.2) < 1e-9 and abs(f('FV SPLT FRM RS10 TO RE 1') - 0.1) < 1e-9
    assert all(f(x) is None for x in ('INT DIV - RS 3 PER SH', 'SPLDIV - RS 5 PER SH', 'SCH AGMT-BONUS NCRPS 4:1', 'RIGHTS 1:5 @ PRM RS 10/-', 'DEMERGER'))

def test_book_keeps_its_value():
    c = setup(); splits(('A', '2026-12-23', 0.05, 'x'))
    F = panel(c, {'A': [1000, 1000, 60, 50, 50], 'B': [10, 10, 10, 10, 10]}); t = F['C'].index[-1]; P = {'id': 'x'}
    log, nav = (os.path.join(core.HERE, n) for n in ('log.csv', 'nav.csv'))
    pd.DataFrame([['', '2026-12-21', 'A', 'BUY', 1000.0, 50, 500, 1, '']], columns=['signal_date', 'exec_date', 'symbol', 'action', 'exec_price', 'weight_%', 'value_rs', 'rank', 'fscore']).to_csv(log, index=False)
    days = [str(d.date()) for d in F['C'].index]
    # the rows the old code wrote: 0.5 unit at the new price, a holiday row and a repeated day
    pd.DataFrame({'date': days[:4] + ['2026-12-26', days[3]] + days[4:], 'paper_value_rs': [1000, 1000, 530, 525, 525, 525, 525], 'paper_return_%': [0, 0, -47, -47.5, -47.5, -47.5, -47.5]}).to_csv(nav, index=False)
    st = {'cash': 0.0, 'units': {'A': 0.5, 'B': 50.0}, 'pending': None, 'start': days[0], 'bought': {'A': days[0], 'B': ''}, 'peak': {'A': 1000.0}}
    for _ in range(2):                                   # a second run on the same evening must change nothing
        rm.clean_nav(nav, F, t); rm.apply_splits(c, st, P, F, t, log, nav)
        N = pd.read_csv(nav); assert list(N['date']) == days and list(N['paper_value_rs']) == [1000, 1000, 1100, 1000, 1000], N
        assert abs(st['units']['A'] - 10) < 1e-9 and st['units']['B'] == 50 and abs(st['peak']['A'] - 50) < 1e-9
    assert list(N['paper_return_%']) == [0, 0, 10, 0, 0] and len(pd.read_csv(log)) == 2
    assert rm._entries(log)['A'] == (days[0], 50.0)
    assert core.adj_price('A', days[2], 60) == 60 and core.adj_price('A', days[0], 1000, until=days[1]) == 1000

def test_not_touched():
    c = setup(); splits(('A', '2026-12-23', 0.05, 'x'), ('B', '2026-12-28', 0.5, 'later'), ('D', '2026-12-23', 0.5, 'price did not move'))
    F = panel(c, {'A': [1000, 1000, 60, 50, 50], 'B': [10] * 5, 'D': [10] * 5}); t = F['C'].index[-1]; P = {'id': 'x'}
    st = {'cash': 0, 'units': {'A': 5.0, 'B': 1.0, 'D': 1.0}, 'start': '2026-12-21', 'bought': {'A': '2026-12-23', 'B': '', 'D': ''}}     # A bought on the ex-date, already at the new price
    rm.apply_splits(c, st, P, F, t, '/nonexistent', '/nonexistent'); assert st['units'] == {'A': 5.0, 'B': 1.0, 'D': 1.0}
    assert core.adj_price('B', '2026-12-21', 10) == 10 and core.adj_price('D', '2026-12-21', 10) == 10      # B's split is still ahead, D's never happened

def test_small_bonus_and_order_on_the_ex_date():
    c = setup(); splits(('A', '2026-12-24', 0.8, 'BONUS 1:4'))
    F = panel(c, {'A': [100, 100, 100, 80, 80]}); assert F['C']['A'].round(6).nunique() == 1       # no fake 20% fall in the chart
    t = F['C'].index[3]; log = os.path.join(core.HERE, 'l.csv')
    st = {'cash': 0, 'units': {'A': 4.0}, 'start': '2026-12-21', 'bought': {'A': '2026-12-21'}, 'pending': {'signal_date': '2026-12-23', 'last': {'A': 100.0}}}
    rm.apply_splits(c, st, {'id': 'x'}, F, t, log, '/nonexistent'); assert abs(st['units']['A'] - 5) < 1e-9 and abs(st['pending']['last']['A'] - 80) < 1e-9

def test_postponed_split_is_dropped():
    c = setup(); S = pd.DataFrame([['A', pd.Timestamp('2026-12-30'), 0.5, 'x'], ['B', pd.Timestamp('2026-12-01'), 0.5, 'x']], columns=core.SPLIT_COLS)
    M = core.merge_bc(S, pd.DataFrame([['A', pd.Timestamp('2027-01-04'), 0.5, 'x']], columns=core.SPLIT_COLS), '2026-12-28')
    assert sorted(map(str, M['ex_date'].dt.date)) == ['2026-12-01', '2027-01-04']

def test_swing_position():
    core.EVENTS.clear(); core.EVENTS['A'] = [(pd.Timestamp('2026-12-23'), 0.2)]
    ps = {'date': '2026-12-01', 'qty': 7, 'entry': 100.0, 'stop': 90.0, 'r': 10.0, 'peak': 120.0}
    for _ in range(2): core.adjust_position(ps, 'A', '2026-12-29')
    assert ps['qty'] == 35 and ps['entry'] == 20 and ps['stop'] == 18 and ps['r'] == 2

if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'): f(); print('ok', k)
