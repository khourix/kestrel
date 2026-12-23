import { gradeAll, gradeClass, GRADE_WORD, GRADE_SAYS } from '../data/grade'
import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { useBackCloses } from '../components/pane'
import { Popover, usePopover } from '../components/popover'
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
  Newspaper,
} from 'lucide-react'
import { Glyph, GLYPH_ICONS, glyphName } from '../components/glyph'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { feature, mesh } from 'topojson-client'
import type { FeatureCollection } from 'geojson'
import coarse from 'world-atlas/countries-110m.json'
import { FRAMES, labelPoint } from './frames'
import { warningByCountry } from '../data/facts'
import { useReplay } from '../app/replay'
import {
  levelVar,
  levelWord,
  warnWord,
  short,
  asset,
  baseState,
  shortDate,
  emergency,
  heatColour,
  HEAT,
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
  type MapIncident,
  type MapAlert,
  useAlerts,
  useCountries,
  type CountryRow,
  dayYear,
  wholeScore,
  useCountry,
  useLane,
  useLaneShapes,
  levelRank,
  boardTheatres,
  levelSay,
} from '../data/data'
import { fireImages, copernicusUrl, worldviewUrl, type SatImage, type Focus } from './sat'
import { baseWord, fireWord } from '../pages/ground'
import { reducedMotion as reduced, usePrefs, fmtAlt, fmtSpeed, useDialogFocus } from '../app/settings'
import { m, AnimatePresence } from 'motion/react'
import { ChartTable } from '../components/charttable'
import { LAYERS, LAYER_GROUPS, type Layer, type Layers } from './layers'
import { hoverTheatre, useHoveredTheatre, Tabs } from '../components/ui'
// the map's own styles load with the map, not with the first paint
import 'maplibre-gl/dist/maplibre-gl.css'
import { EASE, T } from '../app/motion'
import type { Free, Layout } from '../app/panels'
import { NAME } from '../data/brand'

/* The globe: MapLibre with the Natural Earth countries as a GeoJSON source, so it needs no tile server. Theatres are
   coloured by level through feature state; labels are HTML laid over the map with a collision pass (highest level wins).
   Every mark follows one grammar, named in the legend chips: bases are diamonds (filled when they changed), heat is a dot, aircraft are
   arrowheads and warships short bars (cool slate), reports are ivory rings, dark-ship cells grey squares. */

maplibregl.setWorkerUrl(workerUrl) // MapLibre 6 ships its worker as a separate module; Vite copies it next to the app
const pmtiles = new Protocol()
maplibregl.addProtocol('pmtiles', pmtiles.tile)
const css = (n: string) => getComputedStyle(document.documentElement).getPropertyValue(n).trim()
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
/* meridians and parallels every 20°, drawn in short steps so the globe bends them */
const GRATICULE: FeatureCollection = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: {},
      geometry: {
        type: 'MultiLineString',
        coordinates: [
          ...Array.from({ length: 18 }, (_, i) => Array.from({ length: 81 }, (_, k) => [-180 + i * 20, -80 + k * 2])),
          ...Array.from({ length: 9 }, (_, i) => Array.from({ length: 181 }, (_, k) => [-180 + k * 2, -80 + i * 20])),
        ],
      },
    },
  ],
}
export const HOME: LonLat = [42, 24] // decision 3: the world view is a globe centred on the Middle East
const LV_NAME = ['', 'Watch', 'Elevated', 'Critical']
const LV_WORD = LV_NAME.map(l => l && levelWord(l))
/* The land is coloured by one of two scales, never both, and they never share a colour (docs/DESIGN.md): the early warning of the
   theatre a country is in, amber to red, or the country's own standing danger, three depths of one cool colour. Each step's
   token, and its share over the land; the key draws the same mixes. */
