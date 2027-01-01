// The app's smoke check (audit proposal S1): open every route of a built site at laptop and phone size, in both themes, and fail on
// a console error, a laptop page that scrolls as a whole, a serious or critical accessibility issue, or a script over its budget.
//
//   node scripts/smoke.mjs <site> [--out <dir>] [--quick] [--set <name>]
//
// <site> is a folder written by run.py --demo and then pages.py (the verify skill builds one). The script serves it at /kestrel/ on a
// local port, with 404.html for an address it does not hold, as GitHub Pages does. Chrome comes from $CHROME, the Playwright cache
// or the PATH. --out keeps a screenshot of each route and smoke.json. --quick opens the laptop dark set only; --set
// opens one of the four (laptop-dark, laptop-light, phone-dark, phone-light) and writes smoke-<name>.json, so that the four
// can run side by side, as the verify skill runs them.
// Exit 0 when nothing failed. Needs the devDependencies playwright-core and axe-core; no browser download.
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'
import zlib from 'node:zlib'
import { createRequire } from 'node:module'
import { chromium } from 'playwright-core'

const require = createRequire(import.meta.url)
const args = process.argv.slice(2)
const site = path.resolve(args.find((a, i) => !a.startsWith('--') && !['--out', '--set'].includes(args[i - 1])) || '')
const out = args.includes('--out') ? path.resolve(args[args.indexOf('--out') + 1]) : ''
const quick = args.includes('--quick')
const one = args.includes('--set') ? args[args.indexOf('--set') + 1] : ''
if (!site || !fs.existsSync(path.join(site, 'index.html')) || !fs.existsSync(path.join(site, '404.html'))) {
  console.error('usage: node scripts/smoke.mjs <site written by run.py --demo and pages.py> [--out dir] [--quick]')
  process.exit(2)
}
if (out) fs.mkdirSync(out, { recursive: true })

/* Script budgets, gzip KB. The entry is what every page loads before it can draw; the map chunk loads only where a map shows. earth:
   the picture of relief and night lights (tools/earth-picture.py), which loads after the map's first paint. */
const BUDGET = { entry: 215, chunk: 140, map: 380, earth: 180 }

function chrome() {
  const home = os.homedir()
  const cands = [
    process.env.CHROME,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/opt/pw-browsers/chromium/chrome-linux/chrome',
  ]
  for (const dir of [
    path.join(home, 'Library/Caches/ms-playwright'),
    path.join(home, '.cache/ms-playwright'),
    '/opt/pw-browsers',
  ]) {
    try {
      for (const d of fs
        .readdirSync(dir)
        .filter(d => /^chromium-\d+$/.test(d))
        .sort()
        .reverse())
        cands.push(
          path.join(dir, d, 'chrome-linux/chrome'),
          path.join(dir, d, 'chrome-linux64/chrome'),
          ...['chrome-mac', 'chrome-mac-arm64'].map(m => path.join(dir, d, m, 'Chromium.app/Contents/MacOS/Chromium')),
        )
    } catch {
      /* not there */
    }
  }
  for (const p of (process.env.PATH || '').split(path.delimiter))
    cands.push(path.join(p, 'google-chrome'), path.join(p, 'chromium'), path.join(p, 'chromium-browser'))
  return cands.find(c => c && fs.existsSync(c))
}

const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.mjs': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.woff2': 'font/woff2',
  '.xml': 'application/xml',
  '.webmanifest': 'application/manifest+json',
  '.txt': 'text/plain',
  '.pmtiles': 'application/octet-stream',
}
function serve() {
  const srv = http.createServer((req, res) => {
    let u = decodeURIComponent((req.url || '/').split('?')[0])
    if (!u.startsWith('/kestrel/')) {
      res.writeHead(302, { location: '/kestrel/' })
      return res.end()
    }
    let f = path.join(site, u.slice('/kestrel/'.length))
    if (!f.startsWith(site)) {
      res.writeHead(403)
      return res.end()
    }
    if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html')
    let status = 200
    if (!fs.existsSync(f)) {
      status = 404
      f = path.join(site, '404.html')
    }
    const body = fs.readFileSync(f)
    const range = req.headers.range && /bytes=(\d+)-(\d*)/.exec(req.headers.range)
    if (range && status === 200) {
      const a = +range[1],
        b = range[2] ? Math.min(+range[2], body.length - 1) : body.length - 1
      res.writeHead(206, {
        'content-type': TYPES[path.extname(f)] || 'application/octet-stream',
        'content-range': `bytes ${a}-${b}/${body.length}`,
        'accept-ranges': 'bytes',
      })
      return res.end(body.subarray(a, b + 1))
    }
    res.writeHead(status, {
      'content-type': TYPES[path.extname(f)] || 'application/octet-stream',
      'accept-ranges': 'bytes',
    })
    res.end(body)
  })
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)))
}

const read = f => JSON.parse(fs.readFileSync(path.join(site, 'data/v1', f), 'utf8'))
const daysAgo = n =>
  new Date(Date.parse(read('brief.json').generated.slice(0, 10)) - n * 864e5).toISOString().slice(0, 10)
/* the first mark of each kind this run has, by the name its address must keep from one run to the next. Written out here and not taken
   from data/marks.ts, so that a changed name fails. */
function marks() {
  const live = read('map/live.json'),
    word = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-'),
    name = {
      ship: [read('ships.json').reports, x => x.id],
      alert: [read('alerts.json').alerts, x => x.id],
      air: [live.aircraft, x => x.hex],
      navy: [live.ships, x => word((/\(([A-Z]{2,4}-\d+)\)/.exec(x.name) || [0, x.name])[1])],
      heat: [live.fires, x => `${x.ll},${x.time}`],
      airport: [live.airports, x => x.icao.toLowerCase()],
      sea: [live.warnings, x => x.id],
      flight: [live.diversions, x => `${word(x.call)}-${x.time}`],
      dark: [live.darkShips, x => `${x.ll},${x.date}`],
      loiter: [live.loitering, x => `${word(x.name)},${x.start}`],
    }
  return Object.entries(name).flatMap(([k, [all, of]]) => (all?.length ? [[k, of(all[0])]] : []))
}

/* every route the app has, by kind; a base and a signal are taken from the data */
function routes() {
  const v1 = path.join(site, 'data/v1')
  const brief = JSON.parse(fs.readFileSync(path.join(v1, 'brief.json'), 'utf8'))
  let base = '',
    signal = '',
    summed = ''
  try {
    base = JSON.parse(fs.readFileSync(path.join(v1, 'map/live.json'), 'utf8')).bases[0].id
  } catch {
    /* no bases in this run */
  }
  try {
    const sigs = JSON.parse(fs.readFileSync(path.join(v1, 'signals/index.json'), 'utf8')).signals
    signal = sigs[0].id
    /* a theatre series summed over its member countries (K9), when the run has one */
    summed = (sigs.find(x => x.basis === 'summed') || {}).id || ''
  } catch {
    /* no signals */
  }
  const th = (brief.theatres.find(t => t.id === 'iran') || brief.theatres[0]).id
  const guide = fs.existsSync(path.join(site, 'guide/index.html')) ? 'guide/' : 'glossary/'
  /* the country pages (countrydata.py): the list, and the Democratic Republic of the Congo, which the demo gives advice and an alert */
  const country = fs.existsSync(path.join(site, 'country/cod/index.html'))
  let unwatched = ''
  try {
    const watched = new Set(JSON.parse(fs.readFileSync(path.join(v1, 'map/live.json'), 'utf8')).bases.map(b => b.id))
    unwatched = JSON.parse(fs.readFileSync(path.join(v1, 'places.json'), 'utf8')).places.find(
      p => p.k === 's' && !watched.has(p.id),
    ).id
  } catch {
    /* every site is watched */
  }
  return [
    ['world', ''],
    ['theatre', `${th}/`],
    ['theatre-ground', `${th}/ground/`],
    ['theatre-signals', `${th}/signals/`],
    ['theatre-history', `${th}/history/`],
    /* a site (K7): its dossier, its History tab is in the page, and its old address, which swaps to site/<id>/ */
    ...(base
      ? [
          ['site', `site/${base}/`],
          ['base-old', `base/${base}/`],
        ]
      : []),
    /* the map: the land opens on the early warning, on every core country of a theatre that has one; the switch shows each
       country's standing danger, from a fixture live.json; and the open theatre's outline; ?debug hands the map to the check */
    ['map-warning', '?debug'],
    ['map-danger', '?debug'],
    ['map-usual', '?debug'],
    ['map-outline', `${th}/?debug`],
    /* follow any place (K7, 8.12): an old list of bare theatre ids still pins its theatre, a country can be followed, one that shares
       its theatre's page is followed as the theatre, Start on opens a followed place from the home address in the same step, and
       search finds a country without its accents */
    ['follow-old', ''],
    ...(country
      ? [
          ['follow-country', 'country/sau/'],
          ['follow-pair', 'country/irq/'],
          ['start-on', ''],
        ]
      : []),
    ['search-places', ''],
    ['signals', 'signals/'],
    /* a signal opens in a drawer over its page (22 December 2026); the old ?s= link becomes its address */
    ...(signal
      ? [
          ['signal', `signal/${signal}/`],
          ['signal-old', `signals/?s=${signal}`],
        ]
      : []),
    ...(summed ? [['signal-summed', `signal/${summed}/`]] : []),
    ['signals-show', 'signals/?show=tripwires'],
    ['ground', 'ground/'],
    ['record', 'record/'],
    ['guide', guide],
    ['map', 'map/'],
    ['wall', 'wall/'],
    ...(country
      ? [
          /* Places (K7, 8.2): every place, a filtered list from the address, the old country list's address, a provisional
             theatre and a site no run watches */
          ['places', 'places/'],
          ['places-filtered', 'places/?kind=country&cont=AS'],
          ['places-search', 'places/?q=cote'],
          ['places-level', 'places/?kind=country&level=watch'],
          ['countries', 'country/'],
          ['theatre-newer', 'horn/'],
          ['theatre-newer-signals', 'horn/signals/'],
          ['site-unwatched', `site/${unwatched}/`],
          /* a sea lane (K8, 8.6): the Bab el-Mandeb, where the demo puts one incident; ?debug hands the map to the check */
          ['lane', 'lane/bab_el_mandeb/?debug'],
          /* a place's signal and the Signals place filter (K8, 8.7 and 8.8), on the fixture above */
          ['place-signal', 'signal/fires.irq/'],
          ['signals-place', 'signals/?place=irq&group=physical'],
          ['signals-country', 'signals/?by=country'],
          ['places-name', 'places/?kind=country&sort=name'],
          /* one place, one page (app/pairs.ts): the address of a country that carries its theatre's name opens the theatre's page, on
             the same tab */
          ['pair', 'country/cod/'],
          ['pair-signals', 'country/irq/signals/'],
          ['pair-context', 'country/irq/context/'],
          ['pair-facts', 'country/irn/'],
          /* the country dossier (KESTREL_SPEC.md 8.3): Saudi Arabia and its four other tabs, and Antarctica, which has too little to read */
          ['country-sau', 'country/sau/'],
          ['country-sau-signals', 'country/sau/signals/'],
          ['country-sau-ground', 'country/sau/ground/'],
          ['country-sau-history', 'country/sau/history/'],
          ['country-sau-context', 'country/sau/context/'],
          ['country-thin', 'country/ata/'],
          /* the hidden state (before a gate passes) is a fixture: the demo shows every country's reading */
          ['country-hidden', 'country/sau/'],
          ['country-hidden-history', 'country/sau/history/'],
        ]
      : []),
    /* the marks and the lists of the globe, each from a cold start; the ship report also over the page of a theatre; and a past day, the
       world's and a theatre's (docs/DESIGN.md, "The right panel") */
    ...marks().map(([kind, name]) => [`mark-${kind}`, `?mark=${kind}:${name}`]),
    [
      'mark-over',
      `${th}/?mark=${marks()
        .find(m => m[0] === 'ship')
        .join(':')}`,
    ],
    ['mark-gone', '?mark=ship:ukmto-1999-1'],
    ...['tripwires', 'sites', 'signals', 'ships', 'health'].map(l => [`list-${l}`, `?list=${l}`]),
    ['list-near', '?list=ships&at=56.4,25.3&km=400'],
    ['day', `?d=${daysAgo(1)}`],
    ['day-theatre', `${th}/?d=${daysAgo(1)}`],
    /* a full briefing of each kind of place, from a cold start */
    ['full', `${th}/?view=full`],
    ...(base ? [['full-site', `site/${base}/?view=full`]] : []),
    ...(country
      ? [
          ['full-country', 'country/sau/?view=full'],
          ['full-lane', 'lane/bab_el_mandeb/?view=full'],
          ['full-newer', 'horn/?view=full'],
        ]
      : []),
    ['notfound', 'no-such-page/'],
    ['notfound-under', 'record/no-such-part/'],
    ['kit', '?kit'],
  ]
}

