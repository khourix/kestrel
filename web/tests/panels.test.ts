import test from 'node:test'
import assert from 'node:assert/strict'
import { NEW, isOpen, kept, layout, moved, onlyMap, read, toggle, type State, type View } from '../src/app/panels.ts'

const fresh: State = { saved: NEW, one: 'auto', before: null }
const at = (w: number, h = 900, home = true): View => ({ w, h, home })
const open = (s: State, v: View) => (['list', 'detail', 'time'] as const).filter(p => isOpen(s, p, v)).join(' ')

test('each panel closes and opens alone', () => {
  const v = at(1440)
  assert.equal(open(fresh, v), 'list detail time')
  for (const p of ['list', 'detail', 'time'] as const) {
    const shut = toggle(fresh, p, v)
    assert.equal(isOpen(shut, p, v), false)
    assert.equal(open(shut, v).split(' ').length, 2)
    assert.equal(open(toggle(shut, p, v), v), 'list detail time')
  }
})

test('the choice is kept as it was, and anything else in its place counts as not chosen', () => {
  const s = toggle(toggle(fresh, 'detail', at(1440)), 'time', at(1440))
  assert.deepEqual(read(JSON.stringify(s.saved)), { list: true, detail: false, time: false })
  for (const x of [null, '', '{', '7', 'null', '[]', '{"list":"no","time":3}']) assert.deepEqual(read(x), NEW)
})

test('nothing opens by itself: a place opened with the details closed leaves them closed', () => {
  const wide = toggle(fresh, 'detail', at(1440))
  assert.equal(open(moved(wide), at(1440, 900, false)), 'list time')
  const slim = toggle(fresh, 'list', at(1024))
  assert.equal(open(slim, at(1024)), 'time')
  assert.equal(open(moved(slim), at(1024, 900, false)), 'time')
})

test('under 1240 px one side panel at a time: the list on the front, the details with a place open, and back', () => {
  for (const w of [900, 1024, 1100, 1239]) {
    assert.equal(open(fresh, at(w)), 'list time')
    assert.equal(open(fresh, at(w, 900, false)), 'detail time')
    const list = toggle(fresh, 'list', at(w, 900, false))
    assert.equal(open(list, at(w, 900, false)), 'list time')
    assert.equal(open(moved(list), at(w, 900, false)), 'detail time')
    /* the choice for a wider window is not touched */
    assert.deepEqual(list.saved, NEW)
  }
  assert.equal(open(fresh, at(1240)), 'list detail time')
})

test('"Only the map" closes all three, and pressed again brings back what was open', () => {
  for (const [v, first] of [
    [at(1440), 'detail'],
    [at(1024), 'list'],
    [at(1024, 900, false), 'list'],
  ] as const) {
    const was = toggle(fresh, first, v)
    const bare = onlyMap(was, v)
    assert.equal(open(bare, v), '')
    assert.deepEqual(onlyMap(bare, v), was)
    /* a panel opened since then is a new choice: pressing it once more closes it again */
    assert.equal(open(onlyMap(toggle(bare, 'time', v), v), v), '')
  }
})

test('"Only the map" is a look, not a choice: what is kept is what was open before it', () => {
  const v = at(1440),
    was = toggle(fresh, 'detail', v)
  assert.deepEqual(kept(onlyMap(was, v)), was.saved)
  assert.deepEqual(kept(toggle(onlyMap(was, v), 'list', v)), { list: true, detail: false, time: false })
  /* closed one by one there is nothing to bring back, so the button opens them all */
  const shut = (['list', 'detail', 'time'] as const).reduce((s, p) => toggle(s, p, v), fresh)
  assert.equal(open(onlyMap(shut, v), v), 'list detail time')
})

test("the map's tools never stand under the bar of a closed panel", () => {
  for (let w = 900; w <= 1920; w += 1)
    for (const s of [fresh, onlyMap(fresh, at(w)), toggle(fresh, 'list', at(w)), toggle(fresh, 'detail', at(w))])
      for (const home of [true, false]) {
        const { tools, free, open } = layout(s, at(w, 900, home))
        const bars = [open.list ? 0 : 232, open.detail ? 0 : w < 1024 ? 232 : 312]
        const beside = tools.left >= bars[0] && tools.right >= bars[1]
        assert.ok(beside || tools.top >= 72, `${w} ${JSON.stringify(tools)}`)
        assert.ok(
          tools.top >= 72 || free.w - tools.left - tools.right >= (free.w < 440 ? 380 : 352),
          `${w}: too narrow`,
        )
      }
  assert.deepEqual(layout(fresh, at(1440)).tools, { left: 0, right: 0, top: 14 })
})

test('a low window starts the timeline as one row, until the reader chooses', () => {
  const low = at(1366, 600)
  assert.equal(isOpen(fresh, 'time', low), false)
  assert.equal(isOpen(toggle(fresh, 'time', low), 'time', low), true)
  assert.equal(isOpen(fresh, 'time', at(1366, 768)), true)
})

test('the sizes at every width of the spec, and a globe between the panels at each', () => {
  const want: [number, number, number][] = [
    [2560, 460, 500],
    [1800, 460, 500],
    [1440, 412, 403],
    [1366, 392, 392],
    [1280, 364, 392],
    [1240, 364, 392],
    [1200, 372, 400],
    [900, 372, 400],
  ]
  for (const [w, list, detail] of want) {
    for (const home of [true, false]) {
      const l = layout(fresh, at(w, 900, home))
      assert.deepEqual([l.list, l.detail], [list, detail], String(w))
      assert.equal(l.free.left + l.free.right + l.free.w + l.rail, w)
      assert.ok(l.free.w >= 380, `${w}: ${l.free.w} px of globe`)
      assert.equal(l.key, true)
    }
  }
})

test("the map's own address closes everything and changes no choice", () => {
  const v = { ...at(1440), bare: true }
  assert.equal(open(fresh, v), '')
  assert.deepEqual(layout(fresh, v).free, { left: 0, right: 0, top: 0, bottom: 62, w: 1440 - 72, h: 900 - 52 - 62 })
})
