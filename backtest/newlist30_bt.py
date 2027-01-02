"""🆕 NEW LISTINGS 30 and the weekly refresh (PARESH 1 Jan 2027: "new listings doesn't get updated automatically. get new paper
new listings 30 too"). Same prices, scores, exits, tax and costs as newlist_bt.py (its set-up code is run as it is). Compared:
  how often the list is refreshed: once a month (live NEW LISTINGS 10 until now) or at every week's last close, traded at the next close.
    Weekly leaves a holding alone while it is within 25% of its share, and does not buy a stock whose weekly SuperTrend is down.
  how many: 10 stocks (1/10 each, empty slots in cash) or up to 30 (equal shares, never above 10% each), with a floor of 10, 5 or 3 Cr a day.
Written down before the run: the paper books go weekly unless weekly is more than 2 points a year worse than monthly in BOTH halves."""
import os, inspect
HERE = os.path.dirname(os.path.abspath(__file__))
__file__ = os.path.join(HERE, 'newlist_bt.py')
exec(open(__file__).read().split('mk = pd.Series(range(nD), index=dates)')[0])

S_TRIM, S_BUY, S_W = 'if cur > goal * 1.02 and j in pos:', 'if goal > cur * 1.02 + 1:', 'w = ex_ / N'
assert src.count(S_TRIM) == src.count(S_BUY) == src.count(S_W) == 1
def sim_for(weekly, n):
    s = src
    if weekly: s = s.replace(S_TRIM, 'if cur > goal * 1.25 and j in pos:').replace(S_BUY, 'if goal > cur * (1.25 if j in pos else 1.02) + 1:')
    if n > 10: s = s.replace(S_W, 'w = ex_ / max(len(target), 10)')
    g = dict(sb.__dict__); g.update(GROW=GROW, STDOWN=STDOWN); exec(s, g); return g['simulate']

mk = pd.Series(range(nD), index=dates)
week_no = np.searchsorted(last_day.to_numpy(), np.arange(nD)); UPD = np.vstack([np.ones((1, nS), bool), up])   # last finished week's state
state_up = lambda d: UPD[week_no[d] + 1] if d == last_day.iloc[week_no[d]] else UPD[week_no[d]]
def sig_days(weekly, k):
    if not weekly: return set(int(v) for v in mk.groupby([dates.year, dates.month]).nth(sb.OFFSETS[k]).values) | chg
    return set(int(max(0, x - k)) for x in last_day) | chg          # 4 versions: the week's last day, and 1, 2 or 3 days earlier
Cx = A.to_numpy(); Ox = O.to_numpy(); Hx = H.to_numpy(); Lx = Lo.to_numpy(); sb.TRADE_FROM = pd.Timestamp('2015-01-01')
lo_d = int(np.searchsorted(dates.values, np.datetime64('2014-12-15')))
VARS = [(10, 10, False), (10, 10, True), (30, 10, False), (30, 10, True), (30, 5, False), (30, 5, True), (30, 3, False), (30, 3, True)]
CACHE = {}; rows = []; navs = {}
for n, fl, weekly in VARS:
    FLOOR = fl * 1e7; key = f"NEW {n}, ₹{fl} Cr/day, {'weekly' if weekly else 'monthly'}"; nl = []; cnt = []
    for k in range(4):
        SG = {d for d in sig_days(weekly, k) if d >= lo_d}; RKK = {}
        for d in SG:
            if (fl, d) not in CACHE: CACHE[(fl, d)] = ranks(d, 21, False)
            u = state_up(d); RKK[d] = [j for j in CACHE[(fl, d)] if u[j]] if weekly else CACHE[(fl, d)]; cnt.append(min(n, len(RKK[d])))
        nav, tr, _, _ = sim_for(weekly, n)(dates, Cx, Ox, Hx, Lx, None, RKK, e, SG, n, ('trail', .20), False, True, cash_rate=0.06)
        st, _ = sb.stats(nav); nl.append(nav / nav.iloc[0]); rows.append(dict(book=key, **st, win=np.mean(np.array(tr) > 0), n=len(tr), held=np.mean(cnt)))
    navs[key] = pd.concat(nl, axis=1).mean(axis=1); sb.log('sim', key, f'{time.time()-t0:.0f}s')
S = pd.DataFrame(rows).groupby('book', sort=False).agg(cagr=('cagr', 'mean'), cmin=('cagr', 'min'), a=('cagr_2015_20', 'mean'), b=('cagr_2021_now', 'mean'),
    dd=('maxdd', 'mean'), ddw=('maxdd', 'min'), wy=('worst_year', 'mean'), win=('win', 'mean'), n=('n', 'mean'), held=('held', 'mean')).reset_index()
p = lambda x: '' if pd.isna(x) else f'{100*x:.1f}'
bench = I['NIFTY500'].dropna(); bst, _ = sb.stats(bench[bench.index >= sb.TRADE_FROM])
L = [f'# 🆕 NEW LISTINGS 10 and 30: monthly or weekly refresh ({sb.TRADE_FROM.date()} to {dates[-1].date()}; after tax and costs, avg of 4 start days)', '',
     f"NIFTY 500: {p(bst['cagr'])}%/yr, worst fall {p(bst['maxdd'])}%", '',
     '| Book | %/yr | worst start | 2015-20 | 2021-now | worst fall avg / worst | worst year | win rate | trades | avg stocks that pass |', '|---|---|---|---|---|---|---|---|---|---|']
L += [f'| {r.book} | {p(r.cagr)} | {p(r.cmin)} | {p(r.a)} | {p(r.b)} | {p(r.dd)} / {p(r.ddw)} | {p(r.wy)} | {p(r.win)} | {r.n:.0f} | {r.held:.1f} |' for r in S.itertuples()]
L += ['', 'NSE listings only: BSE-only listings like NSE Ltd have no long price history here.']
open(os.path.join(sb.RES, 'newlist30_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
