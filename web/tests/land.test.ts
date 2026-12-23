// Unit tests for the land's colours and the figure beside a theatre's name, which must always say the same thing.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { byCore, eventStep, figure, usualStep } from '../src/map/land.ts'
import type { WarnState } from '../src/data/data.ts'

const t = (state: WarnState, p: number, last4?: number, usual4?: number, by: 'attacks' | 'hit' = 'attacks') => ({
  level: null,
  warning: { state, p, by, what: null, last4, usual4 },
})

test('attacks against their usual colour the land from 1.2 times, and strongly from twice', () => {
  assert.equal(usualStep(t('steady', 0, 119, 100)), 0)
  assert.equal(usualStep(t('steady', 0, 120, 100)), 1)
  assert.equal(usualStep(t('steady', 0, 200, 100)), 2)
  assert.equal(usualStep(t('steady', 0, 1, 0)), 0) // one attack where none is usual is not a colour
  assert.equal(usualStep(t('steady', 0, 9, 0)), 2)
  assert.equal(usualStep(t('steady', 0)), 0) // not counted
})

test('a country takes the highest of the theatres it is at the core of', () => {
  const rows: Record<string, ReturnType<typeof t>> = {
    a: t('steady', 0, 130, 100),
    b: t('steady', 0, 300, 100),
    c: t('steady', 0, 90, 100),
  }
  const outlines = [
    { id: 'a', members: ['PAK', 'IND'] },
    { id: 'b', members: ['PAK'] },
    { id: 'c', members: ['IRN'] },
    { id: 'gone', members: ['YEM'] },
  ]
  assert.deepEqual(
    byCore(outlines, id => usualStep(rows[id])),
    { PAK: 2, IND: 1 },
  )
})

test('a past day colours the land by how much was recorded, and says no figure', () => {
  assert.deepEqual([0, 1, 2, 3, 12].map(eventStep), [0, 1, 1, 2, 2])
  assert.equal(figure(t('flaring', 0.06, 1899, 221), 'day', null), null)
})

test('the figure beside a name follows what the land is coloured by', () => {
  const yemen = t('flaring', 0.06, 1899, 221),
    gulf = t('flaring', 0.004, 47, 33),
    iran = t('warning', 0.191, 47, 60),
    syria = t('watch', 0.03, 210, 227, 'hit'),
    sudan = t('steady', 0.003, 391, 343)
  const say = (shade: 'warning' | 'usual' | 'danger', danger?: number) =>
    [yemen, gulf, iran, syria, sudan].map(x => figure(x, shade, danger))
  assert.deepEqual(say('warning'), ['8.6× usual', 'Flaring up', '19%', 'Watch', null])
  assert.deepEqual(say('usual'), ['8.6× usual', '1.4× usual', null, null, null])
  assert.deepEqual(say('danger', 0.34), ['34%', '34%', '34%', '34%', '34%'])
  assert.deepEqual(say('danger', 0.03), [null, null, null, null, null])
})
