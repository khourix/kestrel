// Unit tests for the app's addresses (audit S1). Run: npm test (node --test with type stripping; no browser, no build).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  parsePath,
  pathFor,
  legacyHash,
  isLegacyPath,
  placesKind,
  placesWords,
  type Route,
} from '../src/app/address.ts'

test('each page has its address', () => {
  assert.deepEqual(parsePath(''), { v: 'brief' })
  assert.deepEqual(parsePath('index.html'), { v: 'brief' })
  assert.deepEqual(parsePath('signals/'), { v: 'signals', th: undefined })
  assert.deepEqual(parsePath('signals/iran/'), { v: 'signals', th: 'iran' })
  /* a theatre's signals are read by theatre, whatever the address asks */
  assert.deepEqual(parsePath('signals/iran/?by=country'), { v: 'signals', th: 'iran' })
  assert.deepEqual(parsePath('country/'), { v: 'places', q: { kind: 'country' } })
  assert.deepEqual(parsePath('country/cod/'), { v: 'country', id: 'cod' })
  assert.deepEqual(parsePath('country/COD/'), { v: 'notfound', kind: 'country', id: 'COD' })
  assert.equal(pathFor({ v: 'country', id: 'cod' }), 'country/cod/')
  assert.deepEqual(parsePath('record/'), { v: 'record' })
  assert.deepEqual(parsePath('ground/'), { v: 'ground' })
  assert.deepEqual(parsePath('map/'), { v: 'map' })
  assert.deepEqual(parsePath('wall/'), { v: 'wall' })
  assert.deepEqual(parsePath('site/al_udeid/'), { v: 'site', id: 'al_udeid' })
  assert.deepEqual(parsePath('places/'), { v: 'places' })
  assert.deepEqual(parsePath('signal/us_boots_awards/'), { v: 'signal', id: 'us_boots_awards' })
})

test('a theatre and its tabs', () => {
  assert.deepEqual(parsePath('iran/'), { v: 'theatre', id: 'iran', tab: undefined })
  assert.deepEqual(parsePath('iran/ground/'), { v: 'theatre', id: 'iran', tab: 'ground' })
  assert.deepEqual(parsePath('iran/signals/index.html'), { v: 'theatre', id: 'iran', tab: 'signals' })
  assert.deepEqual(parsePath('iran?d=2026-11-10'), { v: 'theatre', id: 'iran', tab: undefined })
  /* the country's own signals, on a page a theatre shares with its country; nowhere else does it mean anything */
  assert.equal(pathFor({ v: 'theatre', id: 'iran', tab: 'signals', of: 'country' }), 'iran/signals/?of=country')
  assert.deepEqual(parsePath('iran/?of=country'), { v: 'theatre', id: 'iran', tab: undefined })
  assert.deepEqual(parsePath('iran/signals/?of=theatre'), { v: 'theatre', id: 'iran', tab: 'signals' })
})

test('the query and the anchor are not part of the path', () => {
  assert.deepEqual(parsePath('signals/?s=x#y'), { v: 'signals', th: undefined })
  assert.deepEqual(parsePath('site/al_udeid/?d=2026-11-10#x'), { v: 'site', id: 'al_udeid' })
})

test('every route goes back to the address it came from', () => {
  const routes: Route[] = [
    { v: 'brief' },
    { v: 'theatre', id: 'iran' },
    { v: 'theatre', id: 'iran', tab: 'history' },
    { v: 'signals' },
    { v: 'signals', th: 'gulf' },
    { v: 'record' },
    { v: 'ground' },
    { v: 'map' },
    { v: 'wall' },
    { v: 'site', id: 'nsa_bahrain' },
    { v: 'places' },
    { v: 'places', q: { kind: 'country', cont: 'AF', level: 'watch' } },
    { v: 'signal', id: 'us_boots_awards' },
    { v: 'glossary' },
    { v: 'theatre', id: 'ukraine', wire: 'airspace' },
    { v: 'theatre', id: 'iran', tab: 'signals', of: 'country' },
    { v: 'theatre', id: 'iran', tab: 'context' },
    { v: 'signals', show: 'strong' },
    { v: 'signals', by: 'country' },
    { v: 'signals', by: 'country', place: 'irq', group: 'news' },
    { v: 'signals', place: 'ukr', group: 'news', show: 'tripwires' },
    { v: 'places', q: { kind: 'country', sort: '-name' } },
    { v: 'record', tab: 'wires' },
    { v: 'ground', show: 'changed' },
    { v: 'site', id: 'nsa_bahrain', tab: 'history' },
  ]
  for (const r of routes) {
    const back = parsePath(pathFor(r))
    assert.deepEqual(JSON.parse(JSON.stringify(back)), JSON.parse(JSON.stringify(r)), pathFor(r))
  }
  assert.equal(pathFor({ v: 'theatre', id: 'iran', tab: 'now' }), 'iran/')
  assert.equal(pathFor({ v: 'site', id: 'al_udeid' }), 'site/al_udeid/')
})