export type Shade = 'warning' | 'danger'
const SHADES: Record<Shade, { token: string; share: number }[]> = {
  warning: [
    { token: '--land', share: 0 },
    { token: '--z2-text', share: 0.42 },
    { token: '--z3-text', share: 0.55 },
    { token: '--crit', share: 0.62 },
  ],
  danger: [
    { token: '--land', share: 0 },
    { token: '--risk', share: 0.2 },
    { token: '--risk', share: 0.4 },
    { token: '--risk', share: 0.66 },
  ],
}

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
function paints() {
  const land = css('--land')
  return {
    land: [
      'case',
      ...(['warning', 'danger'] as const).flatMap(s =>
        [3, 2, 1].flatMap(lv => [
          ['==', ['feature-state', s], lv],
          mix(css(SHADES[s][lv].token), land, SHADES[s][lv].share),
        ]),
      ),
      ['boolean', ['feature-state', 'sel'], false],
      css('--land2'),
      land,
    ],
    /* the same levels as a rim (lvo), for country levels that have not shown skill: docs/ROLLUP_PLAN.md, an outline, not a fill */
    rim: css('--risk'),
    border: css('--border'),
    ocean: css('--ocean'),
    grat: css('--grat'),
    fg2: css('--fg2'),
    line2: css('--line2'),
    cool: css('--cool'),
    bg: css('--bg'),
    happened: css('--happened'),
    fg3: css('--fg3'),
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
const cosd = (deg: number) => Math.cos((deg * Math.PI) / 180)
const dist = (a: LonLat, b: LonLat) => {
  // great-circle angle in degrees
  const r = Math.PI / 180,
    [l1, p1] = [a[0] * r, a[1] * r],
    [l2, p2] = [b[0] * r, b[1] * r]
  return Math.acos(Math.min(1, Math.sin(p1) * Math.sin(p2) + Math.cos(p1) * Math.cos(p2) * Math.cos(l1 - l2))) / r
}

type Props = {
  brief: Brief
  live?: LiveMap
  route: Route
  theme: string
  wide: boolean
  /* what World's panels leave of the map, in px from its edges (app/panels.ts): the camera, the names and the map's own tools keep to
     it. room: what the tools give up where that is little. only: the button that closes every panel. */
  free: Pick<Free, 'left' | 'right' | 'bottom'>
  room?: Pick<Layout, 'tools' | 'free' | 'keyShort' | 'shadesInLayers' | 'key'>
  only?: { on: boolean; toggle: () => void }
  onPick: (r: Route) => void
  flat?: boolean
  onFlat?: (flat: boolean) => void
  shade?: Shade
  onShade?: (s: Shade) => void
  day?: string | null
  labels?: number
  layers: Layers
  onToggle: (k: Layer) => void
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
  | { kind: 'news'; x: MapIncident }
  | { kind: 'alert'; x: MapAlert }
const PICKABLE = [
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
const BONUS: Record<string, number> = {
  bases: 4,
  'bases-q': 3,
  'bases-q-cluster': 0,
  fires: 3,
  incidents: 3,
  diversions: 3,
  'aircraft-cluster': 0,
  dark: -2,
} // px: on a tie, a base or a fire wins over a passing aircraft; a radar cell loses to anything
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
const glass = 'border border-line bg-[color-mix(in_oklab,var(--bg)_86%,transparent)] backdrop-blur-[10px]'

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
  onToggle: toggle,
  wall = false,
  strip = false,
}: Props) {
  const box = useRef<HTMLDivElement>(null),
    ov = useRef<HTMLDivElement>(null),
    dock = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const [ready, setReady] = useState(false)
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
  const primary = useMemo(() => {
    const m: Record<string, string> = {}
    if (live)
      for (const t of brief.theatres) {
        const c = live.theatres[t.id]?.countries?.[0]
        if (c) m[c] = t.id
      }
    return m
  }, [brief, live])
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
  /* the land's colour (layer 2), as map name to 1, 2 or 3, in one of two scales: the early warning, on every core country of a
     theatre that has one, or each country's own standing danger (live.json's tint), which is not kept by the day and stays today's */
  const byCountry = !!live?.tint
  /* standing danger can be shown only once live.json carries it; until then the land shows the warning, whatever was picked */
  const shade: Shade = byCountry ? picked : 'warning'
  const tintBy = useMemo(() => {
    const o: Record<string, number> = {}
    if (!live) return o
    const all = [...brief.theatres, ...(brief.newer ?? [])]
    const iso =
      shade === 'danger'
        ? (live.tint ?? {})
        : warningByCountry(live.outlines ?? [], id => all.find(t => t.id === id)?.level)
    for (const [i, lv] of Object.entries(iso)) if (byIso[i]?.map) o[byIso[i].map!] = lv
    return o
  }, [brief, live, byIso, shade])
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
          [name[k] || k, tintBy[k] ? shadeWord(shade, tintBy[k]) : '–', hatched.has(k) ? 'Sees little' : '–'] as [
            string,
            string,
            string,
          ],
      )
      .sort((a, b) => a[0].localeCompare(b[0]))
  }, [byMap, blind, tintBy, shade])
  const rim = shade === 'danger' && live?.tintStyle === 'outline'
  const landKey = <LandKey shade={shade} rim={rim} />
  const shadeSwitch = onShade && byCountry && (
    <Tabs
      variant="seg"
      size="sm"
      label="What the colours on the map show"
      value={shade}
      onChange={onShade}
      tabs={SHADE_TABS}
    />
  )
  const byCountryRef = useRef(byCountry)
  byCountryRef.current = byCountry
  const blindRef = useRef(new Set<CountryRow>())
  blindRef.current = new Set(blind)
  const byMapRef = useRef(byMap)
  byMapRef.current = byMap
  useBackCloses(!!peek, () => setPeek(null)) // Back closes a map card first (proposal 26)
  const [basemap, setBasemap] = useState(false)
  /* below tablet width the legend chips give way to a Layers button and a sheet of the same switches */
  const [sheet, setSheet] = useState(false)
  const hovered = useHoveredTheatre()
  const selBase = route.v === 'site' ? route.id : null
  const listed = route.v === 'theatre' && route.tab === 'ground' ? route.id : null
  const primaryRef = useRef(primary)
  primaryRef.current = primary
  const peekRef = useRef(peek)
  peekRef.current = peek
  const selRef = useRef(sel)
  selRef.current = sel
  const countryRef = useRef(countryId)
  countryRef.current = countryId
  const nameRef = useRef((id: string) => th[id]?.name || id)
  nameRef.current = (id: string) => th[id]?.name || id
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null)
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
  const padded = (more = 0) => ({
    top: topRef.current + more,
    bottom: freeRef.current.bottom + more + (strip ? LIP : 0),
    left: freeRef.current.left + more,
    right: freeRef.current.right + more,
  })
  const wholeZoom = (m: maplibregl.Map, f = freeRef.current) =>
    worldZoom(m.getContainer().clientWidth - f.left - f.right, m.getContainer().clientHeight - f.bottom, strip)

  /* satellite pictures laid on the map: the open fire's (Sentinel-2 close-ups, that day's VIIRS pass). An open site's are on its page
     alone, where they can be compared; the map beside it shows what is around it */
  const fire = peek?.kind === 'fire' ? peek.x : null
  const focusKey = fire ? `fire:${fire.ll.join()}:${fire.time || fire.date}` : ''
  const imgs = useMemo<SatImage[]>(() => (fire ? fireImages(fire) : []), [focusKey])
  /* the phone's colour key gives its place to the pictures of an open fire */
  const keyed = !imgs.length
  useEffect(() => {
    const el = dock.current
    if (!el) return setDockH(0)
    const o = new ResizeObserver(() => setDockH(el.offsetHeight))
    o.observe(el)
    return () => o.disconnect()
  }, [wide, live, strip, keyed])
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
          graticule: { type: 'geojson', data: GRATICULE },
        },
        layers: [
          { id: 'ocean', type: 'background', paint: { 'background-color': p.ocean } },
          { id: 'graticule', type: 'line', source: 'graticule', paint: { 'line-color': p.grat, 'line-width': 1 } },
          { id: 'land', type: 'fill', source: 'countries', paint: { 'fill-color': p.land as any } },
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
      new maplibregl.AttributionControl({ compact: true, customAttribution: 'Natural Earth' }),
      'bottom-left',
    )
    m.on('load', () => {
      addIcons(m)
      /* Sees little: a hatch in the theme's faint ink over the land of each country Kestrel sees poorly or not at all (feature state "blind") */
      addHatch(m, paints().fg3)
      m.addLayer(
        {
          id: 'blind',
          type: 'fill',
          source: 'countries',
          paint: {
            'fill-pattern': 'hatch',
            'fill-opacity': ['case', ['boolean', ['feature-state', 'blind'], false], 1, 0],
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
        paint: { 'line-color': paints().fg2, 'line-width': 2 },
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
    /* One click handler, so the country under a dot never wins: the nearest base, fire, aircraft, ship or warning within a few
       pixels (more on touch) opens; a base opens its page. Only an empty click on a theatre's country, from the world view
       (zoom under 5), moves to that theatre, and on any other country opens that country; an empty click with a card open just
       closes the card. */
    const near = (pt: maplibregl.Point) => {
      const r = coarsePointer() ? 16 : 9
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
        const d = Math.hypot(q.x + o - pt.x, q.y - o - pt.y) - (BONUS[f.layer.id] || 0)
        if (d < bd) {
          bd = d
          best = f
        }
      }
      return best
    }
    const landTheatre = (pt: maplibregl.Point) => {
      if (m.getZoom() >= 5 || byCountryRef.current) return null // once countries carry levels, every country opens itself
      const n = m.queryRenderedFeatures(pt, { layers: ['land'] })[0]?.properties?.name
      const t = n && primaryRef.current[n]
      return t && t !== selRef.current ? t : null
    }
    /* a click on any country opens it, at any zoom, but for the one that is open */
    const landCountry = (pt: maplibregl.Point) => {
      const n = m.queryRenderedFeatures(pt, { layers: ['land'] })[0]?.properties?.name
      const c = (n && (byCountryRef.current || !primaryRef.current[n]) && byMapRef.current[n]) || null
      return c && c.id !== countryRef.current ? c : null
    }
    m.on('click', e => {
      const f = near(e.point)
      if (f) {
        const id = f.layer.id,
          c = (f.geometry as GeoJSON.Point).coordinates as [number, number]
        if (id === 'aircraft-cluster' || id === 'bases-q-cluster') {
          ;(m.getSource(id === 'aircraft-cluster' ? 'aircraft' : 'bases-q') as maplibregl.GeoJSONSource)
            .getClusterExpansionZoom(f.properties!.cluster_id)
            .then(z => m.easeTo({ center: c, zoom: z + 0.2, duration: reduced() ? 0 : 500 }))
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
      const t = landTheatre(e.point)
      if (t) pick.current({ v: 'theatre', id: t })
      else {
        const c = landCountry(e.point)
        if (c) pick.current({ v: 'country', id: c.id })
      }
    })
    /* hover, with a mouse: a pointer and a one-line label for what a click would open */
    let raf = 0
    m.on('mousemove', e => {
      if (coarsePointer()) return
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(() => {
        const f = near(e.point)
        let text = ''
        if (f) {
          const id = f.layer.id
          if (id === 'aircraft-cluster') text = `${f.properties!.point_count} aircraft · click to zoom in`
          else if (id === 'bases-q-cluster')
            text = `${f.properties!.point_count} sites, none changed · click to zoom in`
          else {
            const x = JSON.parse(f.properties!.json)
            text =
              id === 'bases' || id === 'bases-q'
                ? `${x.name.split(',')[0]} · ${baseWord(x.state, x.part)}`
                : id === 'fires'
                  ? `${x.site ? 'Heat near ' + x.site : fireWord(x.class)} · ${Math.round(x.mw)} MW · ${shortDate(x.date)}`
                  : id === 'aircraft'
                    ? [x.call || x.hex || 'Military aircraft', (x.d || '').replace(/\s*\(.*\)$/, '') || x.t]
                        .filter(Boolean)
                        .join(' · ')
                    : id === 'ships'
                      ? x.name
                      : id === 'airports'
                        ? `${x.name} · ${x.departures} departures, usually ${Math.round(x.usual)}`
                        : id === 'diversions'
                          ? `${x.call} ${x.kind === 'turnback' ? 'turned back' : 'diverted to ' + x.landed} · ${shortDate(x.date)}`
                          : id === 'dark'
                            ? `${x.count} ${x.count === 1 ? 'ship' : 'ships'} with no AIS on radar · ${shortDate(x.date)}`
                            : id === 'loitering'
                              ? `${x.name || 'A carrier vessel'} loitering · ${x.hours} h`
                              : id === 'incidents'
                                ? `Reported · ${x.loc || x.src || ''}`.replace(/ · $/, '')
                                : id === 'alerts'
                                  ? alertTip(x)
                                  : `Navigational warning ${x.id}`
          }
        } else if (!peekRef.current) {
          const t = landTheatre(e.point),
            c = t ? null : landCountry(e.point)
          if (t) text = `Open ${nameRef.current(t)}`
          else if (c)
            text = countryTip(c, blindRef.current.has(c) && m.getLayoutProperty('blind', 'visibility') !== 'none')
        }
        m.getCanvas().style.cursor = text ? 'pointer' : ''
        setTip(text ? { x: e.point.x, y: e.point.y, text } : null)
      })
    })
    m.on('mouseout', () => {
      cancelAnimationFrame(raf)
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
    m.setPaintProperty('graticule', 'line-color', p.grat)
    m.setPaintProperty('land', 'fill-color', p.land as any)
    m.setPaintProperty('borders', 'line-color', p.border)
    m.setPaintProperty('tint-rim', 'line-color', p.rim as any)
    m.setPaintProperty('watched', 'line-color', p.fg3)
    m.setPaintProperty('selected', 'line-color', p.fg2)
    m.setPaintProperty('country', 'line-color', p.fg2)
    m.setPaintProperty('lane-fill', 'fill-color', p.cool)
    m.setPaintProperty('lane-line', 'line-color', p.line2)
    m.setPaintProperty('lane-incidents', 'circle-color', p.happened)
    m.setPaintProperty('lane-incidents', 'circle-stroke-color', p.bg)
    addHatch(m, p.fg3)
    paintLive(m)
    if (basemap) paintBasemap(m)
  }, [theme, themeTick, ready, basemap])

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
    set('incidents', fc(live.incidents.filter(x => !day || x.d?.slice(0, 10) === day).map(x => pt(x.ll, x))))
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
              properties: { json: JSON.stringify(a), g: glyphName(a.kind), o: -i }, // the newest drawn on top
            })),
    })
  }, [alerts, ready, day])

  /* the open base is drawn larger */
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    m.setLayoutProperty('bases', 'icon-size', ['case', ['==', ['get', 'id'], selBase || ''], 1.5, 1])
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
    m.fitBounds(
      [
        [b[0], b[1]],
        [b[2], b[3]],
      ],
      { padding, absolutePadding: true, maxZoom: 15, duration: reduced() ? 0 : 1200, essential: true },
    )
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
      m.setPaintProperty('country', 'line-opacity', ['interpolate', ['linear'], ['zoom'], 8, 1, 9, 0])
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
  }, [brief, live, sel, ready, blind, tintBy, outlines, shade, rim])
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
    m.setPaintProperty('outlines', 'line-color', ['case', ['==', ['get', 'id'], sel || ''], p.fg2, p.line2])
    m.setPaintProperty('outlines', 'line-width', ['case', ['==', ['get', 'id'], sel || ''], 2.5, 1.5])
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
    const padding = padded(strip ? 8 : 40) // the strip is short: the theatre fills it, above the page's lip
    const duration = reduced() ? 0 : wall ? 3000 : undefined // the wall: a short move, then still (wall.tsx)
    const focus = route.v === 'theatre' ? route.id : route.v === 'signals' ? route.th : undefined // Signals filtered to a theatre shows that theatre
    const b = route.v === 'site' ? live?.bases.find(x => x.id === route.id) : undefined
    /* a site in its surroundings: the coast, the borders and the other sites near it, not the picture its page already shows */
    if (b) m.flyTo({ center: b.ll, zoom: strip ? 5.5 : 7, padding, duration: duration ?? 1400, essential: true })
    else if (laneId) {
      if (laneBox)
        m.fitBounds(laneBox, {
          padding,
          absolutePadding: true,
          maxZoom: 7,
          duration: duration ?? 1100,
          essential: true,
        })
    } else if (countryId) {
      if (countryBox)
        m.fitBounds(
          [
            [countryBox[0], countryBox[1]],
            [countryBox[2], countryBox[3]],
          ],
          /* a small country fills the view too: Malta needs zoom 9, and only the basemap has a coastline worth it past 8 */
          { padding, absolutePadding: true, maxZoom: basemap ? 10.5 : 8, duration: duration ?? 1100, essential: true },
        )
    } else if (focus) {
      /* a newer theatre has no view of its own in live.json yet: it is framed from its member countries' outline */
      const shape = outlines.features.find(f => f.properties!.id === focus)
      const v = live?.theatres[focus]?.view ?? (shape && bboxOf(shape.geometry)),
        c = th[focus]?.center ?? brief.newer?.find(t => t.id === focus)?.center
      if (v)
        m.fitBounds([v[0], v[1]], {
          padding,
          absolutePadding: true,
          maxZoom: 6,
          duration: duration ?? 1100,
          essential: true,
        })
      else if (c) m.flyTo({ center: c, zoom: 4, padding, duration, essential: true })
    } else if (route.v !== 'site') home()
  }
  useEffect(() => {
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

  /* labels: positioned every frame the camera moves */
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const place = () => {
      const els = Array.from(ov.current?.children || []) as HTMLElement[]
      const c = m.getCenter(),
        center: LonLat = [c.lng, c.lat],
        z = m.getZoom(),
        globe = !flat
      const placed: number[][] = [],
        L = free.left,
        R = m.getContainer().clientWidth - free.right,
        Ht = wide ? tools.top + dockH + 6 : strip ? 2 : 64,
        Hb = m.getContainer().clientHeight - free.bottom - (strip ? 14 : 0)
      /* the strip is too short for more than its theatre's own name: a city there ran under it */
      const own = strip && !!sel
      els
        .map(el => ({
          el,
          pr: ['country', 'peek'].includes(el.dataset.kind!) || el.dataset.id === sel ? 1e3 : +(el.dataset.prio || 0),
        }))
        .sort((a, b) => b.pr - a.pr)
        .forEach(({ el }) => {
          const ll: LonLat = [+el.dataset.lon!, +el.dataset.lat!],
            kind = el.dataset.kind!
          const minZ = kind === 'city' ? 4.2 : kind === 'choke' || kind === 'base' ? 3.2 : 0
          const inStrip = !own || (kind === 'theatre' && el.dataset.id === sel)
          const show =
            inStrip &&
            (!globe || dist(ll, center) < 78) &&
            z >= minZ &&
            (kind !== 'theatre' || z < 6.5 || el.dataset.id === sel)
          /* a hidden label leaves the tab order too */
          const hide = () => {
            el.style.opacity = '0'
            el.style.pointerEvents = 'none'
            el.inert = true
          }
          if (!show) return hide()
          const p = m.project(ll)
          const w = el.offsetWidth || 60,
            h = el.offsetHeight || 18
          const x0 = kind === 'city' || kind === 'base' ? p.x : p.x - w / 2,
            y0 = p.y - h / 2,
            r = [x0 - 3, y0 - 2, x0 + w + 3, y0 + h + 2]
          const first = kind === 'country' || kind === 'peek' || el.dataset.id === sel
          const cut = (r[0] < L || r[2] > R || r[1] < Ht || r[3] > Hb) && !first // a label running off the edge or under the chips reads as broken; the board lists it anyway
          if (cut || placed.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1])) return hide()
          if (kind !== 'peek') placed.push(r)
          el.inert = false
          el.style.opacity = kind === 'theatre' && (sel || countryId) && el.dataset.id !== sel ? '.55' : '1'
          el.style.pointerEvents = kind === 'theatre' ? 'auto' : 'none' // city and strait names never take a click meant for the dot under them
          el.style.transform = `translate3d(${p.x}px, ${p.y}px, 0)`
        })
    }
    place()
    m.on('move', place)
    m.on('resize', place)
    return () => {
      m.off('move', place)
      m.off('resize', place)
    }
  }, [
    ready,
    sel,
    brief,
    live,
    flat,
    free.left,
    free.right,
    free.bottom,
    dockH,
    tools.top,
    wide,
    labels,
    strip,
    countryId,
    countryLabel,
    peek,
  ])

  /* the count on each cluster of quiet bases, laid over the map (the map has no font of its own); redrawn when the camera rests */
  const [counts, setCounts] = useState<{ k: number; x: number; y: number; n: number }[]>([])
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const draw = () =>
      setCounts(
        m.getLayer('bases-q-cluster') && m.getLayoutProperty('bases-q-cluster', 'visibility') !== 'none'
          ? m.queryRenderedFeatures({ layers: ['bases-q-cluster'] }).map(f => {
              const p = m.project((f.geometry as GeoJSON.Point).coordinates as [number, number])
              return { k: f.properties!.cluster_id, x: p.x, y: p.y, n: f.properties!.point_count }
            })
          : [],
      )
    const clear = () => setCounts([])
    m.on('moveend', draw)
    m.on('movestart', clear)
    /* the clusters are drawn a moment after their data loads, and only a drawn one can be asked for */
    m.on('idle', draw)
    draw()
    return () => {
      m.off('moveend', draw)
      m.off('movestart', clear)
      m.off('idle', draw)
    }
  }, [ready, layers.quiet])
  const zoom = (d: number) =>
    map.current?.easeTo({ zoom: map.current.getZoom() + d, duration: reduced() ? 0 : 320 }, { reader: true })
  const count: Record<Layer, number> = {
    bases: (live?.bases || []).filter(b => ['out', 'in', 'changed'].includes(b.state)).length,
    quiet: (live?.bases || []).filter(b => !['out', 'in', 'changed'].includes(b.state)).length,
    fires: live?.fires.length || 0,
    aircraft: (live?.aircraft.length || 0) + (live?.squawks.length || 0) + (live?.diversions || []).length,
    ships: live?.ships.length || 0,
    incidents: live?.incidents.length || 0,
    dark: (live?.darkShips || []).length,
    airports: (live?.airports || []).length,
    warnings: live?.warnings.length || 0,
    alerts: alerts?.alerts.length || 0,
    blind: blind.length,
  }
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
        {peek && (
          <span
            data-kind="peek"
            data-lon={peek.x.ll[0]}
            data-lat={peek.x.ll[1]}
            className="absolute left-0 top-0 -translate-x-1/2 -translate-y-1/2"
            style={{ opacity: 0 }}
          >
            <i aria-hidden className="block h-5 w-5 rounded-full border-2 border-sel shadow-[0_0_0_1px_var(--bg)]" />
          </span>
        )}
        {/* the open country's name, on it. A theatre of the same name steps aside: one place, one name */}
        {countryLabel && !small && (
          <span
            data-kind="country"
            data-lon={countryLabel.at[0]}
            data-lat={countryLabel.at[1]}
            className="absolute left-0 top-0 -translate-x-1/2 -translate-y-1/2 transition-opacity duration-arrive"
            style={{ opacity: 0 }}
          >
            {tiny && (
              <i
                aria-hidden
                className="absolute left-1/2 top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-sel shadow-[0_0_0_1px_var(--bg)]"
              />
            )}
            <span
              className={`flex h-[calc(22px*var(--lbl))] items-center whitespace-nowrap rounded-full border border-sel bg-sel px-2 text-[calc(var(--text-2xs)*var(--lbl))] font-medium text-selink ${tiny ? '-translate-y-6' : ''}`}
            >
              {countryLabel.name}
            </span>
          </span>
        )}
        {boardTheatres(brief)
          .filter(t => t.center && (!t.newer || t.level !== 'Normal' || sel === t.id))
          .filter(t => short(t.name) !== countryLabel?.name)
          .map(t => {
            const on = sel === t.id,
              lit = !on && hovered === t.id
            return (
              <button
                key={t.id}
                data-kind="theatre"
                data-id={t.id}
                data-prio={100 + levelRank(t) * 20 + t.tellsOn * 4 + (t.spillover ? 0 : 2)}
                data-lon={t.center![0]}
                data-lat={t.center![1]}
                onClick={() => onPick({ v: 'theatre', id: t.id })}
                aria-current={on ? 'true' : undefined}
                onPointerEnter={e => {
                  if (e.pointerType === 'mouse') hoverTheatre(t.id)
                }}
                onPointerLeave={() => hoverTheatre(null)}
                className="tap absolute left-0 top-0 -translate-x-1/2 -translate-y-1/2 rounded-full transition-opacity duration-arrive"
                style={{ opacity: 0 }}
              >
                <span
                  className={`flex h-[calc(22px*var(--lbl))] items-center gap-2 whitespace-nowrap rounded-full border px-2 text-[calc(var(--text-2xs)*var(--lbl))] font-medium backdrop-blur-[6px] transition-colors duration-hover ${on ? 'border-sel bg-sel text-selink' : lit ? 'border-fg bg-s3 text-fg' : 'border-line2 bg-[color-mix(in_oklab,var(--bg)_82%,transparent)] text-fg hover:border-fg2'}`}
                  style={
                    !on && !lit && t.level && t.level !== 'Normal' ? { borderColor: levelVar(t.level) } : undefined
                  }
                  aria-hidden
                >
                  {t.tellsOn > 0 && <i className="h-[5px] w-[5px] rounded-full bg-z2 shadow-[0_0_6px_var(--z2)]" />}
                  {short(t.name)}
                  {/* one number per idea: once the level is a chance, the reading stays off the label (its page has both) */}
                  {t.score != null && !t.levelFrom && (
                    <span
                      className={`num font-mono text-[calc(var(--text-2xs)*var(--lbl))] font-normal ${on ? '' : 'text-fg3'}`}
                    >
                      {wholeScore(t.score)}
                    </span>
                  )}
                </span>
                <span className="sr-only">{`${t.name}, ${levelSay(t)}${t.score != null && !t.levelFrom ? `, signals ${wholeScore(t.score)} of 100` : ''}${t.tellsOn ? `, ${t.tellsOn} ${t.tellsOn === 1 ? 'tripwire' : 'tripwires'} fired` : ''}`}</span>
              </button>
            )
          })}
        {(live?.chokepoints || []).map((c, i) => (
          <span
            key={'c' + i}
            data-kind="choke"
            data-prio={30}
            data-lon={c.ll[0]}
            data-lat={c.ll[1]}
            className="absolute left-0 top-0 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap font-serif text-[calc(var(--text-2xs)*var(--lbl))] italic text-fg3 transition-opacity"
            style={{ opacity: 0 }}
          >
            {c.name}
          </span>
        ))}
        {/* only a base that changed carries its name (audit V6); the quiet ones are named on hover and in their cards */}
        {(live?.bases || [])
          .filter(b => ['out', 'in', 'changed'].includes(b.state))
          .map(b => (
            <span
              key={'b' + b.id}
              data-kind="base"
              data-prio={40}
              data-lon={b.ll[0]}
              data-lat={b.ll[1]}
              className="absolute left-0 top-0 ml-3 -translate-y-1/2 whitespace-nowrap text-[calc(var(--text-2xs)*var(--lbl))] font-medium text-fg2 transition-opacity [text-shadow:0_0_3px_var(--bg)]"
              style={{ opacity: 0 }}
            >
              {/* the place, whole: "Bandar Abbas: 9th air base and naval base" is "Bandar Abbas", never "Bandar Abbas: 9th" */}
              {b.name.split(/:|,| air base| Air Base| missile base| naval base/)[0]}
            </span>
          ))}
        {(live?.cities || []).map((c, i) => (
          <span
            key={'ct' + i}
            data-kind="city"
            data-name={c.name}
            data-prio={10}
            data-lon={c.ll[0]}
            data-lat={c.ll[1]}
            className="absolute left-0 top-0 flex -translate-y-1/2 items-center gap-1 whitespace-nowrap text-[calc(var(--text-2xs)*var(--lbl))] text-fg3 transition-opacity"
            style={{ opacity: 0 }}
          >
            <i className="h-[2px] w-[2px] bg-fg3" />
            {c.name}
          </span>
        ))}
      </div>
      <div aria-hidden className="pointer-events-none absolute inset-0">
        {counts.map(c => (
          <span
            key={c.k}
            className="num absolute -translate-x-1/2 -translate-y-1/2 text-2xs font-medium leading-none text-fg2"
            style={{ left: c.x, top: c.y }}
          >
            {c.n}
          </span>
        ))}
      </div>
      {tip && (
        <div
          className="pointer-events-none absolute z-raised max-w-[280px] truncate rounded-r1 border border-line2 bg-[color-mix(in_oklab,var(--s1)_95%,transparent)] px-2 py-1 text-2xs text-fg shadow-[var(--shadow)]"
          style={{ left: tip.x + 14, top: tip.y + 14 }}
        >
          {tip.text}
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
            className="!pointer-events-none absolute z-raised flex flex-wrap content-start justify-center gap-1 [&>*]:pointer-events-auto"
            style={{ left: tools.left + 14, right: tools.right + 14, top: tools.top }}
          >
            <LayerPanel
              layers={layers}
              toggle={toggle}
              count={count}
              shades={room?.shadesInLayers ? shadeSwitch : undefined}
            />
            {shadeSwitch && !room?.shadesInLayers && (
              <span data-map-part="colours" className={`rounded-full ${glass}`}>
                {shadeSwitch}
              </span>
            )}
            {(room?.key ?? true) && (
              <MapKey land={landKey} layers={layers} count={count} most={room?.keyShort ? 1 : undefined}>
                {shadeRows.length > 0 && (
                  <ChartTable
                    flat
                    label={`Countries by ${shade === 'danger' ? 'standing danger' : 'early warning'} and sight`}
                    head={['Country', shade === 'danger' ? 'Standing danger' : 'Early warning', 'Sight']}
                    rows={shadeRows}
                  />
                )}
              </MapKey>
            )}
          </div>
        )}
        {/* the phone's full map always says what its colours mean, with the switch between the two scales beside it */}
        {!wide && live && !wall && !strip && keyed && shadeSwitch && (
          <div
            ref={dock}
            role="group"
            aria-label="What the colours show"
            className={`absolute left-4 top-[66px] z-raised flex max-w-[calc(100%-84px)] flex-wrap items-center gap-x-3 gap-y-1 rounded-r3 px-2 py-2 text-2xs text-fg2 shadow-[var(--shadow)] ${glass}`}
          >
            {shadeSwitch}
            <span className="px-1">{landKey}</span>
          </div>
        )}
        {!wide && live && !wall && !strip && (
          <button
            onClick={() => setSheet(true)}
            aria-label={`Map layers, ${LAYERS.filter(([k]) => layers[k] && count[k] > 0).length} of ${LAYERS.filter(([k]) => count[k] > 0).length} shown`}
            aria-haspopup="dialog"
            className={`absolute right-4 top-[66px] z-raised grid h-11 w-11 place-items-center rounded-full text-fg2 shadow-[var(--shadow)] ${glass}`}
          >
            <LayersIcon size={18} />
          </button>
        )}
        {!wide && (
          <LayerSheet
            open={sheet}
            onClose={() => setSheet(false)}
            layers={layers}
            toggle={toggle}
            count={count}
            land={landKey}
            shades={shadeSwitch}
          />
        )}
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
            live={live}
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

