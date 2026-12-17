#!/usr/bin/env python3
"""🧭 VERDICTS + 📈 EPS UP, P/E DOWN for the live app. Info only: real money still follows MID 10 / GROWTH 10.

8 Dec 2026, PARESH: "create a verdict system in our app" and "we need those shares where EPS is increasing and PE is decreasing".

Verdict for every stock on the all-stocks board (~900) — BUY / WATCH / AVOID with the reasons:
  AVOID  any red flag: below a falling 200-day average · RS rating under 30 ·
         a serious bad filing in the last 30 days (AI filings check, severity 2-3) · TTM EPS down 25%+ while below the 50-day average
  BUY    all of: uptrend template (price > 50 > 150 > 200-day averages, 200-day rising) · RS rating 80+ · within 15% of the
         52-week high · not stretched (less than 25% above the 50-day average) · earnings not shrinking (TTM EPS growth >= 0
         when known) · promoters did not cut 2+ points last quarter (may be dilution, so a caution, not a red flag) · no red flag. "at a buy point" when a 🎯 tight setup is READY / TRIGGERED or a base pivot is within 3%.
  WATCH  everything else, with what is missing.
  Market: when the 📒 Breadth Ledger reads Soft / Broad weakness, BUY says "small size: weak market".
Backtest of the technical part (backtest/tight_bt.py, part 2): see backtest/results/tight_summary.md.

EPS up, P/E down (state/eps_pe.csv): from Screener's quarterly EPS (fund_app 'qeps'): TTM EPS now vs 1, 2, 4 quarters ago,
P/E now (price / TTM EPS) vs a year ago (price a year ago / TTM EPS four quarters ago). Passes when TTM EPS rose in each of the
last 2 quarters, is up 15%+ on a year, and P/E is 10%+ lower than a year ago. 'near' = 2 of the 3 tests. Skipped: any TTM EPS
of the last 5 quarters <= 0, P/E now > 100 or a year ago > 150 (turnarounds from ~zero profit give meaningless P/E moves).
"""
import os, json, numpy as np, pandas as pd
import core

V_OUT, E_OUT = core.paper_path('verdicts.csv'), core.paper_path('eps_pe.csv')


def rd(name):
    p = core.paper_path(name)
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()


def bad_news():
    p = os.path.join(core.HERE, 'collect', 'ai_filings.csv')
    if not os.path.exists(p): return {}
    a = pd.read_csv(p, dtype=str).fillna('')
    a = a[(a['verdict'] == 'bad') & (pd.to_numeric(a['sev'], errors='coerce') >= 2)]
    a['d'] = pd.to_datetime(a['pub'], format='%d-%b-%Y %H:%M:%S', errors='coerce')
    a = a[a['d'] >= pd.Timestamp.today() - pd.Timedelta(days=30)]
    return {s: g.sort_values('d').iloc[-1]['line'] or g.iloc[-1]['subject'][:90] for s, g in a.groupby('symbol')}


def held():
    out = {}
    for pid, lab in [('mid10', 'MID 10'), ('mid10b', 'MID 10'), ('growth10', 'GROWTH 10')]:
        p = core.paper_path(f'holdings_{pid}.json')
        try:
            h = json.load(open(p))
            for s in list(h.get('units', {})) + list((h.get('pending') or {}).get('target', [])): out.setdefault(s, lab)
        except Exception: pass
    return out


def ttm_series(qeps):
    try: q = [float(x) for x in str(qeps).split(';') if x != '']
    except Exception: return None
    if len(q) < 8: return None
    return [sum(q[len(q) - 4 - k:len(q) - k]) for k in range(0, min(5, len(q) - 3))]   # TTM now, 1, 2, 3, 4 quarters ago


