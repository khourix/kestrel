import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useBackCloses } from '../components/pane'
import * as maplibregl from 'maplibre-gl'
import { Protocol, PMTiles } from 'pmtiles'
import {
  X,
  Layers as LayersIcon,
  Flame,
  Plane,
  Ship,
  TriangleAlert,
  Satellite,
  ExternalLink,
  ImageIcon,
  Expand,
  Maximize2,
  Shrink,
  PlaneLanding,
  Radar,
  Anchor,
  Plus,
  Minus,
  Scan,
  Map as MapIcon,
  Globe,
} from 'lucide-react'
import { Glyph } from '../components/glyph'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { feature, mesh } from 'topojson-client'
import type { FeatureCollection } from 'geojson'
import coarse from 'world-atlas/countries-110m.json'
import { FRAMES, labelPoint } from './frames'
import { warningByCountry } from '../data/facts'
import { useReplay } from '../app/replay'
import {
  levelWord,
  short,
  asset,
  baseState,
  shortDate,
  emergency,
  heatColour,
  NATURAL,
  type Brief,
  type LiveMap,
  type LonLat,
  type Route,
  type MapBase,
  type MapFire,
  type MapAircraft,
  type MapShip,
  type MapWarning,
  type MapAirport,
  type MapDiversion,
  type MapDark,
  type MapLoiter,
  type BriefTheatre,
  type ShipReport,
  usePlaces,
  useShips,
  type MapAlert,
  useAlerts,
  useCountries,
  type CountryRow,
  dayYear,
  useCountry,
  useLane,
  useLaneShapes,
  boardTheatres,
  levelSay,
} from '../data/data'
import { fireImages, copernicusUrl, worldviewUrl, type SatImage, type Focus } from './sat'
import { baseWord, fireWord } from '../pages/ground'
import { reducedMotion as reduced, usePrefs, fmtAlt, fmtSpeed } from '../app/settings'
import { ChartTable } from '../components/charttable'
import { LAYERS, type Layers } from './layers'
import { figure, usualByCountry, usualStep, SHADES, type Shade } from './land'
import { MapBar, MapKey, LandKey, LayerSheet, STEPS, stepWord, glass } from './layerpanel'
import { addHatch, addIcons, addLiveLayers, css, EMPTY, paintLive, RING, ringOf, steady } from './marks'
import { earthLayer, globeRadius, type Earth } from './earth'
import { fit, type Bounds } from './fit'
import { facing, place, towards, words, type Box, type Name, type Word } from './names'
import { hoverTheatre, NowMark, useHoveredTheatre } from '../components/ui'
import { attacksLine, byStatus, isTall, stateOf, timesUsual } from '../data/list'
import { dangerFor } from '../data/facts'
// the map's own styles load with the map, not with the first paint
import 'maplibre-gl/dist/maplibre-gl.css'
import type { Free, Layout } from '../app/panels'
import { NAME } from '../data/brand'

/* The globe: MapLibre with the Natural Earth countries as a GeoJSON source, so it needs no tile server. The land is coloured through
   feature state by one scale at a time (land.ts), its relief and the glow at the rim are a layer of our own (earth.ts), and the marks
   are layers too (marks.ts). The names are HTML laid over the map, placed on every frame by a rule of their own (names.ts). */

maplibregl.setWorkerUrl(workerUrl) // MapLibre 6 ships its worker as a separate module; Vite copies it next to the app
const pmtiles = new Protocol()
maplibregl.addProtocol('pmtiles', pmtiles.tile)
/* world-atlas rings jump from 180° to -180° (Russia, Fiji), which the flat map draws as a line across the world: carry them on past 180° instead */
const unwrap = (ring: number[][]) => {
  let k = 0
  return ring.map((c, i) => {
    if (i) {
      const d = c[0] - ring[i - 1][0]
      if (d > 180) k -= 360
      else if (d < -180) k += 360
    }
    return [c[0] + k, c[1]]
  })
}
const toFC = (topo: any): FeatureCollection => {
  const fc = feature(topo, topo.objects.countries) as unknown as FeatureCollection
  fc.features = fc.features.filter(f => f.properties?.name !== 'Antarctica')
  for (const f of fc.features as any[]) {
    const g = f.geometry
    if (!g) continue
    if (g.type === 'Polygon') g.coordinates = g.coordinates.map(unwrap)
    else if (g.type === 'MultiPolygon') g.coordinates = g.coordinates.map((p: number[][][]) => p.map(unwrap))
  }
  return fc
}
/* the [west, south], [east, north] corners of a shape */
function bboxOf(g: GeoJSON.Geometry): [[number, number], [number, number]] | null {
  let w = Infinity,
    so = Infinity,
    e = -Infinity,
    n = -Infinity
  const walk = (c: any): void => {
    if (typeof c[0] === 'number') {
      w = Math.min(w, c[0])
      e = Math.max(e, c[0])
      so = Math.min(so, c[1])
      n = Math.max(n, c[1])
    } else c.forEach(walk)
  }
  if ('coordinates' in g) walk(g.coordinates)
  return w <= e
    ? [
        [w, so],
        [e, n],
      ]
    : null
}
/* one country's shape from an outlines file, by the name the file gives it */
function shapeOf(topo: any, name: string): GeoJSON.Feature | null {
  const g = topo?.objects.countries.geometries.find((x: any) => x.properties?.name === name)
  return g
    ? (toFC({ ...topo, objects: { countries: { type: 'GeometryCollection', geometries: [g] } } }).features[0] ?? null)
    : null
}
/* a theatre's outline (KESTREL_SPEC.md 9, layer 5): the outer edge of its core members, the borders between two of them left out,
   from the same shapes the land is drawn from */
function outlineOf(names: Set<string>, topo: any): GeoJSON.MultiLineString | null {
  if (!names.size) return null
  const has = (f: any) => names.has(f.properties?.name)
  const g = mesh(topo, topo.objects.countries, (a: any, b: any) =>
    a === b ? has(a) : has(a) !== has(b),
  ) as GeoJSON.MultiLineString
  return g.coordinates.length ? { type: 'MultiLineString', coordinates: g.coordinates.map(unwrap) } : null
}
export const HOME: LonLat = [50, 21] // the world view is a globe centred on the Middle East

/* hex colour a mixed into b at weight w (0..1) */
function mix(a: string, b: string, w: number) {
  const p = (h: string) => {
    const x = h.replace('#', '')
    return [0, 2, 4].map(i => parseInt(x.slice(i, i + 2), 16))
  }
  const A = p(a),
    B = p(b)
  return (
    '#' +
    A.map((v, i) =>
      Math.round(v * w + B[i] * (1 - w))
        .toString(16)
        .padStart(2, '0'),
    ).join('')
  )
}
/* the land's colour for each step of each scale, plain, under the pointer (lighter), and beside an open place (darker). Closer in the
   colours give way, so that the street map can be read over them. */
function landPaint(open: boolean): any {
  const land = css('--land'),
    lit = css('--lit')
  const at = (weight: number) => {
    const steps = (to: string, w: number) => [
      ...(Object.keys(STEPS) as Shade[]).flatMap(s =>
        STEPS[s].flatMap(({ step, token, share }) => [
          ['==', ['feature-state', s], step],
          mix(to, mix(css(token), land, share * weight), w),
        ]),
      ),
      mix(to, land, w),
    ]
    const own = ['case', ...steps(land, 0)]
    return [
      'case',
      ['boolean', ['feature-state', 'over'], false],
      ['case', ...steps(lit, 0.16)],
      ['boolean', ['feature-state', 'own'], !open],
      own,
      ['case', ...steps(css('--ocean'), 0.4)],
    ]
  }
  return ['interpolate', ['linear'], ['zoom'], 2.6, at(1), 5, at(0.55)]
}
function paints() {
  return {
    /* the same levels as a rim (lvo), for country levels that have not shown skill: docs/ROLLUP_PLAN.md, an outline, not a fill */
    rim: css('--risk'),
    border: css('--border'),
    ocean: css('--ocean'),
    fg2: css('--fg2'),
    line2: css('--line2'),
    cool: css('--cool'),
    bg: css('--bg'),
    happened: css('--happened'),
    fg3: css('--fg3'),
    sel: css('--sel'),
  }
}

/* how far the page under the phone's strip reaches up over it */
const LIP = 12
function worldZoom(w: number, h: number, strip = false) {
  /* the phone's strip is a locator (audit V1): the whole globe fits in it, above the page's lip, so every theatre's side shows */
  if (strip) return Math.max(-2, Math.log2((2 * Math.PI * Math.max(36, (h - LIP) / 2 - 4)) / 512))
  const R = Math.max(80, Math.min(w * 0.56, h * 0.5)) // globe radius in px: the globe spans the map, as in the prototype; never NaN on a zero-size first layout
  return Math.max(0, Math.log2((2 * Math.PI * R) / 512))
}
/* a site that looks different on its newest pictures */
const changed = (b: Pick<MapBase, 'state'>) => ['out', 'in', 'changed'].includes(b.state)
/* px of globe radius from which each kind of quiet word is drawn, and how it looks: water in the serif's italic, as on a chart */
const FROM = { base: 760, sea: 360, choke: 820, city: 1050 }
const DOT = 8 // px from the left of a city's dot to its name
const QUIET = {
  base: 'text-[calc(var(--text-2xs)*var(--lbl))] font-medium text-fg',
  sea: 'font-serif text-[calc(var(--text-xs)*var(--lbl))] italic text-cool',
  choke: 'font-serif text-[calc(var(--text-xs)*var(--lbl))] italic text-cool',
  city: 'flex items-center gap-1 text-[calc(var(--text-2xs)*var(--lbl))] text-fg2 data-[side=left]:flex-row-reverse',
}
const NAME_BOX =
  'absolute left-0 top-0 flex h-[calc(22px*var(--lbl))] items-center gap-1 whitespace-nowrap text-[calc(var(--text-2xs)*var(--lbl))] pointer-events-auto data-[at=off]:invisible data-[at=off]:pointer-events-none'
const isLight = () => document.documentElement.dataset.theme === 'light'
const cosd = (deg: number) => Math.cos((deg * Math.PI) / 180)

type Pad = { top: number; bottom: number; left: number; right: number }
type Props = {
  brief: Brief
  live?: LiveMap
  route: Route
  theme: string
  wide: boolean
  /* what World's panels leave of the map, in px from its edges (app/panels.ts): the camera, the names and the map's own tools keep to
     it. room: what the tools give up where that is little. only: the button that closes every panel. */
  free: Pick<Free, 'left' | 'right' | 'bottom'>
  room?: Pick<Layout, 'tools' | 'free' | 'shadesInLayers' | 'key'>
  only?: { on: boolean; toggle: () => void }
  onPick: (r: Route) => void
  flat?: boolean
  onFlat?: (flat: boolean) => void
  shade?: Shade
  onShade?: (s: Shade) => void
  day?: string | null
  labels?: number
  layers: Layers
  onLayers?: (patch: Partial<Layers>) => void
  /* wall: the wall screen's map, with no controls, moving slowly between theatres (a long camera flight; a cut under reduced motion) */
  wall?: boolean
  /* strip: the phone's strip of map above World or a theatre (audit V1): no controls, the theatre's name on it, and the whole strip opens the full map (App lays a button over it) */
  strip?: boolean
}
type Peek =
  | { kind: 'base'; x: MapBase }
  | { kind: 'fire'; x: MapFire }
  | { kind: 'air'; x: MapAircraft }
  | { kind: 'ship'; x: MapShip }
  | { kind: 'warn'; x: MapWarning }
  | { kind: 'airport'; x: MapAirport }
  | { kind: 'divert'; x: MapDiversion }
  | { kind: 'dark'; x: MapDark }
  | { kind: 'loiter'; x: MapLoiter }
  | { kind: 'news'; x: ShipReport }
  | { kind: 'alert'; x: MapAlert }
