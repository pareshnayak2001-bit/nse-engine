# Live market page + Telegram alerts: setup

What you get: a private web page (Mac and phone) with live prices from 9:00 to 15:40 IST on weekdays, using
your free Upstox Analytics Token. It shows key indices, live market breadth, your MID 10 stocks against their
weekly SuperTrend exit level, and today's top candidates. Telegram alerts for important moves. It never trades
and never changes the MID 10 rules: the evening GitHub run still decides everything.

**Never paste your tokens into a chat.** You type them only into your own terminal, as shown below.

You need three things ready:
1. **Upstox Analytics Token**: Upstox Developer Apps page → **Analytics** tab → **Generate Token** → copy it.
   It is free, read-only and valid for 1 year. Only one exists per account; making a new one stops the old one.
2. **Telegram bot token and chat ID**: the same two values you saved as GitHub secrets.
3. **A read-only GitHub token** (lets the server read MID 10 holdings each morning):
   GitHub → your photo → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** →
   Generate new token. Name `nse-live`, expiration 1 year, Repository access **Only select repositories →
   nse-engine**, Permissions → Repository → **Contents: Read-only**. Generate and copy it.

---

## Option A (recommended): Fly.io, free

Fly.io's Free plan (Nov 2026) gives $5 of usage every month once a card is added. This server is one small
machine (256 MB) in Mumbai, about $2–3 a month, so it stays inside the free $5. The page gets a free https link.

On your Mac, open **Terminal** and run these one at a time.

1. Make a Fly.io account at https://fly.io/app/sign-up and add your card (Billing). Then install Fly's tool and sign in:
   ```
   curl -L https://fly.io/install.sh | sh
   export PATH="$HOME/.fly/bin:$PATH"
   fly auth login
   ```
2. Get the code (your Mac is already signed in to GitHub):
   ```
   cd ~ && gh repo clone pareshnayak2001-bit/nse-engine nse-live-code && cd nse-live-code/live
   ```
   (If `gh` is missing: `git clone https://github.com/pareshnayak2001-bit/nse-engine.git nse-live-code`.)
3. Create the app with a name of your choice (must be unique, e.g. `paresh-live-123`):
   ```
   fly apps create paresh-live-123
   ```
4. Put in your secrets. Each command asks nothing; replace the text after `=` with your own value:
   ```
   fly secrets set -a paresh-live-123 --stage UPSTOX_TOKEN=paste-upstox-token-here
   fly secrets set -a paresh-live-123 --stage TELEGRAM_BOT_TOKEN=paste-bot-token TELEGRAM_CHAT_ID=paste-chat-id
   fly secrets set -a paresh-live-123 --stage GH_TOKEN=paste-github-token
   fly secrets set -a paresh-live-123 --stage PAGE_KEY=$(openssl rand -hex 12)
   ```
5. Start it (one machine only):
   ```
   fly deploy -a paresh-live-123 --ha=false
   ```
   About a minute later Telegram says **"✅ Live market server started"** with your private page link.
   Open it on your Mac and phone and bookmark it. Don't share the link.

Useful later:
- See what it's doing: `fly logs -a paresh-live-123`
- New Upstox token next year: `fly secrets set -a paresh-live-123 UPSTOX_TOKEN=new-token` (restarts by itself)
- Update to new code: `cd ~/nse-live-code && git pull && cd live && fly deploy -a paresh-live-123 --ha=false`
- Watch the bill: https://fly.io/dashboard → Billing. It should stay under $5 ("Free").

## Option B: Google Cloud e2-micro

The machine is free (us-west1 / us-central1 / us-east1, standard disk), but Google charges about $3.65 a month
for its public IPv4 address. The $300 trial credit covers the first 90 days.

1. https://console.cloud.google.com → sign in → accept the free trial, add your card.
2. Compute Engine → VM instances → **Create instance**: name `nse-live`, region **us-central1**,
   machine **e2-micro**, boot disk Debian 12 with **Standard persistent disk** 30 GB (not "Balanced"),
   Firewall: tick **Allow HTTP traffic**. Create.