/* the scripts in the build and their gzip sizes against the budget */
function budgets() {
  const assets = path.join(site, 'assets'),
    fails = [],
    sizes = {}
  const index = fs.readFileSync(path.join(site, 'index.html'), 'utf8')
  const entry = (/<script type="module"[^>]*src="\.?\/?(assets\/[^"]+\.js)"/.exec(index) || [])[1]
  for (const f of fs.readdirSync(assets).filter(f => f.endsWith('.js'))) {
    const kb = zlib.gzipSync(fs.readFileSync(path.join(assets, f)), { level: 9 }).length / 1024
    sizes[f] = Math.round(kb)
    const kind =
      entry && entry.endsWith(f) ? 'entry' : /^MapView-/.test(f) ? 'map' : /^countries-|worker/.test(f) ? null : 'chunk'
    if (kind && kb > BUDGET[kind])
      fails.push(`${f} is ${kb.toFixed(0)} KB gzip, over the ${kind} budget of ${BUDGET[kind]} KB`)
  }
  if (!entry) fails.push('no entry script found in index.html')
  const earth = fs.readdirSync(assets).find(f => /^earth-.*\.jpg$/.test(f)),
    kb = earth ? fs.statSync(path.join(assets, earth)).size / 1024 : 0
  if (!earth) fails.push('the picture of relief and night lights is not in the build')
  else if (kb > BUDGET.earth) fails.push(`${earth} is ${kb.toFixed(0)} KB, over its budget of ${BUDGET.earth} KB`)
  return { fails, sizes, entry }
}

const SETS = [
  { name: 'laptop-dark', vp: { width: 1440, height: 900 }, theme: 'dark', laptop: true },
  { name: 'laptop-light', vp: { width: 1440, height: 900 }, theme: 'light', laptop: true },
  { name: 'phone-dark', vp: { width: 390, height: 844 }, theme: 'dark', mobile: true },
  { name: 'phone-light', vp: { width: 390, height: 844 }, theme: 'light', mobile: true },
]
/* what the run ignores: the map library's note when the browser draws WebGL in software, and a basemap a demo build does not have */
const NOISE = [
  /WebGL|GPU stall|GroupMarkerNotSet|swiftshader/i,
  /basemap\.pmtiles/,
  /Failed to load resource: the server responded with a status of 404/,
]

/* the map checks: a tint live.json would carry once country levels are shown, and what the demo's own data expects */
const TINT_FIXTURE = { IRQ: 1, IRN: 3, SAU: 2 }
/* a place signal (K8, 8.7): the demo reads no country, so Iraq's fire detections get a reading's fields and a usual with its SD,
   and a series that climbs out of it */
const placeSignalFixture = c => ({
  ...c,
  signals: (c.signals || []).map(s =>
    s.id !== 'fires'
      ? s
      : {
          ...s,
          points: s.points.map((p, i) => [p[0], 10 + (i % 3) + Math.max(0, i - 12) * 3]),
          latest: 31,
          usual: 11,
          role: 'reading',
          test: { pass: true, where: 'AS' },
          group: 'Physical',
          z: 2.4,
          live: true,
          base: { median: 11, sd: 2.5, n: 300, how: 'vs prior year (latest 30 days left out), modified z' },
        },
  ),
})
/* World's list at every window width it has to hold: a name on one line and whole, no text over the column beside it, and every × usual
   on one right edge */
const LIST_WIDTHS = {
  laptop: [2560, 1920, 1728, 1440, 1366, 1280, 1200, 1100, 1024, 900],
  phone: [899, 820, 768, 600, 430, 414, 390, 375, 360],
}
const listFaults = () => {
  const list = document.querySelector('[data-list]')
  const text = e => {
    const r = document.createRange()
    r.selectNodeContents(e)
    return r.getBoundingClientRect()
  }
  const out = [],
    edges = new Set()
  for (const row of list?.querySelectorAll('[data-row]') ?? []) {
    const cells = [...row.querySelector('[data-line], a').children].filter(e => {
      const s = getComputedStyle(e)
      return s.display !== 'none' && s.position !== 'absolute'
    })
    for (const c of cells) {
      const box = c.getBoundingClientRect(),
        t = text(c)
      if (c.textContent && (t.right > box.right + 0.5 || t.left < box.left - 0.5))
        out.push(`${row.dataset.row}: "${c.textContent}" is ${Math.round(t.width)} px wide in ${Math.round(box.width)}`)
    }
    const name = row.querySelector('[data-name]')
    if (name && !/^[ls]:/.test(row.dataset.row) && name.getClientRects().length > 1)
      out.push(`${row.dataset.row}: "${name.textContent}" takes two lines`)
    const times = row.querySelector('[data-times]')
    if (times?.textContent) edges.add(Math.round(text(times).right))
  }
  if (!list?.querySelector('[data-row]')) out.push('the list is empty')
  if (edges.size > 1) out.push(`× usual ends at ${[...edges].join(', ')} px`)
  return out
}
/* World's panels (DESIGN.md, "World's panels"): in every mix of open and closed no two parts touch, none leaves the window, and nothing
   written on them is cut */
const PANEL_WIDTHS = [900, 1024, 1240, 1920]
const panelsNow = () => {
  const open = p => {
    const e = document.querySelector(`[data-panel="${p}"]`)
    return !!e && !e.inert
  }
  return {
    list: open('list'),
    detail: open('detail'),
    time: !!document.querySelector('[aria-label="Fold the timeline"]'),
  }
}
const partFaults = () => {
  const box = (name, e) => ({ name, r: e.getBoundingClientRect() })
  const parts = [
    ...[...document.querySelectorAll('[data-panel]')].filter(e => !e.inert).map(e => box(e.dataset.panel, e)),
    ...[...document.querySelectorAll('[data-bar]')].map(e => box(`${e.dataset.bar} bar`, e)),
    ...[...document.querySelectorAll('[data-map-part]')].map(e => box(e.dataset.mapPart, e)),
    ...[...document.querySelectorAll('[data-sheet]:not([data-sheet="full"])')].map(e => box('the sheet', e)),
    /* the names on the globe: theatres, places, seas, cities and sites, none of which may lie over another or under a panel */
    ...[...document.querySelectorAll('[data-name][data-at]:not([data-at="off"])')].map(e =>
      box(`the name ${e.querySelector('.sr-only')?.textContent || e.textContent}`, e),
    ),
  ]
  const out = []
  parts.forEach(({ name, r }, i) => {
    if (r.left < 0 || r.top < 0 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5)
      out.push(`${name} leaves the window`)
    for (const o of parts.slice(i + 1))
      if (r.left < o.r.right - 0.5 && r.right > o.r.left + 0.5 && r.top < o.r.bottom - 0.5 && r.bottom > o.r.top + 0.5)
        out.push(`${name} touches ${o.name}`)
  })
  for (const e of document.querySelectorAll(
    '[data-bar] b, [data-bar] b + span, [data-panel]:not([inert]) [role=tab], [data-panel=time] .eyebrow',
  ))
    if (e.scrollWidth > e.clientWidth + 1) out.push(`"${e.textContent}" is cut`)
  for (const e of document.querySelectorAll('[data-panel]:not([inert])')) {
    const p = e.getBoundingClientRect()
    for (const c of e.querySelectorAll('button, a, h1, h2, p')) {
      const r = c.getBoundingClientRect()
      if (r.width && (r.right > p.right + 1 || r.left < p.left - 1) && !c.closest('.sr-only'))
        out.push(
          `"${(c.textContent || c.ariaLabel || '').slice(0, 40)}" passes the edge of the ${e.dataset.panel} panel`,
        )
    }
  }
  return out
}
/* A place's page: it has the parts it should, each part the row names is there and has a card in it, and a press brings it to the top of
   the panel (or, for the last ones, as far up as the page goes) and marks it. */
