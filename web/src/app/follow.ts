import { useEffect, useMemo, useRef, useSyncExternalStore } from 'react'
import {
  short,
  levelWord,
  boardTheatres,
  theatreWord,
  warnWhy,
  shortDate,
  parseGen,
  usePlaces,
  NOW_WORD,
  type Brief,
  type Level,
  type PlacesFile,
  type Route,
} from '../data/data'
import { NAME } from '../data/brand'
import { theatreOf } from './pairs'

/* Following a theatre: the theatres a reader pins sit at the top of the board. The list, and whether to notify, are kept in this
   browser only ("ww-follow", "ww-notify"); with storage blocked they last this visit. Settings' Clear removes both.

   Notifications: only in a desktop browser while a Kestrel tab is open. There is no server, no push and no service worker, so a
   closed page cannot notify, and phones (Android Chrome needs a service worker, iOS home-screen apps notify only through push)
   cannot either: there the switch is off and says why. When newer data arrives during the visit (brief.json is fetched again
   every 10 minutes, also in a background tab), each followed theatre is compared with the data this tab saw before: one
   notification when its level rises to Watch or above, and one when a tripwire turns on there (lit now, not lit in the data
   before; one that stays lit is not sent again). The first data of a visit is only the starting point, never notified. Each
   event is noted in "ww-notified", read and written just before it is shown, so two open tabs or a reload never send it twice. */

const FOLLOW = 'ww-follow',
  NOTIFY = 'ww-notify',
  SENT = 'ww-notified'
const read = <T>(k: string, fallback: T, ok: (x: any) => boolean): T => {
  try {
    const x = JSON.parse(localStorage.getItem(k) || 'null')
    return ok(x) ? x : fallback
  } catch {
    return fallback
  }
}
const write = (k: string, v: unknown) => {
  try {
    localStorage.setItem(k, JSON.stringify(v))
  } catch {
    /* private mode: this visit only */
  }
}

/* Any place can be followed (KESTREL_SPEC.md 8.12): an entry is kind and id, "c:irq", "t:iran", "l:hormuz" or "s:al_udeid".
   The list keeps its key; an entry from before K7 is a bare theatre id and reads as "t:<id>", so an old list keeps working. A country
   that shares its theatre's page is followed as the theatre (pairs.ts), so "c:irn" from an older list reads as "t:iran". */
export type PlaceKind = 'c' | 't' | 'l' | 's'
export const followKey = (k: PlaceKind, id: string) => `${k}:${id}`
export const normKey = (x: string) => {
  const t = x.startsWith('c:') ? theatreOf(x.slice(2)) : /^[tls]:/.test(x) ? null : x
  return t ? `t:${t}` : x
}
export const parseKey = (x: string): { k: PlaceKind; id: string } => {
  const n = normKey(x)
  return { k: n[0] as PlaceKind, id: n.slice(2) }
}
export const keyRoute = (x: string): Route | null => {
  const { k, id } = parseKey(x)
  return k === 't'
    ? { v: 'theatre', id }
    : k === 'c'
      ? { v: 'country', id }
      : k === 's'
        ? { v: 'site', id }
        : { v: 'lane', id }
}
const uniq = (xs: string[]) => [...new Set(xs.map(normKey))]

/* failed: this browser refused to show a notification during this visit (the switch is then off and says so) */
type State = { ids: string[]; notify: boolean; asked: boolean; failed: boolean }
let state: State = {
  ids: uniq(read<string[]>(FOLLOW, [], x => Array.isArray(x) && x.every(i => typeof i === 'string'))),
  notify: read<boolean>(NOTIFY, false, x => typeof x === 'boolean'),
  asked: false,
  failed: false,
}
state.asked = (() => {
  try {
    return localStorage.getItem(NOTIFY) != null
  } catch {
    return false
  }
})()
const subs = new Set<() => void>()
const emit = () => subs.forEach(f => f())
const subscribe = (f: () => void) => {
  subs.add(f)
  return () => {
    subs.delete(f)
  }
}

/* keys: every followed place; ids: the followed theatres' ids, which the board pins. has and toggle take a key or a bare theatre id */
export function useFollow() {
  const s = useSyncExternalStore(subscribe, () => state)
  /* read here and not when the list was loaded: which places share a page comes with the brief */
  const keys = useMemo(() => uniq(s.ids), [s.ids])
  return {
    keys,
    ids: keys.filter(k => k.startsWith('t:')).map(k => k.slice(2)),
    notify: s.notify,
    failed: s.failed,
    has: (id: string) => keys.includes(normKey(id)),
    toggle: (id: string, name?: string) => {
      const k = normKey(id),
        now = uniq(state.ids),
        on = !now.includes(k)
      state = { ...state, ids: on ? [...now, k] : now.filter(x => x !== k) }
      write(FOLLOW, state.ids)
      emit()
      /* the first follow of this browser offers the notify switch once */
      if (on && !state.asked) {
        state = { ...state, asked: true }
        emit()
        dispatchEvent(new CustomEvent('ww-followed', { detail: { id, name } }))
      }
    },
    setNotify: (b: boolean) => {
      state = { ...state, notify: b, asked: true, failed: b ? false : state.failed }
      write(NOTIFY, b)
      emit()
    },
  }
}
/* Settings' Clear: forget the follows held for this visit too (storage may have refused them) */
export function forgetFollows() {
  state = { ids: [], notify: false, asked: false, failed: false }
  emit()
}
/* a notification the browser would not show: the switch goes off and says so */
function failed() {
  state = { ...state, notify: false, failed: true }
  write(NOTIFY, false)
  emit()
}

