/* The parts the Places list falls into for the order it is in, for the buttons that jump down it on a phone (components/vlist.tsx).
   No DOM here (tests/sections.test.ts). */
import type { PlaceRow } from './data'

export type Section = { label: string; at: number; n: number }
/* level sorts Critical, Elevated, Watch, Steady, none */
export const LEVEL_RANK: Record<string, number> = { Critical: 0, Elevated: 1, Watch: 2, Normal: 3 }
/* each step alone, highest first, for the buttons that jump to it */
const COUNTRY_STEP = ['Critical', 'Elevated', 'Watch', 'Steady']
const THEATRE_STEP = ['Flaring up', 'Warning', 'Watch', 'Steady']
const BOTH_STEP = ['Flaring up, Critical', 'Warning, Elevated', 'Watch', 'Steady']
const NOW_PART: Record<string, string> = { war: 'War', strikes: 'Strikes', tension: 'Tension' }
const KIND_PART: Record<PlaceRow['k'], string> = { t: 'Theatres', c: 'Countries', l: 'Sea lanes', s: 'Sites' }
const SEES_PART: Record<string, string> = {
  poor: 'Sees little',
  unknown: 'Not known',
  fair: 'Sees fairly',
  good: 'Sees well',
}
const plain = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '')

/* the parts an order makes, with where each starts: a letter by name, a step by level, and so on. An order with no such parts (a
   figure, the theatres) has none. */
export function sectionsOf(sorted: PlaceRow[], col: string, kind: string): Section[] {
  const steps = kind === 'country' ? COUNTRY_STEP : kind === 'theatre' ? THEATRE_STEP : BOTH_STEP
  const part: Record<string, (p: PlaceRow) => string> = {
    name: p => {
      const c = plain(p.n)[0]?.toUpperCase() || '#'
      return c >= 'A' && c <= 'Z' ? c : '#'
    },
    level: p => (p.lv ? steps[LEVEL_RANK[p.lv]] : 'No step'),
    now: p => (p.now && NOW_PART[p.now]) || 'None of these',
    kind: p => KIND_PART[p.k],
    sees: p => SEES_PART[p.se || 'unknown'],
  }
  const f = part[col]
  const out: Section[] = []
  if (f)
    sorted.forEach((p, i) => {
      const label = f(p),
        had = out.find(s => s.label === label)
      if (had) had.n++
      else out.push({ label, at: i, n: 1 })
    })
  return out
}
