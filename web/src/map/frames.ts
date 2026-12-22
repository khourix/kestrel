/* Where the map looks when a country opens, for the ones whose own bounding box gives the wrong view. A box drawn round every
   island a country has can centre on another country or on open sea: the United States' opened on Canada, Portugal's on the
   Atlantic. These frame the mainland, or the main islands. The territories have no box in countries.csv at all, so opening one
   left the map where it was. [west, south, east, north] in degrees; everyone else keeps the box in their own file. */
type Box = [number, number, number, number]
export const FRAMES: Record<string, Box> = {
  usa: [-125, 24.5, -66.9, 49.4],
  prt: [-9.6, 36.9, -6.2, 42.2],
  esp: [-9.4, 35.9, 4.4, 43.8],
  nor: [4.5, 57.9, 31.2, 71.2],
  nzl: [166.3, -47.4, 178.6, -34.3],
  rus: [28, 41.2, 180, 77.7],
  fji: [176.8, -19.3, 180, -16],
  kir: [172, -3, 177.2, 3.6], // the Gilbert Islands, with the capital, Tarawa
  /* no box of their own */
  bes: [-69.2, 11.4, -67.4, 13],
  bvt: [1.4, -55.6, 5.4, -53.3],
  cck: [96.2, -12.7, 97.5, -11.6],
  cxr: [105, -11, 106.3, -9.9],
  gib: [-6.1, 35.6, -4.6, 36.7],
  glp: [-62.1, 15.6, -60.8, 16.8],
  guf: [-54.7, 2, -51.5, 5.9],
  mtq: [-61.5, 14.2, -60.6, 15.1],
  myt: [44.6, -13.3, 45.7, -12.3],
  reu: [54.9, -21.7, 56.2, -20.5],
  sjm: [10, 76.3, 28.5, 80.9], // Svalbard
  tkl: [-173.2, -10.2, -170.5, -8],
  tuv: [175.8, -10.9, 180, -5.4],
  umi: [-179, -2, -158, 29.5], // Midway to Jarvis, in the Pacific
}
type Ring = number[][]
/* twice the signed area of a ring, and its centroid */
const centre = (r: Ring): [number, [number, number]] => {
  let a = 0,
    x = 0,
    y = 0
  for (let i = 0; i < r.length - 1; i++) {
    const c = r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1]
    a += c
    x += (r[i][0] + r[i + 1][0]) * c
    y += (r[i][1] + r[i + 1][1]) * c
  }
  return a ? [Math.abs(a), [x / (3 * a), y / (3 * a)]] : [0, r[0] as [number, number]]
}
const holds = (r: Ring, [x, y]: [number, number]) => {
  let on = false
  for (let i = 0, j = r.length - 1; i < r.length; j = i++)
    if (r[i][1] > y !== r[j][1] > y && x < ((r[j][0] - r[i][0]) * (y - r[i][1])) / (r[j][1] - r[i][1]) + r[i][0])
      on = !on
  return on
}
/* where a country's name goes: the middle of its largest piece of land, or `other` (its capital) where that middle falls outside
   it, as it does in a country bent like Norway */
export function labelPoint(g: GeoJSON.Geometry, other?: [number, number] | null): [number, number] | null {
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : []
  let best: [number, [number, number], Ring] | null = null
  for (const p of polys) {
    const [a, c] = centre(p[0])
    if (!best || a > best[0]) best = [a, c, p[0]]
  }
  if (!best) return other ?? null
  return holds(best[2], best[1]) || !other ? best[1] : other
}
