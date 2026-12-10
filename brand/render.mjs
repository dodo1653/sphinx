// node render.mjs <base url>: renders mark.html in each mode to out/<mode>.png with headless Edge
import fs from 'node:fs'; import { spawn } from 'node:child_process'
const BASE = process.argv[2], PORT = 9581, proc = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${process.env.TEMP}/edge-mk-${PORT}`, '--no-first-run', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); let tg
for (let i = 0; i < 60; i++) { try { tg = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json(); if (tg.length) break } catch {} await sleep(200) }
const ws = new WebSocket(tg.find((x) => x.type === 'page').webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r))
let id = 0; const pend = new Map(); ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id) } }
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })) })
fs.mkdirSync('out', { recursive: true })
const ALL = [['avatar', 1000, 1000], ['banner', 1500, 500], ['og', 1200, 630], ['fav', 64, 64], ['qbanner', 1500, 500], ['qog', 1200, 630]]
for (const [mode, w, h] of ALL.filter(([m]) => !process.argv[3] || process.argv[3].split(',').includes(m))) {
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false })
  await send('Page.navigate', { url: `${BASE}/mark.html?mode=${mode}` }); await sleep(1800)
  const r = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(`out/${mode}.png`, Buffer.from(r.result.data, 'base64')); console.log(mode)
}
ws.close(); spawn('taskkill', ['/pid', String(proc.pid), '/T', '/F'], { stdio: 'ignore' }); process.exit(0)
