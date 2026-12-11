#!/usr/bin/env python3
"""Two info-only watchlists (they never trade and never change the paper portfolios):
  0) 🆕 IPO TRACKER — every mainboard IPO of the last 12 months (issue price, listing gain, gain since, high, IPO-base breakout flag).
  1) 🔎 VCP BREAKOUTS — stocks that broke out of a tight base in the last 10 trading days and are still within 10%
     of the pivot. Backtest 2015-2026 (research_vcp*.py): this signal did NOT beat Calm Trend — for your own judgment only.
  2) 🏛 NSE LTD (BSE) — watches the BSE daily file for National Stock Exchange of India Ltd. Until it lists the tab says so;
     after listing every daily close/high/low/volume is saved to state/nse_ltd_bse.csv and shown in the tab."""
import os, io, datetime as dt, numpy as np, pandas as pd
import core, outputs

VCP_TAB, NSE_TAB, IPO_TAB = '🔎 VCP BREAKOUTS (info)', '🏛 NSE LTD (BSE)', '🆕 IPO TRACKER'
BASE, MAX_DEPTH, TIGHT, VOL_MULT, LOOKBACK, MAX_EXT = 60, 0.35, 0.12, 1.5, 10, 0.10

def links(sym):
    from urllib.parse import quote
    tv = 'https://www.tradingview.com/chart/?symbol=NSE:' + quote(sym.replace('&', '_').replace('-', '_'))
    sc = 'https://www.screener.in/company/' + quote(sym, safe='') + '/'
    return f'=HYPERLINK("{tv}","{sym}")', f'=HYPERLINK("{sc}","Screener")'

