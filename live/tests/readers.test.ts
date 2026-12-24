/* Every reader on a real answer of its source, saved on 24 December 2026 and cut short. */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import * as air from '../src/air.ts'
import * as alarms from '../src/alarms.ts'
import * as news from '../src/news.ts'
import * as sea from '../src/sea.ts'
import * as world from '../src/world.ts'
import { countryAt, iso, link, plain, rss, theatreAt, when } from '../src/util.ts'

const raw = (f: string) => readFileSync(new URL(`./samples/${f}`, import.meta.url), 'utf8')
const json = (f: string) => JSON.parse(raw(f))
const NOW = Date.parse('2026-12-24T14:46:00Z')
const MIN = 60_000

test('military aircraft: type, operator and class as the build names them; masts and unplaced ones left out', () => {
  const body = json('mil.json')
  body.ac.push({ hex: 'ae0001', t: 'TWR', lat: 1, lon: 1 }, { hex: 'ae0002', t: 'C17' })
  const r = air.military(body, NOW)
  assert.equal(
    r.part!.length,
    json('mil.json').ac.filter((a: { t?: string; lat?: number }) => a.t !== 'TWR' && a.lat !== undefined).length,
  )
  const c17 = r.part![0]!
  assert.deepEqual(
    [c17.call, c17.class, c17.o, c17.ct, c17.emergency],
    ['RCH1800', 'lift', 'US Air Force, Air Mobility Command', 'United States', false],
  )
  assert.equal(r.counts!.length, 17, 'a theatre with none counts as none')
  assert.deepEqual(r.items, [])
})
test('an emergency code is news once a day for each aircraft', () => {
  const r = air.military(
    { ac: [{ hex: 'ae144a', t: 'C17', flight: 'RCH1 ', lat: 33, lon: 43, squawk: '7700', emergency: 'general' }] },
    NOW,
  )
  assert.match(r.items![0]!.title, /C-17.*RCH1, signals 7700: general emergency/)
  assert.equal(r.items![0]!.th, 'iraq')
  assert.throws(() => air.military({} as never, NOW), /no aircraft list/)
})
test('GPS near a hub: the share needs ten aircraft before it is filed', () => {
  const h = { id: 'israel', th: 'israel', lat: 32, lon: 35.5, r: 250 }
  const few = air.hub(json('hub.json'), h, NOW)
  assert.deepEqual(
    few.counts!.map(c => c.key),
    ['hub.israel.n'],
  )
  const ac = Array.from({ length: 20 }, (_, i) => ({ lat: 32, lon: 35, nac_p: i < 5 ? 0 : 9 }))
  const r = air.hub({ ac: [...ac, { lat: 32, lon: 35, nac_p: 0, alt_baro: 'ground' }] }, h, NOW)
  assert.deepEqual([r.part!.n, r.part!.bad, r.counts![1]!.v], [20, 5, 25])
})
test('the whole sky: counted by country and theatre, and half an answer is an error, not an empty sky', () => {
  const s = json('opensky.json')
  assert.throws(() => air.skies(s), /only \d+ aircraft/)
  const at = (lat: number, lon: number, ground = false, seen = s.time) => [
    'a',
    'b',
    'c',
    seen,
    seen,
    lon,
    lat,
    9000,
    ground,
  ]
  const states = [
    ...Array(600).fill(at(48.8, 2.3)),
    at(50.4, 30.5),
    at(50.4, 30.5, true),
    at(50.4, 30.5, false, s.time - 500),
  ]
  const r = air.skies({ time: s.time, states })
  assert.deepEqual(
    [r.part!.all, r.part!.cc.FR, r.part!.cc.UA, r.part!.th.ukraine, r.part!.th.korea],
    [601, 600, 1, 1, 0],
  )
})

