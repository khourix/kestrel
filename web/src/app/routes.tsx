/* One table of routes (KESTREL_SPEC.md 7.1). App.tsx asks it, per kind of route, for the title, the Escape target, whether
   World's map shows, whether the route is a dossier or a page, which theatre the board marks, and the view itself, where
   these used to be seven chains of route checks. A new kind of place is one new row here. */
import { lazy, type ReactNode } from 'react'
import { TheatreView } from '../place/theatre'
import { SitePage } from '../place/site'
import { LanePage } from '../place/lane'
import { NotFound } from '../pages/notfound'
import type { Brief, CountryIndex, LiveMap, PlacesFile, Route } from '../data/data'
import { NAME } from '../data/brand'
import { placesWords, standsOn, TAB_WORD, type ListName, type Under } from './address'
import { onePlace } from './pairs'

const SignalsView = lazy(() => import('../pages/signals').then(m => ({ default: m.SignalsView })))
const RecordView = lazy(() => import('../pages/record').then(m => ({ default: m.RecordView })))
const GroundView = lazy(() => import('../pages/groundpage').then(m => ({ default: m.GroundView })))
const GlossaryView = lazy(() => import('../pages/glossarypage').then(m => ({ default: m.GlossaryView })))
const PlacesView = lazy(() => import('../pages/places').then(m => ({ default: m.PlacesView })))
const CountryPage = lazy(() => import('../place/country').then(m => ({ default: m.CountryPage })))

/* "Iran, Sites": a place's name with the section its address opens at */
const withTab = (kind: 'theatre' | 'country', name: string, tab?: string) =>
  `${name}${tab && tab !== 'now' ? `, ${TAB_WORD[kind][tab] || tab}` : ''} · ${NAME}`

/* what a row may read: the run, the live map once it is there, and the country list once it is asked for */
export type RouteData = {
  brief: Brief
  live?: LiveMap
  countries?: CountryIndex
  places?: PlacesFile
  opened?: string // the name of the open signal or mark, once its file is there
}
export type ViewProps = Omit<RouteData, 'opened'> & {
  go: (r: Route, replace?: boolean) => void
  phone: boolean
  open?: string // the signal in the drawer over this page
}
type Layout = 'world' | 'dossier' | 'page' | 'wall'
/* a value, or one worked out from the route (a country is a dossier, the country list a page) */
type Per<R, T> = T | ((r: R) => T)

export type RouteSpec<R extends Route> = {
  /* world: World itself (the home and the map address); dossier: a pane beside World's map; page: full width; wall: its own screen */
  layout: Per<R, Layout>
  map: Per<R, boolean> // World's map stays mounted behind
  live: boolean // asks for map/live.json at once, not after the board has painted
  watch: boolean // a picked day (?d=) and the map layers (?l=) belong to it
  nav: Per<R, Route['v']> // the item of the rail and the bottom bar that is lit
  title: (r: R, d: RouteData) => string // "Iran, Ground · Kestrel"
  /* one level up: where the Back arrow and Escape go when the page was opened by a link, not from another page (from.ts); null
     does nothing */
  back: (r: R, d: RouteData) => Route | null
  mark: (r: R, d: RouteData) => string | null // the theatre the board marks
  key: (r: R) => string // a new key cross-fades the view; the same key keeps it (a theatre's tabs)
  view: (r: R, p: ViewProps) => ReactNode
}
type Table = { [K in Route['v']]: RouteSpec<Extract<Route, { v: K }>> }

/* a site's theatre and name: the live map's for a watched site, places.json's for one no run watches */
const siteRow = (id: string, d: RouteData) => d.places?.places.find(p => p.k === 's' && p.id === id)
const baseTheatre = (id: string, d: RouteData) =>
  d.live?.bases.find(b => b.id === id)?.theatres[0] ?? siteRow(id, d)?.in?.[0] ?? null
const page = (word: string) => () => `${word} · ${NAME}`
const toWorld = (): Route => ({ v: 'brief' })
const none = () => null
const same = (r: Route) => JSON.stringify(r)

