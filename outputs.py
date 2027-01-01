"""Optional outputs. Secrets come only from environment variables, never from files in this folder.
  Telegram: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (portfolio bot); optional TELEGRAM_NEWS_BOT_TOKEN, TELEGRAM_NEWS_CHAT_ID (news bot)
  Google Sheet: GOOGLE_SA_JSON (path to a service-account key file), SHEET_ID (share the sheet with the service account)"""
import numpy as np
import os, json, urllib.request, urllib.parse, logging
log = logging.getLogger('engine')

def _on(c, key, *env):
    v = c['outputs'].get(key)
    if v == 'auto': return all(os.environ.get(e) for e in env)    # on when the secrets are present
    return bool(v)

BOTS = {'portfolio': ('TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID'),
        'news': ('TELEGRAM_NEWS_BOT_TOKEN', 'TELEGRAM_NEWS_CHAT_ID')}

def tg_target(bot='portfolio', fallback=True):
    """(token, chat) for a bot. 'portfolio' = the original bot (MID 10 / GROWTH / risk alerts).
    'news' = the news bot; until its token is set it falls back to the original bot (fallback=False: nothing)."""
    t, ch = BOTS.get(bot, BOTS['portfolio'])
    tok, chat = os.environ.get(t, '').strip(), os.environ.get(ch, '').strip()
    if bot != 'portfolio' and tok and not chat:
        chat = os.environ.get('TELEGRAM_CHAT_ID', '').strip()      # same person: the news bot can reuse the chat id
    if (not tok or not chat) and bot != 'portfolio':
        return tg_target('portfolio') if fallback else ('', '')
    return tok, chat

def whatsapp(c, text):
    """Copy a message to PARESH's own WhatsApp through the free CallMeBot service (secrets WHATSAPP_PHONE + CALLMEBOT_KEY).
    Text only, sends only to the owner's number, a few seconds apart. Off when the secrets are missing. Never raises."""
    phone, key = os.environ.get('WHATSAPP_PHONE', '').strip().lstrip('+'), os.environ.get('CALLMEBOT_KEY', '').strip()
    if not (phone and key): return False
    import time
    try:
        for i in range(0, len(text), 1500):
            q = urllib.parse.urlencode({'phone': phone, 'text': text[i:i + 1500], 'apikey': key})
            urllib.request.urlopen(f'https://api.callmebot.com/whatsapp.php?{q}', timeout=45).read()
            time.sleep(3)
        return True
    except Exception as e:
        log.warning('whatsapp send failed: %s', type(e).__name__); return False

def _wa_wanted(c, bot, wa):
    """config outputs.whatsapp: 'key' (default: portfolio alerts + news digest), 'all' (every Telegram message), 'off'."""
    mode = str(((c or {}).get('outputs') or {}).get('whatsapp', 'key')).lower()
    if mode in ('off', 'false', 'none', '0'): return False
    return mode == 'all' or wa or bot == 'portfolio'

def telegram(c, text, bot='portfolio', fallback=True, wa=False):
    """Send a Telegram message. bot='news' for stock news (filings AI, smart money, guidance, news brief),
    'portfolio' (default) for MID 10 / GROWTH buy lists, exits, emergency and risk alerts.
    Key messages are also copied to WhatsApp when its secrets exist (see whatsapp / _wa_wanted; wa=True forces it)."""
    if _wa_wanted(c, bot, wa): whatsapp(c, text)
    tok, chat = tg_target(bot, fallback)
    v = ((c or {}).get('outputs') or {}).get('telegram', 'auto')
    if not v or not (tok and chat):
        log.info('telegram (%s) off; message was:\n%s', bot, text); return False
    for i in range(0, len(text), 3800):          # Telegram limit is 4096 chars per message
        body = urllib.parse.urlencode({'chat_id': chat, 'text': text[i:i + 3800], 'disable_web_page_preview': 'true'}).encode()
        urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendMessage', data=body), timeout=30).read()
    return True

