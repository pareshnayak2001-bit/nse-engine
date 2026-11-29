/**
 * Ask your stock data on Telegram
 *   "why is SBC in MID 10?"   "market mood today?"   "how far is GLAND from its stop?"   "why is TATAELXSI not in MID 10?"
 * Your own bot answers with Google Gemini, using ONLY the numbers your nse-engine writes every weekday evening
 * (hidden tab "🤖 BOT DATA" in your NIFTY ML PRO sheet). It answers only you.
 *
 * One-time setup (about 5 minutes) — use a NEW Apps Script project, not the Redbox one:
 *   1. script.google.com -> New project. Name it "Ask Bot". Delete the sample code, paste this whole file, Save.
 *   2. Project Settings (gear icon) -> Script properties -> Add these two:
 *        TELEGRAM_BOT_TOKEN = your bot's token (the same one Redbox uses; copy it from the Redbox project's Script properties)
 *        GEMINI_API_KEY     = your Gemini key (the same one in GitHub; or make one free at aistudio.google.com/apikey)
 *      Optional: TELEGRAM_CHAT_ID (copy it from the Redbox project too; otherwise step 4 finds it).
 *   3. Deploy -> New deployment -> gear -> Web app. Execute as: Me. Who has access: Anyone. Deploy, Allow access.
 *      Copy the Web app URL (ends in /exec) and add it as one more Script property:  WEBAPP_URL = that URL
 *   4. In Telegram, send "hi" to your bot. Then here, pick the function "setup" at the top and press Run.
 *      You get "✅ Ask bot connected" in Telegram. Ask anything.
 *
 * The Google account you use must be able to open the NIFTY ML PRO sheet (SHEET_ID below). If setup says it cannot,
 * share that sheet with this account (Viewer is enough).
 *
 * Other functions you can Run:
 *   testAsk     - answers TEST_QUESTION below in the log and in Telegram (no need to type in Telegram)
 *   checkBot    - shows whether Telegram reaches the bot (use it if a reply does not come)
 *   usePolling  - if replies repeat or never come, switch to checking every minute instead (slower, ~1 min)
 *   stop        - switches the bot off
 * After editing this code, use Deploy -> Manage deployments -> edit (pencil) -> Version: New version -> Deploy,
 * so the live bot runs the new code (the URL stays the same).
 */

var SHEET_ID = '1Q6qNcEnMXqM3m4ak04ElXMd-2acKK7O68nqRe3Rnvbs';   // NIFTY ML PRO (the sheet the engine writes to)
var TAB = '🤖 BOT DATA';
var MODELS = ['gemini-flash-latest', 'gemini-2.5-flash'];   // fallback if the model list cannot be read
var TEST_QUESTION = 'Market mood today, and what should the MID 10 system do?';
var HISTORY_TURNS = 3;    // remembers your last 3 questions for 30 minutes, so "and GLAND?" works

var SYSTEM = [
  'You answer questions from PARESH (an investor in India) on Telegram about his own stock system and market data.',
  'Use ONLY the DATA below. It is a snapshot his nse-engine wrote after the latest NSE close. Do not use outside knowledge for any number, price, news or rule.',
  'Rules for answering:',
  '- Quote the real numbers from the DATA (price, rank, score, % above stop, breadth %, dates). Say the date of the data once.',
  '- If the answer is not in the DATA, say plainly "That is not in my data" and say what the data does have. Never guess or invent a number.',
  '- "Why is X in MID 10": give its rank and score, which rule checks it passes (mid-cap size rank, liquidity, above 200-DMA, 50>200-DMA, near 52-week high, not too volatile), '
    + 'its 6m/12m returns and volatility, and its stop distance if it is held.',
  '- "Why is X not in MID 10": name the exact rule(s) it fails from its STOCKS line, or its rank if it passes but ranks below the top 10.',
  '- Market mood: use the market signal, breadth %, the MID 10 market rule (40% / 25% breadth), warnings, crash engine and sector strength.',
  '- No buy/sell advice of your own. You may say what the system rule does or would do (for example "the rule sells it if it closes at or below Rs X"). '
    + 'Fundamentals are information only and never change the picks. If asked for a tip outside the system, say the system does not cover it.',
  '- A stock symbol may be written loosely (tata elxsi = TATAELXSI). Match it to the symbol in the DATA; if several fit, ask which one.',
  '- Short and easy: under 120 words unless he asks for more. Plain text, no tables, no markdown symbols like ** or #. Simple bullet lines with "•" are fine. English.'
].join('\n');

