import { test } from 'node:test'
import assert from 'node:assert/strict'
import { around, extent, fit, type Bounds } from '../src/map/fit'

const EYE = 900 / 2 / Math.tan((36.87 * Math.PI) / 360)
const radius = (zoom: number, lat: number) => (512 * 2 ** zoom) / (2 * Math.PI) / Math.cos((lat * Math.PI) / 180)
const seen = (box: Bounds, w: number, h: number, max = 10) => {
  const { center, zoom } = fit(box, w, h, EYE, max)
  const e = extent(box, center, radius(zoom, center[1]), EYE)
  return { center, zoom, e, w: e[2] - e[0], h: e[3] - e[1] }
}

test('a place fills the space it is given, and stands in its middle', () => {
  for (const [name, box] of Object.entries<Bounds>({
    Pakistan: [60.84, 23.75, 77.05, 37.04],
    Chile: [-78.99, -55.89, -66.44, -17.51],
    Germany: [5.86, 47.28, 15.02, 55.06],
    Qatar: [50.75, 24.47, 51.61, 26.16],
  }))
    for (const [w, h] of [
      [381, 426],
      [900, 300],
    ]) {
      const s = seen(box, w, h)
      assert.ok(s.w <= w + 1 && s.h <= h + 1, `${name} in ${w} by ${h}: ${s.w} by ${s.h}`)
      assert.ok(s.w > w - 2 || s.h > h - 2, `${name} in ${w} by ${h} is too small: ${s.w} by ${s.h}`)
      assert.ok(Math.abs(s.e[1] + s.e[3]) < 2 && Math.abs(s.e[0] + s.e[2]) < 2, `${name} is off the middle: ${s.e}`)
    }
})

test('a place across the date line, a place as wide as the globe, and one too small for the closest zoom', () => {
  const across = seen([170, 50, 200, 70], 400, 400)
  assert.ok(Math.abs(Math.abs(across.center[0]) - 175) < 0.01, String(across.center))
  /* nothing can be seen that is wider than the globe: it is shown whole */
  const wide = seen([-170, -60, 170, 80], 400, 400)
  assert.ok(wide.w <= 401 && wide.h <= 401 && Math.max(wide.w, wide.h) > 398, `${wide.w} by ${wide.h}`)
  assert.equal(seen([7.4, 43.72, 7.44, 43.76], 400, 400, 8).zoom, 8)
})

test('a point is seen from as near as its nearest coast or border allows', () => {
  /* a border along 40 degrees north, from 170 east over the date line to 170 west */
  const line = [
    [170, 40],
    [-170, 40],
  ]
  /* px from the middle to the line's nearest point, on the globe at that zoom */
  const px = (zoom: number, lat: number) => radius(zoom, lat) * Math.sin((Math.abs(lat - 40) * Math.PI) / 180)
  for (const [lon, lat] of [
    [180, 38],
    [-175, 41],
    [175, 35],
  ] as [number, number][])
    assert.ok(Math.abs(px(around([lon, lat], [line], 190), lat) - 190) < 2, `${lon}, ${lat}`)
  /* measured to the line itself, not to its ends */
  assert.ok(around([180, 39], [line], 190) > around([180, 36], [line], 190) + 1.5)
  /* a point on the line may be seen from anywhere */
  assert.equal(around([180, 40], [line], 190), Infinity)
})