test('the Guide lives at guide/, and its old address glossary/ still opens it', () => {
  assert.deepEqual(parsePath('guide/'), { v: 'glossary' })
  assert.deepEqual(parsePath('glossary/'), { v: 'glossary' })
  assert.equal(pathFor({ v: 'glossary' }), 'guide/')
  assert.equal(pathFor({ v: 'glossary', term: 'sd' }), 'guide/#sd')
})

test('a filter, an order or a tab the app does not know is left out, and a path that goes on too long is not found', () => {
  assert.deepEqual(parsePath('signals/?show=loud'), { v: 'signals', th: undefined })
  assert.deepEqual(parsePath('places/?kind=country&sort=colour'), { v: 'places', q: { kind: 'country' } })
  assert.equal(placesKind({ sort: 'name' }), 'country') // an order is not a filter
  for (const x of ['record/foo/', 'map/foo/', 'guide/foo/', 'wall/foo/', 'ground/foo/', 'signals/iran/foo/'])
    assert.deepEqual(parsePath(x), { v: 'notfound', kind: 'page', id: `/${x}` })
})

test('the not-found page keeps the address as typed', () => {
  assert.equal(pathFor({ v: 'notfound', kind: 'page' }, '/no/such/'), 'no/such/')
})

test('links from before the switch-over move to their page', () => {
  assert.equal(legacyHash(''), null)
  assert.deepEqual(legacyHash('#/theatre/iran/now'), { v: 'theatre', id: 'iran', tab: 'now' })
  assert.deepEqual(legacyHash('#iran'), { v: 'theatre', id: 'iran', tab: undefined })
  assert.deepEqual(legacyHash('#iran/signals'), { v: 'theatre', id: 'iran', tab: 'signals' })
  assert.deepEqual(legacyHash('#iran/markets'), { v: 'theatre', id: 'iran', tab: 'signals' })
  assert.deepEqual(legacyHash('#ukraine/alerts'), { v: 'theatre', id: 'ukraine', tab: 'history' })
  assert.deepEqual(legacyHash('#overview'), { v: 'brief' })
  assert.deepEqual(legacyHash('#region/mideast'), { v: 'brief' })
  assert.deepEqual(legacyHash('#signals?q=boots'), { v: 'signals' })
  assert.deepEqual(legacyHash('#activity'), { v: 'map' })
  assert.deepEqual(legacyHash('#settings/method'), { v: 'record' })
  assert.equal(legacyHash('#Not-A-Theatre!'), null)
})

test('old hash links are read only at the root and at next/', () => {
  assert.equal(isLegacyPath(''), true)
  assert.equal(isLegacyPath('index.html'), true)
  assert.equal(isLegacyPath('next/'), true)
  assert.equal(isLegacyPath('next/index.html'), true)
  assert.equal(isLegacyPath('glossary/'), false)
  assert.equal(isLegacyPath('iran/'), false)
})

test('a country and its tabs (KESTREL_SPEC.md 4.3), both ways', () => {
  const rows: [string, Route][] = [
    ['country/irq/', { v: 'country', id: 'irq' }],
    ['country/irq/signals/', { v: 'country', id: 'irq', tab: 'signals' }],
    ['country/irq/ground/', { v: 'country', id: 'irq', tab: 'ground' }],
    ['country/irq/history/', { v: 'country', id: 'irq', tab: 'history' }],
    ['country/irq/context/', { v: 'country', id: 'irq', tab: 'context' }],
    ['signal/fires.irq/', { v: 'signal', id: 'fires.irq' }],
    ['signal/firms_iran/', { v: 'signal', id: 'firms_iran' }],
    ['signal/incidents.red_sea/', { v: 'signal', id: 'incidents.red_sea' }],
    ['signals/?place=irq&group=news', { v: 'signals', th: undefined, place: 'irq', group: 'news' }],
    ['signals/iran/', { v: 'signals', th: 'iran' }],
  ]
  for (const [path, r] of rows) {
    const got = parsePath(path)
    assert.deepEqual(JSON.parse(JSON.stringify(got)), JSON.parse(JSON.stringify(r)), path)
    assert.equal(pathFor(got), path, path)
    assert.deepEqual(parsePath(pathFor(got)), got, path)
  }
  assert.equal(pathFor({ v: 'country', id: 'irq', tab: 'now' }), 'country/irq/')
})