export const ROUTES: Table = {
  brief: {
    layout: 'world',
    map: true,
    live: false,
    watch: true,
    nav: 'brief',
    title: () => NAME,
    back: none,
    mark: none,
    key: same,
    view: () => null,
  },
  map: {
    layout: 'world',
    map: true,
    live: true,
    watch: true,
    nav: 'brief',
    title: page('Map'),
    back: toWorld,
    mark: none,
    key: same,
    view: () => null,
  },
  theatre: {
    layout: 'dossier',
    map: true,
    live: false,
    watch: true,
    nav: 'brief',
    title: (r, d) =>
      withTab(
        'theatre',
        (d.brief.theatres.find(t => t.id === r.id) ?? d.brief.newer?.find(t => t.id === r.id))?.name || r.id,
        r.tab,
      ),
    back: toWorld,
    mark: r => r.id,
    key: r => 'theatre/' + r.id,
    view: (r, p) => (
      <TheatreView
        key={r.id}
        id={r.id}
        tab={r.tab}
        wire={r.wire}
        of={r.of}
        brief={p.brief}
        live={p.live}
        go={p.go}
        phone={p.phone}
      />
    ),
  },
  site: {
    layout: 'dossier',
    map: true,
    live: true,
    watch: true,
    nav: 'brief',
    title: (r, d) =>
      `${(d.live?.bases.find(b => b.id === r.id)?.name || siteRow(r.id, d)?.n || 'Site').split(',')[0]} · ${NAME}`,
    /* a site goes back to the sites of its theatre */
    back: (r, d) => {
      const th = baseTheatre(r.id, d)
      return th ? { v: 'theatre', id: th, tab: 'ground' } : { v: 'brief' }
    },
    mark: (r, d) => baseTheatre(r.id, d),
    key: r => 'site/' + r.id,
    view: (r, p) => <SitePage key={r.id} id={r.id} brief={p.brief} live={p.live} go={p.go} phone={p.phone} />,
  },
  /* a sea lane (KESTREL_SPEC.md 8.6): one page, the map fitted to its shape; up from it is the list of lanes */
  lane: {
    layout: 'dossier',
    map: true,
    live: false,
    watch: true,
    nav: 'brief',
    title: (r, d) => `${d.places?.places.find(p => p.k === 'l' && p.id === r.id)?.n || 'Sea lane'} · ${NAME}`,
    back: () => ({ v: 'places', q: { kind: 'lane' } }),
    mark: (r, d) => d.places?.places.find(p => p.k === 'l' && p.id === r.id)?.in?.[0] ?? null,
    key: r => 'lane/' + r.id,
    view: (r, p) => <LanePage key={r.id} id={r.id} go={p.go} phone={p.phone} />,
  },
  /* every place on one list, its filters in the address (KESTREL_SPEC.md 8.2) */
  places: {
    layout: 'page',
    map: false,
    live: false,
    watch: false,
    nav: 'places',
    title: r => `Places${r.q ? ': ' + placesWords(r.q) : ''} · ${NAME}`,
    back: toWorld,
    mark: none,
    key: () => 'places',
    view: (r, p) => <PlacesView q={r.q} go={p.go} phone={p.phone} />,
  },
  signals: {
    layout: 'page',
    map: false,
    live: false,
    watch: false,
    nav: 'signals',
    title: page('Signals'),
    back: toWorld,
    mark: none,
    key: () => 'signals',
    view: (r, p) => (
      <SignalsView
        th={r.th}
        by={r.by}
        place={r.place}
        group={r.group}
        show={r.show}
        open={p.open}
        brief={p.brief}
        go={p.go}
        phone={p.phone}
      />
    ),
  },
  /* a signal opens in World's panel or in a drawer over another page (inPanel); App draws both, so only the title is its own */
  signal: {
    layout: 'page',
    map: false,
    live: false,
    watch: false,
    nav: 'signals',
    title: (_, d) => `${d.opened ?? 'Signal'} · ${NAME}`,
    back: r => pageOf(r),
    mark: none,
    key: () => 'signals',
    view: () => null,
  },
  /* a mark of the globe and one of World's lists, in the same panel, each over the place it stands on; App draws them too */
  mark: {
    layout: 'dossier',
    map: true,
    live: true,
    watch: true,
    nav: 'brief',
    title: (_, d) => `${d.opened ?? 'On the map'} · ${NAME}`,
    back: r => pageOf(r),
    mark: none,
    key: same,
    view: () => null,
  },
  list: {
    layout: 'dossier',
    map: true,
    live: true,
    watch: true,
    nav: 'brief',
    title: r => `${LIST_TITLE[r.list]} · ${NAME}`,
    back: r => pageOf(r),
    mark: none,
    key: same,
    view: () => null,
  },
  ground: {
    layout: 'page',
    map: false,
    live: true,
    watch: false,
    nav: 'ground',
    title: page('Satellite'),
    back: toWorld,
    mark: none,
    key: () => 'ground',
    view: (_, p) => <GroundView brief={p.brief} live={p.live} go={p.go} phone={p.phone} />,
  },
  record: {
    layout: 'page',
    map: false,
    live: false,
    watch: false,
    nav: 'record',
    title: page('Record'),
    back: toWorld,
    mark: none,
    key: () => 'record',
    view: (_, p) => <RecordView brief={p.brief} go={p.go} phone={p.phone} />,
  },
  glossary: {
    layout: 'page',
    map: false,
    live: false,
    watch: false,
    nav: 'glossary',
    title: page('Guide'),
    back: toWorld,
    mark: none,
    key: () => 'glossary',
    view: (r, p) => <GlossaryView go={p.go} term={r.term} brief={p.brief} phone={p.phone} />,
  },
  wall: {
    layout: 'wall',
    map: true,
    live: false,
    watch: false,
    nav: 'wall',
    title: page('Wall'),
    back: toWorld,
    mark: none,
    key: same,
    view: () => null,
  },
  /* a country opens as a dossier beside World's map, fitted to its box (KESTREL_SPEC.md 7.2); the list is Places */
  country: {
    layout: 'dossier',
    map: true,
    live: false,
    watch: true,
    nav: 'brief',
    title: (r, d) =>
      withTab('country', d.countries?.countries.find(c => c.id === r.id)?.name || r.id.toUpperCase(), r.tab),
    back: toWorld,
    mark: none,
    key: r => 'country/' + r.id,
    view: (r, p) => <CountryPage key={r.id} id={r.id} tab={r.tab} go={p.go} live={p.live} phone={p.phone} />,
  },
  notfound: {
    layout: 'page',
    map: false,
    live: false,
    watch: false,
    nav: 'notfound',
    title: page('Not found'),
    back: toWorld,
    mark: none,
    key: same,
    view: (r, p) => <NotFound kind={r.kind} id={r.id} go={p.go} phone={p.phone} />,
  },
}

