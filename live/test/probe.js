const key = process.env.GEMINI_API_KEY, sleep = ms => new Promise(r => setTimeout(r, ms));
async function call(m, body, tag) { const t0 = Date.now();
  try { const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${m}:generateContent`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key }, body: JSON.stringify(body) });
    const j = await r.json(), c = (j.candidates || [])[0] || {};
    console.log(m, tag, r.status, ((Date.now() - t0) / 1000).toFixed(1) + 's', r.ok ? ((c.content || {}).parts || []).map(p => p.text || '').join('').slice(0, 300).replace(/\s+/g, ' ') + ' | url=' + JSON.stringify(c.urlContextMetadata || null).slice(0, 200) + ' grounded=' + !!c.groundingMetadata : JSON.stringify(j.error).slice(0, 400));
  } catch (e) { console.log(m, tag, 'ERR', e.message); } }
(async () => {
  const U = 'https://nsearchives.nseindia.com/corporate/AMIORG_02112026180307_TranscriptmergedSigned.pdf';
  const q = t => ({ contents: [{ parts: [{ text: t }] }], generationConfig: { thinkingConfig: { thinkingLevel: 'low' } } });
  for (const m of ['gemini-3.5-flash', 'gemini-3.5-flash-lite']) {
    await call(m, { ...q(`From this earnings call transcript ${U} give: revenue growth guidance, capacity utilisation, order book or pipeline. One line each.`), tools: [{ url_context: {} }] }, 'url_context'); await sleep(20000);
    await call(m, { ...q('Titagarh Rail Systems latest order book (Rs crore) and which quarter. One line.'), tools: [{ google_search: {} }] }, 'search'); await sleep(20000);
    await call(m, q('Say OK'), 'plain'); await sleep(20000);
  }
})();