test('bad ids open Not found for their kind', () => {
  assert.deepEqual(parsePath('country/iraq/'), { v: 'notfound', kind: 'country', id: 'iraq' })
  assert.deepEqual(parsePath('country/ir/'), { v: 'notfound', kind: 'country', id: 'ir' })
  assert.deepEqual(parsePath('signal/fires.zz9/'), { v: 'notfound', kind: 'signal', id: 'fires.zz9' })
  assert.deepEqual(parsePath('country/irq/maps/'), { v: 'notfound', kind: 'page', id: '/country/irq/maps/' })
  assert.deepEqual(parsePath('country/irq/signals/x/'), { v: 'notfound', kind: 'page', id: '/country/irq/signals/x/' })
})

test('a tab another page has, on a page without it, opens the page itself', () => {
  assert.equal(pathFor(parsePath('country/irq/now/')), 'country/irq/')
  assert.equal(pathFor(parsePath('lane/hormuz/ground/')), 'lane/hormuz/')
  assert.equal(pathFor(parsePath('site/al_udeid/history/')), 'site/al_udeid/')
  /* a word that is no page's tab is still a wrong address */
  assert.equal(parsePath('lane/hormuz/x/').v, 'notfound')
  assert.equal(parsePath('site/al_udeid/x/').v, 'notfound')
})

test('Places opens on countries, and a search or filter without a kind looks through every kind', () => {
  assert.equal(placesKind(undefined), 'country')
  assert.equal(placesKind({}), 'country')
  assert.equal(placesKind({ kind: 'lane' }), 'lane')
  assert.equal(placesKind({ q: 'suez' }), 'all')
  assert.equal(placesKind({ level: 'critical' }), 'all')
  assert.equal(pathFor(parsePath('places/?kind=all')), 'places/?kind=all')
  assert.equal(placesWords({ kind: 'country', level: 'critical', cont: 'AF' }), 'critical countries in Africa')
})

test('Places keeps its filters in the address, in a fixed order (KESTREL_SPEC.md 4.4)', () => {
  const rows: [string, Route][] = [
    ['places/', { v: 'places' }],
    ['places/?kind=country', { v: 'places', q: { kind: 'country' } }],
    ['places/?kind=country&cont=AF&level=watch', { v: 'places', q: { kind: 'country', cont: 'AF', level: 'watch' } }],
    ['places/?now=war&sees=poor&q=c%C3%B4te', { v: 'places', q: { now: 'war', sees: 'poor', q: 'côte' } }],
    ['site/al_udeid/', { v: 'site', id: 'al_udeid' }],
  ]
  for (const [path, r] of rows) {
    const got = parsePath(path)
    assert.deepEqual(JSON.parse(JSON.stringify(got)), JSON.parse(JSON.stringify(r)), path)
    assert.equal(pathFor(got), path, path)
  }
  /* keys come out in their order whatever order they went in, and a value a key does not allow is dropped */
  assert.equal(pathFor(parsePath('places/?level=critical&kind=theatre')), 'places/?kind=theatre&level=critical')
  assert.deepEqual(parsePath('places/?kind=planet&level=high'), { v: 'places' })
})

test('old addresses open their new page (KESTREL_SPEC.md 4.5)', () => {
  assert.deepEqual(parsePath('base/al_udeid/'), { v: 'site', id: 'al_udeid' })
  assert.equal(pathFor(parsePath('base/al_udeid/')), 'site/al_udeid/')
  assert.equal(pathFor(parsePath('country/')), 'places/?kind=country')
  assert.equal(pathFor(parsePath('glossary/')), 'guide/')
})

