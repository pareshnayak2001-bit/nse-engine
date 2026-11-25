#!/usr/bin/env python3
"""Two info-only watchlists (they never trade and never change the paper portfolios):
  1) 🔎 VCP BREAKOUTS — stocks that broke out of a tight base in the last 10 trading days and are still within 10%
     of the pivot. Backtest 2015-2026 (research_vcp*.py): this signal did NOT beat Calm Trend — for your own judgment only.
  2) 🏛 NSE LTD (BSE) — watches the BSE daily file for National Stock Exchange of India Ltd. Until it lists the tab says so;
     after listing every daily close/high/low/volume is saved to state/nse_ltd_bse.csv and shown in the tab."""
import os, io, datetime as dt, numpy as np, pandas as pd
import core, outputs

VCP_TAB, NSE_TAB = '🔎 VCP BREAKOUTS (info)', '🏛 NSE LTD (BSE)'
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
        try: outputs.telegram(c, f'🏛 National Stock Exchange of India is trading on BSE — {found} new day(s) saved. See tab {NSE_TAB}.')
        except Exception: pass
    if len(hist):
        lines = [f'National Stock Exchange of India Ltd on BSE — {len(hist)} trading days saved (first {hist["date"].iloc[0]}).',
                 'It will be eligible for the momentum rules after about 12 months of trading history. Not investment advice.']
        rows = hist.iloc[::-1].values.tolist()
        outputs.sheet(c, list(hist.columns), rows, lines, tab=NSE_TAB)
    else:
        lines = [f'National Stock Exchange of India Ltd: not listed yet. Last BSE daily file checked: {checked or "none published in the last 6 days"} (checked {dt.date.today()}).',
                 'An exchange cannot list on itself, so it will list on BSE only. The engine checks every evening; when it appears, prices are saved here and Telegram is told.']
        outputs.sheet(c, ['status'], [['waiting for listing']], lines, tab=NSE_TAB)
    core.log.info('NSE Ltd watch: %d rows saved, %d new', len(hist), found)

def main():
    c = core.cfg(); core.setup_logging(c, 'watchlists')
    for f in (vcp, nse_ltd):
        try: f(c)
        except Exception as e: core.log.error('%s failed: %s', f.__name__, e)

if __name__ == '__main__':
    main()
