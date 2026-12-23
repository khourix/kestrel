/* Where the camera stands so that a place fills its share of the space that the panels leave free. MapLibre's own fitBounds forgets the
   panels on a globe: it fills the whole window, and a country came up twice too large (its absolutePadding, version 5). The flat map's
   is right, so this is for the globe alone. No map and no DOM here (tests/fit.test.ts). */
const RAD = Math.PI / 180
const WORLD = 512 / (2 * Math.PI) /* px of globe radius at zoom 0, on the equator */

/* west, south, east, north, in degrees; east is over 180 where the box crosses the date line */
export type Bounds = readonly [number, number, number, number]
type LonLat = [number, number]

/* the box's outline as it is seen from over the middle, in px from the centre of the view: left, top, right, bottom.
   r: the globe's radius in px. eye: how far the eye is from the ground, in px. */
export function extent([w, s, e, n]: Bounds, [lon, lat]: LonLat, r: number, eye: number): Bounds {
  const edge = r / (r + eye),
    limb = (eye * r) / Math.sqrt((eye + r) ** 2 - r * r)
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity]
  for (let i = 0; i <= 8; i++)
    for (const [a, b] of [
      [w + ((e - w) * i) / 8, s],
      [w + ((e - w) * i) / 8, n],
      [w, s + ((n - s) * i) / 8],
      [e, s + ((n - s) * i) / 8],
    ]) {
      const l = (a - lon) * RAD,
        [cp, sp, c0, s0] = [Math.cos(b * RAD), Math.sin(b * RAD), Math.cos(lat * RAD), Math.sin(lat * RAD)]
      const x = cp * Math.sin(l),
        y = c0 * sp - s0 * cp * Math.cos(l),
        z = s0 * sp + c0 * cp * Math.cos(l)
      /* what lies behind the globe counts as standing at its edge */
      const k = z > edge ? (eye * r) / (eye + r - r * z) : limb / (Math.hypot(x, y) || 1)
      x0 = Math.min(x0, x * k)
      x1 = Math.max(x1, x * k)
      y0 = Math.min(y0, -y * k)
      y1 = Math.max(y1, -y * k)
    }
  return [x0, y0, x1, y1]
}

/* how near the globe may come to a point and still show where it is: the closest zoom at which the nearest coast or border is no more
   than px from it. Deep inside a large country there is nothing to see closer in. */
export function around([lon, lat]: LonLat, lines: readonly (readonly number[])[][], px: number): number {
  const east = Math.cos(lat * RAD)
  /* degrees from the point, a degree of longitude being shorter away from the equator, and the short way round the globe */
  const from = (c: readonly number[]) => [((((c[0] - lon + 180) % 360) + 360) % 360) * east - 180 * east, c[1] - lat]
  let near = Infinity
  for (const line of lines) {
    let [x0, y0] = from(line[0])
    for (let i = 1; i < line.length; i++) {
      const [x, y] = from(line[i]),
        [dx, dy] = [x - x0, y - y0]
      const on = Math.max(0, Math.min(1, -(x0 * dx + y0 * dy) / (dx * dx + dy * dy || 1)))
      near = Math.min(near, Math.hypot(x0 + on * dx, y0 + on * dy))
      ;[x0, y0] = [x, y]
    }
  }
  return Math.log2((px * east) / (near * RAD * WORLD))
}

/* the middle of the view and the zoom at which the box fills w by h px, whichever side is reached first */
export function fit(box: Bounds, w: number, h: number, eye: number, maxZoom: number): { center: LonLat; zoom: number } {
  const lon = (box[0] + box[2]) / 2
  let lat = (box[1] + box[3]) / 2,
    low = -2,
    high = maxZoom
  const radius = (zoom: number) => (WORLD * 2 ** zoom) / Math.cos(lat * RAD)
  /* a box is seen taller on the side nearer to the equator, so its middle is not the middle of its latitudes */
  const level = (zoom: number) => {
    for (let i = 0; i < 12; i++) {
      const r = radius(zoom),
        [, y0, , y1] = extent(box, [lon, lat], r, eye)
      lat = Math.max(-80, Math.min(80, lat - (y0 + y1) / 2 / r / RAD))
    }
  }
  for (let i = 0; i < 18; i++) {
    const zoom = (low + high) / 2
    level(zoom)
    const [x0, y0, x1, y1] = extent(box, [lon, lat], radius(zoom), eye)
    if (x1 - x0 <= w && y1 - y0 <= h) low = zoom
    else high = zoom
  }
  level(low)
  return { center: [((((lon + 180) % 360) + 360) % 360) - 180, lat], zoom: high === maxZoom ? maxZoom : low }
}
