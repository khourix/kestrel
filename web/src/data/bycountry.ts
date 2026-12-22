/* Signals by country (signals/countries.json, contract.country_signals): every signal scored in a country today, and each country's
   five groups over the last 30 days. One file, so the page reads none of the 250 country files. No DOM here (tests/bycountry.test.ts). */
import type { Buildup, Group, Signal } from './data'

export type CountrySignals = {
  generated: string
  dates: string[]
  families: { id: string; label: string; group: Group }[]
  countries: {
    id: string
    name: string
    groups: Partial<Record<Group, (number | null)[]>>
    /* a family's place in families, how far from usual in the warning direction, and 1 when it counts in the country's reading */
    signals: [number, number, 0 | 1][]
  }[]
}
export type SignalRow = Omit<Signal, 'group'> & { group: Group | null; place?: string }

/* the list's rows, one for each signal of each country, at the signal's own address (/signal/fires.irq/) */
export const countrySignalRows = (f: CountrySignals): SignalRow[] =>
  f.countries.flatMap(c =>
    c.signals.map(([k, z, scored]) => ({
      id: `${f.families[k].id}.${c.id}`,
      label: f.families[k].label,
      group: f.families[k].group,
      sub: scored ? '' : 'context number',
      theatre: c.id,
      z,
      status: 'ok',
      stale: '',
      last: '',
      lagging: false,
      kind: 'daily',
      why: '',
      url: '',
      event: null,
      spark: [],
      place: c.name,
    })),
  )

/* the countries furthest from their usual today: the most strong signals on either side, as everywhere in the app; between equals,
   the most on the warning side, then the highest one */
export function mostUnusual(f: CountrySignals, n: number): string[] {
  const of = (c: CountrySignals['countries'][number]) => {
    const zs = c.signals.map(s => s[1])
    return [zs.filter(z => Math.abs(z) >= 3).length, zs.filter(z => z >= 3).length, Math.max(...zs)]
  }
  return f.countries
    .map(c => [c.id, ...of(c)] as [string, number, number, number])
    .sort((a, b) => b[1] - a[1] || b[2] - a[2] || b[3] - a[3] || a[0].localeCompare(b[0]))
    .slice(0, n)
    .map(x => x[0])
}

/* the rows of the build-up chart for these countries. With `dates`, they are set on those days instead, so a country can stand beside
   the theatres, whose history is longer; a day it does not have stays empty */
export function countryBuildup(f: CountrySignals, ids: string[], dates = f.dates): Buildup['theatres'] {
  const at = dates.map(d => f.dates.indexOf(d))
  return ids.flatMap(id => {
    const c = f.countries.find(x => x.id === id)
    if (!c) return []
    const groups = Object.fromEntries(
      Object.entries(c.groups).map(([g, h]) => [g, at.map(i => (i < 0 ? null : (h[i] ?? null)))]),
    )
    return [{ id, name: c.name, groups }]
  })
}
