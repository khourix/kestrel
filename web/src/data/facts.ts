/* The three facts every place leads with, in this order everywhere: what is happening now, what the next four weeks look like (a
   theatre's early warning), and its standing danger (a country's chance of a serious escalation within 30 days). A theatre has no
   danger of its own and a country no warning of its own, so each borrows the other's and says whose it is. No DOM here
   (tests/facts.test.ts). */
import type { ContextNumber, Level, MapBase, PlaceRow } from './data'

const RANK: Record<Level, number> = { Normal: 0, Watch: 1, Elevated: 2, Critical: 3 }
export const rank = (l?: Level | null) => (l ? RANK[l] : -1)

/* the theatre whose early warning speaks for a country: the highest of those it is a core member of */
export function nextFor(places: PlaceRow[], theatres: string[]): PlaceRow | null {
  const rows = places.filter(p => p.k === 't' && p.lv && theatres.includes(p.id))
  return rows.sort((a, b) => rank(b.lv) - rank(a.lv) || (b.wn?.p ?? 0) - (a.wn?.p ?? 0))[0] ?? null
}
/* the country whose danger speaks for a theatre: the most dangerous of its core members */
export function dangerFor(places: PlaceRow[], countries: string[]): PlaceRow | null {
  const rows = places.filter(p => p.k === 'c' && p.lv && countries.includes(p.id))
  return rows.sort((a, b) => (b.ch ?? 0) - (a.ch ?? 0) || rank(b.lv) - rank(a.lv))[0] ?? null
}
/* each country's early warning for the map: the highest among the theatres it is a core member of, by ISO3 (upper case) */
export function warningByCountry(
  outlines: { id: string; members: string[] }[],
  levelOf: (theatre: string) => Level | null | undefined,
): Record<string, number> {
  const out: Record<string, number> = {}
  for (const o of outlines) {
    const n = rank(levelOf(o.id))
    if (n > 0) for (const c of o.members) out[c] = Math.max(out[c] ?? 0, n)
  }
  return out
}

/* a theatre's watched sites in two parts: its own, listed under it on the Satellite page, and those it shares, which are listed
   under the theatre named first on them. Every page gives both, so no two pages give a theatre two different counts. */
export function siteCounts(bases: Pick<MapBase, 'theatres'>[], theatre: string, known: string[]) {
  const mine = bases.filter(b => b.theatres.includes(theatre))
  const own = mine.filter(b => ownerOf(b, known) === theatre).length
  return { own, shared: mine.length - own }
}
export const ownerOf = (b: Pick<MapBase, 'theatres'>, known: string[]) => b.theatres.find(t => known.includes(t))
export const siteWords = ({ own, shared }: { own: number; shared: number }) =>
  !shared ? String(own) : own ? `${own}, plus ${shared} shared` : `${shared} shared`

/* Two sources that count the same thing read as one figure: the first leads and the rest are folded under it, so a page never
   gives three numbers for one strait. */
const SAME: Record<string, string[]> = { hormuz_cross_iran: ['portwatch_hormuz'] }
export type Figure = ContextNumber & { also: ContextNumber[] }
export function figures(list: ContextNumber[]): Figure[] {
  const ids = new Set(list.map(x => x.id))
  const folded = new Set(Object.entries(SAME).flatMap(([lead, rest]) => (ids.has(lead) ? rest : [])))
  return list
    .filter(x => !folded.has(x.id))
    .map(x => ({ ...x, also: (SAME[x.id] ?? []).flatMap(id => list.filter(y => y.id === id)) }))
}
