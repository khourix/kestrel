/* Where the names go on the map: a rule with no drawing and no map in it, so that it can be tested alone (tests/names.test.ts).
   The names that matter most are placed first. Each tries the spot it had, then the spots around its place, fifteen for
   a pill and five for a plain name, and takes the first one where it covers no other name, no mark, no panel and not the map's key. A name that finds none is left out, but for the
   theatres that are Flaring up or in Warning, which may cover a mark, and which stand at the rim when their place is behind the globe. */

/* left, top, right, bottom, in px */
export type Box = readonly [number, number, number, number]
export type Name = {
  id: string
  w: number
  h: number
  /* its width at the rim, where it is a pointer and the name alone */
  rim?: number
  /* it has a figure beside it, so it is a pill */
  pill?: boolean
  /* Flaring up or Warning: it may cover a mark, and it stands at the rim when its place is behind the globe */
  hot?: boolean
}
/* where a name's place is on the screen. up: 1 in the middle of the globe's face, 0 where it turns out of sight, below 0 behind it */
export type Seen = { x: number; y: number; up: number }
export type Placed = {
  x: number
  y: number
  /* at the rim: which way its place lies, in radians, 0 to the right and clockwise */
  rim?: number
  /* from its place to its edge, where it had to move away */
  line?: [number, number, number, number]
}
export type Room = {
  area: Box
  /* the panels, the map's tools and its key */
  taken: Box[]
  marks: Box[]
  /* the globe on the screen; null on the flat map */
  globe: { x: number; y: number; r: number } | null
}

const FACING = 0.16 /* nearer to the edge of the face than this, a name would lie flat on it */
const SMALL = 250 /* px of globe radius under which only the names that matter most are drawn */
const AIR_X = 4,
  AIR_Y = 2 /* px kept free between two names */
const hits = (l: number, t: number, r: number, b: number, o: Box) => l < o[2] && r > o[0] && t < o[3] && b > o[1]
const within = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))

/* a plain name has no line to its place, so it stays right beside it: only the first five spots */
const NEAR = 5
/* the spots, as the middle of the name from its place: on it, above, below, beside, at the corners, then further out */
const SPOTS: ((w: number, h: number) => [number, number])[] = [
  () => [0, 0],
  (_, h) => [0, -h - 3],
  (_, h) => [0, h + 3],
  w => [w / 2 + 12, 0],
  w => [-w / 2 - 12, 0],
  (w, h) => [-0.7 * w, -h],
  (w, h) => [0.7 * w, -h],
  (w, h) => [-0.7 * w, h],
  (w, h) => [0.7 * w, h],
  (w, h) => [-0.55 * w, 2.3 * h],
  (w, h) => [-0.55 * w, 3.6 * h],
  (w, h) => [0.6 * w, 2.3 * h],
  (w, h) => [0.6 * w, -2.3 * h],
  (_, h) => [0, -2 * h - 6],
  (_, h) => [0, 2 * h + 6],
]
/* steps along the rim, in radians, from where the place lies */
const SLIDE = [0, 1, -1, 2, -2, 3, -3, 4, -4].map(s => s * 0.16)

/* names: the most important first. open: the place that is open, which goes before all. last: the spot each name had, which this
   keeps up to date, so a name does not jump about while the globe turns. */
