/**
 * Trader posts on X  ->  your Telegram NEWS bot
 *   @finallynitin  (Nitin R: market breadth, big deals, FII flows)
 *   @iManasArora   (Manas Arora: swing setups, risk management)
 *
 * Free: runs inside Google Apps Script and reads the posts through public Nitter mirrors
 * (X has no free feed / API). No X login, no X key, no server.
 * Checks every 5 minutes. Expect posts 5-15 min after they appear on X.
 * Charts are sent as pictures. Reposts are skipped (change SKIP_REPOSTS below).
 *
 * One-time setup (about 3 minutes), in a NEW Apps Script project (script.google.com -> New project),
 * separate from the Redbox one:
 *   1. Paste this whole file in place of the sample code. Save.
 *   2. Project Settings (gear icon) -> Script properties -> Add:
 *        TELEGRAM_BOT_TOKEN = the token of your NEWS bot (BotFather -> /mybots -> news bot -> API Token)
 *   3. In Telegram, send "hi" to the news bot.
 *   4. Back here, choose "setup" at the top and press Run. Allow access.
 *      You get a "connected" message with each trader's latest post.
 *
 * Add or remove people: edit HANDLES below, Save, Run setup again.
 * Other functions: testNow (sends the 2 latest posts of each person again), stop (switches the check off).
 */

var HANDLES = {
  'finallynitin': '📊 Nitin R',
  'iManasArora':  '🎯 Manas Arora'
};
var SKIP_REPOSTS = true;     // true = only their own posts and quotes
var EVERY_MIN = 5;           // 1, 5, 10, 15 or 30

// Mirrors that answered from the cloud on 9 Dec 2026 come first; the script rotates and skips failures.
var MIRRORS = [
  'nitter.mie.foundation',
  'nitter.catsarch.com',
  'nitter.netbub.com',
  'nitter.kareem.one',
  'nitter.tiekoetter.com',
  'nitter.privacyredirect.com',
  'nitter.space',
  'nitter.poast.org'
];
var ALERT_AFTER_MIN = 120;   // warn once if no mirror works this long

// ---------------------------------------------------------------- setup / stop

function setup() {
  var p = PropertiesService.getScriptProperties();
  var token = p.getProperty('TELEGRAM_BOT_TOKEN');
  if (!token) throw new Error('Add TELEGRAM_BOT_TOKEN (news bot) in Project Settings -> Script properties first.');
  if (!p.getProperty('TELEGRAM_CHAT_ID')) {
    var upd = JSON.parse(UrlFetchApp.fetch('https://api.telegram.org/bot' + token + '/getUpdates',
                                           {muteHttpExceptions: true}).getContentText());
    var chat = null;
    (upd.result || []).forEach(function (u) {
      var m = u.message || u.channel_post || u.my_chat_member;
      if (m && m.chat) chat = m.chat.id;
    });
    if (!chat) throw new Error('No message found. Send "hi" to your news bot in Telegram, then Run setup again. ' +
                               '(Or add TELEGRAM_CHAT_ID in Script properties yourself.)');
    p.setProperty('TELEGRAM_CHAT_ID', String(chat));
  }
  var lines = [], latest = [];
  Object.keys(HANDLES).forEach(function (h, i) {
    if (i) Utilities.sleep(4000);                      // mirrors refuse two fast calls
    var feed = fetchFeed_(h);
    if (!feed) { lines.push('⚠️ @' + h + ': no mirror answered yet (it will keep trying)'); return; }
    var items = keep_(h, feed.items), newest = newest_(feed.items);
    p.setProperty('LAST_' + h, newest ? newest.id : '0');
    lines.push('✅ @' + h + ' (via ' + feed.mirror + ')');
    var top = newest_(items); if (top) latest.push([h, top]);
  });
  p.deleteProperty('FAIL_SINCE'); p.deleteProperty('FAIL_ALERTED');
  stop();
  ScriptApp.newTrigger('check').timeBased().everyMinutes(EVERY_MIN).create();
  send_('🧑‍💼 <b>Trader posts → Telegram connected.</b> Checks every ' + EVERY_MIN + ' min.\n' + lines.join('\n') +
        (latest.length ? '\n\nLatest posts follow.' : ''));
  latest.forEach(function (x) { post_(x[0], x[1]); });
}

