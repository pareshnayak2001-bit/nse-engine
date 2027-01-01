"""VOTE 10 (1 Jan 2027, PARESH: "create a tab and paper trade with this"), PAPER ONLY: the average rank of three ways to pick stocks.
 1. momentum (the live MID 10 score)  2. holders in profit (POWER 8's score)  3. a ranking model (LightGBM LambdaMART) that learned from
    every 63-day outcome finished before this year. Test and limits: backtest/lab/COMBINED_TEST.md.
The model is stored as plain numbers in models/vote3_<year>.json (made by `backtest/lab/vote3.py train`) and worked out here with numpy, so the
engine needs no extra library. As tested, it should be re-made every January; until then the newest file is used."""
import glob, json, os
import numpy as np, pandas as pd
import core

def model(t):
    """The newest model that learned only from prices up to day t."""
    t = pd.Timestamp(t); fs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'vote3_*.json')), reverse=True)
    for f in fs:
        M = json.load(open(f)); to = pd.Timestamp(M['trained_to'])
        if to <= t:
            if (t - to).days > 380: core.log.warning('VOTE 10: the ranking model learned up to %s only; time to run backtest/lab/vote3.py train', M['trained_to'])
            return M
    raise FileNotFoundError(f'no models/vote3_*.json made before {t.date()}')

def predict(M, Q):
    """Scores of each of the 5 models for the rows of Q (features in the order of M['features'])."""
    Q = np.asarray(Q, dtype='float32').astype(float); rows = np.arange(len(Q)); out = []
    for trees in M['models']:
        s = np.zeros(len(Q))
        for f, th, l, r, lv, ml in trees:
            f, th, l, r, lv, ml = np.array(f), np.array(th), np.array(l), np.array(r), np.array(lv), np.array(ml, bool)
            n = np.zeros(len(Q), int) if len(f) else np.full(len(Q), -1)
            while (n >= 0).any():
                k = np.maximum(n, 0); x = Q[rows, f[k]]; left = np.where(np.isnan(x), ml[k], x <= th[k])
                n = np.where(n >= 0, np.where(left, l[k], r[k]), n)
            s += lv[-n - 1]
        out.append(s)
    return out

def table(F, t, S):
    """The model's price and volume readings on day t for stocks S; same definitions as backtest/lab/feats.py."""
    C = F['C'].loc[:t]; TV = F['TV'].reindex_like(F['C']).loc[:t]
    need = np.minimum(200, np.arange(1, len(F['C']) + 1) * .8)      # the engine keeps about 410 days, so the first of the 252 days have a shorter past
    top = F['adv'].where(F['n'].ge(pd.Series(need, index=F['n'].index), axis=0) & (F['C'] >= 5)).loc[:t].iloc[-252:].rank(axis=1, ascending=False) <= 500
    r = C.iloc[-253:].pct_change(fill_method=None).clip(-.6, 1.5).iloc[-252:]
    m = r.where(top).mean(axis=1).fillna(0); r = r[S]; C = C[S]; TV = TV[S].iloc[-252:]; c = C.iloc[-1]; back = lambda k: C.iloc[-1 - k]; w = C.iloc[-252:]; y = 252 ** .5
    X = {f'r{k}': c / back(k) - 1 for k in (5, 21, 63, 126, 189, 252)}
    X.update(r12_1=back(21) / back(252) - 1, r6_1=back(21) / back(126) - 1, r12_7=back(126) / back(252) - 1, hi=c / w.max(), lo=c / w.min(), n=F['n'].loc[t][S],
             vol=r.std() * y, vol63=r.iloc[-63:].std() * y, dvol=(r.clip(upper=0) ** 2).mean() ** .5 * y, upv=TV.where(r > 0, 0).iloc[-126:].sum() / TV.iloc[-126:].sum(),
             vwap=F['vwap'].loc[t][S], illiq=(r.abs() / (TV / 1e7)).replace(np.inf, np.nan).mean(), vr=TV.iloc[-63:].mean() / TV.mean(), skew=r.skew(), max21=r.iloc[-21:].max(), pos=(r > 0).where(r.notna()).mean(),
             d50=c / F['dma50'].loc[t][S], d200=c / F['dma200'].loc[t][S], ma=F['dma50'].loc[t][S] / F['dma200'].loc[t][S], mdd=(w / w.cummax()).min() - 1)
    x = r.notna().mul(m, axis=0).where(r.notna()); mx, my = x.mean(), r.mean(); vx = (x * x).mean() - mx ** 2; cv = (x * r).mean() - mx * my; vy = (r * r).mean() - my ** 2
    beta = cv / vx; alpha = my - beta * mx; sd = np.sqrt((vy - beta ** 2 * vx).clip(lower=1e-10))
    X.update(beta=beta, resir=alpha / sd, res12_1=(alpha * 252 - (r.iloc[-21:].mean() - beta * x.iloc[-21:].mean()) * 21) / sd, corr=cv / np.sqrt(vx * vy))
    for k in (90, 252):      # Clenow: yearly slope of the log price x R squared
        q = np.log(C.iloc[-k:]); d = pd.DataFrame(np.broadcast_to(np.arange(len(q))[:, None], q.shape), index=q.index, columns=q.columns).where(q.notna()).astype(float)
        a, b = d.mean(), q.mean(); cov = (d * q).mean() - a * b; va, vb = (d * d).mean() - a * a, (q * q).mean() - b * b
        X[f'clen{k}'] = (np.exp(cov / va * 250) - 1) * cov ** 2 / (va * vb)
    return pd.DataFrame(X, index=S)

def scores(F, t, mom, size):
    """mom = live momentum score of the day's uptrend list, size = size ranks. Returns the average percentile of the three methods."""
    S = list(mom.index)
    if len(S) < 5: return mom.iloc[:0]
    M = model(t); X = table(F, t, S); X['mom'] = mom; X['size'] = -size.reindex(S)
    R = pd.Series(np.mean([pd.Series(p).rank(pct=True).to_numpy() for p in predict(M, X[M['features']].rank(pct=True))], axis=0), index=S)
    return (mom.rank(pct=True) + X['vwap'].rank(pct=True) + R.rank(pct=True)) / 3
