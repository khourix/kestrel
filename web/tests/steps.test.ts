import test from 'node:test'
import assert from 'node:assert/strict'
import type { PlaceRow, Route } from '../src/data/data.ts'
import { stepsOf } from '../src/app/steps.ts'
import { setPairs } from '../src/app/pairs.ts'

const place = (k: 'c' | 'l', id: string, n: string, ch?: number, sc?: number) =>
  ({ k, id, n, ch, sc }) as unknown as PlaceRow
const LISTS = {
  side: 'theatres' as const,
  theatres: ['iran', 'gcc', 'ukraine'],
  by: 'danger' as const,
  find: '',
  places: [
    place('c', 'irn', 'Iran', 0.16, 20),
    place('c', 'irq', 'Iraq', 0.05, 80),
    place('c', 'ita', 'Italy', 0.01, 5),
    place('l', 'suez', 'Suez Canal'),
    place('l', 'hormuz', 'Strait of Hormuz'),
  ],
  sites: ['engels', 'lipetsk'],
  walk: ['a', 'b', 'c'],
}
const say = (r: Route, l: Partial<typeof LISTS> & { side?: 'theatres' | 'countries' } = {}) => {
  const s = stepsOf(r, { ...LISTS, ...l })
  return s && [s.what, s.at, s.list.map(x => ('id' in x ? x.id : x.v)).join(' ')]
}
setPairs({ theatres: [{ id: 'iran', country: 'irn' }] })

test('a theatre steps through the theatres in the list’s order', () => {
  assert.deepEqual(say({ v: 'theatre', id: 'gcc' }), ['theatre', 1, 'iran gcc ukraine'])
  assert.equal(say({ v: 'theatre', id: 'nowhere' }), null)
})
test('with the countries on the left, a page that is both steps through the countries', () => {
  assert.deepEqual(say({ v: 'theatre', id: 'iran' }, { side: 'countries' }), ['country', 0, 'irn irq ita'])
  /* a theatre that is no country keeps to the theatres */
  assert.deepEqual(say({ v: 'theatre', id: 'gcc' }, { side: 'countries' }), ['theatre', 1, 'iran gcc ukraine'])
})
test('a country follows the list as it is ordered and searched', () => {
  assert.deepEqual(say({ v: 'country', id: 'irq' }, { side: 'countries', by: 'unusual' as never }), [
    'country',
    0,
    'irq irn ita',
  ])
  assert.deepEqual(say({ v: 'country', id: 'irq' }, { side: 'countries', find: 'ira' }), ['country', 1, 'irn irq'])
  /* one the search has left out goes through them all */
  assert.deepEqual(say({ v: 'country', id: 'ita' }, { side: 'countries', find: 'ira' }), ['country', 2, 'irn irq ita'])
})
test('a site, a sea lane and a signal each have a list of their own', () => {
  assert.deepEqual(say({ v: 'site', id: 'lipetsk' }), ['site', 1, 'engels lipetsk'])
  assert.deepEqual(say({ v: 'lane', id: 'suez' }), ['sea lane', 1, 'hormuz suez'])
  assert.deepEqual(say({ v: 'signal', id: 'c' }), ['signal', 2, 'a b c'])
  assert.equal(say({ v: 'signal', id: 'x' }), null)
  assert.equal(say({ v: 'brief' }), null)
})
test('a mark goes through the list it was opened from, else through every mark of its kind', () => {
  const at = (id: string, walk: string[], marks: string[]) => {
    const s = stepsOf({ v: 'mark', id, over: { v: 'lane', id: 'suez' } }, { ...LISTS, walk, marks })
    return s && [s.what, s.at, s.list.length]
  }
  assert.deepEqual(at('ship:2', ['ship:1', 'ship:2'], ['ship:0', 'ship:1', 'ship:2']), ['report', 1, 2])
  assert.deepEqual(at('ship:2', ['a'], ['ship:0', 'ship:1', 'ship:2']), ['report', 2, 3])
  assert.equal(at('ship:2', [], ['ship:2']), null)
  /* the next one stands on the same place */
  const s = stepsOf(
    { v: 'mark', id: 'air:a', over: { v: 'lane', id: 'suez' } },
    { ...LISTS, marks: ['air:a', 'air:b'] },
  )
  assert.deepEqual(s!.list[1], { v: 'mark', id: 'air:b', over: { v: 'lane', id: 'suez' } })
})
test('a site opened from the list of sites goes through that list, not its theatre’s', () => {
  assert.deepEqual(say({ v: 'site', id: 'lipetsk' }, { walk: ['yazd', 'lipetsk', 'engels'] } as never), [
    'site',
    1,
    'yazd lipetsk engels',
  ])
})
