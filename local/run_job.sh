#!/bin/bash
# Runs the GitHub Actions jobs on this Mac (used while the repo's Actions minutes are used up).
#   local/run_job.sh engine|engine_sat|news|intraday|collector|collector_news|collector_fast|guidance|smart_money
# Secrets: nse-engine/.env (KEY=value lines, same names as the GitHub secrets) and nse-engine/sa.json (Google key).
JOB="$1"; ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT" || exit 1
export TZ=Asia/Kolkata PATH="$ROOT/.venv/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
mkdir -p data/logs; LOG="data/logs/local_${JOB}.log"; exec >>"$LOG" 2>&1
echo; echo "===== $JOB start $(date '+%Y-%m-%d %H:%M:%S')"
set -a; [ -f .env ] && . ./.env; set +a
[ -f sa.json ] && export GOOGLE_SA_JSON="$ROOT/sa.json"
if [ -z "$GMAIL_USER$TELEGRAM_BOT_TOKEN" ] && [ "$JOB" != "info" ]; then echo "no secrets in .env yet: skipped"; exit 0; fi
PY="$ROOT/.venv/bin/python"

# one job at a time (git + shared files); wait up to 90 min for a running one
LOCK=/tmp/nse-engine.lock; for i in $(seq 1 540); do mkdir "$LOCK" 2>/dev/null && break; sleep 10; done
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

tg() { [ -n "$TELEGRAM_BOT_TOKEN" ] && [ -n "$TELEGRAM_CHAT_ID" ] && curl -s -o /dev/null "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1"; }
FAILED=""
step() { local name="$1"; shift; echo "--- $name"; "$@" || { echo "!!! $name failed"; FAILED="$FAILED$name, "; }; }
commit() {  # commit + push given paths (pushes to main trigger no workflow)
  git add -A "$@" 2>/dev/null
  if git diff --cached --quiet; then echo "nothing to commit"; else
    git -c user.name="nse-engine bot (Mac)" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" commit -qm "$MSG $(date +%Y-%m-%d_%H%M) [mac]"
    for t in 1 2 3 4; do git pull --rebase --quiet && git push --quiet && break; sleep $((t*15)); done
  fi
}

git stash -q 2>/dev/null; git pull --rebase --quiet || echo "git pull failed"; git stash pop -q 2>/dev/null

case "$JOB" in
engine)
  step "update data" $PY update_data.py
  if [ -z "$FAILED" ]; then
    step "paper run" $PY run_monthly.py
    for s in market_monitor crash_sheet crash_risk watchlists quality_list patterns fund_app growth_list strong_list themes bse_watch wealth alerts bot_data daily_email dashboard; do
      step "$s" $PY $s.py
    done
    step "sheet history" $PY sheet_history.py
  fi
  MSG="paper run"; commit paper_log*.csv paper_nav*.csv latest_signal*.txt state ;;
info)   # app data only (no orders, no emails, no Telegram, no Screener fetches): pushes the state files the app reads
  export FUND_FETCH=0 GROWTH_MIN=0
  for s in fund_app growth_list strong_list themes patterns; do step "$s" $PY $s.py; done
  MSG="app data"; commit state ;;
engine_sat)
  step "update data + fundamentals" $PY update_data.py --fundamentals
  step "quality list" $PY quality_list.py ;;
news)
  f=state/news_sent.txt; [ "$(date +%H)" -ge 14 ] && f=state/news_sent_evening.txt
  if [ "$(cat $f 2>/dev/null)" = "$(date +%Y-%m-%d)" ] && [ ! -f state/news_ai_pending.txt ] && [ "$FORCE_NEWS" != "true" ]; then echo "already sent"; else
    step "news email" $PY news_email.py; fi
  MSG="news sent"; commit state ;;
intraday)  step "intraday" $PY intraday.py; MSG="intraday check"; commit state/intraday_sent.json ;;
collector) step "collector" $PY collector.py; MSG="collect"; commit collect ;;
collector_news) step "collector news" $PY collector.py --news; MSG="collect"; commit collect ;;
collector_fast) step "collector fast" $PY collector.py --fast; MSG="collect"; commit collect ;;
guidance) export GUIDANCE_CALLS=25 GUIDANCE_BUDGET_S=1500; step "guidance" $PY guidance.py; MSG="guidance"; commit state/guidance.csv ;;
smart_money) export SM_BUDGET_MIN=60; step "smart money" $PY smart_money.py; MSG="smart money"; commit state/smart_money ;;
*) echo "unknown job $JOB"; exit 2 ;;
esac

if [ -n "$FAILED" ]; then tg "⚠ Mac run '$JOB' failed: ${FAILED%, }. $(date '+%d %b %H:%M') IST. Log: $ROOT/$LOG"; fi
echo "===== $JOB end $(date '+%H:%M:%S') ${FAILED:+FAILED: $FAILED}"
