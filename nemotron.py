#!/usr/bin/env python3
"""🤖 Nemotron view (17 Dec 2026, PARESH: "use it in my stock app"). A SECOND OPINION ONLY: nothing here feeds a buy/sell rule.

Once a week NVIDIA's Nemotron 3 (free NVIDIA API, OpenAI-style; secret NVIDIA_API_KEY) reads the stocks on the app's lists and in the
paper portfolios, using ONLY the app's own numbers (momentum, fundamentals, quality score, verdict) in the prompt, and gives its own
ranked top 30 with a one-line reason each. It is not told which list or portfolio a stock is on, so it can't just copy the system.

  state/nemotron_view.csv   the latest ranking (date, rank, symbol, why, price, model, on = which of our lists hold it), for the app
  state/picks_log.csv       each ranking appended as list "NEMOTRON 30" (same columns as the 🧾 PICKS LOG), so the 📊 COHORTS tab
                            follows it vs NIFTY 500, MID 10 and MID 30 from the signal-day close. It earns a place in the signals
                            only if it beats them over months of forward results.
  🤖 NEMOTRON VIEW          Google Sheet tab (if the sheet is on)

Usage:  python nemotron.py            weekly run (skips if a ranking newer than 6 days exists)
        python nemotron.py --force    run now anyway
        python nemotron.py --log      only (re)append the latest view to picks_log.csv (used by the workflow before each push)
        python nemotron.py --ping     one tiny call: lists the Nemotron models the key can use
ask() is a small helper other scripts can use as a free fallback when Gemini's daily limit is used up."""
import os, re, sys, json, time, glob, datetime as dt, urllib.request, urllib.error
import pandas as pd
import core

BASE = 'https://integrate.api.nvidia.com/v1'
# 17 Dec 2026 test: Ultra on the free API drops the connection after ~5 min on a 7k-token prompt, so the fast 30B model goes first.
# best first; the list is checked against /v1/models so renamed models are skipped instead of failing
PREF = ['nvidia/nemotron-3.5-lightning-30b-a3b', 'nvidia/nemotron-3-ultra-550b-a55b', 'nvidia/nemotron-3.5-bolt-e4b',
        'nvidia/nemotron-3-super-120b-a12b', 'nvidia/nemotron-3-nano-30b-a3b']   # 17 Dec 2026: 3-super / 3-nano answer 410 (retired)
VIEW = core.paper_path('nemotron_view.csv')
PICKS = core.paper_path('picks_log.csv')
LIST = 'NEMOTRON 30'
PCOLS = ['signal_date', 'list', 'rank', 'symbol', 'price', 'action', 'logged']
N_PICKS, MAX_UNIVERSE = 30, 200
log = core.log


def _key():
    return os.environ.get('NVIDIA_API_KEY', '').strip()


def _req(path, body=None, timeout=60):
    h = {'Authorization': f'Bearer {_key()}', 'Accept': 'application/json'}
    if body is not None: h['Content-Type'] = 'application/json'
    r = urllib.request.urlopen(urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=h), timeout=timeout)
    return json.loads(r.read())


_MODELS = []
def models():
    """Nemotron models this key can call, best first."""
    if _MODELS: return list(_MODELS)
    try:
        have = {m.get('id') for m in _req('/models', timeout=30).get('data', [])}
        ms = [m for m in PREF if m in have] + sorted(m for m in have if 'nemotron' in str(m).lower() and m not in PREF and not re.search(r'embed|rerank|safety|guard|reward|vl|parse|ocr|omni|decision', str(m), re.I))
    except Exception as e:
        log.warning('nemotron: model list failed (%s), trying the usual names', e); ms = []
    _MODELS.extend(ms or PREF)
    return list(_MODELS)


