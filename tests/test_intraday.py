"""The daytime crash check covers MID 10 and GROWTH 10 and names the book (1 Jan 2027).  Run: python tests/test_intraday.py"""
import os, sys, json, tempfile, types, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd, core, outputs, alerts, intraday

def test_growth():
    T = tempfile.mkdtemp(); os.makedirs(T + '/state'); core.paper_path = lambda f: os.path.join(T, 'state', f); sent = []
    for b, u in (('mid10', {'AAA': 1, 'BBB': 1}), ('growth10', {'BBB': 1, 'CCC': 1}), ('vote10', {'DDD': 1})): json.dump({'units': u}, open(T + f'/state/holdings_{b}.json', 'w'))
    intraday.escape_check = lambda c: None; outputs.telegram = lambda c, x, **k: sent.append(x); asked = []
    d = pd.to_datetime([dt.date.today() - dt.timedelta(days=i) for i in range(5, -1, -1)]); px = {'AAA.NS': 99., 'BBB.NS': 85., 'CCC.NS': 80., 'DDD.NS': 50.}
    def download(t, **k): asked.extend(t); return pd.concat({x: pd.DataFrame({'Close': [100.] * 5 + [px[x]]}, index=d) for x in t}, axis=1)
    sys.modules['yfinance'] = types.SimpleNamespace(download=download); core.load_splits = lambda *a: pd.DataFrame(columns=['symbol', 'ex_date', 'factor'])
    alerts.NSE = lambda: types.SimpleNamespace(get=lambda *a, **k: [{'symbol': 'CCC', 'desc': 'fraud found', 'attchmntFile': 'u'}, {'symbol': 'DDD', 'desc': 'fraud', 'attchmntFile': 'v'}])
    intraday.main(); print(sent); assert asked == ['AAA.NS', 'BBB.NS', 'CCC.NS'] and len(sent) == 1
    assert 'BBB [MID 10 + GROWTH 10] is down' in sent[0] and 'CCC [GROWTH 10] is down' in sent[0] and 'CCC [GROWTH 10]: red-flag' in sent[0] and 'AAA' not in sent[0] and 'DDD' not in sent[0]
    assert sent[0].count('also sells at the close') == 2
    intraday.main(); assert len(sent) == 1, 'each alert once'

if __name__ == '__main__': test_growth(); print('ok')
