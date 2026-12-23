/* The pages before and after the open one in World's right panel, in the order of the list it belongs to: the buttons in the panel's head
   and ↑ ↓ both go by this. A theatre and a country follow the list on the left as it is shown, a site its theatre's sites, a sea lane
   the lanes by name, and a signal the list it was opened from (walk.ts). Rules only; tests/steps.test.ts. */
import type { PlaceRow, Route } from '../data/data'
import { COUNTRY_ORDER, findsPlace, type CountryOrder } from '../data/list'
import { countryOf } from './pairs'

export type Steps = { what: string; list: Route[]; at: number }
type Lists = {
  /* the list on the left, its order and what is typed in it */
  side: 'theatres' | 'countries'
  theatres: string[]
  by: CountryOrder
  find: string
  places: PlaceRow[]
  /* the watched sites of the open site's theatre */
  sites: string[]
  /* the signals of the list the open one came from */
  walk: string[]
}

/* the countries as World's list shows them */
export const countriesIn = (places: PlaceRow[], by: CountryOrder, find: string) =>
  places.filter(p => p.k === 'c' && findsPlace(p, find)).sort(COUNTRY_ORDER[by])

export function stepsOf(r: Route, l: Lists): Steps | null {
  const among = (what: string, ids: string[], here: string, to: (id: string) => Route): Steps | null => {
    const at = ids.indexOf(here)
    return at < 0 || ids.length < 2 ? null : { what, list: ids.map(to), at }
  }
  const country = (id: string, find: string) =>
    among(
      'country',
      countriesIn(l.places, l.by, find).map(p => p.id),
      id,
      id => ({ v: 'country', id }),
    )
  if (r.v === 'theatre') {
    const twin = l.side === 'countries' ? countryOf(r.id) : undefined
    return (twin && country(twin, l.find)) || among('theatre', l.theatres, r.id, id => ({ v: 'theatre', id }))
  }
  /* one that the list does not hold, found by the search or on a map, goes through all of them */
  if (r.v === 'country') return (l.side === 'countries' && country(r.id, l.find)) || country(r.id, '')
  if (r.v === 'site') return among('site', l.sites, r.id, id => ({ v: 'site', id }))
  if (r.v === 'lane')
    return among(
      'sea lane',
      l.places
        .filter(p => p.k === 'l')
        .sort((a, b) => a.n.localeCompare(b.n))
        .map(p => p.id),
      r.id,
      id => ({ v: 'lane', id }),
    )
  if (r.v === 'signal') return among('signal', l.walk, r.id, id => ({ v: 'signal', id }))
  return null
}