def vcp(c):
    A, TV = core.build_panel(c)
    Cf = A.ffill(limit=5)
    O = core.build_ohlv(c, cal_days=200)
    H = O['High'].reindex(columns=Cf.columns); L = O['Low'].reindex(columns=Cf.columns); Q = O['Volume'].reindex(columns=Cf.columns)
    idx = H.index; C = Cf.reindex(idx); H = H.fillna(C); L = L.fillna(C)
    S50 = Cf.rolling(50, min_periods=45).mean(); S150 = Cf.rolling(150, min_periods=135).mean(); S200 = Cf.rolling(200, min_periods=180).mean()
    hi52 = Cf.rolling(252, min_periods=200).max(); lo52 = Cf.rolling(252, min_periods=200).min()
    trend = ((Cf > S50) & (S50 > S150) & (S150 > S200) & (S200 > S200.shift(21)) & (Cf >= 1.25 * lo52) & (Cf >= 0.75 * hi52)).reindex(idx)
    adv = TV.rolling(20, min_periods=15).median().reindex(idx)
    q50 = Q.rolling(50, min_periods=40).mean().shift(1)
    pivot = H.rolling(BASE, min_periods=int(BASE * .8)).max().shift(1); blow = L.rolling(BASE, min_periods=int(BASE * .8)).min().shift(1)
    depth = (pivot - blow) / pivot
    right = (H.rolling(10).max().shift(1) - L.rolling(10).min().shift(1)) / pivot
    left = (H.shift(BASE // 2).rolling(BASE // 2).max() - L.shift(BASE // 2).rolling(BASE // 2).min()) / pivot
    dry = Q.rolling(10).mean().shift(1) < q50
    sig = ((C > pivot) & (C <= pivot * 1.07) & (Q >= VOL_MULT * q50) & trend & (depth <= MAX_DEPTH) & (right <= TIGHT)
           & (right < left) & dry & (adv >= 5e7) & (C >= 50)).fillna(False)
    t = idx[-1]; recent = idx[-LOOKBACK:]
    out = []
    for s in sig.columns[sig.loc[recent].any()]:
        d = sig.loc[recent, s]; bd = d[d].index[-1]
        pv = float(pivot.at[bd, s]); now = float(C.at[t, s])
        if not (pv * 0.97 <= now <= pv * (1 + MAX_EXT)): continue          # failed back into the base, or already ran away
        out.append(dict(sym=s, date=bd, pivot=pv, close=now, ext=now / pv - 1, vol=float(Q.at[bd, s] / q50.at[bd, s]),
                        depth=float(depth.at[bd, s]), days=int(len(idx[idx > bd])), adv=float(adv.at[t, s]) / 1e7))
    out.sort(key=lambda r: (r['days'], -r['vol']))
    hdr = ['Symbol (TradingView)', 'Screener', 'Breakout day', 'Days since', 'Pivot', 'Close', '% above pivot', 'Breakout vol x avg',
           'Base depth %', 'Rs Cr/day', 'EPS up 4 qtrs in a row', 'PE vs 5y median']
    rows = []
    for r in out[:40]:
        try: d = core.pe_eps_info(c, r['sym'])
        except Exception: d = {}
        pe = (f"{d['pe']:.0f} vs {d['pe_median5y']:.0f} ({(d['pe'] / d['pe_median5y'] - 1) * 100:+.0f}%)" if d.get('pe') and d.get('pe_median5y') else ('n/a' if d else ''))
        eps = d.get('eps_up4', '') + (f" ({d['eps_streak']})" if 'eps_streak' in d else '')
        rows.append([*links(r['sym']), str(r['date'].date()), r['days'], round(r['pivot'], 2), round(r['close'], 2), round(r['ext'] * 100, 1),
                     round(r['vol'], 1), round(r['depth'] * 100, 0), round(r['adv'], 0), eps, pe])
    lines = [f'VCP breakouts, last {LOOKBACK} trading days, still within -3%..+{int(MAX_EXT * 100)}% of the pivot. Data to {t.date()}. INFO ONLY — not a portfolio.',
             'Rules: uptrend (price > 50 > 150 > 200 DMA, 200 DMA rising), 60-day base <= 35% deep, last 10 days tight (<= 12%), volume dried up, '
             'breakout close above the base high on >= 1.5x average volume, liquidity >= Rs 5 Cr/day.',
             'Backtest 2015-2026 (all NSE incl. delisted): win rate ~30%, best version 8.6%/yr vs Calm Trend 17-21%/yr. Use a stop; most breakouts fail.',
             'Not investment advice.']
    core.log.info('VCP watchlist: %d breakouts', len(rows))
    outputs.sheet(c, hdr, rows, lines, tab=VCP_TAB)

def bse_file(d):
    url = f'https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{d:%Y%m%d}_F_0000.CSV'
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36',
                                               'Referer': 'https://www.bseindia.com/'})
    try: raw = urllib.request.urlopen(req, timeout=40).read()
    except Exception as e: core.log.info('BSE %s: %s', d, e); return None
    if not raw.startswith(b'TradDt'): return None                                    # holiday / not published: HTML page
    return pd.read_csv(io.BytesIO(raw), dtype=str)