const known: alarms.Cities = Object.fromEntries(
  Object.entries(json('tzeva_cities.json').cities as Record<string, { en: string; lat: number; lng: number }>).map(
    ([k, v]) => [k, [v.en, v.lat, v.lng]],
  ),
)
test('sirens: named in English, placed, no drills, sounding for ten minutes', () => {
  const past = alarms.history(json('tzeva_history.json'))
  const now = 1797911064_000 + 5 * MIN
  const r = alarms.sirens([...past, { time: 1797911064, cities: ['חניתה'], threat: 0, isDrill: true }], known, now)
  assert.equal(r.items!.length, past.length)
  assert.deepEqual(
    r.part!.map(s => [s.threat, s.places[0]!.n]),
    [
      ['Rocket sirens', 'Arab al-Aramshe'],
      ['Drone sirens', 'Hanita'],
    ],
  )
  assert.equal(r.items![0]!.sev, 3)
  assert.equal(theatreAt(r.part![0]!.ll![1], r.part![0]!.ll![0]), 'israel')
})
test('sirens: a threat number nobody explained is an alert, and an unknown town keeps its own name', () => {
  const r = alarms.sirens([{ time: NOW / 1000, cities: ['עיר חדשה'], threat: 9 }], known, NOW)
  assert.equal(r.items![0]!.title, 'Alert: עיר חדשה')
  assert.equal(r.items![0]!.ll, undefined)
  assert.throws(() => alarms.cities(json('tzeva_cities.json')), /short/)
})
test('the stream and the check name one siren the same', () => {
  const a = { time: 1797911064, cities: ['חניתה', 'ערב אל עראמשה'], threat: 0, isDrill: false }
  const s = alarms.streamed(
    JSON.stringify({ type: 'ALERT', data: { ...a, cities: [...a.cities].reverse(), notificationId: 'x' } }),
  )
  assert.equal(alarms.sirens(s, known, NOW).items![0]!.id, alarms.sirens([a], known, NOW).items![0]!.id)
  assert.deepEqual([alarms.streamed('pong'), alarms.streamed('{"type":"SYSTEM_MESSAGE","data":{}}')], [[], []])
})

test('Ukraine: an alert is placed by its oblast, and a new one does not hide behind one that stood for months', () => {
  const r = alarms.raids(json('ua.json'), NOW)
  const dnipro = r.part!.filter(x => x.n === 'Dnipropetrovsk Oblast' && x.kind === 'Air raid')
  assert.deepEqual(
    dnipro.map(x => [x.standing, x.places[0]]),
    [
      [false, 'Synelnykove district'],
      [true, 'Pokrovska community'],
    ],
  )
  assert.ok(
    r.part!.every(x => x.ll),
    'every oblast in the sample is on the map',
  )
  assert.ok(r.part!.some(x => x.id === 'Luhansk-air_raid-standing' && x.whole))
  assert.equal(iso(r.at!), '2026-12-24T14:42:16Z')
  const { began } = alarms.raidNews([], r.part!)
  assert.ok(began.every(i => NOW - Date.parse(i.t) < alarms.STANDING_MS))
  assert.ok(began.some(i => i.title === 'Air raid alert: Dnipropetrovsk Oblast (Synelnykove district)'))
})
test('Ukraine: an alert ends when it is gone, not when it grows old', () => {
  const [fresh] = alarms.raids(json('ua.json'), NOW).part!.filter(x => !x.standing)
  assert.deepEqual(alarms.raidNews([fresh!], []).ended, [`ua-${fresh!.id}-${fresh!.since}`])
  assert.deepEqual(alarms.raidNews([fresh!], [{ ...fresh!, id: `${fresh!.id}-standing`, standing: true }]).ended, [])
  assert.deepEqual(alarms.raidNews([fresh!], [fresh!]), { began: [], ended: [] })
})

