#!/usr/bin/env python3
"""🔥 STRONG THEMES — info-only industry-group momentum board for the live app (state/themes.json).

PARESH 7 Dec 2026: "We need a momentum improving sector to be shown, and under that what stocks should come" (Manas Arora
style "Strong themes" table). Never trades and never changes MID 10 / GROWTH 10: a sector-leadership filter was
backtested on 28 Nov and did NOT improve MID 10, so this is a map of where the market's strength is moving, not a rule.

Groups: NSE's own industry classification ("industry" level, about 50 groups, e.g. Auto Components, Capital Markets,
Pharmaceuticals & Biotechnology). It comes from www.nseindia.com/api/quote-equity (industryInfo), cached in
state/industry_map.csv and filled a few hundred stocks per run. A group with fewer than 4 liquid stocks falls back to
NSE's broader sector level; stocks not yet looked up use the NIFTY Total Market "Industry" (state/sectors.csv).

Stocks: the engine's ~900-stock universe (filings_ai.universe), >= Rs 1 Cr/day median traded value.
For each group, today, 5 sessions ago and 20 sessions ago:
  med RS      median RS rating 1-99 (same IBD-style formula as the board: 12-month return, latest 3 months counted twice)
  % > 50-DMA  share of the group's stocks closing above their 50-day average
  % near high share within 10% of their 52-week high
  score       0.4 x median RS + 0.3 x % > 50-DMA + 0.3 x % near high (0-100); rank 1 = strongest group
Verdict:   Improving = rank up 3+ places in 5 sessions or score +4; Weakening = rank down 3+ or score -4; else Steady.
Steam:     Holding = the group's median stock is not down more than 1% over the last 2 sessions and % > 50-DMA has
           not dropped more than 5 points in those 2 sessions; else Fading (the move may be losing steam).
"""
import os, time, json, numpy as np, pandas as pd
import core

OUT = core.paper_path('themes.json')
MAP = core.paper_path('industry_map.csv')
MAX_FETCH = int(os.environ.get('THEMES_FETCH', '450'))       # NSE look-ups per run (about 1 s each)
MIN_CR, MIN_N, TOP_STOCKS = 1.0, 4, 15


def industry_map(want):
    """symbol -> {macro, sector, industry, basic}; looks up missing symbols (most liquid first) on NSE, refreshes 30 old ones."""
    M = pd.read_csv(MAP, dtype=str).fillna('') if os.path.exists(MAP) else pd.DataFrame(columns=['symbol', 'macro', 'sector', 'industry', 'basic', 'fetched'])
    have = set(M['symbol'])
    todo = [s for s in want if s not in have]
    old = M[pd.to_datetime(M['fetched'], errors='coerce') < pd.Timestamp.today() - pd.Timedelta(days=90)]['symbol'].tolist()
    todo = (todo + [s for s in old if s in set(want)][:30])[:MAX_FETCH]
    if todo:
        from alerts import NSE
        n = NSE(); got = []; t0 = time.time(); fails = 0
        if n.ok:
            for s in todo:
                if time.time() - t0 > 14 * 60 or fails >= 25: break
                j = n.get('quote-equity', symbol=s)
                ii = (j or {}).get('industryInfo') or {}
                if not ii.get('industry'): fails += 1; continue
                fails = 0
                got.append({'symbol': s, 'macro': ii.get('macro', ''), 'sector': ii.get('sector', ''), 'industry': ii.get('industry', ''),
                            'basic': ii.get('basicIndustry', ''), 'fetched': str(pd.Timestamp.today().date())})
        if got:
            M = pd.concat([M[~M['symbol'].isin({g['symbol'] for g in got})], pd.DataFrame(got)], ignore_index=True)
            M.sort_values('symbol').to_csv(MAP, index=False)
        core.log.info('themes: industry look-ups %d of %d (map now %d stocks)', len(got), len(todo), len(M))
    return M.set_index('symbol').to_dict('index')


def tags():
    """symbol -> list of short tags: MID 10 / GROWTH 10 (real money), 💎 strong / 🏛 leader / 💤 underperformer, 🏆 excellent, 🌱 grower."""
    T = {}
    add = lambda s, t: T.setdefault(s, []).append(t) if t not in T.get(s, []) else None
    for f, t in [('holdings_mid10.json', 'MID 10'), ('holdings_mid10b.json', 'MID 10'), ('holdings_growth10.json', 'GROWTH 10')]:
        try:
            for s in json.load(open(core.paper_path(f))).get('units', {}): add(s, t)
        except Exception: pass
    try:
        S = pd.read_csv(core.paper_path('strong_list.csv'), dtype=str)
        for s, st in zip(S['symbol'], S['status']):
            if st in ('STRONG', 'LEADER', 'UNDER'): add(s, {'STRONG': '💎', 'LEADER': '🏛', 'UNDER': '💤'}[st])
    except Exception: pass
    for f in ['fund_app.csv', 'growth_list.csv']:
        try:
            F = pd.read_csv(core.paper_path(f), dtype=str)
            if 'excel' in F:
                for s in F.loc[F['excel'] == '1', 'symbol']: add(s, '🏆')
            if f == 'growth_list.csv':
                for s in F['symbol']: add(s, '🌱')
        except Exception: pass
    return T


