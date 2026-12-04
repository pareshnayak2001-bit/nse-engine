#!/usr/bin/env bash
# One-time setup of the live price server on a Debian/Ubuntu machine (Google Cloud e2-micro etc).
# Run from the repo folder:  sudo bash live/install.sh
# Safe to run again (it keeps your /etc/nse-live.env).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
USR="${SUDO_USER:-$(whoami)}"
echo "== repo: $REPO   user: $USR"

echo "== packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv git >/dev/null

echo "== 1 GB swap (the e2-micro has only 1 GB of memory)"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "== keep system logs small"
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nSystemMaxUse=100M\n' > /etc/systemd/journald.conf.d/size.conf
systemctl restart systemd-journald || true

echo "== India time zone"
timedatectl set-timezone Asia/Kolkata || true

echo "== python environment"
sudo -u "$USR" python3 -m venv "$REPO/live/.venv"
sudo -u "$USR" "$REPO/live/.venv/bin/pip" install -q --upgrade pip
sudo -u "$USR" "$REPO/live/.venv/bin/pip" install -q -r "$REPO/live/requirements.txt"

echo "== settings file /etc/nse-live.env"
if [ ! -f /etc/nse-live.env ]; then
  KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')"
  cat > /etc/nse-live.env <<ENV
# Live price server settings. Only you can read this file. Never share it.
# Paste your Upstox Analytics Token after the = sign (one long line, no quotes, no spaces):
UPSTOX_TOKEN=
# Your existing Telegram bot (the same values as the GitHub secrets):
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
# Secret part of your private page link (made for you; change it to lock out an old link):
PAGE_KEY=$KEY
PORT=80
GIT_PULL=1
ENV
fi
chown root:"$USR" /etc/nse-live.env && chmod 640 /etc/nse-live.env

echo "== service"
sed -e "s#__USER__#$USR#g" -e "s#__REPO__#$REPO#g" "$REPO/live/nse-live.service" > /etc/systemd/system/nse-live.service
systemctl daemon-reload
systemctl enable nse-live >/dev/null 2>&1
systemctl restart nse-live
sleep 3
systemctl --no-pager --lines=5 status nse-live || true
echo
echo "DONE. Next: sudo nano /etc/nse-live.env  (paste the Upstox token + Telegram values, save with Ctrl+O Enter, exit with Ctrl+X)"
echo "Then:      sudo systemctl restart nse-live   (your Telegram gets the private page link)"