/* what the browser allows: 'unsupported' (no Notification API), 'phone' (a touch device with no hover: a page there cannot notify
   without a service worker or push, which Kestrel does not have), or the permission */
export type Permission = 'unsupported' | 'phone' | 'default' | 'granted' | 'denied'
const phone = () => {
  try {
    return matchMedia('(hover: none) and (pointer: coarse)').matches
  } catch {
    return false
  }
}
export const permission = (): Permission =>
  typeof window === 'undefined' || !('Notification' in window) || typeof Notification !== 'function'
    ? 'unsupported'
    : phone()
      ? 'phone'
      : (Notification.permission as Permission)
/* asked only from a click on the switch, never on load */
export async function askPermission(): Promise<Permission> {
  const p = permission()
  if (p === 'unsupported' || p === 'phone') return p
  try {
    return (await Notification.requestPermission()) as Permission
  } catch {
    return permission()
  }
}
export const WHERE = `Works in desktop browsers while ${NAME} is open in a tab.`
export const permissionLine = (p: Permission, fail = false) =>
  fail
    ? 'This browser would not show a notification from the page, so this is off. Following still pins the theatre to the top of the board.'
    : p === 'phone'
      ? 'Phones do not let a page notify unless it runs in the background, so this is off here.'
      : p === 'unsupported'
        ? 'This browser cannot show notifications, so following only pins the theatre to the top of the board.'
        : p === 'denied'
          ? `Notifications are blocked for ${NAME} in this browser. Allow them in the site settings of the browser, then switch this on again.`
          : null

/* ---------------------------------------------------------------- the events between two data runs */
const RANK: Record<Level, number> = { Normal: 0, Watch: 1, Elevated: 2, Critical: 3 }
export type Alert = { key: string; to: Route; title: string; body: string }
export function alerts(prev: Brief, next: Brief, follow: string[]): Alert[] {
  const out: Alert[] = []
  /* only data newer than the data before; the same run or an older one (a cached copy) is never compared */
  if (!(parseGen(next.generated).getTime() > parseGen(prev.generated).getTime())) return out
  const at = parseGen(next.generated),
    run = `${shortDate(next.generated.slice(0, 10))}, ${at.toISOString().slice(11, 16)} UTC`
  const before = new Map(boardTheatres(prev).map(t => [t.id, t])),
    names = next.replay?.tripwires ?? {}
  for (const t of boardTheatres(next)) {
    if (!follow.includes(t.id)) continue
    const p = before.get(t.id),
      name = short(t.name),
      why = t.warning ? warnWhy(t.warning) : null
    /* a theatre of several countries has no level of its own; following one of its countries tells of that country's */
    if (p?.level && t.level && RANK[t.level] >= 1 && RANK[t.level] > RANK[p.level] && t.levelFrom === p.levelFrom)
      out.push({
        key: `level|${t.id}|${t.level}|${next.generated}`,
        to: { v: 'theatre', id: t.id },
        title: t.levelFrom === 'warning' ? `${name}: ${theatreWord(t)}` : `${name} is at ${t.level}`,
        body: `${name} rose from ${theatreWord(p)} to ${theatreWord(t)}${why ? ` (${why.toLowerCase()})` : ''} in the ${NAME} run of ${run}.`,
      })
    /* a tripwire that turned on: lit now and not lit in the data before (tellsLit, by tripwire id); older data has no ids */
    if (!p || !Array.isArray(p.tellsLit) || !Array.isArray(t.tellsLit)) continue
    for (const id of t.tellsLit) {
      if (p.tellsLit.includes(id)) continue
      out.push({
        key: `tell|${t.id}|${id}|${next.generated}`,
        to: { v: 'theatre', id: t.id },
        title: `Tripwire lit on ${name}`,
        body: `${names[id] || id} turned on for ${name} in the ${NAME} run of ${run}.`,
      })
    }
  }
  return out
}

/* The events of followed places other than theatres, and what is happening in any followed place (KESTREL_SPEC.md 8.12),
   from places.json between two runs: a country's level rising to Watch or above (only once levels are shown, so only where both
   runs carry one), Now changing, and a tripwire turning on (more on than before; places.json counts them, it does not name them).
   A theatre's level and tripwires come from the brief, as before. A country followed through the theatre it shares its page with
   tells of its danger and its own tripwires; the pair's one Now is told once, as the theatre's. */