def ask(messages, max_tokens=4000, think=True, timeout=240, tries=2):
    """One chat call, trying the models best first. Returns (answer text without the reasoning, model) or ('', '')."""
    if not _key(): return '', ''
    for m in models():
        kw = True
        for a in range(tries + 1):
            body = {'model': m, 'messages': messages, 'max_tokens': max_tokens, 'temperature': 0.6 if think else 0.2, 'top_p': 0.95}
            if kw: body['chat_template_kwargs'] = {'enable_thinking': bool(think)}
            try:
                j = _req('/chat/completions', body, timeout)
                msg = (j.get('choices') or [{}])[0].get('message') or {}
                txt = re.sub(r'<think>.*?</think>', '', str(msg.get('content') or ''), flags=re.S).strip()
                if txt:
                    u = j.get('usage') or {}
                    log.info('nemotron: %s answered (%s in / %s out tokens)', m, u.get('prompt_tokens'), u.get('completion_tokens'))
                    return txt, m
                log.warning('nemotron: %s gave an empty answer (finish %s, reasoning %d chars)', m, (j.get('choices') or [{}])[0].get('finish_reason'),
                            len(str(msg.get('reasoning_content') or msg.get('reasoning') or '')))
                if think and kw: think = False   # the reasoning used up the answer room: ask again with thinking off
            except urllib.error.HTTPError as e:
                log.warning('nemotron: %s HTTP %s %s', m, e.code, e.read()[:200])
                if e.code == 400 and kw: kw = False; continue   # model without the thinking switch: same call without it
                if e.code in (400, 401, 403, 404, 410, 422): break   # this model can't take the call (or the key can't): next model
                time.sleep(20 * (a + 1))
            except Exception as e:
                log.warning('nemotron: %s failed: %s', m, e); time.sleep(10)
    return '', ''


def _json(txt):
    s = txt[txt.find('{'): txt.rfind('}') + 1] if '{' in txt else ''
    try: return json.loads(s)
    except Exception:
        try: return json.loads(re.sub(r',\s*([}\]])', r'\1', s))
        except Exception: return None


# ───────────────────────── the stocks it reads: the app's lists + every paper portfolio ─────────────────────────
def _csv(n):
    p = core.paper_path(n)
    return pd.read_csv(p, dtype={'symbol': str}) if os.path.exists(p) else pd.DataFrame(columns=['symbol'])


def universe():
    """{symbol: set of where it is (for the app only; NOT sent to the model)}, paper holdings first."""
    on = {}
    add = lambda s, w: on.setdefault(str(s).strip().upper(), set()).add(w)
    for f in sorted(glob.glob(core.paper_path('holdings_*.json'))):
        pid = os.path.basename(f)[9:-5]
        try: u = json.load(open(f)).get('units') or {}
        except Exception: continue
        for s in u:
            if s != 'GOLDBEES': add(s, 'paper ' + pid)
    W = _csv('watch150.csv')
    for s in W.get('symbol', []): add(s, 'Top 150')
    S = _csv('strong_list.csv')
    for s in S[S.get('status', pd.Series(dtype=str)).astype(str) == 'STRONG'].get('symbol', []): add(s, '💎 Strong')
    G = _csv('growth_list.csv')
    if 'rs' in G: G = G.sort_values('rs', ascending=False)
    for s in G.get('symbol', pd.Series(dtype=str)).head(80): add(s, '🌱 Growth')
    V = _csv('verdicts.csv')
    for s in V[V.get('verdict', pd.Series(dtype=str)).astype(str) == 'BUY'].get('symbol', []): add(s, '⚖️ BUY verdict')
    I = _csv('improving.csv')
    for s in I[I.get('level', pd.Series(dtype=str)).astype(str) == 'STRONG'].get('symbol', []): add(s, '↗ Improving')
    for s in _csv('candidates.csv').get('symbol', pd.Series(dtype=str)).head(40): add(s, 'next in line')
    return on