test('quakes: small and far ones are not news; two agencies agree on one', () => {
  assert.deepEqual(world.usgs(json('usgs.json')).items, [])
  const e = world.emsc(json('emsc.json')).items!
  assert.equal(e[0]!.title, 'Magnitude 5.6 earthquake, Mindanao, Philippines')
  const u = world.usgs({
    features: [
      {
        id: 'us1',
        geometry: { coordinates: [126.6, 5.7, 70] },
        properties: { mag: 5.5, place: '99 km S of Mindanao', time: Date.parse(e[0]!.t) + 4000, type: 'earthquake' },
      },
    ],
  }).items!
  assert.ok(world.sameQuake(u[0]!, e[0]!))
  assert.deepEqual(world.gdacs(json('gdacs.json')).items, [], 'green alerts are left out')
})
test('outages: the telescope gap that dimmed five countries at once is not shown, nor routes at 98%', () => {
  assert.deepEqual(world.outages(json('ioda.json'), NOW).part, [])
  const a = (time: number, level: string, value: number) => ({
    datasource: 'bgp',
    entity: { code: 'IR' },
    time,
    level,
    value,
    historyValue: 1000,
  })
  const t = NOW / 1000 - 3600
  const r = world.outages(
    { data: [a(t + 600, 'critical', 200), a(t, 'critical', 400), a(t - 600, 'normal', 1000)] },
    NOW,
  )
  assert.deepEqual([r.part![0]!.pct, r.part![0]!.since], [20, iso(t * 1000)])
  assert.equal(r.items![0]!.title, 'Internet in Iran: routing at 20% of usual')
  assert.deepEqual(world.outages({ data: [a(t, 'critical', 200), a(t + 60, 'normal', 1000)] }, NOW).part, [])
})
test('airspace: a closure in a theatre is told, a runway lamp and a cancelled notice are not', () => {
  const body = json('notam.json')
  assert.deepEqual(world.notams(body, NOW).items, [])
  const one = (o: object) => ({
    properties: {
      coreNOTAMData: {
        notam: {
          ...body.data.geojson[0].properties.coreNOTAMData.notam,
          issued: '2026-12-24T14:00:00Z',
          type: 'N',
          ...o,
        },
      },
    },
  })
  const rows = [
    one({
      id: 'a',
      number: 'A1/26',
      affectedFir: 'OIIX',
      selectionCode: 'QRTCA',
      coordinates: '3540N05120E',
      text: 'TEHRAN FIR CLOSED TO ALL TRAFFIC',
    }),
    one({ id: 'b', selectionCode: 'QLLAS', coordinates: '3540N05120E', text: 'RWY LIGHTS U/S DUE MISSILE DAMAGE' }),
    one({ id: 'c', type: 'C', selectionCode: 'QRTCA', coordinates: '3540N05120E', text: 'CLOSED' }),
    one({ id: 'd', selectionCode: 'QRTCA', coordinates: '4030N07400W', text: 'AIRSPACE CLOSED' }),
  ]
  const r = world.notams({ data: { geojson: rows } } as never, NOW)
  assert.deepEqual(
    r.items!.map(i => [i.id, i.th]),
    [['notam-a', 'iran']],
  )
  assert.match(r.items![0]!.title, /^Airspace notice A1\/26 \(OIIX\): TEHRAN FIR CLOSED/)
  assert.deepEqual(world.qPoint('4737N05245W'), [-52.75, 47.617])
})
test('heat: three looks, no known flare, no place that burns every day', () => {
  const rows = world.firms(raw('goes.csv'))
  const now = Math.max(...rows.map(r => r.t))
  const r = world.heat(rows, now)
  assert.ok(r.part!.length > 0 && r.part!.every(h => h.n >= 3 && !world.flare(h.ll[1], h.ll[0])))
  const all = new Set([...r.cells.values()].flatMap(c => [...c]))
  assert.deepEqual(world.heat(rows, now, all).part, [])
  assert.throws(() => world.firms('Invalid MAP_KEY.'), /Invalid MAP_KEY/)
})
test('news events: read from the zip, inside the theatres, and shown only when two articles agree', async () => {
  const b = readFileSync(new URL('./samples/gdelt.zip', import.meta.url))
  const rows = world.gdelt(await world.unzip(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer))
  assert.ok(rows.length > 0 && rows.every(r => ['18', '19', '20'].includes(r.root)))
  const { part } = world.events(rows, NOW)
  assert.ok(part!.length > 0 && part!.every(e => e.th))
  assert.deepEqual(world.newsPlaces(part!, NOW), [], 'one article each')
  const more = [...part!, { ...part![0]!, url: 'https://example.org/second' }]
  assert.deepEqual(
    world.newsPlaces(more, NOW).map(p => [p.n, p.articles]),
    [[part![0]!.n, 2]],
  )
  assert.deepEqual(world.newsPlaces(more, NOW + 7 * 3600_000), [])
  assert.equal(
    world.gdeltFile('1 a http://x.org/1.gkg.csv.zip\n2 b http://x.org/20261224144500.export.CSV.zip\n'),
    'http://x.org/20261224144500.export.CSV.zip',
  )
})
test('prices, the rial, markets', () => {
  assert.deepEqual(
    world.prices(json('hyper.json'), NOW).part!.map(q => [q.id, q.px]),
    [
      ['brent', 87.766],
      ['wti', 80.6],
      ['ttf', 57],
      ['gold', 3634],
    ],
  )
  assert.throws(() => world.prices([{ universe: [] }, []], NOW), /none of the contracts/)
  assert.deepEqual(
    world.rial(json('rial.json'), NOW).part!.map(q => [q.px, q.unit]),
    [[291370, 'toman']],
  )
  const o = world.odds(json('poly.json'))
  assert.ok(o.length > 0 && o.every(x => x.th && x.vol >= 50_000))
  assert.deepEqual(
    world.oddsNews([{ ...o[0]!, p: 0.4, h1: 0.12 }], NOW).map(i => i.title.endsWith('40%, up 12 points in an hour')),
    [true],
  )
})
test('space weather and launches', () => {
  assert.equal(world.kp(json('kp.json'), NOW).items!.length, 0)
  assert.match(world.kp([{ time_tag: '2026-12-24T14:39:00', estimated_kp: 6.67 }], NOW).items![0]!.title, /Kp 6.7/)
  const l = world.launches(json('launches.json'), NOW).part!
  assert.deepEqual(l.map(x => x.n)[0], 'Long March 2C | Unknown Payload')
})