def nse_ltd(c):
    p = core.paper_path('nse_ltd_bse.csv')
    hist = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame(columns=['date', 'symbol', 'scrip_code', 'open', 'high', 'low', 'close', 'volume', 'value_rs'])
    found, checked, miss = 0, None, 0
    flag = core.paper_path('nse_ltd_backfilled.txt')
    span = 6 if os.path.exists(flag) else 420                          # first run: go back to the listing day
    have = set(hist['date'].astype(str))
    for back in range(0, span):
        d = dt.date.today() - dt.timedelta(days=back)
        if d.weekday() >= 5: continue
        if str(d) in have: miss = 0; continue
        df = bse_file(d)
        if df is None: continue
        checked = checked or d
        if not df['FinInstrmNm'].fillna('').str.upper().str.contains('NATIONAL STOCK EXCHANGE').any():
            miss += 1
            if span > 6 and miss >= 15 and (found or len(hist)): break    # 15 trading files without it: before listing
            if span > 6 and miss >= 15 and back > 30: break
            continue
        miss = 0
        m = df[df['FinInstrmNm'].fillna('').str.upper().str.contains('NATIONAL STOCK EXCHANGE')]
        for _, r in m.iterrows():
            hist.loc[len(hist)] = [str(d), str(r['TckrSymb']).strip(), str(r['FinInstrmId']).strip(), r['OpnPric'], r['HghPric'], r['LwPric'], r['ClsPric'], r['TtlTradgVol'], r['TtlTrfVal']]
            found += 1
    if span > 6: open(flag, 'w').write(str(dt.date.today()))
    if found:
        hist = hist.drop_duplicates(['date', 'scrip_code']).sort_values('date'); hist.to_csv(p, index=False)
        try: outputs.telegram(c, f'🏛 National Stock Exchange of India is trading on BSE — {found} new day(s) saved. See tab {NSE_TAB}.', bot='news')
        except Exception: pass
    if len(hist):
        lines = [f'National Stock Exchange of India Ltd on BSE — {len(hist)} trading days saved (first {hist["date"].iloc[0]}).',
                 'It will be eligible for the momentum rules after about 12 months of trading history. Not investment advice.']
        rows = hist.iloc[::-1].values.tolist()
        outputs.sheet(c, list(hist.columns), rows, lines, tab=NSE_TAB)
        try: nse_chart(hist)
        except Exception as e: core.log.warning('NSE Ltd chart failed: %s', e)
    else:
        lines = [f'National Stock Exchange of India Ltd: not listed yet. Last BSE daily file checked: {checked or "none published in the last 6 days"} (checked {dt.date.today()}).',
                 'An exchange cannot list on itself, so it will list on BSE only. The engine checks every evening; when it appears, prices are saved here and Telegram is told.']
        outputs.sheet(c, ['status'], [['waiting for listing']], lines, tab=NSE_TAB)
    core.log.info('NSE Ltd watch: %d rows saved, %d new', len(hist), found)

