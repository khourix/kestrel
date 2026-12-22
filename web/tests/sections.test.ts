// Unit tests for the buttons that jump down the Places list on a phone: the parts each order makes, and where each starts.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { sectionsOf } from '../src/data/sections.ts'
import type { PlaceRow } from '../src/data/data.ts'

const row = (n: string, k: string, more: object = {}) => ({ id: n, k, n, ...more }) as unknown as PlaceRow

test('by name there is one button for each letter in the list, accents aside, each at its first place', () => {
  const list = [row('Åland', 'c'), row('Albania', 'c'), row('Chad', 'c'), row("Côte d'Ivoire", 'c'), row('Iran', 'c')]
  assert.deepEqual(sectionsOf(list, 'name', 'country'), [
    { label: 'A', at: 0, n: 2 },
    { label: 'C', at: 2, n: 2 },
    { label: 'I', at: 4, n: 1 },
  ])
})

test('by level the buttons use the words of the kind on show', () => {
  const list = [row('a', 'c', { lv: 'Critical' }), row('b', 'c', { lv: 'Normal' }), row('c', 'c')]
  const labels = (kind: string) => sectionsOf(list, 'level', kind).map(s => s.label)
  assert.deepEqual(labels('country'), ['Critical', 'Steady', 'No step'])
  assert.deepEqual(labels('theatre'), ['Flaring up', 'Steady', 'No step'])
  assert.deepEqual(labels('all'), ['Flaring up, Critical', 'Steady', 'No step'])
})

test('an order with no parts, such as a figure, has no buttons', () => {
  assert.deepEqual(sectionsOf([row('a', 'c', { sc: 5 })], 'reading', 'country'), [])
})
