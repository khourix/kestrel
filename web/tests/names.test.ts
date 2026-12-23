// Unit tests for the names on the map: none covers a name, a mark or a panel, the ones that matter are never lost, and it is quick.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  facing,
  place,
  siteName,
  towards,
  words,
  type Box,
  type Name,
  type Placed,
  type Room,
} from '../src/map/names.ts'

const H = 22
const AREA: Box = [430, 74, 1000, 700]
const GLOBE = { x: 715, y: 390, r: 330 }
const room = (more: Partial<Room> = {}): Room => ({ area: AREA, taken: [], marks: [], globe: GLOBE, ...more })
const boxOf = (n: Name, p: Placed): Box => {
  const w = p.rim == null ? n.w : (n.rim ?? n.w)
  return [p.x, p.y, p.x + w, p.y + n.h]
}
const cross = (a: Box, b: Box) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1]
/* the same numbers every run */
const dice = (seed: number) => () => {
  seed = (seed * 1664525 + 1013904223) % 4294967296
  return seed / 4294967296
}
const crowd = (next: () => number, n = 25) => {
  const at = new Map<string, { x: number; y: number; up: number }>()
  const names: Name[] = Array.from({ length: n }, (_, i) => {
    const id = 't' + i,
      a = next() * 2 * Math.PI,
      r = Math.sqrt(next()) * 1.15
    at.set(id, { x: GLOBE.x + Math.cos(a) * r * GLOBE.r, y: GLOBE.y + Math.sin(a) * r * GLOBE.r, up: 1 - r })
    return { id, w: 60 + next() * 120, rim: 60 + next() * 40, h: H, pill: i < 10, hot: i < 6 }
  })
  const marks = Array.from({ length: 100 }, (): Box => {
    const x = AREA[0] + next() * 570,
      y = AREA[1] + next() * 620,
      s = 5 + next() * 8
    return [x - s, y - s, x + s, y + s]
  })
  return { at, names, marks }
}

test('no name covers a name, a mark, a panel or the key, and none leaves the free part of the map', () => {
  for (let seed = 1; seed < 80; seed++) {
    const { at, names, marks } = crowd(dice(seed))
    const key: Box = [560, 80, 860, 108],
      out = place(names, id => at.get(id)!, room({ marks, taken: [key] }), new Map())
    const boxes = names.filter(n => out.has(n.id)).map(n => [n, boxOf(n, out.get(n.id)!)] as const)
    boxes.forEach(([n, b], i) => {
      assert.ok(b[0] >= AREA[0] && b[1] >= AREA[1] && b[2] <= AREA[2] && b[3] <= AREA[3], `${seed}: ${n.id} leaves`)
      assert.ok(!cross(b, key), `${seed}: ${n.id} covers the key`)
      if (!n.hot) assert.ok(!marks.some(m => cross(b, m)), `${seed}: ${n.id} covers a mark`)
      for (const [o, c] of boxes.slice(i + 1)) assert.ok(!cross(b, c), `${seed}: ${n.id} covers ${o.id}`)
    })
  }
})

test('the open place goes first, whatever its order', () => {
  const names: Name[] = [
    { id: 'a', w: 90, h: H, hot: true, pill: true },
    { id: 'b', w: 90, h: H },
  ]
  const same = () => ({ x: 700, y: 400, up: 1 })
  const out = place(names, same, room(), new Map(), 'b')
  assert.deepEqual([out.get('b')!.x, out.get('b')!.y], [655, 389])
  assert.notDeepEqual([out.get('a')!.x, out.get('a')!.y], [655, 389])
})

test('a name that had to move has a line to its place, and keeps its spot while that is free', () => {
  const n: Name = { id: 'a', w: 90, h: H, pill: true, hot: true }
  const last = new Map<string, number>(),
    at = () => ({ x: 700, y: 400, up: 1 })
  /* marks on its place and all round it: it goes further out */
  const marks: Box[] = [[600, 340, 800, 440]]
  const far = place([n], at, room({ marks }), last).get('a')!
  assert.ok(far.line, 'no line to its place')
  assert.deepEqual(far.line!.slice(0, 2), [700, 400])
  /* the marks go: it stays where it was, so nothing jumps while the globe turns */
  assert.deepEqual(place([n], at, room(), last).get('a')!.x, far.x)
  last.clear()
  assert.equal(place([n], at, room(), last).get('a')!.line, undefined)
})

