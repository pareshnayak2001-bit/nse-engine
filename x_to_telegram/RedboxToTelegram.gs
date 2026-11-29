/**
 * RedboxGlobal India (@REDBOXINDIA on X)  ->  your Telegram bot
 *
 * Runs free inside Google Apps Script, checks every 1 minute.
 * Reads the posts through public Nitter mirrors (X itself has no free feed),
 * so it needs no X login and no X API key.
 *
 * One-time setup (about 3 minutes):
 *   1. Project Settings (gear icon) -> Script properties -> Add:
 *        TELEGRAM_BOT_TOKEN = the token BotFather gave you (/mybots -> your bot -> API Token)
 *   2. Open Telegram and send any message (e.g. "hi") to your bot.
 *   3. Back here, choose the function "setup" at the top and press Run. Allow access.
 *      You get a "Connected" message in Telegram with the latest Redbox post.
 *   Done. It now checks every minute, day and night.
 *
 * Other functions you can Run:
 *   testNow  - sends the 3 latest posts again (to check formatting)
 *   stop     - switches the 1-minute check off
 */

var HANDLE = 'REDBOXINDIA';

// Public Nitter mirrors that served @REDBOXINDIA on 29 Nov 2026 come first.
// The script rotates through them and skips any that fail.
var MIRRORS = [
  'nitter.netbub.com',
  'nitter.mie.foundation',
  'nitter.kareem.one',
  'nitter.pp.ua',
  'nitter.ip6arpa.uk',
  'nitter.jaydenha.uk',
  'nitter.tiekoetter.com',
  'nitter.privacyredirect.com'
];

var ALERT_AFTER_MIN = 30;   // warn once in Telegram if every mirror fails this long

// ---------------------------------------------------------------- setup / stop

function setup() {
  var p = PropertiesService.getScriptProperties();
  var token = p.getProperty('TELEGRAM_BOT_TOKEN');
  if (!token) throw new Error('Add TELEGRAM_BOT_TOKEN in Project Settings -> Script properties first.');

  if (!p.getProperty('TELEGRAM_CHAT_ID')) {
    var upd = JSON.parse(UrlFetchApp.fetch('https://api.telegram.org/bot' + token + '/getUpdates',
                                           {muteHttpExceptions: true}).getContentText());
    var chat = null;
    (upd.result || []).forEach(function (u) {
      var m = u.message || u.channel_post || u.my_chat_member;
      if (m && m.chat) chat = m.chat.id;
    });
    if (!chat) throw new Error('No message found. Send "hi" to your bot in Telegram, then Run setup again. ' +
                               '(Or add TELEGRAM_CHAT_ID in Script properties yourself.)');
    p.setProperty('TELEGRAM_CHAT_ID', String(chat));
  }

  var feed = fetchFeed_();
  if (!feed) throw new Error('No mirror answered right now. Run setup again in a few minutes.');
  var newest = newest_(feed.items);   // the top item can be an old pinned post
  p.setProperty('LAST_ID', newest ? newest.id : '0');
  p.deleteProperty('FAIL_SINCE');
  p.deleteProperty('FAIL_ALERTED');

  stop();
  ScriptApp.newTrigger('check').timeBased().everyMinutes(1).create();

  sendTelegram_('✅ <b>Redbox → Telegram connected.</b>\nNew @' + HANDLE + ' posts will arrive here within about a minute ' +
                'of the mirror seeing them (mirror: ' + feed.mirror + ').' +
                (newest ? '\n\nLatest post:\n' + format_(newest) : ''));
}

function stop() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'check') ScriptApp.deleteTrigger(t);
  });
}

function testNow() {
  var feed = fetchFeed_();
  if (!feed) throw new Error('No mirror answered right now.');
  feed.items.slice().sort(function (a, b) { return idGreater_(a.id, b.id) ? -1 : 1; })
           .slice(0, 3).reverse().forEach(function (it) { sendTelegram_(format_(it)); });
}

// ---------------------------------------------------------------- every minute

function check() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;           // previous run still busy
  try {
    var p = PropertiesService.getScriptProperties();
    var feed = fetchFeed_();
    if (!feed) { noteFailure_(p); return; }
    noteSuccess_(p, feed.mirror);

    var last = p.getProperty('LAST_ID') || '0';
    var fresh = feed.items.filter(function (it) { return idGreater_(it.id, last); });
    if (!fresh.length) return;
    fresh.sort(function (a, b) { return idGreater_(a.id, b.id) ? 1 : -1; });   // oldest first
    if (fresh.length > 15) fresh = fresh.slice(-15);                          // never flood
    for (var i = 0; i < fresh.length; i++) {
      sendTelegram_(format_(fresh[i]));
      p.setProperty('LAST_ID', fresh[i].id);
    }
  } finally {
    lock.releaseLock();
  }
}

// ---------------------------------------------------------------- feed