// ---------------------------------------------------------------- setup

function setup() {
  var p = PropertiesService.getScriptProperties();
  var token = need_('TELEGRAM_BOT_TOKEN'); need_('GEMINI_API_KEY');
  var me = tg_('getMe', {});
  if (!me.ok) throw new Error('TELEGRAM_BOT_TOKEN is not accepted by Telegram: ' + JSON.stringify(me));
  if (!p.getProperty('TELEGRAM_CHAT_ID')) {
    tg_('deleteWebhook', {});                       // getUpdates only works without a webhook
    var upd = tg_('getUpdates', {timeout: 0});
    var chat = null;
    (upd.result || []).forEach(function (u) { var m = u.message; if (m && m.chat && m.chat.type === 'private') chat = m.chat.id; });
    if (!chat) throw new Error('No message found. Send "hi" to @' + me.result.username + ' in Telegram, then Run setup again. '
                               + '(Or add TELEGRAM_CHAT_ID in Script properties: copy it from your Redbox script.)');
    p.setProperty('TELEGRAM_CHAT_ID', String(chat));
  }
  var data = readData_();                           // fails here with a clear message if the sheet is not reachable
  var url = p.getProperty('WEBAPP_URL') || '';
  if (!/\/exec$/.test(url)) {
    try { url = ScriptApp.getService().getUrl() || ''; } catch (e) { url = ''; }
  }
  if (!/\/exec$/.test(url)) throw new Error('Deploy the script as a Web app first (step 3), then add Script property WEBAPP_URL = the URL ending in /exec.');
  var key = p.getProperty('HOOK_KEY');
  if (!key) { key = Utilities.getUuid().replace(/-/g, ''); p.setProperty('HOOK_KEY', key); }
  stopPolling_();
  var r = tg_('setWebhook', {url: url + '?k=' + key, allowed_updates: JSON.stringify(['message']), drop_pending_updates: true, max_connections: 1});
  if (!r.ok) throw new Error('Telegram refused the web app URL: ' + JSON.stringify(r));
  send_('✅ Ask bot connected. Your data is from: ' + data.asof + '\n\nTry: "market mood today?", "why is ' + data.example + ' in MID 10?", '
        + '"how far is ' + data.example + ' from its stop?", "why is TATAELXSI not in MID 10?"');
  Logger.log('Connected. Webhook set; data from ' + data.asof);
}

function stop() {
  tg_('deleteWebhook', {});
  stopPolling_();
  Logger.log('Bot switched off.');
}

function usePolling() {
  need_('TELEGRAM_BOT_TOKEN'); need_('GEMINI_API_KEY'); need_('TELEGRAM_CHAT_ID');
  tg_('deleteWebhook', {});
  stopPolling_();
  ScriptApp.newTrigger('poll').timeBased().everyMinutes(1).create();
  send_('✅ Ask bot now checks for your questions every minute (reply within about a minute).');
}

function checkBot() {
  var w = tg_('getWebhookInfo', {}).result || {};
  var polling = ScriptApp.getProjectTriggers().some(function (t) { return t.getHandlerFunction() === 'poll'; });
  Logger.log('Mode: ' + (w.url ? 'instant (web app)' : polling ? 'every minute (polling)' : 'OFF'));
  Logger.log('Waiting messages: ' + (w.pending_update_count || 0) + (w.last_error_message ? ' | last error: ' + w.last_error_message : ''));
  Logger.log('Data: ' + readData_().asof);
}

function testAsk() {
  var a = answer_(TEST_QUESTION);
  Logger.log(a);
  send_('🧪 ' + TEST_QUESTION + '\n\n' + a);
}

// ---------------------------------------------------------------- receiving messages

function doPost(e) {                                // Telegram calls this (webhook mode)
  try {
    if (!e || !e.parameter || e.parameter.k !== PropertiesService.getScriptProperties().getProperty('HOOK_KEY')) return ok_();
    handle_(JSON.parse(e.postData.contents));
  } catch (err) { console.error(err); }
  return ok_();
}

function doGet() { return ok_(); }

function poll() {                                   // polling mode (usePolling)
  var p = PropertiesService.getScriptProperties();
  var off = Number(p.getProperty('POLL_OFFSET') || 0);
  var r = tg_('getUpdates', {offset: off, timeout: 0, allowed_updates: JSON.stringify(['message'])});
  (r.result || []).forEach(function (u) {
    p.setProperty('POLL_OFFSET', String(u.update_id + 1));
    try { handle_(u); } catch (err) { console.error(err); }
  });
}

