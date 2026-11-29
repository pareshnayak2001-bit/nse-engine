# Phone stock dashboard: one-time setup (about 5 minutes)

The engine builds the page after every weekday evening run and writes it into a hidden tab (`🌐 DASHBOARD`) of the
main NIFTY ML PRO sheet. A tiny Apps Script web app shows that page. It is set to "Only myself", so only your
Google account can open it.

1. On a computer, open https://script.google.com signed in with the account that owns the NIFTY ML PRO sheet. Click **New project**.
2. Delete what is in the editor, paste all of `dashboard/WebApp.gs`, and name the project "Stock dashboard". Save.
3. Click **Deploy → New deployment**. Gear icon → **Web app**.
   - Execute as: **Me**
   - Who has access: **Only myself**
4. Click **Deploy**, then **Authorize access** (choose your account, Advanced → Go to Stock dashboard → Allow; it only reads the sheet).
5. Copy the **Web app URL** (ends in `/exec`). Open it on your phone in Chrome or Safari and use
   **Add to Home screen**, so it opens like an app.

If the phone shows "Sorry, unable to open the file", the browser is signed in to more than one Google account:
open the link in a tab where only this account is signed in (or sign the others out on the phone).

The page refreshes itself each weekday evening; there is nothing else to run. Later code changes need no new
deployment (the script never changes).
