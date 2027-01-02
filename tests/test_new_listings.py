"""NEW LISTINGS 10 / 30: weekly list, 10% cap, no buy-back on the evening of an exit (1 Jan 2027).  Run: python tests/test_new_listings.py"""
import os, sys, json, types, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd, numpy as np, core, yaml, outputs, run_monthly as M
D = pd.Timestamp

def test_week_end():
    assert M.week_end(D('2027-01-01'), D('2026-12-31'))            # Friday
    assert not M.week_end(D('2026-12-31'), D('2026-12-30'))
    assert M.week_end(D('2026-12-28'), D('2026-12-24'))            # Friday 25 Dec was a holiday: Monday makes the list
    assert not M.week_end(D('2027-01-04'), D('2027-01-01'))        # normal Monday

def test_config():
    P = {p['id']: p for p in yaml.safe_load(open(os.path.join(os.path.dirname(core.__file__), 'config.yaml')))['portfolios']}
    assert [i for i, p in P.items() if p.get('rebalance')] == ['new10', 'new30']       # real-money books stay monthly
    assert P['new30']['top_n'] == 30 and not P['new30'].get('final')

def test_sheet_cells():
    r = outputs.blank_nan([[1, 'NSE', float('nan'), np.float64('inf'), None, 2.5]]); assert r == [[1, 'NSE', '', '', None, 2.5]]; json.dumps(r, allow_nan=False)

def test_book():
    """4 young stocks pass: bought at 10% each, one whose weekly trend turns down is sold and not listed again, a fresh one joins on Friday."""
    c = core.cfg(); T = tempfile.mkdtemp(); os.makedirs(T + '/state'); core.HERE = T; core.paper_path = lambda f: os.path.join(T, 'state', f); sent = []
    outputs.telegram = lambda c, x: sent.append(x); outputs.sheet = lambda *a, **k: None
    import tracking; tracking.log_picks = lambda *a: None
    core.fscores = lambda c, s, t: pd.Series(np.nan, index=s); core.pe_eps_info = core.fii_dii_info = lambda c, s: {}; core.load_splits = lambda c: pd.DataFrame(columns=['symbol', 'ex_date', 'factor'])
    core.exposure = lambda *a: 1.0; M.apply_splits = lambda *a: None
    d = pd.bdate_range('2026-12-21', '2027-01-15'); cols = list('ABCDE'); C = pd.DataFrame(100.0, index=d, columns=cols)
    f1 = pd.DataFrame(1.0, index=d, columns=cols); I = pd.DataFrame({'NIFTY500': 1.0, 'MOM30': 1.0}, index=d)
    down = set(); core.weekly_supertrend = lambda c: {s: {'up': s not in down, 'level': 80., 'week_end': now.date()} for s in cols}
    lists = {}; core.new_listing_scores = lambda F, t, c, P: pd.Series({s: 9. - i for i, s in enumerate(lists['x'])})
    P = dict([p for p in c['portfolios'] if p['id'] == 'new30'][0]); P.pop('promoter_filter'); P['telegram'] = True; st = lambda: json.load(open(T + '/state/holdings_new30.json'))
    def run(day):
        global now; globals()['now'] = D(day); t = D(day); F = {k: f1.loc[:t] for k in ('r6m', 'r12m', 'vol', 'adv')}; F.update(C=C.loc[:t], br200=f1.loc[:t, 'A'] * 60, nifty=f1.loc[:t, 'A'], nifty_dma200=f1.loc[:t, 'A'])
        M.run_portfolio(c, types.SimpleNamespace(force=False), F, I.loc[:t], t, P); M.send_queue(c)
    lists['x'] = list('ABCD'); run('2027-01-01'); s = st()
    assert sorted(s['units']) == list('ABCD') and all(abs(u * 100 / 1e6 - .1) < .001 for u in s['units'].values()) and abs(s['cash'] - 6e5) < 500, s
    n = len(sent); run('2027-01-01'); assert len(sent) == n, 'no repeat message on the same evening'
    run('2027-01-04'); run('2027-01-06'); assert st()['pending'] is None, 'nothing midweek'
    down.add('B'); lists['x'] = list('EBACD'); run('2027-01-08'); s = st()
    assert 'B' not in s['units'] and sorted(s['pending']['target']) == list('ACDE'), s; assert 'BUY: E' in sent[-1], sent
    run('2027-01-11'); assert sorted(st()['units']) == list('ACDE')

if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'): f(); print('ok', k)