def table(on):
    """Compact pipe table of the app's own numbers, one line per stock; returns (text, {symbol: close}, date)."""
    B = _csv('universe_board.csv').drop_duplicates('symbol').set_index('symbol')
    F = _csv('fund_app.csv').drop_duplicates('symbol').set_index('symbol')
    Q = _csv('quality_score.csv').drop_duplicates('symbol').set_index('symbol')
    V = _csv('verdicts.csv').drop_duplicates('symbol').set_index('symbol')
    date = str(B['date'].dropna().max()) if 'date' in B and B['date'].notna().any() else str(dt.date.today())
    g = lambda D, s, k: D.at[s, k] if s in D.index and k in D.columns and pd.notna(D.at[s, k]) else ''
    def n(x, d=0):
        try: return f'{float(x):.{d}f}'
        except Exception: return ''
    syms = sorted([s for s in on if s in B.index][:MAX_UNIVERSE])   # A-Z, so the order gives nothing away
    cols = ['sym', 'sector', 'mcap_cr', 'pe', 'roce', 'de', 'eps_ttm_g%', 'q_sales_g%', 'q_profit_g%', 'sales_3y%', 'profit_3y%', 'cash/profit',
            'promoter_chg', 'quality_0-100', 'rs_1-99', 'ret_1m%', 'ret_5m%', 'vs_200dma%', 'off_52w_high%', 'trades_cr_day', 'verdict']
    lines, px = ['|'.join(cols)], {}
    for s in syms:
        px[s] = g(B, s, 'close')
        lines.append('|'.join([s, str(g(F, s, 'ind_broad'))[:22], n(g(F, s, 'mcap')), n(g(F, s, 'pe')), n(g(F, s, 'roce')), n(g(F, s, 'de'), 2),
                               n(g(F, s, 'eps_g')), n(g(F, s, 'qs_g')), n(g(F, s, 'qp_g')), n(g(F, s, 'sg3')), n(g(F, s, 'pg3')), n(g(F, s, 'cfo_np'), 2),
                               n(g(F, s, 'prom_chg'), 1), n(g(Q, s, 'score')), n(g(B, s, 'rs')), n(g(B, s, 'r30')), n(g(B, s, 'r100')),
                               n(g(B, s, 'vs200')), n(g(B, s, 'off_high')), n(g(B, s, 'cr_day')), str(g(V, s, 'verdict'))]))
    return '\n'.join(lines), px, date


SYSTEM = ('You are a careful Indian equity analyst. You rank NSE stocks for a disciplined investor who holds for 3-6 months. '
          'Use ONLY the numbers in the table you are given. Do not use any memory of prices, news, results or events after the table date, '
          'and do not invent numbers. Blank means unknown. Reply with JSON only.')

def prompt(tab, date):
    return (f'Data as of the NSE close on {date}. Columns: sector; market cap in Rs crore; P/E; ROCE %; debt/equity; TTM EPS growth %; '
            'latest quarter sales and profit growth % (year on year); 3-year sales and profit growth %; operating cash flow / net profit; '
            'promoter holding change last quarter (points); business quality score 0-100 (about 40 checks); RS rating 1-99 (price strength vs all NSE '
            'stocks); return over ~1 month and ~5 months %; % above (+) or below (-) the 200-day average; % below the 52-week high; average daily traded '
            'value Rs crore; the app\'s rule-based verdict.\n\n'
            f'{tab}\n\n'
            f'Pick the {N_PICKS} stocks from this table you would most want to own now, ranked 1 (best) to {N_PICKS}. Weigh business quality, growth, '
            'valuation versus growth, balance sheet and the price trend together; avoid stocks with poor cash conversion, rising debt, promoter selling '
            'or a broken trend unless the rest is outstanding. Spread across sectors where quality allows. '
            'For each pick give one short reason (at most 18 words) that cites the numbers.\n'
            'Return exactly: {"picks":[{"rank":1,"symbol":"SYMBOL","why":"..."}]}')


