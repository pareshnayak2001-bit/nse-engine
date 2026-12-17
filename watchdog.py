"""Missed-run alarm (9:30 PM IST, weekdays): did tonight's engine run finish, and did the market email go?

Started by cron-job.org at 21:30 IST (GitHub's own timer below it is only a back-up, because GitHub often starts
schedules hours late). If no engine run has finished since 6:30 PM IST today and none is running, it starts one
and tells PARESH on Telegram. It also says if the evening news brief or the market email did not go out.
Needs GH_TOKEN (the workflow's own token, actions: write) and the Telegram secrets.
"""
import datetime as dt, json, os, subprocess, urllib.parse, urllib.request

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
REPO = os.environ.get('GITHUB_REPOSITORY', 'pareshnayak2001-bit/nse-engine')
now = dt.datetime.now(IST); today = now.date()
since = dt.datetime.combine(today, dt.time(18, 30), IST)


def gh(*args):
    return subprocess.run(['gh', 'api', *args], capture_output=True, text=True, check=True).stdout


def tg(text):
    tok, chat = os.environ.get('TELEGRAM_BOT_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    print(text)
    if tok and chat:
        data = urllib.parse.urlencode({'chat_id': chat, 'text': text}).encode()
        urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data, timeout=30).read()


def read(p):
    try: return open(p).read().strip()
    except OSError: return ''


if not dt.time(21, 0) <= now.time() <= dt.time(23, 59) or now.weekday() > 4:
    print('outside the 9 PM-midnight weekday window (a late GitHub start): nothing to check'); raise SystemExit(0)

# the 21:43 GitHub back-up stays quiet when the 21:30 cron-job.org check already ran
me = os.environ.get('GITHUB_RUN_ID', '')
wd = json.loads(gh(f'repos/{REPO}/actions/workflows/watchdog.yml/runs?per_page=10'))['workflow_runs']
if any(str(r['id']) != me and r['conclusion'] == 'success' and
       dt.datetime.fromisoformat(r['created_at'].replace('Z', '+00:00')) >= since for r in wd):
    print('already checked tonight'); raise SystemExit(0)

runs = json.loads(gh(f'repos/{REPO}/actions/workflows/engine.yml/runs?per_page=30'))['workflow_runs']
tonight = [r for r in runs if dt.datetime.fromisoformat(r['created_at'].replace('Z', '+00:00')) >= since]
done_ok = [r for r in tonight if r['status'] == 'completed' and r['conclusion'] == 'success']
running = [r for r in tonight if r['status'] != 'completed']
print(f'{now:%d %b %H:%M} IST: {len(tonight)} engine runs since 18:30, {len(done_ok)} ok, {len(running)} running')

problems = []
if not done_ok and not running:
    gh('-X', 'POST', f'repos/{REPO}/actions/workflows/engine.yml/dispatches', '-f', 'ref=main')
    problems.append('the evening engine run did not run (GitHub skipped it). I started it now; '
                    'the market email follows in about 15 minutes')
elif not done_ok:
    print('engine run still in progress: no alarm')
else:
    sig = json.load(open('state/market_signal.json')) if os.path.exists('state/market_signal.json') else {}
    if sig.get('date') == str(today) and read('state/email_sent.txt') != str(today):
        gh('-X', 'POST', f'repos/{REPO}/actions/workflows/engine.yml/dispatches', '-f', 'ref=main')
        problems.append('the engine ran but the market email did not go out (the 8:37 PM run was skipped or failed). '
                        'I started the engine again to send it')
if read('state/news_sent_evening.txt') != str(today):
    problems.append('the 6:45 PM news brief did not go out')

if problems:
    tg('⏰ 9:30 PM check: ' + '; '.join(problems) + f'.\nhttps://github.com/{REPO}/actions')
else:
    print('all fine, no message')