function fetchFeed_() {
  var p = PropertiesService.getScriptProperties();
  var start = Number(p.getProperty('MIRROR_IDX') || 0) % MIRRORS.length;
  for (var k = 0; k < MIRRORS.length; k++) {
    var idx = (start + k) % MIRRORS.length;
    var host = MIRRORS[idx];
    try {
      var r = UrlFetchApp.fetch('https://' + host + '/' + HANDLE + '/rss?_=' + Date.now(), {
        muteHttpExceptions: true, followRedirects: true,
        headers: {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) RSS reader'}
      });
      if (r.getResponseCode() !== 200) continue;
      var items = parseRss_(r.getContentText());
      if (!items.length) continue;
      p.setProperty('MIRROR_IDX', String((idx + 1) % MIRRORS.length));   // spread load across mirrors
      return {mirror: host, items: items};
    } catch (e) { /* try next mirror */ }
  }
  return null;
}

function parseRss_(xml) {
  var out = [];
  var re = /<item>([\s\S]*?)<\/item>/g, m;
  while ((m = re.exec(xml)) !== null) {
    var block = m[1];
    var link = tag_(block, 'link');
    var idm = /\/status\/(\d+)/.exec(link);
    if (!idm) continue;
    out.push({
      id: idm[1],
      title: decode_(tag_(block, 'title')),
      html: html_(block),
      creator: decode_(tag_(block, 'dc:creator')),
      date: tag_(block, 'pubDate')
    });
  }
  return out;
}

function tag_(block, name) {
  var m = new RegExp('<' + name + '[^>]*>([\\s\\S]*?)</' + name + '>').exec(block);
  if (!m) return '';
  return m[1].replace(/^<!\[CDATA\[/, '').replace(/\]\]>$/, '').trim();
}

function html_(block) {          // CDATA holds real HTML; otherwise the HTML is entity-encoded once
  var m = /<description[^>]*>([\s\S]*?)<\/description>/.exec(block);
  if (!m) return '';
  var raw = m[1].trim();
  var c = /^<!\[CDATA\[([\s\S]*)\]\]>$/.exec(raw);
  return c ? c[1] : decode_(raw);
}

function decode_(s) {
  return s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"')
          .replace(/&#39;|&apos;/g, "'").replace(/&amp;/g, '&');
}

// ---------------------------------------------------------------- message

function format_(it) {
  // Text from the HTML body keeps line breaks; fall back to the title.
  var text = it.html
    .replace(/<br\s*\/?>/gi, '\n').replace(/<\/p>/gi, '\n')
    .replace(/<img[^>]*>/gi, '').replace(/<[^>]+>/g, '')
    .replace(/\n{3,}/g, '\n\n').trim();
  text = decode_(text);
  if (!text) text = it.title;
  var isRt = /^RT by /i.test(it.title) || (it.creator && it.creator.replace('@', '').toUpperCase() !== HANDLE);
  var hasPic = /<img/i.test(it.html);
  var when = it.date ? Utilities.formatDate(new Date(it.date), 'Asia/Kolkata', 'd MMM, h:mm a') : '';
  var head = (isRt ? '🔁 <b>Redbox reposted ' + esc_(it.creator) + '</b>' : '🟥 <b>RedboxGlobal</b>') +
             (when ? ' · ' + when : '');
  if (text.length > 3500) text = text.slice(0, 3500) + '…';
  return head + '\n' + esc_(text) + (hasPic ? '\n🖼 picture in post' : '') +
         '\n<a href="https://x.com/' + HANDLE + '/status/' + it.id + '">Open on X</a>';
}

function esc_(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function sendTelegram_(html) {
  var p = PropertiesService.getScriptProperties();
  var token = p.getProperty('TELEGRAM_BOT_TOKEN'), chat = p.getProperty('TELEGRAM_CHAT_ID');
  var r = UrlFetchApp.fetch('https://api.telegram.org/bot' + token + '/sendMessage', {
    method: 'post', muteHttpExceptions: true,
    payload: {chat_id: chat, text: html, parse_mode: 'HTML', disable_web_page_preview: 'false'}
  });
  if (r.getResponseCode() !== 200) {          // retry as plain text if Telegram rejects the HTML
    UrlFetchApp.fetch('https://api.telegram.org/bot' + token + '/sendMessage', {
      method: 'post', muteHttpExceptions: true,
      payload: {chat_id: chat, text: html.replace(/<[^>]+>/g, '')}
    });
  }
}

// ---------------------------------------------------------------- health

function noteFailure_(p) {
  var since = Number(p.getProperty('FAIL_SINCE') || 0);
  if (!since) { p.setProperty('FAIL_SINCE', String(Date.now())); return; }
  if (!p.getProperty('FAIL_ALERTED') && Date.now() - since > ALERT_AFTER_MIN * 60000) {
    sendTelegram_('⚠️ Redbox feed: every mirror has failed for ' + ALERT_AFTER_MIN +
                  ' min. Posts may be late. Use the X app bell for @' + HANDLE + ' meanwhile.');
    p.setProperty('FAIL_ALERTED', '1');
  }
}

function noteSuccess_(p, mirror) {
  if (p.getProperty('FAIL_ALERTED')) sendTelegram_('✅ Redbox feed is working again (' + mirror + ').');
  p.deleteProperty('FAIL_SINCE');
  p.deleteProperty('FAIL_ALERTED');
}

function newest_(items) {
  var best = null;
  items.forEach(function (it) { if (!best || idGreater_(it.id, best.id)) best = it; });
  return best;
}

function idGreater_(a, b) {          // tweet ids are too big for JS numbers: compare as strings
  a = String(a); b = String(b);
  if (a.length !== b.length) return a.length > b.length;
  return a > b;
}
