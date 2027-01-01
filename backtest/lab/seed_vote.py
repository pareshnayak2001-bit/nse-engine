"""1 Jan 2027 (PARESH: "run it now itself"): start ONLY one VOTE paper book from the 31 Dec 2026 close, with the engine's own run_portfolio, from the lab
panel (same way as seed_power8.py). Works in a temp folder; `--write` copies its files into the repo.
python seed_vote.py <ind_close_all_31122026.csv> <vote10|vote20|vote30> [--write]"""
from paths import LAB, ENG
import sys, os, json, types, shutil, tempfile; import numpy as np, pandas as pd, core, outputs, run_monthly as M
ID, N = sys.argv[2], int(sys.argv[2][4:]); T, t = tempfile.mkdtemp(), pd.Timestamp('2026-12-31'); HERE = core.HERE; c = core.cfg(); P = [p for p in c['portfolios'] if p['id'] == ID][0]
os.makedirs(T + '/state'); core.HERE = T; core.paper_path = lambda f: os.path.join(T, 'state', f)
outputs.telegram = lambda *a, **k: None; outputs.sheet = lambda *a, **k: None      # no messages, no sheet
core.fscores = lambda c, s, t: pd.Series(np.nan, index=s); core.pe_eps_info = lambda c, s: {}; core.fii_dii_info = lambda c, s: {}
import tracking; tracking.log_picks = lambda *a: None
Z = np.load(LAB + '/panel.npz', allow_pickle=True); K = np.load(LAB + '/ctx.npz'); d = pd.DatetimeIndex(Z['dates'])[-410:]; assert d[-1] == t
f = lambda k: pd.DataFrame(Z[k][-410:], index=d, columns=Z['syms'])
C, H, L, TV = f('C'), f('H'), f('L'), f('TV'); live = C.columns[C.notna().any()]; C, H, L, TV = (x[live] for x in (C, H, L, TV))
I = pd.DataFrame({'NIFTY50': K['N'][-410:]}, index=d)
for k, v in core.parse_index_file(open(sys.argv[1], 'rb').read(), t).items(): I.loc[t, k] = v
R = pd.read_csv(HERE + '/state/live_ref.csv').set_index('symbol'); q = (C.iloc[-1].reindex(R.index) / R['close'] - 1).abs(); print('engine file', R['date'].iloc[0], 'closes that differ', q[q > .002].round(3).to_dict())
F = core.features(C, TV, I); core.weekly_supertrend = lambda c: core.weekly_supertrend_frames(C, H, L)
r = core.momentum_scores(F, t, c, P); print('breadth', round(F['br200'].loc[t], 1), 'exposure', core.exposure(F, t, c, P), 'list size', len(r)); print(r.head(20).round(3).to_dict())
M.run_portfolio(c, types.SimpleNamespace(force=False), F, I, t, P)
st = json.load(open(T + f'/state/holdings_{ID}.json')); print(json.dumps(st)); [print(open(T + '/' + core.paper_file(P, x)).read()) for x in ('paper_log.csv', 'paper_nav.csv')]
p8 = set(json.load(open(HERE + '/state/holdings_power8.json'))['units']); m10 = set(json.load(open(HERE + '/state/holdings_mid10.json'))['units']) | set(json.load(open(HERE + '/state/holdings_mid10b.json'))['units']); g = set(json.load(open(HERE + '/state/holdings_growth10.json'))['units'])
u = set(st['units']); print('also in POWER 8', sorted(u & p8), '| MID 10', sorted(u & m10), '| GROWTH 10', sorted(u & g))
if '--write' in sys.argv:
    assert len(u) == N and st['start'] == '2026-12-31' and not st['pending']
    shutil.copy(T + f'/state/holdings_{ID}.json', HERE + '/state/'); [shutil.copy(T + '/' + core.paper_file(P, x), HERE) for x in ('paper_log.csv', 'paper_nav.csv', 'latest_signal.txt')]
    fn = HERE + '/state/live_app.json'; A = json.load(open(fn)); keys = json.load(open(HERE + '/state/nse_symbols.json')); lg = pd.read_csv(T + '/' + core.paper_file(P, 'paper_log.csv')).set_index('symbol')
    nav = pd.read_csv(T + '/' + core.paper_file(P, 'paper_nav.csv')).astype({'date': str}); i = [p['id'] for p in A['ports']].index({10: 'power8', 20: 'vote10', 30: 'vote20'}[N]); b = dict(A['ports'][i])
    b.update(id=ID, title=P['name'].split(' - ')[0], rule=f'Same as VOTE 10 with {N} stocks (keep while top {2 * N}) · paper only' if N > 10 else 'Mid + small caps, top 10 by the average rank of three methods: momentum, holders in profit and the ranking model · keep while top 20 · exits: weekly SuperTrend, breadth + crash rule with gold · paper only',
             cash=st['cash'], start=st['start'], bench0=st['bench0'], exposure=st['exposure'], gold_units=float(st.get('gold_units') or 0), pending=False, targets=[], signal_date=None, pend_exposure=None, stopped=[], fills=[], sigs=[], nav=nav[['date', 'paper_value_rs', 'paper_return_%', 'nifty500_return_%']].values.tolist(),
             rows=[{'sym': s, 'key': keys[s][0], 'units': n, 'entry': float(lg.at[s, 'exec_price']), 'since': '2026-12-31', 'exit': st['exit_level'].get(s), 'peak': st['peak'][s]} for s, n in sorted(st['units'].items())])
    A['ports'] = [p for p in A['ports'] if p['id'] != ID]; A['ports'].insert(i + 1, b); have = {r[0] for r in A['ref']}; A['ref'] += [[r['sym'], r['key'], None, None, None, None, None, 0] for r in b['rows'] if r['sym'] not in have]
    json.dump(A, open(fn, 'w'), separators=(',', ':'), default=str)
