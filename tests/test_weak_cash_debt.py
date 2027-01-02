"""MID 10 skip: weak cash AND debt above equity (1 Jan 2027).  Run: python tests/test_weak_cash_debt.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core, yaml

Y = ['Mar 2023', 'Mar 2024', 'Mar 2025', 'Mar 2026']
def page(cfo, bor, eq=100, sector='Textiles'):
    t = lambda sid, rows: f'<section id="{sid}"><table><tr><th></th>' + ''.join(f'<th>{y}</th>' for y in Y) + '</tr>' + ''.join(
        f'<tr><td>{n}</td>' + ''.join(f'<td>{x}</td>' for x in v) + '</tr>' for n, v in rows) + '</table></section>'
    return (f'<a title="Broad Sector">{sector}</a>' + t('profit-loss', [('Sales +', [500] * 4), ('Net Profit +', [20] * 4)]) + t('balance-sheet', [('Equity Capital', [10] * 4), ('Reserves', [eq - 10] * 4), ('Borrowings +', bor)])
            + t('cash-flow', [('Cash from Operating Activity +', cfo)]) + t('ratios', [('ROCE %', [15] * 4)]))

def check(asof='2027-01-01', **k):
    core._screener_page = lambda c, s: page(**k); return core.weak_cash_debt({}, 'X', asof)

def test_rule():
    hi, lo = [300] * 4, [50] * 4
    assert 'last year' in check(cfo=[9, 9, 9, -5], bor=hi) and '3.0 times' in check(cfo=[9, 9, 9, -5], bor=hi)
    assert 'over 3 years' in check(cfo=[9, -50, 10, 5], bor=hi)
    assert check(cfo=[9, 9, 9, -5], bor=lo) == ''            # weak cash alone is fine
    assert check(cfo=[9, 9, 9, 9], bor=hi) == ''             # debt alone is fine
    assert check(cfo=[9, 9, 9, -5], bor=hi, sector='Financial Services') == ''
    core._screener_page = lambda c, s: page(cfo=[9, 9, 9, -5], bor=hi) + '<a href="/market/IN05/IN0501/">Capital Markets</a>'; assert core.weak_cash_debt({}, 'X', '2027-01-01') == ''   # broker
    assert 'net worth' in check(cfo=[9, 9, 9, -5], bor=hi, eq=-20)
    assert check(cfo=[9, 9, 9, -5], bor=hi, asof='2026-05-15') == ''   # Mar 2026 accounts not public yet
    core._screener_page = lambda c, s: ''; assert core.weak_cash_debt({}, 'X', '2027-01-01') is None

def test_company_accounts_win():
    hi = [300] * 4; core._screener_page = lambda c, s: page(cfo=[9, 9, 9, 36], bor=hi)     # Screener says +36, DIACABS's own accounts say -80.43
    assert 'used ₹80 Cr last year' in core.weak_cash_debt({}, 'DIACABS', '2027-01-01') and core.cfo_negative({}, 'DIACABS', '2027-01-01')
    assert core.weak_cash_debt({}, 'X', '2027-01-01') == '' and not core.cfo_negative({}, 'X', '2027-01-01')   # other shares untouched
    assert not core.cfo_negative({}, 'DIACABS', '2026-05-15')                              # Mar 2026 accounts not public yet

def test_config():
    P = {p['id']: p for p in yaml.safe_load(open(os.path.join(os.path.dirname(core.__file__), 'config.yaml')))['portfolios']}
    assert [i for i, p in P.items() if p.get('weak_cash_debt_filter')] == ['mid10', 'mid10b']

if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'): f(); print('ok', k)
