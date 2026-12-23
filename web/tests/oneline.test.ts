import test from 'node:test'
import assert from 'node:assert/strict'
import { countsLine, oneLine } from '../src/app/oneline.ts'
import type { Brief, BriefTheatre, LiveMap, PlacesFile } from '../src/data/data.ts'

const t = (id: string, name: string, level: string, warning: object, more = {}) =>
  ({
    id,
    name,
    level,
    levelFrom: 'warning',
    warning: { by: 'markets', markets: [], what: null, ...warning },
    ...more,
  }) as unknown as BriefTheatre
const brief = {
  generated: '2026-12-23 09:09 UTC',
  warningSince: '2026-12-22',
  theatres: [
    t(
      'iran',
      'Iran',
      'Elevated',
      { state: 'warning', p: 0.19, last4: 82, usual4: 103 },
      { levels: [['2026-12-14', 'Critical']] },
    ),
    t('yemen', 'Yemen', 'Critical', { state: 'flaring', p: 0, last4: 1899, usual4: 221 }),
    t('korea', 'Korean Peninsula', 'Normal', { state: 'steady', p: 0.01, last4: 0, usual4: 0 }),
  ],
  newer: [t('horn', 'Horn of Africa', 'Elevated', { state: 'warning', p: 0.4, last4: 12, usual4: 0 })],
  feed: [
    { date: '2026-12-23', kind: 'attack', title: '2 ships attacked' },
    { date: '2026-12-23', kind: 'tell', title: 'Ships go dark' },
    { date: '2026-12-17', kind: 'attack', title: 'Ship attacked' },
    { date: '2026-12-14', kind: 'attack', title: 'Ship attacked' },
  ],
} as unknown as Brief
const places = {
  places: [
    { k: 'c', id: 'irq', n: 'Iraq', now: 'strikes', ch: 0.16 },
    { k: 'c', id: 'cod', n: 'Democratic Republic of the Congo', s: 'DR Congo', ch: 0.21 },
    { k: 'c', id: 'and', n: 'Andorra' },
    { k: 's', id: 'x', n: 'Zuoying naval base, Taiwan' },
    { k: 'l', id: 'hormuz', n: 'Strait of Hormuz' },
  ],
} as unknown as PlacesFile
const live = { bases: [{ id: 'udeid', name: 'Al Udeid Air Base, Qatar', state: 'out' }] } as unknown as LiveMap
const say = (r: Parameters<typeof oneLine>[0], day: string | null = null) => {
  const x = oneLine(r, { brief, places, live, day })
  return `${x.name}: ${x.line}`
}

test('the bar of closed details says what is open, and one line about it', () => {
  assert.equal(say({ v: 'theatre', id: 'iran' }), 'Iran: Warning 19%, 0.8× usual')
  assert.equal(say({ v: 'theatre', id: 'yemen' }), 'Yemen: Flaring up, 8.6× usual')
  /* none is usual there, so there is no times */
  assert.equal(say({ v: 'theatre', id: 'horn' }), 'Horn of Africa: Warning 40%')
  assert.equal(say({ v: 'theatre', id: 'korea' }), 'Korean Peninsula: Steady')
  assert.equal(say({ v: 'country', id: 'irq' }), 'Iraq: Strikes, standing danger 16%')
  assert.equal(say({ v: 'country', id: 'cod' }), 'DR Congo: Standing danger 21%')
  assert.equal(say({ v: 'country', id: 'and' }), 'Andorra: Standing danger not rated')
  assert.equal(say({ v: 'site', id: 'udeid' }), 'Al Udeid Air Base: Far fewer bright objects than usual')
  assert.equal(say({ v: 'site', id: 'x' }), 'Zuoying naval base: No satellite passes read yet')
  assert.equal(say({ v: 'brief' }), 'Today: 3 ships attacked in 7 days')
})

test('on a past day it says that day, and never today under its name', () => {
  assert.equal(say({ v: 'theatre', id: 'iran' }, '2026-12-14'), 'Iran: Critical on 14 Dec')
  assert.equal(say({ v: 'theatre', id: 'yemen' }, '2026-12-14'), 'Yemen: Not kept for 14 Dec')
  assert.equal(say({ v: 'brief' }, '2026-12-14'), '14 Dec: 1 ship attacked in 7 days')
})

test("the closed list's bar counts what stands out", () => {
  assert.equal(countsLine([...brief.theatres, brief.newer![0] as BriefTheatre]), '1 flaring up, 2 warnings')
  assert.equal(countsLine([brief.theatres[2]]), 'All steady')
})
