// Runs AskBot.gs in Node with stand-ins for the Google services, against state/bot_context.txt and the real Gemini API.
// Telegram is not called: replies are printed. Usage: GEMINI_API_KEY=... node telegram_bot/test_askbot.js "question" ...
const fs = require('fs'), path = require('path'), vm = require('vm'), { execFileSync } = require('child_process');
const props = { TELEGRAM_BOT_TOKEN: 'test', GEMINI_API_KEY: process.env.GEMINI_API_KEY || '', TELEGRAM_CHAT_ID: '42', HOOK_KEY: 'k' };
const cache = {};
const ctx = fs.readFileSync(path.join(__dirname, '..', 'state', 'bot_context.txt'), 'utf8');
const rows = [['section', 'text']];
ctx.split(/\n\n(?==== )/).forEach(block => {
  const m = block.match(/^=== (\w+) ===\n([\s\S]*)$/); if (!m) return;
  for (let i = 0; i < Math.max(1, m[2].length); i += 40000) rows.push([m[1], m[2].slice(i, i + 40000)]);
});
const sent = [];
const sandbox = {
  console, JSON, Math, String, Number, Date,
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] || null, setProperty: (k, v) => { props[k] = v; } }) },
  CacheService: { getScriptCache: () => ({ get: k => (k in cache ? cache[k] : null), put: (k, v) => { cache[k] = v; }, putAll: o => Object.assign(cache, o), remove: k => { delete cache[k]; } }) },
  LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock: () => {} }) },
  SpreadsheetApp: { openById: () => ({ getSheetByName: () => ({ getDataRange: () => ({ getValues: () => rows }) }) }) },
  ContentService: { createTextOutput: t => t },
  Logger: { log: x => console.log(x) },
  Utilities: { getUuid: () => 'u-u-i-d' },
  ScriptApp: { getProjectTriggers: () => [] },
  UrlFetchApp: {
    fetch: (url, o) => {
      if (url.includes('api.telegram.org')) {
        if (/sendMessage$/.test(url)) sent.push(o.payload.text);
        return { getResponseCode: () => 200, getContentText: () => '{"ok":true,"result":{}}' };
      }
      o = o || {}; const post = o.method === 'post';
      const args = ['-sS', '--max-time', '60', '-w', '\n%{http_code}', url];
      if (post) args.push('-X', 'POST', '-H', 'Content-Type: application/json', '--data-binary', '@-');
      Object.entries(o.headers || {}).forEach(([k, v]) => args.push('-H', `${k}: ${v}`));
      const out = execFileSync('curl', args, { input: post ? o.payload : '', maxBuffer: 1 << 26 }).toString();
      const i = out.lastIndexOf('\n');
      return { getResponseCode: () => Number(out.slice(i + 1)), getContentText: () => out.slice(0, i) };
    }
  }
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'AskBot.gs'), 'utf8'), sandbox);
let id = 1;
const qs = process.argv.slice(2);
// a duplicate delivery (Telegram retry) and a stranger's chat must both be ignored
sandbox.doPost({ parameter: { k: 'k' }, postData: { contents: JSON.stringify({ update_id: 1, message: { message_id: 1, chat: { id: 7 }, text: 'hi' } }) } });
if (sent.length) throw new Error('answered a stranger');
sandbox.doPost({ parameter: { k: 'bad' }, postData: { contents: JSON.stringify({ update_id: 2, message: { message_id: 1, chat: { id: 42 }, text: 'hi' } }) } });
if (sent.length) throw new Error('accepted a wrong key');
for (const q of qs) {
  id++;
  const t0 = Date.now(); const n = sent.length;
  const u = { parameter: { k: 'k' }, postData: { contents: JSON.stringify({ update_id: id + 10, message: { message_id: id, chat: { id: 42 }, text: q } }) } };
  console.log(`asking: ${q}`); sandbox.doPost(u); sandbox.doPost(u);         // second copy = Telegram retry
  if (sent.length - n !== 1) throw new Error(`expected 1 reply, got ${sent.length - n}`);
  console.log(`\n### Q: ${q}  (${((Date.now() - t0) / 1000).toFixed(1)} s, ${sent[sent.length - 1].split(/\s+/).length} words)\n${sent[sent.length - 1]}`);
}
console.log('models tried first:', sandbox.models_().slice(0, 4).join(', '));
console.log(`\ncontext ${ctx.length} chars; ${qs.length} questions OK`);
