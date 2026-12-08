"""Free daily mutual-fund NAVs for the live app's 💰 Wealth page (PARESH, 9 Dec 2026).

Downloads AMFI's public NAVAll.txt (every scheme's latest NAV, both ISINs) and writes a compact
state/mf_nav.json that the app reads from raw.githubusercontent.com (allowed by its CSP).
The app matches a CAS statement's ISINs to AMFI codes with it, and values each fund at the latest NAV.
No personal data here: it is the public list of all schemes. Runs in collector.yml (every 3 hours).
"""
import datetime as dt, json, os, re, sys, urllib.request

URLS = ['https://portal.amfiindia.com/spages/NAVAll.txt', 'https://www.amfiindia.com/spages/NAVAll.txt']
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'state', 'mf_nav.json')


def fetch():
    last = None
    for u in URLS:
        for _ in range(3):
            try:
                req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (nse-engine)'})
                t = urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
                if t.count(';') > 10000:
                    return t
            except Exception as e:      # noqa: BLE001
                last = e
    raise RuntimeError(f'AMFI NAVAll not reachable: {last}')


def short_cat(h):
    m = re.search(r'\((.*)\)', h)
    s = (m.group(1) if m else h).strip()
    return re.sub(r'\s+', ' ', s.replace(' Scheme - ', ': ').replace(' Scheme', ''))[:60]


def parse(t, keep_days=45):
    cats, rows, cat = [], [], ''
    newest = None
    for ln in t.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        p = ln.split(';')
        if len(p) < 6:
            if 'Schemes' in ln and '(' in ln:
                cat = short_cat(ln)
            continue
        p = [x.strip() for x in p]          # 2026 layout: code;isin1;isin2;name;plan;option;nav;date (older: no plan/option)
        code, i1, i2, nav, d = p[0], p[1], p[2], p[-2], p[-1]
        name = ' - '.join(x for x in p[3:-2] if x and x != '-')
        if not code.isdigit():
            continue
        try:
            nv = float(nav)
            dd = dt.datetime.strptime(d, '%d-%b-%Y').date()
        except ValueError:
            continue
        newest = max(newest or dd, dd)
        if cat not in cats:
            cats.append(cat)
        rows.append((int(code), nv, dd, i1 if re.match(r'^IN[0-9A-Z]{10}$', i1) else '', i2 if re.match(r'^IN[0-9A-Z]{10}$', i2) else '', name, cats.index(cat)))
    if not rows:
        raise RuntimeError('no rows parsed')
    cut = newest - dt.timedelta(days=keep_days)
    f = [[c, round(nv, 4), dd.isoformat(), i1, i2, name, ci] for c, nv, dd, i1, i2, name, ci in rows if dd >= cut]
    return {'asof': newest.isoformat(), 'cols': ['code', 'nav', 'date', 'isin1', 'isin2', 'name', 'cat'], 'cats': cats, 'f': f}


def main():
    try:
        j = parse(fetch())
    except Exception as e:      # noqa: BLE001
        print('mf_nav: skipped:', e)
        return 0
    old = None
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT))
        except Exception:      # noqa: BLE001
            pass
    if old and old.get('f') == j['f']:
        print('mf_nav: unchanged', j['asof'])
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w') as fh:
        json.dump(j, fh, separators=(',', ':'), ensure_ascii=False)
    print(f"mf_nav: {len(j['f'])} schemes, newest NAV {j['asof']}, {os.path.getsize(OUT) // 1024} KB")
    return 0


if __name__ == '__main__':
    sys.exit(main())