export function placeAlerts(prev: PlacesFile, next: PlacesFile, follow: string[]): Alert[] {
  const out: Alert[] = []
  if (!(parseGen(next.generated).getTime() > parseGen(prev.generated).getTime())) return out
  const at = parseGen(next.generated),
    run = `${shortDate(next.generated.slice(0, 10))}, ${at.toISOString().slice(11, 16)} UTC`
  const want = new Set(follow.map(normKey)),
    before = new Map(prev.places.map(p => [followKey(p.k, p.id), p]))
  for (const r of next.places) {
    const k = followKey(r.k, r.id),
      p = before.get(k),
      to = keyRoute(k)
    if (!want.has(normKey(k)) || !p || !to) continue
    const name = short(r.n),
      shared = normKey(k) !== k
    if (r.k !== 't' && r.lv && p.lv && RANK[r.lv] >= 1 && RANK[r.lv] > RANK[p.lv])
      out.push({
        key: `level|${k}|${r.lv}|${next.generated}`,
        to,
        title: `${name}: standing danger ${levelWord(r.lv).toLowerCase()}`,
        body: `${name}'s standing danger rose from ${levelWord(p.lv)} to ${levelWord(r.lv)} in the ${NAME} run of ${run}.`,
      })
    if (!shared && r.now !== undefined && p.now !== undefined && (r.now || null) !== (p.now || null))
      out.push({
        key: `now|${k}|${r.now || 'none'}|${next.generated}`,
        to,
        title: r.now ? `${name}: ${NOW_WORD[r.now]}` : `${name}: no longer ${NOW_WORD[p.now!].toLowerCase()}`,
        body: r.now
          ? `What is happening in ${name} is now ${NOW_WORD[r.now].toLowerCase()}${p.now ? `, was ${NOW_WORD[p.now].toLowerCase()}` : ''}, in the ${NAME} run of ${run}.`
          : `${name} is no longer marked ${NOW_WORD[p.now!].toLowerCase()} in the ${NAME} run of ${run}.`,
      })
    if (r.k !== 't' && r.tw != null && p.tw != null && r.tw > p.tw)
      out.push({
        key: `tell|${k}|${r.tw}|${next.generated}`,
        to,
        title: `Tripwire on in ${name}`,
        body: `${r.tw - p.tw === 1 ? 'A tripwire' : `${r.tw - p.tw} tripwires`} turned on in ${name} in the ${NAME} run of ${run}.`,
      })
  }
  return out
}

/* Watches the brief while the app is open. Never on the first data of the visit, never for an event already sent. */
export function useNotifier(brief: Brief, go: (r: Route) => void) {
  const { keys, ids, notify } = useFollow()
  const goRef = useRef(go)
  goRef.current = go
  const on = notify && keys.length > 0
  useWatch(brief, on, (prev, next) => alerts(prev, next, ids), goRef)
  /* places.json is asked for only while a place is followed and notifying is on, and polled as the brief is */
  const places = usePlaces(on, on).data
  useWatch(places, on, (prev, next) => placeAlerts(prev, next, keys), goRef)
}

/* one source (the brief or places.json): never on the first data of the visit, never for an event already sent */
function useWatch<D extends { generated: string }>(
  data: D | undefined,
  on: boolean,
  find: (prev: D, next: D) => Alert[],
  goRef: { current: (r: Route) => void },
) {
  const last = useRef<D | null>(null)
  useEffect(() => {
    if (!data) return
    const prev = last.current
    if (prev && !(parseGen(data.generated).getTime() > parseGen(prev.generated).getTime())) return // not newer: keep the old base
    last.current = data
    if (!prev || !on || permission() !== 'granted') return
    const list = find(prev, data)
    if (list.length) deliver(list, goRef)
  }, [data])
}

function deliver(list: Alert[], goRef: { current: (r: Route) => void }) {
  const run = () => {
    for (const a of list) {
      /* read and write the sent keys just before showing, so a second tab that got the same data finds this one's mark */
      const sent = read<string[]>(SENT, [], x => Array.isArray(x))
      if (sent.includes(a.key)) continue
      write(SENT, [...sent, a.key].slice(-300))
      try {
        const n = new Notification(a.title, {
          body: a.body,
          tag: a.key,
          icon: new URL('apple-touch-icon.png', document.baseURI).href,
        })
        n.onclick = () => {
          try {
            window.focus()
          } catch {
            /* the browser decides */
          }
          goRef.current(a.to)
          n.close()
        }
      } catch {
        failed()
        return
      } // the browser would not show it from a page: off, and the switch says so
    }
  }
  /* two tabs can get the same run at the same moment: a lock shared by the site's tabs lets one check and mark at a time */
  const locks = (navigator as Navigator & { locks?: { request: (n: string, f: () => void) => Promise<unknown> } }).locks
  if (locks) locks.request('ww-notified', run).catch(run)
  else run()
}