def eps_pe(F, B):
    rows = []
    for s, f in F.iterrows():
        t = ttm_series(f.get('qeps'))
        if not t or len(t) < 5: continue
        b = B.loc[s] if s in B.index else None
        px = b['close'] if b is not None and pd.notna(b.get('close')) else f.get('price')
        p1 = b.get('p1y') if b is not None else np.nan
        if not px or pd.isna(px): continue
        e0, e1, e2, e4 = t[0], t[1], t[2], t[4]
        streak = 0
        for k in range(len(t) - 1):
            if t[k] > t[k + 1]: streak += 1
            else: break
        yoy = (e0 / e4 - 1) if e4 and e4 > 0 else np.nan
        pe = px / e0 if e0 > 0 else np.nan
        pe1 = p1 / e4 if e4 and e4 > 0 and pd.notna(p1) else np.nan
        pchg = pe / pe1 - 1 if pd.notna(pe) and pd.notna(pe1) else np.nan
        tests = [streak >= 2, pd.notna(yoy) and yoy >= .15, pd.notna(pchg) and pchg <= -.10]
        if min(t) <= 0 or not (pd.notna(pe) and pe <= 100) or (pd.notna(pe1) and pe1 > 150): continue   # turnarounds from ~zero EPS give silly P/Es
        status = 'PASS' if all(tests) else 'NEAR' if sum(tests) == 2 else ''
        if not status: continue
        g = lambda k: f.get(k) if pd.notna(f.get(k)) else ''
        rows.append(dict(symbol=s, status=status, eps_ttm=round(e0, 2), eps_1q=round(e1, 2), eps_2q=round(e2, 2), eps_1y=round(e4, 2), streak=streak,
                         eps_yoy=round(100 * yoy, 1) if pd.notna(yoy) else '', pe=round(pe, 1), pe_1y=round(pe1, 1) if pd.notna(pe1) else '',
                         pe_chg=round(100 * pchg, 1) if pd.notna(pchg) else '', price=round(float(px), 2),
                         r12=round(100 * (px / p1 - 1), 1) if pd.notna(p1) and p1 else '', vs200=b.get('vs200', '') if b is not None else '',
                         rs=b.get('rs', '') if b is not None else '', roce=g('roce'), de=g('de'), qp_g=g('qp_g'), pe_med='', mcap=g('mcap')))
    E = pd.DataFrame(rows)
    if E.empty: return E
    E['o'] = E['status'].map({'PASS': 0, 'NEAR': 1})
    E['rank_key'] = pd.to_numeric(E['eps_yoy'], errors='coerce').fillna(0).clip(upper=150) - pd.to_numeric(E['pe_chg'], errors='coerce').fillna(0)
    return E.sort_values(['o', 'rank_key'], ascending=[True, False]).drop(columns=['o', 'rank_key'])


