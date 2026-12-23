/* One place, one page (makeover step 4). Thirteen theatres carry their own country's name: Iran the theatre and Iran the country are
   one place, so they share one page, at the theatre's address. The engine says which (kestrel/theatres.py, pairs) and the brief
   carries them, so they are known before anything is drawn. No DOM here (tests/pairs.test.ts). */
import type { Route } from './address'

type Row = { id: string; country?: string }
let country: Record<string, string> = {}
let theatre: Record<string, string> = {}
export function setPairs(b: { theatres?: Row[]; newer?: Row[] }) {
  const rows = [...(b.theatres ?? []), ...(b.newer ?? [])].filter(t => t.country)
  country = Object.fromEntries(rows.map(t => [t.id, t.country!]))
  theatre = Object.fromEntries(rows.map(t => [t.country!, t.id]))
}
/* the country a theatre shares its page with, and the theatre a country does */
export const countryOf = (t: string): string | undefined => country[t]
export const theatreOf = (c: string): string | undefined => theatre[c]

/* The page a route opens: a country that shares its page opens at its theatre, at the same section. At Signals, which holds both the
   signals read around the country and those of the country alone, it opens at the country's own. */
export const onePlace = (r: Route): Route => {
  const t = r.v === 'country' ? theatre[r.id] : undefined
  if (!t || r.v !== 'country') return r
  return {
    v: 'theatre',
    id: t,
    ...(r.tab ? { tab: r.tab } : {}),
    ...(r.tab === 'signals' ? { of: 'country' as const } : {}),
    ...(r.full ? { full: true } : {}),
  }
}