const PARTS = {
  theatre: ['now', 'signals', 'events', 'history', 'who'],
  'country-sau': ['now', 'signals', 'advice', 'places', 'history'],
}
async function sectionFaults(page, want) {
  const out = []
  const keys = await page.$$eval('[data-section]', e => e.map(x => x.dataset.section))
  if (want.some(k => !keys.includes(k))) return [`the page has the parts ${keys.join(', ')}, not ${want.join(', ')}`]
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const k of [...keys, 'now']) {
    await page.click(`[data-section="${k}"]`)
    await page.waitForTimeout(300)
    const bad = await page.evaluate(key => {
      const sec = document.querySelector(`[data-sec="${key}"]`),
        row = document.querySelector('[data-sections]').getBoundingClientRect(),
        sc = sec.closest('[data-keep-scroll], [data-phone-scroll]')
      if (!sec.querySelector('section')) return 'has no card'
      if (document.querySelector('[data-section][aria-current]')?.dataset.section !== key) return 'is not marked'
      const off = sec.getBoundingClientRect().top - row.bottom,
        ended = sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 4
      return sc.scrollTop > 0 && !ended && Math.abs(off) > 24 ? `stands ${Math.round(off)} px from the row` : ''
    }, k)
    if (bad) out.push(`the part ${k} ${bad}`)
  }
  await page.emulateMedia({ reducedMotion: null })
  return out
}
/* A signal pressed on a place's page takes the panel in its place, with the place's name on the way back. The arrow keys go on through
   the signals that page listed, and leaving returns to the page where it was scrolled to. */
async function stepFaults(page, laptop) {
  const out = []
  const links = await page.$$eval('[data-card="signals"] a[href*="/signal/"]', e => e.map(x => x.getAttribute('href')))
  if (links.length < 2) return [`its first signals are ${links.join(', ') || 'missing'}`]
  const now = () =>
    page.evaluate(() => ({
      path: location.pathname,
      open: document.querySelector('[data-signal-open]')?.dataset.signalOpen,
      top: Math.round(
        (
          document.querySelector('[data-place]')?.closest('[data-phone-scroll]') ||
          document.querySelector('[data-place] [data-keep-scroll]')
        )?.scrollTop ?? -1,
      ),
      back: document.querySelector('[aria-label^="Back to"]')?.getAttribute('aria-label') || '',
    }))
  const idOf = href => href.split('/').filter(Boolean).at(-1)
  await page.locator('[data-card="signals"] a[href*="/signal/"]').first().scrollIntoViewIfNeeded()
  const before = await now()
  await page.locator('[data-card="signals"] a[href*="/signal/"]').first().click()
  await page.waitForTimeout(900)
  const first = await now()
  if (first.open !== idOf(links[0]) || !first.back.includes('Saudi Arabia'))
    out.push(`its first signal opens ${JSON.stringify(first)}, not ${links[0]} with the way back to Saudi Arabia`)
  if (laptop) {
    await page.keyboard.press('ArrowDown')
    await page.waitForTimeout(700)
    const next = await now()
    if (next.open !== idOf(links[1])) out.push(`↓ from its first signal opens ${next.open}, not ${idOf(links[1])}`)
  }
  await page.keyboard.press('Escape')
  await page.waitForTimeout(900)
  const after = await now()
  if (after.open || after.path !== before.path || Math.abs(after.top - before.top) > 40)
    out.push(`leaving the signal shows ${JSON.stringify(after)}, not the page as it was (${JSON.stringify(before)})`)
  return out
}
/* Today: four counts, each a number that opens its list; and what changed, one row to an event, under its day */
async function todayFaults(page) {
  return page.evaluate(() => {
    const out = [],
      tiles = [...document.querySelectorAll('[data-tile]')]
    if (
      tiles.length !== 4 ||
      tiles.some(t => !/^\d/.test(t.querySelector('[data-count]')?.textContent) || !t.querySelector('a'))
    )
      out.push(`Today's counts read ${tiles.map(t => t.textContent).join(' | ')}`)
    const rows = [...document.querySelectorAll('[data-changed] [data-day] [data-event]')]
    if (!rows.length) out.push('What changed has no row')
    const said = rows.map(r => r.closest('[data-day]').dataset.day + r.textContent)
    const twice = said.find((x, i) => said.indexOf(x) !== i)
    if (twice) out.push(`What changed says "${twice}" twice`)
    return out
  })
}
/* Until the globe has come to its place and stands still. Its names come and go while it turns, and one that leaves in the middle of a
   reading has no text. A busy machine needs seconds before the first name is there. */
async function still(page) {
  const names = () =>
    page.evaluate(() =>
      [...document.querySelectorAll('[data-name][data-at]')].map(e => [e.dataset.at, e.style.transform]),
    )
  let was = '',
    same = 0
  for (let i = 0; i < 40 && same < 3; i++) {
    const all = await names()
    if (!all.length) return
    const is = all.join()
    same = is === was && all.some(([at]) => at !== 'off') ? same + 1 : 0
    was = is
    await page.waitForTimeout(250)
  }
}
/* A mark's page, a list, and a past day: its address opens it, a reload opens the same, and closing it leads to the page it stands on */
async function lastingFaults(page, name, rel) {
  const now = () =>
    page.evaluate(() => ({
      path: location.pathname + location.search,
      title:
        document.querySelector('[data-place] h1')?.textContent ||
        document.querySelector('[data-today]:not([data-today="now"])')?.dataset.today,
      mark: document.querySelector('[data-mark-open]')?.dataset.markOpen || '',
      cards: document.querySelectorAll('[data-cards] section').length,
    }))
  const ask = new URLSearchParams(rel.split('?')[1])
  const first = await now()
  if (name === 'mark-gone') {
    const said = await page.evaluate(() => document.body.innerText.includes('That page is no longer here'))
    return first.path === '/kestrel/' && said
      ? []
      : [`a mark that is gone leaves ${JSON.stringify(first)}, said: ${said}`]
  }
  const want = '/kestrel/' + rel
  if (decodeURIComponent(first.path) !== want || !first.title || !first.cards || first.mark !== (ask.get('mark') || ''))
    return [`opens as ${JSON.stringify(first)}`]
  await page.reload({ waitUntil: 'load' })
  await page.waitForSelector('[data-cards] section', { timeout: 15000 }).catch(() => null)
  await page.waitForTimeout(800)
  const again = await now()
  if (JSON.stringify({ ...again, cards: 0 }) !== JSON.stringify({ ...first, cards: 0 }))
    return [`a reload shows ${JSON.stringify(again)}, not ${JSON.stringify(first)}`]
  if (ask.has('d')) return []
  await page.keyboard.press('Escape')
  /* until the page has closed: a busy machine takes its time over it */
  let left = await now()
  const closed = () => left.path === want.split('?')[0] && !left.mark
  for (let i = 0; i < 25 && !closed(); i++) {
    await page.waitForTimeout(200)
    left = await now()
  }
  return closed() ? [] : [`Escape leads to ${JSON.stringify(left)}`]
}
/* The four counts open their lists, and the days of the timeline are one control that the arrows move */
async function timelineFaults(page) {
  const out = []
  const tiles = await page.$$eval('[data-tile] a', e => e.map(a => new URL(a.href).search))
  if (tiles.join(' ') !== '?list=ships ?list=sites ?list=tripwires ?list=signals')
    out.push(`Today's counts open ${tiles.join(', ')}`)
  const day = page.getByRole('slider', { name: 'Day to show, last 30 days' })
  if ((await day.count()) !== 1) return [...out, 'the timeline has no control for its days']
  await day.focus()
  await page.keyboard.press('ArrowLeft')
  await page.waitForTimeout(600)
  const back = await page.evaluate(() => [
    new URLSearchParams(location.search).get('d'),
    document.querySelector('[data-today]')?.dataset.today,
    document.querySelector('[role="slider"][aria-valuemax="30"]')?.getAttribute('aria-valuenow'),
  ])
  if (back[0] !== daysAgo(1) || back[1] !== daysAgo(1) || back[2] !== '29')
    out.push(`← on the timeline shows ${JSON.stringify(back)}, not ${daysAgo(1)}`)
  await page.keyboard.press('End')
  await page.waitForTimeout(600)
  if (await page.evaluate(() => location.search || document.querySelector('[data-today]')?.dataset.today !== 'now'))
    out.push('End on the timeline does not go back to today')
  return out
}
/* The phone's sheet (DESIGN.md, "On a phone"): its three rests, each reached by a pull and by a tap, with the head of its page whole at
   the lowest; the globe's names and tools clear of it and of each other on every phone and upright tablet; the open page in the place of
   the list; and the map's own address, which is World with the sheet down */
