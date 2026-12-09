// Temporary end-to-end test for the app's 🔍 Analyse (Gemini) card: real app, real GitHub data, real Gemini key (secret),
// Upstox candles replaced by Yahoo daily prices (no Upstox token in CI). Writes screenshots + the answer to ./out.
const { chromium, devices } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path');
const APP = process.argv[2], SYM = process.argv[3] || 'SHILPAMED', OUT = 'out/' + SYM;
fs.mkdirSync(OUT, { recursive: true });
(async () => {
  let candles = [];
  for (const h of ['query1', 'query2']) try {
    const r = await fetch(`https://${h}.finance.yahoo.com/v8/finance/chart/${SYM}.NS?range=2y&interval=1d`, { headers: { 'User-Agent': 'Mozilla/5.0' } });
    const j = await r.json(), q = j.chart.result[0], o = q.indicators.quote[0];
    candles = q.timestamp.map((t, i) => [new Date(t * 1000 + 5.5 * 3600e3).toISOString().slice(0, 10) + 'T00:00:00+05:30', o.open[i], o.high[i], o.low[i], o.close[i], o.volume[i], 0]).filter(c => c[4] != null).reverse();
    if (candles.length) break; } catch (e) { console.log('yahoo', h, e.message); }
  console.log('daily candles', candles.length);
  const srv = http.createServer((q, s) => { let f = path.join(APP, decodeURIComponent(q.url.split('?')[0])); if (f.endsWith('/')) f += 'index.html';
    fs.readFile(f, (e, d) => { if (e) { s.writeHead(404); return s.end(); } s.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : f.endsWith('.js') ? 'text/javascript' : 'application/octet-stream' }); s.end(d); }); }).listen(8080);
  const b = await chromium.launch();
  const init = (ls) => ls;
  async function run(opts, name, ls) {
    const ctx = await b.newContext({ ...opts, serviceWorkers: 'block' });
    await ctx.addInitScript(o => { for (const [k, v] of Object.entries(o)) localStorage.setItem(k, JSON.stringify(v)); }, ls);
    await ctx.route('https://api.upstox.com/**', r => { const u = r.request().url();
      if (/historical-candle\/NSE_EQ[^/]*\/days\/1/.test(decodeURIComponent(u))) return r.fulfill({ json: { status: 'success', data: { candles } } });
      if (/historical-candle/.test(u)) return r.fulfill({ json: { status: 'success', data: { candles: [] } } });
      return r.fulfill({ status: 401, json: { status: 'error' } }); });
    const p = await ctx.newPage(); p.on('console', m => { if (m.type() === 'error' && !/401/.test(m.text())) console.log('console:', m.text().slice(0, 200)); });
    p.on('response', async r => { if (/generativelanguage/.test(r.url()) && !r.ok()) console.log('gemini', r.status(), r.url().replace(/key=[^&]+/, ''), (await r.text().catch(() => '')).slice(0, 300).replace(/\s+/g, ' ')); });
    await p.goto('http://localhost:8080/'); await p.waitForTimeout(9000);
    await p.evaluate(s => openDrawer(s), SYM); await p.waitForTimeout(4000);
    if (name === 'mac') {
      const facts = await p.evaluate(async s => (await gemFacts(s)).text, SYM); fs.writeFileSync(`${OUT}/facts.txt`, facts); console.log('FACTS:\n' + facts);
      await p.click('#gemgo'); const t0 = Date.now();
      let lastB = '';
      for (let i = 0; i < 200; i++) { await p.waitForTimeout(2000); const st = await p.evaluate(s => ({ b: GBUSY[s] || '', ok: !!(GA[s] && GA[s].a) }), SYM);
        if (st.b !== lastB) { console.log('status:', st.b); lastB = st.b; } if (st.ok || st.b.startsWith('⚠')) break; }
      console.log('seconds', (Date.now() - t0) / 1000);
      const g = await p.evaluate(() => localStorage.getItem('gana')); fs.writeFileSync(`${OUT}/answer.json`, g || '{}'); console.log('ANSWER:', g);
      console.log('DRAWER TEXT:', (await p.evaluate(() => document.getElementById('drawer').innerText)).slice(0, 4000));
    }
    await p.waitForTimeout(1500);
    const card = p.locator('#drawer .card', { hasText: '🔍 Analysis' }).first(); await card.scrollIntoViewIfNeeded();
    const hh = await card.evaluate(e => e.getBoundingClientRect().height); const vp = p.viewportSize();
    await p.setViewportSize({ width: vp.width, height: Math.max(vp.height, Math.ceil(hh) + 200) }); await p.waitForTimeout(800); await card.scrollIntoViewIfNeeded();
    await card.screenshot({ path: `${OUT}/${name}_analysis.png` }); await p.setViewportSize(vp);
    await p.evaluate(() => document.getElementById('drawer').scrollTop = 0); await p.waitForTimeout(500);
    await p.screenshot({ path: `${OUT}/${name}_drawer_top.png` });
    const ga = await p.evaluate(() => localStorage.getItem('gana')); await ctx.close(); return ga;
  }
  const ls = { tGh: process.env.GH_TOKEN, tGem: process.env.GEMINI_API_KEY, tUp: 'ci-no-token', view3: 'today', full: false };
  const ga = await run({ viewport: { width: 1360, height: 1000 }, deviceScaleFactor: 2 }, 'mac', ls);
  await run({ ...devices['iPhone 13'] }, 'phone', { ...ls, gana: JSON.parse(ga || '{}') });
  // the "no key yet" state
  await run({ ...devices['iPhone 13'] }, 'phone_nokey', { ...ls, tGem: '', gana: {} });
  await b.close(); srv.close();
})();
