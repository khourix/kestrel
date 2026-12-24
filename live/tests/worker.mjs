/* The whole Worker in Cloudflare's own runtime (workerd), on this machine, with stand-ins for every source: no request leaves it.
   node tests/worker.mjs [seconds]. It builds nothing: `npm run test:worker` bundles first. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { Miniflare, Response, WebSocketPair, convertV4MiniflareOptions } from 'miniflare'

const SECONDS = Number(process.argv[2] ?? 50)
const sample = f => readFileSync(new URL(`./samples/${f}`, import.meta.url))
const now = () => Date.now()
const asked = {}
const sockets = {}
let milDown = false
const json = x => new Response(JSON.stringify(x), { headers: { 'Content-Type': 'application/json' } })
const rss = titles =>
  new Response(
    `<rss><channel>${titles.map((t, i) => `<item><title>${t}</title><link>https://news.example/${i}</link><guid>${t}</guid><pubDate>${new Date(now() - 60_000).toUTCString()}</pubDate></item>`).join('')}</channel></rss>`,
  )
const cities = {
  ...JSON.parse(sample('tzeva_cities.json')).cities,
  ...Object.fromEntries(Array.from({ length: 600 }, (_, i) => [`x${i}`, { en: `Town ${i}`, lat: 32, lng: 35 }])),
}
const sky = () => ({
  time: Math.floor(now() / 1000),
  states: Array.from({ length: 900 }, (_, i) => [
    `${i}`,
    'AB1',
    '',
    now() / 1000,
    now() / 1000,
    i % 2 ? 30.5 : 51.4,
    i % 2 ? 50.4 : 35.7,
    9000,
    false,
  ]),
})
const pad = n => String(n).padStart(2, '0')
const quarter = () => {
  const d = new Date(Math.floor(now() / 900_000) * 900_000)
  return `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}00`
}
/* what each source would say */
function answer(url, req) {
  const u = new URL(url)
  switch (u.hostname) {
    case 'api.adsb.lol':
      return u.pathname === '/v2/mil'
        ? milDown
          ? new Response('no', { status: 503 })
          : json(JSON.parse(sample('mil.json')))
        : json(JSON.parse(sample('hub.json')))
    case 'opendata.adsb.fi':
      return new Response('slow down', { status: 429, headers: { 'Retry-After': '60' } })
    case 'www.tzevaadom.co.il':
      return json({ cities })
    case 'api.tzevaadom.co.il':
      return json(u.pathname === '/notifications' ? [] : JSON.parse(sample('tzeva_history.json')))
    case 'api.alerts.in.ua':
      assert.equal(req.headers.get('Authorization'), 'Bearer ua-key')
      return json(JSON.parse(sample('ua.json')))
    case 'raw.githubusercontent.com':
      return json({ ships: { 338000001: { t: 35, la: 26, lo: 56, ts: now() / 1000 - 600, n: 'NAVY ONE' } } })
    case 'auth.opensky-network.org':
      return json({ access_token: 'tok', expires_in: 1800 })
    case 'opensky-network.org':
      assert.equal(req.headers.get('Authorization'), 'Bearer tok')
      return json(sky())
    case 'api.ioda.inetintel.cc.gatech.edu':
      return json(JSON.parse(sample('ioda.json')))
    case 'api-nms.aim.faa.gov':
      return json(u.pathname.endsWith('/token') ? { access_token: 'nms' } : JSON.parse(sample('notam.json')))
    case 'firms.modaps.eosdis.nasa.gov':
      return new Response(sample('goes.csv'))
    case 'earthquake.usgs.gov':
      return json(JSON.parse(sample('usgs.json')))
    case 'www.seismicportal.eu':
      return json(JSON.parse(sample('emsc.json')))
    case 'www.gdacs.org':
      return json(JSON.parse(sample('gdacs.json')))
    case 'data.gdeltproject.org':
      return u.pathname.endsWith('.zip')
        ? new Response(sample('gdelt.zip'))
        : new Response(`1 a http://data.gdeltproject.org/gdeltv2/${quarter()}.export.CSV.zip\n`)
    case 'api.hyperliquid.xyz':
      return json(JSON.parse(sample('hyper.json')))
    case 'api.bitpin.ir':
      return json(JSON.parse(sample('rial.json')))
    case 'gamma-api.polymarket.com':
      return json(JSON.parse(sample('poly.json')))
    case 'services.swpc.noaa.gov':
      return json([{ time_tag: new Date().toISOString().slice(0, 19), estimated_kp: 3 }])
    case 'll.thespacedevs.com':
      return json(JSON.parse(sample('launches.json')))
    case 'reliefweb.int':
    case 'mastodon.social':
      return rss(['Iran: situation report'])
    default:
      return rss([`Missile strike hits Kyiv, says ${u.hostname}`, 'Local bakery wins a prize - The Paper'])
  }
}
function stream(name) {
  const { 0: theirs, 1: ours } = new WebSocketPair()
  ours.accept()
  sockets[name] = { ws: ours, said: [] }
  ours.addEventListener('message', e => sockets[name].said.push(e.data))
  return new Response(null, { status: 101, webSocket: theirs })
}