function handle_(u) {
  var p = PropertiesService.getScriptProperties();
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(25000)) return;
  try {                                             // Telegram may send the same message twice: answer once
    if (u.update_id <= Number(p.getProperty('LAST_UPDATE') || 0)) return;
    p.setProperty('LAST_UPDATE', String(u.update_id));
  } finally { lock.releaseLock(); }
  var m = u.message;
  if (!m || !m.chat) return;
  if (String(m.chat.id) !== String(p.getProperty('TELEGRAM_CHAT_ID'))) return;   // only you
  var q = String(m.text || '').trim();
  if (!q) return;
  if (/^\/(start|help)\b/i.test(q)) {
    send_('Ask me about your own data (updated every weekday evening):\n• market mood today?\n• why is SBC in MID 10?\n• why is TATAELXSI not in MID 10?\n'
          + '• how far is GLAND from its stop?\n• which sectors are strongest?\n• how are the paper portfolios doing?\n/new = forget the conversation');
    return;
  }
  if (/^\/new\b/i.test(q)) { CacheService.getScriptCache().remove('hist'); send_('Okay, fresh start.'); return; }
  tg_('sendChatAction', {chat_id: m.chat.id, action: 'typing'});
  var a;
  try { a = answer_(q.replace(/^\/ask\s*/i, '')); }
  catch (err) { a = '⚠ Could not answer just now: ' + String(err.message || err).slice(0, 300); }
  send_(a, m.message_id);
}

// ---------------------------------------------------------------- answering

function answer_(q) {
  var data = readData_();
  var cache = CacheService.getScriptCache();
  var hist = JSON.parse(cache.get('hist') || '[]');
  var contents = hist.concat([{role: 'user', parts: [{text: q}]}]);
  var a = gemini_(SYSTEM + '\n\n===== DATA =====\n' + data.text, contents);
  hist = contents.concat([{role: 'model', parts: [{text: a}]}]).slice(-2 * HISTORY_TURNS);
  try { cache.put('hist', JSON.stringify(hist), 1800); } catch (e) {}
  return a;
}

function models_() {                               // newest "flash" models this key can use (Google retires old ones often)
  var p = PropertiesService.getScriptProperties(), c = CacheService.getScriptCache();
  if (p.getProperty('GEMINI_MODEL')) return [p.getProperty('GEMINI_MODEL')];
  var hit = c.get('models'); if (hit) return JSON.parse(hit);
  var list = [];
  try {
    var r = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200',
                              {headers: {'x-goog-api-key': need_('GEMINI_API_KEY')}, muteHttpExceptions: true});
    (JSON.parse(r.getContentText()).models || []).forEach(function (m) {
      var n = String(m.name).replace('models/', '');
      if ((m.supportedGenerationMethods || []).indexOf('generateContent') < 0) return;
      if (!/^gemini-[\d.]+-flash(-latest)?$|^gemini-flash-latest$/.test(n)) return;   // plain flash models only (no lite / image / tts / preview)
      list.push(n);
    });
  } catch (e) {}
  var ver = function (n) { var m = n.match(/gemini-([\d.]+)/); return m ? parseFloat(m[1]) : 0; };
  list.sort(function (a, b) { return ver(b) - ver(a); });
  list = list.concat(MODELS.filter(function (m) { return list.indexOf(m) < 0; }));
  c.put('models', JSON.stringify(list), 21600);
  return list;
}

