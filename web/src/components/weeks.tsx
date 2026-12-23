import { useState, type PointerEvent } from 'react'
import { shortDate } from '../data/data'
import { useWidth } from './ui'

const DAY = 864e5
const ms = (d: string) => Date.parse(d + 'T00:00Z'),
  iso = (t: number) => new Date(t).toISOString().slice(0, 10)
/* how many reports, and how many of them attacks, in each of the last n weeks, the last one ending on `to` */
export function byWeek(rows: { day: string; attack: boolean }[], to: string, n = 13): [all: number, attacks: number][] {
  const out: [number, number][] = Array.from({ length: n }, () => [0, 0])
  for (const r of rows) {
    const k = n - 1 - Math.floor((ms(to) - ms(r.day)) / (7 * DAY))
    if (k < 0 || k >= n) continue
    out[k][0]++
    if (r.attack) out[k][1]++
  }
  return out
}

/* Reports from ships by week, a bar to a week: attacks at the foot in ivory, the rest over them. The highest week has its number; a
   pointer over another gives that one's. */
const H = 84
export function WeekBars({
  rows,
  to,
  name,
  n = 13,
}: {
  rows: { day: string; attack: boolean }[]
  to: string
  name: string
  n?: number
}) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [over, setOver] = useState<number | null>(null)
  const weeks = byWeek(rows, to, n),
    most = Math.max(...weeks.map(x => x[0])),
    top = weeks.findIndex(x => x[0] === most)
  if (!most) return null
  const at = over ?? top,
    x = ((at + 0.5) / n) * w,
    roof = H - 18,
    from = (k: number) => iso(ms(to) - ((n - 1 - k) * 7 + 6) * DAY)
  const move = (e: PointerEvent) => {
    const r = e.currentTarget.getBoundingClientRect()
    setOver(Math.max(0, Math.min(n - 1, Math.floor(((e.clientX - r.left) / r.width) * n))))
  }
  return (
    <figure>
      <div
        ref={ref}
        data-chart="weeks"
        role="img"
        aria-label={`${name}: reports in each of the last ${n} weeks. The most is ${most}, in the week from ${shortDate(from(top))}; ${weeks[n - 1][0]} in the last seven days.`}
        onPointerMove={move}
        onPointerLeave={() => setOver(null)}
        className="relative flex items-end gap-1"
        style={{ height: H }}
      >
        {weeks.map(([all, hit], i) => (
          <span
            key={i}
            className={`flex min-w-0 flex-1 flex-col justify-end overflow-hidden rounded-t-r1 transition-opacity duration-hover ${over != null && over !== i ? 'opacity-60' : ''}`}
            style={{ height: all ? Math.max(2, (all / most) * roof) : 0 }}
          >
            <i className="block bg-edge" style={{ flexGrow: all - hit }} />
            <i className="block bg-happened" style={{ flexGrow: hit }} />
          </span>
        ))}
        {w > 0 && (
          <span
            aria-hidden
            className="num pointer-events-none absolute whitespace-nowrap text-2xs leading-none text-fg"
            style={{
              bottom: (weeks[at][0] / most) * roof + 6,
              ...(x < w / 2 ? { left: Math.max(0, x - 8) } : { right: Math.max(0, w - x - 8) }),
            }}
          >
            {weeks[at][0]}
            {over != null && `, week from ${shortDate(from(at))}`}
          </span>
        )}
      </div>
      <figcaption
        aria-hidden
        className="mt-1 flex justify-between border-t border-line pt-1 font-mono text-2xs leading-tight text-fg3"
      >
        <span>{shortDate(from(0))}</span>
        <span>{shortDate(to)}</span>
      </figcaption>
    </figure>
  )
}
