# NSE Calm Trend Momentum — paper-trading engine

Runs one backtested rule unattended, once a day after market close. It keeps a **paper** portfolio and a log, and can
post the monthly list to Telegram and a Google Sheet. It never places orders.

## The rule (`config.yaml`)
1. Universe: NSE equities (EQ/BE/BZ, no ETFs), price ≥ ₹50, 20-day median traded value ≥ ₹10 crore, ≥ 1 year of history.
2. Uptrend: price > 200-DMA, 50-DMA > 200-DMA, price ≥ 75% of 52-week high. Drop the wildest 10% (1-year volatility).
3. Rank by NSE-style risk-adjusted momentum: average z-score of 6-month and 12-month return ÷ volatility.
4. Optional Piotroski filter: F-score ≥ 6 (8-point version from Screener's public pages), applied only to stocks that
   have fundamentals; others pass.
5. Hold the top 20, equal weight; a holding stays while it ranks in the top 40.
6. Market filter: NIFTY 50 below its 200-DMA → only 50% in stocks.
7. Signal on the first trading day of each month (after close); paper trades fill at the next trading day's close,
   exactly like the backtest. Costs: 0.3% per buy and per sell.

## Portfolios (config `portfolios`)
Each runs as its own paper portfolio with its own files and Sheet tab: 🚀 MOMENTUM 20 (all >= Rs 10 Cr), 🚀 MID 20, 🚀 MID+SMALL 20,
and 🚀 QUALITY 10 (mid+small, rank = 60% momentum + 40% quality percentile of ROCE/ROE, low D/E, 3y profit and sales growth from
Screener annual data, point-in-time; top 10, kept while in the top 20; backtest "quality10" variant E). The 🚀 tabs are written to the
main sheet (`SHEET_ID`) and copied daily into every sheet in `outputs.extra_sheet_ids` (share each with the service account as Editor).

## Files
| file | what it does |
|---|---|
| `config.yaml` | every setting (rule, capital, liquidity floor, outputs on/off) |
| `update_data.py` | daily: new NSE bhavcopies + NSE daily index closes (official archives); yfinance only as a stand-in for a recent day whose bhavcopy isn't published yet. `--fundamentals`: refresh Screener pages (public, no login, ~8 s apart) for the top-80 momentum stocks and holdings |
| `run_monthly.py` | daily: fills yesterday's paper orders, marks the portfolio to market, and on the signal day computes the list (BUY / SELL / HOLD vs holdings) |
| `paper_log.csv` | every paper trade: signal date, fill date, symbol, action, fill price, weight, rank, F-score |
| `paper_nav.csv` | daily paper value and return vs NIFTY 500 and NIFTY200 Momentum 30 (from the paper start date) |
| `latest_signal.txt` | the last monthly message |
| `data/` | price store, index closes, Screener pages, state, logs (created automatically; not in the zip) |

## Running on GitHub Actions (current setup)
This repository runs itself — no server needed. `.github/workflows/engine.yml`:
- **Mon–Fri 18:30 IST**: downloads the day's NSE bhavcopy + index closes, fills pending paper orders, marks the paper
  portfolio to market, and on the first trading day of a month computes the new list and sends it.
- **Saturday 10:00 IST**: refreshes Screener fundamentals (top-80 momentum stocks + holdings).
- **Manual**: Actions tab → "NSE engine" → "Run workflow" (tick *force* to compute a signal today).
- Prices/fundamentals live in the Actions cache (`data/`, rebuilt automatically from NSE in ~10 min if evicted).
  The paper record — `paper_log.csv`, `paper_nav.csv`, `latest_signal.txt`, `state/holdings.json` — is committed
  back to this repo after every run, so it is never lost.
- GitHub runs schedules on UTC and may start them a few minutes late; that is fine for an end-of-day job.

### Secrets (Settings → Secrets and variables → Actions → New repository secret)
| name | value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | the token from @BotFather |
| `TELEGRAM_CHAT_ID` | your chat id |
| `GOOGLE_SA_KEY` | the **whole contents** of the service-account JSON key file |
| `SHEET_ID` | the long id in the Google Sheet's URL (share the sheet with the service account's email as Editor) |
Outputs switch on automatically once their secrets exist (`outputs: auto` in `config.yaml`). Never commit keys.

## Alternative: install on an Ubuntu server (e.g. Oracle Cloud Free Tier VM)
```bash
sudo apt update && sudo apt install -y python3-venv unzip
unzip nse-engine.zip -d ~ && cd ~/engine
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python update_data.py          # first run downloads ~420 daily files (last 600 days, about 10 minutes)
.venv/bin/python update_data.py --fundamentals   # first fundamentals pass (~80 pages, ~15 min)
.venv/bin/python run_monthly.py --force  # start the paper portfolio today (fills at the next close)
```

## Secrets (environment variables only — never put them in this folder)
Create `~/.nse_engine_env` (chmod 600):
```bash
export TELEGRAM_BOT_TOKEN=...        # from @BotFather
export TELEGRAM_CHAT_ID=...          # your chat id
export GOOGLE_SA_JSON=/home/ubuntu/keys/sa.json   # service-account key file; share the Sheet with its email
export SHEET_ID=...                  # the long id in the Sheet's URL
```
Then set `outputs: telegram: true` and/or `sheet: true` in `config.yaml`.

## Cron (`crontab -e`)
```cron
CRON_TZ=Asia/Kolkata
# daily data update 6:30 PM IST, Mon-Fri, then the paper run
30 18 * * 1-5  . $HOME/.nse_engine_env; cd $HOME/engine && .venv/bin/python update_data.py && .venv/bin/python run_monthly.py >> data/logs/cron.log 2>&1
# weekly fundamentals refresh, Saturday 10 AM IST
0 10 * * 6     . $HOME/.nse_engine_env; cd $HOME/engine && .venv/bin/python update_data.py --fundamentals >> data/logs/cron.log 2>&1
```
`run_monthly.py` is safe to run every day: it only rebalances on the first trading day of a month. If the VM was off on
that day, run `python run_monthly.py --force` once to catch up.

## Notes and limits
- Prices are split/bonus-adjusted using NSE's own adjusted previous close on ex-dates; dividends are not added
  (price return, like the NIFTY price indices it is compared with).
- If NSE publishes a bhavcopy late, that day uses yfinance closes and is replaced automatically when the file appears.
- Screener rate-limits anonymous visitors; keep `screener_gap_seconds` ≥ 8.
- Paper trading only. Output is the mechanical result of a backtested rule, not investment advice.