const PICKABLE = [
  'incidents-n',
  'aircraft-cluster',
  'bases-q-cluster',
  'bases',
  'bases-q',
  'fires',
  'aircraft',
  'ships',
  'warnings',
  'incidents',
  'diversions',
  'airports',
  'loitering',
  'dark',
  'alerts',
] as const
const PEEK_KIND: Record<string, Peek['kind']> = {
  bases: 'base',
  fires: 'fire',
  aircraft: 'air',
  ships: 'ship',
  warnings: 'warn',
  incidents: 'news',
  airports: 'airport',
  diversions: 'divert',
  dark: 'dark',
  loitering: 'loiter',
  alerts: 'alert',
}
/* how far from its middle each mark still answers, in px; a site or a report wins over a passing aircraft by being larger */
const SIZE: Record<string, number> = {
  bases: 11,
  'bases-q': 8,
  'bases-q-cluster': 10,
  incidents: 8,
  fires: 7,
  dark: 4,
  aircraft: 7,
}
/* what each class of military aircraft does, in a line a reader without aviation knowledge can follow */
const ROLE: Record<string, [string, string]> = {
  tanker: [
    'Air-to-air refuelling',
    'A tanker: it refuels other aircraft in flight, so fighters and bombers can reach further. Tankers moving forward often come before air operations.',
  ],
  isr: [
    'Surveillance',
    'A surveillance aircraft: it watches, listens to radio and radar signals, or maps the ground from a distance. Where it flies shows where attention is.',
  ],
  fighter: [
    'Fighter or strike',
    'A fighter or strike jet. Most fly with their transponder off, so the few seen here are a small part of what is flying.',
  ],
  lift: [
    'Military transport',
    'A military transport: it carries troops, vehicles and supplies. A run of transports into a region is how forces are moved in.',
  ],
  bomber: [
    'Bomber',
    'A bomber: it carries long-range weapons. Bomber flights near a theatre are often a deliberate show of force.',
  ],
  uav: [
    'Drone',
    'A large military drone, flown remotely, for surveillance or strike. It can stay up for a day or more.',
  ],
  heli: ['Helicopter', 'A military helicopter: transport, rescue, anti-submarine patrol or attack.'],
  other: [
    'Military or government',
    'A military or government aircraft broadcasting its position: a trainer, VIP transport, utility or special-mission aircraft.',
  ],
}
const SHIFT: Record<string, number> = { diversions: 11 } // px a layer's icon sits up and right of its point (icon-offset × icon-size)
/* a theatre airport stands out when its departures fell well below usual, or flights were diverted away from it this week */
const airportState = (a: MapAirport) =>
  a.usual >= 10 && a.departures <= 0.6 * a.usual ? 2 : a.divertedAway > 0 || a.turnbacks > 0 ? 1 : 0
const utcTime = (t: number) => new Date(t * 1000).toISOString().slice(11, 16) + ' UTC'
const coarsePointer = () => matchMedia('(pointer: coarse)').matches