def rs_at(c, i):
    """RS rating 1-99 on row i (negative index), IBD-style like patterns.board (recent IPOs use the return since listing)."""
    px = c.iloc[i]; n = len(c) + i + 1
    first = c.iloc[:n].apply(lambda x: x.first_valid_index()); age = c.iloc[:n].notna().sum()
    p0 = pd.Series({s: c.at[first[s], s] if pd.notna(first[s]) else np.nan for s in c.columns})
    since = px / p0 - 1
    def rk(k):
        r = px / c.iloc[i - k] - 1 if n > k else pd.Series(np.nan, index=c.columns)
        return r.where(r.notna() | (age < 40), since)
    rsr = .4 * rk(63) + .2 * rk(126) + .2 * rk(189) + .2 * rk(min(252, n - 2))
    return rsr.rank(pct=True) * 98 + 1


def main():
    c = core.cfg(); core.setup_logging(c, 'themes')
    import filings_ai
    O = core.build_ohlv(c, cal_days=420)
    C, V = O['Close'], O['Volume'].reindex_like(O['Close'])
    if len(C) < 120: core.log.warning('themes: only %d days of data', len(C)); return
    Cf = C.ffill(limit=5); t = C.index[-1]
    cr = (Cf * V).iloc[-20:].median() / 1e7
    syms = [s for s in filings_ai.universe() if s in Cf.columns and cr.get(s, 0) >= MIN_CR and Cf[s].iloc[-60:].notna().sum() >= 40]
    c_ = Cf[syms]
    nse = industry_map(sorted(syms, key=lambda s: -cr.get(s, 0)))
    try: old = pd.read_csv(core.paper_path('sectors.csv')).set_index('symbol')['sector'].to_dict()
    except Exception: old = {}
    # group label: NSE industry; if that industry has < 4 liquid stocks, its NSE sector; never-looked-up stocks use the index file's sector
    ind = pd.Series({s: (nse.get(s) or {}).get('industry') or '' for s in syms})
    cnt = ind[ind != ''].value_counts()
    def label(s):
        r = nse.get(s) or {}
        if r.get('industry'):
            return r['industry'] if cnt.get(r['industry'], 0) >= MIN_N else (r.get('sector') or r['industry'])
        return old.get(s, '')
    grp = pd.Series({s: label(s) for s in syms}); grp = grp[grp != '']
    try: grp.rename('grp').rename_axis('symbol').to_csv(core.paper_path('stock_groups.csv'))   # for the app's 📒 Breadth Ledger industry views
    except Exception as e: core.log.warning('stock_groups: %s', e)
    c_ = c_[grp.index]
    ma50 = c_.rolling(50, min_periods=40).mean(); hi52 = c_.rolling(252, min_periods=60).max()

    def snap(i):
        px = c_.iloc[i]
        return pd.DataFrame({'rs': rs_at(c_, i), 'a50': (px > ma50.iloc[i]).astype(float).where(ma50.iloc[i].notna()),
                             'nh': (px >= .9 * hi52.iloc[i]).astype(float), 'r21': 100 * (px / c_.iloc[i - 21] - 1),
                             'r5': 100 * (px / c_.iloc[i - 5] - 1), 'r2': 100 * (px / c_.iloc[i - 2] - 1),
                             'r63': 100 * (px / c_.iloc[i - 63] - 1) if len(c_) > 63 - i else np.nan, 'grp': grp})
    S0, S2, S5, S20 = snap(-1), snap(-3), snap(-6), snap(-21)

    def groups(S):
        g = S.groupby('grp').agg(n=('rs', 'size'), med_rs=('rs', 'median'), pct50=('a50', 'mean'), pcthi=('nh', 'mean'),
                                 r21=('r21', 'median'), r5=('r5', 'median'), r2=('r2', 'median'))
        g[['pct50', 'pcthi']] *= 100
        g = g[g['n'] >= MIN_N]
        g['score'] = .4 * g['med_rs'] + .3 * g['pct50'] + .3 * g['pcthi']
        g['rank'] = g['score'].rank(ascending=False, method='first').astype(int)
        return g
    G, G2, G5, G20 = groups(S0), groups(S2), groups(S5), groups(S20)
    try:   # 9 Dec 2026: industry 1-week / 1-month / 3-month performance + ranks (median stock), for rank columns on the app's lists
        IR = S0.groupby('grp').agg(n=('r5', 'size'), r1w=('r5', 'median'), r1m=('r21', 'median'), r3m=('r63', 'median'))
        IR = IR[IR['n'] >= MIN_N]
        for k in ('1w', '1m', '3m'): IR['rk' + k] = IR['r' + k].rank(ascending=False, method='min')
        IR['of'] = len(IR); IR.round(2).rename_axis('grp').to_csv(core.paper_path('industry_ranks.csv'))
    except Exception as e: core.log.warning('industry ranks: %s', e)
    G = G.join(G5[['rank', 'score', 'pct50', 'pcthi', 'med_rs']].add_suffix('_5')).join(G20[['rank']].add_suffix('_20')).join(G2[['pct50']].add_suffix('_2'))
    G['chg'] = G['rank_5'] - G['rank']                       # + = climbed
    ds = G['score'] - G['score_5']
    G['verdict'] = np.where((G['chg'] >= 3) | (ds >= 4), 'Improving', np.where((G['chg'] <= -3) | (ds <= -4), 'Weakening', 'Steady'))
    G['steam'] = np.where((G['r2'] >= -1) & (G['pct50'] >= G['pct50_2'] - 5), 'Holding', 'Fading')
    order = {'Improving': 0, 'Steady': 1, 'Weakening': 2}
    G = G.assign(_o=G['verdict'].map(order), _k=np.where(G['verdict'] == 'Improving', -G['chg'] * 100 + G['rank'], G['rank'])).sort_values(['_o', '_k'])

    T = tags(); rs5 = S5['rs']
    out = []
    for name, r in G.iterrows():
        m = S0[S0['grp'] == name].copy()
        m['rs_chg'] = m['rs'] - rs5.reindex(m.index)
        m = m.sort_values('rs', ascending=False)
        st = [{'s': s, 'rs': round(float(x.rs)), 'rsc': None if pd.isna(x.rs_chg) else round(float(x.rs_chg)), 'r21': round(float(x.r21), 1),
               'r5': round(float(x.r5), 1), 'a50': bool(x.a50 == 1), 'nh': bool(x.nh == 1),
               'off': round(float(100 * (c_[s].iloc[-1] / hi52[s].iloc[-1] - 1)), 1), 'cr': round(float(cr.get(s, 0)), 1), 't': T.get(s, [])}
              for s, x in m.head(TOP_STOCKS).iterrows()]
        sec = next(((nse.get(s) or {}).get('sector') for s in m.index if (nse.get(s) or {}).get('sector')), '')
        f = lambda v, k=1: None if pd.isna(v) else round(float(v), k)
        out.append({'g': name, 'sector': sec if sec != name else '', 'n': int(r['n']), 'rank': int(r['rank']),
                    'rank5': None if pd.isna(r['rank_5']) else int(r['rank_5']), 'rank20': None if pd.isna(r['rank_20']) else int(r['rank_20']),
                    'chg': None if pd.isna(r['chg']) else int(r['chg']), 'score': f(r['score']), 'score5': f(r['score_5']),
                    'rs': f(r['med_rs'], 0), 'rs5': f(r['med_rs_5'], 0), 'p50': f(r['pct50'], 0), 'p50_5': f(r['pct50_5'], 0),
                    'hi': f(r['pcthi'], 0), 'hi5': f(r['pcthi_5'], 0), 'r21': f(r['r21']), 'r5': f(r['r5']),
                    'verdict': r['verdict'], 'steam': r['steam'], 'stocks': st})
    nse_n = sum(1 for s in grp.index if (nse.get(s) or {}).get('industry'))
    res = {'date': str(t.date()), 'groups_n': len(out), 'stocks_n': int(len(grp)), 'nse_classified': nse_n,
           'level': 'NSE industry' if nse_n >= .8 * len(grp) else 'NSE industry (partly sector, filling in)', 'groups': out}
    json.dump(res, open(OUT, 'w'), separators=(',', ':'), ensure_ascii=False)
    imp = [g for g in out if g['verdict'] == 'Improving']
    core.log.info('themes %s: %d groups, %d stocks (%d NSE-classified); improving: %s', t.date(), len(out), len(grp), nse_n,
                  ', '.join(f"{g['g']} {g['rank5']}→{g['rank']}" for g in imp[:8]) or 'none')


if __name__ == '__main__':
    main()