/* below tablet width: the layer switches as a sheet from the foot of the screen, each row a switch tall enough for a thumb */
/* what the land's colours mean. A reader meets the coloured countries before any mark, so this comes first, and all three steps
   always show, whichever are on the map now */
const SHADE_TABS = [
  ['warning', 'Early warning'],
  ['danger', 'Standing danger'],
] as const satisfies readonly (readonly [Shade, string])[]
const shadeWord = (s: Shade, lv: number) => (s === 'danger' ? LV_WORD[lv] : warnWord(LV_NAME[lv]))
function LandKey({ shade, rim }: { shade: Shade; rim: boolean }) {
  return (
    <span
      className="inline-flex flex-wrap items-center gap-x-3 gap-y-1"
      title={
        shade === 'danger'
          ? "Each country's chance of a serious escalation within 30 days"
          : 'How likely the theatre a country is in looks to get worse in the next four weeks'
      }
    >
      {[3, 2, 1].map(lv => {
        const { token, share } = SHADES[shade][lv]
        return (
          <span key={lv} className="inline-flex items-center gap-1">
            <i
              aria-hidden
              className="h-2.5 w-3.5 rounded-r1"
              style={
                rim
                  ? { border: `1.5px solid var(${token})` }
                  : { background: `color-mix(in srgb, var(${token}) ${share * 100}%, var(--land))` }
              }
            />
            {shadeWord(shade, lv)}
          </span>
        )
      })}
    </span>
  )
}

