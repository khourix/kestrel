/* The rules of World's list (pages/board.tsx), kept apart from what draws it so that they can be tested alone (tests/list.test.ts):
   the order of the rows, the attacks against their usual and how both are said. */
import type { Brief, BriefTheatre, PlaceRow, WarningRow, WarnState } from './data'

type Counts = Pick<WarningRow, 'last4' | 'usual4'> | null | undefined
export type Order = 'status' | 'region'
export type CountryOrder = 'danger' | 'unusual' | 'name'

/* a theatre's state for the next four weeks; data from before the early warning gives the state its level stood for */
const STATE: Record<string, WarnState> = { Critical: 'flaring', Elevated: 'warning', Watch: 'watch' }
export const stateOf = (t: Pick<BriefTheatre, 'warning' | 'level'>): WarnState =>
  t.warning?.state ?? STATE[t.level ?? ''] ?? 'steady'
/* the rows that say more: taller, with the attacks under the name */
export const isTall = (s: WarnState) => s === 'flaring' || s === 'warning'

/* the attacks of the last four weeks counted over the usual four; null where none is usual or nothing is counted */
export const timesUsual = (c: Counts) => (c?.last4 != null && c.usual4 ? c.last4 / c.usual4 : null)
export const HIGH = 1.5 /* from here on the figure stands out */
export function timesWord(c: Counts): string {
  const r = timesUsual(c)
  if (r == null) return c?.last4 ? 'new' : '–'
  return `${r === 0 || r >= 9.95 ? Math.round(r) : r.toFixed(1)}×`
}
const many = (n: number) => `${n.toLocaleString('en-US')} ${n === 1 ? 'attack' : 'attacks'}`
/* "1,899 attacks, usually 221": the two counts behind the figure */
export function attacksLine(c: Counts): string | null {
  if (c?.last4 == null) return null
  if (!c.last4 && !c.usual4) return 'No attacks counted'
  return `${many(c.last4)}, usually ${c.usual4 ? c.usual4.toLocaleString('en-US') : 'none'}`
}

const RANK: Record<WarnState, number> = { flaring: 3, warning: 2, watch: 1, steady: 0 }
const NOW: Record<string, number> = { war: 3, strikes: 2, tension: 1 }
/* where none is usual, any attack is more times the usual than a number can say */
const jump = (t: BriefTheatre) => timesUsual(t.warning) ?? (t.warning?.last4 ? Infinity : -1)
const down = (a: number, b: number) => (a === b ? 0 : b - a)
/* the board's order: by state; inside Flaring up by the attacks against their usual, inside Warning and Watch by the chance, and
   inside Steady by what is happening now and then by the attacks counted */
export const byStatus = (a: BriefTheatre, b: BriefTheatre) => {
  const s = stateOf(a)
  return (
    RANK[stateOf(b)] - RANK[s] ||
    (s === 'flaring'
      ? down(jump(a), jump(b))
      : s === 'steady'
        ? (NOW[b.now ?? ''] ?? 0) - (NOW[a.now ?? ''] ?? 0) || (b.warning?.last4 ?? -1) - (a.warning?.last4 ?? -1)
        : (b.warning?.p ?? b.rollup ?? 0) - (a.warning?.p ?? a.rollup ?? 0)) ||
    (b.score ?? -1) - (a.score ?? -1) ||
    a.name.localeCompare(b.name)
  )
}

const name = (a: PlaceRow, b: PlaceRow) => a.n.localeCompare(b.n)
export const COUNTRY_ORDER: Record<CountryOrder, (a: PlaceRow, b: PlaceRow) => number> = {
  danger: (a, b) => (b.ch ?? -1) - (a.ch ?? -1) || (b.sc ?? -1) - (a.sc ?? -1) || name(a, b),
  unusual: (a, b) => (b.sc ?? -1) - (a.sc ?? -1) || name(a, b),
  name,
}
/* a word without its accents and case, as a reader types it */
const plain = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
/* does a country answer to what was typed: by its name, its short name or another spelling (places.json's a) */
export const findsPlace = (p: PlaceRow, q: string) => {
  const want = plain(q.trim())
  return !want || [p.n, p.s, ...(p.a ?? [])].some(x => x && plain(x).includes(want))
}
/* each region's watched theatres and its newer ones, in the list's own order */
export const byRegion = (brief: Pick<Brief, 'regions'>, sorted: BriefTheatre[]) =>
  brief.regions
    .map(r => ({ ...r, rows: sorted.filter(t => t.region === r.id || r.theatres.includes(t.id)) }))
    .filter(r => r.rows.length)