test('headlines: about a war and a theatre, from the last day, title, source and link only', () => {
  const kyiv = news.OUTLETS.find(o => o.id === 'kyiv')!
  const r = news.outlet(raw('news_kyiv.xml'), kyiv, NOW)
  assert.ok(r.items!.length >= 1)
  assert.deepEqual(Object.keys(r.items![0]!).sort(), ['feed', 'id', 'kind', 'src', 't', 'th', 'title', 'url'])
  assert.ok(news.outlet(raw('news_dw.xml'), kyiv, NOW).at! > NOW - 24 * 60 * MIN, 'RSS 1.0 dates are read too')
})
test('headlines: a feed that stopped in 2018 or leads with last year gives none, and its age shows', () => {
  for (const f of ['news_xinhua.xml', 'news_jpost.xml']) {
    const r = news.outlet(raw(f), news.OUTLETS[0]!, NOW)
    assert.deepEqual(r.items, [])
    assert.ok(r.at! < NOW - 365 * 24 * 60 * MIN)
  }
  assert.throws(() => news.outlet('<html>Just a moment</html>', news.OUTLETS[0]!, NOW), /no items/)
})
test('Google News: the outlet comes off the title, and the same story has one name', () => {
  const r = news.search(raw('gnews.xml'), 'iran', NOW)
  assert.ok(r.items!.length >= 1 && r.items!.every(i => i.src && !i.title.endsWith(i.src)))
  assert.ok(
    news.search(raw('gnews.xml'), 'drc', NOW).items!.every(i => i.th !== 'drc'),
    'the theatre its words name, whichever search found it',
  )
  assert.equal(news.storyId('Iran strike: 3 killed'), news.storyId('Iran Strike – 3 killed'))
})
test('embassies: the last week, no holiday hours', () => {
  const p = news.POSTS.find(x => x.cc === 'IQ')!
  const r = news.embassy(raw('embassy_iq.xml'), p, NOW)
  assert.deepEqual(
    r.items!.map(i => [i.th, i.title]),
    [['iraq', 'Security Alert: U.S. Mission Iraq – December 22, 2026']],
  )
  assert.deepEqual(news.embassy(raw('embassy_kr.xml'), p, NOW).items, [], 'a routine message')
  assert.deepEqual(news.embassy(raw('embassy_eg.xml'), p, NOW).items, [], 'last alert in August')
})
test('NetBlocks posts have no title: the first words of the post stand for it', () => {
  const x = `<rss><channel><item><guid>https://mastodon.social/@netblocks/1</guid><link>https://mastodon.social/@netblocks/1</link><pubDate>Thu, 24 Dec 2026 10:00:00 +0000</pubDate><description>&lt;p&gt;⚠️ Confirmed: Live metrics show a disruption to internet connectivity across &lt;a href="x"&gt;Iran&lt;/a&gt;&lt;/p&gt;</description></item></channel></rss>`
  const [i] = news.netblocks(x, NOW).items!
  assert.deepEqual(
    [i!.title, i!.th],
    ['Confirmed: Live metrics show a disruption to internet connectivity across Iran', 'iran'],
  )
  assert.ok(news.relief(raw('reliefweb.xml'), NOW).at)
})