function stop() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'check') ScriptApp.deleteTrigger(t);
  });
}

function testNow() {
  Object.keys(HANDLES).forEach(function (h, i) {
    if (i) Utilities.sleep(4000);
    var feed = fetchFeed_(h); if (!feed) { send_('⚠️ @' + h + ': no mirror answered'); return; }
    keep_(h, feed.items).sort(byId_).slice(-2).forEach(function (it) { post_(h, it); });
  });
}

// ---------------------------------------------------------------- every few minutes

function check() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;
  try {
    var p = PropertiesService.getScriptProperties(), anyOk = false;
    Object.keys(HANDLES).forEach(function (h, i) {
      if (i) Utilities.sleep(4000);
      var feed = fetchFeed_(h);
      if (!feed) return;
      anyOk = true;
      var last = p.getProperty('LAST_' + h) || '0';
      var fresh = feed.items.filter(function (it) { return idGreater_(it.id, last); }).sort(byId_);
      if (!fresh.length) return;
      p.setProperty('LAST_' + h, fresh[fresh.length - 1].id);
      keep_(h, fresh).slice(-8).forEach(function (it) { post_(h, it); });   // never flood
    });
    if (anyOk) noteSuccess_(p); else noteFailure_(p);
  } finally { lock.releaseLock(); }
}

// ---------------------------------------------------------------- feed

