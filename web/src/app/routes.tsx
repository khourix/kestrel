/* One table of routes (KESTREL_SPEC.md 7.1). App.tsx asks it, per kind of route, for the title, the Escape target, whether
   World's map shows, whether the route is a dossier or a page, which theatre the board marks, and the view itself, where
   these used to be seven chains of route checks. A new kind of place is one new row here. */
import { lazy, type ReactNode } from 'react'
import { ProvisionalTheatre, TheatreView } from '../place/theatre'
import { SiteDossier } from '../place/site'
import { LaneDossier } from '../place/lane'
import { NotFound } from '../pages/notfound'
import type { Brief, CountryIndex, LiveMap, PlacesFile, Route } from '../data/data'
import { NAME } from '../data/brand'
import { placesWords } from './address'

const SignalsView = lazy(() => import('../pages/signals').then(m => ({ default: m.SignalsView })))
const RecordView = lazy(() => import('../pages/record').then(m => ({ default: m.RecordView })))
const GroundView = lazy(() => import('../pages/groundpage').then(m => ({ default: m.GroundView })))
const GlossaryView = lazy(() => import('../pages/glossarypage').then(m => ({ default: m.GlossaryView })))
const PlacesView = lazy(() => import('../pages/places').then(m => ({ default: m.PlacesView })))
const CountryDossier = lazy(() => import('../place/country').then(m => ({ default: m.CountryDossier })))

export const THEATRE_TABS = ['now', 'ground', 'signals', 'history']
export const TAB_WORD: Record<string, string> = { ground: 'Ground', signals: 'Signals', history: 'History' }
const COUNTRY_TAB_WORD: Record<string, string> = {
  signals: 'Signals',
  ground: 'Ground',
  history: 'History',
  context: 'Context',
}

/* what a row may read: the run, the live map once it is there, and the country list once it is asked for */
export type RouteData = {
  brief: Brief
  live?: LiveMap
  countries?: CountryIndex
  places?: PlacesFile
  signal?: string // the open signal's name, once its file is there
}
export type ViewProps = Omit<RouteData, 'signal'> & {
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
      `${(d.brief.theatres.find(t => t.id === r.id) ?? d.brief.newer?.find(t => t.id === r.id))?.name || r.id}${r.tab && r.tab !== 'now' ? `, ${TAB_WORD[r.tab] || r.tab}` : ''} · ${NAME}`,
    back: toWorld,
    mark: r => r.id,
    key: r => 'theatre/' + r.id,
    /* a theatre the run reads, or one of the provisional theatres places.json names (KESTREL_SPEC.md 8.4) */
    view: (r, p) =>
      p.brief.theatres.some(t => t.id === r.id) ? (
        <TheatreView
          key={r.id}
          id={r.id}
          tab={r.tab}
          wire={r.wire}
          brief={p.brief}
          live={p.live}
          go={p.go}
          phone={p.phone}
        />
      ) : (
        <ProvisionalTheatre key={r.id} id={r.id} brief={p.brief} go={p.go} phone={p.phone} />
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
    /* a site goes back to its theatre's Ground tab */
    back: (r, d) => {
      const th = baseTheatre(r.id, d)
      return th ? { v: 'theatre', id: th, tab: 'ground' } : { v: 'brief' }
    },
    mark: (r, d) => baseTheatre(r.id, d),
    key: r => 'site/' + r.id,
    view: (r, p) => <SiteDossier key={r.id} id={r.id} brief={p.brief} live={p.live} go={p.go} phone={p.phone} />,
  },
  /* a sea lane (KESTREL_SPEC.md 8.6): one page, the map fitted to its shape; up from it is the list of lanes */
  lane: {
    layout: 'dossier',
    map: true,
    live: false,
    watch: false,
    nav: 'brief',
    title: (r, d) => `${d.places?.places.find(p => p.k === 'l' && p.id === r.id)?.n || 'Sea lane'} · ${NAME}`,
    back: () => ({ v: 'places', q: { kind: 'lane' } }),
    mark: (r, d) => d.places?.places.find(p => p.k === 'l' && p.id === r.id)?.in?.[0] ?? null,
    key: same,
    view: (r, p) => <LaneDossier key={r.id} id={r.id} go={p.go} phone={p.phone} />,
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
  /* a signal is a drawer over another page (signaldrawer.tsx); App draws that page (pageOf), so only the title is its own */
  signal: {
    layout: 'page',
    map: false,
    live: false,
    watch: false,
    nav: 'signals',
    title: (_, d) => `${d.signal ?? 'Signal'} · ${NAME}`,
    back: r => pageOf(r),
    mark: none,
    key: () => 'signals',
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
    watch: false,
    nav: 'brief',
    title: (r, d) =>
      `${d.countries?.countries.find(c => c.id === r.id)?.name || r.id.toUpperCase()}${r.tab && r.tab !== 'now' ? `, ${COUNTRY_TAB_WORD[r.tab] || r.tab}` : ''} · ${NAME}`,
    back: toWorld,
    mark: none,
    key: r => 'country/' + r.id,
    view: (r, p) => <CountryDossier key={r.id} id={r.id} tab={r.tab} go={p.go} live={p.live} phone={p.phone} />,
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

/* the page that is drawn for a route: its own, or for a signal the page its drawer stands over. A signal opened by a link has none, and
   stands over the list it belongs to: its country's Signals tab, its sea lane, or Signals. */
export const pageOf = (r: Route): Exclude<Route, { v: 'signal' }> => {
  if (r.v !== 'signal') return r
  if (r.over && r.over.v !== 'signal') return r.over
  const pl = r.id.includes('.') ? r.id.slice(r.id.indexOf('.') + 1) : ''
  return !pl ? { v: 'signals' } : pl.length === 3 ? { v: 'country', id: pl, tab: 'signals' } : { v: 'lane', id: pl }
}
