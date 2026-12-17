# On-time runs with cron-job.org (free)

GitHub's own timers are often hours late (16 Dec's 6:53 PM run started at 3:20 AM) or skipped (17 Dec morning news).
cron-job.org presses GitHub's "Run workflow" button at the exact minute. GitHub's timers stay on as a back-up;
every workflow is safe to start twice (the emails go out once).

## 1. GitHub token (only you do this; never paste it in chat)
1. github.com → your photo → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Name `cron-job.org`. Expiration: the longest offered (1 year, or *No expiration* if shown). Put a calendar reminder a week before it ends.
3. Repository access: **Only select repositories → nse-engine**.
4. Permissions → Repository permissions → **Actions: Read and write**. Nothing else.
5. Generate, and copy the token (starts `github_pat_`). You paste it only into cron-job.org below.

## 2. cron-job.org account
Sign up free at https://cron-job.org, confirm the email. Settings → time zone **Asia/Kolkata**.

## 3. Create 5 jobs (Create cronjob)
For each job, same settings; only the title, URL and time change.

| Title | URL ends with | Schedule (custom) |
|---|---|---|
| News morning | `news.yml/dispatches` | every day 08:31 |
| News evening | `news.yml/dispatches` | every day 18:31 |
| Engine 6:53 PM | `engine.yml/dispatches` | Mon–Fri 18:53 |
| Engine 8:37 PM (email) | `engine.yml/dispatches` | Mon–Fri 20:37 |
| Missed-run alarm | `watchdog.yml/dispatches` | Mon–Fri 21:30 |

Full URL: `https://api.github.com/repos/pareshnayak2001-bit/nse-engine/actions/workflows/<file>/dispatches`

**Advanced** tab:
- Request method: **POST**
- Headers (add 3):
  - `Authorization` = `Bearer <your token>`
  - `Accept` = `application/vnd.github+json`
  - `X-GitHub-Api-Version` = `2022-11-28`
- Request body: `{"ref":"main"}`
- Time zone: Asia/Kolkata
- Notifications: tick **"execution of the cronjob fails"** (you get an email if GitHub refuses).

Tip: make the first job, then use **Copy** for the other 4 and change title, URL and time.

## 4. Test
Open "News evening" → **Test run**. It must say **204 No Content**. Then on GitHub → Actions you see a new
"News brief email" run with the event *workflow_dispatch* (it stops at once if today's brief already went).
401/403 = token wrong or missing *Actions: Read and write*; 404 = URL typo or token not given nse-engine.

## What the 9:30 PM alarm does
`watchdog.py`: if no engine run finished since 6:30 PM and none is running, it starts one and sends a ⏰ Telegram
message. If the engine ran but the market email did not go, it starts the engine again (that run sends it).
It also says if the 6:45 PM news brief is missing. Silent when all is fine.