/* the key, on one row whatever is on: the land's colours, then the marks now drawn, as many as fit, as plain labels on one flat strip.
   Square corners and no outline, unlike the Layers button above it, so it never reads as something to press. What each mark means,
   and any that did not fit, are behind the ? at its end. */
function MapKey({
  land,
  layers,
  count,
  most,
  children,
}: {
  land: React.ReactNode
  layers: Layers
  count: Record<Layer, number>
  /* how many marks it lists beside the land's colours, where the panels leave little room */
  most?: number
  children?: React.ReactNode
}) {
  const pop = usePopover()
  const on = LAYERS.filter(([k]) => count[k] > 0 && layers[k])
  return (
    <div ref={pop.box} className="!pointer-events-none relative flex w-full min-w-0 justify-center">
      <span
        data-map-part="key"
        className="pointer-events-auto inline-flex min-w-0 max-w-full items-center gap-x-3 rounded-r1 bg-[color-mix(in_oklab,var(--bg)_74%,transparent)] px-3 text-2xs text-fg2 backdrop-blur-[10px]"
      >
        {/* a mark that does not fit wraps to a second line, which is clipped */}
        <span
          className="flex h-[28px] min-w-0 flex-wrap items-center gap-x-2 overflow-hidden [&>*]:h-[28px]"
          role="group"
          aria-label="Legend"
        >
          {land}
          {on.slice(0, most).map(([k, name]) => (
            <span key={k} className="inline-flex items-center gap-1 whitespace-nowrap">
              <Swatch k={k} off={false} />
              {k === 'alerts' ? 'Alerts' : name}
            </span>
          ))}
        </span>
        {on.length > 0 && (
          <button
            ref={pop.btn}
            type="button"
            onClick={pop.toggle}
            aria-expanded={pop.open}
            aria-haspopup="dialog"
            className="tap shrink-0 underline decoration-dotted underline-offset-[3px] hover:text-fg"
          >
            Key
          </button>
        )}
        {children && <span className="shrink-0">{children}</span>}
      </span>
      <Popover
        open={pop.open}
        label="What the marks mean"
        side="left"
        width={320}
        dismiss={pop}
        className="pointer-events-auto !left-1/2 !top-[34px] !z-sticky -translate-x-1/2 p-3"
      >
        <ul className="grid gap-2 text-xs leading-snug text-fg2">
          {on.map(([k, name, , says]) => (
            <li key={k} className="grid grid-cols-[14px_minmax(0,1fr)] gap-2">
              <span className="mt-px">
                <Swatch k={k} off={false} />
              </span>
              <span>
                <b className="font-medium text-fg">{name}.</b> {says}.
                {k === 'bases' && (
                  <>
                    {' '}
                    <i className="mx-0.5 inline-block h-[7px] w-[7px] rotate-45 bg-z2" aria-hidden /> Changed.{' '}
                    <i className="mx-0.5 inline-block h-[7px] w-[7px] rotate-45 bg-z3" aria-hidden /> Fewer or more
                    aircraft than usual.
                  </>
                )}
              </span>
            </li>
          ))}
        </ul>
      </Popover>
    </div>
  )
}

