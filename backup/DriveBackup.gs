/**
 * Weekly backup of the nse-engine repo (picks, paper portfolios, holdings, signals, logs, code) into Google Drive.
 * Free: runs in your own Google account. The repo is public, so no GitHub token is needed.
 * Setup (once): paste this into a new Apps Script project, run setup(), allow the permissions. That's all.
 * Keeps the last 8 weekly copies in the Drive folder "nse-engine backups" (about 9 MB each).
 */
var REPO = 'pareshnayak2001-bit/nse-engine';
var FOLDER = 'nse-engine backups';
var KEEP = 8;

function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('backupNow').timeBased().onWeekDay(ScriptApp.WeekDay.SUNDAY).atHour(10).create();
  backupNow();   // first copy straight away, so you can see it in Drive
}

function backupNow() {
  var url = 'https://codeload.github.com/' + REPO + '/zip/refs/heads/main';
  var res = UrlFetchApp.fetch(url, { muteHttpExceptions: true, followRedirects: true });
  if (res.getResponseCode() !== 200) throw new Error('GitHub answered ' + res.getResponseCode());
  var it = DriveApp.getFoldersByName(FOLDER);
  var folder = it.hasNext() ? it.next() : DriveApp.createFolder(FOLDER);
  var name = 'nse-engine_' + Utilities.formatDate(new Date(), 'Asia/Kolkata', 'yyyy-MM-dd') + '.zip';
  folder.createFile(res.getBlob().setName(name));
  var files = [], f = folder.getFiles();
  while (f.hasNext()) files.push(f.next());
  files.sort(function (a, b) { return b.getDateCreated() - a.getDateCreated(); });
  files.slice(KEEP).forEach(function (x) { x.setTrashed(true); });
  Logger.log('saved ' + name + ' (' + Math.round(res.getBlob().getBytes().length / 1e6) + ' MB)');
}
