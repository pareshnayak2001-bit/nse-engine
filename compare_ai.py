#!/usr/bin/env python3
"""⚖️ Compare 2-5 stocks head to head with NVIDIA Nemotron (18 Dec 2026, PARESH: "compare two stocks, compare 4-5 stocks ...
use gemini and nemotron to give verdict"). Started by the live app's Lists → ⚖️ Compare tab (compare.yml). INFO ONLY: nothing here
feeds a buy/sell rule.

The app can't call NVIDIA from the browser (no CORS headers), so this runs on GitHub. Nemotron gets ONLY the app's own numbers
(fundamentals, cash flow, quality score, momentum, guidance tone), not which portfolio holds a stock, so its verdict is an
independent second opinion next to Gemini's (which the app asks itself).

  state/compare/<A_B_C>.json   symbols sorted A-Z and joined by "_": {at, date, syms, model, a: {winner, summary, ranking[]}, err,
                               qmodel, q: {...same, from Qwen}, qerr}  (19 Dec 2026: Qwen added next to Nemotron)

Usage:  python compare_ai.py SKYGOLD BANCOINDIA [...]"""
import os, re, sys, json, datetime as dt
import pandas as pd
import core
import nemotron as N

log = core.log
OUT = core.paper_path('compare')
MAX = 5


def key_of(syms):
    return '_'.join(sorted(syms))


def _csv(n):
    p = core.paper_path(n)
    return pd.read_csv(p, dtype={'symbol': str}).drop_duplicates('symbol').set_index('symbol') if os.path.exists(p) else pd.DataFrame()


def facts(syms):
    """One block of plain facts per stock from the evening run's files (and state/deep/<SYM>.json for stocks outside them)."""
    F, B, Q, V, S, G, C = (_csv(n) for n in ('fund_app.csv', 'universe_board.csv', 'quality_score.csv', 'verdicts.csv', 'strong_list.csv', 'guidance.csv', 'stock_checks.csv'))
    date = str(B['date'].dropna().max()) if 'date' in B and B['date'].notna().any() else str(dt.date.today())
    blocks, missing = [], []
    for s in syms:
        f = dict(F.loc[s]) if s in F.index else {}
        dp = core.paper_path(f'deep/{s}.json')
        if os.path.exists(dp):
            try: f = {**f, **(json.load(open(dp)).get('f') or {})}
            except Exception: pass
        b = dict(B.loc[s]) if s in B.index else {}
        if not f and not b: missing.append(s); continue
        def g(d, k, nd=None):
            v = d.get(k)
            if v is None or (isinstance(v, float) and pd.isna(v)) or v == '': return None
            if nd is None: return str(v)[:300]
            try: return f'{float(v):.{nd}f}'
            except Exception: return str(v)[:60]
        rows = [
            ('industry', g(f, 'ind') or g(f, 'ind_broad')), ('about', g(f, 'about')),
            ('price Rs', g(b, 'close', 1) or g(f, 'price', 1)), ('market cap Rs Cr', g(f, 'mcap', 0)), ('P/E', g(f, 'pe', 1)), ('PEG', g(f, 'peg', 2)),
            ('ROCE %', g(f, 'roce', 1)), ('ROCE 3-yr avg %', g(f, 'roce3', 1)), ('ROE %', g(f, 'roe', 1)), ('debt/equity', g(f, 'de', 2)),
            ('debt Rs Cr (now / before)', f"{g(f, 'debt', 0)} / {g(f, 'debt_prev', 0)}" if g(f, 'debt') else None),
            ('TTM EPS growth %', g(f, 'eps_g', 1)), ('latest quarter sales growth % yoy', g(f, 'qs_g', 1)), ('latest quarter profit growth % yoy', g(f, 'qp_g', 1)),
            ('sales growth 3-yr %/yr', g(f, 'sg3', 1)), ('profit growth 3-yr %/yr', g(f, 'pg3', 1)), ('profit growth 5-yr %/yr', g(f, 'pg5', 1)),
            ('quarterly sales Rs Cr (oldest first)', g(f, 'qs_hist')), ('quarterly profit Rs Cr (oldest first)', g(f, 'qp_hist')),
            ('operating margin % (latest quarter / a year ago)', f"{g(f, 'opm_q', 1)} / {g(f, 'opm_q_prev', 1)}" if g(f, 'opm_q') else g(f, 'opm', 1)),
            ('operating cash flow Rs Cr by year', g(f, 'cfo_hist')), ('operating cash flow / profit (3 yr)', g(f, 'cfo_np', 2)),
            ('free cash flow negative in years', f"{g(f, 'fcf_neg', 0)} of {g(f, 'fcf_yrs', 0)}" if g(f, 'fcf_yrs') else None),
            ('working capital days (now / 2 yrs ago)', f"{g(f, 'wc_days', 0)} / {g(f, 'wc_days_prev', 0)}" if g(f, 'wc_days') else None),
            ('share count change 2 yrs %', g(f, 'sh_g2', 1)),
            ('promoter holding % (change last quarter, pts)', f"{g(f, 'prom', 1)} ({g(f, 'prom_chg', 2)})" if g(f, 'prom') else None),
            ('promoter % in the newest NSE shareholding (previous)', f"{g(dict(C.loc[s]), 'promoter_%', 2)} ({g(dict(C.loc[s]), 'promoter_prev_%', 2)}, {g(dict(C.loc[s]), 'shp_qtr')})" if s in C.index and g(dict(C.loc[s]), 'promoter_%') else None),
            ('FII % (change)', f"{g(f, 'fii', 1)} ({g(f, 'fii_chg', 2)})" if g(f, 'fii') else None), ('DII % (change)', f"{g(f, 'dii', 1)} ({g(f, 'dii_chg', 2)})" if g(f, 'dii') else None),
            ('business quality score 0-100 (~40 checks)', f"{g(dict(Q.loc[s]), 'score', 0)} ({g(dict(Q.loc[s]), 'band')})" if s in Q.index else None),
            ('quality notes', g(dict(Q.loc[s]), 'ai_why') if s in Q.index else None),
            ('RS rating 1-99', g(b, 'rs', 0)), ('return 1 month %', g(b, 'r30', 1)), ('return ~5 months %', g(b, 'r100', 1)),
            ('% vs 200-day average', g(b, 'vs200', 1)), ('% below 52-week high', g(b, 'off_high', 1)), ('traded Rs Cr a day', g(b, 'cr_day', 1)),
            ('rules-based chart verdict', f"{g(dict(V.loc[s]), 'verdict')}: {re.sub(r' · in [A-Z0-9 +]+$', '', g(dict(V.loc[s]), 'why') or '')}" if s in V.index else None),
            ('8-point strong-share test', f"{g(dict(S.loc[s]), 'status')} {g(dict(S.loc[s]), 'passed', 0)}/8" if s in S.index else None),
            ('management guidance (latest call)', f"{g(dict(G.loc[s]), 'call')}: {g(dict(G.loc[s]), 'tone')}. {g(dict(G.loc[s]), 'outlook')} Watch: {g(dict(G.loc[s]), 'watch')}" if s in G.index else None),
        ]
        blocks.append(f'### {s}\n' + '\n'.join(f'- {k}: {str(v).replace("None", "?")}' for k, v in rows if v and not str(v).startswith('None')))
    return '\n\n'.join(blocks), date, missing


