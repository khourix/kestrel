import test from 'node:test'
import assert from 'node:assert/strict'
import { MS, release, easeX } from '../src/app/motion.ts'

/* the points of a linear() easing, evenly spaced in time */
const points = (css: string) => {
  assert.match(css, /^linear\([-\d.,]+\)$/)
  return css.slice(7, -1).split(',').map(Number)
}
/* its speed as it starts, over its mean */
const start = (p: number[]) => (p[1] - p[0]) * (p.length - 1)

test('a sheet let go starts where the finger left it and ends at its rest, never past it', () => {
  for (const [dist, v] of [
    [-170, -900],
    [-170, 0],
    [300, 400],
    [300, 9000],
    [-3, -2000],
  ]) {
    const p = points(release(dist, v))
    assert.equal(p[0], 0)
    assert.equal(p.at(-1), 1)
    for (let i = 1; i < p.length; i++) assert.ok(p[i] >= p[i - 1], `${dist} px at ${v} px/s goes back at ${i}`)
  }
})
test('a faster finger gives it a faster start, up to the fastest that it can brake from', () => {
  const at = (v: number) => start(points(release(-400, v)))
  const speeds = [0, -600, -2000, -6000].map(at)
  for (let i = 1; i < speeds.length; i++) assert.ok(speeds[i] > speeds[i - 1] + 0.3)
  assert.equal(at(-20000), at(-90000))
})
test('a finger thrown away from the rest carries the sheet a little that way before it turns', () => {
  const p = points(release(200, -9000))
  assert.ok(Math.min(...p) < -0.1 && Math.min(...p) > -0.25)
  assert.equal(p.at(-1), 1)
})
test('with nowhere to go it is still a curve', () => {
  assert.equal(points(release(0, 500)).at(-1), 1)
})
test('the travel curve as a function has its ends and never goes back', () => {
  assert.equal(easeX(0), 0)
  assert.equal(easeX(1), 1)
  for (let t = 0.05; t <= 1; t += 0.05) assert.ok(easeX(t) >= easeX(t - 0.05))
})
test('the durations are four, in order', () => {
  assert.deepEqual(Object.values(MS), [120, 180, 240, 400])
})
