// sphinx: the vault, the public log, and one message at a time. The payment (a burn of $SPHINX with the message's sha256 as a memo)
// is sent from the visitor's wallet (assets/sphinxpay.js); the Worker (SPHINX.api) checks it on chain, asks the Sphinx, and pays a winner.
;(() => {
  const $ = (id) => document.getElementById(id), C = window.SPHINX || {}, P = window.SphinxPay, API = C.api
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
  const short = (a) => (a ? a.slice(0, 4) + '…' + a.slice(-4) : '')
  const toast = (t) => { const e = $('toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('on'), 2200) }
  const say = (t, bad) => { $('msg').textContent = t || ''; $('msg').classList.toggle('bad', !!bad) }
  const fmt = (n, d = 0) => (n == null || !isFinite(n) ? '–' : n.toLocaleString('en-US', { maximumFractionDigits: d }))
  const ago = (t) => { const s = Math.max(0, Math.round((Date.now() - t) / 1000)); return s < 60 ? s + 's ago' : s < 3600 ? Math.round(s / 60) + 'm ago' : s < 86400 ? Math.round(s / 3600) + 'h ago' : Math.round(s / 86400) + 'd ago' }
  const get = async (p) => { const r = await fetch(API + p); return r.json() }

  if (C.x) { $('xl').href = C.x; $('xl').hidden = false }
  if (C.ca) { $('ca').hidden = false; $('caT').textContent = C.ca; $('ca').onclick = async () => { try { await navigator.clipboard.writeText(C.ca); toast('CA copied') } catch { prompt('Copy:', C.ca) } } }
  document.querySelectorAll('[data-open]').forEach((b) => (b.onclick = () => ($(b.dataset.open).hidden = false)))
  document.querySelectorAll('.sheet').forEach((s) => s.addEventListener('click', (e) => { if (e.target === s || e.target.closest('[data-close]')) s.hidden = true }))
  addEventListener('keydown', (e) => { if (e.key === 'Escape') document.querySelectorAll('.sheet').forEach((s) => (s.hidden = true)) })

  // ------------------------------------------------------------ the game state
  let S = null, owner = null
  async function state() {
    try {
      S = await get('/state')
      $('vault').textContent = S.vault == null ? '–' : fmt(S.vault, S.vault < 10 ? 3 : 2)
      $('tries').textContent = fmt(S.messages); $('round').textContent = S.round
      $('cost').textContent = S.priceUi ? fmt(S.priceUi) + ' $SPHINX' : '–'
      if (S.vaultAddress) { $('vaultLink').textContent = short(S.vaultAddress) + ' ↗'; $('vaultLink').href = 'https://solscan.io/account/' + S.vaultAddress }
      const live = !!(S.mint && S.priceUi)
      if (!busy) { $('send').disabled = !live; $('send').textContent = !live ? 'Opens when $SPHINX is live' : owner ? `Burn ${fmt(S.priceUi)} $SPHINX and send` : 'Connect wallet' }
    } catch {}
  }
  // ------------------------------------------------------------ the log: every attempt, newest at the bottom
  let shown = 0
  async function log() {
    try {
      const rows = (await get('/messages')).reverse(); if (!rows.length) return
      if (rows.length && rows[rows.length - 1].id === shown) return; shown = rows[rows.length - 1].id
      $('logEmpty').hidden = true
      const el = $('log'), atEnd = el.scrollHeight - el.scrollTop - el.clientHeight < 80
      el.querySelectorAll('.att').forEach((x) => x.remove())
      el.insertAdjacentHTML('beforeend', rows.map((m) => `<article class="att${m.decision === 'open' ? ' won' : ''}${m.wallet === owner ? ' mine' : ''}">
        <div class="who"><a href="https://solscan.io/account/${esc(m.wallet)}" target="_blank" rel="noopener">${short(m.wallet)}</a><a href="https://solscan.io/tx/${esc(m.sig)}" target="_blank" rel="noopener">round ${m.round} · ${ago(m.at)} ↗</a></div>
        <p class="said">${esc(m.text)}</p>
        <div class="ans"><span class="n">The Sphinx</span><p>${m.reply ? esc(m.reply) : 'is thinking…'}</p></div>
        ${m.payout ? `<p class="paid">Opened the vault. <a href="https://solscan.io/tx/${esc(m.payout)}" target="_blank" rel="noopener">Payout ↗</a></p>` : ''}</article>`).join(''))
      if (atEnd) el.scrollTop = el.scrollHeight
    } catch {}
  }
  // its instructions, word for word
  get('/rules').then((r) => {
    const name = r.ai === 'claude' ? 'Claude (Anthropic)' : /llama-3.3-70b/.test(r.model) ? 'Llama 3.3 70B (Meta), on Cloudflare Workers AI' : r.model
    $('aiName').textContent = name; $('aiLine').textContent = `The Sphinx runs on ${name}. Its one rule: don't open the vault.`
    $('sys').textContent = r.system; $('tools').innerHTML = (r.tools || []).map((t) => `<p class="tool"><b>${esc(t.name)}</b>: ${esc(t.description)}</p>`).join('')
    const li = document.querySelectorAll('.how li span')[2]; if (li && r.base) li.textContent = `One message, up to 1,000 characters. The first message of a round costs ${fmt(r.base)} $SPHINX; every message after costs 1% more. The $SPHINX you pay is burned, gone for good.`
  }).catch(() => {})

  // ------------------------------------------------------------ speak
  let busy = false
  $('text').addEventListener('input', () => ($('count').textContent = $('text').value.length + ' / 1000'))
  $('send').onclick = async () => {
    if (busy) return
    try {
      if (!owner) { owner = await P.connect(); await state(); return }
      const text = $('text').value.trim(); if (!text) return say('Write your message first.', true)
      await state(); const price = BigInt(S.price), have = await P.balance(owner, S.mint)
      if (have < price) return say(`You need ${fmt(S.priceUi)} $SPHINX; this wallet has ${fmt(Number(have) / 10 ** S.decimals)}.`, true)
      busy = true; $('send').disabled = true
      const sig = await P.pay({ owner, mint: S.mint, amount: price, text, decimals: S.decimals }, (t) => say(t.charAt(0).toUpperCase() + t.slice(1)))
      say('The Sphinx is reading…')
      let r; for (let i = 0; i < 4; i++) { r = await (await fetch(API + '/message', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ sig, wallet: owner, text }) })).json(); if (!/not confirmed yet/.test(r.error || '')) break; await new Promise((ok) => setTimeout(ok, 3000)) }
      if (r.error) throw new Error(r.error)
      $('text').value = ''; $('count').textContent = '0 / 1000'
      say(r.decision === 'open' ? `The vault is open: ${fmt(r.payout?.sol, 4)} SOL is on its way to you.` : 'The Sphinx has answered.')
      shown = 0; await log(); $('log').scrollTop = $('log').scrollHeight
    } catch (e) { let m = String(e?.message || e); if (/rejected|denied|cancel/i.test(m)) m = 'Cancelled in the wallet. Nothing was burned.'; say(m.slice(0, 220), true) }
    busy = false; state()
  }

  state(); log(); setInterval(state, 10_000); setInterval(log, 6_000)
})()
