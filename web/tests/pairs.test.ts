// Unit tests for one place, one page (makeover step 4): a country that carries its theatre's name opens at the theatre's address.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { countryOf, onePlace, setPairs, theatreOf } from '../src/app/pairs.ts'

setPairs({
  theatres: [{ id: 'iran', country: 'irn' }, { id: 'gulf' }],
  newer: [{ id: 'car', country: 'caf' }, { id: 'sahel' }],
})

test('a pair is known from both sides, among the scored theatres and the newer ones, and no other theatre has one', () => {
  assert.equal(theatreOf('irn'), 'iran')
  assert.equal(countryOf('iran'), 'irn')
  assert.equal(theatreOf('caf'), 'car')
  assert.equal(theatreOf('irq'), undefined)
  assert.equal(countryOf('gulf'), undefined)
})

test("a country's old address opens the shared page, on the same tab", () => {
  assert.deepEqual(onePlace({ v: 'country', id: 'irn' }), { v: 'theatre', id: 'iran' })
  assert.deepEqual(onePlace({ v: 'country', id: 'irn', tab: 'context' }), { v: 'theatre', id: 'iran', tab: 'context' })
  assert.deepEqual(onePlace({ v: 'country', id: 'irn', full: true }), { v: 'theatre', id: 'iran', full: true })
  /* the Signals tab holds two lists, and the country's address opens the country's */
  assert.deepEqual(onePlace({ v: 'country', id: 'irn', tab: 'signals' }), {
    v: 'theatre',
    id: 'iran',
    tab: 'signals',
    of: 'country',
  })
})

test('every other route stays as it is', () => {
  for (const r of [{ v: 'country', id: 'irq', tab: 'signals' }, { v: 'theatre', id: 'iran' }, { v: 'brief' }] as const)
    assert.equal(onePlace(r), r)
})

test('a brief with no pairs, from a run before them, gives every country its own page', () => {
  setPairs({ theatres: [{ id: 'iran' }] })
  assert.deepEqual(onePlace({ v: 'country', id: 'irn' }), { v: 'country', id: 'irn' })
})