test('with marks everywhere only the names that matter are drawn, over them', () => {
  const marks: Box[] = [AREA],
    at = (id: string) => ({ x: id === 'a' ? 600 : 850, y: 400, up: 1 })
  const out = place(
    [
      { id: 'a', w: 90, h: H, hot: true, pill: true },
      { id: 'b', w: 90, h: H, pill: true },
    ],
    at,
    room({ marks }),
    new Map(),
  )
  assert.deepEqual([...out.keys()], ['a'])
})

test('behind the globe, the names that matter stand at the rim on the side where they lie, and the others are not drawn', () => {
  const middle: [number, number] = [50, 21],
    caracas: [number, number] = [-66.9, 10.5]
  assert.ok(facing(caracas, middle, 3) < 0)
  assert.ok(facing(middle, middle, 3) === 1)
  const [x, y] = towards(caracas, middle)
  assert.ok(x < 0) // west
  const at = () => ({ x: GLOBE.x + x * GLOBE.r, y: GLOBE.y + y * GLOBE.r, up: facing(caracas, middle, 3) })
  const hot: Name = { id: 'a', w: 120, rim: 80, h: H, hot: true, pill: true }
  const p = place([hot], at, room(), new Map()).get('a')!
  assert.ok(p.rim != null && p.x + 40 < GLOBE.x)
  assert.equal(place([{ ...hot, hot: false }], at, room(), new Map()).size, 0)
  /* the flat map has no rim */
  assert.equal(place([hot], at, room({ globe: null }), new Map()).size, 0)
})

test('seas and cities give way to everything else and to each other', () => {
  const list = [
    { id: 'Black Sea', x: 500, y: 100, w: 60, h: 14 },
    { id: 'on a name', x: 700, y: 300, w: 60, h: 14 },
    { id: 'on the first', x: 540, y: 105, w: 60, h: 14 },
    { id: 'under a panel', x: 420, y: 200, w: 60, h: 14 },
  ]
  assert.deepEqual([...words(list, AREA, [[690, 290, 780, 312]]).keys()], ['Black Sea'])
  /* a city's name goes to the other side of its dot when something lies on the first, and only the dot may lie under a mark */
  const city = [{ id: 'Kyiv', x: 700, y: 300, w: 38, h: 16, dot: 8, flip: 666 }]
  assert.deepEqual(words(city, AREA, []).get('Kyiv'), { x: 700, flip: false })
  assert.deepEqual(words(city, AREA, [], [[690, 300, 704, 312]]).get('Kyiv'), { x: 700, flip: false })
  assert.deepEqual(words(city, AREA, [], [[715, 300, 725, 310]]).get('Kyiv'), { x: 666, flip: true })
  assert.equal(words(city, AREA, [[690, 300, 704, 312]]).size, 0)
})

test('placing 25 names among 100 marks takes under 2 ms', () => {
  const { at, names, marks } = crowd(dice(7)),
    last = new Map<string, number>(),
    r = room({ marks })
  for (let i = 0; i < 200; i++) place(names, id => at.get(id)!, r, last) // warmed up, as while the globe turns
  const times = Array.from({ length: 101 }, () => {
    const t = performance.now()
    place(names, id => at.get(id)!, r, new Map())
    return performance.now() - t
  }).sort((a, b) => a - b)
  assert.ok(times[50] < 2, `${times[50].toFixed(2)} ms`)
})

test('a site is named by its place, never by half of what it is', () => {
  for (const [name, says] of [
    ['Lipetsk-2 air base', 'Lipetsk-2'],
    ['Cam Ranh naval and air base, Vietnam', 'Cam Ranh'],
    ['Bandar Abbas: 9th air base and naval base', 'Bandar Abbas'],
    ['Port Sudan airport and naval base', 'Port Sudan'],
    ['Dezful (Vahdati) 4th Tactical Air Base', 'Dezful'],
    ['Kermanshah (Bakhtaran) underground missile base', 'Kermanshah'],
    ['Adampur Air Force Station, India', 'Adampur'],
    ['Belaya air base (Tu-22M3)', 'Belaya'],
    ['PAF Base Nur Khan, Rawalpindi', 'PAF Base Nur Khan'],
    ['Hodeidah port, Yemen', 'Hodeidah port'],
    ['Diego Garcia', 'Diego Garcia'],
  ])
    assert.equal(siteName(name), says)
})
