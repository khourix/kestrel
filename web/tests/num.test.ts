import test from 'node:test'
import assert from 'node:assert/strict'
import { signed } from '../src/data/num.ts'

test('a figure is rounded before it gets its sign', () => {
  assert.deepEqual(
    [-0.04, 0.04, 0, -0.06, 1.25, -2].map(x => signed(x)),
    ['0.0', '0.0', '0.0', '−0.1', '+1.3', '−2.0'],
  )
  assert.deepEqual([signed(-0.0004, 3), signed(0.0125, 3)], ['0.000', '+0.013'])
})
