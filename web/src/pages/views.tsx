/* What the place dossiers and the pages share (the theatre dossier moved to place/theatre.tsx in K7, KESTREL_SPEC.md 7.3): a feed
   item's route, the level and z marks, the breadcrumbs, the tile frame and a tripwire's record line. */
import type { ReactNode } from 'react'
import type { Brief, FeedItem, Route, Tell } from '../data/data'

export const toRoute = (to: FeedItem['to']): Route =>
  to.view === 'theatre' && to.id
    ? { v: 'theatre', id: to.id, tab: to.tab }
    : to.view === 'base' && to.id
      ? { v: 'site', id: to.id }
      : to.view === 'country' && to.id
        ? { v: 'country', id: to.id }
        : to.view === 'lane' && to.id
          ? { v: 'lane', id: to.id }
          : to.view === 'guide'
            ? { v: 'glossary' }
            : { v: 'brief' }

/* where an item of What changed opens: a tripwire its theatre at that tripwire, an official alert and a report from one ship the page of
   their own (data/marks.ts names them the same way), and anything else the place it is about */
export const feedRoute = (f: FeedItem, brief: Brief): Route => {
  const to = toRoute(f.to)
  const alert = f.kind === 'alert' && /^alert-\d{4}-\d\d-\d\d-(.+)$/.exec(f.id ?? '')?.[1],
    report = f.kind === 'attack' && / as incident (\d+)$/.exec(f.detail)?.[1]
  if (alert) return { v: 'mark', id: `alert:${alert}` }
  if (report) return { v: 'mark', id: `ship:ukmto-${f.date.slice(0, 4)}-${report}` }
  if (f.kind !== 'tell' || to.v !== 'theatre') return to
  const wire = Object.entries(brief.replay?.tripwires ?? {}).find(([, name]) => name === f.title)?.[0]
  return wire ? { v: 'theatre', id: to.id, wire } : to
}

/* How unusual a signal reads, as a mark (the end of a sparkline); its number stays ink. The app's z already points the way that
   warns (dashboard.py: a fall in airliners is a rise here), so a minus is unusual on the calm side: grey, however far. */
export const zMark = (z: number | null | undefined) =>
  z == null ? 'var(--fg3)' : z >= 3 ? 'var(--z3)' : z >= 2 ? 'var(--z2)' : 'var(--fg2)'
export const zWord = (z: number) =>
  z >= 3 ? 'strong' : z >= 2 ? 'unusual' : z <= -2 ? 'far from usual, on the calm side' : 'in its usual range'
/* "Physical, Satellite": a signal's group and what in it, once when the two are the same word */
export const kindOf = (s: { group: string; sub?: string | null }) =>
  [s.group, s.sub].filter((x, i, a) => x && a.indexOf(x) === i).join(' · ')

/* the tile frame of the Overview and the tabs */
/* empty: a module with no data folds to one line, its title and why (audit U8), instead of a tile of blank space */
export function Tile({
  title,
  aside,
  children,
  className = '',
  foot,
  empty,
}: {
  title?: ReactNode
  aside?: ReactNode
  children?: ReactNode
  className?: string
  foot?: ReactNode
  empty?: ReactNode
}) {
  if (empty)
    return (
      <section
        className={`flex min-w-0 shrink-0 flex-wrap items-baseline gap-x-3 gap-y-0.5 rounded-r3 border border-line px-4 py-2 ${className.replace(/\b(h-full|flex-1|min-h-\S+)\b/g, '')}`}
      >
        <h2 className="cardhead shrink-0">{title}</h2>
        <p className="min-w-0 text-2xs leading-snug text-fg3">{empty}</p>
      </section>
    )
  return (
    <section className={`flex min-w-0 flex-col rounded-r3 border border-line bg-s2 px-4 pb-2 pt-2 ${className}`}>
      {(title || aside) && (
        /* the aside (a count, a pager) wraps its words beside the title first, and goes under the title only when even its pager
           does not fit there, never over the next tile */
        <div className="mb-1 flex min-w-0 flex-wrap items-baseline justify-between gap-x-3">
          <h2 className="cardhead shrink-0">{title}</h2>
          {aside && (
            <span className="ml-auto min-w-min flex-[1_1_0%] text-right text-2xs leading-snug text-fg3 [text-wrap:balance]">
              {aside}
            </span>
          )}
        </div>
      )}
      {children}
      {foot && <div className="mt-auto flex items-center justify-between gap-3 pt-2 text-2xs text-fg3">{foot}</div>}
    </section>
  )
}
const year = (d?: string) => (d ? d.slice(0, 4) : '')
export function recordLine(x: Tell): string {
  /* K9: a rolled-up tripwire reads its places' own record */
  if (x.placeRecord) {
    const p = x.placeRecord
    if (!p.episodes) return `Has not fired at its places since the record began${p.first ? ` in ${year(p.first)}` : ''}`
    return `Fired ${p.episodes} ${p.episodes === 1 ? 'time' : 'times'} at its places since ${year(p.first!)}, ${p.hits ?? 0} followed by an event`
  }
  const r = x.record
  if (!r || r.episodes == null) return 'New, no record yet'
  /* the record is summed over every theatre the rule was replayed on (tells.py), so the row says so */
  const where = r.theatres ? ` across ${r.theatres} ${r.theatres === 1 ? 'theatre' : 'theatres'}` : ''
  if (!r.episodes) return `Has not fired${where} since the record began${r.first ? ` in ${year(r.first)}` : ''}`
  const box = x.recordOf === 'box' ? " (the theatre rule's record; its places have none yet)" : ''
  return `Fired ${r.episodes} ${r.episodes === 1 ? 'time' : 'times'}${where} since ${year(r.first)}, ${r.hits ?? 0} followed by an event${box}`
}