const SHEET_SIZES = [
  [360, 700],
  [390, 844],
  [430, 932],
  [700, 960],
  [768, 1024],
  [834, 1112],
  [899, 1000],
]
async function sheetFaults(page) {
  const out = []
  const now = () =>
    page.evaluate(() => {
      const s = document.querySelector('[data-sheet]'),
        r = s?.getBoundingClientRect(),
        head = s?.querySelector('[data-peek]')?.getBoundingClientRect()
      return {
        at: s?.dataset.sheet,
        top: Math.round(r?.top ?? -1),
        cut: Math.round((head?.bottom ?? 0) - (r?.bottom ?? 0)),
        path: location.pathname,
      }
    })
  /* until the sheet has followed the size of the screen and come to rest. The app lays itself out again a moment after the change, and
     on a busy machine a fixed wait can end before that: the pull then starts beside the handle. */
  const atRest = async () => {
    let was = NaN,
      same = 0
    for (let i = 0; i < 40 && same < 3; i++) {
      const [top, fits] = await page.evaluate(() => {
        const s = document.querySelector('[data-sheet]')
        /* the middle is a fixed share of the height, so a sheet that still stands at the last screen's height is told by it */
        const share = s.offsetTop / s.offsetParent.clientHeight
        return [s.getBoundingClientRect().top, s.dataset.sheet !== 'middle' || Math.abs(share - 0.45) < 0.01]
      })
      same = fits && top === was ? same + 1 : 0
      was = top
      await page.waitForTimeout(100)
    }
  }
  const pull = async (from, by) => {
    await atRest()
    const { top } = await now()
    await page.mouse.move(180, top + from)
    await page.mouse.down()
    for (let i = 1; i <= 6; i++) await page.mouse.move(180, top + from + (by * i) / 6)
    await page.mouse.up()
    await page.waitForTimeout(500)
    return (await now()).at
  }
  const tap = async () => {
    await page.locator('[data-handle]').click()
    await page.waitForTimeout(500)
    return (await now()).at
  }
  const go = async (what, got, want) => got === want || out.push(`the sheet is at ${got} after ${what}, not ${want}`)
  await go('opening World', (await now()).at, 'middle')
  for (const [width, height] of SHEET_SIZES) {
    await page.setViewportSize({ width, height })
    await atRest()
    for (const at of ['middle', 'low']) {
      if (at === 'low') await go('a pull down', await pull(12, 0.3 * height), 'low')
      let bad = await page.evaluate(partFaults)
      for (let i = 0; bad.length && i < 4; i++) {
        await page.waitForTimeout(300)
        bad = await page.evaluate(partFaults)
      }
      const s = await now()
      if (at === 'low' && s.cut > 0) bad.push(`its page's head is cut by ${s.cut} px`)
      if (bad.length) out.push(`the sheet at ${at}, ${width} px: ${[...new Set(bad)].slice(0, 3).join('; ')}`)
    }
    await go('a pull up from its lowest', await pull(60, -0.2 * height), 'middle')
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await atRest()
  await go('a tap in the middle', await tap(), 'high')
  await go('a tap at its highest', await tap(), 'middle')
  /* what is opened takes the place of the list, and the arrow at its top brings the list back */
  await page.locator('[data-list="theatres"] [data-row]').nth(1).locator('[data-line]').click()
  await page.waitForTimeout(900)
  if (!(await page.$('[data-sheet="middle"] [data-place="theatre"] h1')) || (await page.$('[data-list]')))
    out.push('a row of the list does not open its page in the sheet')
  await go('a pull down over a theatre', await pull(12, 300), 'low')
  if ((await now()).cut > 0) out.push(`a theatre's name is cut by ${(await now()).cut} px with the sheet at its lowest`)
  await go('a tap at its lowest', await tap(), 'middle')
  await page.locator('[data-page-head] button').first().click()
  await page.waitForTimeout(900)
  if (!(await page.$('[data-list="theatres"]'))) out.push('the arrow of a page does not bring the list back')
  await page.evaluate(to => {
    history.pushState({}, '', to)
    dispatchEvent(new PopStateEvent('popstate'))
  }, new URL('map/', BASE).pathname)
  await page.waitForTimeout(700)
  await go("opening the map's address", (await now()).at, 'low')
  await go("a tap at the map's address", await tap(), 'middle')
  if ((await now()).path !== new URL(BASE).pathname)
    out.push(`the sheet pulled up on the map leads to ${(await now()).path}`)
  /* Today is its third tab, with the timeline */
  await page.getByRole('tab', { name: 'Today' }).click()
  await page.waitForTimeout(400)
  return [...out, ...(await todayFaults(page)), ...(await timelineFaults(page))]
}
/* A full briefing (DESIGN.md, "A full briefing"): its address opens it and a reload keeps it; the cards of a column follow each other
   with no hole and nothing over anything else; a section moves it in place; Escape makes it the panel again, and so does Back */
async function fullFaults(page, laptop, rel) {
  const out = []
  const now = () =>
    page.evaluate(() => ({
      path: location.pathname + location.search,
      on: document.querySelector('[data-full]')?.dataset.full,
      name: document.querySelector('[data-place] h1')?.textContent,
      steps: history.length,
      down: document.querySelector('[data-keep-scroll], [data-phone-scroll]')?.scrollTop,
    }))
  const same = (a, b) => ['path', 'on', 'name'].every(k => a[k] === b[k])
  const wide = '/kestrel/' + rel,
    slim = wide.split('?')[0]
  const first = await now()
  if (first.path !== wide || first.on !== 'true' || !first.name || first.down)
    return [`opens as ${JSON.stringify(first)}`]
  const size = page.viewportSize()
  for (const [width, columns] of laptop
    ? [
        [1920, 3],
        [1440, 3],
        [1024, 2],
        [900, 2],
      ]
    : [
        [834, 2],
        [390, 1],
      ]) {
    await page.setViewportSize({ width, height: size.height })
    const look = () =>
      page.evaluate(columns => {
        const grid = document.querySelector('[data-briefing]'),
          room = grid.getBoundingClientRect(),
          cards = [...grid.querySelectorAll(':scope > section, :scope > [data-sec] > section')]
            .map(e => [e.dataset.card, e.getBoundingClientRect()])
            .filter(([, r]) => r.height)
        const by = {}
        for (const [k, r] of cards) (by[Math.round(r.left)] ??= []).push([k, r])
        const bad = []
        if (Object.keys(by).length !== Math.min(columns, cards.length))
          bad.push(`${Object.keys(by).length} columns, not ${columns}`)
        for (const col of Object.values(by)) {
          col.sort((a, b) => a[1].top - b[1].top)
          col.forEach(([k, r], i) => {
            if (r.right > room.right + 1 || r.left < room.left) bad.push(`${k} passes the edge`)
            const gap = i ? r.top - col[i - 1][1].bottom : r.top - Math.min(...cards.map(c => c[1].top))
            if (gap < (i ? 8 : 0) || gap > (i ? 24 : 8)) bad.push(`${Math.round(gap)} px over ${k}`)
          })
        }
        const all = [...document.querySelectorAll('[data-panel]')].filter(e => !e.inert).map(e => e.dataset.panel)
        if (innerWidth >= 900 && all.join() !== 'detail') bad.push(`the panels ${all.join(', ')} are open`)
        return bad
      }, columns)
    let bad = await look()
    /* the cards take their rows as they are drawn: a chart comes a moment after its card */
    for (let i = 0; bad.length && i < 6; i++) {
      await page.waitForTimeout(400)
      bad = await look()
    }
    if (bad.length) out.push(`at ${width} px: ${[...new Set(bad)].slice(0, 3).join('; ')}`)
  }
  await page.setViewportSize(size)
  await page.reload({ waitUntil: 'load' })
  await page.waitForSelector('[data-briefing] section', { timeout: 15000 }).catch(() => null)
  await page.waitForTimeout(800)
  if (!same(await now(), first)) out.push(`a reload shows ${JSON.stringify(await now())}`)
  const parts = page.locator('[data-section]')
  if ((await parts.count()) > 1) {
    await parts.nth(1).click()
    await page.waitForTimeout(500)
    const to = await now()
    if (to.on !== 'true' || !to.path.endsWith('?view=full') || to.path === first.path || to.steps !== first.steps)
      out.push(`its second part shows ${JSON.stringify(to)}`)
    await parts.first().click()
    await page.waitForTimeout(500)
  }
  await page.keyboard.press('Escape')
  await page.waitForTimeout(800)
  const panel = { ...first, path: slim, on: 'false' }
  if (!same(await now(), panel)) out.push(`Escape shows ${JSON.stringify(await now())}`)
  await page.locator('[data-full]').click()
  await page.waitForTimeout(800)
  if (!same(await now(), first)) out.push(`its button shows ${JSON.stringify(await now())}`)
  await page.goBack()
  await page.waitForTimeout(800)
  if (!same(await now(), panel)) out.push(`Back shows ${JSON.stringify(await now())}`)
  return out
}
/* The tour: every step points at a part that is on the screen, its card is whole and beside that part, and the last one ends it */
async function tourFaults(page) {
  const out = []
  await page.evaluate(() => dispatchEvent(new Event('ww-tour')))
  const look = () =>
    page.evaluate(() => {
      const d = document.querySelector('[role="dialog"][aria-label^="Tour"]')
      if (!d) return null
      const [spot, card] = [...d.children].map(e => e.getBoundingClientRect())
      const over =
        Math.max(0, Math.min(spot.right, card.right) - Math.max(spot.left, card.left)) *
        Math.max(0, Math.min(spot.bottom, card.bottom) - Math.max(spot.top, card.top))
      return {
        title: d.querySelector('h2').textContent,
        shown: getComputedStyle(d.children[0]).opacity === '1' && spot.width > 24 && spot.height > 24,
        whole: card.left >= 0 && card.top >= 0 && card.right <= innerWidth && card.bottom <= innerHeight,
        over: over / (card.width * card.height),
      }
    })
  const wrong = s => s && (!s.shown || !s.whole || s.over > 0.05)
  for (let i = 1; i < 9; i++) {
    await page.waitForTimeout(700)
    let s = await look()
    /* the light travels from part to part, which takes longer on a busy machine */
    for (let k = 0; wrong(s) && k < 6; k++) {
      await page.waitForTimeout(400)
      s = await look()
    }
    if (!s) return i === 5 ? out : [...out, `the tour ends after ${i - 1} steps, not 4`]
    if (wrong(s)) out.push(`the tour's step "${s.title}" stands as ${JSON.stringify(s)}`)
    await page.locator('[role="dialog"] [data-next]').click()
  }
  return [...out, 'the tour does not end']
}
/* What moves (DESIGN.md, "Motion"). Every other check runs with less motion, which cuts each move, so one that never runs would go unseen, as
   World's rows and its side panels did. Each is asked to move, and nothing of a move may stay behind. */
async function motionFaults(page) {
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  /* a row keeps the setting it was made with */
  await page.reload({ waitUntil: 'load' })
  await page.waitForSelector('[data-list="theatres"] [data-row]')
  await page.waitForTimeout(1500)
  await page.evaluate(() => {
    const seen = (window.__moves = new Set())
    addEventListener(
      'transitionrun',
      e => {
        const on = e.target.dataset ?? {}
        if (on.panel === 'list' && e.propertyName === 'translate') seen.add('the list panel')
        if (on.glide && e.propertyName === '--glide-from') seen.add('the mark of the chosen order')
        if ('dayFrame' in on && e.propertyName === 'transform') seen.add("the timeline's day")
      },
      true,
    )
    new MutationObserver(() => document.querySelector('[data-sliding]') && seen.add("World's rows")).observe(
      document.querySelector('[data-list="theatres"]'),
      { attributeFilter: ['data-sliding'], subtree: true },
    )
  })
  const order = page.getByRole('group', { name: 'Order of the theatres' })
  await order.getByRole('button', { name: 'Region' }).click()
  await page.waitForTimeout(700)
  await order.getByRole('button', { name: 'Status' }).click()
  await page.getByRole('slider', { name: 'Day to show, last 30 days' }).press('ArrowLeft')
  await page.waitForTimeout(300)
  await page.keyboard.press('End')
  for (let i = 0; i < 2; i++) {
    await page.keyboard.press('[')
    await page.waitForTimeout(500)
  }
  await page.waitForTimeout(700)
  const { seen, left } = await page.evaluate(() => ({
    seen: [...window.__moves],
    left: document.querySelectorAll('[data-sliding],[data-gliding],.ww-glide > span').length,
  }))
  await page.emulateMedia({ reducedMotion: 'reduce' })
  return [
    ...['the list panel', 'the mark of the chosen order', "the timeline's day", "World's rows"]
      .filter(x => !seen.includes(x))
      .map(x => `no move is seen of ${x}`),
    ...(left ? [`${left} parts of a move stay behind`] : []),
  ]
}

async function checkPanels(page, id) {
  const go = rel =>
    page.evaluate(to => {
      history.pushState({}, '', to)
      dispatchEvent(new PopStateEvent('popstate'))
    }, new URL(rel, BASE).pathname)
  /* a panel slides for 240 ms; with less motion it is there at once, so what is measured is where it stands */
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const width of PANEL_WIDTHS) {
    await page.setViewportSize({ width, height: 800 })
    /* World's front, and the place with the longest name; a theatre, whose bar has two more buttons, where both bars are tightest */
    for (const rel of ['', 'country/cod/', ...(width < 1024 ? [`${th0}/`] : [])]) {
      await go(rel)
      await page.waitForTimeout(700)
      for (const list of [true, false])
        for (const detail of [true, false])
          for (const time of [true, false]) {
            if (list && detail && width < 1240) continue // room for one
            const mix = [list && 'list', detail && 'details', time && 'timeline'].filter(Boolean).join(', ') || 'none'
            const at = `${id}: panels at ${width} px, /${rel}, ${mix} open`
            const want = { list, detail, time }
            for (let i = 0; i < 3; i++)
              for (const p of ['list', 'detail', 'time'])
                if ((await page.evaluate(panelsNow))[p] !== want[p]) {
                  if (p === 'time') await page.locator('[data-panel="time"] [aria-label$="the timeline"]').click()
                  else await page.keyboard.press(p === 'list' ? '[' : ']')
                  await page.waitForTimeout(60)
                }
            const now = await page.evaluate(panelsNow)
            if (['list', 'detail', 'time'].some(p => now[p] !== want[p])) {
              failures.push(`${at}: the keys do not reach it (${JSON.stringify(now)})`)
              continue
            }
            let bad = await page.evaluate(partFaults)
            /* the map's own parts follow the panels a moment later on a busy machine */
            for (let i = 0; bad.length && i < 4; i++) {
              await page.waitForTimeout(250)
              bad = await page.evaluate(partFaults)
            }
            if (bad.length) failures.push(`${at}: ${[...new Set(bad)].slice(0, 3).join('; ')}`)
          }
    }
  }
  /* what a reader closes stays closed, the focus goes to its bar and back, and "Only the map" is a look that is not kept */
  await page.setViewportSize({ width: 1440, height: 900 })
  await go('')
  const press = async (key, what, ok) => {
    await page.keyboard.press(key)
    await page.waitForTimeout(150)
    if (!(await page.evaluate(ok))) failures.push(`${id}: ${what}`)
  }
  for (const [p, key] of [
    ['list', '['],
    ['detail', ']'],
    ['time', null],
  ])
    if (!(await page.evaluate(panelsNow))[p]) {
      if (key) await page.keyboard.press(key)
      else await page.locator('[aria-label="Open the timeline"]').click()
      await page.waitForTimeout(100)
    }
  await page.locator('[data-hide="list"]').focus()
  await press('Enter', 'Hide the list does not move the focus to its bar', () =>
    document.activeElement?.matches('[data-show="list"]'),
  )
  await press('\\', 'the \\ key does not leave the map alone', () =>
    [...document.querySelectorAll('[data-panel="list"], [data-panel="detail"]')].every(e => e.inert),
  )
  await page.reload({ waitUntil: 'load' })
  await page.waitForSelector('[data-bar="list"]', { timeout: 15000 }).catch(() => null)
  const back = await page.evaluate(panelsNow)
  if (back.list || !back.detail || !back.time)
    failures.push(
      `${id}: a reload does not bring back the list closed, the details and timeline open (${JSON.stringify(back)})`,
    )
  await page.locator('[data-show="list"]').focus()
  await press('Enter', 'Show the list does not move the focus into it', () =>
    document.activeElement?.closest('[data-panel="list"]'),
  )
  /* a press on a row opens it, and the arrows then go on through the list, in place of it in the history */
  const rows = await page.$$eval('[data-list="theatres"] [data-row]', e => e.map(x => x.dataset.row))
  const steps = () => page.evaluate(() => [location.pathname.split('/').at(-2), history.length])
  await page.locator(`[data-row="${rows[0]}"] [data-line]`).click()
  await page.waitForTimeout(900)
  const first = await steps()
  for (const i of [1, 2]) {
    await page.keyboard.press('ArrowDown')
    await page.waitForTimeout(900)
    const now = await steps()
    if (now[0] !== rows[i] || now[1] !== first[1])
      failures.push(`${id}: ↓ from ${rows[i - 1]} opens ${now[0]} in ${now[1] - first[1]} new steps, not ${rows[i]}`)
  }
  await page.evaluate(() => localStorage.removeItem('ww-panels'))
  await page.emulateMedia({ reducedMotion: null })
}
const BRIEF = JSON.parse(fs.readFileSync(path.join(site, 'data/v1/brief.json'), 'utf8'))
/* the country with the highest standing danger, which World's Countries list opens with */
const TOP = JSON.parse(fs.readFileSync(path.join(site, 'data/v1/places.json'), 'utf8'))
  .places.filter(p => p.k === 'c')
  .reduce((a, b) => ((b.ch ?? 0) > (a.ch ?? 0) ? b : a))