/* the layer switches, grouped (layers.ts LAYER_GROUPS). Each row has a fixed height and only its colours change, so nothing moves
   under the pointer. Used by the phone sheet and the desktop panel alike. */
function LayerList({
  layers,
  toggle,
  count,
  dense = false,
}: {
  layers: Layers
  toggle: (k: Layer) => void
  count: Record<Layer, number>
  dense?: boolean
}) {
  const by = Object.fromEntries(LAYERS.map(l => [l[0], l]))
  return (
    <div className={`grid grid-cols-[minmax(0,1fr)] gap-3 ${dense ? '' : 'pb-1'}`}>
      {LAYER_GROUPS.map(([g, ks]) => {
        const on = ks.filter(k => count[k] > 0)
        if (!on.length) return null
        return (
          <section key={g} aria-label={g}>
            <h3 className="eyebrow mb-1 !text-fg3">{g}</h3>
            <ul>
              {on.map(k => {
                const [, name, , hint] = by[k]
                return (
                  <li key={k}>
                    <button
                      role="switch"
                      aria-checked={layers[k]}
                      onClick={() => toggle(k)}
                      title={hint}
                      className={`flex w-full items-center gap-3 rounded-r1 text-left transition-colors duration-hover hover:bg-s2 ${dense ? 'h-9 px-2' : 'min-h-12 py-1'}`}
                    >
                      <Swatch k={k} off={!layers[k]} />
                      <span className="min-w-0 flex-1">
                        <span
                          className={`block leading-tight ${dense ? 'text-xs' : 'text-sm'} ${layers[k] ? 'text-fg' : 'text-fg2'}`}
                        >
                          {name}
                        </span>
                        {!dense && <span className="block truncate text-2xs text-fg2">{hint}</span>}
                      </span>
                      <span className="num shrink-0 text-2xs text-fg2">{count[k].toLocaleString('en')}</span>
                      <span
                        aria-hidden
                        className={`relative h-5 w-[34px] shrink-0 rounded-full border transition-colors duration-hover ${layers[k] ? 'border-sel bg-sel' : 'border-line2 bg-s3'}`}
                      >
                        <i
                          className={`absolute top-[2px] h-3.5 w-3.5 rounded-full transition-[left] duration-hover ${layers[k] ? 'left-[16px] bg-selink' : 'left-[2px] bg-fg2'}`}
                        />
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

/* the desktop layer panel: one button that opens the grouped switches; Escape or a click outside closes it */
function LayerPanel({
  layers,
  toggle,
  count,
  shades,
}: {
  layers: Layers
  toggle: (k: Layer) => void
  count: Record<Layer, number>
  /* what the land's colours show, chosen here where there is no room for it beside the button */
  shades?: React.ReactNode
}) {
  const pop = usePopover()
  const avail = LAYERS.filter(([k]) => count[k] > 0),
    shownN = avail.filter(([k]) => layers[k]).length
  return (
    <div ref={pop.box} data-map-part="layers" className="relative">
      <button
        ref={pop.btn}
        onClick={pop.toggle}
        aria-expanded={pop.open}
        aria-haspopup="dialog"
        className={`inline-flex h-[28px] items-center gap-2 rounded-full pl-2 pr-3 text-2xs font-medium text-fg transition-colors duration-hover hover:border-line2 ${glass}`}
      >
        <LayersIcon size={14} aria-hidden />
        Layers
        <span className="num font-normal text-fg2">
          {shownN} of {avail.length}
        </span>
      </button>
      <Popover
        open={pop.open}
        label="Map layers"
        side="left"
        width={280}
        dismiss={pop}
        className="!top-[34px] !z-sticky !overflow-visible p-3"
      >
        {shades && <div className="mb-3">{shades}</div>}
        <LayerList layers={layers} toggle={toggle} count={count} dense />
      </Popover>
    </div>
  )
}

function LayerSheet({
  open,
  onClose,
  layers,
  toggle,
  count,
  land,
  shades,
}: {
  open: boolean
  onClose: () => void
  layers: Layers
  toggle: (k: Layer) => void
  count: Record<Layer, number>
  land: React.ReactNode
  shades?: React.ReactNode
}) {
  const box = useRef<HTMLDivElement>(null),
    close = useRef<HTMLButtonElement>(null)
  useDialogFocus(open, box)
  useEffect(() => {
    if (!open) return
    requestAnimationFrame(() => close.current?.focus())
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        e.preventDefault()
        onClose()
      }
    }
    addEventListener('keydown', k, true)
    return () => removeEventListener('keydown', k, true)
  }, [open])
  return (
    <AnimatePresence>
      {open && (
        <m.div
          className="fixed inset-0 z-overlay flex items-end bg-black/40"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: T.hover }}
          onClick={onClose}
        >
          <m.div
            ref={box}
            role="dialog"
            aria-modal="true"
            aria-labelledby="lay-h"
            onClick={e => e.stopPropagation()}
            initial={{ y: 40 }}
            animate={{ y: 0 }}
            exit={{ y: 40 }}
            transition={{ duration: T.arrive, ease: EASE }}
            className="w-full rounded-t-r3 border border-b-0 border-line2 bg-s1 px-4 pt-2 shadow-[var(--shadow)]"
            style={{ paddingBottom: 'max(16px, env(safe-area-inset-bottom))' }}
          >
            <div className="flex items-center justify-between">
              <h2 id="lay-h" className="text-md font-semibold">
                Map layers
              </h2>
              <button
                ref={close}
                onClick={onClose}
                aria-label="Close map layers"
                className="-mr-2 grid h-11 w-11 place-items-center rounded-r2 text-fg2"
              >
                <X size={17} />
              </button>
            </div>
            <section aria-label="Colours" className="mb-3 grid gap-2 text-xs text-fg2">
              <h3 className="eyebrow !text-fg3">Colours</h3>
              {shades}
              {land}
            </section>
            <LayerList layers={layers} toggle={toggle} count={count} />
          </m.div>
        </m.div>
      )}
    </AnimatePresence>
  )
}

/* the legend swatch: the same mark the layer draws */
function Swatch({ k, off }: { k: Layer; off: boolean }) {
  const mark: Record<Layer, React.ReactNode> = {
    bases: <i className="h-[7px] w-[7px] rotate-45 bg-z2 ring-1 ring-black/70" />,
    quiet: <i className="h-[7px] w-[7px] rotate-45 border-[1.5px] border-fg3" />,
    fires: <i className="h-1.5 w-1.5 rounded-full bg-z3" />,
    aircraft: <i className="h-0 w-0 -translate-y-0.5 border-x-4 border-b-8 border-x-transparent border-b-cool" />,
    ships: <i className="h-1 w-[9px] rounded-r1 bg-cool" />,
    incidents: <i className="h-2 w-2 rounded-full border-[1.5px] border-happened" />,
    dark: <i className="h-1.5 w-1.5 bg-fg3" />,
    airports: <i className="h-2 w-2 rounded-full border-[1.5px] border-fg3" />,
    warnings: (
      <i className="h-0 w-0 -translate-y-0.5 border-x-4 border-b-[7px] border-x-transparent border-b-happened" />
    ),
    alerts: <Glyph kind="earthquake" size={13} className="text-fg2" />,
    blind: (
      <svg width={11} height={11} viewBox="0 0 11 11" className="text-fg3">
        <path d="M0 11 11 0M-3 3 3-3M8 14l6-6M0 5.5 5.5 0M5.5 11 11 5.5" stroke="currentColor" strokeWidth={1} />
      </svg>
    ),
  }
  return (
    <span aria-hidden className={`grid h-3.5 w-3.5 place-items-center ${off ? 'opacity-25' : ''}`}>
      {mark[k]}
    </span>
  )
}

/* ---------------------------------------------------------------- live layers */
/* Shapes drawn once on a canvas and registered as SDF icons, so one image takes any colour (and the theme can recolour it). */
/* the Sees little hatch: thin diagonals on a tile that repeats seamlessly, in one colour (a pattern cannot be an SDF icon, so a
   theme change draws it again) */
function addHatch(m: maplibregl.Map, color: string) {
  const s = 12, // 6 px apart at pixel ratio 2 (KESTREL_SPEC.md 9)
    cv = document.createElement('canvas')
  cv.width = cv.height = s
  const c = cv.getContext('2d')!
  c.strokeStyle = color
  c.globalAlpha = 0.35
  c.lineWidth = 1.5
  c.beginPath()
  for (const o of [-s, 0, s]) {
    c.moveTo(o, s)
    c.lineTo(o + s, 0)
  }
  c.stroke()
  const img = c.getImageData(0, 0, s, s)
  if (m.hasImage('hatch')) m.updateImage('hatch', img)
  else m.addImage('hatch', img, { pixelRatio: 2 })
}

function addIcons(m: maplibregl.Map) {
  const make = (name: string, size: number, draw: (c: CanvasRenderingContext2D, s: number) => void) => {
    const cv = document.createElement('canvas')
    cv.width = cv.height = size
    const c = cv.getContext('2d')!
    c.fillStyle = '#fff'
    c.strokeStyle = '#fff'
    draw(c, size)
    m.addImage(name, c.getImageData(0, 0, size, size), { sdf: true, pixelRatio: 2 })
  }
  make('diamond', 32, (c, s) => {
    c.lineWidth = 3.5
    c.beginPath()
    c.moveTo(s / 2, 5)
    c.lineTo(s - 5, s / 2)
    c.lineTo(s / 2, s - 5)
    c.lineTo(5, s / 2)
    c.closePath()
    c.stroke()
  })
  make('diamond-fill', 32, (c, s) => {
    c.beginPath()
    c.moveTo(s / 2, 5)
    c.lineTo(s - 5, s / 2)
    c.lineTo(s / 2, s - 5)
    c.lineTo(5, s / 2)
    c.closePath()
    c.fill()
  })
  make('arrow', 32, (c, s) => {
    c.beginPath()
    c.moveTo(s / 2, 4)
    c.lineTo(s - 8, s - 5)
    c.lineTo(s / 2, s - 11)
    c.lineTo(8, s - 5)
    c.closePath()
    c.fill()
  })
  make('bar', 32, (c, s) => {
    c.beginPath()
    c.roundRect(5, s / 2 - 4, s - 10, 8, [2, 4, 4, 2])
    c.fill()
  })
  make('square', 32, (c, s) => {
    c.fillRect(9, 9, s - 18, s - 18)
  })
  make('warn', 32, (c, s) => {
    c.lineWidth = 3
    c.beginPath()
    c.moveTo(s / 2, 5)
    c.lineTo(s - 5, s - 6)
    c.lineTo(5, s - 6)
    c.closePath()
    c.stroke()
  })
  /* a diversion: an arrow bent off its line; a turnback: the same bent all the way round */
  make('divert', 32, (c, s) => {
    c.lineWidth = 3.5
    c.lineCap = 'round'
    c.beginPath()
    c.moveTo(6, s - 6)
    c.lineTo(s / 2, s / 2)
    c.lineTo(s - 9, 9)
    c.stroke()
    c.beginPath()
    c.moveTo(s - 5, 5)
    c.lineTo(s - 16, 7)
    c.lineTo(s - 7, 16)
    c.closePath()
    c.fill()
  })
  for (const [name, draw] of GLYPH_ICONS) make(name, 36, draw)
  make('turnback', 32, (c, s) => {
    c.lineWidth = 3.5
    c.lineCap = 'round'
    c.beginPath()
    c.arc(s / 2, s / 2, s / 2 - 8, Math.PI * 0.15, Math.PI * 1.75)
    c.stroke()
    c.beginPath()
    c.moveTo(s - 4, s / 2 - 6)
    c.lineTo(s - 14, s / 2 - 9)
    c.lineTo(s - 9, s / 2 + 2)
    c.closePath()
    c.fill()
  })
}
const EMPTY = { type: 'FeatureCollection' as const, features: [] }
/* marks grow a little as the camera closes in, as in the prototype */
const zoomed = (r: any): any => ['interpolate', ['linear'], ['zoom'], 1, r, 6, ['*', r, 1.55]]
function addLiveLayers(m: maplibregl.Map) {
  for (const id of [
    'fires',
    'bases',
    'ships',
    'ship-trails',
    'warnings',
    'incidents',
    'drape-edge',
    'airports',
    'diversions',
    'dark',
    'loitering',
    'alerts',
  ])
    m.addSource(id, { type: 'geojson', data: EMPTY })
  m.addLayer({
    id: 'drape-edge',
    type: 'line',
    source: 'drape-edge',
    paint: { 'line-width': 1, 'line-dasharray': [3, 2] },
  })
  m.addSource('aircraft', { type: 'geojson', data: EMPTY, cluster: true, clusterMaxZoom: 4, clusterRadius: 6 })
  // radar cells of ships sending no AIS sit under everything: a faint field of grey squares that thickens where many went dark
  m.addLayer({
    id: 'dark',
    type: 'symbol',
    source: 'dark',
    minzoom: 2.5,
    layout: {
      'icon-image': 'square',
      'icon-size': ['interpolate', ['linear'], ['get', 'n'], 1, 0.45, 10, 0.9],
      'icon-allow-overlap': true,
    },
    paint: {},
  })
  // diversions sit just up and right of the airport they landed at, so the airport's ring stays visible and clickable
  // theatre airports: quiet ones from zoom 4.5, ones with fewer departures than usual or diversions this week from the world view
  m.addLayer({
    id: 'airports',
    type: 'circle',
    source: 'airports',
    filter: ['any', ['>', ['get', 'st'], 0], ['>=', ['zoom'], 4.5]],
    paint: {},
  })
  m.addLayer({ id: 'fires', type: 'circle', source: 'fires', layout: { 'circle-sort-key': ['get', 's'] }, paint: {} })
  /* official alerts (December 2026): every country's, above the heat and under the other marks, in neutral ink haloed by the ground */
  m.addLayer({
    id: 'alerts',
    type: 'symbol',
    source: 'alerts',
    layout: {
      'icon-image': ['get', 'g'],
      'icon-size': zoomed(0.9),
      'icon-allow-overlap': true,
      'icon-ignore-placement': true,
      'symbol-sort-key': ['get', 'o'],
    },
    paint: {},
  })
  m.addLayer({
    id: 'warnings',
    type: 'symbol',
    source: 'warnings',
    minzoom: 3,
    layout: { 'icon-image': 'warn', 'icon-size': 0.7, 'icon-allow-overlap': true },
    paint: {},
  })
  m.addLayer({
    id: 'ship-trails',
    type: 'line',
    source: 'ship-trails',
    minzoom: 4,
    layout: { 'line-cap': 'round' },
    paint: { 'line-width': 1.2, 'line-dasharray': [1, 2] },
  })
  m.addLayer({
    id: 'loitering',
    type: 'symbol',
    source: 'loitering',
    minzoom: 3.5,
    layout: { 'icon-image': 'bar', 'icon-size': 0.5, 'icon-allow-overlap': true },
    paint: {},
  })
  m.addLayer({
    id: 'ships',
    type: 'symbol',
    source: 'ships',
    minzoom: 1.5,
    layout: {
      'icon-image': 'bar',
      'icon-size': ['case', ['==', ['get', 'big'], 1], 0.8, 0.6],
      'icon-allow-overlap': true,
    },
    paint: {},
  })
  m.addLayer({
    id: 'diversions',
    type: 'symbol',
    source: 'diversions',
    minzoom: 2.5,
    layout: {
      'icon-image': ['case', ['==', ['get', 'tb'], 1], 'turnback', 'divert'],
      'icon-size': 0.8,
      'icon-offset': [14, -14],
      'icon-allow-overlap': true,
    },
    paint: {},
  })
  m.addLayer({ id: 'aircraft-cluster', type: 'circle', source: 'aircraft', filter: ['has', 'point_count'], paint: {} })
  m.addLayer({
    id: 'aircraft',
    type: 'symbol',
    source: 'aircraft',
    filter: ['!', ['has', 'point_count']],
    layout: {
      'icon-image': 'arrow',
      'icon-size': ['case', ['==', ['get', 'key'], 1], 0.62, 0.48],
      'icon-rotate': ['get', 'trk'],
      'icon-rotation-alignment': 'map',
      'icon-allow-overlap': true,
    },
    paint: {},
  })
  m.addLayer({ id: 'incidents', type: 'circle', source: 'incidents', paint: {} })
  // a base that changed carries a soft halo under its diamond
  m.addLayer({ id: 'bases-halo', type: 'circle', source: 'bases', filter: ['==', ['get', 'hi'], 1], paint: {} })
  // the other 150 from zoom 3.5, hollow, and where they overlap a ring with a count (audit V6), so the globe is not a field of diamonds
  m.addSource('bases-q', { type: 'geojson', data: EMPTY, cluster: true, clusterMaxZoom: 6, clusterRadius: 18 })
  m.addLayer({
    id: 'bases-q-cluster',
    type: 'circle',
    source: 'bases-q',
    minzoom: 3.5,
    filter: ['has', 'point_count'],
    paint: {},
  })
  m.addLayer({
    id: 'bases-q',
    type: 'symbol',
    source: 'bases-q',
    minzoom: 3.5,
    filter: ['!', ['has', 'point_count']],
    layout: { 'icon-image': 'diamond', 'icon-size': 0.8, 'icon-allow-overlap': true },
    paint: {},
  })
  // changed bases show from the world view, filled, over everything
  m.addLayer({
    id: 'bases',
    type: 'symbol',
    source: 'bases',
    layout: {
      'icon-image': ['case', ['==', ['get', 'hi'], 1], 'diamond-fill', 'diamond'],
      'icon-size': 1,
      'icon-allow-overlap': true,
    },
    paint: {},
  })
  paintLive(m)
}
function paintLive(m: maplibregl.Map) {
  const z2 = css('--z2'),
    z3 = css('--z3'),
    crit = css('--crit'),
    fg3 = css('--fg3'),
    cool = css('--cool'),
    happened = css('--happened'),
    sel = css('--sel'),
    bg = css('--bg')
  // heat: orange only when the fire score is strong, faint when it is faint, grey below (HEAT in data.ts)
  const strong: any = ['>=', ['get', 's'], HEAT.strong],
    faint: any = ['>=', ['get', 's'], HEAT.faint]
  m.setPaintProperty(
    'fires',
    'circle-radius',
    zoomed([
      'case',
      strong,
      ['interpolate', ['linear'], ['sqrt', ['get', 'mw']], 1, 1.8, 10, 2.8, 30, 4],
      faint,
      1.4,
      1.1,
    ]),
  )
  m.setPaintProperty('fires', 'circle-color', ['case', faint, z3, fg3])
  m.setPaintProperty('fires', 'circle-opacity', ['case', strong, 0.95, faint, 0.35, 0.3])
  // a changed base: amber or orange, filled, with a rim in the page colour that keeps it off the land; a quiet one: a grey outline
  m.setPaintProperty('bases', 'icon-color', ['match', ['get', 'st'], ['out', 'in'], z3, 'changed', z2, fg3])
  m.setPaintProperty('bases', 'icon-halo-color', bg)
  m.setPaintProperty('bases', 'icon-halo-width', ['case', ['==', ['get', 'hi'], 1], 1.2, 0])
  m.setPaintProperty('bases-q', 'icon-color', fg3)
  m.setPaintProperty('bases-q-cluster', 'circle-color', bg)
  m.setPaintProperty('bases-q-cluster', 'circle-opacity', 0.85)
  m.setPaintProperty('bases-q-cluster', 'circle-stroke-color', fg3)
  m.setPaintProperty('bases-q-cluster', 'circle-stroke-width', 1)
  m.setPaintProperty('bases-q-cluster', 'circle-radius', 10)
  m.setPaintProperty('bases-halo', 'circle-radius', zoomed(8))
  m.setPaintProperty('bases-halo', 'circle-color', ['match', ['get', 'st'], ['out', 'in'], z3, z2])
  m.setPaintProperty('bases-halo', 'circle-opacity', 0.18)
  m.setPaintProperty('aircraft', 'icon-color', ['case', ['==', ['get', 'em'], 1], crit, cool])
  m.setPaintProperty('aircraft', 'icon-opacity', [
    'case',
    ['any', ['==', ['get', 'key'], 1], ['==', ['get', 'em'], 1]],
    1,
    0.6,
  ])
  m.setPaintProperty('aircraft-cluster', 'circle-color', cool)
  m.setPaintProperty('aircraft-cluster', 'circle-opacity', 0.3)
  m.setPaintProperty('aircraft-cluster', 'circle-radius', [
    'interpolate',
    ['linear'],
    ['get', 'point_count'],
    2,
    4,
    50,
    11,
  ])
  m.setPaintProperty('ships', 'icon-color', cool)
  m.setPaintProperty('ship-trails', 'line-color', cool)
  m.setPaintProperty('ship-trails', 'line-opacity', 0.45)
  m.setPaintProperty('incidents', 'circle-radius', zoomed(4.5))
  m.setPaintProperty('incidents', 'circle-color', bg)
  m.setPaintProperty('incidents', 'circle-opacity', 0)
  m.setPaintProperty('incidents', 'circle-stroke-color', happened)
  m.setPaintProperty('incidents', 'circle-stroke-width', 1.5)
  m.setPaintProperty('warnings', 'icon-color', happened)
  m.setPaintProperty('alerts', 'icon-color', css('--fg2'))
  m.setPaintProperty('alerts', 'icon-halo-color', bg)
  m.setPaintProperty('alerts', 'icon-halo-width', 1.5)
  m.setPaintProperty('loitering', 'icon-color', fg3)
  m.setPaintProperty('diversions', 'icon-color', z2)
  m.setPaintProperty('dark', 'icon-color', fg3)
  m.setPaintProperty('dark', 'icon-opacity', 0.55)
  m.setPaintProperty('airports', 'circle-radius', ['case', ['>', ['get', 'st'], 0], 4, 3])
  m.setPaintProperty('airports', 'circle-color', bg)
  m.setPaintProperty('airports', 'circle-opacity', 0)
  m.setPaintProperty('airports', 'circle-stroke-width', 1.3)
  m.setPaintProperty('airports', 'circle-stroke-color', ['match', ['get', 'st'], 2, z3, 1, z2, fg3])
  m.setPaintProperty('drape-edge', 'line-color', sel)
}

/* ---------------------------------------------------------------- basemap (optional) */
/* basemap.pmtiles is cut monthly by the workflow from the Protomaps world build (OpenStreetMap, z0 to 6). When it is there,
   its water draws over the coarse Natural Earth coastline and its roads and towns show from zoom 6. When it is not, the map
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
      'borders',
    )
    m.addLayer({ id: 'bm-water', type: 'fill', source: 'bm', 'source-layer': 'water', paint: {} }, 'borders')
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
/* a country under the pointer, place first (KESTREL_SPEC.md 9): "Iraq · Watch · Reading 58 · 1 tripwire on", the level and the
   reading only once they are shown, and a word where the map hatches it; a country with nothing to say offers to open */
function countryTip(c: CountryRow, hatched: boolean) {
  /* level undefined: not shown yet; null: shown, but too little to read */
  const bits = [
    c.level ? levelWord(c.level) : c.level === null && !hatched ? 'Not enough to read' : '',
    c.score != null ? `signals ${wholeScore(c.score)} of 100` : '',
    c.tw ? `${c.tw} ${c.tw === 1 ? 'tripwire' : 'tripwires'} on` : '',
    hatched ? `${NAME} sees little here` : '',
  ].filter(Boolean)
  return bits.length ? [c.name, ...bits].join(' · ') : `Open ${c.name}`
}
/* an official alert in one line: its kind, the agency with its own level, and where */
function alertTip(a: MapAlert) {
  const where = a.countries.length > 1 ? `${a.countries.length} countries` : a.countries[0]?.name
  return [cap(a.kind), [a.source, a.level].filter(Boolean).join(' '), where].filter(Boolean).join(' · ')
}
function PeekCard({
  p,
  live,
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
  live?: LiveMap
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
    icon = <Newspaper size={15} className="text-happened" />
    title = (x.t || 'Reported incident').replace(/ - [^-]*$/, '')
    sub = [x.loc, x.d && shortDate(x.d.slice(0, 10))].filter(Boolean).join(' · ')
    body = (
      <>
        {(() => {
          const g = (live ? gradeAll(live.incidents).get(x) : null) || 'single'
          return (
            <p className={`${row} flex items-start gap-2`}>
              <span className={gradeClass(g)}>{GRADE_WORD[g]}</span>
              <span>{GRADE_SAYS[g]}</span>
            </p>
          )
        })()}
        <p className={row}>
          Reported{x.src ? ` by ${x.src.replace(/^https?:\/\//, '').replace(/\/$/, '')}` : ' in the news'}. Not checked
          by {NAME}.
        </p>
        {x.u && (
          <a
            className="mt-2 inline-flex items-center gap-1 rounded-r1 border border-line px-2 py-1 text-2xs text-fg2 hover:bg-s2 hover:text-fg"
            href={x.u}
            target="_blank"
            rel="noreferrer"
          >
            Read the report <ExternalLink size={11} />
          </a>
        )}
      </>
    )
    if (x.th && name(x.th)) action = [`Open ${name(x.th)}`, { v: 'theatre', id: x.th, tab: 'ground' }]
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