function gemini_(system, contents) {
  var key = need_('GEMINI_API_KEY'), errs = [], list = models_().slice();
  var good = PropertiesService.getScriptProperties().getProperty('GOOD_MODEL');   // the model that answered last time goes first (some are slow)
  if (good) list = [good].concat(list.filter(function (m) { return m !== good; }));
  for (var i = 0; i < list.length && i < 4; i++) {
    var body = {systemInstruction: {parts: [{text: system}]}, contents: contents,
                generationConfig: {temperature: 0.2, maxOutputTokens: 4096}};
    var v = parseFloat((list[i].match(/gemini-([\d.]+)/) || [0, 0])[1]);
    if (v >= 3 || /latest/.test(list[i])) body.generationConfig.thinkingConfig = {thinkingLevel: 'low'};
    else if (v >= 2.5) body.generationConfig.thinkingConfig = {thinkingBudget: 512};
    var r;
    try {
      r = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/models/' + list[i] + ':generateContent',
        {method: 'post', contentType: 'application/json', headers: {'x-goog-api-key': key}, payload: JSON.stringify(body), muteHttpExceptions: true});
    } catch (e) { errs.push(list[i] + ': ' + String(e.message || e).slice(0, 80)); continue; }
    var code = r.getResponseCode(), j = {};
    try { j = JSON.parse(r.getContentText()); } catch (e) {}
    if (code === 200) {
      var parts = (((j.candidates || [])[0] || {}).content || {}).parts || [];
      var text = parts.filter(function (x) { return x.text && !x.thought; }).map(function (x) { return x.text; }).join('').trim();
      if (text) { PropertiesService.getScriptProperties().setProperty('GOOD_MODEL', list[i]); console.log('answered by ' + list[i]); return text.replace(/\*\*/g, '').replace(/^#+\s*/gm, ''); }
      errs.push(list[i] + ': empty answer (' + (((j.candidates || [])[0] || {}).finishReason || 'no reason') + ')');
    } else {
      errs.push(list[i] + ': ' + code + ' ' + String((j.error || {}).message || r.getContentText()).slice(0, 120));
      if (code === 400 && /API key/i.test(r.getContentText())) break;   // bad key: other models fail the same way
      if (code === 404) CacheService.getScriptCache().remove('models');
    }
  }
  throw new Error('Gemini: ' + errs.join(' | '));
}

function readData_() {
  var c = CacheService.getScriptCache(), n = Number(c.get('data_n') || 0);
  if (n) {
    var parts = [];
    for (var i = 0; i < n; i++) { var x = c.get('data_' + i); if (x === null) { parts = null; break; } parts.push(x); }
    if (parts) return JSON.parse(parts.join(''));
  }
  var ss;
  try { ss = SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('SHEET_ID') || SHEET_ID); }
  catch (e) { throw new Error('This Google account cannot open the NIFTY ML PRO sheet. Share it with this account (Viewer), or install the bot from the account that owns it.'); }
  var sh = ss.getSheetByName(TAB);
  if (!sh) throw new Error('Tab "' + TAB + '" not found yet. The engine writes it after the weekday evening run (or run the GitHub workflow once).');
  var v = sh.getDataRange().getValues().slice(1), by = {}, order = [];
  v.forEach(function (r) { var k = String(r[0]); if (!k) return; if (!by[k]) { by[k] = ''; order.push(k); } by[k] += String(r[1]); });
  var text = order.map(function (k) { return '=== ' + k + ' ===\n' + by[k]; }).join('\n\n');
  var asof = (by.INFO || '').replace(/^Snapshot written /, '').split(' from the')[0] || 'unknown date';
  var ex = ((by.MID10 || '').match(/\n {2}([A-Z0-9&-]+), \d{4}-\d\d-\d\d/) || (by.MID10 || '').match(/([A-Z0-9&-]+) \(rank 1\)/) || [])[1] || 'SBC';
  var out = {text: text, asof: asof, example: ex};
  try {                                              // keep it 10 minutes (cache values are max 100 KB each)
    var s = JSON.stringify(out), size = 90000, k = Math.ceil(s.length / size), kv = {};
    for (var j = 0; j < k; j++) kv['data_' + j] = s.slice(j * size, (j + 1) * size);
    kv.data_n = String(k);
    c.putAll(kv, 600);
  } catch (e) {}
  return out;
}

// ---------------------------------------------------------------- helpers

function send_(text, replyTo) {
  var chat = need_('TELEGRAM_CHAT_ID');
  for (var i = 0; i < text.length; i += 3900) {
    var payload = {chat_id: chat, text: text.slice(i, i + 3900), disable_web_page_preview: 'true'};
    if (replyTo && i === 0) payload.reply_to_message_id = String(replyTo);
    tg_('sendMessage', payload);
  }
}

function tg_(method, payload) {
  var r = UrlFetchApp.fetch('https://api.telegram.org/bot' + need_('TELEGRAM_BOT_TOKEN') + '/' + method,
                            {method: 'post', payload: payload, muteHttpExceptions: true});
  try { return JSON.parse(r.getContentText()); } catch (e) { return {ok: false, error: r.getContentText()}; }
}

function need_(k) {
  var v = PropertiesService.getScriptProperties().getProperty(k);
  if (!v) throw new Error('Add ' + k + ' in Project Settings -> Script properties first.');
  return v.trim();
}

function stopPolling_() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'poll') ScriptApp.deleteTrigger(t); });
}

function ok_() { return ContentService.createTextOutput('ok'); }