def main():
    c = core.cfg(); core.setup_logging(c, 'verdict')
    B = rd('universe_board.csv'); F = rd('fund_app.csv'); TS = rd('tight_setups.csv'); P = rd('patterns.csv')
    if B.empty: core.log.warning('verdict: no board'); return
    B = B.drop_duplicates('symbol').set_index('symbol'); F = F.drop_duplicates('symbol').set_index('symbol') if not F.empty else F
    tight = TS.set_index('symbol')['status'].to_dict() if not TS.empty else {}
    near_piv = set()
    if not P.empty and 'to_pivot' in P:
        x = P[pd.to_numeric(P['to_pivot'], errors='coerce').between(-1, 3) & P['pattern'].isin(['VCP setup', 'Flat base', 'Cup & handle', '3 weeks tight', 'Flag / pennant'])]
        near_piv = set(x['symbol'])
    news = bad_news(); H = held()
    try:
        L = json.load(open(core.paper_path('breadth_ledger.json'))); mkt = L.get('label', '')
    except Exception: mkt = ''
    weak = mkt in ('Soft', 'Broad weakness')
    out = []
    for s, b in B.iterrows():
        f = F.loc[s] if not F.empty and s in F.index else {}
        n = lambda d, k: (lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) or v == '' else float(v))(d.get(k) if hasattr(d, 'get') else None)
        vs50, vs150, vs200, up200, rs, off = n(b, 'vs50'), n(b, 'vs150'), n(b, 'vs200'), n(b, 'up200'), n(b, 'rs'), n(b, 'off_high')
        eg, qp, roce, de, prom = n(f, 'eps_g'), n(f, 'qp_g'), n(f, 'roce'), n(f, 'de'), n(f, 'prom_chg')
        red, good, miss = [], [], []
        if vs200 is not None and up200 is not None and vs200 < 0 and up200 < 0: red.append('below a falling 200-day average')
        if rs is not None and rs < 30: red.append(f'weak RS {rs:.0f}')
        if s in news: red.append('bad filing: ' + str(news[s])[:80])
        if eg is not None and eg <= -25 and vs50 is not None and vs50 < 0: red.append(f'TTM EPS {eg:.0f}% and below the 50-day average')
        tmpl = None not in (vs50, vs150, vs200, up200) and vs50 > 0 and vs150 > vs50 and vs200 > vs150 and up200 > 0
        lab = 'uptrend (50 > 150 > 200-day, 200 rising)'
        vl, ul = n(b, 'vs_list'), n(b, 'up_list')
        if vs200 is None and None not in (vs50, vl, ul):   # 17 Dec 2026: young listing (no 200-day yet): judge the trend since listing
            tmpl = vs50 > 0 and vl > vs50 and ul > 0 and (vs150 is None or vs150 > vs50)
            lab = 'uptrend since listing (above the 50-day and the rising listing average)'
        (good if tmpl else miss).append(lab if tmpl else 'not in a full uptrend')
        if rs is not None: (good if rs >= 80 else miss).append(f'RS {rs:.0f}' + ('' if rs >= 80 else ' (need 80)'))
        if off is not None: (good if off >= -15 else miss).append(('at the 52-week high' if off > -0.5 else f'{-off:.0f}% off the 52-week high') + ('' if off >= -15 else ' (need within 15%)'))
        stretched = vs50 is not None and vs50 >= 25
        if stretched: miss.append(f'stretched: {vs50:.0f}% above the 50-day average (wait for a rest)')
        if eg is not None: (good if eg >= 20 else miss if eg < 0 else good).append(f'TTM EPS {eg:+.0f}%')
        if qp is not None and qp >= 20: good.append(f'last quarter profit {qp:+.0f}%')
        if roce is not None and roce >= 15: good.append(f'ROCE {roce:.0f}%')
        if de is not None and de > 1.5: miss.append(f'debt/equity {de:.1f}')
        prom_cut = prom is not None and prom <= -2      # can be dilution (QIP / OFS): a caution that blocks BUY, not a red flag
        if prom is not None and prom <= -1: miss.append(f'promoters cut {-prom:.1f} pts last quarter (check: sale or dilution?)')
        ts = tight.get(s, '')
        at_bp = ts in ('READY', 'TRIGGERED') or s in near_piv
        if ts in ('READY', 'TRIGGERED'): good.append(f'🎯 tight setup {ts.lower()}')
        elif s in near_piv: good.append('near a base pivot')
        if s in H: good.append(f'in {H[s]}')
        if red: v = 'AVOID'
        elif tmpl and rs is not None and rs >= 80 and off is not None and off >= -15 and not stretched and not prom_cut and not (eg is not None and eg < 0): v = 'BUY'
        else: v = 'WATCH'
        timing = ''
        if v == 'BUY': timing = 'at a buy point' if at_bp else 'wait for a tight setup / pivot'
        if v == 'BUY' and weak: timing += ' · small size: weak market'
        sc = (3 if tmpl else 0) + (0 if rs is None else (2 if rs >= 80 else 1 if rs >= 60 else -1 if rs < 40 else 0)) + (1 if off is not None and off >= -15 else 0) \
             + (1 if at_bp else 0) + (0 if eg is None else 1 if eg >= 20 else -1 if eg < 0 else 0) - 3 * len(red) - (1 if stretched else 0)
        out.append(dict(symbol=s, verdict=v, timing=timing, score=sc, why=' · '.join(red if red else good), missing=' · '.join(miss), tight=ts,
                        rs=rs if rs is not None else '', held=H.get(s, ''), date=b.get('date', '')))
    V = pd.DataFrame(out).sort_values(['verdict', 'score'], ascending=[True, False])
    V['verdict'] = pd.Categorical(V['verdict'], ['BUY', 'WATCH', 'AVOID']); V = V.sort_values(['verdict', 'score'], ascending=[True, False])
    V.to_csv(V_OUT, index=False)
    core.log.info('verdicts: %s (market %s)', V['verdict'].value_counts().to_dict(), mkt or '?')
    if not F.empty and 'qeps' in F:
        E = eps_pe(F, B)
        if not E.empty:
            E['verdict'] = E['symbol'].map(V.set_index('symbol')['verdict'].astype(str)).fillna('')
        E.to_csv(E_OUT, index=False)
        core.log.info('eps up / pe down: %s', E['status'].value_counts().to_dict() if not E.empty else 0)
    else: core.log.info('eps up / pe down: waiting for quarterly EPS in fund_app.csv')


if __name__ == '__main__':
    main()
