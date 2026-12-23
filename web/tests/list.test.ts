import test from 'node:test'
import assert from 'node:assert/strict'
import { byStatus, stateOf, timesWord, attacksLine, COUNTRY_ORDER, findsPlace } from '../src/data/list.ts'
import type { BriefTheatre, PlaceRow } from '../src/data/data.ts'

const t = (
  id: string,
  state: string | null,
  p = 0,
  counts: { last4?: number; usual4?: number } = {},
  more: Partial<BriefTheatre> = {},
) =>
  ({
    id,
    name: id,
    level: null,
    ...(state && { warning: { state, p, by: null, what: null, ...counts } }),
    ...more,
  }) as BriefTheatre

test('the theatres go by state, and inside a state by what tells them apart', () => {
  const rows = [
    t('quiet', 'steady', 0, { last4: 0, usual4: 0 }),
    t('watched', 'watch', 0.06),
    t('at war', 'steady', 0, { last4: 226, usual4: 212 }, { now: 'war' }),
    t('jumped', 'flaring', 0, { last4: 187, usual4: 44 }),
    t('new', 'flaring', 0, { last4: 12, usual4: 0 }),
    t('likely', 'warning', 0.31),
    t('just hit', 'watch', 0.01),
    t('busy', 'steady', 0, { last4: 40, usual4: 41 }),
    t('likelier', 'warning', 0.4),
  ]
  assert.deepEqual(
    [...rows].sort(byStatus).map(x => x.id),
    ['new', 'jumped', 'likelier', 'likely', 'watched', 'just hit', 'at war', 'busy', 'quiet'],
  )
})

test('data from before the early warning still has an order', () => {
  const rows = [t('a', null, 0, {}, { level: 'Normal' }), t('b', null, 0, {}, { level: 'Critical' }), t('c', null)]
  assert.deepEqual(
    [...rows].sort(byStatus).map(x => [x.id, stateOf(x)]),
    [
      ['b', 'flaring'],
      ['a', 'steady'],
      ['c', 'steady'],
    ],
  )
})

test('attacks against their usual, as a figure and in words', () => {
  const all = [
    { last4: 1899, usual4: 221 },
    { last4: 120, usual4: 12 },
    { last4: 1, usual4: 0 },
    { last4: 0, usual4: 0 },
    { last4: 0, usual4: 9 },
    {},
    null,
  ]
  assert.deepEqual(all.map(timesWord), ['8.6×', '10×', 'new', '–', '0×', '–', '–'])
  assert.deepEqual(all.map(attacksLine), [
    '1,899 attacks, usually 221',
    '120 attacks, usually 12',
    '1 attack, usually none',
    'No attacks counted',
    '0 attacks, usually 9',
    null,
    null,
  ])
})

test('the countries by danger, by how unusual, and by name', () => {
  const c = (n: string, ch?: number, sc?: number, more = {}) =>
    ({ k: 'c', id: n.toLowerCase(), n, ch, sc, ...more }) as PlaceRow
  const rows = [c('Chad', 0.1, 20), c('Åland Islands'), c('Mali', 0.3, 90), c('Benin', 0.1, 70)]
  const by = (k: keyof typeof COUNTRY_ORDER) => [...rows].sort(COUNTRY_ORDER[k]).map(x => x.n)
  assert.deepEqual(by('danger'), ['Mali', 'Benin', 'Chad', 'Åland Islands'])
  assert.deepEqual(by('unusual'), ['Mali', 'Benin', 'Chad', 'Åland Islands'])
  assert.deepEqual(by('name'), ['Åland Islands', 'Benin', 'Chad', 'Mali'])
  const ivory = c("Côte d'Ivoire", 0, 0, { a: ['Ivory Coast'] })
  assert.deepEqual(
    ['cote', 'IVORY', '', 'chad'].map(q => findsPlace(ivory, q)),
    [true, true, true, false],
  )
})
