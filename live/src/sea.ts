/* Navy and coastguard ships, by name: the ais job (kestrel/aiswatch.py) keeps every ship heard in the last two days on the `ais`
   branch, and the collector asks aisstream for the ones it knows to be military or law enforcement. Whole seas would send
   hundreds of messages a second, and every message counts toward Cloudflare's daily limit. */
import type { Ship } from './types.ts'
import { T, at, iso, num, plain, theatreAt } from './util.ts'

export const STATE_URL = 'https://raw.githubusercontent.com/khourix/kestrel/ais/state.json'
export const MOST = 50 // aisstream's limit for one connection's list of ships
type Kept = { n?: string; t?: number; f?: string; dest?: string; sog?: number; la?: number; lo?: number; ts?: number }
const kind = (t: number) => (t === 35 ? 'Military ship (AIS)' : 'Law enforcement vessel (AIS)')

/* the ships to follow: navy before coastguard, each by when it was last heard */
export function follow(state: { ships?: Record<string, Kept> }): Ship[] {
  if (!state?.ships) throw new Error('no ships in the state file')
  return Object.entries(state.ships)
    .filter(([, s]) => (s.t === 35 || s.t === 55) && num(s.la) !== undefined && num(s.lo) !== undefined && s.ts)
    .sort(([, a], [, b]) => (a.t === b.t ? b.ts! - a.ts! : a.t! - b.t!))
    .slice(0, MOST)
    .map(([mmsi, s]) => ship(mmsi, s.n, s.t!, s.la!, s.lo!, s.ts! * 1000, s.sog, s.dest, s.f))
}
function ship(
  mmsi: string,
  name: string | undefined,
  t: number,
  lat: number,
  lon: number,
  ms: number,
  sog?: number,
  dest?: string,
  flag?: string,
): Ship {
  const x: Ship = { mmsi, ll: at(lon, lat), name: plain(name, 40) || mmsi, k: 'navy', g: kind(t), t: iso(ms) }
  const f = flag || (T.mid as Record<string, string>)[mmsi.slice(0, 3)],
    th = theatreAt(lat, lon)
  if (f) x.flag = f
  if (dest) x.dest = plain(dest, 40)
  if (sog !== undefined) x.spd = sog
  if (th) x.th = th
  return x
}
export const subscription = (key: string, ships: Ship[]) =>
  JSON.stringify({
    APIKey: key,
    BoundingBoxes: [
      [
        [-90, -180],
        [90, 180],
      ],
    ],
    FiltersShipMMSI: ships.map(s => s.mmsi),
    FilterMessageTypes: ['PositionReport'],
  })

type Msg = {
  MessageType?: string
  MetaData?: { MMSI?: number; latitude?: number; longitude?: number; time_utc?: string }
  Message?: { PositionReport?: { Sog?: number } }
}
/* one message of the stream onto the ship it is about; undefined when it moves nothing */
export function heard(text: string, ships: Map<string, Ship>, now: number): Ship | undefined {
  let m: Msg
  try {
    m = JSON.parse(text) as Msg
  } catch {
    return undefined
  }
  const d = m.MetaData,
    old = d?.MMSI ? ships.get(String(d.MMSI)) : undefined,
    lat = num(d?.latitude),
    lon = num(d?.longitude)
  if (
    m.MessageType !== 'PositionReport' ||
    !old ||
    lat === undefined ||
    lon === undefined ||
    Math.abs(lat) > 90 ||
    Math.abs(lon) > 180
  )
    return undefined
  const t = Date.parse((d!.time_utc ?? '').replace(/^(\S+) (\d\d:\d\d:\d\d)\S* \+0000 UTC$/, '$1T$2Z'))
  const x: Ship = { ...old, ll: at(lon, lat), t: iso(Number.isFinite(t) && t < now + 60_000 ? t : now) }
  const sog = num(m.Message?.PositionReport?.Sog)
  if (sog !== undefined && sog < 102) x.spd = sog // 102.3 means not available
  const th = theatreAt(lat, lon)
  if (th) x.th = th
  else delete x.th
  return x
}