const options = {
  modules: true,
  scriptPath: process.env.KESTREL_LIVE_BUNDLE ?? 'dist/index.js',
  compatibilityDate: /"compatibility_date": "([\d-]+)"/.exec(
    readFileSync(new URL('../wrangler.jsonc', import.meta.url), 'utf8'),
  )[1],
  durableObjects: { LIVE: { className: 'Collector', useSQLite: true } },
  bindings: {
    LANE: 'on',
    APP_ORIGINS: 'https://khourix.github.io',
    ALERTS_IN_UA_TOKEN: 'ua-key',
    FIRMS_MAP_KEY: 'firms-key',
    OPENSKY_CLIENT_ID: 'id',
    OPENSKY_CLIENT_SECRET: 'secret',
    FAA_CLIENT_ID: 'id',
    FAA_CLIENT_SECRET: 'secret',
    AISSTREAM_API_KEY: 'ais-key',
  },
  outboundService(req) {
    const h = new URL(req.url).hostname
    asked[h] = (asked[h] ?? 0) + 1
    if (req.headers.get('Upgrade') === 'websocket') return stream(h)
    return answer(req.url, req)
  },
}
const mf = new Miniflare(convertV4MiniflareOptions ? convertV4MiniflareOptions(options) : options)
const get = async (p, init) => mf.dispatchFetch(`http://live.example${p}`, init)
const wait = ms => new Promise(r => setTimeout(r, ms))
try {
  assert.equal((await get('/')).status, 404)
  assert.equal((await get('/live.json', { method: 'POST' })).status, 405)
  assert.equal((await get('/ws', { headers: { Upgrade: 'websocket', Origin: 'https://else.example' } })).status, 403)
  const first = await (await get('/live.json')).json()
  assert.ok(
    first.feeds.every(f => f.status === 'down'),
    'before the first read every feed is down, none is quiet',
  )
  assert.deepEqual(first.parts, {})

  const up = await get('/ws', { headers: { Upgrade: 'websocket', Origin: 'https://khourix.github.io' } })
  assert.equal(up.status, 101)
  const heard = []
  up.webSocket.accept()
  up.webSocket.addEventListener('message', e => heard.push(JSON.parse(e.data)))

  const until = now() + SECONDS * 1000
  while (now() < until && !sockets['ws.tzevaadom.co.il']) await wait(200)
  /* a siren on the stream reaches the app at once, not at the next round */
  await wait(3000)
  const t = Math.floor(now() / 1000)
  sockets['ws.tzevaadom.co.il'].ws.send(
    JSON.stringify({ type: 'ALERT', data: { time: t, cities: ['חניתה'], threat: 0, isDrill: false } }),
  )
  const sent = now()
  while (
    !heard.some(m =>
      m.items?.some(
        i => i.kind === 'siren' && i.sev === 3 && i.t.slice(0, 16) === new Date(t * 1000).toISOString().slice(0, 16),
      ),
    ) &&
    now() - sent < 5000
  )
    await wait(20)
  const lag = now() - sent
  assert.ok(lag < 1500, `the siren took ${lag} ms`)
  milDown = true
  await wait(Math.max(0, until - now()))

  const live = await (await get('/live.json')).json(),
    health = await (await get('/health')).json()
  const all = JSON.stringify(live) + JSON.stringify(health)
  for (const k of ['ua-key', 'firms-key', 'secret', 'ais-key', 'nms', 'Bearer'])
    assert.ok(!all.includes(k), `a key leaked: ${k}`)
  assert.equal(heard[0].m, 'all')
  assert.ok(heard.slice(1).every(m => m.m === 'patch' || m.m === 'beat'))
  assert.ok(
    live.parts.mil.length > 0 &&
      live.parts.sirens.length === 1 &&
      live.parts.raids.length > 0 &&
      live.parts.skies.all === 900,
  )
  assert.equal(sockets['stream.aisstream.io'].said.length, 1)
  assert.deepEqual(JSON.parse(sockets['stream.aisstream.io'].said[0]).FiltersShipMMSI, ['338000001'])
  assert.deepEqual(
    [asked['ws.tzevaadom.co.il'], asked['stream.aisstream.io'], asked['www.tzevaadom.co.il']],
    [1, 1, 1],
    'a stream stays open',
  )
  const wrong = live.feeds.filter(f => f.err && !['mil'].includes(f.id))
  assert.deepEqual(wrong, [], 'every other feed read without an error')
  /* what the app built from the first message and every patch is what a fresh one gets */
  const mine = { feeds: new Map(), items: new Map(), parts: {} }
  for (const m of heard) {
    for (const f of m.feeds ?? []) mine.feeds.set(f.id, f)
    for (const i of m.items ?? []) mine.items.set(i.id, i)
    for (const [k, v] of Object.entries(m.parts ?? {})) mine.parts[k] = v
  }
  for (const i of live.items) assert.ok(mine.items.has(i.id), `the socket never sent ${i.id}`)
  assert.deepEqual(
    Object.keys(mine.parts)
      .filter(k => mine.parts[k] !== null)
      .sort(),
    Object.keys(live.parts).sort(),
  )
  const status = {}
  for (const f of live.feeds) (status[f.status] ??= []).push(f.id)
  console.log(
    JSON.stringify(
      {
        seconds: SECONDS,
        messages: heard.length,
        sirenMs: lag,
        bytes: JSON.stringify(live).length,
        status,
        asked,
        health: { ...health, feeds: undefined, days: undefined },
      },
      null,
      1,
    ),
  )
} finally {
  await mf.dispose()
}