export function place(
  names: Name[],
  seen: (id: string) => Seen | null,
  room: Room,
  last: Map<string, number>,
  open?: string | null,
): Map<string, Placed> {
  const out = new Map<string, Placed>(),
    taken: Box[] = [...room.taken]
  const { area, marks, globe } = room
  const free = (l: number, t: number, w: number, h: number) =>
    !taken.some(o => hits(l - AIR_X, t - AIR_Y, l + w + AIR_X, t + h + AIR_Y, o))
  const clear = (l: number, t: number, w: number, h: number) => !marks.some(o => hits(l, t, l + w, t + h, o))
  const first = open == null ? names : [...names].sort((a, b) => +(b.id === open) - +(a.id === open))
  for (const n of first) {
    const at = seen(n.id),
      mine = n.id === open
    if (!at) continue
    if (globe && globe.r < SMALL && !n.hot && !mine) continue
    const { w, h } = n
    const inside = at.x > area[0] - 10 && at.x < area[2] + 10 && at.y > area[1] - 20 && at.y < area[3] + 20
    if (at.up > FACING) {
      if (!inside) continue
      const had = last.get(n.id) ?? 0
      let spot = -1
      /* a mark is covered only by a name that must be read, and only when no other spot is left */
      for (const strict of n.hot || mine ? [true, false] : [true]) {
        for (let k = -1; k < (n.pill ? SPOTS.length : NEAR) && spot < 0; k++) {
          const i = k < 0 ? had : k
          if (k === had) continue
          const [dx, dy] = SPOTS[i](w, h),
            l = at.x + dx - w / 2,
            t = at.y + dy - h / 2
          if (l < area[0] || t < area[1] || l + w > area[2] || t + h > area[3]) continue
          if ((strict && !clear(l, t, w, h)) || !free(l, t, w, h)) continue
          spot = i
          const x = within(at.x, l + 8, l + w - 8),
            y = within(at.y, t, t + h),
            far = Math.hypot(x - at.x, y - at.y)
          out.set(n.id, { x: l, y: t, line: i && n.pill && far > 7 ? [at.x, at.y, x, y] : undefined })
          taken.push([l, t, l + w, t + h])
        }
        if (spot >= 0) break
      }
      if (spot >= 0) last.set(n.id, spot)
    } else if (n.hot && globe && globe.r < area[3] - area[1]) {
      const way = Math.atan2(at.y - globe.y, at.x - globe.x),
        w = n.rim ?? n.w
      const r = Math.min(globe.r + 6, (area[3] - area[1]) / 2, (area[2] - area[0]) / 2 - 4)
      for (const s of SLIDE) {
        const l = within(globe.x + Math.cos(way + s) * (r + w * 0.3) - w / 2, area[0], area[2] - w),
          t = within(globe.y + Math.sin(way + s) * r - h / 2, area[1], area[3] - h)
        if (!clear(l, t, w, h) || !free(l, t, w, h)) continue
        out.set(n.id, { x: l, y: t, rim: way })
        taken.push([l, t, l + w, t + h])
        break
      }
    }
  }
  return out
}

/* the quiet words after the names, a sea, a city or a site: each has one spot, and a city, whose dot stands before its name, has a
   second one with the dot after it. A word is left out where it would cover anything else; only a dot may lie under a mark. x and y:
   its left and top; dot: how much of its width is the dot; flip: its left in the second spot. */
export type Word = { id: string; x: number; y: number; w: number; h: number; dot?: number; flip?: number }
export function words(
  list: Word[],
  area: Box,
  taken: Box[],
  marks: Box[] = [],
): Map<string, { x: number; flip: boolean }> {
  const out = new Map<string, { x: number; flip: boolean }>(),
    all = [...taken]
  const free = (l: number, t: number, r: number, b: number, others: Box[]) =>
    !others.some(o => hits(l - 3, t - 1, r + 3, b + 1, o))
  for (const { id, x: first, y, w, h, dot = 0, flip } of list)
    for (const x of flip == null ? [first] : [first, flip]) {
      if (x < area[0] || y < area[1] || x + w > area[2] || y + h > area[3]) continue
      const second = x !== first
      if (!free(x, y, x + w, y + h, all) || !free(x + (second ? 0 : dot), y, x + w - (second ? dot : 0), y + h, marks))
        continue
      out.set(id, { x, flip: second })
      all.push([x, y, x + w, y + h])
      break
    }
  return out
}

/* how much of the globe's face looks at the reader where a place is: 1 in the middle, 0 at the edge of what is seen. eye: how far the
   eye is from the globe, in radii */
const RAD = Math.PI / 180
export function facing(at: readonly [number, number], middle: readonly [number, number], eye: number): number {
  const [l, p, l0, p0] = [at[0] * RAD, at[1] * RAD, middle[0] * RAD, middle[1] * RAD]
  const z = Math.sin(p) * Math.sin(p0) + Math.cos(p) * Math.cos(p0) * Math.cos(l - l0)
  const edge = 1 / (1 + eye)
  return (z - edge) / (1 - edge)
}
/* which way a place lies from the middle of the view, as a point on the screen far enough out to give the direction */
export function towards(at: readonly [number, number], middle: readonly [number, number]): [number, number] {
  const [l, p, p0] = [(at[0] - middle[0]) * RAD, at[1] * RAD, middle[1] * RAD]
  return [Math.cos(p) * Math.sin(l), -(Math.cos(p0) * Math.sin(p) - Math.sin(p0) * Math.cos(p) * Math.cos(l))]
}

/* a site by its place alone, whole: "Cam Ranh naval and air base, Vietnam" is "Cam Ranh", and "Bandar Abbas: 9th air base and naval
   base" is "Bandar Abbas" */
export const siteName = (name: string) =>
  name
    .split(/[:,]/)[0]
    .replace(/ \([^)]*\)/g, '')
    .replace(
      /(?: \d+\w\w tactical| underground)?(?: (?:air|force|naval|missile|submarine|airport|port|operating|silo|and))+ (?:base|station|garrison)$/i,
      '',
    )