test('ships: the navy ones first, and a message moves only the ship it is about', () => {
  const ts = NOW / 1000 - 3600
  const list = sea.follow({
    ships: {
      '1': { t: 55, la: 1, lo: 1, ts, n: 'GUARD' },
      '338000001': { t: 35, la: 26, lo: 56, ts, n: 'NAVY', sog: 3 },
      '3': { t: 70, la: 1, lo: 1, ts },
      '4': { t: 35, ts },
    },
  })
  assert.deepEqual(
    list.map(s => s.name),
    ['NAVY', 'GUARD'],
  )
  const m = new Map(list.map(s => [s.mmsi, s]))
  const msg = (MMSI: number, latitude: number) =>
    JSON.stringify({
      MessageType: 'PositionReport',
      MetaData: { MMSI, latitude, longitude: 56.5, time_utc: '2026-12-24 14:45:01.123456789 +0000 UTC' },
      Message: { PositionReport: { Sog: 12.4 } },
    })
  assert.deepEqual(
    [
      sea.heard(msg(338000001, 26.5), m, NOW)!.ll,
      sea.heard(msg(338000001, 26.5), m, NOW)!.spd,
      sea.heard(msg(338000001, 26.5), m, NOW)!.t,
    ],
    [[56.5, 26.5], 12.4, '2026-12-24T14:45:01Z'],
  )
  assert.deepEqual(
    [sea.heard(msg(999, 26.5), m, NOW), sea.heard(msg(338000001, 91), m, NOW), sea.heard('{"error":"x"}', m, NOW)],
    [undefined, undefined, undefined],
  )
  assert.ok(!sea.subscription('KEY', list).includes('"3"'))
})

test('a source’s words can carry no markup, no hidden marks and no odd link', () => {
  assert.equal(
    plain('<![CDATA[<b>A</b> &amp; &lt;script&gt;alert(1)&lt;/script&gt; \u202eB\u0000]]>'),
    'A & alert(1) B',
  )
  assert.equal(plain('one two three', 9), 'one two…')
  assert.deepEqual(
    [link('javascript:alert(1)'), link('/a'), link('https://a.org/?a=1&amp;b=2')],
    [undefined, undefined, 'https://a.org/?a=1&b=2'],
  )
  assert.deepEqual(
    [when('2026-12-24T14:39:00'), when('soon'), when(5)],
    [Date.parse('2026-12-24T14:39:00Z'), undefined, undefined],
  )
  const [e] = rss(
    '<feed><entry><title>T</title><link href="https://a.org/1"/><updated>2026-12-24T01:00:00Z</updated><id>x</id></entry></feed>',
  )
  assert.deepEqual([e!.url, e!.t, e!.id], ['https://a.org/1', Date.parse('2026-12-24T01:00:00Z'), 'x'])
})
test('the country under a point', () => {
  assert.deepEqual([countryAt(50.4, 30.5), countryAt(35.7, 51.4), countryAt(0, -30)], ['UA', 'IR', undefined])
})
