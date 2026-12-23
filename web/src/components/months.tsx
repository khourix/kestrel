import { useState, type PointerEvent } from 'react'
import { useWidth } from './ui'
import { ChartTable } from './charttable'

const n0 = (v: number) => Math.round(v).toLocaleString('en-US')
/* the month i places before the last one, "Dec 2024", and in full for a screen reader */
const monthAt = (to: string, back: number, long = false) => {
  const d = new Date(Date.UTC(+to.slice(0, 4), +to.slice(5, 7) - 1 - back, 15))
  return d.toLocaleDateString('en-GB', { month: long ? 'long' : 'short', year: 'numeric', timeZone: 'UTC' })
}
const HATCH = (c: string) => `repeating-linear-gradient(135deg, ${c} 0 2px, transparent 2px 5px)`

/* Attacks each month, large: one bar a month, the running month last and hatched, since it is counted only so far. The dashed line is
   the usual level. The highest month has its number; a pointer over another gives
   that one's. The last three months take the colour of a theatre that is not steady. */
export function MonthsChart({
  months,
  to,
  usual: each,
  color,
  name,
  height = 104,
}: {
  months: (number | null)[]
  /* the day the counts run to */
  to: string
  /* the attacks of a usual month */
  usual?: number | null
  color?: string
  name: string
  height?: number
}) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [over, setOver] = useState<number | null>(null)
  const n = months.length,
    most = Math.max(...months.map(v => v ?? 0)),
    top = months.indexOf(most)
  if (!most) return <p className="text-xs text-fg2">None counted since {monthAt(to, n - 1)}.</p>
  const usual = each ?? 0,
    roof = height - 22 /* room for the number over the highest bar */,
    at = over ?? top,
    x = ((at + 0.5) / n) * w
  const move = (e: PointerEvent) => {
    const r = e.currentTarget.getBoundingClientRect()
    setOver(Math.max(0, Math.min(n - 1, Math.floor(((e.clientX - r.left) / r.width) * n))))
  }
  const say = months[at] == null ? 'not counted' : n0(months[at]!)
  return (
    <figure>
      <div
        ref={ref}
        data-chart="months"
        role="img"
        aria-label={`${name}: attacks each month from ${monthAt(to, n - 1, true)}. The highest is ${n0(most)} in ${monthAt(to, n - 1 - top, true)}${usual ? `, the usual about ${n0(usual)}` : ''}. ${n0(months[n - 1] ?? 0)} so far in ${monthAt(to, 0, true)}.`}
        onPointerMove={move}
        onPointerLeave={() => setOver(null)}
        className="relative flex items-end gap-0.5"
        style={{ height }}
      >
        {months.map((v, i) => {
          const c = color && i >= n - 3 ? color : 'var(--edge)'
          return (
            <i
              key={i}
              data-month={i}
              className={`min-w-0 flex-1 rounded-t-r1 transition-opacity duration-hover ${over != null && over !== i ? 'opacity-60' : ''} ${i === n - 1 ? 'border border-b-0' : ''}`}
              style={{
                height: v ? Math.max(2, (v / most) * roof) : 0,
                ...(i === n - 1 ? { backgroundImage: HATCH(c), borderColor: c } : { background: c }),
              }}
            />
          )
        })}
        {usual > 0 && usual <= most && (
          <i
            aria-hidden
            data-usual
            className="pointer-events-none absolute inset-x-0 border-t border-dashed border-fg2"
            style={{ bottom: (usual / most) * roof }}
          />
        )}
        {w > 0 && (
          <span
            aria-hidden
            className="num pointer-events-none absolute whitespace-nowrap text-2xs leading-none text-fg"
            style={{
              bottom: Math.max(2, ((months[at] ?? 0) / most) * roof) + 6,
              ...(x < w / 2 ? { left: Math.max(0, x - 14) } : { right: Math.max(0, w - x - 14) }),
            }}
          >
            {over == null ? say : `${say}, ${monthAt(to, n - 1 - at)}${at === n - 1 ? ' so far' : ''}`}
          </span>
        )}
      </div>
      <figcaption
        className="mt-1 flex justify-between border-t border-line pt-1 font-mono text-2xs leading-tight text-fg3"
        aria-hidden
      >
        {[n - 1, Math.floor((n - 1) / 2), 0].map(b => (
          <span key={b}>{monthAt(to, b)}</span>
        ))}
      </figcaption>
    </figure>
  )
}
/* a usual month, from the count of a usual four weeks */
export const usualMonth = (four?: number | null) => (four ? (four * 30.44) / 28 : null)
/* the same numbers as a table, for a card's note */
export const MonthsTable = ({
  months,
  to,
  name,
  phone,
}: {
  months: (number | null)[]
  to: string
  name: string
  phone?: boolean
}) => (
  <ChartTable
    label={`${name}: attacks each month`}
    head={['Month', 'Attacks']}
    rows={months
      .map(
        (v, i) =>
          [
            `${monthAt(to, months.length - 1 - i)}${i === months.length - 1 ? ', so far' : ''}`,
            v == null ? null : n0(v),
          ] as [string, string | null],
      )
      .reverse()}
    phone={phone}
    flat
  />
)

/* Attacks each month, small: one bar a month, oldest first, each theatre on its own scale, so it shows a shape and never compares two
   places. The last three months take the colour of a theatre that is not steady. The figures are in the row beside it, so the drawing is
   hidden from a screen reader. */
export function MonthsSpark({
  months,
  color,
  className = '',
}: {
  months?: (number | null)[]
  /* of the last three months; none on a steady theatre */
  color?: string
  className?: string
}) {
  const most = Math.max(1, ...(months ?? []).map(v => v ?? 0))
  return (
    <span aria-hidden data-months className={`flex min-w-0 items-end gap-px ${className}`}>
      {(months ?? []).map((v, i, all) => {
        const late = !!color && i >= all.length - 3
        return (
          <i
            key={i}
            className={`min-h-px min-w-0 flex-1 ${late ? '' : 'bg-edge opacity-75'}`}
            style={{ height: v == null ? 0 : `${(v / most) * 100}%`, background: late ? color : undefined }}
          />
        )
      })}
    </span>
  )
}