test('lane and site ids that break their rule open Not found', () => {
  assert.deepEqual(parsePath('site/..%2Fx/'), { v: 'notfound', kind: 'site', id: '../x' })
  assert.deepEqual(parsePath('base/a%20b/'), { v: 'notfound', kind: 'site', id: 'a b' })
  assert.deepEqual(parsePath('lane/Red Sea/'), { v: 'notfound', kind: 'lane', id: 'Red Sea' })
  assert.deepEqual(parsePath('lane/hormuz/x/'), { v: 'notfound', kind: 'lane', id: 'hormuz' })
  assert.deepEqual(parsePath('lane/hormuz/'), { v: 'lane', id: 'hormuz' })
  assert.equal(pathFor({ v: 'lane', id: 'red_sea' }), 'lane/red_sea/')
  assert.deepEqual(parsePath('watchlist/'), { v: 'notfound', kind: 'page', id: '/watchlist/' })
  assert.deepEqual(parsePath('places/x/'), { v: 'notfound', kind: 'page', id: '/places/x/' })
})

test('a mark and a list stand on World, or on the place whose address they are at', () => {
  const both: [string, Route][] = [
    ['?mark=ship:ukmto-2026-264', { v: 'mark', id: 'ship:ukmto-2026-264' }],
    ['iran/?mark=ship:ukmto-2026-264', { v: 'mark', id: 'ship:ukmto-2026-264', over: { v: 'theatre', id: 'iran' } }],
    ['?mark=heat:28.653,44.193,2026-12-22T23:58Z', { v: 'mark', id: 'heat:28.653,44.193,2026-12-22T23:58Z' }],
    ['?mark=sea:4-2028/26', { v: 'mark', id: 'sea:4-2028/26' }],
    ['?list=tripwires', { v: 'list', list: 'tripwires' }],
    ['site/engels/?list=sites', { v: 'list', list: 'sites', over: { v: 'site', id: 'engels' } }],
    ['?list=ships&at=56.4,25.3&km=180', { v: 'list', list: 'ships', at: [56.4, 25.3], km: 180 }],
  ]
  for (const [path, route] of both) {
    const read = parsePath(path) as Extract<Route, { v: 'mark' | 'list' }>
    /* the theatre's own route carries an empty tab */
    assert.deepEqual(JSON.parse(JSON.stringify(read)), route)
    assert.equal(pathFor(route), path)
  }
})

test('a mark or a list the app does not know is dropped, and the place opens', () => {
  assert.deepEqual(parsePath('?mark=plane:abc'), { v: 'brief' })
  assert.deepEqual(parsePath('?mark=ship:'), { v: 'brief' })
  assert.deepEqual(parsePath('?mark=ship:<b>'), { v: 'brief' })
  assert.deepEqual(parsePath('?list=everything'), { v: 'brief' })
  assert.deepEqual(parsePath('signals/?list=ships'), { v: 'signals', th: undefined })
  /* a point off the Earth is no point; a reach out of range is the usual one */
  assert.deepEqual(parsePath('?list=ships&at=200,25'), { v: 'list', list: 'ships' })
  assert.deepEqual(parsePath('?list=ships&at=56,25&km=-4'), { v: 'list', list: 'ships', at: [56, 25], km: 180 })
  /* a point means something for ships alone */
  assert.deepEqual(parsePath('?list=sites&at=56,25'), { v: 'list', list: 'sites' })
})

test('a full briefing is the address of its place with view=full, on every kind of place and no other page', () => {
  for (const [path, r] of [
    ['yemen/?view=full', { v: 'theatre', id: 'yemen', tab: undefined, full: true }],
    ['country/cod/signals/?view=full', { v: 'country', id: 'cod', tab: 'signals', full: true }],
    ['site/al_udeid/?view=full', { v: 'site', id: 'al_udeid', full: true }],
    ['lane/hormuz/?view=full', { v: 'lane', id: 'hormuz', full: true }],
  ] as [string, Route][]) {
    assert.deepEqual(parsePath(path), r)
    assert.equal(pathFor(r), path)
  }
  for (const path of ['?view=full', 'signals/?view=full', 'places/?view=full', 'map/?view=full'])
    assert.ok(!('full' in parsePath(path)), path)
  assert.ok(!('full' in parsePath('yemen/?view=half')))
})

test('a mark opened over a full briefing leads back to it', () => {
  const r: Route = {
    v: 'mark',
    id: 'ship:ukmto-2026-261',
    over: { v: 'theatre', id: 'yemen', tab: undefined, full: true },
  }
  assert.deepEqual(parsePath(pathFor(r)), r)
})
