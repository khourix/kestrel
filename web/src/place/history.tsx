/* What has happened at a place, the same on every place that has a record: each labelled event since 2018 as a dot on one track, the
   newest as a list, and where the list ends. It is kept by hand, so it runs behind; what was counted or paid out after it is said
   under it, from the early warning's own counts, so the tab never reads as if nothing had happened since. */
import { useMemo } from 'react'
import { dayYear, shortDate, type Warning } from '../data/data'
import { ExternalLink } from 'lucide-react'
import { Explain, Spark, useWidth } from '../components/ui'
import { ChartTable } from '../components/charttable'
import { Fold } from './page'
import { Part } from './parts'

type Event = { date: string; kind?: string; text: string }
const big = (k?: string) => ['war', 'onset', 'invasion'].includes(k ?? '')

const FIRST = 4
const Rows = ({ events }: { events: Event[] }) => (
  <ol className="mt-3">
    {events.map((e, i) => (
      <li
        key={i}
        className="grid grid-cols-[84px_minmax(0,1fr)] items-baseline gap-3 border-t border-line py-2 @min-[520px]:py-1"
      >
        <span className="num font-mono text-2xs text-fg3">{dayYear(e.date)}</span>
        <span className="text-xs leading-snug text-fg">
          {e.text} {e.kind && <span className="text-2xs text-fg3">{e.kind}</span>}
        </span>
      </li>
    ))}
  </ol>
)
export function WhatHappened({
  events,
  through,
  warning,
}: {
  events: Event[]
  /* the day the hand-kept list is complete to (brief.eventsThrough) */
  through: string
  warning?: Warning
}) {
  const newest = useMemo(() => [...events].sort((a, b) => b.date.localeCompare(a.date)), [events])
  const a = warning?.attacks,
    hit = warning?.hit
  const later = a?.to && a.to > through ? a : null
  return (
    <Part
      title="Since 2018"
      aside={events.length ? `${events.length} ${events.length === 1 ? 'event' : 'events'}` : undefined}
    >
      {events.length > 0 ? (
        <>
          <Track events={events} through={through} />
          <Rows events={newest.slice(0, FIRST)} />
          {newest.length > FIRST && (
            <Fold name="events" closed={`All ${newest.length} events`} open={`Show only the latest ${FIRST}`}>
              {() => <Rows events={newest.slice(FIRST)} />}
            </Fold>
          )}
        </>
      ) : (
        <p className="text-2xs text-fg3">No labelled event here since 2018.</p>
      )}
      <p data-list-ends className="mt-2 text-2xs leading-normal text-fg2">
        The list is kept by hand and is complete to {dayYear(through)}.
        {later && (
          <>
            {' '}
            Since then {later.source} has counted{' '}
            <b className="num font-medium text-fg">{Math.round(later.last4).toLocaleString('en-GB')}</b> attacks in the
            four weeks to {shortDate(later.to!)}, usually {Math.round(later.usual4).toLocaleString('en-GB')}.
          </>
        )}
        {hit && hit.day > through && (
          <>
            {' '}
            <a href={hit.url} target="_blank" rel="noreferrer" className="tap lnk">
              {hit.what[0].toUpperCase() + hit.what.slice(1)}, around {shortDate(hit.day)}
              <ExternalLink size={11} className="ml-1 inline" aria-hidden />
            </a>
            .
          </>
        )}
      </p>
    </Part>
  )
}

/* the last 30 days of a place's signals, 0 to 100, as its own timeline */
export function MonthTrend({
  name,
  trend,
  phone,
}: {
  name: string
  trend: readonly (readonly [string, number | null])[]
  phone: boolean
}) {
  const known = trend.filter(x => x[1] != null)
  if (known.length < 2) return null
  return (
    <Part
      title={
        <>
          <Explain k="unusual">Signals</Explain>, 0 to 100, over the last 30 days
        </>
      }
      aside={
        <ChartTable
          label={`${name}: signals, 0 to 100, over the last 30 days`}
          head={['Day', 'Signals']}
          rows={trend.map(([d, v]) => [d, v == null ? null : Math.round(v)])}
          phone={phone}
          flat
        />
      }
    >
      <Spark v={trend.map(p => p[1])} w="fill" h={64} variant="trend" label={`${name}: signals, 30 days`} />
      <div className="mt-1 flex justify-between font-mono text-2xs text-fg3" aria-hidden>
        <span>{shortDate(trend[0][0])}</span>
        <span>{shortDate(trend[trend.length - 1][0])}</span>
      </div>
    </Part>
  )
}

/* onsets filled, on the line; strikes and the rest on the row above */
function Track({ events, through }: { events: Event[]; through: string }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const t0 = Date.parse('2018-01-01T00:00Z'),
    t1 = Date.parse((through || new Date().toISOString().slice(0, 10)) + 'T00:00Z')
  const X = (d: string) => 6 + ((Date.parse(d + 'T00:00Z') - t0) / Math.max(1, t1 - t0)) * Math.max(1, w - 12)
  const years = Array.from({ length: new Date(t1).getUTCFullYear() - 2017 }, (_, i) => 2018 + i)
  return (
    <>
      <div ref={ref} className="relative h-[54px]" role="img" aria-label={`${events.length} events since 2018`}>
        {w > 0 && (
          <>
            <i className="absolute inset-x-0 top-[30px] h-px bg-line2" />
            {years.map(y => (
              <span
                key={y}
                className="absolute top-[38px] -translate-x-1/2 font-mono text-2xs text-fg3 first-of-type:translate-x-0"
                style={{ left: X(`${y}-01-01`) }}
              >
                {w < 360 ? `’${String(y).slice(2)}` : y}
              </span>
            ))}
            {events.map((e, i) => (
              <i
                key={i}
                title={`${dayYear(e.date)}: ${e.text}`}
                className="absolute h-[9px] w-[9px] -translate-x-1/2 rounded-full border-[1.5px] border-happened"
                style={{
                  left: X(e.date),
                  top: big(e.kind) ? 26 : 12,
                  background: big(e.kind) ? 'var(--happened)' : 'var(--s1)',
                }}
              />
            ))}
          </>
        )}
      </div>
      <p className="mt-1 flex flex-wrap gap-x-4 text-2xs text-fg3">
        <span className="inline-flex items-center gap-2">
          <i className="h-2 w-2 rounded-full bg-happened" />
          war onset, on the line
        </span>
        <span className="inline-flex items-center gap-2">
          <i className="h-2 w-2 rounded-full border-[1.5px] border-happened" />
          strikes and the rest, above
        </span>
      </p>
    </>
  )
}
