# RedboxGlobal (X) → your Telegram bot

Free. No X login, no X API. Runs on Google (Apps Script), checks every 1 minute, day and night, even when your Mac is off.

## Install (about 3 minutes)

1. Go to https://script.google.com → **New project**. Name it `Redbox to Telegram`.
2. Delete the sample code, paste all of `RedboxToTelegram.gs`, press **Save**.
3. Gear icon (**Project Settings**) → **Script properties** → **Add script property**
   - Property: `TELEGRAM_BOT_TOKEN`
   - Value: your bot's token (Telegram → @BotFather → `/mybots` → your bot → **API Token**)
   - Save.
4. In Telegram, send `hi` to your bot.
5. Back in the editor, pick **setup** in the function box at the top → **Run** → allow access.
   You get "✅ Redbox → Telegram connected" with the latest post.

That's it. To switch it off later: pick **stop** → Run.

## What to expect

- Each new @REDBOXINDIA post (and their reposts, marked 🔁) arrives as a Telegram message with an **Open on X** link.
- Speed: the script checks every minute. The public mirror it reads can lag X by a few minutes, so expect **about 1–10 minutes**, usually at the short end.
- If every mirror is down for 30 minutes you get one ⚠️ warning, and a ✅ when it recovers.
- For truly instant alerts as a backup: in the X app open @REDBOXINDIA → tap the 🔔 bell → **All posts**.

## If it stops working

The mirrors are volunteer sites and change. Ask Claude to refresh the `MIRRORS` list at the top of the script.
