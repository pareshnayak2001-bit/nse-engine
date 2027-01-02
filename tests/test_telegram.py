"""Telegram only gets the real-money books, once (1 Jan 2027, PARESH: too many VOTE 10 / VOTE 30 messages).  Run: python tests/test_telegram.py"""
import os, sys, json, types, tempfile, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd, numpy as np, core, outputs, run_monthly as M, alerts
D = pd.Timestamp; SENT = []
outputs.telegram = lambda c, x, bot='portfolio', **k: SENT.append(x) or True

def test_who_writes():
    c = core.cfg(); ok = [p['id'] for p in c['portfolios'] if outputs.book_alert(c, p, 'x')]
    assert ok == ['mid10', 'mid10b', 'growth10'], ok
    assert not outputs.book_alert(c, {'id': 'nitin9'}, 'x') and outputs.book_alert(c, {'id': 'vote10', 'telegram': True}, 'x')
    c['outputs']['paper_telegram'] = True; assert all(outputs.book_alert(c, p, 'x') for p in c['portfolios'])

def test_month_start():
    """Same month-start evening run twice: MID 10 sends one order list, VOTE 10 none; with nothing to trade nobody writes."""
    T = tempfile.mkdtemp(); os.makedirs(T + '/state'); core.HERE = T; core.paper_path = lambda f: os.path.join(T, 'state', f)
    c = C0
    outputs.sheet = lambda *a, **k: None
    import tracking; tracking.log_picks = lambda *a: None
    core.fscores = lambda c, s, t: pd.Series(np.nan, index=s); core.pe_eps_info = core.fii_dii_info = lambda c, s, f=True: {}
    core.load_splits = lambda *a: pd.DataFrame(columns=['symbol', 'ex_date', 'factor']); core.exposure = lambda *a: 1.0; core.crash_on = lambda *a: False; M.apply_splits = lambda *a: None
    core.gold_price = lambda *a: 100.0; core.weekly_supertrend = lambda c: {}
    d = pd.bdate_range('2026-11-25', '2027-01-08'); cols = [f'S{i}' for i in range(12)]; C = pd.DataFrame(100.0, index=d, columns=cols); C.loc['2027-01-01':, 'S1'] = 150.0
    f1 = pd.DataFrame(1.0, index=d, columns=cols); I = pd.DataFrame({'NIFTY500': 1.0, 'MOM30': 1.0}, index=d); lst = {}
    core.momentum_scores = lambda F, t, c, P: pd.Series({s: 99. - i for i, s in enumerate(lst['x'])})
    core.pick = lambda ranked, held, c, fs, P, block=(), tax_keep=(): (list(ranked.index[:10]), ranked)
    for pid, n in (('mid10', 1), ('vote10', 0)):
        P = dict([p for p in c['portfolios'] if p['id'] == pid][0], rank=None); P.pop('promoter_filter', None); P.pop('weak_cash_debt_filter', None); P.pop('seed_signal', None)
        json.dump({'cash': 0., 'units': {s: 1000. for s in cols[:10]}, 'pending': None, 'start': '2026-12-01', 'bench0': {'NIFTY500': 1., 'MOM30': 1.}, 'exposure': 1.0,
                   'bought': {s: '2026-12-01' for s in cols[:10]}}, open(T + f'/state/holdings_{pid}.json', 'w'))
        def run(day):
            t = D(day); F = {k: f1.loc[:t] for k in ('r6m', 'r12m', 'vol', 'adv')}; F.update(C=C.loc[:t], br200=f1.loc[:t, 'S0'] * 60, nifty=f1.loc[:t, 'S0'], nifty_dma200=f1.loc[:t, 'S0'])
            M.run_portfolio(c, types.SimpleNamespace(force=False), F, I.loc[:t], t, P); M.send_queue(c); return json.load(open(T + f'/state/holdings_{pid}.json'))
        SENT.clear(); lst['x'] = cols[1:]; run('2027-01-01'); run('2027-01-01'); st = run('2027-01-01')
        assert len(SENT) == n, SENT; assert sorted(st['pending']['target']) == sorted(cols[1:11])
        if n: print(SENT[0]); assert 'SELL (1): S0' in SENT[0] and 'BUY (1): S10' in SENT[0] and 'S1 (trim' in SENT[0] and st['list_note']['trades'] == 'only half A: SELL S0; BUY S10; RESIZE S1' and 'MID 10 half A' in SENT[0] and 'other half keeps' in SENT[0]
        # nothing to trade
        SENT.clear(); C2 = C.copy(); C.loc[:, :] = 100.0; json.dump(dict(st, pending=None, units={s: 1000. for s in cols[1:11]}, cash=0.), open(T + f'/state/holdings_{pid}.json', 'w'))
        st = run('2027-01-01'); assert not SENT, SENT; assert not n or st['list_note'] == {'date': '2027-01-01', 'trades': ''}; C.loc[:, :] = C2

def test_evening():
    t = dt.date(2026, 12, 30); A = pd.DataFrame({'SBC': [80, 65.], 'BOSCHLTD': [100, 101.]}, index=pd.to_datetime(['2026-12-29', '2026-12-30']))
    st = {'units': {'SBC': 10, 'BOSCHLTD': 5}, 'cash': 50., 'logs': [], 'list_note': None}
    new = [('SBC', 'emergency', '🚨 SBC CRASHED'), ('SBC', 'deal', '💰 deal'), ('SBC', 'insider', 'ℹ x'), ('SBC', 'results-date', '📅 far'), ('BOSCHLTD', 'results-eve', '📅 tomorrow')]
    m = alerts.evening_message([('MID 10', {}, st, ['SBC', 'BOSCHLTD'])], A, t, {'SBC': (-.02, 66), 'BOSCHLTD': (.2, 80)}, new); print(m)
    assert '🚨 SBC' in m and '📅 tomorrow' in m and '💰' not in m and 'far' not in m and '2% BELOW exit' in m and 'No action' not in m

def test_one_message():
    """Exits and lists of the three real-money books go out as one message; a failed send is tried again."""
    c = C0; PP = {p['id']: p for p in c['portfolios']}; SENT.clear()
    for i in ('mid10', 'mid10b', 'growth10', 'vote30'): M.say(c, PP[i], f'msg {i}')
    ok, n = outputs.telegram, []; outputs.telegram = lambda c, x: n.append(1) or (1 / 0 if len(n) == 1 else ok(c, x)); M.time = types.SimpleNamespace(sleep=lambda s: None)
    M.send_queue(c); M.send_queue(c); outputs.telegram = ok; assert SENT == ['msg mid10\n\nmsg mid10b\n\nmsg growth10'], SENT

C0 = core.cfg()
if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'): f(); print('ok', k)
