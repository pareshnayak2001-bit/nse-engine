"""fetch=False reads only saved Screener pages, never the network (1 Jan 2027).  Run: python tests/test_info_fetch.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core, yaml

def test_no_download():
    calls = []
    core.http_get = lambda *a, **k: calls.append(a) or None
    core._BSE_IDS = {}
    d = tempfile.mkdtemp(); os.makedirs(d + '/screener'); c = {'data': {'path': d, 'screener_gap_seconds': 0}}
    assert core.pe_eps_info(c, 'X', False) == {} and core.fii_dii_info(c, 'X', False) == {} and not calls
    p = d + '/screener/X.chart.json'; json.dump({'datasets': [{'metric': 'Price to Earning', 'values': [['2026-12-31', '20']]}]}, open(p, 'w'))
    os.utime(p, (0, 0))                                      # old file: still used, not refreshed
    assert core.pe_eps_info(c, 'X', False) == {'pe': 20.0} and not calls
    core.pe_eps_info(c, 'Y'); assert calls                   # default still downloads

def test_config():
    P = {p['id']: p for p in yaml.safe_load(open(os.path.join(os.path.dirname(core.__file__), 'config.yaml')))['portfolios'] if 'id' in p}
    assert all(P[i]['info_fetch'] is False for i in ('vote10', 'vote20', 'vote30', 'mid400'))
    assert [i for i, p in P.items() if 'info_fetch' in p] == ['vote10', 'vote20', 'vote30', 'mid400']

if __name__ == '__main__': test_no_download(); test_config(); print('ok')
