/* Aircraft: military positions (adsb.lol, adsb.fi), GPS accuracy near the hubs (adsb.lol), the whole sky (OpenSky). */
import type { Aircraft, Count, Hub, Item, Reading, Skies } from './types.ts'
import { T, at, countryAt, iso, num, theatreAt } from './util.ts'

type Raw = Record<string, unknown>
const CLASS = Object.entries(T.classes as Record<string, string[]>)
const HEX = T.hex as [number, number, string][]
const CALLS = T.calls as [string, string][]

/* the same rules as kestrel/osint.py classify, hex_country and call_operator, on the same tables */
export function classify(a: Raw): string {
  const t = String(a.t ?? '')
  for (const [k, types] of CLASS) if (types.includes(t)) return k
  return a.category === 'A7' || /^H\d+$/.test(t) || t === 'V22' ? 'heli' : 'other'
}
export function hexCountry(hex: string): string {
  const n = parseInt(hex, 16)
  return HEX.find(([lo, hi]) => lo <= n && n <= hi)?.[2] ?? ''
}
export function operator(call: string): string {
  const c = call.trim().toUpperCase()
  return (
    CALLS.find(
      ([p]) => c.startsWith(p) && (c.length === p.length || /\d/.test(c[p.length]!) || T.callAny.includes(p)),
    )?.[1] ?? ''
  )
}

export function military(body: { ac?: Raw[]; now?: number }, now: number): Reading<Aircraft[]> {
  if (!Array.isArray(body?.ac)) throw new Error('no aircraft list')
  const part: Aircraft[] = [],
    items: Item[] = [],
    n: Record<string, number> = {}
  for (const t of T.boxes) n[t[0] as string] = 0
  for (const a of body.ac) {
    const lat = num(a.lat),
      lon = num(a.lon)
    if (lat === undefined || lon === undefined || a.t === 'TWR') continue
    const hex = String(a.hex ?? ''),
      call = String(a.flight ?? '').trim(),
      ct = hexCountry(hex),
      sq = String(a.squawk ?? '')
    const known = (T.squawks as Record<string, string[]>)[sq]
    const emergency = !!known || (typeof a.emergency === 'string' && a.emergency !== 'none')
    const x: Aircraft = { ll: at(lon, lat), call, class: classify(a), hex, emergency }
    const th = theatreAt(lat, lon),
      type = String(a.t ?? ''),
      op = operator(call) || (ct && a.dbFlags === 1 ? `${ct} armed forces` : ''),
      alt = num(a.alt_baro),
      gs = num(a.gs),
      trk = num(a.track)
    if (type) x.t = type
    const d = (T.types as Record<string, string>)[type]
    if (d) x.d = d
    if (a.r) x.r = String(a.r)
    if (th) x.th = th
    if (op) x.o = op
    if (ct) x.ct = ct
    if (a.alt_baro === 'ground') x.alt = 0
    else if (alt !== undefined) x.alt = Math.round(alt)
    if (gs !== undefined) x.gs = Math.round(gs)
    if (trk !== undefined) x.trk = Math.round(trk)
    if (sq) x.sq = sq
    part.push(x)
    if (th) n[th] = (n[th] ?? 0) + 1
    if (known)
      items.push({
        id: `sq-${hex}-${sq}-${iso(now).slice(0, 10)}`,
        feed: 'mil',
        kind: 'aircraft',
        t: iso(now),
        title: `${d ?? (type || 'Military aircraft')}${call ? `, call sign ${call},` : ''} signals ${sq}: ${known[0]!.toLowerCase()}`,
        src: 'adsb.lol',
        ll: x.ll,
        th,
        sev: 2,
      })
  }
  const counts: Count[] = Object.entries(n).map(([t, v]) => ({ key: `mil.${t}`, v, how: 'mean' }))
  return { at: now, part, items, counts }
}

/* GPS accuracy near one hub: the share of aircraft whose own position report says it is poor (nac_p under 8, as extras.parse_nav) */
export function hub(
  body: { ac?: Raw[] },
  h: { id: string; th: string; lat: number; lon: number; r: number },
  now: number,
): Reading<Hub> {
  if (!Array.isArray(body?.ac)) throw new Error('no aircraft list')
  let n = 0,
    bad = 0
  for (const a of body.ac) {
    const nac = num(a.nac_p)
    if (num(a.lat) === undefined || nac === undefined || a.alt_baro === 'ground') continue
    n++
    if (nac < 8) bad++
  }
  const counts: Count[] = [{ key: `hub.${h.id}.n`, v: n, how: 'mean' }]
  if (n >= 10) counts.push({ key: `hub.${h.id}.bad`, v: Math.round((1000 * bad) / n) / 10, how: 'mean' })
  return { at: now, part: { id: h.id, th: h.th, ll: at(h.lon, h.lat), r: h.r, n, bad, t: iso(now) }, counts }
}

/* every aircraft in the air that OpenSky hears, counted by the country under it and by theatre box */
export function skies(body: { time?: number; states?: unknown[][] }): Reading<Skies> {
  if (!Array.isArray(body?.states) || !body.time) throw new Error('no states')
  const cc: Record<string, number> = {},
    th: Record<string, number> = {}
  for (const t of T.boxes) th[t[0] as string] = 0
  let all = 0
  for (const s of body.states) {
    const lon = num(s[5]),
      lat = num(s[6]),
      seen = num(s[3]) ?? 0
    if (s[8] === true || lon === undefined || lat === undefined || body.time - seen > 120) continue
    all++
    const c = countryAt(lat, lon)
    if (c) cc[c] = (cc[c] ?? 0) + 1
    for (const [t, la0, la1, lo0, lo1] of T.boxes as [string, number, number, number, number][])
      if (la0 <= lat && lat <= la1 && lo0 <= lon && lon <= lo1) th[t]!++
  }
  if (all < 500) throw new Error(`only ${all} aircraft in the whole sky`) // a half answer must not read as empty skies
  return {
    at: body.time * 1000,
    part: { t: iso(body.time * 1000), all, cc, th },
    counts: Object.entries(th).map(([t, v]) => ({ key: `skies.${t}`, v, how: 'mean' })),
  }
}
