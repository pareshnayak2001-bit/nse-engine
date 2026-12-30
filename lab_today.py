"""🧪 Strategy Lab for the live app: tonight's readings of the 500 most-traded stocks (state/lab_today.json), same definitions as the
history file the app tests on (backtest/lab/feats.py + export_lab.py). Info only: nothing here places or changes a trade."""
import json
import numpy as np, pandas as pd
import core

KEYS = [('rank', 1), ('r1', 10), ('r3', 10), ('r6', 10), ('r12', 10), ('hi', 10), ('lo', 10), ('d200', 10), ('d50', 10), ('gc', 10),
        ('vol', 10), ('beta', 100), ('volr', 100), ('vw', 10), ('mom', 100), ('res', 100)]

def table(A, TV, F, t):
    C = F['C'].loc[:t]; c = C.iloc[-1]; TV = TV.reindex_like(F['C']).loc[:t]
    el = (c >= 50) & (F['n'].loc[t] >= 250) & F['r12m'].loc[t].notna() & (F['adv'].loc[t] >= 5e7)
    rk = F['adv'].loc[t][el].rank(ascending=False, method='first'); S = rk[rk <= 500].sort_values().index
    r = C.pct_change(fill_method=None).clip(-.6, 1.5)
    need = np.minimum(200, np.arange(1, len(F['C']) + 1) * .8)      # the engine keeps ~410 days, so the first of the 252 days have a shorter past
    top = F['adv'].where(F['n'].ge(pd.Series(need, index=F['n'].index), axis=0) & (F['C'] >= 5)).loc[:t].iloc[-252:].rank(axis=1, ascending=False) <= 500
    m = r.iloc[-252:].where(top).mean(axis=1).fillna(0)
    R = r[S].iloc[-252:]; X = R.notna().mul(m, axis=0).where(R.notna())
    mx, my = X.mean(), R.mean(); vx = (X * X).mean() - mx ** 2; beta = ((X * R).mean() - mx * my) / vx
    ve = ((R * R).mean() - my ** 2 - beta ** 2 * vx).clip(lower=1e-10); alpha = my - beta * mx
    res = (alpha * 252 - (R.iloc[-21:].mean() - beta * X.iloc[-21:].mean()) * 21) / np.sqrt(ve)
    C, c = C[S], c[S]; back = lambda k: 100 * (c / C.iloc[-1 - k] - 1); vol = F['vol'].loc[t][S]
    m2, m5 = F['dma200'].loc[t][S], F['dma50'].loc[t][S]; w = C.iloc[-252:]
    z = core.z; mom = (z(F['r6m'].loc[t][S] / vol) + z(F['r12m'].loc[t][S] / vol)) / 2
    return pd.DataFrame({'rank': rk[S], 'r1': back(21), 'r3': back(63), 'r6': back(126), 'r12': back(252), 'hi': 100 * (1 - c / w.max()), 'lo': 100 * (c / w.min() - 1),
                         'd200': 100 * (c / m2 - 1), 'd50': 100 * (c / m5 - 1), 'gc': 100 * (m5 / m2 - 1), 'vol': 100 * vol, 'beta': beta,
                         'volr': TV[S].iloc[-63:].mean() / TV[S].iloc[-252:].mean(), 'vw': 100 * (F['vwap'].loc[t][S] - 1), 'mom': mom, 'res': res}, index=S)

def write(A, TV, F, t):
    T = table(A, TV, F, t)
    num = lambda v, m: None if not np.isfinite(v) else round(float(v), 0 if m == 1 else 1 if m == 10 else 2)
    out = {'date': str(pd.Timestamp(t).date()), 'keys': [k for k, _ in KEYS], 'rows': [[s] + [num(T.at[s, k], m) for k, m in KEYS] for s in T.index]}
    json.dump(out, open(core.paper_path('lab_today.json'), 'w'), separators=(',', ':'))
    core.log.info('lab_today.json: %d stocks', len(T))