export function MapView({
  brief: today,
  live,
  route,
  theme,
  wide,
  free,
  room,
  only,
  onPick,
  flat = false,
  onFlat,
  shade: picked = 'warning',
  onShade,
  day = null,
  labels = 1,
  layers,
  onLayers,
  wall = false,
  strip = false,
}: Props) {
  const box = useRef<HTMLDivElement>(null),
    ov = useRef<HTMLDivElement>(null),
    dock = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const earth = useRef<Earth>(null!)
  const [ready, setReady] = useState(false)
  const [back, setBack] = useState(0) // how often the browser gave the graphics card back
  /* a replayed day shows that day's levels and tripwires, as the board beside it does; the newer theatres' are not kept by the day,
     so they go plain */
  const rp = useReplay()
  const brief = useMemo<Brief>(
    () =>
      rp
        ? {
            ...today,
            theatres: today.theatres.map(t => ({
              ...t,
              level: rp.theatres[t.id]?.level ?? null,
              tellsOn: rp.theatres[t.id]?.wires?.length ?? 0,
              warning: undefined,
              memberLevels: undefined,
            })),
            newer: today.newer?.map(t => ({ ...t, level: 'Normal' as const })),
          }
        : today,
    [today, rp],
  )
  const sel = route.v === 'theatre' ? route.id : null
  /* an open country flies the map to its box (KESTREL_SPEC.md 7.2); the dossier has already asked for the file */
  const countryId = route.v === 'country' && route.id ? route.id : ''
  const countryFile = useCountry(countryId, !!countryId).data
  const countryBox = FRAMES[countryId] ?? countryFile?.box ?? null
  /* an open sea lane (KESTREL_SPEC.md 9, layer 6): its shape, drawn and fitted, and its incidents as ivory points */
  const laneId = route.v === 'lane' ? route.id : ''
  const laneShapes = useLaneShapes(!!laneId).data
  const laneFile = useLane(laneId, !!laneId).data
  const laneShape = useMemo(() => laneShapes?.features.find(f => f.id === laneId) ?? null, [laneShapes, laneId])
  const laneBox = useMemo(() => (laneShape ? bboxOf(laneShape.geometry) : null), [laneShape])
  const th = useMemo(() => Object.fromEntries(brief.theatres.map(t => [t.id, t])), [brief])
  const countriesOf = (id: string) => live?.theatres[id]?.countries || []
  /* every theatre, the most serious first: the order in which the names are placed, and the one that speaks for a country at the core of
     several */
  const rows = useMemo(() => {
    const all = boardTheatres(brief)
    /* today's figures and signs are not that day's */
    return (rp ? all.map(t => ({ ...t, warning: undefined, now: undefined })) : all).sort(byStatus)
  }, [brief, rp])
  const pick = useRef(onPick)
  pick.current = onPick
  const [peek, setPeek] = useState<Peek | null>(null)
  const alerts = useAlerts(!strip && !wall).data
  /* every country by the name the map's outlines carry: a click outside the theatres opens its page, and Sees little hatches it */
  const countries = useCountries().data,
    small = strip || wall // the phone's strip and the wall tint countries by level, and neither open nor hatch them
  const byMap = useMemo(() => {
    const o: Record<string, CountryRow> = {}
    if (!small) for (const c of countries?.countries || []) if (c.map) o[c.map] = c
    return o
  }, [countries, small])
  const byIso = useMemo(() => {
    const o: Record<string, CountryRow> = {}
    for (const c of countries?.countries || []) o[c.id.toUpperCase()] = c
    return o
  }, [countries])
  /* the theatre each country is at the core of, by the name the outlines carry */
  const core = useMemo(() => {
    const of = Object.fromEntries((live?.outlines ?? []).map(o => [o.id, o.members]))
    const m: Record<string, BriefTheatre> = {}
    for (const t of rows)
      for (const i of of[t.id] ?? []) {
        const c = byIso[i]?.map
        if (c && !m[c]) m[c] = t
      }
    return m
  }, [rows, live, byIso])
  const membersOf = (id: string) =>
    (live?.outlines?.find(o => o.id === id)?.members ?? []).flatMap(i => byIso[i]?.map ?? [])
  /* what is happening in each country now, and its standing danger */
  const places = usePlaces(!small).data?.places
  const atWar = useMemo(
    () => (places ?? []).filter(x => x.k === 'c' && x.now === 'war').flatMap(x => byIso[x.id.toUpperCase()]?.map ?? []),
    [places, byIso],
  )
  /* Sees little (KESTREL_SPEC.md 9, layer 3): the countries live.json says Kestrel sees poorly or not at all; data from before
     K7 has no sight, and then the countries' own word, poor, as before */
  const blind = useMemo(
    () =>
      small
        ? []
        : live?.sight
          ? Object.keys(live.sight)
              .map(i => byIso[i])
              .filter((c): c is CountryRow => !!c?.map)
          : Object.values(byMap).filter(c => c.sees === 'poor'),
    [byMap, byIso, live, small],
  )
  /* the land's colour (layer 2), as map name to 1, 2 or 3, in one of three scales (land.ts): the early warning or the attacks against
     their usual, on every core country of a theatre, or each country's own standing danger (live.json's tint), which is not kept by
     the day and stays today's */
  const byCountry = !!live?.tint
  /* standing danger can be shown only once live.json carries it, and a past day kept no attack counts: until then, and on that day,
     the land shows the warning, whatever was picked */
  const shade: Shade = byCountry && !(rp && picked === 'usual') ? picked : 'warning'
  const tintBy = useMemo(() => {
    const o: Record<string, number> = {}
    if (!live) return o
    const row = (id: string) => rows.find(t => t.id === id),
      of = live.outlines ?? []
    const iso =
      shade === 'danger'
        ? (live.tint ?? {})
        : shade === 'usual'
          ? usualByCountry(of, row)
          : warningByCountry(of, id => row(id)?.level)
    for (const [i, lv] of Object.entries(iso)) if (byIso[i]?.map) o[byIso[i].map!] = lv
    return o
  }, [rows, live, byIso, shade])
  /* the open country's own shape, outlined and named: the coarse one at once, the detailed one (243 KB) as soon as it is there. A
     few territories (Gibraltar, Tuvalu) are in neither file, and are named at their capital. */
  const openName = countryId ? (byIso[countryId.toUpperCase()]?.map ?? '') : ''
  const [fine, setFine] = useState<any>(null)
  /* the detailed shapes: once a place is open or the camera is close enough to see the difference, and wherever the basemap failed.
     Forty small countries, Singapore and Malta among them, are in this file only, so it is also what makes them open on a click. */
  const [close, setClose] = useState(false)
  const wantFine = !small && (close || !!openName || route.v === 'theatre' || route.v === 'site')
  useEffect(() => {
    if (!wantFine || fine) return
    let on = true
    import('world-atlas/countries-50m.json').then(
      m => on && setFine(m.default),
      () => undefined,
    )
    return () => {
      on = false
    }
  }, [wantFine, fine])
  const countryShape = useMemo(
    () => (openName ? (shapeOf(fine, openName) ?? shapeOf(coarse, openName)) : null),
    [openName, fine],
  )
  /* a country under 1.5 degrees across, or with no shape at all: its name stands off it, over a ring that marks it */
  const tiny =
    !!countryId &&
    (!countryShape || (!!countryBox && Math.max(countryBox[2] - countryBox[0], countryBox[3] - countryBox[1]) < 1.5))
  const countryLabel = useMemo(() => {
    if (!countryId) return null
    const name = countryFile?.name ?? byIso[countryId.toUpperCase()]?.name
    const box = countryBox
    const ll = (countryFile?.ll ?? null) as LonLat | null
    /* a place the view does not hold is no place for the name: Kiribati's largest island is an ocean away from its capital */
    const seen = (p: LonLat | null) =>
      p && (!box || (p[0] >= box[0] && p[0] <= box[2] && p[1] >= box[1] && p[1] <= box[3])) ? p : null
    const at =
      seen(countryShape && labelPoint(countryShape.geometry, ll)) ??
      seen(ll) ??
      (box ? ([(box[0] + box[2]) / 2, (box[1] + box[3]) / 2] as LonLat) : null)
    return name && at ? { name, at } : null
  }, [countryId, countryFile, countryBox, countryShape, byIso])
  /* each theatre's outline, by theatre id */
  const outlines = useMemo(() => {
    const fs: GeoJSON.Feature[] = []
    for (const o of live?.outlines || []) {
      const g = outlineOf(new Set(o.members.map(i => byIso[i]?.map).filter((n): n is string => !!n)), fine ?? coarse)
      if (g) fs.push({ type: 'Feature', properties: { id: o.id }, geometry: g })
    }
    return { type: 'FeatureCollection', features: fs } as FeatureCollection
  }, [live, byIso, fine])
  /* the same, as a table for a screen reader (KESTREL_SPEC.md 9): every tinted or hatched country, its level and its sight */
  const shadeRows = useMemo(() => {
    const name: Record<string, string> = {}
    for (const c of Object.values(byMap)) name[c.map!] = c.name
    const hatched = new Set(blind.map(c => c.map!))
    const keys = [...new Set([...Object.keys(tintBy), ...hatched])]
    return keys
      .map(
        k =>
          [name[k] || k, tintBy[k] ? stepWord(shade, tintBy[k]) : '–', hatched.has(k) ? 'Sees little' : '–'] as [
            string,
            string,
            string,
          ],
      )
      .sort((a, b) => a[0].localeCompare(b[0]))
  }, [byMap, blind, tintBy, shade])
  const rim = shade === 'danger' && live?.tintStyle === 'outline'
  const landKey = <LandKey shade={shade} rim={rim} />
  const layersRef = useRef(layers)
  layersRef.current = layers
  const blindRef = useRef(new Set<CountryRow>())
  blindRef.current = new Set(blind)
  /* the land of the open place, by the names the outlines carry */
  const openLand = useMemo(() => (openName ? [openName] : sel ? membersOf(sel) : []), [openName, sel, live, byIso])
  const placeOpen = openLand.length > 0
  const byMapRef = useRef(byMap)
  byMapRef.current = byMap
  useBackCloses(!!peek, () => setPeek(null)) // Back closes a map card first (proposal 26)
  const [basemap, setBasemap] = useState(false)
  /* below tablet width the legend chips give way to a Layers button and a sheet of the same switches */
  const [sheet, setSheet] = useState(false)
  const hovered = useHoveredTheatre()
  const selBase = route.v === 'site' ? route.id : null
  /* an open theatre shows all its sites, changed or not */
  const listed = route.v === 'theatre' ? route.id : null
  const coreRef = useRef(core)
  coreRef.current = core
  const membersRef = useRef(membersOf)
  membersRef.current = membersOf
  const peekRef = useRef(peek)
  peekRef.current = peek
  const selRef = useRef(sel)
  selRef.current = sel
  const countryRef = useRef(countryId)
  countryRef.current = countryId
  /* the first line is the name, the others what there is to say about it */
  const [tip, setTip] = useState<{ x: number; y: number; text: string[] } | null>(null)
  /* the legend chips wrap to one or two rows: labels, pictures and the camera keep clear of them */
  const [dockH, setDockH] = useState(0)
  /* what the camera keeps clear at the top: the chips on wide screens, the header on a phone. Read through a ref, so a chip
     switched on or off (and the chips rewrapping) never moves the camera. */
  const tools = room?.tools ?? { left: 0, right: 0, top: 14 }
  const top = wide ? tools.top + dockH + 14 : strip ? 0 : 60 + (dockH ? dockH + 8 : 0)
  const topRef = useRef(top)
  topRef.current = top
  /* the free part of the map, read through a ref as well: a panel that opens moves the camera in its own way, below */
  const freeRef = useRef(free)
  freeRef.current = free
  const padded = (more = 0): Pad => ({
    top: topRef.current + more,
    bottom: freeRef.current.bottom + more + (strip ? LIP : 0),
    left: freeRef.current.left + more,
    right: freeRef.current.right + more,
  })
  /* the camera to a place, which fills a share of the space inside the padding. MapLibre fits it on the flat map; on the globe it
     forgets the padding, so there the rule is ours (fit.ts) */
  const show = (box: Bounds, padding: Pad, share: number, maxZoom: number, duration: number) => {
    const m = map.current!,
      { clientWidth, clientHeight } = m.getContainer()
    const w = clientWidth - padding.left - padding.right,
      h = clientHeight - padding.top - padding.bottom
    if (flat) {
      const x = (w * (1 - share)) / 2,
        y = (h * (1 - share)) / 2,
        inside = { top: padding.top + y, bottom: padding.bottom + y, left: padding.left + x, right: padding.right + x }
      return m.fitBounds([box[0], box[1], box[2], box[3]], {
        padding: inside,
        absolutePadding: true,
        maxZoom,
        duration,
        essential: true,
      })
    }
    const eye = clientHeight / 2 / Math.tan((m.getVerticalFieldOfView() * Math.PI) / 360)
    m.flyTo({ ...fit(box, w * share, h * share, eye, maxZoom), padding, duration, essential: true })
  }
  const wholeZoom = (m: maplibregl.Map, f = freeRef.current) =>
    worldZoom(m.getContainer().clientWidth - f.left - f.right, m.getContainer().clientHeight - f.bottom, strip)

  /* satellite pictures laid on the map: the open fire's (Sentinel-2 close-ups, that day's VIIRS pass). An open site's are on its page
     alone, where they can be compared; the map beside it shows what is around it */
  const fire = peek?.kind === 'fire' ? peek.x : null
  const focusKey = fire ? `fire:${fire.ll.join()}:${fire.time || fire.date}` : ''
  const imgs = useMemo<SatImage[]>(() => (fire ? fireImages(fire) : []), [focusKey])
  useEffect(() => {
    const el = dock.current
    if (!el) return setDockH(0)
    const o = new ResizeObserver(() => setDockH(el.offsetHeight))
    o.observe(el)
    return () => o.disconnect()
  }, [wide, live, strip])
  const [imgKey, setImgKey] = useState('') // '' the first picture, 'off' none
  useEffect(() => setImgKey(''), [focusKey])
  const shown = imgKey === 'off' ? null : imgs.find(i => i.key === imgKey) || imgs[0] || null
  const [big, setBig] = useState<SatImage | null>(null)
  /* the card sits bottom left, above the timeline; on a phone, just above the lowered sheet (the shell lowers it when a card opens) */
  const card = useRef<HTMLDivElement>(null)
  const cardBottom = wide ? 24 : 208
  useEffect(() => {
    if (peek && !wide) dispatchEvent(new Event('ww-peek'))
  }, [peek])

  /* create once */
  useEffect(() => {
    const p = paints()
    earth.current = earthLayer(reduced)
    const m = new maplibregl.Map({
      container: box.current!,
      attributionControl: false,
      renderWorldCopies: false,
      maxPitch: 0,
      dragRotate: false,
      center: HOME,
      zoom: worldZoom(
        box.current!.clientWidth - free.left - free.right,
        box.current!.clientHeight - free.bottom,
        strip,
      ),
      minZoom: strip ? -2 : 0.6, // the strip's locator globe is smaller than the full map's smallest
      maxZoom: 16, // 16: a base's or a fire's satellite picture fills the screen
      style: {
        version: 8,
        projection: { type: flat ? 'mercator' : 'globe' },
        sources: {
          countries: { type: 'geojson', data: toFC(coarse), promoteId: 'name' },
        },
        layers: [
          { id: 'ocean', type: 'background', paint: { 'background-color': p.ocean } },
          { id: 'land', type: 'fill', source: 'countries', paint: { 'fill-color': landPaint(false) } },
          { id: 'borders', type: 'line', source: 'countries', paint: { 'line-color': p.border, 'line-width': 0.6 } },
          {
            id: 'tint-rim',
            type: 'line',
            source: 'countries',
            paint: {
              'line-color': p.rim as any,
              'line-width': 1.4,
              'line-opacity': ['case', ['>', ['coalesce', ['feature-state', 'lvo'], 0], 0], 0.9, 0],
            },
          },
          {
            id: 'watched',
            type: 'line',
            source: 'countries',
            paint: {
              'line-color': p.fg3,
              'line-width': 1,
              'line-dasharray': [2, 2],
              'line-opacity': ['case', ['boolean', ['feature-state', 'w'], false], 0.8, 0],
            },
          },
          {
            id: 'selected',
            type: 'line',
            source: 'countries',
            paint: {
              'line-color': p.fg2,
              'line-width': 1.2,
              'line-opacity': ['case', ['boolean', ['feature-state', 'sel'], false], 1, 0],
            },
          },
        ],
      },
    })
    m.addControl(
      new maplibregl.AttributionControl({ compact: true, customAttribution: 'Natural Earth, NASA' }),
      'bottom-left',
    )
    /* a browser may take the graphics card away from a page left in the background. The map brings its own layers back, but not the
       relief, nor what each country was given to be coloured by */
    m.on('webglcontextrestored', () =>
      m.once('idle', () => {
        if (!m.getLayer('earth')) m.addLayer(earth.current, 'blind')
        setBack(n => n + 1)
      }),
    )
    /* the reader's hand stops a flight at once */
    let flying = false
    m.on('movestart', e => (flying = !e.originalEvent))
    m.on('moveend', () => (flying = false))
    for (const e of ['mousedown', 'touchstart', 'wheel'] as const) m.on(e, () => flying && m.stop())
    m.on('load', () => {
      addIcons(m)
      earth.current.theme(isLight(), css('--glow'))
      m.addLayer(earth.current, 'borders')
      /* Sees little: a hatch in the theme's faint ink over the land of each country Kestrel sees poorly or not at all (feature state "blind") */
      addHatch(m, 'hatch', css('--fg3'))
      addHatch(m, 'war', css('--happened'))
      for (const [id, image] of [
        ['blind', 'hatch'],
        ['war', 'war'],
      ])
        m.addLayer(
          {
            id,
            type: 'fill',
            source: 'countries',
            paint: {
              'fill-pattern': image,
              'fill-opacity': ['case', ['boolean', ['feature-state', id], false], 1, 0],
            },
          },
          'borders',
        )
      /* theatre outlines (layer 5): drawn for the open theatre and the one hovered on the board, never on World alone */
      m.addSource('outlines', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({
        id: 'outlines',
        type: 'line',
        source: 'outlines',
        filter: ['==', ['get', 'id'], ''],
        paint: { 'line-color': paints().line2, 'line-width': 1.5 },
      })
      /* the open country: the same line as an open theatre's */
      m.addSource('country', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({
        id: 'country',
        type: 'line',
        source: 'country',
        paint: { 'line-color': paints().sel, 'line-width': 1.8 },
      })
      m.addSource('lane', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addSource('lane-incidents', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({
        id: 'lane-fill',
        type: 'fill',
        source: 'lane',
        paint: { 'fill-color': paints().cool, 'fill-opacity': 0.08 },
      })
      m.addLayer({
        id: 'lane-line',
        type: 'line',
        source: 'lane',
        paint: { 'line-color': paints().line2, 'line-width': 1 },
      })
      addLiveLayers(m)
      m.addLayer({
        id: 'lane-incidents',
        type: 'circle',
        source: 'lane-incidents',
        paint: {
          'circle-radius': 4,
          'circle-color': paints().happened,
          'circle-stroke-color': paints().bg,
          'circle-stroke-width': 1,
        },
      })
      tryBasemap(m).then(ok => {
        setBasemap(ok)
        if (!ok) setClose(true) // without the basemap's coastline, the detailed shapes are the only one
      })
      const nearer = () => m.getZoom() >= 2.6 && setClose(true)
      m.on('zoomend', nearer)
      /* the credits show in full for five seconds, then fold behind their button */
      setTimeout(
        () => box.current?.querySelector('.maplibregl-ctrl-attrib')?.classList.remove('maplibregl-compact-show'),
        5000,
      )
      setReady(true)
    })
    /* One click handler, so the country under a mark never wins: the nearest mark within its own size plus 3 px (12 for a finger) opens.
       A click on land opens the theatre that country is at the core of; where that one is open already, or there is none, the country.
       The sea does nothing. An empty click with a card open closes the card. */
    const near = (pt: maplibregl.Point) => {
      const more = coarsePointer() ? 12 : 3,
        r = more + 16
      const layers = PICKABLE.filter(l => m.getLayer(l))
      let best: maplibregl.MapGeoJSONFeature | null = null,
        bd = Infinity
      for (const f of m.queryRenderedFeatures(
        [
          [pt.x - r, pt.y - r],
          [pt.x + r, pt.y + r],
        ],
        { layers: [...layers] },
      )) {
        const q = m.project((f.geometry as GeoJSON.Point).coordinates as [number, number]),
          o = SHIFT[f.layer.id] || 0
        const size = f.layer.id === 'incidents-n' ? ringOf(f.properties!.point_count) : (SIZE[f.layer.id] ?? 6)
        const d = Math.hypot(q.x + o - pt.x, q.y - o - pt.y) - size
        if (d < more && d < bd) {
          bd = d
          best = f
        }
      }
      return best
    }
    /* what a click on the land opens: its theatre or itself, or nothing where it is open already */
    const landAt = (pt: maplibregl.Point) => {
      const name = m.queryRenderedFeatures(pt, { layers: ['land'] })[0]?.properties?.name as string | undefined
      const t = name ? coreRef.current[name] : undefined,
        c = name ? byMapRef.current[name] : undefined
      return {
        name,
        t,
        c,
        theatre: t && t.id !== selRef.current ? t : null,
        country: c?.id !== countryRef.current ? c : null,
      }
    }
    m.on('click', e => {
      const f = near(e.point)
      if (f) {
        const id = f.layer.id,
          c = (f.geometry as GeoJSON.Point).coordinates as [number, number]
        if (f.properties!.cluster) {
          /* closer in, until it comes apart; reports from one spot never do, and then the newest opens */
          const s = m.getSource(f.source) as maplibregl.GeoJSONSource,
            k = f.properties!.cluster_id
          s.getClusterExpansionZoom(k).then(async z => {
            if (id !== 'incidents-n' || z <= 10)
              return void m.easeTo({ center: c, zoom: z + 0.2, duration: reduced() ? 0 : 500 }, { reader: true })
            const all = (await s.getClusterLeaves(k, 90, 0)).map(l => JSON.parse(l.properties!.json) as ShipReport)
            all.sort((a, b) => b.day.localeCompare(a.day))
            if (all[0]) setPeek({ kind: 'news', x: all[0] })
          })
          return
        }
        const x = JSON.parse(f.properties!.json)
        if (id === 'bases' || id === 'bases-q') {
          setPeek(null)
          pick.current({ v: 'site', id: x.id })
          return
        }
        setPeek({ kind: PEEK_KIND[id], x } as Peek)
        return
      }
      if (peekRef.current) {
        setPeek(null)
        return
      }
      const { theatre, country } = landAt(e.point)
      if (theatre) pick.current({ v: 'theatre', id: theatre.id })
      else if (country) pick.current({ v: 'country', id: country.id })
    })
    /* hover, with a mouse: a pointer, the land that a click would open a little lighter, and a label: the name first, then what there is
       to say about it */
    let raf = 0,
      over: string[] = []
    const lighten = (names: string[]) => {
      if (names.join() === over.join()) return
      for (const id of over) m.removeFeatureState({ source: 'countries', id }, 'over')
      for (const id of (over = names)) m.setFeatureState({ source: 'countries', id }, { over: true })
    }
    m.on('mousemove', e => {
      if (coarsePointer()) return
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(() => {
        const f = near(e.point)
        let text: string[] = [],
          land: string[] = []
        if (f) text = markTip(f)
        else if (!peekRef.current) {
          const { name, t, c, theatre, country } = landAt(e.point)
          if (theatre) {
            text = theatreTip(theatre)
            land = membersRef.current(theatre.id)
          } else if (country) {
            text = countryTip(country, blindRef.current.has(country) && layersRef.current.blind)
            land = [name!]
          } else if (t) text = theatreTip(t)
          else if (c) text = [c.name]
          m.getCanvas().style.cursor = theatre || country ? 'pointer' : ''
        }
        if (f) m.getCanvas().style.cursor = 'pointer'
        lighten(land)
        setTip(text.length ? { x: e.point.x, y: e.point.y, text } : null)
      })
    })
    m.on('mouseout', () => {
      cancelAnimationFrame(raf)
      lighten([])
      setTip(null)
      m.getCanvas().style.cursor = ''
    })
    m.on('movestart', () => setTip(null))
    map.current = m
    if (new URLSearchParams(location.search).has('debug')) (window as any).__map = m // for the browser checks
    return () => {
      m.remove()
      map.current = null
    }
  }, [])

  /* theme: repaint when <html data-theme> actually changes (the switch can land inside a view transition, after this renders) */
  const [themeTick, setThemeTick] = useState(0)
  useEffect(() => {
    const o = new MutationObserver(() => setThemeTick(t => t + 1))
    o.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => o.disconnect()
  }, [])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const p = paints()
    m.setPaintProperty('ocean', 'background-color', p.ocean)
    m.setPaintProperty('land', 'fill-color', landPaint(placeOpen))
    earth.current.theme(isLight(), css('--glow'))
    m.setPaintProperty('borders', 'line-color', p.border)
    m.setPaintProperty('tint-rim', 'line-color', p.rim as any)
    m.setPaintProperty('watched', 'line-color', p.fg3)
    m.setPaintProperty('selected', 'line-color', p.fg2)
    m.setPaintProperty('country', 'line-color', p.sel)
    m.setPaintProperty('lane-fill', 'fill-color', p.cool)
    m.setPaintProperty('lane-line', 'line-color', p.line2)
    m.setPaintProperty('lane-incidents', 'circle-color', p.happened)
    m.setPaintProperty('lane-incidents', 'circle-stroke-color', p.bg)
    addHatch(m, 'hatch', p.fg3)
    addHatch(m, 'war', p.happened)
    paintLive(m)
    if (basemap) paintBasemap(m)
  }, [theme, themeTick, ready, basemap, placeOpen])

  /* the legend chips switch their layers on and off; the choice is kept in this browser */
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    for (const [k, , ids] of LAYERS)
      for (const id of ids) if (m.getLayer(id)) m.setLayoutProperty(id, 'visibility', layers[k] ? 'visible' : 'none')
  }, [layers, ready])

  /* live layers. A day picked on the timeline shows that day's fires, base passes, diversions and reports only. */
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !live) return
    const pt = (ll: LonLat, x: object, extra: object = {}) => ({
      type: 'Feature' as const,
      geometry: { type: 'Point' as const, coordinates: ll },
      properties: { json: JSON.stringify(x), ...extra },
    })
    const fc = (f: any[]) => ({ type: 'FeatureCollection' as const, features: f })
    const set = (id: string, d: any) => (m.getSource(id) as maplibregl.GeoJSONSource | undefined)?.setData(d)
    set(
      'fires',
      fc(
        live.fires
          .filter(f => !day || f.date === day)
          .map(f => pt(f.ll, f, { mw: f.mw, s: NATURAL.has(f.class) ? 0 : f.score })),
      ),
    )
    /* changed bases stand alone; the quiet ones cluster into a count where they overlap (audit V6), and are off until asked for,
       except the open site and the sites the open Ground tab lists */
    const bs = live.bases.filter(b => !day || b.last === day),
      hi = (b: MapBase) => ['out', 'in', 'changed'].includes(b.state),
      own = (b: MapBase) => b.id === selBase || (listed != null && b.theatres.includes(listed))
    set(
      'bases',
      fc(bs.filter(b => hi(b) || own(b)).map(b => pt(b.ll, b, { id: b.id, st: b.state, hi: hi(b) ? 1 : 0 }))),
    )
    set('bases-q', fc(bs.filter(b => !hi(b) && !own(b)).map(b => pt(b.ll, b, { id: b.id, st: b.state, hi: 0 }))))
    set(
      'aircraft',
      fc(
        day
          ? []
          : [...live.aircraft, ...live.squawks].map(a =>
              pt(a.ll, a, {
                trk: a.trk ?? 0,
                em: emergency(a) ? 1 : 0,
                key: ['tanker', 'isr', 'lift'].includes(a.class) ? 1 : 0,
              }),
            ),
      ),
    )
    set('ships', fc(day ? [] : live.ships.map(x => pt(x.ll, x, { big: x.k && x.k !== 'navy' ? 1 : 0 }))))
    set(
      'ship-trails',
      fc(
        day
          ? []
          : live.ships
              .filter(x => (x.trail?.length || 0) > 1)
              .map(x => ({ type: 'Feature', geometry: { type: 'LineString', coordinates: x.trail }, properties: {} })),
      ),
    )
    set('warnings', fc(day ? [] : live.warnings.map(x => pt(x.ll, x))))
    set('airports', fc(day ? [] : (live.airports || []).map(a => pt(a.ll, a, { st: airportState(a) }))))
    set(
      'diversions',
      fc(
        (live.diversions || [])
          .filter(d => !day || d.date === day)
          .map(d => pt(d.ll, d, { tb: d.kind === 'turnback' ? 1 : 0 })),
      ),
    )
    set('dark', fc(day ? [] : (live.darkShips || []).map(c => pt(c.ll, c, { n: c.count }))))
    set('loitering', fc(day ? [] : (live.loitering || []).map(x => pt(x.ll, x))))
  }, [live, ready, day, selBase, listed])

  /* the UK Navy's reports on ships, as far back as the reader asked: age is in days before the day the file was made */
  const ships = useShips(!strip).data
  const reports = useMemo(() => {
    const now = Date.parse((ships?.generated ?? '').slice(0, 10))
    return (ships?.reports ?? [])
      .map(x => ({ x, age: Math.max(0, Math.round((now - Date.parse(x.day)) / 864e5)) }))
      .filter(({ x, age }) => (day ? x.day === day : age < layers.age))
  }, [ships, day, layers.age])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    ;(m.getSource('incidents') as maplibregl.GeoJSONSource | undefined)?.setData({
      type: 'FeatureCollection',
      features: reports.map(({ x, age }) => ({
        type: 'Feature' as const,
        geometry: { type: 'Point' as const, coordinates: x.ll },
        properties: { json: JSON.stringify(x), age, on: age < 2 ? 1 : 0 },
      })),
    })
  }, [reports, ready])

  /* official alerts, on today's map only: the lake keeps the agencies' past alerts, but this file holds the open ones */
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    ;(m.getSource('alerts') as maplibregl.GeoJSONSource | undefined)?.setData({
      type: 'FeatureCollection',
      features:
        day || !alerts
          ? []
          : alerts.alerts.map((a, i) => ({
              type: 'Feature' as const,
              geometry: { type: 'Point' as const, coordinates: a.ll },
              properties: { json: JSON.stringify(a), o: -i }, // the newest drawn on top
            })),
    })
  }, [alerts, ready, day])

  /* the open base is drawn larger */
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    m.setLayoutProperty('bases', 'icon-size', steady(['case', ['==', ['get', 'id'], selBase || ''], 1.5, 1]))
    m.setLayoutProperty('bases-q', 'icon-size', ['case', ['==', ['get', 'id'], selBase || ''], 1.5, 0.8])
    if (selBase) setPeek(null)
  }, [selBase, ready])

  /* the picture on the ground, under the live layers, with a thin outline of what it covers */
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const edge = m.getSource('drape-edge') as maplibregl.GeoJSONSource | undefined
    if (!shown) {
      if (m.getLayer('drape')) m.setLayoutProperty('drape', 'visibility', 'none')
      edge?.setData(EMPTY)
      return
    }
    const [w, s, e, n] = shown.bounds,
      coordinates: [[number, number], [number, number], [number, number], [number, number]] = [
        [w, n],
        [e, n],
        [e, s],
        [w, s],
      ]
    const src = m.getSource('drape') as maplibregl.ImageSource | undefined
    if (src) src.updateImage({ url: shown.url, coordinates })
    else {
      m.addSource('drape', { type: 'image', url: shown.url, coordinates })
      m.addLayer({ id: 'drape', type: 'raster', source: 'drape', paint: { 'raster-fade-duration': 200 } }, 'drape-edge')
    }
    m.setLayoutProperty('drape', 'visibility', 'visible')
    edge?.setData({
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          properties: {},
          geometry: { type: 'Polygon', coordinates: [[...coordinates, coordinates[0]]] },
        },
      ],
    })
  }, [shown?.url, ready])

  /* a fire opened (on the map or from a list): fly to its first picture */
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !fire) return
    const b = fireImages(fire)[0].bounds
    const padding = wide
      ? {
          top: topRef.current + 52,
          bottom: free.bottom + 20,
          /* beside the open card, where there is room beside it */
          left: free.left + ((room?.free.w ?? 0) > 700 ? 400 : 60),
          right: free.right + 60,
        }
      : { top: 116, bottom: cardBottom + (card.current?.offsetHeight || 260) + 12, left: 24, right: 24 }
    show(b, padding, 1, 15, reduced() ? 0 : 1200)
  }, [focusKey, ready])

  /* lists outside the map open a fire here (a theatre's fires, the Ground page), or centre a place (a chokepoint) */
  useEffect(() => {
    const f = (e: Event) => {
      const d = (e as CustomEvent<Focus>).detail
      if (d?.kind === 'fire') setPeek({ kind: 'fire', x: d.x })
      else if (d?.kind === 'place') {
        setPeek(null)
        map.current?.flyTo({
          center: d.ll,
          zoom: d.zoom,
          padding: padded(),
          duration: reduced() ? 0 : 1200,
          essential: true,
        })
      }
    }
    addEventListener('ww-focus', f)
    return () => removeEventListener('ww-focus', f)
  }, [])

  /* flat or globe (the map's own button, or Settings) */
  useEffect(() => {
    const m = map.current
    if (m && ready) m.setProjection({ type: flat ? 'mercator' : 'globe' })
  }, [flat, ready])

  /* closer than the detailed shapes are drawn for, the basemap's own coast and borders show the country, and a rough outline over them
     would only be wrong */
  useEffect(() => {
    const m = map.current
    if (m && ready && basemap)
      m.setPaintProperty('country', 'line-opacity', ['interpolate', ['linear'], ['zoom'], 6.8, 1, 7.4, 0])
  }, [basemap, ready])
  useEffect(() => {
    const m = map.current
    if (m && ready && fine) (m.getSource('countries') as maplibregl.GeoJSONSource)?.setData(toFC(fine))
  }, [fine, ready])

  /* levels and the selected theatre, as feature state */
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !live) return
    m.removeFeatureState({ source: 'countries' })
    for (const [c, lv] of Object.entries(tintBy))
      m.setFeatureState({ source: 'countries', id: c }, rim ? { lvo: lv } : { [shade]: lv })
    /* the open theatre: its outline where live.json carries outlines, else today's lines (its first country, the rest dashed) */
    const drawn = outlines.features.some(f => f.properties!.id === sel)
    if (sel && !drawn)
      countriesOf(sel).forEach((c, i) =>
        m.setFeatureState({ source: 'countries', id: c }, i === 0 ? { sel: true } : { w: true }),
      )
    for (const c of blind) m.setFeatureState({ source: 'countries', id: c.map! }, { blind: true })
    for (const c of atWar) m.setFeatureState({ source: 'countries', id: c }, { war: true })
    /* beside an open place every other country is darker (landPaint) */
    for (const c of openLand) m.setFeatureState({ source: 'countries', id: c }, { own: true })
  }, [brief, live, sel, ready, back, blind, tintBy, outlines, shade, rim, atWar, openLand])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    ;(m.getSource('outlines') as maplibregl.GeoJSONSource)?.setData(outlines)
  }, [outlines, ready])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    ;(m.getSource('country') as maplibregl.GeoJSONSource)?.setData({
      type: 'FeatureCollection',
      features: countryShape ? [countryShape] : [],
    })
  }, [countryShape, ready])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    ;(m.getSource('lane') as maplibregl.GeoJSONSource)?.setData({
      type: 'FeatureCollection',
      features: laneShape ? [laneShape] : [],
    })
    ;(m.getSource('lane-incidents') as maplibregl.GeoJSONSource)?.setData({
      type: 'FeatureCollection',
      features: (laneId && laneFile?.id === laneId ? laneFile.incidents : []).map(x => ({
        type: 'Feature',
        properties: { day: x.day },
        geometry: { type: 'Point', coordinates: x.ll },
      })),
    })
  }, [laneShape, laneFile, laneId, ready])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const p = paints()
    const on = [sel, hovered].filter((x): x is string => !!x)
    m.setFilter('outlines', ['in', ['get', 'id'], ['literal', on]])
    m.setPaintProperty('outlines', 'line-color', ['case', ['==', ['get', 'id'], sel || ''], p.sel, p.line2])
    m.setPaintProperty('outlines', 'line-width', ['case', ['==', ['get', 'id'], sel || ''], 1.8, 1.5])
  }, [sel, hovered, ready, themeTick])

  /* camera */
  /* whole: the whole globe is in view, so it grows and shrinks with the space the panels leave. The reader's own zoom ends that, until
     they are back out. */
  const whole = useRef(true)
  /* what this render has the camera do: a page that opened frames its place, and a panel that opened at the same time adds nothing */
  const framed = useRef(false)
  const home = () => {
    const m = map.current
    if (!m) return
    whole.current = true
    m.flyTo({
      center: HOME,
      zoom: wholeZoom(m),
      padding: padded(),
      duration: reduced() ? 0 : 1200,
      essential: true,
    })
  }
  const frame = () => {
    const m = map.current
    if (!m || !ready) return
    whole.current = false
    const padding = padded(),
      around = strip ? padded(8) : padding // the strip is short: a place fills it, above the page's lip
    const duration = reduced() ? 0 : wall ? 3000 : undefined // the wall: a short move, then still (wall.tsx)
    const focus = route.v === 'theatre' ? route.id : route.v === 'signals' ? route.th : undefined // Signals filtered to a theatre shows that theatre
    const b = route.v === 'site' ? live?.bases.find(x => x.id === route.id) : undefined
    /* a site in its surroundings: the coast, the borders and the other sites near it, not the picture its page already shows */
    if (b) m.flyTo({ center: b.ll, zoom: strip ? 5.5 : 7, padding, duration: duration ?? 1400, essential: true })
    else if (laneId) {
      if (laneBox) show([...laneBox[0], ...laneBox[1]], around, strip ? 1 : 0.7, basemap ? 9 : 8, duration ?? 1100)
    } else if (countryId) {
      /* a small country fills the view too: Malta needs zoom 9, and only the basemap has a coastline worth it past 8 */
      if (countryBox) show(countryBox, around, strip ? 1 : 0.72, basemap ? 10.5 : 8, duration ?? 1100)
    } else if (focus) {
      /* a newer theatre has no view of its own in live.json yet: it is framed from its member countries' outline */
      const shape = outlines.features.find(f => f.properties!.id === focus)
      const v = live?.theatres[focus]?.view ?? (shape && bboxOf(shape.geometry)),
        c = th[focus]?.center ?? brief.newer?.find(t => t.id === focus)?.center
      if (v) show([...v[0], ...v[1]], around, strip ? 1 : 0.92, 6, duration ?? 1100)
      else if (c) m.flyTo({ center: c, zoom: 4, padding, duration, essential: true })
    } else if (route.v !== 'site') home()
  }
  /* the page on which the reader last turned or zoomed the globe: newer data for that page does not take it out of their hands */
  const held = useRef<typeof route | null>(null)
  const routeRef = useRef(route)
  routeRef.current = route
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const f = (e: { originalEvent?: unknown; reader?: boolean }) => {
      if (e.originalEvent || e.reader) held.current = routeRef.current
    }
    m.on('movestart', f)
    return () => {
      m.off('movestart', f)
    }
  }, [ready])
  useEffect(() => {
    if (held.current === route) return
    framed.current = true
    frame()
  }, [route, ready, live, outlines, tiny && basemap, countryBox, laneBox])
  /* a panel opened or closed, or the window changed: the middle of the view moves to the middle of what is free. The whole globe also
     takes the new size; a reader who had zoomed in keeps their scale. A flight under way starts again towards the new middle. */
  useEffect(() => {
    const m = map.current,
      also = framed.current
    framed.current = false
    if (!m || !ready || also) return
    if (!whole.current && m.isMoving()) return frame()
    const c = m.getCenter()
    m.easeTo({
      center: c,
      /* the globe is one size at every latitude; its zoom is not */
      zoom: whole.current && !flat ? wholeZoom(m) + Math.log2(cosd(c.lat) / cosd(HOME[1])) : m.getZoom(),
      padding: padded(),
      duration: reduced() ? 0 : 400,
      essential: true,
    })
  }, [free.left, free.right, free.bottom, room?.free.w, room?.free.h])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const f = (e: { originalEvent?: unknown; reader?: boolean }) => {
      if (!e.originalEvent && !e.reader) return
      const at = m.getZoom() - (flat ? 0 : Math.log2(cosd(m.getCenter().lat) / cosd(HOME[1])))
      whole.current = at <= wholeZoom(m) + 0.05
    }
    m.on('zoomend', f)
    return () => {
      m.off('zoomend', f)
    }
  }, [ready, flat])

  /* ---- the names: placed on every frame the camera moves, by the rule in names.ts ---- */
  /* what stands beside each theatre's name follows what the land is coloured by, and so does the order in which they are placed */
  const named = useMemo(() => {
    const danger = (id: string) =>
      places
        ? dangerFor(places, live?.outlines?.find(o => o.id === id)?.members.map(i => i.toLowerCase()) ?? [])?.ch
        : null
    const all = rows
      .filter(t => t.center && (!strip || t.id === sel) && short(t.name) !== countryLabel?.name)
      .map(t => {
        const s = stateOf(t),
          d = shade === 'danger' ? danger(t.id) : null
        return {
          t,
          says: figure(t, shade, d),
          token:
            shade === 'danger'
              ? '--risk'
              : shade === 'usual'
                ? '--happened'
                : { flaring: '--crit', warning: '--z3-text', watch: '--z2-text', steady: '--line2' }[s],
          hot: shade === 'warning' ? isTall(s) : shade === 'usual' && usualStep(t) === 2,
          size: shade === 'danger' ? (d ?? 0) : shade === 'usual' ? (timesUsual(t.warning) ?? 0) : 0,
        }
      })
    return shade === 'warning' ? all : all.sort((a, b) => +!!b.says - +!!a.says || b.size - a.size)
  }, [rows, shade, places, live, sel, strip, countryLabel])
  /* the quiet words: sites that look different, seas, straits and cities, each from the size of the globe where there is room for it */
  const quiet = useMemo(() => {
    const seas = new Set((live?.seas ?? []).map(x => x.name))
    return [
      ...(live?.bases ?? [])
        .filter(b => changed(b))
        .map(b => ({
          kind: 'base' as const,
          id: 'b' + b.id,
          ll: b.ll,
          /* the place, whole: "Bandar Abbas: 9th air base and naval base" is "Bandar Abbas", never "Bandar Abbas: 9th" */
          name: b.name.split(/:|,| air base| Air Base| missile base| naval base/)[0],
        })),
      ...(live?.seas ?? []).map(x => ({ kind: 'sea' as const, id: 's' + x.name, ll: x.ll, name: x.name })),
      ...(live?.chokepoints ?? [])
        .filter(x => !seas.has(x.name))
        .map(x => ({ kind: 'choke' as const, id: 'c' + x.name, ll: x.ll, name: x.name })),
      ...(live?.cities ?? []).map(x => ({ kind: 'city' as const, id: 't' + x.name, ll: x.ll, name: x.name })),
    ]
  }, [live])
  /* the marks that no name may cover: the sites that look different, and the ship reports as they are drawn, one by one or as a ring */
  const marks = useRef<{ ll: LonLat; r: number }[]>([])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const read = () => {
      const found: typeof marks.current = []
      /* the sites as they are drawn: the ones that look different, and an open theatre's others, smaller */
      for (const b of live?.bases ?? [])
        if (layers.bases && (changed(b) || (listed != null && b.theatres.includes(listed))))
          found.push({ ll: b.ll, r: changed(b) ? 9 : 6 })
      if (layers.incidents) {
        const had = new Set<string>()
        for (const f of m.querySourceFeatures('incidents')) {
          const ll = (f.geometry as GeoJSON.Point).coordinates as LonLat,
            n = f.properties!.point_count as number | undefined,
            key = ll.map(x => x.toFixed(2)).join()
          if (!had.has(key)) found.push({ ll, r: n ? ringOf(n) + 1 : RING + 2 })
          had.add(key)
        }
      }
      marks.current = found
      lay.current()
    }
    const loaded = (e: maplibregl.MapSourceDataEvent) => e.sourceId === 'incidents' && e.isSourceLoaded && read()
    read()
    m.on('sourcedata', loaded)
    m.on('moveend', read)
    return () => {
      m.off('sourcedata', loaded)
      m.off('moveend', read)
    }
  }, [ready, live, layers.bases, layers.incidents, reports, listed])
  const lay = useRef(() => {})
  const spots = useRef(new Map<string, number>())
  /* names and words are measured only when what they say changes */
  const size = useRef(new Map<string, { w: number; h: number; rim: number }>())
  /* the credit line opens and closes on its own */
  const credit = useRef({ w: 0, h: 0 })
  useEffect(() => {
    const el = box.current?.querySelector<HTMLElement>('.maplibregl-ctrl-attrib')
    if (!el || !ready) return
    const seen = new ResizeObserver(() => {
      credit.current = { w: el.offsetWidth, h: el.offsetHeight }
      lay.current()
    })
    seen.observe(el)
    return () => seen.disconnect()
  }, [ready])
  const [fonts, setFonts] = useState(0)
  useEffect(() => {
    document.fonts?.ready.then(() => setFonts(1))
  }, [])
  useLayoutEffect(() => {
    size.current.clear()
    for (const el of ov.current?.querySelectorAll<HTMLElement>('[data-name]') ?? []) {
      const figureOf = el.querySelector<HTMLElement>('[data-figure]')
      size.current.set(el.dataset.name!, {
        w: el.offsetWidth,
        h: el.offsetHeight,
        rim: el.offsetWidth - (figureOf ? figureOf.offsetWidth + 6 : 0) + 14,
      })
    }
    lay.current()
  }, [named, quiet, labels, countryLabel, fonts])
  /* closer in than the whole globe, the key lies on the land and gets a backing */
  const [soft, setSoft] = useState(false)
  useEffect(() => {
    const m = map.current,
      root = ov.current
    if (!m || !ready || !root) return
    const els = new Map([...root.querySelectorAll<HTMLElement>('[data-name]')].map(el => [el.dataset.name!, el]))
    const lead = new Map([...root.querySelectorAll<SVGLineElement>('[data-lead]')].map(el => [el.dataset.lead!, el]))
    const ring = root.querySelector<HTMLElement>('[data-ring]')
    const show = (el: HTMLElement, state: 'off' | 'on' | 'rim') => {
      if (el.dataset.at === state) return
      el.dataset.at = state
      el.inert = state === 'off' // a hidden name leaves the tab order too
    }
    const ll = new Map<string, LonLat>(named.map(({ t }) => [t.id, t.center!]))
    if (countryLabel) ll.set('country', countryLabel.at)
    const list: Name[] = []
    lay.current = () => {
      const { clientWidth: W, clientHeight: H } = m.getContainer(),
        c = m.getCenter(),
        middle: LonLat = [c.lng, c.lat],
        r = flat ? globeRadius(m.getZoom(), 0) : globeRadius(m.getZoom(), c.lat),
        eye = H / 2 / Math.tan((m.getVerticalFieldOfView() * Math.PI) / 360) / r
      const f = freeRef.current,
        globe = flat ? null : { x: (f.left + W - f.right) / 2, y: (topRef.current + H - f.bottom) / 2, r }
      const at = (p: LonLat) => {
        const up = flat ? 1 : facing(p, middle, eye)
        if (up > 0) return { ...m.project(p), up }
        const [x, y] = towards(p, middle)
        return { x: globe!.x + x * r, y: globe!.y + y * r, up }
      }
      const area: Box = [
        f.left + 4,
        wall ? H * 0.1 : wide ? tools.top + dockH + 6 : strip ? 2 : 64, // the wall's caption, the tools with their key, the phone's key
        W - f.right - 4,
        H - f.bottom - (strip ? 14 : 4),
      ]
      /* the zoom buttons, and the credit line in the other corner */
      const foot = H - f.bottom,
        taken: Box[] = [[f.left, foot - credit.current.h - 14, f.left + credit.current.w + 18, foot]]
      if (wide && !wall) taken.push([W - f.right - 56, foot - 200, W - f.right, foot])
      const covered = marks.current.flatMap(({ ll, r }): Box[] => {
        const p = at(ll)
        return p.up > 0 ? [[p.x - r, p.y - r, p.x + r, p.y + r]] : []
      })
      list.length = 0
      if (countryLabel && !small) list.push({ id: 'country', w: 0, h: 0, pill: true, hot: true })
      for (const { t, says, hot } of named) list.push({ id: t.id, w: 0, h: 0, pill: !!says, hot })
      for (const n of list) Object.assign(n, size.current.get(n.id))
      const placed = place(
        list.filter(n => n.w),
        id => at(ll.get(id)!),
        { area, taken, marks: covered, globe },
        spots.current,
        countryLabel ? 'country' : sel,
      )
      for (const n of list) {
        const el = els.get(n.id),
          p = placed.get(n.id),
          line = lead.get(n.id)
        if (!el) continue
        show(el, !p ? 'off' : p.rim != null ? 'rim' : 'on')
        line?.setAttribute('visibility', p?.line ? 'visible' : 'hidden')
        if (!p) continue
        el.style.transform = `translate3d(${Math.round(p.x * 2) / 2}px, ${Math.round(p.y * 2) / 2}px, 0)`
        if (p.rim != null) el.style.setProperty('--way', `${p.rim}rad`)
        if (p.line) ['x1', 'y1', 'x2', 'y2'].forEach((k, i) => line?.setAttribute(k, p.line![i].toFixed(1)))
      }
      /* then the quiet words, each in its one spot, in what is left */
      const next: Word[] = []
      for (const q of quiet) {
        const s = size.current.get(q.id)
        if (!s || strip || r < FROM[q.kind] || (q.kind === 'base' ? !layers.bases : !layers.names)) continue
        const p = at(q.ll)
        if (p.up < 0.12) continue
        const x = q.kind === 'base' ? p.x + 13 : q.kind === 'city' ? p.x - 2 : p.x - s.w / 2,
          y = q.kind === 'choke' ? p.y + 12 : p.y - s.h / 2,
          word: Word = { id: q.id, x, y, w: s.w, h: s.h }
        next.push(q.kind === 'city' ? { ...word, dot: DOT, flip: p.x + 2 - s.w } : word)
      }
      const names = list.flatMap((n): Box[] => {
        const p = placed.get(n.id)
        return p ? [[p.x, p.y, p.x + (p.rim != null ? n.rim! : n.w), p.y + n.h]] : []
      })
      const seen = words(next, area, [...taken, ...names], covered)
      const where = new Map(next.map(x => [x.id, x.y]))
      for (const q of quiet) {
        const el = els.get(q.id),
          at = seen.get(q.id)
        if (!el) continue
        show(el, at ? 'on' : 'off')
        if (!at) continue
        el.dataset.side = at.flip ? 'left' : 'right'
        el.style.transform = `translate3d(${at.x.toFixed(1)}px, ${where.get(q.id)!.toFixed(1)}px, 0)`
      }
      if (ring) {
        const p = at([+ring.dataset.lon!, +ring.dataset.lat!])
        show(ring, p.up > 0 ? 'on' : 'off')
        ring.style.transform = `translate3d(${p.x}px, ${p.y}px, 0)`
      }
      setSoft(flat || m.getZoom() > wholeZoom(m) + 0.32)
    }
    lay.current()
    const each = () => lay.current()
    m.on('move', each)
    m.on('resize', each)
    return () => {
      m.off('move', each)
      m.off('resize', each)
    }
  }, [
    ready,
    sel,
    named,
    quiet,
    flat,
    free.left,
    free.right,
    free.bottom,
    dockH,
    tools.top,
    wide,
    labels,
    strip,
    countryLabel,
    peek,
    layers.names,
    layers.bases,
  ])
  /* a flight ends: every name may take the best spot again */
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const settle = (e: { originalEvent?: unknown }) => {
      if (e.originalEvent) return
      spots.current.clear()
      lay.current()
    }
    m.on('moveend', settle)
    return () => {
      m.off('moveend', settle)
    }
  }, [ready])
  const zoom = (d: number) =>
    map.current?.easeTo({ zoom: map.current.getZoom() + d, duration: reduced() ? 0 : 320 }, { reader: true })
  /* what is on the map, said in the Layers panel */
  const n = (x: number) => x.toLocaleString('en-US')
  const differ = (live?.bases ?? []).filter(changed).length
  const choices = {
    layers,
    set: onLayers ?? (() => {}),
    shade,
    onShade: byCountry ? onShade : undefined,
    says: !live
      ? {}
      : {
          incidents: ships ? `${n(reports.length)} reports to the UK Navy in ${layers.age} days` : undefined,
          bases: `${n(differ)} of ${n(live.bases.length)}, from radar satellites`,
          quiet: `${n(live.bases.length - differ)} that look as usual`,
          war: `${n(atWar.length)} countries, whatever the next four weeks say`,
          aircraft: `${n(live.aircraft.length + live.squawks.length)} heard in the last hour`,
          ships: `${n(live.ships.length)}, from the weekly fleet tracker`,
          dark: `${n((live.darkShips ?? []).reduce((a, x) => a + (x.count || 1), 0))} seen on radar with no transponder`,
          fires: `${n(live.fires.length)} places, from NASA`,
          alerts: alerts ? `${n(alerts.alerts.length)}: earthquakes, outbreaks, internet outages` : undefined,
          airports: `${n((live.airports ?? []).length)}, orange where departures fell`,
          warnings: `${n(live.warnings.length)} areas that ships are told to avoid`,
          blind: `${n(blind.length)} countries, hatched in grey`,
        },
    table: shadeRows.length > 0 && (
      <ChartTable
        label={`Countries by ${SHADES[shade].name.toLowerCase()} and sight`}
        head={['Country', SHADES[shade].name, 'Sight']}
        rows={shadeRows}
      />
    ),
  }
  /* what the key lists: the marks that are on the map now */
  const marksOn = LAYERS.filter(
    ([k]) =>
      k !== 'names' && layers[k] && (k === 'incidents' ? reports.length > 0 : k === 'war' ? atWar.length > 0 : true),
  ).map(l => l[0])
  const ctl =
    'grid h-8 w-8 max-[899px]:h-11 max-[899px]:w-11 place-items-center text-fg2 transition-colors duration-hover hover:bg-s2 hover:text-fg'

  return (
    <div className={`absolute inset-0 select-none overflow-hidden bg-bg ${strip ? 'ww-strip' : ''}`}>
      <div
        ref={box}
        style={{ position: 'absolute', inset: 0 }}
        role="region"
        aria-label="Map of the watched theatres. Every theatre on it is also listed on the board."
      />
      {/* on a phone the labels never draw under the header, even mid-flight while the collision pass catches up */}
      <div
        ref={ov}
        className="pointer-events-none absolute inset-0"
        style={{ ['--lbl' as string]: labels, clipPath: wide || strip ? undefined : 'inset(60px 0 0 0)' }}
      >
        {/* a ring round what the open card is about: a list can open a fire or a ship whose layer is off */}
        {(peek || (tiny && countryLabel)) && (
          <span
            data-ring
            data-at="off"
            data-lon={peek ? peek.x.ll[0] : countryLabel!.at[0]}
            data-lat={peek ? peek.x.ll[1] : countryLabel!.at[1]}
            className="absolute left-0 top-0 data-[at=off]:invisible"
          >
            <i
              aria-hidden
              className="block h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-sel shadow-[0_0_0_1px_var(--bg)]"
            />
          </span>
        )}
        <svg aria-hidden className="absolute inset-0 h-full w-full" strokeWidth={1}>
          {countryLabel && <line data-lead="country" visibility="hidden" stroke="var(--sel)" />}
          {named.map(({ t, token }) => (
            <line
              key={t.id}
              data-lead={t.id}
              visibility="hidden"
              stroke={sel === t.id ? 'var(--sel)' : `var(${token})`}
              strokeOpacity={0.85}
            />
          ))}
        </svg>
        {quiet.map(q => (
          <span
            key={q.id}
            data-name={q.id}
            data-at="off"
            data-kind={q.kind}
            className={`absolute left-0 top-0 whitespace-nowrap [text-shadow:0_0_3px_var(--bg),0_0_3px_var(--bg)] data-[at=off]:invisible ${QUIET[q.kind]}`}
          >
            {q.kind === 'city' && <i aria-hidden className="h-1 w-1 rounded-full bg-fg2" />}
            {q.name}
          </span>
        ))}
        {/* the open country's name goes first. A theatre of the same name steps aside: one place, one name */}
        {countryLabel && !small && (
          <span
            data-name="country"
            data-at="off"
            className={`${NAME_BOX} rounded-full bg-sel px-2 font-medium text-selink`}
          >
            {countryLabel.name}
          </span>
        )}
        {named.map(({ t, says, token }) => {
          const on = sel === t.id,
            lit = !on && hovered === t.id,
            dim = !on && !!(sel || countryId) // a place is open, and this is not it
          return (
            <button
              key={t.id}
              data-name={t.id}
              data-at="off"
              data-kind="theatre"
              onClick={() => onPick({ v: 'theatre', id: t.id })}
              aria-current={on ? 'true' : undefined}
              onPointerEnter={e => {
                if (e.pointerType === 'mouse') hoverTheatre(t.id)
              }}
              onPointerLeave={() => hoverTheatre(null)}
              className={`tap group ${NAME_BOX} rounded-full transition-colors duration-hover ${
                on
                  ? 'bg-sel px-2 font-medium text-selink'
                  : says || lit
                    ? `border px-2 font-medium text-fg ${lit ? 'bg-s3' : 'bg-[color-mix(in_oklab,var(--bg)_84%,transparent)] hover:bg-s3'}`
                    : 'px-1 text-fg2 [text-shadow:0_0_3px_var(--bg),0_0_3px_var(--bg)] hover:text-fg'
              } ${dim ? (says ? '!text-fg2 hover:!text-fg' : 'opacity-60 hover:opacity-100') : ''}`}
              style={
                !on && (says || lit)
                  ? {
                      borderColor: lit
                        ? 'var(--fg)'
                        : dim
                          ? `color-mix(in srgb, var(${token}) 50%, var(--bg))`
                          : `var(${token})`,
                    }
                  : undefined
              }
            >
              {/* at the rim: which way the place lies, behind the globe */}
              <svg
                aria-hidden
                width={8}
                height={8}
                viewBox="0 0 10 10"
                className="hidden shrink-0 rotate-[var(--way)] group-data-[at=rim]:block"
              >
                <path d="M1 1l8 4-8 4z" fill="currentColor" />
              </svg>
              <span aria-hidden className="contents">
                {t.now && (on || says) && <NowMark now={t.now} word={false} className={on ? '!text-selink' : ''} />}
                {short(t.name)}
                {says && (
                  <b data-figure className="num font-semibold group-data-[at=rim]:hidden">
                    {says}
                  </b>
                )}
              </span>
              <span className="sr-only">{`${t.name}, ${levelSay(t)}`}</span>
            </button>
          )
        })}
      </div>
      {tip && (
        <div
          className="pointer-events-none absolute z-raised max-w-[280px] rounded-r2 border border-line2 bg-[color-mix(in_oklab,var(--s1)_95%,transparent)] px-2 py-1 text-2xs text-fg shadow-[var(--shadow)]"
          style={{ left: tip.x + 14, top: tip.y + 14 }}
        >
          {tip.text.map((x, i) => (
            <span key={i} className={`block truncate leading-snug ${i ? 'text-fg2' : 'text-xs font-medium'}`}>
              {x}
            </span>
          ))}
        </div>
      )}
      {big && <Lightbox img={big} onClose={() => setBig(null)} />}
      {/* everything that stands still over the map keeps to its free part */}
      <div
        className="pointer-events-none absolute top-0 [&>*]:pointer-events-auto"
        style={{ left: free.left, right: free.right, bottom: free.bottom }}
      >
        {wide && live && !wall && (
          <div
            ref={dock}
            role="group"
            aria-label="Map layers and legend"
            className="!pointer-events-none absolute z-raised grid justify-items-center gap-1 [&>*]:pointer-events-auto"
            style={{ left: tools.left + 14, right: tools.right + 14, top: tools.top }}
          >
            <MapBar {...choices} bare={room?.shadesInLayers} />
            {(room?.key ?? true) && <MapKey land={landKey} marks={marksOn} soft={soft} />}
          </div>
        )}
        {/* the phone's full map always says what its colours mean; they are chosen under Layers, with everything else */}
        {!wide && live && !wall && !strip && !imgs.length && (
          <div
            ref={dock}
            className={`absolute left-4 top-[66px] z-raised max-w-[calc(100%-84px)] rounded-r3 px-3 py-2 text-2xs text-fg2 shadow-[var(--shadow)] ${glass}`}
          >
            <p className="mb-1 font-medium text-fg">{SHADES[shade].name}</p>
            {landKey}
          </div>
        )}
        {!wide && live && !wall && !strip && (
          <button
            onClick={() => setSheet(true)}
            aria-label={`Map layers, ${marksOn.length} shown`}
            aria-haspopup="dialog"
            className={`absolute right-4 top-[66px] z-raised grid h-11 w-11 place-items-center rounded-full text-fg2 shadow-[var(--shadow)] ${glass}`}
          >
            <LayersIcon size={18} />
          </button>
        )}
        {!wide && <LayerSheet {...choices} open={sheet} onClose={() => setSheet(false)} />}
        {imgs.length > 0 && !strip && (
          <div
            role="group"
            aria-label="Satellite picture on the map"
            className={`absolute z-raised flex items-center gap-0.5 overflow-x-auto rounded-r2 p-1 text-2xs shadow-[var(--shadow)] ${glass}`}
            style={{ left: wide ? 14 : 16, top: wide ? tools.top + dockH + 8 : 66, maxWidth: 'calc(100% - 72px)' }}
          >
            <ImageIcon size={14} className="mx-2 shrink-0 text-fg3" />
            {imgs.map(i => (
              <button
                key={i.key}
                aria-pressed={shown?.key === i.key}
                onClick={() => setImgKey(i.key)}
                title={i.caption}
                className={`shrink-0 whitespace-nowrap rounded-r2 px-2 py-1 ${shown?.key === i.key ? 'bg-sel text-selink' : 'text-fg2 hover:bg-s2 hover:text-fg'}`}
              >
                {i.label}
              </button>
            ))}
            <button
              aria-pressed={!shown}
              onClick={() => setImgKey('off')}
              className={`shrink-0 rounded-r2 px-2 py-1 ${!shown ? 'bg-sel text-selink' : 'text-fg2 hover:bg-s2 hover:text-fg'}`}
            >
              Off
            </button>
            {shown && (
              <span className="num shrink-0 whitespace-nowrap px-2 font-mono text-2xs text-fg3">
                {shortDate(shown.date)}
              </span>
            )}
          </div>
        )}
        {peek && (
          <PeekCard
            p={peek}
            cardRef={card}
            onClose={() => setPeek(null)}
            onPick={r => {
              setPeek(null)
              onPick(r)
            }}
            brief={brief}
            shown={shown}
            onShow={setImgKey}
            onEnlarge={setBig}
            style={{
              left: wide ? 14 : 8,
              bottom: cardBottom,
              maxWidth: wide ? 'min(360px, calc(100% - 72px))' : 'calc(100% - 16px)',
              maxHeight: `calc(100% - ${cardBottom + (wide ? top + 12 : 116)}px)`,
            }}
          />
        )}
        {/* bottom right, above the timeline, so the legend chips can take the map's full width */}
        {(wide || !peek) && !wall && !strip && (
          <div
            data-map-part="zoom"
            className={`absolute z-raised flex flex-col overflow-hidden rounded-r2 ${glass.replace('border-line', 'border-edge')}`}
            style={{ right: wide ? 14 : 16, bottom: wide ? 24 : 16 }}
          >
            <button aria-label="Zoom in" title="Zoom in" onClick={() => zoom(1)} className={ctl}>
              <Plus size={14} />
            </button>
            <button
              aria-label="Zoom out"
              title="Zoom out"
              onClick={() => zoom(-1)}
              className={`${ctl} border-t border-line`}
            >
              <Minus size={14} />
            </button>
            {wide && (
              <button
                aria-label="Whole world"
                title="Whole world"
                onClick={home}
                className={`${ctl} border-t border-line`}
              >
                <Scan size={14} />
              </button>
            )}
            {wide && onFlat && (
              <button
                aria-label={flat ? 'Show as a globe' : 'Show as a flat map'}
                title={flat ? 'Globe' : 'Flat map'}
                onClick={() => onFlat(!flat)}
                className={`${ctl} border-t border-line`}
              >
                {flat ? <Globe size={14} /> : <MapIcon size={14} />}
              </button>
            )}
            {/* World's map alone: every panel closes to its bar, and the same button brings back what was open */}
            {only && (
              <button
                aria-label="Only the map"
                aria-pressed={only.on}
                aria-keyshortcuts="\\"
                title={only.on ? 'Bring the panels back (\\)' : 'Only the map (\\)'}
                onClick={only.toggle}
                className={`${ctl} border-t border-line`}
              >
                {only.on ? <Shrink size={14} /> : <Expand size={14} />}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

/* ---------------------------------------------------------------- basemap (optional) */
/* basemap.pmtiles is cut monthly by the workflow from the Protomaps world build (OpenStreetMap, z0 to 6). When it is there,
   its water draws over the coarse Natural Earth coastline, under the relief, and its roads and towns show from zoom 6. When it is not, the map
   stays as it is. */
async function tryBasemap(m: maplibregl.Map) {
  const url = asset('basemap.pmtiles')
  try {
    const p = new PMTiles(url)
    const h = await p.getHeader()
    pmtiles.add(p)
    m.addSource('bm', {
      type: 'vector',
      url: 'pmtiles://' + url,
      attribution:
        '<a href="https://openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a>, <a href="https://protomaps.com" target="_blank" rel="noreferrer">Protomaps</a>',
      maxzoom: h.maxZoom,
    })
    m.addLayer(
      {
        id: 'bm-urban',
        type: 'fill',
        source: 'bm',
        'source-layer': 'landuse',
        minzoom: 6,
        filter: ['in', ['get', 'kind'], ['literal', ['residential', 'industrial', 'commercial', 'military']]],
        paint: {},
      },
      'earth',
    )
    m.addLayer({ id: 'bm-water', type: 'fill', source: 'bm', 'source-layer': 'water', paint: {} }, 'earth')
    /* the basemap's own country borders take over from the coarse outlines as the map zooms in (the detailed outlines are no longer
       fetched when the basemap is there, audit P4) */
    m.addLayer(
      {
        id: 'bm-borders',
        type: 'line',
        source: 'bm',
        'source-layer': 'boundaries',
        minzoom: 3,
        filter: ['any', ['==', ['get', 'kind'], 'country'], ['<=', ['to-number', ['get', 'kind_detail'], 99], 2]],
        paint: {},
      },
      'borders',
    )
    m.addLayer(
      {
        id: 'bm-roads',
        type: 'line',
        source: 'bm',
        'source-layer': 'roads',
        minzoom: 5,
        filter: ['in', ['get', 'kind'], ['literal', ['highway', 'major']]],
        paint: {},
      },
      'borders',
    )
    paintBasemap(m)
    return true
  } catch {
    return false // no basemap in this deploy (local dev, or the monthly cut failed): the Natural Earth map is complete on its own
  }
}
function paintBasemap(m: maplibregl.Map) {
  if (!m.getLayer('bm-water')) return
  m.setPaintProperty('bm-water', 'fill-color', css('--ocean'))
  m.setPaintProperty('bm-urban', 'fill-color', css('--land2'))
  m.setPaintProperty('bm-urban', 'fill-opacity', 0.6)
  m.setPaintProperty('bm-roads', 'line-color', css('--border'))
  m.setPaintProperty('bm-borders', 'line-color', css('--border'))
  m.setPaintProperty('bm-borders', 'line-width', 0.7)
  m.setPaintProperty('bm-borders', 'line-opacity', ['interpolate', ['linear'], ['zoom'], 3, 0, 4.5, 1])
  m.setPaintProperty('borders', 'line-opacity', ['interpolate', ['linear'], ['zoom'], 3, 1, 4.5, 0])
  m.setPaintProperty('bm-roads', 'line-width', ['interpolate', ['linear'], ['zoom'], 5, 0.3, 10, 1.2])
}

/* ---------------------------------------------------------------- peek cards */
const cap = (x: string) => x[0].toUpperCase() + x.slice(1)
/* a country under the pointer: its name, what is happening there, its level where that is shown, and a word where the map hatches it */
function countryTip(c: CountryRow, hatched: boolean): string[] {
  /* level undefined: not shown yet; null: shown, but too little to read */
  const bits = [
    c.level
      ? `Standing danger: ${levelWord(c.level).toLowerCase()}`
      : c.level === null && !hatched
        ? 'Not enough to read'
        : '',
    c.tw ? `${c.tw} ${c.tw === 1 ? 'tripwire' : 'tripwires'} on` : '',
    hatched ? `${NAME} sees little here` : '',
  ].filter(Boolean)
  return [c.name, ...bits]
}
/* a theatre: its name, its status, then "47 attacks in four weeks, usually 60" */
function theatreTip(t: BriefTheatre): string[] {
  const n = attacksLine(t.warning)
  const count = n?.replace(/ (attacks?),/, ' $1 in four weeks,')
  return [short(t.name), cap(levelSay(t)), ...(count ? [count] : [])]
}
/* any mark: what it is, then one line about it */
function markTip(f: maplibregl.MapGeoJSONFeature): string[] {
  const id = f.layer.id,
    n = f.properties!.point_count as number | undefined
  if (id === 'aircraft-cluster') return [`${n} aircraft`, 'Press to go closer']
  if (id === 'bases-q-cluster') return [`${n} sites, none changed`, 'Press to go closer']
  if (id === 'incidents-n') return [`${n} ship reports`, 'Press to go closer']
  const x = JSON.parse(f.properties!.json)
  switch (id) {
    case 'bases':
    case 'bases-q':
      return [x.name.split(',')[0], baseWord(x.state, x.part)]
    case 'fires':
      return [x.site ? 'Heat near ' + x.site : fireWord(x.class), `${Math.round(x.mw)} megawatts, ${shortDate(x.date)}`]
    case 'aircraft':
      return [x.call || x.hex || 'Military aircraft', (x.d || '').replace(/\s*\(.*\)$/, '') || x.t || ''].filter(
        Boolean,
      )
    case 'ships':
      return [x.name, x.loc || ''].filter(Boolean)
    case 'airports':
      return [x.name, `${x.departures} departures, usually ${Math.round(x.usual)}`]
    case 'diversions':
      return [x.call, `${x.kind === 'turnback' ? 'Turned back' : 'Diverted to ' + x.landed}, ${shortDate(x.date)}`]
    case 'dark':
      return [
        `${x.count} ${x.count === 1 ? 'ship' : 'ships'} with no transponder`,
        `Seen on radar, ${shortDate(x.date)}`,
      ]
    case 'loitering':
      return [x.name || 'A carrier vessel', `Loitering for ${x.hours} hours`]
    case 'incidents':
      return [x.what, `${x.where}, ${shortDate(x.day)}`]
    case 'alerts':
      return alertTip(x)
    default:
      return [`Sea warning ${x.id}`]
  }
}
/* an official alert: its kind, then the agency with its own level, and where */
function alertTip(a: MapAlert): string[] {
  const where = a.countries.length > 1 ? `${a.countries.length} countries` : a.countries[0]?.name
  return [cap(a.kind), [[a.source, a.level].filter(Boolean).join(' '), where].filter(Boolean).join(', ')]
}
function PeekCard({
  p,
  cardRef,
  onClose,
  onPick,
  brief,
  style,
  shown,
  onShow,
  onEnlarge,
}: {
  p: Peek
  cardRef: React.RefObject<HTMLDivElement | null>
  onClose: () => void
  onPick: (r: Route) => void
  brief: Brief
  style: React.CSSProperties
  shown: SatImage | null
  onShow: (key: string) => void
  onEnlarge: (i: SatImage) => void
}) {
  const name = (id?: string) => brief.theatres.find(t => t.id === id)?.name || ''
  const { units } = usePrefs().prefs
  const row = 'mt-1 text-xs leading-snug text-fg2'
  let icon,
    title: string,
    sub: string,
    body: React.ReactNode,
    action: [string, Route] | null = null
  if (p.kind === 'base') {
    const b = p.x,
      [, col] = baseState(b.state)
    icon = <Satellite size={15} style={{ color: col }} />
    title = b.name
    sub = `${baseWord(b.state, b.part)}${b.last ? ` · last pass ${shortDate(b.last)}` : ''}`
    body = (
      <div className="mt-2 flex gap-3">
        {b.thumb && <img src={asset(b.thumb)} alt="" className="h-16 w-16 shrink-0 rounded-r3 object-cover" />}
        <p className={row}>{b.why}</p>
      </div>
    )
    action = ['Open site', { v: 'site', id: b.id }]
  } else if (p.kind === 'fire') {
    const f = p.x,
      imgs = fireImages(f),
      v = f.images?.v
    icon = <Flame size={15} style={{ color: heatColour(f.score, f.class) }} />
    title = f.site ? `Heat near ${f.site}` : fireWord(f.class)
    sub = `${Math.round(f.mw)} MW · ${shortDate(f.date)}${f.time ? ' ' + f.time.slice(11, 16) + ' UTC' : ''}${f.night ? ', night' : ''} · NASA VIIRS`
    const link =
      'inline-flex items-center gap-1 rounded-r1 border border-line px-2 py-1 text-2xs text-fg2 hover:bg-s2 hover:text-fg'
    body = (
      <>
        <p className={`${row} line-clamp-3`}>{f.why || fireWord(f.class)}</p>
        <div className="mt-2 text-2xs text-fg3">
          {f.images
            ? `Sentinel-2 close-up${v === 'scar' ? ': burn scar seen' : v === 'none' ? ': no burn scar seen' : ''}, and that day's VIIRS pass`
            : "That day's satellite pass"}
        </div>
        <div className="mt-1 grid grid-cols-4 gap-2">
          {imgs.map(i => (
            <SatThumb
              key={i.key}
              i={i}
              on={shown?.key === i.key}
              onShow={() => (shown?.key === i.key ? onEnlarge(i) : onShow(i.key))}
              ring={i.key === 'viirs' ? 6 : 12}
            />
          ))}
        </div>
        <div className="mt-2 flex flex-wrap gap-2">
          <a className={link} href={copernicusUrl(f.ll, f.date)} target="_blank" rel="noreferrer">
            Sentinel-2 <ExternalLink size={11} />
          </a>
          <a className={link} href={copernicusUrl(f.ll, f.date, '6-SWIR')} target="_blank" rel="noreferrer">
            Infrared <ExternalLink size={11} />
          </a>
          <a className={link} href={worldviewUrl(f.ll, f.date)} target="_blank" rel="noreferrer">
            NASA Worldview <ExternalLink size={11} />
          </a>
        </div>
        <p className="mt-1 text-2xs leading-snug text-fg3">
          Tap a picture to lay it on the map, again to enlarge. {f.images ? 'Close-ups 2.5 km across; ' : ''}VIIRS 26 km
          across, NASA GIBS.{f.images ? ' Contains modified Copernicus Sentinel data.' : ''}
        </p>
      </>
    )
    if (f.theatre) action = [`Open ${name(f.theatre)}`, { v: 'theatre', id: f.theatre, tab: 'ground' }]
  } else if (p.kind === 'air') {
    const a = p.x,
      model = (a.d || '').replace(/\s*\(.*\)$/, ''),
      role = ROLE[a.class] || ROLE.other
    icon = <Plane size={15} className="text-cool" />
    title = a.call || a.hex || 'Military aircraft'
    sub = [model || a.t, a.o || a.ct].filter(Boolean).join(' · ')
    const alt = typeof a.alt === 'number' ? fmtAlt(a.alt, units) : ''
    const facts: [string, string][] = (
      [
        ['Role', role[0]],
        ['Type', [model, a.t && `(${a.t})`].filter(Boolean).join(' ')],
        ['Operator', a.o || ''],
        ['Registered in', a.ct || ''],
        ['Tail number', a.r || ''],
        [
          'Flying',
          [alt, a.gs != null && fmtSpeed(a.gs, units), a.trk != null && `track ${Math.round(a.trk)}°`]
            .filter(Boolean)
            .join(', '),
        ],
        ['Squawk', a.sq ? a.sq + (emergency(a) ? ' (emergency)' : '') : ''],
      ] as [string, string][]
    ).filter(f => f[1])
    const link =
      'inline-flex items-center gap-1 rounded-r1 border border-line px-2 py-1 text-2xs text-fg2 hover:bg-s2 hover:text-fg'
    body = (
      <>
        <p className={row}>{role[1]}</p>
        <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-2xs leading-snug">
          {facts.map(([k, v]) => (
            <Fragment key={k}>
              <dt className="text-fg3">{k}</dt>
              <dd className="min-w-0 text-fg2">{v}</dd>
            </Fragment>
          ))}
        </dl>
        {a.rt && <p className="mt-1 text-2xs leading-snug text-fg3">{a.rt[0].toUpperCase() + a.rt.slice(1)}.</p>}
        {a.hex && (
          <div className="mt-2 flex flex-wrap gap-2">
            <a className={link} href={`https://globe.adsb.lol/?icao=${a.hex}`} target="_blank" rel="noreferrer">
              Track on adsb.lol <ExternalLink size={11} />
            </a>
          </div>
        )}
      </>
    )
    if (a.th && name(a.th)) action = [`Open ${name(a.th)}`, { v: 'theatre', id: a.th, tab: 'ground' }]
  } else if (p.kind === 'ship') {
    const x = p.x
    icon = <Ship size={15} className="text-cool" />
    title = x.name
    sub = [x.k, x.flag, x.loc].filter(Boolean).join(' · ')
    body = <p className={row}>{x.note || x.tx || (x.dest ? `Bound for ${x.dest}` : '')}</p>
    if (x.th && name(x.th)) action = [`Open ${name(x.th)}`, { v: 'theatre', id: x.th, tab: 'ground' }]
  } else if (p.kind === 'airport') {
    const a = p.x,
      low = airportState(a) === 2
    icon = (
      <PlaneLanding size={15} style={{ color: low ? 'var(--z3)' : airportState(a) ? 'var(--z2)' : 'var(--fg3)' }} />
    )
    title = a.name
    sub = `${a.icao} · airline flights, ${shortDate(a.date)} · adsb.lol archive`
    const week = [
      a.divertedAway && `${a.divertedAway} diverted away`,
      a.divertedIn && `${a.divertedIn} diverted in`,
      a.turnbacks && `${a.turnbacks} turned back`,
      a.holds && `${a.holds} held before landing`,
      a.bizjets && `${a.bizjets} business-jet departures${a.bizjetsOut ? `, ${a.bizjetsOut} abroad` : ''}`,
    ].filter(Boolean)
    body = (
      <>
        <p className={row}>
          <span className="num font-medium" style={{ color: low ? 'var(--z3-text)' : undefined }}>
            {a.departures}
          </span>{' '}
          departures, against a usual {Math.round(a.usual)} a day over the four weeks before.
        </p>
        <p className={row}>Last 7 days: {week.length ? week.join(', ') : 'no diversions, turnbacks or holds'}.</p>
        <p className="mt-1 text-2xs leading-snug text-fg3">
          Not tested yet: shown on the map and in the tripwires, kept out of the score until a test on past events
          passes.
        </p>
      </>
    )
    if (a.theatre && name(a.theatre))
      action = [`Open ${name(a.theatre)}`, { v: 'theatre', id: a.theatre, tab: 'ground' }]
  } else if (p.kind === 'divert') {
    const d = p.x,
      tb = d.kind === 'turnback'
    icon = <Plane size={15} style={{ color: 'var(--z2)' }} />
    title = tb ? `${d.call} turned back` : `${d.call} diverted to ${d.landed}`
    sub = [d.type, `${shortDate(d.date)} ${utcTime(d.time)}`].filter(Boolean).join(' · ')
    body = (
      <p className={row}>
        {tb
          ? `Took off from ${d.from} and landed back there.`
          : `Flying ${d.from} to ${d.planned}, it came down towards ${d.planned} and landed at ${d.landed} instead.`}{' '}
        Airline flights seen in the adsb.lol archive, a day behind.
      </p>
    )
    if (d.theatre && name(d.theatre))
      action = [`Open ${name(d.theatre)}`, { v: 'theatre', id: d.theatre, tab: 'ground' }]
  } else if (p.kind === 'dark') {
    const c = p.x
    icon = <Radar size={15} className="text-fg2" />
    title = `${c.count} ${c.count === 1 ? 'ship' : 'ships'} with no AIS`
    sub = `Sentinel-1 radar, ${shortDate(c.date)} · Global Fishing Watch`
    body = (
      <p className={row}>
        Radar saw {c.count === 1 ? 'a vessel' : 'vessels'} in this 10 km square that sent no AIS signal: a ship hiding
        where it goes, or one too small to carry AIS. The latest pass, about five days behind.
      </p>
    )
    if (c.theatre && name(c.theatre))
      action = [`Open ${name(c.theatre)}`, { v: 'theatre', id: c.theatre, tab: 'ground' }]
  } else if (p.kind === 'loiter') {
    const x = p.x
    icon = <Anchor size={15} className="text-fg2" />
    title = x.name || 'A carrier vessel loitering'
    sub = [x.type.replace(/_/g, ' '), x.flag, `from ${shortDate(x.start.slice(0, 10))}`].filter(Boolean).join(' · ')
    body = (
      <p className={row}>
        Slowed or drifted at sea for {x.hours} {x.hours === 1 ? 'hour' : 'hours'}: how ship-to-ship transfers, and
        waiting out a threat, look on AIS. Global Fishing Watch, about five days behind.
      </p>
    )
    if (x.theatre && name(x.theatre))
      action = [`Open ${name(x.theatre)}`, { v: 'theatre', id: x.theatre, tab: 'ground' }]
  } else if (p.kind === 'news') {
    const x = p.x
    icon = <Ship size={15} className="text-happened" />
    title = x.what
    sub = [x.where, shortDate(x.day)].join(' · ')
    body = (
      <>
        <p className={row}>{x.text}</p>
        <p className={row}>
          Reported by the UK Navy (UKMTO).
          {x.approx ? ' Its position did not fit its words, so it is placed by the words: approximate.' : ''}
        </p>
        <a
          className="mt-2 inline-flex items-center gap-1 rounded-r1 border border-line px-2 py-1 text-2xs text-fg2 hover:bg-s2 hover:text-fg"
          href={x.url}
          target="_blank"
          rel="noreferrer"
        >
          Read the report <ExternalLink size={11} />
        </a>
      </>
    )
    if (x.theatre && name(x.theatre))
      action = [`Open ${name(x.theatre)}`, { v: 'theatre', id: x.theatre, tab: 'ground' }]
  } else if (p.kind === 'alert') {
    const a = p.x
    icon = <Glyph kind={a.kind} />
    title = a.title
    sub = [
      cap(a.kind),
      [a.source, a.level].filter(Boolean).join(' '),
      a.date && dayYear(a.date) + (a.until && a.until !== a.date ? ` to ${dayYear(a.until)}` : ''),
    ]
      .filter(Boolean)
      .join(' · ')
    body = (
      <>
        {a.source === 'IODA' &&
          a.lines.map((l, i) => (
            <p key={i} className={row}>
              {l}
            </p>
          ))}
        <p className={row}>
          {a.at === 'country'
            ? `${a.source} names the country, not a place, so the mark sits on its capital.`
            : `Marked where ${a.source} places it.`}{' '}
          The agency's own report, not a {NAME} judgement.
        </p>
        {a.countries.length > 1 && (
          <p className={`${row} flex flex-wrap gap-x-2 gap-y-1`}>
            {a.countries.map(c => (
              <button key={c.id} className="tap lnk" onClick={() => onPick({ v: 'country', id: c.id })}>
                {c.name}
              </button>
            ))}
          </p>
        )}
        <a
          className="mt-2 inline-flex items-center gap-1 rounded-r1 border border-line px-2 py-1 text-2xs text-fg2 hover:bg-s2 hover:text-fg"
          href={a.url}
          target="_blank"
          rel="noreferrer"
        >
          Read {a.source}'s report <ExternalLink size={11} />
        </a>
      </>
    )
    if (a.countries.length === 1) action = [`Open ${a.countries[0].name}`, { v: 'country', id: a.countries[0].id }]
  } else {
    const w = p.x
    icon = <TriangleAlert size={15} className="text-happened" />
    title = `Navigational warning ${w.id}`
    sub = w.issued ? `Issued ${w.issued}` : 'NGA'
    body = <p className={`${row} line-clamp-5`}>{w.text}</p>
    if (w.theatre && name(w.theatre))
      action = [`Open ${name(w.theatre)}`, { v: 'theatre', id: w.theatre, tab: 'ground' }]
  }
  return (
    <div
      ref={cardRef}
      role="dialog"
      aria-label={title}
      className="scroll-thin absolute z-raised w-[360px] overflow-y-auto rounded-r3 border border-line2 bg-[color-mix(in_oklab,var(--s1)_95%,transparent)] p-3 shadow-[var(--shadow)] backdrop-blur-[14px]"
      style={style}
    >
      <div className="flex items-start gap-2">
        <span className="mt-0.5">{icon}</span>
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-medium">{title}</div>
          <div className="truncate text-2xs text-fg3">{sub}</div>
        </div>
        <button
          onClick={onClose}
          aria-label="Close"
          className="-mr-1 -mt-1 grid h-7 w-7 place-items-center rounded-r1 text-fg3 hover:bg-s2 hover:text-fg"
        >
          <X size={14} />
        </button>
      </div>
      {body}
      {action && (
        <button
          onClick={() => onPick(action![1])}
          className="mt-2 rounded-r2 bg-sel px-3 py-1 text-xs font-medium text-selink"
        >
          {action[0]}
        </button>
      )}
    </div>
  )
}

/* a picture in a card: the one on the map is ringed; tapping it again opens it full size */
function SatThumb({ i, on, onShow, ring }: { i: SatImage; on: boolean; onShow: () => void; ring: number }) {
  const [bad, setBad] = useState(false)
  return (
    <button
      onClick={onShow}
      title={on ? `${i.caption}. Tap again to enlarge` : i.caption}
      aria-pressed={on}
      className={`group relative overflow-hidden rounded-r3 border text-left ${on ? 'border-sel ring-1 ring-sel' : 'border-line hover:border-line2'}`}
    >
      <span className="relative block aspect-square bg-raised">
        {bad ? (
          <span className="grid h-full place-items-center px-1 text-center text-2xs text-fg3">No image</span>
        ) : (
          <img
            src={i.url}
            alt={i.caption}
            loading="lazy"
            onError={() => setBad(true)}
            className="h-full w-full object-cover"
          />
        )}
        {!bad && (
          <span
            className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/80 shadow-[0_0_0_1px_rgba(0,0,0,.35)]"
            style={{ width: `${ring * 2}%`, height: `${ring * 2}%` }}
          />
        )}
        {on && <Maximize2 size={11} className="absolute right-1 top-1 text-white drop-shadow" />}
      </span>
      <span className="block truncate px-1 py-0.5 text-2xs text-fg2">{i.label}</span>
    </button>
  )
}

function Lightbox({ img, onClose }: { img: SatImage; onClose: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        onClose()
      }
    }
    addEventListener('keydown', k, true)
    return () => removeEventListener('keydown', k, true)
  }, [onClose])
  return (
    <div
      role="dialog"
      aria-label={img.caption}
      onClick={onClose}
      className="fixed inset-0 z-overlay grid place-items-center bg-black/75 p-4 backdrop-blur-[2px]"
    >
      <figure onClick={e => e.stopPropagation()} className="relative max-h-full max-w-[min(92vw,900px)]">
        <img src={img.url} alt={img.caption} className="max-h-[80vh] w-auto rounded-r3" />
        <figcaption className="mt-2 text-center text-xs text-white/85">{img.caption}</figcaption>
        <button
          onClick={onClose}
          aria-label="Close"
          className="absolute -right-2 -top-2 grid h-8 w-8 place-items-center rounded-full bg-white text-black shadow"
        >
          <X size={15} />
        </button>
      </figure>
    </div>
  )
}
