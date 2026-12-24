/* Sirens in Israel (Tzeva Adom, which relays the Home Front Command) and air-raid alerts in Ukraine (alerts.in.ua). */
import type { Item, LonLat, Raid, Reading, Siren } from './types.ts'
import { at, iso, list, plain, when } from './util.ts'

/* Tzeva Adom's threat numbers, only the ones its own history bears out (24 Dec 2026); any other is shown as an alert, never guessed */
export const THREAT: Record<number, string> = {
  0: 'Rocket sirens',
  2: 'Infiltration alert',
  3: 'Earthquake alert',
  5: 'Drone sirens',
}
export type Cities = Record<string, [en: string, lat: number, lon: number]>
export function cities(body: { cities?: Record<string, { en?: string; lat?: number; lng?: number }> }): Cities {
  const out: Cities = {}
  for (const [he, c] of Object.entries(body?.cities ?? {}))
    if (c.lat && c.lng) out[he] = [plain(c.en, 60) || he, c.lat, c.lng]
  if (Object.keys(out).length < 500) throw new Error('the list of towns is short')
  return out
}

type Alert = { time?: number; cities?: string[]; threat?: number; isDrill?: boolean; notificationId?: string }
function siren(a: Alert, known: Cities): Siren | undefined {
  if (!a || a.isDrill || typeof a.time !== 'number' || !Array.isArray(a.cities) || !a.cities.length) return undefined
  const places = a.cities.map(c => {
    const k = known[c]
    return k ? { n: k[0], ll: at(k[2], k[1]) } : { n: plain(c, 60) }
  })
  const ll = places.flatMap(p => (p.ll ? [p.ll] : []))
  const mid: LonLat | undefined = ll.length
    ? at(ll.reduce((s, p) => s + p[0], 0) / ll.length, ll.reduce((s, p) => s + p[1], 0) / ll.length)
    : undefined
  /* the same alert comes by the stream, the check and the history: its minute, threat and first town name it in all three */
  const id = `tz-${Math.floor(a.time / 60)}-${a.threat ?? 'x'}-${[...a.cities].sort()[0]}`
  return { id, t: iso(a.time * 1000), threat: THREAT[a.threat ?? -1] ?? 'Alert', places, ll: mid }
}
export const SIREN_MS = 10 * 60_000 // how long a siren counts as sounding now
export function sirens(alerts: Alert[], known: Cities, now: number): Reading<Siren[]> {
  const all = alerts.flatMap(a => siren(a, known) ?? [])
  const items: Item[] = all.map(s => ({
    id: s.id,
    feed: 'sirens',
    kind: 'siren',
    t: s.t,
    title: `${s.threat}: ${list(s.places.map(p => p.n))}`,
    src: 'Home Front Command, by Tzeva Adom',
    url: 'https://www.tzevaadom.co.il/en/',
    ll: s.ll,
    th: 'israel',
    cc: 'IL',
    sev: 3,
  }))
  return { at: now, part: all.filter(s => now - Date.parse(s.t) < SIREN_MS), items }
}
export const history = (groups: { alerts?: Alert[] }[]): Alert[] => {
  if (!Array.isArray(groups)) throw new Error('no history')
  return groups.flatMap(g => g.alerts ?? [])
}
/* one message of the stream: an alert, or something else the collector ignores */
export function streamed(text: string): Alert[] {
  try {
    const m = JSON.parse(text) as { type?: string; data?: Alert }
    return m?.type === 'ALERT' && m.data ? [m.data] : []
  } catch {
    return []
  }
}

/* the middle of each oblast, by its name: the alert's own location_oblast_uid is the district's number, not the oblast's, for
   anything smaller than an oblast (Synelnykove came as 48, its oblast is 9) */
