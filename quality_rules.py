"""Quality-list rules (backtested 29 Nov 2026 in backtest/quality_bt.py). One Screener company page -> one verdict per fiscal year,
using that year and the 4 before it (only results already published: fiscal year-end + 92 days).
STRICT: profit > 0 every year, profit fell in at most 1 year, 3-yr avg ROCE (ROE for banks/NBFCs) >= 15%, debt/equity <= 0.5,
        3-yr profit growth >= 8%/yr, 3-yr sales growth >= 5%/yr, operating cash flow >= 70% of profit (3 yrs).
BROAD:  profit > 0 every year, ROCE >= 12%, debt/equity <= 1.0, profit and sales growth > 0, cash flow >= 50% of profit."""
import re
import numpy as np, pandas as pd
import core

def yearly(html):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, 'lxml')
    pl, bs, cf, ra = (core._table(s, k) for k in ['profit-loss', 'balance-sheet', 'cash-flow', 'ratios'])
    if pl is None or pl.empty: return None, False
    cols_ = list(pl.columns)
    bank = core._row(pl, cols_, 'Revenue').notna().any() and not core._row(pl, cols_, 'Sales').notna().any()
    m = re.search(r'title="Broad Sector">([^<]*)<', html)
    fin = bool(bank or (m and m.group(1).strip() == 'Financial Services'))
    d = pd.DataFrame({'sales': core._row(pl, cols_, 'Sales', 'Revenue'), 'np': core._row(pl, cols_, 'Net Profit'),
                      'eqcap': core._row(bs, cols_, 'Equity Capital'), 'reserves': core._row(bs, cols_, 'Reserves'),
                      'borrow': core._row(bs, cols_, 'Borrowings', 'Borrowing'), 'cfo': core._row(cf, cols_, 'Cash from Operating'),
                      'roce': core._row(ra, cols_, 'ROCE')})
    d['avail'] = [pd.Timestamp(int(k[-4:]), core.MON[k[:3]], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=92) for k in cols_]
    d['fy'] = cols_
    d = d.dropna(subset=['np']).sort_values('avail').reset_index(drop=True)
    eq = d['eqcap'] + d['reserves']
    d['roe'] = 100 * d['np'] / ((eq + eq.shift(1).fillna(eq)) / 2)
    d['de'] = (d['borrow'].fillna(0) / eq).where(eq > 0, 9.9)
    return d, fin

def _cagr(x, k):
    a, b = x.iloc[-1], x.iloc[-1 - k]
    return (a / b) ** (1 / k) - 1 if (a > 0 and b > 0) else np.nan

def judge(d, fin):
    out = []
    for i in range(len(d)):
        h = d.iloc[max(0, i - 4): i + 1]
        if len(h) < 3: continue
        k = min(3, len(h) - 1)
        roce3 = (h['roe'] if fin else h['roce'].fillna(h['roe'])).iloc[-3:].mean()
        npg, slg = _cagr(h['np'], k), _cagr(h['sales'], k)
        falls = int((h['np'].diff().iloc[1:] < 0).sum()); prof = bool((h['np'] > 0).all())
        de = np.nan if fin else float(h['de'].iloc[-1])
        cf3 = h['cfo'].iloc[-3:]; np3 = h['np'].iloc[-3:]
        cfr = np.nan if (fin or cf3.isna().all() or np3.sum() <= 0) else cf3.sum() / np3.sum()
        f = lambda v, lo: (not pd.isna(v)) and v >= lo
        okde = lambda lim: fin or (not pd.isna(de) and de <= lim)
        okcf = lambda lim: fin or pd.isna(cfr) or cfr >= lim
        strict = prof and falls <= 1 and f(roce3, 15) and okde(0.5) and f(npg, 0.08) and f(slg, 0.05) and okcf(0.7)
        broad = prof and f(roce3, 12) and okde(1.0) and f(npg, 1e-9) and f(slg, 1e-9) and okcf(0.5)
        out.append({'avail': h['avail'].iloc[-1], 'fy': h['fy'].iloc[-1], 'strict': strict, 'broad': broad, 'roce3': roce3, 'de': de,
                    'np_cagr3': npg, 'sales_cagr3': slg, 'profit_falls': falls, 'all_profit': prof, 'cfo_np': cfr, 'fin': fin})
    return out

def latest(html, asof):
    d, fin = yearly(html)
    if d is None: return None
    r = [x for x in judge(d, fin) if x['avail'] <= pd.Timestamp(asof)]
    return r[-1] if r else None