const th0 = (BRIEF.theatres.find(t => t.id === 'iran') || BRIEF.theatres[0]).id
const LIVE = JSON.parse(fs.readFileSync(path.join(site, 'data/v1/map/live.json'), 'utf8'))
/* the early warning goes on every core country of its theatre (live.json's outlines), the highest where two theatres share one */
const MAP_NAME = Object.fromEntries(
  JSON.parse(fs.readFileSync(path.join(site, 'data/v1/countries.json'), 'utf8')).countries.map(c => [
    c.id.toUpperCase(),
    c.map,
  ]),
)
/* and so do its attacks against their usual, from 1.2 times and from twice (map/land.ts) */
const WARNED = {},
  USUAL = {}
for (const t of [...BRIEF.theatres, ...(BRIEF.newer || [])]) {
  const v = { Normal: 0, Watch: 1, Elevated: 2, Critical: 3 }[t.level] || 0,
    times = t.warning?.usual4 ? t.warning.last4 / t.warning.usual4 : t.warning?.last4 > 5 ? 2 : 0,
    u = times >= 2 ? 2 : times >= 1.2 ? 1 : 0
  for (const i of LIVE.outlines?.find(o => o.id === t.id)?.members || []) {
    const n = MAP_NAME[i]
    if (n && v) WARNED[n] = Math.max(WARNED[n] || 0, v)
    if (n && u) USUAL[n] = Math.max(USUAL[n] || 0, u)
  }
}
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8')