SYSTEM = ('You are a careful Indian equity analyst comparing NSE stocks head to head for a disciplined investor who holds for 3-12 months. '
          'Use ONLY the facts you are given. Do not use any memory of prices, news, results or events, and do not invent numbers. '
          'Missing means unknown. Reply with JSON only.')


def prompt(text, date, syms):
    return (f'Facts as of the NSE close on {date} for {len(syms)} stocks: {", ".join(syms)}.\n\n{text}\n\n'
            'Compare them head to head. Weigh business quality (ROCE, margins, moat notes), growth and its consistency, cash conversion '
            '(operating cash flow vs profit), balance sheet and dilution, promoter/institution changes, valuation versus growth, and the price trend '
            '(RS, 200-day average, distance from the high). Be specific about the trade-offs between them.\n'
            'Return exactly: {"winner":"SYMBOL","summary":"at most 60 words: who wins and why, and when the other(s) would be better",'
            '"ranking":[{"symbol":"SYMBOL","rank":1,"verdict":"BUY|WATCH|AVOID","score":0-100,"why":"at most 30 words citing numbers",'
            '"risk":"biggest risk, at most 15 words"}]}  with every stock ranked once.')


def one(fam, text, date, have):
    """One AI's head-to-head answer {winner, summary, ranking[]} (or None) and its model."""
    txt, model = N.ask([{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': prompt(text, date, have)}],
                       max_tokens=3000, think=False, timeout=240, fam=fam)
    j = N._json(txt) if txt else None
    rk = []
    for r in (j or {}).get('ranking', []) if isinstance(j, dict) else []:
        s = str(r.get('symbol', '')).strip().upper()
        if s in have and s not in [x['symbol'] for x in rk]:
            v = str(r.get('verdict', '')).upper()
            try: sc = max(0, min(100, int(float(r.get('score')))))
            except Exception: sc = None
            rk.append({'symbol': s, 'rank': len(rk) + 1, 'verdict': v if v in ('BUY', 'WATCH', 'AVOID') else 'WATCH', 'score': sc,
                       'why': str(r.get('why', ''))[:300], 'risk': str(r.get('risk', ''))[:160]})
    if len(rk) < 2: return None, model
    w = str(j.get('winner', '')).strip().upper()
    return {'winner': w if w in have else rk[0]['symbol'], 'summary': str(j.get('summary', ''))[:600], 'ranking': rk}, model


def run(syms):
    syms = [s for s in dict.fromkeys(re.sub(r'[^A-Z0-9&_-]', '', s.upper()) for s in syms) if s][:MAX]
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, key_of(syms) + '.json')
    res = {'at': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'syms': syms}
    if len(syms) < 2: res['err'] = 'need 2 to 5 symbols'
    elif not N._key(): res['err'] = 'no NVIDIA_API_KEY secret on GitHub'
    else:
        text, date, missing = facts(syms)
        res.update(date=date, missing=missing)
        have = [s for s in syms if s not in missing]
        if len(have) < 2: res['err'] = f'no data for {", ".join(missing)} (not in the evening run; open it in the app once so 🔍 Analyse fetches it)'
        else:
            log.info('compare: %s, prompt %d chars', have, len(text))
            # 19 Dec 2026: Qwen (Alibaba, same free NVIDIA key) gives its own verdict next to Nemotron's: res['a'] = Nemotron, res['q'] = Qwen
            for fam, slot, mk in (('nemotron', 'a', 'model'), ('qwen', 'q', 'qmodel')):
                out, model = one(fam, text, date, have)
                if out: res[slot] = out; res[mk] = model
                else: res['err' if fam == 'nemotron' else 'qerr'] = f'{N.FAMILIES[fam]["label"]} gave no usable answer; try again in a few minutes'
    json.dump(res, open(path, 'w'), indent=1, ensure_ascii=False)
    log.info('compare: wrote %s (%s)', path, res.get('err') or res.get('model'))
    return res


def main():
    c = core.cfg(); core.setup_logging(c, 'compare')
    run(' '.join(sys.argv[1:]).replace(',', ' ').split())


if __name__ == '__main__':
    main()