def nse_chart(hist):
    """Daily candles + volume for NSE Ltd since its BSE listing -> state/chart_nseltd.png (shown in the daily email)."""
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    h = hist.copy(); h['date'] = pd.to_datetime(h['date'])
    for k in ('open', 'high', 'low', 'close', 'volume'): h[k] = h[k].astype(float)
    h = h.sort_values('date').reset_index(drop=True); x = np.arange(len(h))
    up = h['close'] >= h['open']; col = np.where(up, '#26a69a', '#ef5350')
    fig, (a, b) = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True, gridspec_kw={'height_ratios': [3, 1]})
    a.vlines(x, h['low'], h['high'], color=col, lw=1)
    a.bar(x, (h['close'] - h['open']).abs().clip(lower=h['close'] * 0.002), bottom=np.minimum(h['open'], h['close']), color=col, width=0.7)
    hi = h['close'].max(); a.axhline(hi, color='#999', ls=':', lw=1); a.axhline(h['close'].iloc[0], color='#bbb', ls='--', lw=0.8)
    if len(h) >= 20: a.plot(x, h['close'].rolling(20).mean(), color='#1e88e5', lw=1.2, label='20-day average')
    last = h.iloc[-1]
    a.set_title(f"National Stock Exchange of India Ltd (BSE: NSE) · daily since listing · close ₹{last['close']:,.2f} on {last['date']:%d %b} "
                f"({(last['close'] / h['close'].iloc[0] - 1) * 100:+.0f}% vs listing-day close, {(last['close'] / hi - 1) * 100:+.1f}% from high)", fontsize=10)
    a.grid(alpha=.25); a.legend(loc='upper left', fontsize=8)
    b.bar(x, h['volume'] / 1e6, color=col, width=0.7); b.set_ylabel('Volume (mn)', fontsize=8); b.grid(alpha=.25)
    step = max(1, len(h) // 10); b.set_xticks(x[::step]); b.set_xticklabels([d.strftime('%d %b') for d in h['date'][::step]], fontsize=8)
    fig.tight_layout(); fig.savefig(core.paper_path('chart_nseltd.png'), dpi=90); plt.close(fig)

def ipo(c, days=365):
    """Every mainboard stock that started trading on NSE in the last `days` days (first appearance in the bhavcopy;
    symbol renames excluded). On the listing day NSE's 'previous close' is the IPO issue price."""
    import glob
    files = sorted(glob.glob(os.path.join(c['data']['path'], 'raw', '*.csv.gz')))
    L = pd.concat([pd.read_csv(f, usecols=lambda k: k in ('date', 'SYMBOL', 'CLOSE', 'PREVCLOSE', 'TOTTRDVAL', 'HIGH'), parse_dates=['date']) for f in files], ignore_index=True)
    sc = core.symbol_changes(c); renamed = set(sc['new']) | set(sc['old'])
    first = L.groupby('SYMBOL')['date'].min()
    start = L['date'].min() + pd.Timedelta(days=20)                    # anything seen in the first weeks of the window is old
    cut = pd.Timestamp(dt.date.today() - dt.timedelta(days=days))
    new = first[(first > start) & (first >= cut) & ~first.index.isin(renamed)]
    A, TV = core.build_panel(c); Cf = A.ffill(limit=5); t = Cf.index[-1]
    # 💪 strong new listing (11 Dec 2026, info only; the backtest of buying these early LOST to the 6-month rule):
    # above listing-day high, within 10% of high since listing, above its 50-day (or since-listing) average, >= Rs 10 Cr/day,
    # and return since day 5 in the top 20% of regular stocks' 6-month returns.
    try:
        okr = (A.notna().sum() >= 250) & (TV.tail(20).median() >= 1e8).reindex(A.columns).fillna(False) if len(Cf) > 127 else None
        r6 = (Cf.iloc[-1] / Cf.iloc[-127] - 1)[okr] if okr is not None else pd.Series(dtype=float)
        rs_cut = float(np.nanpercentile(r6.dropna(), 80)) if r6.notna().sum() > 50 else None
    except Exception as e: core.log.warning('IPO RS cut failed: %s', e); rs_cut = None
    def strong(px, list_hi, adv):
        try: return _strong(px, list_hi, adv)
        except Exception as e: core.log.warning('strong listing check failed: %s', e); return None, False
    def _strong(px, list_hi, adv):
        n = len(px)
        if rs_cut is None or n < 20 or not list_hi or not (adv and adv >= 10): return None, False
        now = float(px.iloc[-1]); ret = now / float(px.iloc[min(5, n - 21)]) - 1
        ok = now > list_hi and now >= 0.9 * float(px.max()) and now > float(px.tail(50).mean()) and ret >= rs_cut
        return round(ret * 100, 1), bool(ok)
    rows, recs = [], []
    for s, d0 in new.sort_values(ascending=False).items():
        r0 = L[(L['SYMBOL'] == s) & (L['date'] == d0)].iloc[0]
        if s not in Cf.columns or not (r0['TOTTRDVAL'] >= 2e8): continue         # real IPOs trade >= Rs 20 Cr on day 1 (drops SME migrations, relistings)
        px = Cf[s][Cf.index >= d0].dropna()
        if px.empty: continue
        k = float(px.iloc[0]) / float(r0['CLOSE']) if r0['CLOSE'] else 1.0      # split/bonus after listing
        issue = float(r0['PREVCLOSE']) * k if pd.notna(r0['PREVCLOSE']) and r0['PREVCLOSE'] > 0 else None
        now, hi = float(px.iloc[-1]), float(px.max()); n = len(px)
        new_hi = n >= 15 and now >= hi * 0.999 and float(px.iloc[:-1].max()) < now
        base_brk = n >= 20 and now > float(px.iloc[:min(n - 1, 10)].max())    # above the first-10-days high
        adv = float(TV[s].tail(20).median()) / 1e7 if s in TV else None
        flag = ('🚀 new post-listing high' if new_hi else ('📈 above first-10-day high' if base_brk else ('🔻 below issue price' if issue and now < issue else '')))
        kind = 'IPO' if issue and 0.4 <= float(px.iloc[0]) / issue <= 3 else 'listing (demerger/other?)'
        lh = float(r0['HIGH']) * k if 'HIGH' in r0 and pd.notna(r0['HIGH']) else None
        ret5, st = strong(px, lh, adv)
        rows.append([*links(s), kind, str(d0.date()), n, round(issue, 2) if issue else '—', round(float(px.iloc[0]), 2),
                     round((float(px.iloc[0]) / issue - 1) * 100, 1) if issue else '—', round(now, 2),
                     round((now / issue - 1) * 100, 1) if issue else '—', round(hi, 2), round((now / hi - 1) * 100, 1),
                     round(adv, 1) if adv and adv == adv else '—', flag])
        recs.append(dict(symbol=s, exch='NSE', kind=kind, listed=str(d0.date()), days=n, issue=round(issue, 2) if issue else None,
                         list_close=round(float(px.iloc[0]), 2), list_gain_pct=round((float(px.iloc[0]) / issue - 1) * 100, 1) if issue else None,
                         close=round(now, 2), gain_pct=round((now / issue - 1) * 100, 1) if issue else None, high=round(hi, 2),
                         from_high_pct=round((now / hi - 1) * 100, 1), cr_day=round(adv, 1) if adv and adv == adv else None, signal=flag,
                         list_high=round(lh, 2) if lh else None, ret_since_d5=ret5, rs_cut=round(rs_cut * 100, 1) if rs_cut is not None else None, strong=int(st)))
    # BSE-only listings we track (NSE Ltd)
    p = core.paper_path('nse_ltd_bse.csv')
    if os.path.exists(p):
        h = pd.read_csv(p).sort_values('date'); cl = h['close'].astype(float)
        if len(h):
            badv = h['value_rs'].astype(float).tail(20).median() / 1e7
            bret, bst = strong(cl.reset_index(drop=True), float(h['high'].astype(float).iloc[0]), badv)
            rows.insert(0, ['NSE (BSE only)', '=HYPERLINK("https://www.screener.in/company/NSE/","Screener")', 'IPO (BSE)', h['date'].iloc[0], len(h), '—',
                            round(cl.iloc[0], 2), '—', round(cl.iloc[-1], 2), '—', round(cl.max(), 2), round((cl.iloc[-1] / cl.max() - 1) * 100, 1),
                            round(h['value_rs'].astype(float).tail(20).median() / 1e7, 1), '🚀 new post-listing high' if cl.iloc[-1] >= cl.max() and len(h) >= 15 else ''])
            recs.insert(0, dict(symbol='NSE', exch='BSE', kind='IPO (BSE only)', listed=h['date'].iloc[0], days=len(h), issue=None, list_close=round(cl.iloc[0], 2),
                                list_gain_pct=None, close=round(cl.iloc[-1], 2), gain_pct=round((cl.iloc[-1] / cl.iloc[0] - 1) * 100, 1), high=round(cl.max(), 2),
                                from_high_pct=round((cl.iloc[-1] / cl.max() - 1) * 100, 1), cr_day=round(h['value_rs'].astype(float).tail(20).median() / 1e7, 1),
                                signal=rows[0][-1], date=h['date'].iloc[-1], list_high=round(float(h['high'].astype(float).iloc[0]), 2),
                                ret_since_d5=bret, rs_cut=round(rs_cut * 100, 1) if rs_cut is not None else None, strong=int(bst)))
    hdr = ['Symbol (TradingView)', 'Screener', 'Type', 'Listing day', 'Trading days', 'Issue price', 'Listing-day close', 'Listing gain %', 'Close',
           'Gain vs issue %', 'High since listing', '% from high', 'Rs Cr/day', 'Signal']
    lines = [f'IPO tracker — mainboard stocks that listed in the last {days} days (newest first). Data to {t.date()}. INFO ONLY — not a portfolio.',
             'Issue price = NSE\'s "previous close" on the listing day. "🚀 new post-listing high" = closing at its highest level since listing after 15+ days '
             '(the classic IPO-base breakout); "📈 above first-10-day high" = broke above its early range.',
             'SME IPOs are not included. Recent IPOs need ~12 months of history before the momentum portfolios can rank them. Not investment advice.']
    R = pd.DataFrame(recs); R['data_to'] = str(t.date()); R.to_csv(core.paper_path('ipo_tracker.csv'), index=False)
    core.log.info('IPO tracker: %d listings', len(rows))
    outputs.sheet(c, hdr, rows, lines, tab=IPO_TAB)

def main():
    c = core.cfg(); core.setup_logging(c, 'watchlists')
    for f in (vcp, nse_ltd, ipo):
        try: f(c)
        except Exception as e: core.log.error('%s failed: %s', f.__name__, e)

if __name__ == '__main__':
    main()
