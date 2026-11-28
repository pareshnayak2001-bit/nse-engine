import numpy as np, pandas as pd, core, io
c = core.cfg(); A, TV = core.build_panel(c); I = core.load_index(c); F = core.features(A, TV, I)
Cf = F['C']; ok = (F['n'] >= 200) & (Cf >= 20)
rk = F['adv'].where(ok).rank(axis=1, ascending=False)
days = [d for d in Cf.index if d >= pd.Timestamp('2026-11-17')]
target = {'10': 39.8, '20': 39.18, '50': 34.34}
ma = {n: Cf > Cf.rolling(n, min_periods=int(n * .9)).mean() for n in [10, 20, 50, 200]}
def rep(name, U):
    cnt = U.sum(axis=1)
    out = {n: (100 * (ma[n] & U).sum(axis=1) / cnt).loc[days].round(1) for n in ma}
    print(f'\n## {name}  n={int(cnt.iloc[-1])}')
    print(pd.DataFrame(out).to_string())
for lo, hi in [(1, 500), (101, 475), (126, 500), (101, 500), (151, 525), (251, 625), (1, 375), (1, 1000), (1, 2000)]:
    rep(f'turnover rank {lo}-{hi}', (rk >= lo) & (rk <= hi))
for nm in ['niftymidcap150', 'niftysmallcap250', 'niftymidsmallcap400', 'niftysmallcap100', 'niftymidcap100', 'nifty500']:
    try:
        raw = core.http_get(f'https://www.niftyindices.com/IndexConstituent/ind_{nm}list.csv')
        syms = set(pd.read_csv(io.BytesIO(raw))['Symbol'].str.strip())
        U = pd.DataFrame(False, index=Cf.index, columns=Cf.columns); U.loc[:, [s for s in Cf.columns if s in syms]] = True
        rep(f'index {nm} ({len(syms)})', U & Cf.notna())
    except Exception as e: print(nm, 'fail', e)
print('\nTARGET 27 Nov (Atlas MBM, 375 stocks): 10MA 39.8, 20MA 39.18, 50MA 34.34, 200MA ~41.5; 26 Nov 31.25/33.83/31.6; 20 Nov 35.5/38.66/34.87')
