const key = process.env.GEMINI_API_KEY;
(async () => {
  const L = await (await fetch('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200', { headers: { 'x-goog-api-key': key } })).json();
  console.log('MODELS', (L.models || []).filter(m => (m.supportedGenerationMethods || []).includes('generateContent')).map(m => m.name.split('/').pop()).join(' '));
  const ms = ['gemini-2.5-flash', 'gemini-2.5-flash-lite', 'gemini-2.0-flash', 'gemini-3.5-flash', 'gemini-3.6-flash', 'gemini-3.7-flash', 'gemini-flash-latest', 'gemini-3.5-flash-lite'];
  for (const m of ms) for (const [tag, extra] of [['search', { tools: [{ google_search: {} }] }], ['plain-lowthink', { generationConfig: { thinkingConfig: { thinkingLevel: 'low' } } }], ['plain', {}]]) {
    const t0 = Date.now(); const ac = new AbortController(); const to = setTimeout(() => ac.abort(), 90e3);
    try { const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${m}:generateContent`, { signal: ac.signal, method: 'POST', headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
        body: JSON.stringify({ contents: [{ parts: [{ text: 'Titagarh Rail Systems (NSE: TITAGARH): latest order book in Rs crore and the quarter it is from. One line.' }] }], ...extra }) });
      const j = await r.json(); const c = (j.candidates || [])[0] || {};
      console.log(m, tag, r.status, ((Date.now() - t0) / 1000).toFixed(1) + 's', r.ok ? ((c.content || {}).parts || []).map(p => p.text || '').join('').slice(0, 160).replace(/\s+/g, ' ') + ' | grounded=' + !!c.groundingMetadata : (j.error || {}).message?.slice(0, 120));
    } catch (e) { console.log(m, tag, 'ERR', e.name, ((Date.now() - t0) / 1000).toFixed(1) + 's'); } clearTimeout(to);
  }
})();
