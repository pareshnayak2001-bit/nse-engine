#!/usr/bin/env python3
"""🔍 Deep data for one stock, on request from the live app (11 Dec 2026; info only, no portfolio rule changes).

The app's 🔍 Analyse button starts the "Deep data for a stock" workflow (deep.yml) with a symbol when it has no fresh
file for that stock. This script then, for each symbol:
  1. reads the public Screener page fresh (consolidated, else standalone) and parses it with fund_app.parse(): the usual
     ratios plus the deep checks (debt and its change, free cash flow by year, working-capital days, margins, share count growth,
     sales/profit history by quarter or half-year);
  2. lists the stock's NSE filings of the last 12 months that matter for a verdict (results, fund raising / preferential issue /
     warrants / QIP / rights, allotments, orders, acquisitions, credit ratings, transcripts, presentations), with links;
  3. if the stock has no 🎙 earnings-call summary yet (state/guidance.csv), reads its newest transcript with Gemini
     (GEMINI_API_KEY, free tier; one call) and adds the row;
  4. writes state/deep/<SYMBOL>.json and adds the symbol to state/deep_watch.txt, so the evening run keeps its
     fundamentals fresh in state/fund_app.csv from then on.
Usage: python deep.py SYMBOL [SYMBOL ...]
"""
import os, re, sys, json, time, datetime as dt
import pandas as pd
import core, fund_app

DIR = os.path.join(core.HERE, 'state', 'deep')
WATCH = os.path.join(core.HERE, 'state', 'deep_watch.txt')
KEEP = re.compile(r'financial result|outcome of board|preferential|warrant|qip|qualified institution|rights issue|allotment|fund rais|'
                  r'raising of funds|private placement|acquisition|amalgamation|merger|order|contract|credit rating|transcript|investor presentation|'
                  r'analyst|buyback|bonus|split|pledge|resignation|auditor|default', re.I)

def announcements(sym, days=365):
    try:
        from alerts import NSE
        n = NSE()
    except Exception as e:
        core.log.warning('deep: NSE session failed: %s', e); return []
    F = lambda d: d.strftime('%d-%m-%Y'); today = dt.date.today(); out = []
    j = n.get('corporate-announcements', index='equities', symbol=sym, from_date=F(today - dt.timedelta(days=days)), to_date=F(today))
    rows = j if isinstance(j, list) else (j or {}).get('data', []) if isinstance(j, dict) else []
    for r in rows:
        subj = re.sub(r'\s+', ' ', f"{r.get('desc', '')}: {r.get('attchmntText', '')}").strip(' :')
        if not KEEP.search(subj): continue
        d = pd.to_datetime(r.get('an_dt') or r.get('sort_date') or r.get('dt'), errors='coerce', dayfirst=True)
        out.append({'d': d.strftime('%Y-%m-%d') if pd.notna(d) else '', 's': subj[:260], 'u': str(r.get('attchmntFile') or '')})
    out.sort(key=lambda x: x['d'], reverse=True)
    return out[:25]

def concall(c, sym):
    """Add a 🎙 guidance row for sym if it has none (one Gemini call). Returns the row (dict) or None."""
    import guidance as G
    old = pd.read_csv(G.OUT, dtype=str).fillna('') if os.path.exists(G.OUT) else pd.DataFrame(columns=G.COLS)
    have = old[old['symbol'] == sym]
    if len(have): return have.iloc[0].to_dict()
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: return None
    src = None
    try:
        sc = G.screener_concall(c, sym)
        if sc and sc[1]: src = (G.month_of(sc[0]), sc[1], 'transcript', sc[0])
        n = G.nse_api_transcript(sym)
        if n and (src is None or src[0] is None or n[0].date() >= src[0] - dt.timedelta(days=31)): src = (n[0].date(), n[1], 'transcript', n[0].strftime('%b %Y'))
        if src is None and sc and sc[2]: src = (G.month_of(sc[0]), sc[2], 'presentation', sc[0])
    except Exception as e:
        core.log.warning('deep %s: concall lookup failed %s', sym, e)
    if src is None or (src[0] and src[0] < dt.date.today() - dt.timedelta(days=270)): return None
    text = G.pdf_text(src[1])
    if len(text) < 1500: return None
    r = G.gemini(key, G._models(key), sym, src[1], text, src[2])
    if not r: return None
    if not r.get('call'): r['call'] = src[3]
    row = {'symbol': sym, 'kind': src[2], 'source': src[1], 'via': 'nse' if 'nseindia' in src[1] else 'bse' if 'bseindia' in src[1] else 'web',
           'at': dt.datetime.now().isoformat(timespec='minutes'), **r}
    N = pd.concat([old, pd.DataFrame([row], columns=G.COLS)], ignore_index=True)[G.COLS]
    N.sort_values('symbol').to_csv(G.OUT, index=False)
    return {k: row.get(k, '') for k in G.COLS}

def one(c, sym):
    sym = re.sub(r'[^A-Z0-9&_-]', '', sym.upper())[:20]
    if not sym: return None
    page = core._screener_page(c, sym, max_age_days=1)
    f = fund_app.parse(page) if page else {}
    if f: f['excel'] = fund_app.excellent(f); f = {k: round(v, 2) if isinstance(v, float) else v for k, v in f.items()}
    cons = 'View Standalone' in page or 'Consolidated Figures' in page
    out = {'symbol': sym, 'at': dt.datetime.now().isoformat(timespec='minutes'),
           'screener': f'https://www.screener.in/company/{sym}/' + ('consolidated/' if cons else ''), 'f': f,
           'ann': announcements(sym)}
    try: out['guidance'] = concall(c, sym)
    except Exception as e: core.log.warning('deep %s: guidance failed %s', sym, e); out['guidance'] = None
    if not f: out['error'] = 'Screener page not found or unreadable (BSE-only or a new listing?).'
    os.makedirs(DIR, exist_ok=True)
    json.dump(out, open(os.path.join(DIR, sym + '.json'), 'w'), ensure_ascii=False, indent=0, default=lambda x: None)
    w = [s for s in (open(WATCH).read().split() if os.path.exists(WATCH) else []) if s != sym]
    open(WATCH, 'w').write('\n'.join(([sym] + w)[:300]) + '\n')
    core.log.info('deep %s: %d fundamentals, %d filings, guidance %s', sym, len(f), len(out['ann']), 'yes' if out['guidance'] else 'no')
    return out

def main():
    c = core.cfg(); core.setup_logging(c, 'deep')
    os.makedirs(os.path.join(c['data']['path'], 'screener'), exist_ok=True)
    for s in sys.argv[1:][:5]:
        try: one(c, s)
        except Exception as e: core.log.warning('deep %s failed: %s', s, e)

if __name__ == '__main__':
    main()