def book_on(c, P):
    """May this book write to Telegram? 1 Jan 2027 (PARESH: "getting a lot of msgs in telegram regarding vote 10 and vote 30"): only the
    real-money books (config final: true) write to Telegram. Paper books stay in the app, the Sheet and latest_signal_*.txt.
    config outputs.paper_telegram: true turns all paper books on, telegram: true / false on one book decides for that book."""
    return bool(P.get('telegram', P.get('final') or c['outputs'].get('paper_telegram', False)))

def book_alert(c, P, text):
    if not book_on(c, P): log.info('[%s] paper book, not sent to Telegram: %s', P.get('id'), text.split('\n')[0]); return False
    return telegram(c, text)

def blank_nan(rows):
    """Google refuses nan / inf (young listings have no 12-month figures): write an empty cell instead (1 Jan 2027)."""
    return [['' if isinstance(v, (float, np.floating)) and not np.isfinite(v) else v for v in r] for r in rows]

def sheet(c, header, rows, summary_lines, tab=None):
    if not _on(c, 'sheet', 'GOOGLE_SA_JSON', 'SHEET_ID'): log.info('sheet off; %d rows not written', len(rows)); return False
    path, sid = os.environ.get('GOOGLE_SA_JSON'), os.environ.get('SHEET_ID')
    if not path or not sid: log.warning('sheet enabled but GOOGLE_SA_JSON / SHEET_ID not set'); return False
    import gspread
    sh = gspread.service_account(filename=path).open_by_key(sid)
    tab = tab or c['outputs'].get('sheet_tab', 'ENGINE')
    try: ws = sh.worksheet(tab)
    except gspread.WorksheetNotFound: ws = sh.add_worksheet(tab, rows=max(200, len(rows) + 20), cols=max(12, len(header)))
    if ws.row_count < len(rows) + 20 or ws.col_count < len(header): ws.resize(rows=max(ws.row_count, len(rows) + 20), cols=max(ws.col_count, len(header)))
    rows = blank_nan(rows)     # before clear(): a refused write would leave the tab empty
    ws.clear()
    ws.update([[l] for l in summary_lines] + [[]] + [header] + rows, value_input_option='USER_ENTERED')
    return True


def price_history(c, A, TV, days=300, top=1000):
    """Write the last `days` trading days of split/bonus-adjusted NSE closing prices and daily traded value (Rs crore)
    for the `top` most-traded stocks into a separate Google Sheet (tabs CLOSE and VALUE_CR). Dates are rows, symbols columns."""
    sid = c.get('prices', {}).get('sheet_id'); path = os.environ.get('GOOGLE_SA_JSON')
    if not sid or not path: log.info('price-history sheet off'); return False
    import gspread, math
    adv = TV.iloc[-20:].median().sort_values(ascending=False)
    syms = [s for s in adv.index[:top] if A[s].iloc[-days:].notna().sum() > days * 0.5]
    a = A[syms].iloc[-days:]; v = (TV[syms].iloc[-days:] / 1e7)
    sh = gspread.service_account(filename=path).open_by_key(sid)
    for name, df, nd in [('CLOSE', a, 2), ('VALUE_CR', v, 2)]:
        rows = [['Date'] + syms] + [[d.strftime('%Y-%m-%d')] + [('' if (x is None or (isinstance(x, float) and math.isnan(x))) else round(float(x), nd)) for x in r]
                                     for d, r in zip(df.index, df.values.tolist())]
        try: ws = sh.worksheet(name)
        except gspread.WorksheetNotFound: ws = sh.add_worksheet(name, rows=len(rows) + 5, cols=len(syms) + 2)
        ws.resize(rows=len(rows), cols=len(syms) + 1); ws.clear()
        ws.update(rows, 'A1', value_input_option='RAW')
    try:
        info = sh.worksheet('INFO')
    except gspread.WorksheetNotFound:
        info = sh.add_worksheet('INFO', rows=10, cols=2)
        try: sh.del_worksheet(sh.worksheet('Sheet1'))
        except Exception: pass
    info.clear(); info.update([['Updated', str(A.index[-1].date())], ['Stocks', len(syms)], ['Days', len(a)],
                               ['Source', 'NSE bhavcopy (official), split/bonus adjusted, written by the nse-engine on GitHub'],
                               ['CLOSE', 'closing price, Rs'], ['VALUE_CR', 'traded value that day, Rs crore']], 'A1', value_input_option='RAW')
    log.info('price-history sheet: %d stocks x %d days written', len(syms), len(a)); return True