/* the row of a route, typed to it, and the parts of it that may depend on the route */
export const spec = <R extends Route>(r: R) => ROUTES[r.v] as unknown as RouteSpec<R>
const per = <R, T>(v: Per<R, T>, r: R): T => (typeof v === 'function' ? (v as (r: R) => T)(r) : v)
export const layoutOf = (r: Route) => per(spec(r).layout, r)
export const mapOf = (r: Route) => per(spec(r).map, r)
export const navOf = (r: Route) => per(spec(r).nav, r)

export const LIST_TITLE: Record<ListName, string> = {
  tripwires: 'Tripwires',
  sites: 'Sites that look different',
  signals: 'Signals far from usual',
  ships: 'Reports from ships',
  health: 'Data health',
}

/* what is opened on top of a page: a signal, a mark of the globe or one of World's lists */
type Over = Extract<Route, { v: 'signal' | 'mark' | 'list' }>
const isOver = (r: Route): r is Over => r.v === 'signal' || r.v === 'mark' || r.v === 'list'
/* the page that is drawn for a route: its own, or for what is opened on a page that page. A signal opened by a link has none, and
   goes with the page it belongs to: its country's signals, its sea lane, or Signals. The map on its own has no room for one, so there
   it is World's. */
export const pageOf = (r: Route): Exclude<Route, Over> => {
  if (r.v === 'mark' || r.v === 'list') return r.over ?? { v: 'brief' }
  if (r.v !== 'signal') return r
  if (r.over && !isOver(r.over)) return r.over.v === 'map' ? { v: 'brief' } : r.over
  const pl = r.id.includes('.') ? r.id.slice(r.id.indexOf('.') + 1) : ''
  const at: Route = !pl
    ? { v: 'signals' }
    : pl.length === 3
      ? { v: 'country', id: pl, tab: 'signals' }
      : { v: 'lane', id: pl }
  return onePlace(at) as Exclude<Route, Over>
}
/* the place a mark or a list stands on when it is opened over a page: World, which has no name of its own, over any page that is no
   place in World's panel */
export const placeUnder = (r: Route): Under | undefined => (standsOn(r) && r.v !== 'brief' ? r : undefined)
/* World's right panel holds a mark, a list, and a signal opened on World or on a page in that panel; on any other page a signal is a
   drawer */
export const inPanel = (r: Route) => {
  if (r.v !== 'signal') return isOver(r)
  const under = pageOf(r)
  return under.v === 'brief' || layoutOf(under) === 'dossier'
}
/* which page a route draws, so that the same one is not drawn anew */
export const keyOf = (r: Route) =>
  !inPanel(r)
    ? spec(pageOf(r)).key(pageOf(r))
    : r.v === 'list'
      ? `list/${r.list}/${r.at?.join() ?? ''}`
      : `${r.v}/${'id' in r ? r.id : ''}`
