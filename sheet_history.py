#!/usr/bin/env python3
"""Replace the GOOGLEFINANCE history spills in the main NIFTY ML PRO sheet with plain NSE values.

For every stock row from row 3 (symbol in column A), the target column gets the header text, then values newest day
first, one per trading day inside the same calendar window the GOOGLEFINANCE formula used (TODAY()-N .. TODAY()).
Cells after the last value (up to a fixed padding) are blanked, so a stock with fewer days leaves no stale numbers.
Nothing else in the sheet is touched: only those cell ranges are written, rows 1-2 included unchanged.
  python sheet_history.py            # write all four tabs
  python sheet_history.py --dry-run  # compute and print what would be written, no writes"""
import os, sys, time, argparse, datetime as dt, math
import numpy as np, pandas as pd
import core

# tab, column (1-based), field, calendar days, header text
TARGETS = [('ALL NSE STOCKS', 14, 'Close', 220, 'Close'),
           ('HIGH', 10, 'High', 200, 'High'),
           ('low', 10, 'Low', 200, 'Low'),
           ('Volume NSE STOCKS', 7, 'Volume', 220, 'Volume')]
PAD = 12            # extra blank cells written after the window (columns right of the old spill are empty)
CHUNK = 250         # rows per API write

def col_letter(n):
    s = ''
    while n: n, r = divmod(n - 1, 26); s = chr(65 + r) + s
    return s

def backup(gc, sh, flag):
    """Before the first write: (1) a full Drive copy of the sheet, shared with the same people as the original,
    (2) the exact formulas of every range this script will overwrite, saved in the repo (state/) for a precise restore."""
    import json, gzip
    info = {'when': dt.datetime.now().isoformat(timespec='minutes'), 'source_id': sh.id}
    try:
        if str((core.cfg().get('sheet_history') or {}).get('manual_backup_confirmed') or ''):
            raise RuntimeError('owner made the Drive copy manually (manual_backup_confirmed in config)')
        cp = gc.copy(sh.id, title=f'{sh.title} — BACKUP before NSE history {dt.date.today()}', copy_permissions=True)
        info['drive_copy_id'] = cp.id; info['drive_copy_url'] = f'https://docs.google.com/spreadsheets/d/{cp.id}/edit'
        core.log.info('backup copy made: %s', info['drive_copy_url'])
    except Exception as e:
        info['drive_copy_error'] = str(e)[:300]; core.log.warning('Drive copy failed: %s', e)
    for tab, col, field, days, header in TARGETS:
        ws = sh.worksheet(tab)
        last = len(ws.col_values(1)); end = col_letter(min(ws.col_count, col + 260))
        f = ws.get(f'{col_letter(col)}3:{end}{last}', value_render_option='FORMULA')
        p = core.paper_path(f'backup_formulas_{tab.replace(" ", "_")}.json.gz')
        with gzip.open(p, 'wt') as fh: json.dump({'range': f'{col_letter(col)}3:{end}{last}', 'values': f}, fh)
        info[tab] = os.path.basename(p)
    json.dump(info, open(flag, 'w'), indent=1)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    c = core.cfg(); core.setup_logging(c, 'sheet_history')
    sid, path = os.environ.get('SHEET_ID'), os.environ.get('GOOGLE_SA_JSON')
    if not sid or not path: core.log.info('sheet history: SHEET_ID / GOOGLE_SA_JSON not set, skipped'); return
    H = core.build_ohlv(c, cal_days=max(t[3] for t in TARGETS) + 10)
    today = pd.Timestamp(dt.date.today())
    import gspread
    gc = gspread.service_account(filename=path); sh = gc.open_by_key(sid)
    flag = core.paper_path('sheet_history_backup.json')
    if not os.path.exists(flag) and not a.dry_run:
        backup(gc, sh, flag)
        manual = str((c.get('sheet_history') or {}).get('manual_backup_confirmed') or '')
        if 'drive_copy_id' not in __import__('json').load(open(flag)) and not manual:
            os.remove(flag); core.log.error('STOPPED: could not save a Drive copy of the sheet first; nothing was written'); sys.exit(2)
    for tab, col, field, days, header in TARGETS:
        df = H.get(field)
        if df is None: core.log.error('no %s data', field); continue
        win = df[(df.index >= today - pd.Timedelta(days=days)) & (df.index <= today)]
        win = win.loc[win.notna().sum(axis=1) > 50]                       # real trading days only
        dates = list(win.index[::-1])                                      # newest first
        ws = sh.worksheet(tab)
        syms = ws.col_values(1)[2:]                                        # rows 3..
        width = len(dates) + 1 + PAD
        if col + width - 1 > ws.col_count: width = ws.col_count - col + 1
        rows, missing = [], 0
        for s in syms:
            s = str(s).strip()
            if s and s in win.columns:
                v = win[s].iloc[::-1].tolist()
                vals = [('' if (x is None or (isinstance(x, float) and math.isnan(x))) else (int(round(x)) if field == 'Volume' else round(float(x), 2))) for x in v]
                row = [header] + vals
            else:
                row = [header] if s else ['']
                if s: missing += 1
            rows.append((row + [''] * width)[:width])
        rng0 = f'{col_letter(col)}3'
        core.log.info('%s: %d stocks x %d trading days (%s .. %s), %d symbols without NSE data, writing %s3:%s%d',
                      tab, len(syms), len(dates), dates[-1].date(), dates[0].date(), missing, col_letter(col), col_letter(col + width - 1), len(syms) + 2)
        if a.dry_run: continue
        for i in range(0, len(rows), CHUNK):
            r0 = 3 + i; part = rows[i:i + CHUNK]
            rng = f'{col_letter(col)}{r0}:{col_letter(col + width - 1)}{r0 + len(part) - 1}'
            for attempt in range(4):
                try: ws.update(part, rng, value_input_option='RAW'); break
                except Exception as e:
                    core.log.warning('%s %s retry: %s', tab, rng, e); time.sleep(20 * (attempt + 1))
            time.sleep(1.2)
    core.log.info('sheet history done')

if __name__ == '__main__':
    main()
