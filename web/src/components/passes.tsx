import { useMemo, useState, type PointerEvent } from 'react'
import { shortDate, type BasePart } from '../data/data'
import { useWidth } from './ui'

type Pass = [day: string, seen: number, usual: number | null, low: number | null, high: number | null]
const H = 116,
  TOP = 16 /* for the figure over a dot */,
  FOOT = 20 /* for the days */
/* a pass counts as outside only where its own orbit has a usual range */
export const outside = (x: Pass) => x[3] != null && x[4] != null && (x[1] < x[3] || x[1] > x[4])

/* What the radar counted on each pass, a dot to a pass, on the range usual for that pass. The two orbits see a site from two sides and
   count differently, so every pass has a range of its own, a bar as wide as the pass, and the dots are not joined: a line between them
   would draw a sawtooth. A dot outside its bar is orange. The newest has its number; a pointer over another gives that one's. */
export function PassChart({ p }: { p: Pick<BasePart, 'part' | 'what' | 'history' | 'usual'> }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [over, setOver] = useState<number | null>(null)
  const rows = useMemo(() => p.history.filter(x => x[1] != null) as Pass[], [p])
  const n = rows.length
  if (n < 2) return <p className="text-xs text-fg2">Too few passes to draw yet.</p>
  const all = rows.flatMap(x => [x[1], x[3] ?? x[1], x[4] ?? x[1]]),
    top = Math.max(...all, 1),
    low = Math.min(...all),
    base = low < top / 3 ? 0 : low
  /* room for the two figures of the scale, however many digits they have */
  const LEFT = 8 + 8 * String(Math.round(top)).length
  const slot = (w - LEFT) / n,
    X = (i: number) => LEFT + slot * (i + 0.5),
    Y = (v: number) => TOP + (1 - (v - base) / (top - base || 1)) * (H - TOP - FOOT - 4)
  const at = over ?? n - 1,
    [day, seen, , lo, hi] = rows[at],
    out = rows.filter(outside).length
  const move = (e: PointerEvent) => {
    const r = e.currentTarget.getBoundingClientRect()
    setOver(Math.max(0, Math.min(n - 1, Math.floor((e.clientX - r.left - LEFT) / slot))))
  }
  const text = { fontSize: 'var(--text-2xs)' }
  return (
    <div
      ref={ref}
      data-chart="passes"
      className="relative"
      style={{ height: H }}
      onPointerMove={move}
      onPointerLeave={() => setOver(null)}
      role="img"
      aria-label={`${p.what} counted on each of the last ${n} passes, ${shortDate(rows[0][0])} to ${shortDate(rows[n - 1][0])}: ${Math.round(rows[n - 1][1])} on the latest${p.usual != null ? `, against a usual ${Math.round(p.usual)}` : ''}. Outside the usual range on ${out} of ${n}.`}
    >
      {w > 0 && (
        <svg width={w} height={H} className="block" aria-hidden>
          {rows.map((x, i) =>
            x[3] != null && x[4] != null ? (
              <rect
                key={i}
                x={X(i) - slot / 2 + 0.5}
                width={Math.max(1, slot - 1)}
                y={Y(x[4]) - 2}
                height={Y(x[3]) - Y(x[4]) + 4}
                rx={1}
                fill="var(--z0)"
              />
            ) : null,
          )}
          {rows.map((x, i) => (
            <circle
              key={i}
              cx={X(i)}
              cy={Y(x[1])}
              r={i === at ? 3.5 : 2.5}
              fill={outside(x) ? 'var(--z3)' : i === at ? 'var(--fg)' : 'var(--fg3)'}
            />
          ))}
          <g style={text} fill="var(--fg3)" fontFamily="var(--font-mono)">
            <text x={LEFT - 6} y={Y(top) + 4} textAnchor="end">
              {Math.round(top)}
            </text>
            <text x={LEFT - 6} y={Y(base) + 4} textAnchor="end">
              {Math.round(base)}
            </text>
            <text x={LEFT} y={H - 4}>
              {shortDate(rows[0][0])}
            </text>
            <text x={w} y={H - 4} textAnchor="end">
              {shortDate(rows[n - 1][0])}
            </text>
          </g>
        </svg>
      )}
      {over != null && (
        <span
          aria-hidden
          className="num pointer-events-none absolute top-0 whitespace-nowrap text-2xs leading-none text-fg"
          style={X(at) < w / 2 ? { left: X(at) - 8 } : { right: w - X(at) - 8 }}
        >
          {shortDate(day)}: {Math.round(seen)}
          {lo != null && hi != null && `, usually ${Math.round(lo)} to ${Math.round(hi)}`}
        </span>
      )}
    </div>
  )
}