function fetchFeed_(handle) {
  var p = PropertiesService.getScriptProperties();
  var start = Number(p.getProperty('MIRROR_IDX') || 0) % MIRRORS.length;
  for (var k = 0; k < MIRRORS.length; k++) {
    var idx = (start + k) % MIRRORS.length, host = MIRRORS[idx];
    try {
      var r = UrlFetchApp.fetch('https://' + host + '/' + handle + '/rss?_=' + Date.now(), {
        muteHttpExceptions: true, followRedirects: true,
        headers: {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) RSS reader'}
      });
      if (r.getResponseCode() === 429) {                 // busy: wait a little and ask once more
        Utilities.sleep(8000);
        r = UrlFetchApp.fetch('https://' + host + '/' + handle + '/rss?_=' + Date.now(),
                              {muteHttpExceptions: true, followRedirects: true, headers: {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) RSS reader'}});
      }
      if (r.getResponseCode() !== 200) continue;
      var items = parseRss_(r.getContentText());
      if (!items.length) continue;
      if (k) p.setProperty('MIRROR_IDX', String(idx));   // remember the mirror that worked
      return {mirror: host, items: items};
    } catch (e) { /* next mirror */ }
  }
  p.setProperty('MIRROR_IDX', String((start + 1) % MIRRORS.length));
  return null;
}

function keep_(handle, items) {      // drop reposts of other people (quotes stay)
  if (!SKIP_REPOSTS) return items;
  return items.filter(function (it) {
    return !(/^RT by /i.test(it.title) || (it.creator && it.creator.replace('@', '').toLowerCase() !== handle.toLowerCase()));
  });
}

function parseRss_(xml) {
  var out = [], re = /<item>([\s\S]*?)<\/item>/g, m;
  while ((m = re.exec(xml)) !== null) {
    var b = m[1], idm = /\/status\/(\d+)/.exec(tag_(b, 'link'));
    if (!idm) continue;
    out.push({id: idm[1], title: decode_(tag_(b, 'title')), html: html_(b), creator: decode_(tag_(b, 'dc:creator')), date: tag_(b, 'pubDate')});
  }
  return out;
}

function tag_(b, name) {
  var m = new RegExp('<' + name + '[^>]*>([\\s\\S]*?)</' + name + '>').exec(b);
  return m ? m[1].replace(/^<!\[CDATA\[/, '').replace(/\]\]>$/, '').trim() : '';
}
function html_(b) {
  var m = /<description[^>]*>([\s\S]*?)<\/description>/.exec(b);
  if (!m) return '';
  var raw = m[1].trim(), c = /^<!\[CDATA\[([\s\S]*)\]\]>$/.exec(raw);
  return c ? c[1] : decode_(raw);
}
function decode_(s) {
  return s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&amp;/g, '&');
}

// ---------------------------------------------------------------- message

function pictures_(html) {           // Nitter's /pic/media%2FXXX.jpg -> the public X image server
  var out = [], re = /<img[^>]+src="([^"]+)"/gi, m;
  while ((m = re.exec(html)) !== null) {
    var u = decodeURIComponent(m[1]), mm = /media\/([^?&"]+?)(\.(jpg|png|jpeg|webp))?(\?|$|&)/i.exec(u);
    if (mm) out.push('https://pbs.twimg.com/media/' + mm[1] + '.' + (mm[3] || 'jpg') + '?name=large');
    else if (/pbs\.twimg\.com/.test(u)) out.push(u);
  }
  return out;
}

function post_(handle, it) {
  var text = decode_(it.html.replace(/<footer>[\s\S]*?<\/footer>/gi, '').replace(/<hr\s*\/?>\s*<blockquote>/gi, '\n\n↪ quoting:\n')
                            .replace(/<br\s*\/?>/gi, '\n').replace(/<\/p>/gi, '\n').replace(/<img[^>]*>/gi, '')
                            .replace(/<[^>]+>/g, '').replace(/\n{3,}/g, '\n\n').trim()) || it.title;
  var when = it.date ? Utilities.formatDate(new Date(it.date), 'Asia/Kolkata', 'd MMM, h:mm a') : '';
  var head = '<b>' + esc_(HANDLES[handle] || '@' + handle) + '</b> · @' + handle + (when ? ' · ' + when : '');
  var link = '\n<a href="https://x.com/' + handle + '/status/' + it.id + '">Open on X</a>';
  var pics = pictures_(it.html);
  if (text.length > 3500) text = text.slice(0, 3500) + '…';
  var msg = head + '\n' + esc_(text) + link;
  if (pics.length && msg.length <= 1000 && photo_(pics[0], msg)) return;
  if (pics.length && photo_(pics[0], head + link)) { send_(esc_(text)); return; }
  send_(msg + (pics.length ? '\n🖼 picture in post' : ''));
}

function esc_(s) { return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

function api_(method, payload) {
  var p = PropertiesService.getScriptProperties();
  payload.chat_id = p.getProperty('TELEGRAM_CHAT_ID');
  return UrlFetchApp.fetch('https://api.telegram.org/bot' + p.getProperty('TELEGRAM_BOT_TOKEN') + '/' + method,
                           {method: 'post', muteHttpExceptions: true, payload: payload});
}
function photo_(url, caption) {
  return api_('sendPhoto', {photo: url, caption: caption, parse_mode: 'HTML'}).getResponseCode() === 200;
}
function send_(html) {
  if (api_('sendMessage', {text: html, parse_mode: 'HTML', disable_web_page_preview: 'true'}).getResponseCode() !== 200)
    api_('sendMessage', {text: html.replace(/<[^>]+>/g, '')});   // plain text if Telegram rejects the HTML
}

// ---------------------------------------------------------------- health

function noteFailure_(p) {
  var since = Number(p.getProperty('FAIL_SINCE') || 0);
  if (!since) { p.setProperty('FAIL_SINCE', String(Date.now())); return; }
  if (!p.getProperty('FAIL_ALERTED') && Date.now() - since > ALERT_AFTER_MIN * 60000) {
    send_('⚠️ Trader posts: every X mirror has failed for ' + Math.round(ALERT_AFTER_MIN / 60) +
          ' h. Free mirrors come and go. Use the X app bell on these accounts meanwhile.');
    p.setProperty('FAIL_ALERTED', '1');
  }
}
function noteSuccess_(p) {
  if (p.getProperty('FAIL_ALERTED')) send_('✅ Trader posts feed is working again.');
  p.deleteProperty('FAIL_SINCE'); p.deleteProperty('FAIL_ALERTED');
}

function newest_(items) { var b = null; items.forEach(function (it) { if (!b || idGreater_(it.id, b.id)) b = it; }); return b; }
function byId_(a, b) { return idGreater_(a.id, b.id) ? 1 : -1; }
function idGreater_(a, b) { a = String(a); b = String(b); return a.length !== b.length ? a.length > b.length : a > b; }
