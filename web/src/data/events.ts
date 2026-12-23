/* What changed, one row to an event (tests/events.test.ts). The feed keeps an item for every way an event was noticed: a base that
   emptied is a radar pass, a tripwire at the base and the theatre's tripwire. The items of one event carry one group and are one row,
   led by the one that says most. So are the ships attacked in one sea on one day, a day's heat, a tripwire that went off in several
   theatres on one day, and the same advice for several. No drawing and no page here. */
import { feedDetail, hazardWord, isKey, parseGen, type Brief, type FeedItem } from './data'

export type EventRow = {
  id: string
  day: string
  /* the item that says most about it; it decides the row's sign and where the row opens */
  lead: FeedItem
  items: FeedItem[]
  key: boolean
}
const dayOf = (f: FeedItem) => f.date.slice(0, 10)
/* "4 ships attacked", "19 unusual fires, one near …": an item that counts begins with its number */
const count = (f: FeedItem) => Number(/^\d+(?= )/.exec(f.title)?.[0] ?? 1)
const total = (items: FeedItem[]) => items.reduce((n, f) => n + count(f), 0)

const bucket = (f: FeedItem, i: number): string => {
  if (f.group) return f.group
  if (f.kind === 'attack') return `attack ${dayOf(f)} ${f.to.id}`
  if (f.kind === 'fire') return `fire ${dayOf(f)}`
  if (f.kind === 'tell' || f.kind === 'official') return `${f.kind} ${dayOf(f)} ${f.title}`
  return f.id ?? `${f.kind} ${i}`
}
/* newest day first; within a day the order is the feed's own (contract.FEED_ORDER) */
export function eventRows(feed: FeedItem[]): EventRow[] {
  const by = new Map<string, FeedItem[]>()
  feed.forEach((f, i) => {
    const k = bucket(f, i)
    by.set(k, [...(by.get(k) ?? []), f])
  })
  return [...by]
    .map(([id, items]) => {
      const lead = items.find(f => f.id === id) ?? items[0]
      return { id, day: dayOf(lead), lead, items, key: items.some(isKey) }
    })
    .sort((a, b) => b.day.localeCompare(a.day))
}

/* how many events each theatre had on one day: the rows its own list has for it */
export function eventsOn(feed: FeedItem[], day: string): Map<string, number> {
  const by = new Map<string, FeedItem[]>()
  for (const f of feed)
    if (f.theatre && f.kind !== 'method' && dayOf(f) === day) by.set(f.theatre, [...(by.get(f.theatre) ?? []), f])
  return new Map([...by].map(([t, items]) => [t, eventRows(items).length]))
}

/* the days a list shows, each with its rows; today is always there, since "nothing yet" is worth saying */
export function byDay(rows: EventRow[], today: string): [string, EventRow[]][] {
  const days = new Map<string, EventRow[]>([[today, []]])
  for (const r of rows) days.set(r.day, [...(days.get(r.day) ?? []), r])
  return [...days].sort((a, b) => b[0].localeCompare(a[0]))
}

/* "Ukraine, Iran, Yemen and 5 more" */
export function some(names: string[], show = 3): string {
  const xs = [...new Set(names.filter(Boolean))]
  if (xs.length <= 1) return xs[0] ?? ''
  const cut = xs.length > show + 1 ? [...xs.slice(0, show), `${xs.length - show} more`] : xs
  return `${cut.slice(0, -1).join(', ')} and ${cut[cut.length - 1]}`
}
const cap = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s)
const line = (...parts: (string | false | undefined)[]) =>
  parts
    .filter((p): p is string => !!p)
    .map(p => cap(p.replace(/\.$/, '')))
    .join('. ')
/* a tripwire's own record, from its line: "An event followed 14 of 358 past firings" */
const record = (items: FeedItem[]) =>
  items
    .map(f =>
      feedDetail(f.detail)
        .replace(/^Tripwire\.?\s*/, '')
        .replace(/ at its places$/, ''),
    )
    .find(Boolean)

/* a row in words: what happened, then where, who says so and what it set off. name: a theatre's short name; here: the page is the
   theatre's own, which need not be named again */
export function eventWords(
  { lead: f, items }: EventRow,
  name: (theatre: string) => string,
  here = false,
): { title: string; sub: string } {
  const theatres = here ? '' : some(items.map(x => name(x.theatre)))
  const also = items.filter(x => x !== f)
  const wire =
    also.some(x => x.kind === 'tell' || (x.kind === 'place' && x.detail.includes('Tripwires'))) &&
    'It set off a tripwire'
  switch (f.kind) {
    case 'attack': {
      const n = total(items.filter(x => x.kind === 'attack'))
      return {
        title: n === 1 ? 'Ship attacked' : `${n} ships attacked`,
        sub: line(f.where, 'Reported to the UK Navy', wire),
      }
    }
    case 'base': {
      const [site, state] = f.title.split(/: (.*)/)
      return { title: site, sub: line(state, wire) }
    }
    case 'fire': {
      const n = total(items),
        most = [...items].sort((a, b) => count(b) - count(a))
      return {
        title: n === 1 ? 'Unusual heat in one place' : `Unusual heat in ${n} places`,
        sub: line(here ? '' : some(most.map(x => name(x.theatre))), 'NASA VIIRS'),
      }
    }
    case 'tell':
      return { title: f.title, sub: line(theatres, record(items)) }
    case 'official':
    case 'level':
      return { title: f.title, sub: line(theatres, feedDetail(f.detail)) }
    case 'alert': {
      /* "M 4.7 - 62 km NW of Abra Pampa, Argentina" */
      const quake = /^M ([\d.]+) - (.+)$/.exec(f.title)
      if (quake) return { title: `Magnitude ${quake[1]} earthquake`, sub: line(quake[2], f.detail) }
      const at = f.where && !f.title.includes(f.where) ? ` in ${f.where}` : ''
      return { title: `${f.title}${at}`, sub: line(hazardWord(f), f.detail) }
    }
    case 'place':
      return { title: f.where ?? f.title, sub: line(f.where && f.title) }
    default: {
      const source = [...new Set(items.map(x => feedDetail(x.detail)))].join(', ')
      return { title: f.title, sub: line(f.where ?? theatres, source, wire) }
    }
  }
}

/* the 30 days the feed keeps, oldest first; the last is today */
export const last30 = (brief: Brief): string[] => {
  const end = parseGen(brief.generated).getTime()
  return Array.from({ length: 30 }, (_, i) => new Date(end - (29 - i) * 864e5).toISOString().slice(0, 10))
}
/* the start of a wave of alerts (contract.feed): an event of its own, which its tripwire repeats and a count of tripwires leaves out */
export const isWave = (f: FeedItem) => f.kind === 'tell' && f.title === 'Strike wave'
/* what the tiles and the timeline count: for each day, the ships attacked, the sites that changed, the tripwires that went off, the
   places with heat or the official alerts */
export type Counted = 'attack' | 'base' | 'tell' | 'fire' | 'alert'
export function perDay(feed: FeedItem[], kind: Counted, days: string[]): number[] {
  const n = new Map<string, number>(),
    counts = kind === 'attack' || kind === 'fire'
  for (const f of feed)
    if (f.kind === kind && !isWave(f)) n.set(dayOf(f), (n.get(dayOf(f)) ?? 0) + (counts ? count(f) : 1))
  return days.map(d => n.get(d) ?? 0)
}
/* the sum of the seven days that end at index i */
export const week = (counts: number[], i = counts.length - 1) =>
  counts.slice(Math.max(0, i - 6), i + 1).reduce((a, b) => a + b, 0)
