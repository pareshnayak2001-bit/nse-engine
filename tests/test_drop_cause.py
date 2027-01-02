"""Skip reason for a promoter-holding drop: says whether promoters sold or new shares were issued; never changes which shares are skipped."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pandas as pd, alerts

def run(a, b, prev=58.1, now=53.7):
    C = {'a': a, 'b': b}; alerts.share_counts = lambda u: C[u]
    class N: ok = True
    alerts.NSE = N; alerts.sast = lambda *k, **q: pd.DataFrame()
    alerts.promoter_holding = lambda n, s: {'X': {'qtr': 'Nov 2026', 'now': now, 'prev': prev, 'files': ('a', 'b')}}
    return alerts.promoter_flags(['X'])

B = 'promoter holding 58.1% → 53.7% (Nov 2026)'
assert run((203924675, 351000000), (203924675, 379925619)) == {'X': B + ': new shares issued (+8.2%), promoters sold none'}      # AEGISLOG
assert run((100, 200), (95, 200)) == {'X': B + ": promoters' own shares down 5.0%"}
assert run((100, 200), (95, 210)) == {'X': B + ": promoters' own shares down 5.0%, new shares also issued (+5.0%)"}
assert run((100, 200), (190, 400)) == {'X': B}        # split in between: no guess
assert run((100, 200), (110, 230)) == {'X': B}        # promoters took part: no guess
assert run(None, None) == {'X': B}                    # filing unreadable: still skipped, old wording
assert run((100, 200), (100, 201), 50, 49.5) == {}    # small drop: not skipped
print('ok')
