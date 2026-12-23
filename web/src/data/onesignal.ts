/* One signal by its id, wherever it is kept: a theatre's or the world's in the signals index, a place's own (fires.irq, transits.suez) in
   that place's file. The drawer over the Signals page and the signal's page in World's panel both ask here. */
import {
  useCountry,
  useLane,
  usePlaces,
  useSignals,
  type CountryFile,
  type CountrySignal,
  type LaneFile,
  type LaneSignal,
  type Signal,
} from './data'

export type OneSignal =
  | { of: 'theatre'; s: Signal; all: Signal[] }
  | { of: 'country'; s: CountrySignal; c: CountryFile }
  | { of: 'lane'; s: LaneSignal; l: LaneFile }
type Asked = {
  found?: OneSignal
  /* its file was read and has no such signal */
  missing: boolean
  /* what could not be read, in words */
  failed: string | null
  error: unknown
  retry: () => void
}

/* "fires.irq" -> {family: 'fires', place: 'irq', kind: 'country'}; a place id of three letters is a country's code (section 4.3) */
export function placeSignalId(id: string) {
  const dot = id.indexOf('.')
  if (dot < 0) return null
  const family = id.slice(0, dot),
    place = id.slice(dot + 1)
  return { family, place, kind: place.length === 3 ? ('country' as const) : ('lane' as const) }
}

export function useOneSignal(id: string): Asked {
  const p = placeSignalId(id)
  const iq = useSignals(!p)
  /* a country or a lane by places.json's kind; the id's length (a country's code has three letters) only until it loads */
  const row = usePlaces(!!p).data?.places.find(r => r.id === p?.place && (r.k === 'c' || r.k === 'l'))
  const country = row ? row.k === 'c' : p?.kind === 'country'
  const cq = useCountry(p?.place ?? '', !!p && country),
    lq = useLane(p?.place ?? '', !!p && !country)
  const q = !p ? iq : country ? cq : lq
  const found = ((): OneSignal | undefined => {
    if (!p) {
      const s = iq.data?.signals.find(x => x.id === id)
      return s && { of: 'theatre', s, all: iq.data!.signals }
    }
    if (country) {
      const s = cq.data?.signals?.find(x => x.id === p.family)
      return s && { of: 'country', s, c: cq.data! }
    }
    const s = lq.data?.signals.find(x => x.id === p.family)
    return s && { of: 'lane', s, l: lq.data! }
  })()
  return {
    found,
    missing: !!q.data && !found,
    failed: q.isError && !q.data ? (!p ? 'the signals' : country ? 'the country' : 'the sea lane') : null,
    error: q.error,
    retry: () => void q.refetch(),
  }
}
/* its whole name, for the page's title: "Iraq: Fire detections" */
export const nameOf = (x: OneSignal) =>
  x.of === 'theatre' ? x.s.label : `${x.of === 'country' ? x.c.name : x.l.name}: ${x.s.label}`
