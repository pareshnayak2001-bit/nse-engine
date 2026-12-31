"""python tests/test_escape_plan.py : 🚪 escape plan warnings. Same reading as the engine's own rule, one message per change, no repeats."""
import os, sys, tempfile, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np, pandas as pd, core, outputs, escape_plan as e
D = os.path.join(os.path.dirname(__file__), '..', 'backtest')
n = pd.read_csv(f'{D}/crash_data/nifty50.csv', parse_dates=['date']).set_index('date').iloc[:, 0].dropna()
b = pd.read_csv(f'{D}/results/regime_breadth_daily.csv', parse_dates=['date']).set_index('date')['br200'].dropna()
n = n[~n.index.duplicated()].sort_index(); days = b.index.intersection(n.index)
sent = []; tmp = os.path.join(tempfile.mkdtemp(), 's.json'); e.path = lambda: tmp; outputs.telegram = lambda c, t, **k: sent.append(t) or True
P = {'regime': 'breadth200_twostep', 'crash_rule': {'fall': .07, 'days': 5, 'out_days': 20}}; F = {'nifty': n, 'br200': b}; log = []
for d in days:
    k = len(sent); S = e.run(None, n.loc[:d], b[d]); assert 1 - S['gold'] == core.exposure(F, d, {'rule': {'regime': 'none'}}, P), d
    if len(sent) > k: log.append((d, sent[-1].split('.')[0].split('\n')[0].split(':')[0]))
    if len(sent) > k and len(log) % 9 == 0: e.run(None, n.loc[:d], b[d]); assert len(sent) == k + 1, 'a second run on the same day sends nothing'
L = pd.DataFrame(log, columns=['d', 'm']); yrs = (days[-1] - days[0]).days / 365.25
print(f'{len(days)} days, same as core.exposure on each; {len(L)} messages, {len(L) / yrs:.1f} a year'); print(L.groupby('m').size().to_string()); print(L[L.d.dt.year.isin([2020])].to_string())
# a failed send is tried again
def bad(*a, **k): raise OSError('down')
i = days.get_loc(next(d for d, m in log if m.endswith('PLAN ON'))); os.remove(tmp); e.run(None, n.loc[:days[i - 1]], 60); outputs.telegram = bad
try: e.run(None, n.loc[:days[i]], 20); raise SystemExit('should have failed')
except OSError: pass
outputs.telegram = lambda c, t, **k: sent.append(t) or True; k = len(sent); e.run(None, n.loc[:days[i]], 20); assert len(sent) == k + 1
# while the market is open
S = e.run(None, n.iloc[:4000], 60); p = n.index[3999].date()
if not S['crash']: assert e.intraday(S['trip'] - 1, p) and not e.intraday(S['trip'] + 1, p) and not e.intraday(S['trip'] - 1, p - dt.timedelta(9))
print('all passed')
