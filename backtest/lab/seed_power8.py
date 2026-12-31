"""31 Dec 2026 (PARESH: "Do it now. why wait for tomorrow"): start ONLY the POWER 8 paper book from the 30 Dec 2026 close, with the engine's own
run_portfolio, from the lab panel + that day's NSE files. Writes to a temp folder first; `--write` copies the POWER 8 files into the repo.
python seed_power8.py <folder with sec_bhavdata_full_30122026.csv + ind_close_all_30122026.csv> [--write]"""
from paths import LAB, ENG
import sys, os, json, types, shutil, tempfile; import numpy as np, pandas as pd, core, outputs, run_monthly as M
D, T, t = sys.argv[1], tempfile.mkdtemp(), pd.Timestamp('2026-12-30'); HERE = core.HERE
P = [p for p in core.cfg()['portfolios'] if p['id'] == 'power8'][0]; c = core.cfg()
os.makedirs(T + '/state'); shutil.copy(HERE + '/state/holdings_power8.json', T + '/state/'); core.HERE = T; core.paper_path = lambda f: os.path.join(T, 'state', f)
outputs.telegram = lambda *a, **k: None; outputs.sheet = lambda *a, **k: None      # no messages, no sheet
core.fscores = lambda c, s, t: pd.Series(np.nan, index=s); core.pe_eps_info = lambda c, s: {}; core.fii_dii_info = lambda c, s: {}
Z = np.load(LAB + '/panel.npz', allow_pickle=True); K = np.load(LAB + '/ctx.npz'); d = pd.DatetimeIndex(Z['dates'])[-410:]
f = lambda k: pd.DataFrame(Z[k][-410:], index=d, columns=Z['syms'])
C, H, L, TV = f('C'), f('H'), f('L'), f('TV'); live = C.columns[C.notna().any()]
b = pd.read_csv(D + '/sec_bhavdata_full_30122026.csv', skipinitialspace=True); b = b[b['SERIES'].isin(['EQ', 'BE', 'BZ', 'SM', 'ST'])].drop_duplicates('SYMBOL').set_index('SYMBOL')
b = b.apply(pd.to_numeric, errors='coerce'); ratio = b['PREV_CLOSE'] / C.iloc[-1].reindex(b.index); print('previous close differs (split/new):', ratio[(ratio - 1).abs() > .005].round(3).to_dict())
add = lambda X, s: pd.concat([X[live], s.reindex(live).to_frame(t).T])
C, H, L, TV = add(C, b['CLOSE_PRICE']), add(H, b['HIGH_PRICE']), add(L, b['LOW_PRICE']), add(TV, b['TURNOVER_LACS'] * 1e5)
ix = core.parse_index_file(open(D + '/ind_close_all_30122026.csv', 'rb').read(), t); I = pd.DataFrame({'NIFTY50': K['N'][-410:]}, index=d); I = pd.concat([I, pd.DataFrame({k: [v] for k, v in ix.items()}, index=[t])])
F = core.features(C, TV, I); core.weekly_supertrend = lambda c: core.weekly_supertrend_frames(C, H, L)
r = core.momentum_scores(F, t, c, P); print('breadth', round(F['br200'].loc[t], 1), 'exposure', core.exposure(F, t, c, P), 'ranked', list(r.index[:24]))
lt = json.load(open(HERE + '/state/lab_today.json')); X = pd.DataFrame([x[1:] for x in lt['rows']], index=[x[0] for x in lt['rows']], columns=lt['keys'])
Y = pd.DataFrame({'adv': F['adv'].loc[t], 'vw': 100 * (F['vwap'].loc[t] - 1), 'r12': 100 * F['r12m'].loc[t], 'vol': 100 * F['vol'].loc[t]}).reindex(X.index)
print('vs the engine file (max gap)', {k: round((Y[k] - X[k]).abs().max(), 2) for k in ('vw', 'r12', 'vol')}, 'worst', (Y.vw - X.vw).abs().nlargest(5).round(2).to_dict()); print('engine rows, picks:\n', X.loc[[s for s in r.index[:12] if s in X.index], ['rank', 'r6', 'r12', 'vol', 'vw', 'mom']], '\nours\n', Y.loc[[s for s in r.index[:12] if s in X.index]].round(1))
# the same rank computed from the engine's own rounded readings
E = X[(X['rank'] >= 101)].copy(); m = (core.z(E.r6 / E.vol) + core.z(E.r12 / E.vol)) / 2; ok = (E.d200 > 0) & (E.gc > 0) & (E.hi <= 100 * (1 - c['rule']['near_high'])) & (E.vol <= E.vol.quantile(c['rule']['max_vol_quantile']))
print('from engine readings', list((m.rank(pct=True) + E.vw.rank(pct=True)).where(ok).dropna().sort_values(ascending=False).index[:24]))
P['seed_signal'], P['seed_fill_same_day'] = '2026-12-30', True
M.run_portfolio(c, types.SimpleNamespace(force=False), F, I, t, P)
st = json.load(open(T + '/state/holdings_power8.json')); print(json.dumps(st)[:2500]); [print(open(T + '/' + core.paper_file(P, x)).read()) for x in ('paper_log.csv', 'paper_nav.csv')]
stw = core.weekly_supertrend(c); print('weekly trend', {s: (stw[s]['up'], round(stw[s]['level'], 2), str(stw[s]['week_end'])) for s in st['units']})
if '--write' in sys.argv:
    assert len(st['units']) == 8 and st['start'] == '2026-12-30' and not st['pending']
    shutil.copy(T + '/state/holdings_power8.json', HERE + '/state/'); [shutil.copy(T + '/' + core.paper_file(P, x), HERE) for x in ('paper_log.csv', 'paper_nav.csv', 'latest_signal.txt')]
    # the app's file: change only the POWER 8 entry, plus a key row for any holding outside the 500-stock list
    fn = HERE + '/state/live_app.json'; A = json.load(open(fn)); keys = json.load(open(HERE + '/state/nse_symbols.json')); lg = pd.read_csv(T + '/' + core.paper_file(P, 'paper_log.csv')).set_index('symbol')
    p8 = [p for p in A['ports'] if p['id'] == 'power8'][0]; nav = pd.read_csv(T + '/' + core.paper_file(P, 'paper_nav.csv')).astype({'date': str})
    p8.update(cash=st['cash'], start=st['start'], bench0=st['bench0'], exposure=st['exposure'], nav=nav[['date', 'paper_value_rs', 'paper_return_%', 'nifty500_return_%']].values.tolist(),
              rows=[{'sym': s, 'key': keys[s][0], 'units': u, 'entry': float(lg.at[s, 'exec_price']), 'since': '2026-12-30', 'exit': st['exit_level'][s], 'peak': st['peak'][s]} for s, u in sorted(st['units'].items())])
    have = {r[0] for r in A['ref']}; A['ref'] += [[r['sym'], r['key'], None, None, None, None, None, 0] for r in p8['rows'] if r['sym'] not in have]
    json.dump(A, open(fn, 'w'), separators=(',', ':'), default=str)
