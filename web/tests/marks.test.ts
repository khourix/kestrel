// Unit tests for the marks as pages: the name each has in an address, which has to be the same after the next run.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { airportState, findMark, inOrder, markLine, markName, marksOf, nearMark } from '../src/data/marks.ts'
import type { LiveMap, LonLat, MapAirport, MapAlert, MapFire, ShipReport } from '../src/data/data.ts'

const report = (id: string, ll: LonLat = [56, 26]) =>
  ({ id, day: '2026-12-22', ll, what: 'Attack on a tanker', where: 'The Gulf of Oman', attack: true }) as ShipReport
const fire = (ll: LonLat, score: number, cls = 'anom') =>
  ({ ll, score, class: cls, date: '2026-12-22', time: '2026-12-22T23:58Z', mw: 3.3 }) as unknown as MapFire
const airport = (icao: string, departures: number, usual: number, divertedAway = 0) =>
  ({ icao, name: icao, ll: [0, 0], departures, usual, divertedAway, turnbacks: 0 }) as unknown as MapAirport
const live = (x: object) =>
  ({ aircraft: [], squawks: [], ships: [], fires: [], warnings: [], ...x }) as unknown as LiveMap
const ids = (ms: { id: string }[] | undefined) => ms?.map(m => m.id)

test('a mark is named by what its source calls it, or by where and when', () => {
  const f = {
    ships: [report('ukmto-2026-264')],
    alerts: [{ id: 'usgs-us7000u7x6', title: 'M 4.8 - 2 km WNW of Agrón, Spain', kind: 'earthquake' } as MapAlert],
    live: live({
      aircraft: [{ hex: 'ae04c5', call: 'RCH1861', ll: [9, 49] }],
      ships: [
        { name: 'USS Bulkeley (DDG-84)', ll: [16, 35] },
        { name: 'HDMS Esbern Snare', ll: [10, 57] },
      ],
      fires: [fire([28.653, 44.193], 1)],
      airports: [airport('EETN', 36, 40)],
      warnings: [{ id: '4-2028/26', ll: [-49, 8] }],
      diversions: [{ call: 'IGO226Y', time: 1797381857, kind: 'turnback' }],
      darkShips: [{ ll: [53.2, 24.5], date: '2026-12-19', count: 11 }],
      loitering: [{ name: 'ADNOC S11', start: '2026-12-18T22:40', hours: 1 }],
    }),
  }
  assert.deepEqual(
    (['ship', 'air', 'navy', 'heat', 'alert', 'airport', 'sea', 'flight', 'dark', 'loiter'] as const).flatMap(k =>
      ids(marksOf(k, f)),
    ),
    [
      'ship:ukmto-2026-264',
      'air:ae04c5',
      'navy:ddg-84',
      'navy:hdms-esbern-snare',
      'heat:28.653,44.193,2026-12-22T23:58Z',
      'alert:usgs-us7000u7x6',
      'airport:eetn',
      'sea:4-2028/26',
      'flight:igo226y-1797381857',
      'dark:53.2,24.5,2026-12-19',
      'loiter:adnoc-s11,2026-12-18T22:40',
    ],
  )
  assert.equal(markName(findMark('alert:usgs-us7000u7x6', f)!), 'Magnitude 4.8 earthquake, 2 km WNW of Agrón, Spain')
  assert.equal(markName(findMark('flight:igo226y-1797381857', f)!), 'IGO226Y turned back')
  assert.equal(markName(findMark('dark:53.2,24.5,2026-12-19', f)!), '11 ships with no transponder')
  assert.equal(markLine(findMark('loiter:adnoc-s11,2026-12-18T22:40', f)!), '1 hour, from 18 Dec')
})

test('two marks that would share a name are told apart', () => {
  const f = { ships: [report('ukmto-2026-1'), report('ukmto-2026-1'), report('ukmto-2026-2')] }
  assert.deepEqual(ids(marksOf('ship', f)), ['ship:ukmto-2026-1', 'ship:ukmto-2026-1-2', 'ship:ukmto-2026-2'])
})

test('a file that has not come yet is not a mark that has gone', () => {
  assert.equal(findMark('ship:ukmto-2026-1', {}), undefined)
  assert.equal(findMark('ship:ukmto-2026-1', { ships: [] }), null)
  /* older data has no airports: then there are none, and the file is there */
  assert.equal(findMark('airport:eetn', { live: live({}) }), null)
})

test('the others near it are the closest first, within reach, without itself', () => {
  const f = { ships: [report('a', [56, 26]), report('b', [56, 28]), report('c', [56, 27]), report('d', [70, 10])] }
  const all = marksOf('ship', f)!
  assert.deepEqual(
    nearMark(all[0], all, 150).map(([m, miles]) => [m.id, Math.round(miles)]),
    [
      ['ship:c', 60],
      ['ship:b', 120],
    ],
  )
})

test('heat and airports go through the ones that stand out first', () => {
  const f = {
    live: live({
      fires: [fire([1, 1], 0.2), fire([2, 2], 0.9), fire([3, 3], 5, 'volc')],
      airports: [airport('AAAA', 40, 40), airport('BBBB', 10, 40), airport('CCCC', 40, 40, 2), airport('DDDD', 2, 8)],
    }),
  }
  assert.deepEqual(
    inOrder('heat', marksOf('heat', f)!).map(m => m.x.ll[0]),
    [2, 1, 3],
  )
  /* a small airport's few flights say nothing */
  assert.deepEqual(
    marksOf('airport', f)!.map(m => airportState(m.x)),
    [0, 2, 1, 0],
  )
  assert.deepEqual(
    inOrder('airport', marksOf('airport', f)!).map(m => m.x.icao),
    ['BBBB', 'CCCC', 'AAAA', 'DDDD'],
  )
})