3. Click **SSH** next to the VM. In that window:
   ```
   ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -q && cat ~/.ssh/id_ed25519.pub
   ```
   Copy the line it prints to GitHub → nse-engine → Settings → Deploy keys → Add deploy key (read-only).
4. Then:
   ```
   ssh-keyscan github.com >> ~/.ssh/known_hosts
   git clone git@github.com:pareshnayak2001-bit/nse-engine.git && sudo bash nse-engine/live/install.sh
   sudo nano /etc/nse-live.env
   ```
   Paste the Upstox token and Telegram values after the `=` signs. Save with Ctrl+O, Enter, exit with Ctrl+X.
   ```
   sudo systemctl restart nse-live
   ```
   Telegram sends your private page link. Logs: `journalctl -u nse-live -f`.

## Option C: your Mac (free, Mac must stay on 9:15–3:30)

```
cd ~/nse-live-code/live && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export UPSTOX_TOKEN=... TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... PAGE_KEY=$(openssl rand -hex 12) GIT_PULL=1
.venv/bin/python live.py
```
Page: http://localhost:8080/?k=YOUR_PAGE_KEY (Mac only).

---

## Put it on your phone and Mac as an app (free)

The page installs as an app with its own icon, full screen, no browser bars. No App Store, no fee.
Open your private link (from the Telegram "started" message) first, then:

- **iPhone**: open the link in **Safari** → Share button (square with arrow) → **Add to Home Screen** → Add.
- **Android**: open the link in **Chrome** → ⋮ menu → **Install app** (or **Add to Home screen**) → Install.
- **Mac**: in **Safari**: File menu → **Add to Dock**. In **Chrome**: ⋮ menu → Cast, save and share → **Install page as app**.
  It then opens from the Dock or Launchpad like any app.

The app opens straight to your live page (the link's secret is kept inside the app). Alerts still come by Telegram.
If you change PAGE_KEY later, delete the app and add it again from the new link.
Full app install needs the https link from Fly.io. On a plain http link (Google Cloud option) it still works as a home-screen shortcut.

---

## Alerts it sends (each once a day)

| Alert | When |
|---|---|
| 🛑 below exit level | A MID 10 stock trades below its weekly SuperTrend line. Not a sell by itself. |
| ⏰ Friday close warning | Friday after 2:45 PM, a stock is below its line: if it closes there, the rule sells it at today's close. |
| 🟠 near exit | Within 2% above its line. |
| 🚨 big fall | A MID 10 stock down 12% or more on the day (same as the existing check). |
| 📉 / ⚡ market | NIFTY 50 down 2%+, or India VIX up 15%+. |
| 🌡 breadth | Live % of the 500 most-traded stocks above their 200-day average drops under 40% or 25% (info only). |
| ⚠️ feed down | No live data for 10+ minutes in market hours (for example an expired token). |

Live breadth uses each evening's averages (state/live_ref.csv, written by run_monthly.py) plus the live price.
Upstox limits used: 1 websocket connection (2 allowed), about 550 instruments (LTPC limit 2,000 when mixing modes).

---

## No-server app (phone + laptop talk to Upstox directly) — PARESH's choice, 4 Dec 2026

`live/app/` is a self-contained app: it streams live prices from Upstox itself and reads the MID 10 levels from
`state/live_app.json` (written by the evening run) through GitHub. No server, no cost. Your tokens are typed into
the app's ⚙︎ settings and stay only on that device (each device keeps its own copy).

1. Open the app link (GitHub Pages) on each device.
2. Tap ⚙︎, paste the Upstox Analytics Token and the read-only GitHub token, tap **Save and start**.
   On iPhone do this inside the installed app (it keeps its own storage, separate from Safari).
3. Install it: iPhone Safari → Share → Add to Home Screen; Android Chrome → ⋮ → Install app;
   Mac Chrome → ⋮ → Cast, save and share → Install page as app (or Safari → File → Add to Dock).

Notes: alerts show inside the app (and as notifications where allowed) only while it is open; the evening run's
Telegram alerts continue as before. Upstox allows 2 live connections per account, so phone + laptop together is fine.
Stock names open TradingView charts; with the TradingView desktop app installed, turn on its setting to open
tradingview.com links in the app.