const exe = chrome()
if (!exe) {
  console.error('FAIL no Chrome or Chromium found; set CHROME=/path/to/chrome')
  process.exit(1)
}
const srv = await serve()
const BASE = `http://127.0.0.1:${srv.address().port}/kestrel/`
const browser = await chromium.launch({
  executablePath: exe,
  headless: true,
  args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
const failures = [],
  report = { routes: {}, budgets: null },
  seen = new Set()
/* a path the site holds: a file, or a folder with an index.html. A theatre's or a signal's address is written by pages.py. */
const localOk = p => {
  const f = path.join(site, decodeURIComponent(p).replace(/^\/kestrel\//, ''))
  return fs.existsSync(f) && (fs.statSync(f).isFile() || fs.existsSync(path.join(f, 'index.html')))
}
const b = budgets()
report.budgets = b.sizes
for (const f of b.fails) failures.push(`budget: ${f}`)
console.log(
  `budget  entry ${b.entry} ${b.sizes[path.basename(b.entry || '')] ?? '?'} KB gzip${b.fails.length ? '; ' + b.fails.join('; ') : ', all scripts within budget'}`,
)

if (one && !SETS.some(s => s.name === one)) {
  console.error(`FAIL no set called ${one}: ${SETS.map(s => s.name).join(', ')}`)
  process.exit(2)
}
for (const set of one ? SETS.filter(s => s.name === one) : quick ? SETS.slice(0, 1) : SETS) {
  const ctx = await browser.newContext({
    viewport: set.vp,
    isMobile: !!set.mobile,
    hasTouch: !!set.mobile,
    deviceScaleFactor: 1,
    serviceWorkers: 'block',
    reducedMotion: 'reduce',
  })
  await ctx.addInitScript(t => {
    try {
      localStorage.setItem('ww-toured', '1')
      localStorage.setItem('ww-hinted', '1')
      localStorage.setItem('ww-theme', t)
    } catch {
      /* private */
    }
  }, set.theme)
  for (const [name, rel] of routes()) {
    if (name === 'wall' && set.mobile) continue // the wall opens World under 900 px wide
    const page = await ctx.newPage(),
      errs = []
    page.on('console', m => {
      if (m.type() === 'error' && !NOISE.some(n => n.test(m.text()))) errs.push(m.text().slice(0, 240))
    })
    page.on('pageerror', e => errs.push('page error: ' + e.message.slice(0, 240)))
    const id = `${set.name}/${name}`,
      r = { errors: errs }
    const store = {
      'follow-old': { 'ww-follow': '["iran"]' },
      'follow-country': { 'ww-follow': '["iran","c:sau"]' },
      'follow-pair': { 'ww-follow': '["c:irq"]' },
      'start-on': { 'ww-follow': '["c:irq"]', 'ww-prefs': '{"start":"c:irq"}' },
    }[name]
    if (store)
      await page.addInitScript(o => {
        for (const [k, v] of Object.entries(o)) localStorage.setItem(k, v)
      }, store)
    if (name === 'place-signal' || name === 'signals-place')
      await page.route('**/data/v1/country/irq.json', async rt => {
        const res = await rt.fetch()
        await rt.fulfill({ response: res, json: placeSignalFixture(await res.json()) })
      })
    /* a hidden reading is a fixture: the demo scores two countries, both of which share their theatre's page, so Saudi Arabia is given
       Iran's signals and its reading, hidden */
    if (name.startsWith('country-hidden'))
      await page.route('**/data/v1/country/sau.json', async rt => {
        const res = await rt.fetch()
        const irn = JSON.parse(fs.readFileSync(path.join(site, 'data/v1/country/irn.json'), 'utf8'))
        const own = await res.json(),
          has = new Set(own.signals.map(x => x.id))
        const weeks = Array.from({ length: 52 }, (_, i) => [`2026-W${i + 1}`, i % 5])
        const signals = irn.signals
          .filter(x => has.has(x.id))
          .map((x, i) => (i ? x : { ...x, role: 'reading', live: true, weeks }))
        const json = { ...own, signals, reading: { ...irn.reading, shown: false } }
        await rt.fulfill({ response: res, json })
      })
    /* the pictures of a heat are NASA's; the check is of the page, so they are answered here */
    if (name === 'mark-heat')
      await page.route('https://gibs.earthdata.nasa.gov/**', rt =>
        rt.fulfill({
          contentType: 'image/svg+xml',
          body: '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>',
        }),
      )
    let tintStyle = 'fill'
    if (name === 'map-danger')
      await page.route('**/data/v1/map/live.json', async rt => {
        const res = await rt.fetch()
        const j = await res.json()
        tintStyle = j.tintStyle || 'fill'
        await rt.fulfill({ response: res, json: { ...j, tint: TINT_FIXTURE } })
      })
    try {
      const resp = await page.goto(BASE + rel, { waitUntil: 'load', timeout: 60000 })
      await page.waitForSelector('#root > *', { timeout: 30000 })
      await page.waitForTimeout(1500)
      r.status = resp?.status()
      if (out) await page.screenshot({ path: path.join(out, `${set.name}-${name}.png`) })
      /* Places and the old addresses (K7): the filters survive a reload through the address, search ignores accents, and an old
         address swaps to its new one in place, so Back leaves it in one step */
      const at = await page.evaluate(() => ({
        path: location.pathname + location.search,
        steps: history.length,
        rows: [...document.querySelectorAll('[data-place-row]')].map(e => e.getAttribute('data-place-row')),
        head: document.querySelector('[data-head]')?.getAttribute('data-head') || null,
        off: !!document.querySelector('[data-absent="switched-off"]'),
      }))
      if (name === 'places-filtered') {
        if (!at.path.endsWith('/places/?kind=country&cont=AS')) failures.push(`${id}: the address became ${at.path}`)
        if (!at.rows.length || at.rows.some(r => !r.startsWith('c:')))
          failures.push(`${id}: the filtered list shows ${at.rows.length} rows, not countries only`)
      }
      /* while no country's level is shown, a level in the address says the reading is switched off, never "no place matches";
         once levels are shown (K2b; the demo has five at Critical), it lists the countries at that level */
      if (name === 'places-level' && (!at.rows.length || (!at.off && at.rows.some(r => !r.startsWith('c:')))))
        failures.push(
          `${id}: a level filter shows ${at.rows.length} rows (${at.rows.slice(0, 3).join(', ')}), switched-off note ${at.off}`,
        )
      if (name === 'places-search' && !at.rows.includes('c:civ'))
        failures.push(`${id}: "cote" does not find Côte d'Ivoire (${at.rows.slice(0, 5).join(', ')})`)
      if (name === 'countries' && !at.path.endsWith('/places/?kind=country'))
        failures.push(`${id}: /country/ became ${at.path}, not /places/?kind=country`)
      /* a fresh page has two steps (the blank page it opened over, then this one): a third would mean the swap pushed one */
      if (name === 'base-old' && (!at.path.endsWith(`/site/${rel.split('/')[1]}/`) || at.steps !== 2))
        failures.push(`${id}: /base/ became ${at.path} in ${at.steps} history steps`)
      /* a newer theatre has the page every theatre has, and says it is provisional */
      if (name === 'theatre-newer') {
        const has = await page.$$eval('[data-place="theatre"] [data-section]', e => e.map(x => x.dataset.section))
        const said = await page.$eval('[data-status]', e => e.dataset.status).catch(() => null)
        if (said !== 'provisional' || ['now', 'signals', 'events', 'history', 'who'].some(x => !has.includes(x)))
          failures.push(`${id}: a newer theatre says it is ${said}, with the parts ${has.join(', ')}`)
      }
      if (name === 'site') {
        /* once the globe has come to it, the open site is named there, whatever was seen at it */
        const named = `[data-name="b${rel.split('/')[1]}"]:not([data-at="off"])`
        if (!(await page.waitForSelector(named, { timeout: 15000 }).catch(() => null)))
          failures.push(`${id}: the open site has no name on the globe`)
        const cards = await page.$$eval('[data-place="site"] [data-card]', e => e.map(x => x.dataset.card))
        const pics = await page.$$eval('[data-place="site"] [data-card="passes"] svg', e => e.length)
        if (['why', 'passes', 'where', 'part-of'].some(c => !cards.includes(c)) || !pics)
          failures.push(`${id}: the site's page has the cards ${cards.join(', ')} and ${pics} charts of its passes`)
      }
      if (PARTS[name]) failures.push(...(await sectionFaults(page, PARTS[name])).map(f => `${id}: ${f}`))
      if (name === 'country-sau') failures.push(...(await stepFaults(page, set.laptop)).map(f => `${id}: ${f}`))
      if (name === 'theatre-newer-signals' && !(await page.$('[data-through="eth"] [data-fold="alone"]')))
        failures.push(`${id}: a newer theatre does not show its core country's signals`)
      const PAIR = {
        pair: '/drc/',
        'pair-signals': '/iraq/signals/?of=country',
        'pair-context': '/iraq/context/',
        'pair-facts': '/iran/',
      }[name]
      if (PAIR && (!at.path.endsWith('/kestrel' + PAIR) || at.steps !== 2))
        failures.push(`${id}: /${rel} became ${at.path} in ${at.steps} history steps, not ${PAIR}`)
      /* an old follow entry, one of a country and one of a country that shares its theatre's page all show on the page they mean */
      if (name === 'follow-old' && !(await page.$('[data-follow="iran"][aria-pressed="true"]')))
        failures.push(`${id}: an old follow entry ("iran") does not pin Iran`)
      if (name === 'follow-country' && !(await page.$('[data-follow="c:sau"][aria-pressed="true"]')))
        failures.push(`${id}: Saudi Arabia, followed as c:sau, does not show as followed`)
      if (name === 'follow-pair' && !(await page.$('[data-follow="iraq"][aria-pressed="true"]')))
        failures.push(`${id}: Iraq, followed as a country, does not show as followed on the page it shares`)
      if (name === 'start-on' && (!at.path.endsWith('/kestrel/iraq/') || at.steps !== 2))
        failures.push(`${id}: Start on Iraq opened ${at.path} in ${at.steps} history steps`)
      /* the stored follows and Start on belong to their route: the browser context is shared by the routes after it */
      if (store) await page.evaluate(keys => keys.forEach(k => localStorage.removeItem(k)), Object.keys(store))
      if (name === 'search-places') {
        await page.keyboard.press('Control+k')
        await page.waitForSelector('[cmdk-input]', { timeout: 5000 })
        await page.keyboard.type('cote')
        /* the list follows the query deferred and places.json arrives on first open: wait for Côte d'Ivoire to lead, then read */
        const pick = '[cmdk-item][data-selected="true"]'
        await page
          .waitForFunction(q => document.querySelector(q)?.getAttribute('data-value') === 'pc civ', pick, {
            timeout: 8000,
          })
          .catch(() => null)
        const hit = await page.evaluate(q => document.querySelector(q)?.getAttribute('data-value') || '', pick)
        if (hit !== 'pc civ') failures.push(`${id}: search for "cote" opens ${hit} first, not Côte d'Ivoire`)
        if (out) await page.screenshot({ path: path.join(out, `${set.name}-${name}-open.png`) })
        await page.keyboard.press('Escape')
        await page.waitForSelector('[cmdk-input]', { state: 'detached', timeout: 5000 }).catch(() => null)
      }
      if (/^(mark|list|day)(-|$)/.test(name))
        failures.push(...(await lastingFaults(page, name, rel)).map(f => `${id}: ${f}`))
      if (/^full(-|$)/.test(name)) failures.push(...(await fullFaults(page, set.laptop, rel)).map(f => `${id}: ${f}`))
      if (name === 'world') {
        if (set.mobile) failures.push(...(await sheetFaults(page)).map(f => `${id}: ${f}`))
        failures.push(...(await tourFaults(page)).map(f => `${id}: ${f}`))
      }
      /* the phone's bottom bar: four pages and More, whose sheet holds Record, the Guide and Settings */
      if (name === 'world' && set.mobile) {
        const more = page.getByRole('button', { name: 'More', exact: true })
        if (!(await more.count())) failures.push(`${id}: the bottom bar has no More`)
        else {
          await more.click()
          const items = await page
            .waitForSelector('[data-more]', { timeout: 5000 })
            .then(e => e.innerText())
            .catch(() => '')
          await page.waitForTimeout(400) // the sheet's entrance, for the screenshot
          if (!['Record', 'Guide', 'Settings'].every(w => items.includes(w)))
            failures.push(`${id}: the More sheet holds "${items.replace(/\s+/g, ' ')}"`)
          if (out) await page.screenshot({ path: path.join(out, `${set.name}-more.png`) })
          /* Settings opens as More closes, and stays open: closing More once took Settings with it */
          await page.locator('[data-more] button', { hasText: 'Settings' }).click()
          await page.waitForTimeout(900)
          if (!(await page.getByRole('dialog', { name: 'Settings' }).count()))
            failures.push(`${id}: Settings, opened from More, does not stay open`)
          await page.keyboard.press('Escape')
          await page.waitForSelector('[role=dialog]', { state: 'detached', timeout: 5000 }).catch(() => null)
        }
      }
      /* What changed for places (K8, 5.9): the demo moves a few places today. Today names the United Arab Emirates, whose standing
         danger moved, under its own name; DR Congo's page lists its travel advice change, place first */
      if (name === 'world' && !set.mobile) {
        failures.push(...(await todayFaults(page)).map(f => `${id}: ${f}`))
        failures.push(...(await timelineFaults(page)).map(f => `${id}: ${f}`))
        const place = await page.evaluate(
          () => document.querySelector('[data-changed] [data-event="place"]')?.textContent || '',
        )
        if (!place.includes('United Arab Emirates'))
          failures.push(`${id}: What changed does not name a place that changed today (${place})`)
        /* all 25 theatres on the first screen, none cut by the board's foot; and the countries, highest danger first */
        const cut = await page.evaluate(() => {
          const rows = [...document.querySelectorAll('[data-list="theatres"] [data-row]')]
          const foot = document.querySelector('[data-list="theatres"]')?.getBoundingClientRect().bottom ?? 0
          return [rows.length, rows.filter(r => r.getBoundingClientRect().bottom > foot + 1).length]
        })
        const all = BRIEF.theatres.length + (BRIEF.newer || []).length
        if (cut[0] !== all || cut[1])
          failures.push(`${id}: the board lists ${cut[0]} of ${all} theatres, ${cut[1]} of them below its foot`)
        await page.getByRole('tab', { name: /^Countries/ }).click()
        await page.waitForTimeout(400)
        const top = await page.evaluate(() => document.querySelector('[data-list="countries"] [data-row]')?.dataset.row)
        if (top !== `c:${TOP.id}`) failures.push(`${id}: the Countries list opens with ${top}, not ${TOP.n}`)
      }
      if (name === 'world') {
        for (const list of ['Theatres', 'Countries']) {
          await page.getByRole('tab', { name: new RegExp(`^${list}`) }).click()
          for (const width of LIST_WIDTHS[set.mobile ? 'phone' : 'laptop']) {
            await page.setViewportSize({ width, height: set.vp.height })
            await page.waitForTimeout(150)
            let bad = await page.evaluate(listFaults)
            /* the columns follow the list's own width, which a busy page can apply a moment after the window's */
            for (let i = 0; bad.length && i < 4; i++) {
              await page.waitForTimeout(250)
              bad = await page.evaluate(listFaults)
            }
            if (bad.length) failures.push(`${id}: ${list} at ${width} px: ${bad.slice(0, 3).join('; ')}`)
          }
        }
        await page.setViewportSize(set.vp)
      }
      /* a panel stands in the same place in either theme, so one set is enough */
      if (name === 'world' && set.name === 'laptop-dark') {
        await page.getByRole('tab', { name: /^Theatres/ }).click()
        for (const x of await motionFaults(page)) failures.push(`${id}: ${x}`)
        await checkPanels(page, id)
      }
      if (name === 'country') {
        const ch = await page.evaluate(() =>
          [...document.querySelectorAll('[data-changes] li')].map(e => [
            e.getAttribute('data-what'),
            e.textContent || '',
          ]),
        )
        if (
          !ch.some(([w, t]) => w === 'advice' && t.includes("Democratic Republic of the Congo's travel advice moved"))
        )
          failures.push(`${id}: the page does not list its travel advice change (${JSON.stringify(ch)})`)
      }
      /* the Record's additions (K8, 8.10): the Standing danger tab gives the test of the chance that sets the levels, its count since it
         went live and the signals number's own record; the Tripwires tab adds the record by place kind */
      if (name === 'record' && !set.mobile) {
        await page.getByRole('tab', { name: 'Standing danger' }).click()
        await page.waitForTimeout(500)
        const rc = await page.evaluate(() => ({
          rec: !!document.querySelector('[data-levels-record]') && !!document.querySelector('[data-country-record]'),
          gate: document.querySelector('[data-gate]')?.textContent || '',
          before: 0,
        }))
        rc.before = await page.locator('[data-country-before] tbody tr').count()
        if (!rc.rec || !rc.gate || rc.before !== 4)
          failures.push(`${id}: the Standing danger tab shows no test, count or signals record (${JSON.stringify(rc)})`)
        await page.getByRole('tab', { name: /^Tripwires/ }).click()
        await page.waitForTimeout(500)
        if (!(await page.locator('[data-place-wires] tbody tr').count()))
          failures.push(`${id}: the Tripwires tab has no record by place kind`)
        if (out) await page.screenshot({ path: path.join(out, `${set.name}-record-wires.png`) })
        await page.getByRole('tab', { name: 'Standing danger' }).click()
        await page.waitForTimeout(400)
        if (out) await page.screenshot({ path: path.join(out, `${set.name}-record-levels.png`) })
      }
      if (name === 'place-signal') {
        /* a country's own signal opens in the panel: whose it is, how it was tested there, and its line against its usual */
        const ps = await page.evaluate(() => ({
          head: document.querySelector('[data-place="signal"]')?.textContent.slice(0, 200) || '',
          bands: !!document.querySelector('[data-signal-open="fires.irq"] [data-bands]'),
          says: document.querySelector('[data-card="says"]')?.textContent || '',
        }))
        if (!ps.head.includes('Signal, Iraq') || !ps.head.includes('Fire detections'))
          failures.push(`${id}: the head reads "${ps.head}", not Iraq's fire detections`)
        if (!ps.bands) failures.push(`${id}: the chart draws no SD bands`)
        if (!ps.says.includes('Scored for Iraq: passed its test in Asia'))
          failures.push(`${id}: its first card reads "${ps.says}", not how it was tested`)
      }
      if (name === 'signal' || name === 'signal-old') {
        const open = rel.includes('?') ? rel.split('=')[1] : rel.split('/')[1]
        const drawer = await page.$(`[data-signal-open="${open}"]`)
        if (!drawer || !at.path.endsWith(`/signal/${open}/`))
          failures.push(`${id}: ${rel} opened ${at.path}, ${drawer ? 'with' : 'without'} the signal's drawer`)
        await page.keyboard.press('Escape')
        await page.waitForTimeout(600)
        if ((await page.$('[data-signal-open]')) || !page.url().endsWith('/signals/'))
          failures.push(`${id}: Escape left ${page.url()}, not the Signals page alone`)
      }
      if (name.startsWith('notfound') && !(await page.title()).startsWith('Not found'))
        failures.push(`${id}: ${rel} opened "${await page.title()}", not Not found`)
      if (name === 'signal-summed') {
        const b = await page.evaluate(() => document.querySelector('[data-basis]')?.getAttribute('data-basis') || '')
        if (b !== 'summed')
          failures.push(`${id}: the summed series does not say it is summed over members (${b || 'no note'})`)
      }
      if (name === 'signals-place') {
        const sp = await page.evaluate(() => ({
          path: location.pathname + location.search,
          ids: [...document.querySelectorAll('[data-sid]')].map(e => e.getAttribute('data-sid')),
          subs: [...document.querySelectorAll('[data-sid]')].map(e => e.textContent || ''),
          group: document.querySelector('[aria-label="Signal group"] [aria-pressed="true"]')?.textContent || '',
        }))
        if (!sp.ids.includes('fires.irq'))
          failures.push(`${id}: Iraq's own fire detections are not listed (${sp.ids.slice(0, 6)})`)
        if (!sp.ids.some(x => !x.includes('.'))) failures.push(`${id}: no theatre signal of Iraq's theatres is listed`)
        if (!sp.subs.every(t => /Iraq|Iran/.test(t))) failures.push(`${id}: a row is not labelled with its place`)
        if (sp.group !== 'Physical') failures.push(`${id}: the group from the address is not chosen (${sp.group})`)
        if (!sp.path.includes('place=irq') || !sp.path.includes('group=physical'))
          failures.push(`${id}: the address lost its filter (${sp.path})`)
      }
      /* Signals by country: rows of countries only, and the switch goes back to the theatres in the same step */
      if (name === 'signals-country') {
        const sc = await page.evaluate(() => ({
          ids: [...document.querySelectorAll('[data-sid]')].map(e => e.getAttribute('data-sid')),
          by: document.querySelector('[aria-label="Signals by"] [aria-pressed="true"]')?.textContent || '',
        }))
        if (sc.by !== 'Countries') failures.push(`${id}: the switch stands on "${sc.by}", not Countries`)
        if (!sc.ids.length || sc.ids.some(x => !/\.[a-z]{3}$/.test(x)))
          failures.push(`${id}: the list is not countries' signals (${sc.ids.slice(0, 5)})`)
        await page.locator('[aria-label="Signals by"] button', { hasText: 'Theatres' }).click()
        await page.waitForTimeout(400)
        const back = await page.evaluate(() => [location.pathname + location.search, history.length])
        if (!back[0].endsWith('/signals/') || back[1] !== at.steps)
          failures.push(`${id}: Theatres opened ${back[0]} in ${back[1] - at.steps} new history steps`)
      }
      /* on a phone the list by name opens its letters from one button: picked, that letter's first place stands under it */
      if (name === 'places-name' && set.mobile) {
        await page.getByRole('button', { name: 'Go to a letter' }).click()
        await page.locator('[role="dialog"] button', { hasText: /^S$/ }).click()
        await page.waitForTimeout(400)
        const first = await page.evaluate(() => {
          const foot = document.querySelector('nav[aria-label="Jump down Places"]').getBoundingClientRect().bottom
          const top = [...document.querySelectorAll('[data-place-row]')].find(
            e => e.getBoundingClientRect().top >= foot - 2,
          )
          return top?.innerText.split('\n')[0] || ''
        })
        if (!first.startsWith('S')) failures.push(`${id}: the letter S jumps to "${first}"`)
      }
      /* Satellite: every site has its name in words, as a card or a row, and a count under the bar filters by a press */
      if (name === 'ground') {
        const bare = await page.evaluate(
          () =>
            [...document.querySelectorAll('main li a, main li button')].filter(e => !(e.textContent || '').trim())
              .length,
        )
        if (bare) failures.push(`${id}: ${bare} sites have no name`)
        await page.locator('[aria-label="Sites by state"] button:enabled').first().click()
        await page.waitForTimeout(300)
        if (!page.url().includes('show=')) failures.push(`${id}: a count under the bar does not filter (${page.url()})`)
      }
      if (name === 'lane') {
        const l = await page.evaluate(() => ({
          incidents: document.querySelectorAll('[data-lane-incidents] li').length,
          wires: document.querySelector('[data-card="wires"]')?.textContent || '',
          late: !!document.querySelector('[data-card="ships"] [data-late]'),
          ships: !!document.querySelector('[data-ships]'),
        }))
        if (l.incidents !== 1) failures.push(`${id}: the lane lists ${l.incidents} incidents, not the demo's one`)
        /* the demo watches neither of a lane's tripwires, and the card says that instead of calling them quiet */
        if (!l.wires.includes('No tripwire is watched here yet'))
          failures.push(`${id}: its tripwires read "${l.wires}"`)
        /* the demo's transits end on 5 Oct, which the lane's health marks late: the card says so and gives no count as if of today */
        if (!l.late || l.ships) failures.push(`${id}: the late count of ships reads as current`)
        if (set.laptop) {
          const drawn = await page
            .waitForFunction(
              () => {
                const m = window.__map
                const src = m?.getSource('lane')?.serialize().data
                const inc = m?.getSource('lane-incidents')?.serialize().data
                return src?.features?.length && inc?.features?.length ? [src.features[0].id, inc.features.length] : null
              },
              null,
              { timeout: 15000 },
            )
            .then(h => h.jsonValue())
            .catch(() => null)
          if (!drawn || drawn[0] !== 'bab_el_mandeb' || drawn[1] !== 1)
            failures.push(`${id}: the map does not draw the lane and its incident (${JSON.stringify(drawn)})`)
        }
      }
      const scale = { 'map-danger': 'Standing danger', 'map-usual': 'Against usual' }[name]
      if (scale && set.laptop)
        await page
          .getByRole('group', { name: 'What the colours on the map show' })
          .getByRole('button', { name: scale })
          .click()
      if (name.startsWith('map-') && set.laptop) {
        const st = await page
          .waitForFunction(
            names => {
              const m = window.__map
              if (!m || !m.getSource('outlines') || !m.isStyleLoaded()) return null
              /* danger is a fill once country levels show skill, a rim (lvo) until then (docs/ROLLUP_PLAN.md) */
              const fs = n => m.getFeatureState({ source: 'countries', id: n }) || {}
              const by = n => ['warning', 'usual', 'danger', 'lvo'].filter(k => fs(n)[k])
              const lv = n => fs(n)[by(n)[0]] || 0
              const feats = m.getSource('outlines').serialize().data.features
              if (!feats.length) return null
              return {
                lv: Object.fromEntries(names.map(n => [n, lv(n)])),
                both: names.filter(n => by(n).length > 1).length,
                by: [...new Set(names.flatMap(by))].join(),
                rims: names.filter(n => fs(n).lvo).length,
                outlines: feats.length,
                shown: JSON.stringify(m.getFilter('outlines')),
              }
            },
            ['Iraq', 'Iran', 'Saudi Arabia', 'Israel', 'Dem. Rep. Congo', ...Object.keys(WARNED)],
            { timeout: 15000 },
          )
          .then(h => h.jsonValue())
          .catch(() => null)
        if (!st) failures.push(`${id}: the map did not load its outlines`)
        else if (st.both) failures.push(`${id}: ${st.both} countries are coloured by two scales at once`)
        else if (name === 'map-danger') {
          const want = { Iraq: 1, Iran: 3, 'Saudi Arabia': 2, Israel: 0, 'Dem. Rep. Congo': 0 }
          if (Object.entries(want).some(([n, v]) => st.lv[n] !== v))
            failures.push(
              `${id}: the land by standing danger reads ${JSON.stringify(st.lv)}, not ${JSON.stringify(want)}`,
            )
          else if ((tintStyle === 'outline') !== st.rims > 0)
            failures.push(`${id}: live.json asks for ${tintStyle}, but ${st.rims} countries are drawn as rims`)
        } else if (name === 'map-warning' || name === 'map-usual') {
          const [by, want] = name === 'map-usual' ? ['usual', USUAL] : ['warning', WARNED]
          const off = Object.entries(want).filter(([n, v]) => st.lv[n] !== v)
          if (!Object.keys(want).length || off.length || st.by !== by)
            failures.push(
              `${id}: the land by ${by} (${st.by}): ${off.map(([n, v]) => `${n} carries ${st.lv[n]}, not ${v}`).join('; ') || 'nothing is coloured, or by another scale'}`,
            )
        } else if (!st.shown.includes(`"${th0}"`))
          failures.push(`${id}: the open theatre's outline is not drawn (${st.shown})`)
        /* the middle of the globe is the middle of what the panels leave free, from the first panel that closes */
        if (name === 'map-warning') {
          const had = await page.evaluate(() => window.__map.getPadding().left)
          await page.keyboard.press('[')
          const went = await page
            .waitForFunction(x => window.__map.getPadding().left < x, had, { timeout: 5000 })
            .catch(() => null)
          if (!went) failures.push(`${id}: the globe does not follow when the list closes`)
          await page.keyboard.press('[')
          await page.waitForTimeout(300)
        }
      }
      if (name === 'pair-facts') {
        const h = await page.evaluate(() => {
          const text = q => document.querySelector(`[data-place="theatre"] ${q}`)?.textContent || ''
          return {
            now: text('[data-now]:not([data-now="none"])'),
            next: text('[data-card="now"]'),
            who: text('[data-card="who"]'),
          }
        })
        if (!h.now || !h.next || !h.who.includes('17%'))
          failures.push(
            `${id}: Iran's page does not say what is happening, what is next and how dangerous it is (${JSON.stringify(h)})`,
          )
      }
      /* a reading that is switched off gives no number in either of its two rows, and says why; its history is the signals' own */
      if (name.startsWith('country-hidden')) {
        await page.click('[data-fold="year"]')
        await page.waitForTimeout(200)
        const h = await page.evaluate(() => ({
          rows: ['danger', 'unusual'].map(
            k => document.querySelector(`[data-fact="${k}"] > :last-child`)?.textContent || '',
          ),
          level: !!document.querySelector('[data-adds-up] [data-score]'),
          year: document.querySelectorAll('[data-year] li').length,
        }))
        if (h.rows.some(t => t !== 'Not yet switched on') || h.level || !h.year)
          failures.push(`${id}: a reading that is switched off shows ${JSON.stringify(h)}`)
      }
      if (set.laptop && name !== 'kit') {
        const doc = await page.evaluate(() => [
          document.scrollingElement.scrollHeight,
          innerHeight,
          document.scrollingElement.scrollWidth,
          innerWidth,
        ])
        r.doc = doc
        if (doc[0] > doc[1] + 1 || doc[2] > doc[3] + 1)
          failures.push(`${id}: the page scrolls as a whole (${doc[2]} x ${doc[0]} in a ${doc[3]} x ${doc[1]} window)`)
      }
      /* the old name (K10): no page shows "WarWatch" except the Guide's one line saying Kestrel was called that, nor in its title */
      {
        const seen = await page.evaluate(() => [document.title, document.body.innerText])
        const shown = (seen[0] + '\n' + seen[1]).replace(/was called WarWatch until/g, '')
        if (/WarWatch/.test(shown)) failures.push(`${id}: shows the old name "WarWatch"`)
      }
      /* words: no raw name from the code or the data ("tr_preforce"), no word said twice ("Cargo cargo"), and one name for each
         thing (docs/NAMING.md). What a source sent back is folded away as code, and a report's headline is the outlet's own */
      if (name !== 'kit') {
        const said = await page.evaluate(() => {
          const own = document.body.cloneNode(true)
          for (const e of own.querySelectorAll('code,script,style,[data-verbatim]')) e.remove()
          const w = document.createTreeWalker(own, NodeFilter.SHOW_TEXT)
          const out = []
          while (w.nextNode()) out.push(w.currentNode.data)
          return out
        })
        const raw = said.flatMap(t => [
          ...(t.match(/\b[a-z]{2,}_[a-z0-9_]+\b/g) || []),
          ...(t.match(/\b([A-Za-z]{4,}) \1\b/gi) || []),
          ...(t.match(/\bmembers['’] sum\b|\bbeside the box\b/g) || []),
        ])
        if (raw.length) failures.push(`${id}: raw or doubled words: ${[...new Set(raw)].slice(0, 6).join(', ')}`)
      }
      /* links: none empty or undefined, and every link inside Kestrel answers with a page (not the Not found page) */
      const hrefs = await page.evaluate(() => [...document.querySelectorAll('a')].map(a => a.getAttribute('href')))
      for (const h of hrefs) {
        if (h == null || !h.trim() || /undefined|null|\$\{/.test(h)) {
          failures.push(`${id}: a link with href=${JSON.stringify(h)}`)
          continue
        }
        const u = new URL(h, page.url())
        if (u.origin === new URL(BASE).origin && !seen.has(u.pathname)) {
          seen.add(u.pathname)
          if (!localOk(u.pathname)) failures.push(`${id}: link to ${u.pathname} has no page`)
        }
      }
      r.links = hrefs.length
      /* hit areas (audit U7): every control answers at least 24 px on a laptop and 44 px on a phone, counting the .tap helper's
         ::before, a field's label, and leaving out a link or term inside a sentence (the WCAG inline exception) */
      if (name !== 'kit') {
        const min = set.mobile ? 44 : 24
        const small = await page.evaluate(min => {
          const out = []
          for (const el of document.querySelectorAll(
            'button,a[href],input,select,summary,[role=button],[role=tab],[role=switch],[role=slider]',
          )) {
            const r = el.getBoundingClientRect(),
              cs = getComputedStyle(el)
            if (
              !r.width ||
              !r.height ||
              cs.visibility === 'hidden' ||
              el.closest('[inert],[aria-hidden=true]') ||
              r.bottom < 0 ||
              r.top > innerHeight * 3
            )
              continue
            if (
              (cs.display === 'inline' || cs.display === 'inline-block') &&
              el.parentElement &&
              el.parentElement.textContent.length > el.textContent.length + 20
            )
              continue
            let w = r.width,
              h = r.height
            for (const pe of ['::before', '::after']) {
              const a = getComputedStyle(el, pe)
              if (a.content !== 'none' && a.position === 'absolute') {
                w = Math.max(w, parseFloat(a.width) || 0)
                h = Math.max(h, parseFloat(a.height) || 0)
              }
            }
            const lab = el.tagName === 'INPUT' && el.closest('label')
            if (lab) {
              const q = lab.getBoundingClientRect()
              w = Math.max(w, q.width)
              h = Math.max(h, q.height)
            }
            if (w < min - 0.5 || h < min - 0.5)
              out.push(
                `${Math.round(w)}x${Math.round(h)} ${el.tagName.toLowerCase()} "${(el.getAttribute('aria-label') || el.textContent || '').trim().slice(0, 40)}"`,
              )
          }
          return [...new Set(out)]
        }, min)
        r.small = small
        for (const x of small.slice(0, 5)) failures.push(`${id}: a control under ${min} px: ${x}`)
      }
      if (name !== 'kit') {
        await still(page)
        await page.evaluate(AXE)
        const v = await page.evaluate(async () =>
          (await window.axe.run(document, { resultTypes: ['violations'] })).violations.map(x => ({
            id: x.id,
            impact: x.impact,
            n: x.nodes.length,
            at: x.nodes.slice(0, 2).map(n => n.target.join(' ').slice(0, 90)),
          })),
        )
        r.axe = v
        for (const x of v.filter(x => x.impact === 'serious' || x.impact === 'critical'))
          failures.push(`${id}: accessibility ${x.impact} ${x.id} (${x.n}) at ${x.at.join(' | ')}`)
      }
    } catch (e) {
      failures.push(`${id}: did not open (${e.message.split('\n')[0].slice(0, 160)})`)
    }
    for (const e of errs) failures.push(`${id}: console error ${e}`)
    report.routes[id] = r
    await page.close()
  }
  await ctx.close()
  console.log(`${set.name.padEnd(12)} ${routes().length} routes opened`)
}
await browser.close()
srv.close()
if (out)
  fs.writeFileSync(
    path.join(out, one ? `smoke-${one}.json` : 'smoke.json'),
    JSON.stringify({ failures, ...report }, null, 1),
  )
for (const f of failures) console.log('FAIL ' + f)
console.log(failures.length ? `smoke: ${failures.length} failure(s)` : 'smoke: PASS')
process.exit(failures.length ? 1 : 0)
