/* What changed, as rows: one event to a row (data/events.ts), its sign on the left and a site's latest picture on the right, in days with
   the newest first. Today, a theatre's page and the page of one kind draw their lists with it. */
import type { ReactNode } from 'react'
import { Ship } from 'lucide-react'
import type { EventRow } from '../data/events'
import { eventWords } from '../data/events'
import { asset, type Brief, type FeedItem, type LiveMap, type Route } from '../data/data'
import { feedKey } from '../app/since'
import { isWave } from '../app/replay'
import { feedRoute } from '../pages/views'
import { Glyph } from './glyph'
import { Lnk } from './ui'

type Go = (r: Route) => void
const KIND_WORD: Record<FeedItem['kind'], string> = {
  tell: 'Tripwire',
  base: 'Site',
  fire: 'Heat',
  official: 'Official',
  level: 'Level',
  alert: 'Official alert',
  attack: 'Ship attack',
  place: 'Place',
  method: 'Method',
}
/* a small sign for each kind, the same marks the timeline and the map use; an official alert has its hazard's (glyph.tsx) */
const SIGN: Record<FeedItem['kind'], ReactNode> = {
  tell: <i className="h-2 w-2 rounded-full bg-z2" />,
  base: <i className="h-2 w-2 rotate-45 bg-z3" />,
  fire: <i className="h-2 w-2 rounded-full border-[1.5px] border-z3" />,
  official: <i className="h-2 w-2.5 rounded-r1 border-[1.5px] border-fg2" />,
  level: <i className="h-2.5 w-2.5 rounded-r1 border-[1.5px] border-z2" />,
  alert: <Glyph kind="" size={14} />,
  attack: <Ship size={14} strokeWidth={1.8} className="text-happened" />,
  place: <i className="h-2 w-2 rounded-full border-[1.5px] border-fg2" />,
  method: <i className="h-2 w-2.5 rounded-r1 border-[1.5px] border-dashed border-fg2" />,
}

export function EventList({
  rows,
  brief,
  live,
  name,
  here = false,
  fresh,
  go,
}: {
  rows: EventRow[]
  brief: Brief
  /* for a site's picture */
  live?: LiveMap
  name: (theatre: string) => string
  /* on the page of one theatre, whose name need not be said again */
  here?: boolean
  /* the items that came since the last visit (app/since.ts) */
  fresh?: Set<string>
  go: Go
}) {
  return (
    <ul data-events className="grid grid-cols-[minmax(0,1fr)]">
      {rows.map(r => {
        const f = r.lead,
          { title, sub } = eventWords(r, name, here),
          isNew = !!fresh && r.items.some(x => fresh.has(feedKey(x))),
          thumb = f.kind === 'base' && live?.bases.find(b => b.id === f.to.id)?.thumb
        return (
          <li key={r.id} data-event={f.kind}>
            <Lnk
              to={feedRoute(f, brief)}
              go={go}
              className="group -mx-2 grid min-h-8 grid-cols-[16px_minmax(0,1fr)_auto] items-start gap-x-3 rounded-r2 px-2 py-1 transition-colors duration-hover hover:bg-s3 pointer-coarse:min-h-11"
            >
              <span className="grid h-5 place-items-center" aria-hidden>
                {f.kind === 'alert' ? <Glyph kind={f.hazard || ''} size={14} /> : (SIGN[f.kind] ?? SIGN.official)}
              </span>
              <span className="min-w-0">
                <span className="block text-xs leading-5 text-fg [text-wrap:pretty]">
                  <span className="sr-only">
                    {isNew ? 'New. ' : ''}
                    {isWave(f) ? 'Strike wave' : (KIND_WORD[f.kind] ?? 'Change')}:{' '}
                  </span>
                  {title}
                  {isNew && (
                    <i aria-hidden className="ml-2 inline-block h-1.5 w-1.5 -translate-y-px rounded-full bg-sel" />
                  )}
                </span>
                {sub && <span className="block text-2xs leading-snug text-fg3 group-hover:text-fg2">{sub}</span>}
              </span>
              {thumb && (
                <img
                  src={asset(thumb)}
                  alt=""
                  loading="lazy"
                  decoding="async"
                  className="my-0.5 h-10 w-[60px] rounded-r1 bg-s3 object-cover"
                  onError={e => e.currentTarget.remove()}
                />
              )}
            </Lnk>
          </li>
        )
      })}
    </ul>
  )
}

/* "Today", "Yesterday", "Mon 21 December" */
export function dayName(d: string, today: string): [string, string] {
  const n = Math.round((Date.parse(today + 'T12:00Z') - Date.parse(d + 'T12:00Z')) / 864e5),
    x = new Date(d + 'T12:00Z')
  const dm = x.toLocaleDateString('en-GB', { day: 'numeric', month: n > 1 ? 'long' : 'short', timeZone: 'UTC' })
  if (n === 0) return ['Today', dm]
  if (n === 1) return ['Yesterday', dm]
  return [`${x.toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' })} ${dm}`, '']
}
/* the same rows under the days they fell on; a day with none says so */
export function EventDays({
  days,
  today,
  none = 'nothing of note yet',
  ...list
}: { days: [string, EventRow[]][]; today: string; none?: string } & Omit<Parameters<typeof EventList>[0], 'rows'>) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-3">
      {days.map(([d, rows]) => {
        const [word, date] = dayName(d, today)
        return (
          <section key={d} data-day={d} aria-label={`${word}${date ? `, ${date}` : ''}`}>
            <h3 className="mb-1 text-xs font-medium leading-5 text-fg">
              {word}
              {(date || !rows.length) && (
                <span className="ml-2 text-2xs font-normal text-fg3">{rows.length ? date : none}</span>
              )}
            </h3>
            {rows.length > 0 && <EventList rows={rows} {...list} />}
          </section>
        )
      })}
    </div>
  )
}
