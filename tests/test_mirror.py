"""Copying the portfolio tabs to the extra sheets: few Google calls, waits at the limit (1 Jan 2027).  Run: python tests/test_mirror.py"""
import os, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gspread, outputs
calls, limit = [], {'left': 1}
class E429(gspread.exceptions.APIError):
    def __init__(self): pass
    def __str__(self): return 'APIError: [429]: Quota exceeded'
class WS:
    def __init__(s, title): s.title, s.row_count, s.col_count = title, 10, 3
    def resize(s, rows, cols): calls.append('resize'); s.row_count, s.col_count = rows, cols
class SH:
    def __init__(s, cells): s.cells, s.title = cells, 'x'; s.ws = [WS(t) for t in cells]
    def worksheets(s): calls.append('read'); return s.ws
    def add_worksheet(s, t, rows, cols): calls.append('add'); s.cells[t] = []; s.ws.append(WS(t))
    def values_batch_get(s, r, params):
        calls.append('read'); assert params == {'valueRenderOption': 'FORMULA'}; return {'valueRanges': [{'values': s.cells[x[1:-1]]} if s.cells[x[1:-1]] else {} for x in r]}
    def values_batch_clear(s, params=None, body=None): calls.append('write'); [s.cells.update({r[1:-1]: []}) for r in body['ranges']]
    def values_batch_update(s, body):
        calls.append('write')
        if limit['left']: limit['left'] -= 1; raise E429()
        for d in body['data']: assert d['range'].endswith("'!A1"); s.cells[d['range'][1:-4]] = d['values']

def test_mirror():
    tabs = [f'🚀 BOOK {i}' for i in range(30)]; val = [['a', '=HYPERLINK("x","y")', 3, 4]] * 40
    S = {'main': SH({**{t: val for t in tabs}, 'EMPTY': []}), 'one': SH({tabs[0]: [['old']], 'EMPTY': [['keep']], 'HIS OWN': [['mine']]}), 'two': SH({})}
    gspread.service_account = lambda filename: types.SimpleNamespace(open_by_key=lambda k: S[k]); time.sleep = lambda n: calls.append('wait')
    os.environ.update(GOOGLE_SA_JSON='x', SHEET_ID='main')
    r = outputs.mirror_tabs({'outputs': {'sheet': 'auto', 'extra_sheet_ids': ['one', 'missing', 'two']}}, tabs + ['EMPTY', 'NOT MADE YET'])
    assert r['one'] == r['two'] == '30/30 tabs' and 'cannot open' in r['missing'], r
    assert all(S[k].cells[t] == val for k in ('one', 'two') for t in tabs)
    assert S['one'].cells['HIS OWN'] == [['mine']] and S['one'].cells['EMPTY'] == [['keep']]
    assert calls.count('read') <= 4 and calls.count('wait') == 1, calls

if __name__ == '__main__': test_mirror(); print('ok test_mirror')
