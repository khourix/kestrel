/* A line over time that stops where the readings stop. Joining the two sides of a gap draws days nobody measured, so a stretch
   with no reading breaks the line instead: one longer than 10 days and 5 times the series' own usual step, which leaves
   weekends, holidays and monthly series alone. */
const DAY = 864e5
export type Gap = { from: number; to: number } // the last reading before it and the first after it, as indexes
export function gapsIn(times: number[]): Gap[] {
  const steps = times.slice(1).map((t, i) => t - times[i])
  if (steps.length < 3) return []
  const usual = [...steps].sort((a, b) => a - b)[steps.length >> 1]
  const long = Math.max(10 * DAY, 5 * usual)
  return steps.flatMap((s, i) => (s > long ? [{ from: i, to: i + 1 }] : []))
}
/* the line, and the area under it down to `foot`, as svg paths */
export function linePath(xy: [number, number][], gaps: Gap[], foot = 0): { d: string; area: string } {
  const starts = new Set([0, ...gaps.map(g => g.to)]),
    at = (n: number) => n.toFixed(1)
  let d = '',
    area = '',
    x0 = 0
  xy.forEach(([x, y], i) => {
    const p = `${starts.has(i) ? 'M' : 'L'}${at(x)},${at(y)}`
    if (starts.has(i)) x0 = x
    d += p
    area += p
    if (i === xy.length - 1 || starts.has(i + 1)) area += `L${at(x)},${foot}L${at(x0)},${foot}Z`
  })
  return { d, area }
}