def mirror_tabs(c, tabs):
    """Copy the engine's own portfolio tabs (formulas kept, so links still work) from the main sheet (SHEET_ID) into every sheet
    in config outputs.extra_sheet_ids. Only these tabs are touched; each sheet and tab is tried on its own so one failure
    (e.g. a sheet not shared with the service account) never stops the others."""
    extra = [s for s in (c['outputs'].get('extra_sheet_ids') or []) if s]
    if not extra or not _on(c, 'sheet', 'GOOGLE_SA_JSON', 'SHEET_ID'): log.info('mirror tabs off'); return {}
    import gspread, time
    from gspread.utils import absolute_range_name as rng
    def go(f, *a, **k):        # Google allows 60 reads and 60 writes a minute: when that is used up, wait for the next minute
        for n in range(4):
            try: return f(*a, **k)
            except gspread.exceptions.APIError as e:
                if n == 3 or not ('[429]' in str(e) or '[503]' in str(e)): raise
                log.info('mirror: Google limit reached, waiting'); time.sleep(35)
    # 1 Jan 2027: one read for all tabs and one write per sheet. Tab by tab it took over 60 reads, and one sheet was left without its tabs.
    gc = go(gspread.service_account, filename=os.environ['GOOGLE_SA_JSON'])
    src = go(gc.open_by_key, os.environ['SHEET_ID']); have = {w.title for w in go(src.worksheets)}; names = [t for t in tabs if t in have]
    if set(tabs) - have: log.info('mirror: not in the main sheet yet: %s', ', '.join(t for t in tabs if t not in have))
    if not names: return {}
    got = go(src.values_batch_get, [rng(t) for t in names], params={'valueRenderOption': 'FORMULA'})['valueRanges']
    data = {t: g.get('values') or [] for t, g in zip(names, got)}
    data = {t: v for t, v in data.items() if v}        # an empty tab (a failed write) never wipes the copy
    status = {}
    for sid in extra:
        try: sh = go(gc.open_by_key, sid); there = {w.title: w for w in go(sh.worksheets)}
        except Exception as e:
            log.error('mirror: cannot open sheet %s (share it with the service account as Editor): %s', sid, e); status[sid] = f'cannot open: {e}'; continue
        done = []
        for tab, vals in data.items():
            nr, nc = len(vals) + 20, max(len(r) for r in vals)
            try:
                if tab not in there: go(sh.add_worksheet, tab, rows=max(200, nr), cols=max(20, nc + 2))
                elif there[tab].row_count < nr or there[tab].col_count < nc: go(there[tab].resize, rows=max(there[tab].row_count, nr), cols=max(there[tab].col_count, nc))
                done.append(tab)
            except Exception as e: log.error('mirror: %s / %s failed: %s', sid, tab, e)
        try:
            go(sh.values_batch_clear, body={'ranges': [rng(t) for t in done]})
            go(sh.values_batch_update, {'valueInputOption': 'USER_ENTERED', 'data': [{'range': rng(t, 'A1'), 'values': data[t]} for t in done]})
        except Exception as e: log.error('mirror: %s failed: %s', sid, e); done = []
        status[sid] = f'{len(done)}/{len(data)} tabs'; log.info('mirror: sheet %s (%s): %s', sid, sh.title, ', '.join(done))
    return status