const OBLAST: Record<string, [en: string, lat: number, lon: number]> = {
  'Хмельницька область': ['Khmelnytskyi Oblast', 49.42, 27.0],
  'Вінницька область': ['Vinnytsia Oblast', 49.0, 28.6],
  'Рівненська область': ['Rivne Oblast', 51.0, 26.3],
  'Волинська область': ['Volyn Oblast', 51.0, 25.0],
  'Дніпропетровська область': ['Dnipropetrovsk Oblast', 48.4, 34.8],
  'Житомирська область': ['Zhytomyr Oblast', 50.5, 28.5],
  'Закарпатська область': ['Zakarpattia Oblast', 48.4, 23.3],
  'Запорізька область': ['Zaporizhzhia Oblast', 47.3, 35.7],
  'Івано-Франківська область': ['Ivano-Frankivsk Oblast', 48.7, 24.6],
  'Київська область': ['Kyiv Oblast', 50.2, 30.4],
  'Кіровоградська область': ['Kirovohrad Oblast', 48.5, 32.1],
  'Луганська область': ['Luhansk Oblast', 49.0, 39.0],
  'Миколаївська область': ['Mykolaiv Oblast', 47.4, 32.0],
  'Одеська область': ['Odesa Oblast', 46.8, 30.3],
  'Полтавська область': ['Poltava Oblast', 49.6, 33.8],
  'Сумська область': ['Sumy Oblast', 51.0, 34.0],
  'Тернопільська область': ['Ternopil Oblast', 49.4, 25.6],
  'Харківська область': ['Kharkiv Oblast', 49.6, 36.5],
  'Херсонська область': ['Kherson Oblast', 46.6, 33.5],
  'Черкаська область': ['Cherkasy Oblast', 49.2, 31.3],
  'Чернігівська область': ['Chernihiv Oblast', 51.3, 32.0],
  'Чернівецька область': ['Chernivtsi Oblast', 48.3, 26.0],
  'Львівська область': ['Lviv Oblast', 49.7, 24.0],
  'Донецька область': ['Donetsk Oblast', 48.0, 37.7],
  'Автономна Республіка Крим': ['Crimea', 45.3, 34.2],
  'м. Севастополь': ['Sevastopol', 44.6, 33.5],
  'м. Київ': ['Kyiv', 50.45, 30.52],
}
const KIND: Record<string, string> = {
  air_raid: 'Air raid',
  artillery_shelling: 'Shelling',
  urban_fights: 'Street fighting',
  chemical: 'Chemical alert',
  nuclear: 'Nuclear alert',
}
type UaAlert = {
  id?: number
  location_title?: string
  location_title_en?: string
  location_type?: string
  started_at?: string
  alert_type?: string
  location_oblast?: string
}
export const STANDING_MS = 48 * 3600_000 // an alert this old (Luhansk since April 2022, Crimea since December 2022) is a state, not news
export function raids(body: { alerts?: UaAlert[]; meta?: { last_updated_at?: string } }, now: number): Reading<Raid[]> {
  if (!Array.isArray(body?.alerts)) throw new Error('no alerts list')
  const by = new Map<string, Raid>()
  for (const a of body.alerts) {
    const t = when(a.started_at)
    if (!a.location_oblast || t === undefined || !a.alert_type) continue
    const o = OBLAST[a.location_oblast],
      kind = KIND[a.alert_type] ?? 'Alert',
      /* Towns at the front have been under one alert for months. They stand apart, or a new alert next door would hide behind them */
      standing = now - t > STANDING_MS,
      key = `${(o?.[0] ?? plain(a.location_oblast, 60)).replace(/ Oblast$/, '')}-${a.alert_type}${standing ? '-standing' : ''}`,
      whole = a.location_type === 'oblast'
    const r = by.get(key) ?? {
      id: key,
      n: o?.[0] ?? plain(a.location_oblast, 60),
      ll: o ? at(o[2], o[1]) : undefined,
      whole: false,
      places: [],
      kind,
      since: iso(t),
      standing,
    }
    r.whole ||= whole
    if (!whole) {
      const p = plain(a.location_title_en ?? a.location_title, 60)
        .replace(/ raion$/, ' district')
        .replace(/ terytorialna hromada$/, ' community')
      if (!r.places.includes(p)) r.places.push(p)
    }
    if (iso(t) < r.since) r.since = iso(t)
    by.set(key, r)
  }
  const upd = body.meta?.last_updated_at?.replace(/^(\d{4})\/(\d\d)\/(\d\d) (\d\d:\d\d:\d\d) \+0000$/, '$1-$2-$3T$4Z')
  const air = [...by.values()].filter(r => r.kind === 'Air raid')
  return {
    at: when(upd) ?? now,
    part: [...by.values()].sort((a, b) => b.since.localeCompare(a.since)),
    counts: [
      { key: 'raids.oblasts', v: new Set(air.map(r => r.n)).size, how: 'mean' },
      { key: 'raids.fresh', v: air.filter(r => !r.standing).length, how: 'mean' },
    ],
  }
}
/* what changed between two readings: the alerts that began, and the ones that ended */
export function raidNews(was: Raid[], is: Raid[]): { began: Item[]; ended: string[] } {
  const id = (r: Raid) => `ua-${r.id}-${r.since}`
  const before = new Set(was.map(r => r.id)),
    after = new Set(is.map(r => r.id))
  return {
    began: is
      .filter(r => !before.has(r.id) && !r.standing)
      .map(r => ({
        id: id(r),
        feed: 'raids',
        kind: 'raid',
        t: r.since,
        title: `${r.kind} alert: ${r.n}${r.whole ? '' : ` (${list(r.places)})`}`,
        src: 'alerts.in.ua',
        url: 'https://alerts.in.ua/en',
        ll: r.ll,
        th: 'ukraine',
        cc: 'UA',
        sev: 2,
      })),
    /* one that grew old moves to the standing ones; it did not end */
    ended: was.filter(r => !after.has(r.id) && !after.has(`${r.id}-standing`)).map(id),
  }
}
