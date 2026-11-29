/**
 * Stock dashboard web app (private). Paste into a NEW Apps Script project at script.google.com
 * (signed in with the Google account that owns the NIFTY ML PRO sheet), then
 * Deploy → New deployment → Web app → Execute as: Me, Who has access: Only myself.
 * The nse-engine writes the finished page into the hidden '🌐 DASHBOARD' tab after each evening run;
 * this script only reads that tab and shows it. No data leaves your Google account.
 */
const SHEET_ID = '1Q6qNcEnMXqM3m4ak04ElXMd-2acKK7O68nqRe3Rnvbs';   // the main NIFTY ML PRO sheet (same as the engine's SHEET_ID)
const TAB = '🌐 DASHBOARD';

function doGet() {
  const ws = SpreadsheetApp.openById(SHEET_ID).getSheetByName(TAB);
  let page = '<p style="font:16px sans-serif;padding:20px">The dashboard tab is not there yet. It appears after the next evening run (about 8:40 PM IST on weekdays).</p>';
  if (ws && ws.getLastRow() > 0) {
    page = ws.getRange(1, 1, ws.getLastRow(), 1).getValues().map(r => r[0]).join('');
  }
  return HtmlService.createHtmlOutput(page)
    .setTitle('Stock dashboard')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
