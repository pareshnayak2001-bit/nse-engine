#!/usr/bin/env python3
"""🛒 EVERYDAY BRANDS for the live app (state/everyday_brands.csv). Info only: no portfolio rule uses it.

PARESH 10 Dec 2026: "stocks which we see every day" = listed companies behind brands an ordinary person sees or uses daily,
ranked strongest first in the app. "How will it be updated automatically?" (after LG Electronics India was missing):
 1 state/brands_seed.csv = the hand-made list (category, symbol, brand names). Edit it to add or remove by hand.
 2 Each evening, stocks the app scores (universe_board.csv, ~940) plus new NSE listings (ipo_tracker.csv) that are not in the
   seed and sit in a consumer-facing NSE sector (FMCG, consumer services/durables, autos, textiles, telecom, media, healthcare,
   financial services) or are new listings / unknown sector, go to Gemini in batches: "is this an everyday consumer brand in
   India, which brands, which category". Answers are cached in state/brands_ai.json (a "no" is asked again after 180 days),
   at most MAX_ASK stocks a night, so a new IPO like LGEINDIA is picked up within a day of reaching the board or the IPO list.
 3 Output = seed + Gemini "yes" stocks (src=auto, with the date found). Delisted symbols drop out automatically.
Without GEMINI_API_KEY the file is just the seed list.
"""
import os, re, json, csv, datetime as dt, urllib.request
import core

SEED, CACHE, OUT = core.paper_path('brands_seed.csv'), core.paper_path('brands_ai.json'), core.paper_path('everyday_brands.csv')
MAX_ASK, BATCH = int(os.environ.get('BRANDS_ASK', '160')), 40
CATS = ['Food & drinks', 'Home & personal care', 'Health', 'Home & paint', 'Clothes, shoes, jewellery', 'Shopping & online',
        'Phone, TV, travel', 'Cars & bikes', 'Fuel & gas', 'Money', 'Building']
CONSUMER = {'Fast Moving Consumer Goods', 'Consumer Services', 'Consumer Durables', 'Automobile and Auto Components', 'Textiles',
            'Telecommunication', 'Media Entertainment & Publication', 'Healthcare', 'Financial Services', 'Realty', 'Oil Gas & Consumable Fuels'}
PROMPT = ('You classify Indian listed companies for a retail investor. For each company below (NSE symbol | company name | NSE sector), '
          'answer whether an ORDINARY person in India sees, buys or uses its OWN consumer brand in daily life (shops, home, phone, '
          'travel, bank, fuel, food, clothes, medicines bought over the counter, etc.). Say false for B2B suppliers, contract '
          'manufacturers, industrial, chemical, IT services, NBFCs without a known retail brand, and companies whose brands are '
          'little known. Reply ONLY with JSON: {"SYMBOL": {"everyday": true/false, "brands": "up to 5 best-known brand or product '
          'names, comma separated, short", "cat": one of ' + json.dumps(CATS) + '}}.\n\n')


def read_csv(name):
    p = core.paper_path(name)
    if not os.path.exists(p): return []
    with open(p, newline='', encoding='utf-8') as f: return list(csv.DictReader(f))


def gemini(lines):
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key or not lines: return {}
    try:
        from news_email import gemini_models
        ms = gemini_models(key)
    except Exception: ms = ['gemini-flash-latest', 'gemini-flash-lite-latest']
    ms = [m for m in ms if 'lite' not in m] + [m for m in ms if 'lite' in m]   # the fuller model knows brands better; lite as backup
    body = json.dumps({'contents': [{'parts': [{'text': PROMPT + '\n'.join(lines)}]}],
                       'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1, 'maxOutputTokens': 8192}}).encode()
    for m in ms:
        try:
            r = urllib.request.urlopen(urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', data=body,
                                       headers={'Content-Type': 'application/json', 'x-goog-api-key': key}), timeout=90)
            return parse(json.loads(r.read())['candidates'][0]['content']['parts'][0]['text'])
        except Exception as e: core.log.warning('brands via %s failed: %s %s', m, type(e).__name__, str(e)[:100])
    return {}


def parse(t):
    j = json.loads(re.sub(r'^```(json)?|```$', '', t.strip()))
    out = {}
    for k, v in j.items():
        if not isinstance(v, dict): continue
        cat = v.get('cat') if v.get('cat') in CATS else 'Shopping & online'
        out[str(k).upper().strip()] = {'everyday': v.get('everyday') is True, 'brands': str(v.get('brands') or '')[:120], 'cat': cat}
    return out


def build(ask=gemini):
    today = str(dt.date.today())
    seed = [r for r in read_csv('brands_seed.csv') if r.get('symbol')]
    have = {r['symbol'] for r in seed}
    try: names = {k: v[1] for k, v in json.load(open(core.paper_path('nse_symbols.json'))).items()}
    except Exception: names = {}
    grp = {r['symbol']: r.get('grp', '') for r in read_csv('stock_groups.csv')}
    board = [r['symbol'] for r in read_csv('universe_board.csv')]
    ipos = [r['symbol'] for r in read_csv('ipo_tracker.csv') if r.get('exch') == 'NSE']
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    stale = lambda s: s not in cache or (not cache[s].get('everyday') and cache[s].get('checked', '') < str(dt.date.today() - dt.timedelta(days=180)))
    todo, seen = [], set()
    for s in ipos + board:   # new listings first
        if s in seen or s in have or not stale(s): continue
        seen.add(s)
        if s in ipos or grp.get(s, '') in CONSUMER or not grp.get(s): todo.append(s)
    todo = todo[:MAX_ASK]
    asked = 0
    for i in range(0, len(todo), BATCH):
        part = todo[i:i + BATCH]
        got = ask([f"{s} | {names.get(s, '')} | {grp.get(s, '') or 'new listing'}" for s in part])
        if not got: break
        for s in part:
            g = got.get(s)
            if g: cache[s] = {**g, 'checked': today, 'found': cache.get(s, {}).get('found') or (today if g['everyday'] else '')}
        asked += len(part)
    if asked: json.dump(cache, open(CACHE, 'w'), indent=0, ensure_ascii=False, sort_keys=True)
    live = set(board) | set(ipos) | set(names)
    rows = [{'cat': r['cat'], 'symbol': r['symbol'], 'brands': r['brands'], 'src': 'seed', 'found': ''} for r in seed if not names or r['symbol'] in live]
    for s, g in sorted(cache.items()):
        if g.get('everyday') and s not in have and (not names or s in live):
            rows.append({'cat': g['cat'], 'symbol': s, 'brands': g['brands'], 'src': 'auto', 'found': g.get('found', '')})
    with open(OUT, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['cat', 'symbol', 'brands', 'src', 'found']); w.writeheader(); w.writerows(rows)
    core.log.info('everyday brands: %d (%d seed, %d auto); asked Gemini about %d of %d candidates', len(rows),
                  sum(r['src'] == 'seed' for r in rows), sum(r['src'] == 'auto' for r in rows), asked, len(todo))
    return rows


if __name__ == '__main__':
    build()
