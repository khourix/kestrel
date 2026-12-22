// Unit tests for what the pages say: the three facts every place leads with, one count per thing, and plain words for raw text.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { dangerFor, figures, nextFor, siteCounts, siteWords, warningByCountry } from '../src/data/facts.ts'
import { trouble } from '../src/data/trouble.ts'
import type { ContextNumber, PlaceRow } from '../src/data/data.ts'

const row = (id: string, k: string, lv: string | null, more: object = {}) =>
  ({ id, k, n: id.toUpperCase(), lv, ...more }) as unknown as PlaceRow
const PLACES = [
  row('iran', 't', 'Elevated', { wn: { p: 0.2 } }),
  row('gulf', 't', 'Critical', { wn: { p: 0.1 } }),
  row('korea', 't', 'Normal', { wn: { p: 0.01 } }),
  row('irn', 'c', 'Critical', { ch: 0.4 }),
  row('irq', 'c', 'Critical', { ch: 0.2 }),
  row('qat', 'c', 'Normal', { ch: 0.001 }),
]

test("a country borrows its theatre's early warning and a theatre its most dangerous country's danger, highest first", () => {
  assert.equal(nextFor(PLACES, ['iran', 'gulf'])?.id, 'gulf')
  assert.equal(nextFor(PLACES, ['korea'])?.id, 'korea')
  assert.equal(nextFor(PLACES, []), null)
  assert.equal(dangerFor(PLACES, ['qat', 'irq', 'irn'])?.id, 'irn')
  assert.equal(dangerFor(PLACES, ['fra']), null)
})

test('the map colours a country by the highest early warning among its theatres, and leaves a steady one plain', () => {
  const lv: Record<string, 'Normal' | 'Watch' | 'Critical'> = { iran: 'Watch', gulf: 'Critical', korea: 'Normal' }
  const by = warningByCountry(
    [
      { id: 'iran', members: ['IRN', 'IRQ'] },
      { id: 'gulf', members: ['IRQ'] },
      { id: 'korea', members: ['KOR'] },
    ],
    id => lv[id],
  )
  assert.deepEqual(by, { IRN: 1, IRQ: 3 })
})

test("a theatre's sites are its own plus the ones it shares, and the parts add up to all it has", () => {
  const bases = [
    { theatres: ['iran'] },
    { theatres: ['iran', 'gulf'] },
    { theatres: ['gulf', 'iran'] },
    { theatres: ['x', 'iran'] },
  ]
  const known = ['iran', 'gulf']
  assert.deepEqual(siteCounts(bases, 'iran', known), { own: 3, shared: 1 }) // x is no theatre, so Iran is the first known
  assert.deepEqual(siteCounts(bases, 'gulf', known), { own: 1, shared: 1 })
  assert.equal(siteWords({ own: 30, shared: 8 }), '30, plus 8 shared')
  assert.equal(siteWords({ own: 4, shared: 0 }), '4')
  assert.equal(siteWords({ own: 0, shared: 2 }), '2 shared')
})

test('two sources that count the same ships read as one figure', () => {
  const n = (id: string) => ({ id, value: 1 }) as unknown as ContextNumber
  const both = figures([n('hormuz_cross_iran'), n('hormuz_waiting_iran'), n('portwatch_hormuz')])
  assert.deepEqual(
    both.map(x => [x.id, x.also.map(y => y.id)]),
    [
      ['hormuz_cross_iran', ['portwatch_hormuz']],
      ['hormuz_waiting_iran', []],
    ],
  )
  assert.deepEqual(
    figures([n('portwatch_hormuz')]).map(x => x.id), // on its own it is still shown
    ['portwatch_hormuz'],
  )
})

test("a source's raw error is said in plain words, with what stands in for it", () => {
  const pay = trouble({
    source: 'pizza',
    why: 'HTTP Error 402: Payment Required Payment required DEPLOYMENT_DISABLED cle1::tw.',
  })
  assert.equal(pay.says, 'This source now asks for payment.')
  assert.equal(pay.instead, null)
  const nga = trouble({
    source: 'nga',
    why: 'NGA feed failed earlier this run: HTTP Error 503: Service Unavailable (map shows NAVAREA warnings via SeaLagom)',
  })
  assert.equal(nga.name, 'NGA sea warnings')
  assert.equal(nga.says, "This source's own server was down.")
  assert.equal(nga.instead, 'Map shows NAVAREA warnings via SeaLagom.')
  for (const why of [
    'Timed out.',
    'HTTP Error 403: Forbidden.',
    'Expecting value: line 1 column 1 (char 0).',
    'KeyError.',
    '',
  ]) {
    const t = trouble({ source: 'some_feed', why })
    assert.doesNotMatch(`${t.name} ${t.says}`, /_|HTTP|\d{3}|Error/)
  }
})
