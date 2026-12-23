import test from 'node:test'
import assert from 'node:assert/strict'
import { byDay, eventRows, eventsOn, eventWords, last30, perDay, some, week } from '../src/data/events.ts'
import type { Brief, FeedItem } from '../src/data/data.ts'

const item = (kind: string, title: string, more: Partial<FeedItem> = {}): FeedItem => ({
  date: '2026-12-22',
  kind: kind as FeedItem['kind'],
  theatre: 'iran',
  title,
  detail: '',
  to: { view: 'theatre', id: 'iran' },
  tier: 'key',
  ...more,
})
const NAMES: Record<string, string> = {
  iran: 'Iran',
  gulf: 'GCC',
  ukraine: 'Ukraine',
  yemen: 'Yemen',
  israel: 'Israel',
}
const name = (t: string) => NAMES[t] ?? ''
const lane = (id: string) => ({ view: 'lane', id }) as FeedItem['to']
const says = (feed: FeedItem[], here = false) =>
  eventRows(feed).map(r => {
    const x = eventWords(r, name, here)
    return `${x.title}: ${x.sub}`
  })

test('everything one event set off is one row, led by the item the group is named after', () => {
  const rows = eventRows([
    item('tell', 'Bases emptying', {
      id: 'a',
      group: 'b',
      detail: 'Tripwire. An event followed 1 of 34 past firings at its places',
    }),
    item('base', 'Lipetsk-2 air base: Far fewer bright objects than usual', {
      id: 'b',
      group: 'b',
      theatre: 'ukraine',
    }),
  ])
  assert.equal(rows.length, 1)
  assert.equal(rows[0].lead.kind, 'base')
  assert.deepEqual(eventWords(rows[0], name), {
    title: 'Lipetsk-2 air base',
    sub: 'Far fewer bright objects than usual. It set off a tripwire',
  })
})

test('ships attacked in one sea on one day are one row, and another sea or another day is another', () => {
  const at = { to: lane('hormuz'), where: 'Strait of Hormuz' }
  assert.deepEqual(
    says([
      item('attack', '2 ships attacked', at),
      item('attack', 'Ship attacked', at),
      item('attack', 'Ship attacked', { to: lane('oman'), where: 'Gulf of Oman' }),
      item('attack', 'Ship attacked', { ...at, date: '2026-12-21' }),
    ]),
    [
      '3 ships attacked: Strait of Hormuz. Reported to the UK Navy',
      'Ship attacked: Gulf of Oman. Reported to the UK Navy',
      'Ship attacked: Strait of Hormuz. Reported to the UK Navy',
    ],
  )
})

test('a tripwire that went off in several theatres on one day is one row that names them', () => {
  const dark = (theatre: string) =>
    item('tell', 'Ships go dark', { theatre, detail: 'Tripwire. Fired before 16 of 57 past events' })
  const feed = ['ukraine', 'iran', 'yemen', 'israel', 'gulf'].map(dark)
  assert.deepEqual(says(feed), ['Ships go dark: Ukraine, Iran, Yemen and 2 more. Fired before 16 of 57 past events'])
  assert.deepEqual(says([dark('iran')], true), ['Ships go dark: Fired before 16 of 57 past events'])
})

test("a day's heat is one row, with the theatre that had most of it first", () => {
  assert.deepEqual(
    says([
      item('fire', '3 unusual fires', { theatre: 'gulf', tier: 'all' }),
      item('fire', '19 unusual fires, one near Abadan', { tier: 'all' }),
    ]),
    ['Unusual heat in 22 places: Iran and GCC. NASA VIIRS'],
  )
})

test('an earthquake is said in words', () => {
  assert.deepEqual(
    says([item('alert', 'M 4.7 - 62 km NW of Abra Pampa, Argentina', { theatre: '', detail: 'USGS' })]),
    ['Magnitude 4.7 earthquake: 62 km NW of Abra Pampa, Argentina. USGS'],
  )
})

test('a row is key when any of its items is', () => {
  const at = { to: lane('hormuz') }
  const [row] = eventRows([
    item('attack', 'Ship attacked', { ...at, tier: 'all' }),
    item('attack', 'Ship attacked', at),
  ])
  assert.equal(row.key, true)
})

test('days run from the newest, and today is there even with nothing in it', () => {
  const days = byDay(eventRows([item('level', 'x', { date: '2026-12-20' }), item('level', 'y')]), '2026-12-23')
  assert.deepEqual(
    days.map(([d, rows]) => [d, rows.length]),
    [
      ['2026-12-23', 0],
      ['2026-12-22', 1],
      ['2026-12-20', 1],
    ],
  )
})

test('a list of names is cut only when it saves more than one', () => {
  assert.equal(some([]), '')
  assert.equal(some(['a', 'a']), 'a')
  assert.equal(some(['a', 'b']), 'a and b')
  assert.equal(some(['a', 'b', 'c', 'd']), 'a, b, c and d')
  assert.equal(some(['a', 'b', 'c', 'd', 'e']), 'a, b, c and 2 more')
})

test('the tiles count ships and places with heat, not lines of the feed', () => {
  const feed = [
    item('attack', '4 ships attacked'),
    item('attack', 'Ship attacked', { date: '2026-12-23' }),
    item('tell', 'Ships go dark'),
    item('tell', 'Bases emptying'),
  ]
  const days = ['2026-12-21', '2026-12-22', '2026-12-23']
  assert.deepEqual(perDay(feed, 'attack', days), [0, 4, 1])
  assert.deepEqual(perDay(feed, 'tell', days), [0, 2, 0])
  assert.equal(week([9, 1, 1, 1, 1, 1, 1, 1]), 7)
  assert.equal(week([9, 1, 1, 1, 1, 1, 1, 1], 6), 15)
})

test('a strike wave is no tripwire of its own in the count', () => {
  const feed = [item('tell', 'Strike wave'), item('tell', 'Strike-wave alerts')]
  assert.deepEqual(perDay(feed, 'tell', ['2026-12-22']), [1])
})

test('a past day colours a theatre by its events, not by the lines that tell of them', () => {
  const feed = [
    item('base', 'Yazd missile base: Far fewer bright objects than usual', { group: 'g' }),
    item('tell', 'Bases emptying', { group: 'g' }),
    item('attack', '2 ships attacked'),
    item('attack', 'Ship attacked', { theatre: 'yemen', to: { view: 'theatre', id: 'yemen' } }),
    item('attack', 'Ship attacked', { theatre: '', to: { view: 'lane', id: 'hormuz' } }),
    item('method', 'The way it is counted changed'),
    item('alert', 'Flood', { date: '2026-12-21' }),
  ]
  assert.deepEqual([...eventsOn(feed, '2026-12-22')].sort(), [
    ['iran', 2],
    ['yemen', 1],
  ])
  assert.deepEqual([...eventsOn(feed, '2026-12-20')], [])
})

test('the thirty days end on the day of the run', () => {
  const days = last30({ generated: '2026-12-23 00:05 UTC' } as Brief)
  assert.equal(days.length, 30)
  assert.equal(days[0], '2026-11-24')
  assert.equal(days[29], '2026-12-23')
})
