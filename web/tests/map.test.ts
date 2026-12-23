// Unit tests for what the map and the charts draw: country frames, name points, and lines that stop where readings stop.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { FRAMES, labelPoint } from '../src/map/frames.ts'
import { gapsIn, linePath } from '../src/components/line.ts'
import { DEFAULT_LAYERS, layersParam, parseLayers, readLayers } from '../src/map/layers.ts'

test('every frame is a box on the globe, west before east and south before north', () => {
  for (const [id, [w, s, e, n]] of Object.entries(FRAMES)) {
    assert.match(id, /^[a-z]{3}$/)
    assert.ok(w < e && s < n && w >= -180 && e <= 180 && s >= -90 && n <= 90, id)
  }
  /* the views that were wrong: the United States' is not centred on Canada, nor Portugal's on the Atlantic */
  const mid = (id: string) => [(FRAMES[id][0] + FRAMES[id][2]) / 2, (FRAMES[id][1] + FRAMES[id][3]) / 2]
  assert.ok(mid('usa')[1] < 42)
  assert.ok(mid('prt')[0] > -9)
})

test("a country's name sits in its largest piece of land, or at its capital when the middle is not in it", () => {
  const square = (x: number, y: number, r: number) => [
    [x - r, y - r],
    [x + r, y - r],
    [x + r, y + r],
    [x - r, y + r],
    [x - r, y - r],
  ]
  const two: GeoJSON.Geometry = { type: 'MultiPolygon', coordinates: [[square(50, 0, 1)], [square(10, 20, 5)]] }
  assert.deepEqual(labelPoint(two)?.map(Math.round), [10, 20])
  const bent = [
    [0, 0],
    [10, 0],
    [10, 10],
    [9, 10],
    [9, 1],
    [0, 1],
    [0, 0],
  ]
  assert.deepEqual(labelPoint({ type: 'Polygon', coordinates: [bent] }, [9.5, 5]), [9.5, 5])
})

test('a line stops where the readings stop, and not at a weekend', () => {
  const day = 864e5,
    daily = Array.from({ length: 30 }, (_, i) => i * day)
  assert.deepEqual(gapsIn(daily), [])
  assert.deepEqual(gapsIn(daily.filter((_, i) => i % 7 < 5)), [])
  assert.deepEqual(gapsIn(Array.from({ length: 12 }, (_, i) => i * 31 * day)), []) // monthly
  const cut = daily.filter((_, i) => i < 10 || i > 22)
  assert.deepEqual(gapsIn(cut), [{ from: 9, to: 10 }])
  const { d, area } = linePath(
    [
      [0, 1],
      [1, 2],
      [5, 3],
      [6, 4],
    ],
    [{ from: 1, to: 2 }],
    9,
  )
  assert.equal(d, 'M0.0,1.0L1.0,2.0M5.0,3.0L6.0,4.0')
  assert.equal(area, 'M0.0,1.0L1.0,2.0L1.0,9L0.0,9ZM5.0,3.0L6.0,4.0L6.0,9L5.0,9Z')
})

test('the map starts with what is new, and a choice kept from before keeps only what the reader changed', () => {
  assert.equal(layersParam(DEFAULT_LAYERS), 'incidents.bases.war.names')
  assert.deepEqual(readLayers({}), DEFAULT_LAYERS)
  /* kept before 22 December 2026, when eight layers started on: airports switched on and reports off by hand */
  const first = { bases: true, fires: true, aircraft: true, ships: true, incidents: false, dark: true, airports: true }
  assert.equal(layersParam(readLayers(first)), 'bases.war.airports.names')
  /* kept from the set of 22 December, which had the alerts on: heat switched on by hand, and the alerts never touched */
  const second = { bases: true, quiet: false, fires: true, incidents: true, alerts: true, blind: false }
  assert.equal(layersParam(readLayers(second)), 'incidents.bases.war.fires.names')
  /* kept since: exactly as it is, but for a number of days the map does not offer */
  assert.equal(layersParam(readLayers({ ...DEFAULT_LAYERS, fires: true })), 'incidents.bases.war.fires.names')
  assert.equal(readLayers({ ...DEFAULT_LAYERS, age: 5 as never }).age, 30)
  /* the address: the layers that are on, and the days of ship reports where they are not 30 */
  assert.equal(layersParam(parseLayers('fires.quiet')!), 'quiet.fires')
  assert.equal(layersParam({ ...DEFAULT_LAYERS, age: 7 }), 'incidents.bases.war.names.d7')
  assert.equal(parseLayers('incidents.d90')!.age, 90)
  assert.equal(layersParam(parseLayers('none')!), 'none')
  assert.equal(parseLayers('nothing.known'), null)
})
