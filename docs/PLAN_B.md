# Plan B: if GitHub stops running the engine

Your data is safe in three places: the GitHub repo, the weekly Google Drive zip (folder *nse-engine backups*,
from `backup/DriveBackup.gs`, Sundays 10 AM) and the Google Sheet tabs. Price history is not in the zip: the
engine rebuilds it from NSE on the first run (about 30 minutes).

## A. GitHub is late or skipping (most common)
Nothing to do: cron-job.org starts the runs and the 9:30 PM alarm restarts a missed engine run.
Manual start any time: GitHub → Actions → "NSE engine" → Run workflow (leave *force* unticked).

## B. GitHub Actions stops (minutes used up, account problem): run on the MacBook Air
The Mac set-up already exists in the repo (`local/`). Once:
1. Terminal: `cd ~ && git clone https://github.com/pareshnayak2001-bit/nse-engine && cd nse-engine`
   (or unzip the latest Drive backup and `cd` into it).
2. `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
3. Put the secrets in `nse-engine/.env` (lines like `TELEGRAM_BOT_TOKEN=...`, same names as the GitHub secrets)
   and the Google key file as `nse-engine/sa.json`. You type these yourself.
4. `python3 local/install_launchd.py` → the Mac runs the engine at 6:53 / 8:37 / 9:11 PM on weekdays and the news
   briefs, same times as GitHub. Lid open, charger in. Stop it with `python3 local/install_launchd.py --remove`.
5. Test once: `bash local/run_job.sh engine`, then look at `data/logs/local_engine.log`.
6. Switch off the cron-job.org jobs (or GitHub runs and the Mac both run; harmless, but wasteful).

## C. Mac not available every evening: a free always-on server
Same steps as B on a free Linux VM (Oracle Cloud Always Free, or Google Cloud e2-micro in us-west1/us-central1/us-east1;
both ₹0 if you stay inside the free shapes). Instead of step 4, add to `crontab -e`:
```
CRON_TZ=Asia/Kolkata
53 18 * * 1-5  bash ~/nse-engine/local/run_job.sh engine
37 20 * * 1-5  bash ~/nse-engine/local/run_job.sh engine
31 8,18 * * *  bash ~/nse-engine/local/run_job.sh news
7 10 * * 6     bash ~/nse-engine/local/run_job.sh engine_sat
```
(Add `TZ=Asia/Kolkata` with `sudo timedatectl set-timezone Asia/Kolkata`.) The server pushes results to GitHub, so the
live app keeps working; for that it needs a GitHub token with *Contents: Read and write* on nse-engine.

## D. GitHub itself is gone
Unzip the latest Drive backup, run B or C, and point the app at a new repo (ask Claude: one change in the app's data URL).
