// Unit tests for Signals by country: the list's rows, the countries the grid and the chart show, and the days of the chart.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { countryBuildup, countrySignalRows, mostUnusual, type CountrySignals } from '../src/data/bycountry.ts'

const FILE: CountrySignals = {
  generated: '',
  dates: ['2026-12-20', '2026-12-21'],
  families: [
    { id: 'fires', label: 'Fires', group: 'Physical' },
    { id: 'views', label: 'Page views', group: 'News' },
  ],
  countries: [
    { id: 'fra', name: 'France', groups: { News: [0.2, null] }, signals: [[1, 4.1, 0]] },
    {
      id: 'irq',
      name: 'Iraq',
      groups: { Physical: [2.5, 3.1] },
      signals: [
        [0, 3.2, 1],
        [1, 3.0, 1],
      ],
    },
    { id: 'cub', name: 'Cuba', groups: {}, signals: [[0, -4, 1]] },
  ],
}

test("each country's signal is a row at the signal's own address, and one outside the reading is marked as context", () => {
  const rows = countrySignalRows(FILE)
  assert.deepEqual(
    rows.map(r => r.id),
    ['views.fra', 'fires.irq', 'views.irq', 'fires.cub'],
  )
  assert.deepEqual([rows[0].place, rows[0].group, rows[0].sub], ['France', 'News', 'context number'])
  assert.equal(rows[1].sub, '')
})

test('the countries with the most strong signals come first, then the ones with the strongest, and a calm-side one last', () => {
  assert.deepEqual(mostUnusual(FILE, 3), ['irq', 'fra', 'cub'])
  assert.deepEqual(mostUnusual(FILE, 1), ['irq'])
})

test("beside the theatres a country's days are set on theirs, and a day it does not have stays empty", () => {
  const [iraq] = countryBuildup(FILE, ['irq'], ['2026-12-19', '2026-12-20', '2026-12-21'])
  assert.deepEqual(iraq, { id: 'irq', name: 'Iraq', groups: { Physical: [null, 2.5, 3.1] } })
  assert.deepEqual(countryBuildup(FILE, ['nowhere']), [])
})
