"""Optional outputs. Secrets come only from environment variables, never from files in this folder.
  Telegram: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
  Google Sheet: GOOGLE_SA_JSON (path to a service-account key file), SHEET_ID (share the sheet with the service account)"""
import os, json, urllib.request, urllib.parse, logging
log = logging.getLogger('engine')

def _on(c, key, *env):
    v = c['outputs'].get(key)
    if v == 'auto': return all(os.environ.get(e) for e in env)    # on when the secrets are present
    return bool(v)

def telegram(c, text):
    if not _on(c, 'telegram', 'TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID'): log.info('telegram off; message was:\n%s', text); return False
    tok, chat = os.environ.get('TELEGRAM_BOT_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat: log.warning('telegram enabled but TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set'); return False
    for i in range(0, len(text), 3800):          # Telegram limit is 4096 chars per message
        body = urllib.parse.urlencode({'chat_id': chat, 'text': text[i:i + 3800], 'disable_web_page_preview': 'true'}).encode()
        urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendMessage', data=body), timeout=30).read()
    return True

def sheet(c, header, rows, summary_lines, tab=None):
    if not _on(c, 'sheet', 'GOOGLE_SA_JSON', 'SHEET_ID'): log.info('sheet off; %d rows not written', len(rows)); return False
    path, sid = os.environ.get('GOOGLE_SA_JSON'), os.environ.get('SHEET_ID')
    if not path or not sid: log.warning('sheet enabled but GOOGLE_SA_JSON / SHEET_ID not set'); return False
    import gspread
    sh = gspread.service_account(filename=path).open_by_key(sid)
    tab = tab or c['outputs'].get('sheet_tab', 'ENGINE')
    try: ws = sh.worksheet(tab)
    except gspread.WorksheetNotFound: ws = sh.add_worksheet(tab, rows=200, cols=12)
    ws.clear()
    ws.update([[l] for l in summary_lines] + [[]] + [header] + rows, value_input_option='USER_ENTERED')
    return True