def _last_date():
    if not os.path.exists(VIEW): return None
    try: return pd.to_datetime(pd.read_csv(VIEW, dtype=str)['date'].max())
    except Exception: return None


def log_picks():
    """Append the latest view to picks_log.csv once (same date + list is never written twice; rows are never edited)."""
    if not os.path.exists(VIEW): return 0
    V = pd.read_csv(VIEW, dtype=str).fillna('')
    if not len(V): return 0
    d = V['date'].iloc[0]
    old = pd.read_csv(PICKS, dtype=str) if os.path.exists(PICKS) else pd.DataFrame(columns=PCOLS)
    if ((old.get('signal_date') == d) & (old.get('list') == LIST)).any(): return 0
    now = pd.Timestamp.now(tz='Asia/Kolkata').strftime('%Y-%m-%d %H:%M')
    rows = pd.DataFrame([[d, LIST, r['rank'], r['symbol'], r['price'], '', now] for _, r in V.iterrows()], columns=PCOLS)
    rows.to_csv(PICKS, mode='a', header=not os.path.exists(PICKS), index=False)
    log.info('nemotron: +%d rows in picks_log.csv (%s)', len(rows), d)
    return len(rows)


def run(force=False):
    if not _key(): log.info('nemotron view: no NVIDIA_API_KEY, skipped'); return False
    on = universe(); tab, px, date = table(on)
    last = _last_date()
    if not force and last is not None and pd.Timestamp(date) - last < pd.Timedelta(days=6):
        log.info('nemotron view: last ranking %s is under a week old, skipped (weekly at most)', last.date()); return False
    log.info('nemotron view: %d stocks in the prompt (%d chars), data date %s', len(px), len(tab), date)
    txt, model = ask([{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': prompt(tab, date)}], max_tokens=6000, think=False, timeout=300)
    j = _json(txt) if txt else None
    picks, seen = [], set()
    for p in (j or {}).get('picks', []) if isinstance(j, dict) else []:
        s = str(p.get('symbol', '')).strip().upper()
        if s in px and s not in seen:
            seen.add(s); picks.append((s, re.sub(r'\s+', ' ', str(p.get('why', ''))).strip()[:200]))
    if len(picks) < 20:
        log.error('nemotron view: only %d usable picks (answer %d chars), nothing saved', len(picks), len(txt or '')); return False
    picks = picks[:N_PICKS]
    out = pd.DataFrame([{'date': date, 'rank': i + 1, 'symbol': s, 'why': w, 'price': px.get(s, ''), 'model': model,
                         'on': ' · '.join(sorted(on.get(s, [])))} for i, (s, w) in enumerate(picks)])
    out.to_csv(VIEW, index=False)
    log.info('nemotron view: %d picks by %s → %s', len(out), model, VIEW)
    log_picks()
    try:
        import outputs
        c = core.cfg()
        outputs.sheet(c, list(out.columns), out.fillna('').values.tolist(),
                      [f'🤖 NEMOTRON VIEW — {date}: NVIDIA Nemotron\'s own top {len(out)} from the stocks on the app\'s lists and paper portfolios ({model}).',
                       'SECOND OPINION ONLY: not part of any buy/sell rule. Each ranking is logged as "NEMOTRON 30" in 🧾 PICKS LOG and followed in 📊 COHORTS vs NIFTY 500, MID 10 and MID 30.'],
                      tab='🤖 NEMOTRON VIEW')
    except Exception as e: log.warning('nemotron view: sheet tab not written: %s', e)
    return True


def main():
    c = core.cfg(); core.setup_logging(c, 'nemotron')
    a = sys.argv[1:]
    if '--ping' in a:
        print('models:', models()); t, m = ask([{'role': 'user', 'content': 'Reply with the single word OK.'}], max_tokens=50, think=False, timeout=60); print(m, repr(t)); return
    if '--log' in a: log_picks(); return
    run(force='--force' in a)


if __name__ == '__main__':
    main()
