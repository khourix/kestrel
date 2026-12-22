import {
  memo,
  useCallback,
  useDeferredValue,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
  type SyntheticEvent,
} from 'react'
import { Search, ExternalLink, X, MapPin } from 'lucide-react'
import {
  GROUPS,
  useSignals,
  useSeries,
  useCountry,
  useLane,
  usePlaces,
  fold,
  type PlaceRow,
  useBuildup,
  useCountrySignals,
  fmtZ,
  shortDate,
  short,
  groupTone,
  stepFixed,
  routeHref,
  wireName,
  signalsPhrase,
  type Brief,
  type Route,
  type Signal,
  type Group,
  type Buildup,
  type SeriesFile,
} from '../data/data'
import {
  Tabs,
  Spark,
  Lnk,
  Facts,
  Skeleton,
  Failed,
  Explain,
  useWidth,
  Shape,
  Door,
  Opening,
  OpeningHold,
  AmberKey,
} from '../components/ui'
import { gapsIn, linePath, type Gap } from '../components/line'
import { JumpChips, More, pinTop, useGrow } from '../components/pane'
import { VList } from '../components/vlist'
import { kindOf, zMark, zWord } from './views'
import { useSetWalk } from '../app/walk'
import type { SignalsShow } from '../app/address'
import { countryBuildup, countrySignalRows, mostUnusual, type SignalRow } from '../data/bycountry'

/* Signals: the build-up wall (every theatre against the last 60 days), where the unusual readings sit (theatre by group), and
   every series, the 50 most unusual first and the rest on request. A switch shows the same page by country, from one file
   (data/bycountry.ts): the 17 countries furthest from their usual, and every signal scored in a country. A place filter acts on the
   whole page. A row opens the signal's drawer (signaldrawer.tsx) over the
   page, at the signal's own address, /signal/<id>/. The filters are in the address too: a theatre as /signals/<theatre>/, a place,
   a group and what the list shows as ?place=, ?group= and ?show=. */

type Go = (r: Route, replace?: boolean) => void
/* a row of the list: a theatre's signal, or with a place filter a place's own, each labelled with its place */
type LRow = SignalRow
/* the pipeline's words (contract.py, share.py): a signal is scoring when its status is ok and it has a reading; strong at 3 or more
   from its usual (brief counts.strong), unusual at 2. For most series that is 3 SD; an action series ("step", travel-advisory level
   sums) reads 3 per level it moved in 14 days, a rating series ("event", CrisisWatch) 2.5 per point of its rating (stats.STEP_Z,
   stats.EVENT_Z), so those are not in SD */
const scoring = (s: Pick<Signal, 'status' | 'z'>) => s.status === 'ok' && s.z != null
const isStrong = (s: Pick<Signal, 'status' | 'z'>) => scoring(s) && Math.abs(s.z!) >= 3
const isUnusual = (s: Pick<Signal, 'status' | 'z'>) => scoring(s) && Math.abs(s.z!) >= 2
const inSD = (s: Signal) => s.event !== 'step' && s.event !== 'event'
const STATUS: Record<string, string> = {
  ok: 'scoring',
  collecting: 'collecting history',
  awaiting_key: 'needs a free key',
  error: 'failed this run',
  place: 'not scored here',
  late: 'late',
}
type Only = 'all' | SignalsShow
const ONLY: [Only, string][] = [
  ['all', 'All'],
  ['unusual', 'Unusual'],
  ['strong', 'Strong'],
  ['off', 'Not scoring'],
  ['tripwires', 'Tripwires'],
]
/* by country the list holds only what is scored there, and the tripwires are the theatres' */
const ONLY_COUNTRY = ONLY.filter(([k]) => k !== 'off' && k !== 'tripwires')
/* as many rows as there are theatres with signals of their own, so the switch moves nothing under the grid and the chart */
const TOP_COUNTRIES = 17
const PAGE = 50
const where = (brief: Brief, id: string) =>
  id === 'global' ? 'Worldwide' : short(brief.theatres.find(t => t.id === id)?.name || id)
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
const andList = (xs: string[]) =>
  xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1]
/* dates with the year when it is not this one: "13 Nov", "4 Mar 2024", a month "Oct 2026" */
const thisYear = new Date().getUTCFullYear()
const longDate = (d: string, monthly = false) => {
  if (monthly || d.length === 7) d = d.slice(0, 7)
  if (d.length === 7)
    return new Date(d + '-01T00:00Z')
      .toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' })
      .replace('Sept', 'Sep')
  return shortDate(d.slice(0, 10)) + (+d.slice(0, 4) === thisYear ? '' : ' ' + d.slice(0, 4))
}
const openDialog = () => !!document.querySelector('[role=dialog]')

/* the opening sentence: SD only for the series scored in SD; the action and rating series that read strong are named apart, in words */
function ledeOf(all: Signal[]): string {
  const st = all.filter(isStrong)
  const nSc = all.filter(scoring).length,
    nSt = st.filter(s => inSD(s) && s.theatre !== 'global').length,
    nStG = st.filter(s => inSD(s) && s.theatre === 'global').length
  const cw = st.filter(s => s.event === 'event' && s.id.startsWith('crisiswatch')).length,
    ev = st.filter(s => s.event === 'event').length - cw
  const adv = st.filter(s => s.event === 'step' && s.id.startsWith('state')).length,
    stp = st.filter(s => s.event === 'step').length - adv
  const apart = [
    cw && `${plural(cw, 'Crisis Group rating is', 'Crisis Group ratings are')} at a conflict-risk alert`,
    ev && `${plural(ev, 'other rating reads', 'other ratings read')} high`,
    adv &&
      `${plural(adv, 'sum of US travel-advisory levels', 'sums of US travel-advisory levels')} moved by a level or more in two weeks`,
    stp && `${plural(stp, 'other series', 'other series')} moved by a step or more`,
  ].filter(Boolean) as string[]
  return (
    `${signalsPhrase(all.length, nSc)} today, each against its own history. ` +
    `${nSt} ${nSt === 1 ? 'reads' : 'read'} strong in the theatres${nStG ? ` and ${nStG} worldwide` : ''}, 3 SD or more from usual${apart.length ? `, and ${andList(apart)}` : ''}.`
  )
}

/* the same by country: how many are scored and strong, and where the strong ones are, in the order of the grid's rows (order) */
function ledeByCountry(rows: LRow[], order: string[]): string {
  const st = rows.filter(isStrong),
    by = new Map<string, { name: string; n: number }>()
  for (const s of st) by.set(s.theatre, { name: s.place!, n: (by.get(s.theatre)?.n ?? 0) + 1 })
  const top = order.flatMap(id => by.get(id) ?? []).slice(0, 3)
  return (
    `${rows.length.toLocaleString('en-GB')} signals are scored in ${new Set(rows.map(s => s.theatre)).size} countries today, each against its own history. ` +
    (st.length
      ? `${st.length} ${st.length === 1 ? 'reads' : 'read'} strong, 3 SD or more from usual, in ${plural(by.size, 'country', 'countries')}: the most in ${andList(top.map(x => `${x.name} (${x.n})`))}.`
      : 'None reads strong, 3 SD or more from usual.')
  )
}

/* One screen (proposal 6): the title with the filter, one opening sentence that gives the counts once (audit U1, B4), the theatre-by-group grid on the left as the navigator,
   the build-up wall at full width, and the list a page at a time ("1–6 of 980"). A signal opens in the drawer over the right side
   (signaldrawer.tsx): ↑ ↓ step through this list as filtered, Esc closes.
   On a phone the page opens on the wall, with a switch for the grid and the list. */
export function SignalsView({
  th,
  by,
  place,
  group,
  show,
  open,
  brief,
  go,
  phone = false,
}: {
  th?: string
  /* by country instead of by theatre */
  by?: 'country'
  place?: string
  group?: string
  show?: SignalsShow
  /* the signal open in the drawer over this page */
  open?: string
  brief: Brief
  go: Go
  phone?: boolean
}) {
  const sq = useSignals()
  const all = useMemo(() => sq.data?.signals || [], [sq.data])
  const [q, setQ] = useState('')
  /* the theatre, the place, the group and what the list shows are the address, so a filtered list can be sent on, and a reload and
     Back find it. A filter changes the address in place; a square of the grid is a step of its own. */
  const g = GROUPS.find(x => x.toLowerCase() === group?.toLowerCase()) ?? null,
    byCountry = by === 'country',
    only: Only = byCountry && !ONLY_COUNTRY.some(([k]) => k === show) ? 'all' : (show ?? 'all')
  const to = (patch: { th?: string; by?: 'country'; place?: string; g?: Group | null; only?: Only }): Route => {
    const n = { th, by, place, g, only, ...patch }
    return {
      v: 'signals',
      ...(n.by ? { by: n.by } : {}),
      ...(n.place ? { place: n.place } : n.th && !n.by ? { th: n.th } : {}),
      ...(n.g ? { group: n.g.toLowerCase() } : {}),
      ...(n.only !== 'all' ? { show: n.only } : {}),
    }
  }
  const t = place ? null : th || null // the theatre filter is the address: /signals/<theatre>/; a place filter replaces it
  /* the place filter (section 8.8): ?place=<id>. A country lists its own signals (from its file) and the theatre signals of its
     theatres; a lane its own and its theatres'; a theatre or a site the signals of its theatres. */
  const pq = usePlaces()
  const prow = place ? pq.data?.places.find(r => r.id === place) : undefined
  const pk = prow?.k ?? (place?.length === 3 ? 'c' : undefined)
  const cq = useCountry(place || '', pk === 'c')
  const lq = useLane(place || '', pk === 'l')
  const placeName = prow?.n ?? cq.data?.name ?? lq.data?.name ?? place
  /* every country's signals: the page by country, and the row a country filter adds to the build-up chart */
  const csq = useCountrySignals(byCountry || pk === 'c')
  const byRows = useMemo(() => (byCountry && csq.data ? countrySignalRows(csq.data) : []), [byCountry, csq.data])
  const lateC = useMemo(
    () => new Set((cq.data?.health?.families || []).filter(f => f.late || !f.day).map(f => f.id)),
    [cq.data],
  )
  const placeRows = useMemo<LRow[] | null>(() => {
    if (!place || byCountry) return null
    const th =
      pk === 't'
        ? [place]
        : (prow?.in ??
            (pk === 'c' ? cq.data?.theatres.map(x => x.id) : pk === 'l' ? lq.data?.theatres.map(x => x.id) : [])) ||
          []
    const own: LRow[] =
      pk === 'c' && cq.data
        ? (cq.data.signals || []).map(x => ({
            id: `${x.id}.${cq.data!.id}`,
            label: x.label,
            group: x.group ?? null,
            sub: '',
            theatre: cq.data!.id,
            z: x.z ?? null,
            /* a series the country's health marks late (or never read) says so, as on the dossier (K5) */
            status: lateC.has(x.id) ? 'late' : x.z != null ? 'ok' : 'place',
            stale: '',
            last: x.day ?? '',
            lagging: false,
            kind: 'daily',
            why: x.says,
            url: x.url,
            event: null,
            spark: x.points.slice(-60).map(p => p[1]),
            place: `${cq.data!.name} (country)`,
          }))
        : pk === 'l' && lq.data
          ? lq.data.signals.map(x => ({
              id: `${x.id}.${lq.data!.id}`,
              label: x.label,
              group: 'Logistics' as Group,
              sub: '',
              theatre: lq.data!.id,
              z: null,
              status: 'place',
              stale: '',
              last: x.day ?? '',
              lagging: false,
              kind: 'daily',
              why: '',
              url: '',
              event: null,
              spark: [],
              place: `${lq.data!.name} (sea lane)`,
            }))
          : []
    return [
      ...own,
      ...all.filter(s => th.includes(s.theatre)).map(s => ({ ...s, place: `${where(brief, s.theatre)} (theatre)` })),
    ]
  }, [place, byCountry, pk, prow, cq.data, lq.data, all, brief, lateC])
  const base: LRow[] = useMemo(
    () => (byCountry ? (place ? byRows.filter(s => s.theatre === place) : byRows) : (placeRows ?? all)),
    [byCountry, place, byRows, placeRows, all],
  )
  /* the rows of the grid. By theatre: all of them, or with a place filter that place's own row and its theatres'. By country: the 17
     furthest from their usual, with the picked one first when it is not among them. */
  const top = useMemo(() => (csq.data ? mostUnusual(csq.data, TOP_COUNTRIES) : []), [csq.data])
  const gridRows = useMemo<[string, string][]>(() => {
    if (byCountry) {
      const names = Object.fromEntries((csq.data?.countries ?? []).map(c => [c.id, c.name]))
      return (place && names[place] && !top.includes(place) ? [place, ...top] : top).map(id => [id, names[id]])
    }
    if (placeRows) {
      const ids = [...new Set(placeRows.map(s => s.theatre))]
      return ids.map(id => [
        id,
        id === place && pk !== 't'
          ? (placeName ?? id)
          : where(brief, id) + (id !== place && pk === 'c' ? ' theatre' : ''),
      ])
    }
    return [
      ...(sq.isPending || all.some(s => s.theatre === 'global') ? ['global'] : []),
      ...[...brief.theatres].sort((a, b) => (b.score ?? -1) - (a.score ?? -1)).map(x => x.id),
    ].map(id => [id, where(brief, id)])
  }, [byCountry, csq.data, top, place, placeRows, placeName, pk, brief, all, sq.isPending])
  /* the build-up chart's: the same places, with a theatre picked on the grid alone */
  const bq = useBuildup(!byCountry)
  const wall = useMemo<Buildup | undefined>(() => {
    if (byCountry)
      return (
        csq.data && { generated: '', dates: csq.data.dates, theatres: countryBuildup(csq.data, place ? [place] : top) }
      )
    const b = bq.data
    if (!b) return b
    const want = placeRows ? gridRows.map(r => r[0]) : t && t !== 'global' ? [t] : null
    if (!want) return b
    const own = pk === 'c' && place && csq.data ? countryBuildup(csq.data, [place], b.dates) : []
    const named = Object.fromEntries(gridRows)
    return {
      ...b,
      theatres: [
        ...own,
        ...b.theatres.filter(r => want.includes(r.id)).map(r => ({ ...r, name: named[r.id] ?? r.name })),
      ],
    }
  }, [byCountry, csq.data, bq.data, place, top, placeRows, gridRows, t, pk])
  const dq = useDeferredValue(q) // typing stays quick; the list follows a frame later
  /* the phone's list is further down the page: a square picked on the grid, or the tripwire door, brings it up under the chips */
  const toList = () => {
    const el = document.getElementById('sg-list'),
      sc = el?.closest('[data-phone-scroll]') as HTMLElement | null
    if (el && sc)
      sc.scrollTo({
        top: el.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop - pinTop(sc) - 52,
      })
  }
  /* a phone opened on a filtered address (a place, a group or Tripwires) lands on the list it asked for */
  useEffect(() => {
    if (phone && (only === 'tripwires' || place || group) && !sq.isPending) requestAnimationFrame(() => toList())
  }, [sq.isPending])
  const list = useMemo(() => {
    const needle = dq.toLowerCase().trim()
    return (
      base
        .filter(
          s =>
            (!g || s.group === g) &&
            (!t || s.theatre === t) &&
            (only === 'all' ||
              only === 'tripwires' ||
              (only === 'unusual' && isUnusual(s)) ||
              (only === 'strong' && isStrong(s)) ||
              (only === 'off' && !scoring(s))) &&
            (!needle ||
              `${s.label} ${s.sub} ${s.id} ${s.group ?? ''} ${s.place ?? where(brief, s.theatre)}`
                .toLowerCase()
                .includes(needle)),
        )
        /* between two as far from usual, the one on the warning side first */
        .sort(
          (a, b) => (b.z == null ? -1 : Math.abs(b.z)) - (a.z == null ? -1 : Math.abs(a.z)) || (b.z ?? 0) - (a.z ?? 0),
        )
    )
  }, [base, dq, g, t, only, brief])
  useSetWalk(useMemo(() => list.map(s => s.id), [list]))
  /* a grid square filters by theatre, or by country, and by group; the same square again clears both */
  const picked = byCountry || placeRows ? (place ?? null) : t
  const pick = (id: string, gr: Group) => {
    const at = (x?: string) => (byCountry || (placeRows && id === place) ? { place: x } : { th: x, place: undefined })
    go(picked === id && g === gr ? to({ ...at(), g: null }) : to({ ...at(id), g: gr }))
    if (phone) requestAnimationFrame(() => toList())
  }
  /* Escape clears the filter box before the app's own Escape */
  const qRef = useRef(q)
  qRef.current = q
  useEffect(() => {
    const k = (e: globalThis.KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented || openDialog()) return
      if (qRef.current && (e.target as HTMLElement)?.closest?.('[data-filter]')) {
        e.preventDefault()
        setQ('')
      }
    }
    addEventListener('keydown', k, true)
    return () => removeEventListener('keydown', k, true)
  }, [])

  /* the opening sentence, worked out from the signals, and the page's explanation under it (audit B4) */
  const how = (
    <>
      Each public signal is scored against its own history, mostly in standard deviations (SD). The grid shows where the
      unusual signals sit, by {byCountry ? 'country' : 'theatre'} and group; the wall shows how many groups were unusual
      each day; the list holds every signal, most unusual first. A signal is one input, never a verdict.
    </>
  )
  /* Markets and People are read for theatres only, so by country the page has no column for them */
  const groups = useMemo<readonly Group[]>(
    () => (byCountry && byRows.length ? GROUPS.filter(x => byRows.some(s => s.group === x)) : GROUPS),
    [byCountry, byRows],
  )
  const opening = (byCountry ? byRows : all).length ? (
    <Opening sentence={byCountry ? ledeByCountry(byRows, top) : ledeOf(all)} how={how} />
  ) : null
  const pending = byCountry ? csq.isPending : sq.isPending
  const switcher = (
    <Tabs
      variant="seg"
      label="Signals by"
      value={byCountry ? 'country' : 'theatre'}
      onChange={v => go(to({ by: v === 'country' ? 'country' : undefined, th: undefined, place: undefined }), true)}
      tabs={[
        ['theatre', 'Theatres'],
        ['country', 'Countries'],
      ]}
    />
  )
  const filter = (
    <label
      data-filter
      className="flex h-9 min-w-0 flex-1 items-center gap-2 rounded-r2 border border-line bg-s1 px-3 focus-within:border-line2"
    >
      <Search size={14} className="shrink-0 text-fg3" aria-hidden />
      <input
        value={q}
        onChange={e => setQ(e.target.value)}
        placeholder="Find a signal"
        aria-label="Find a signal by its name, its source or its place"
        className="w-full bg-transparent text-sm outline-none placeholder:text-fg3"
      />
    </label>
  )
  /* a theatre has its own address, and only a country can be read by country */
  const placePick = (
    <PlacePick
      places={pq.data?.places}
      pick={r =>
        go(
          r.k === 't'
            ? to({ by: undefined, place: undefined, th: r.id })
            : to({ by: r.k === 'c' ? by : undefined, th: undefined, place: r.id }),
        )
      }
    />
  )
  const onlySegs = (
    <Tabs
      variant="seg"
      label="Show"
      value={only}
      onChange={v => go(to({ only: v }), true)}
      tabs={byCountry ? ONLY_COUNTRY : ONLY}
    />
  )
  const matrix = (
    <Matrix
      all={byCountry ? byRows : (placeRows ?? all)}
      rows={gridRows}
      groups={groups}
      hold={byCountry ? TOP_COUNTRIES : brief.theatres.length + 1}
      pending={pending}
      t={picked}
      g={g}
      pick={pick}
      note={
        byCountry && csq.data
          ? `The ${top.length} of ${csq.data.countries.length} countries furthest from their usual. `
          : ''
      }
    />
  )
  const chart = (
    <Wall
      go={go}
      b={wall}
      groups={groups}
      pending={byCountry ? csq.isPending : bq.isPending}
      hold={byCountry ? TOP_COUNTRIES : brief.theatres.length}
      by={byCountry ? 'country' : 'theatre'}
      own={!byCountry && pk === 'c' ? place : undefined}
    />
  )
  const lst =
    only === 'tripwires' ? (
      <WireWeek brief={brief} t={t} go={go} phone={phone} />
    ) : (
      <SignalList
        list={list}
        total={base.length}
        pending={pending || (!byCountry && !!place && (pk === 'c' ? cq.isPending : pk === 'l' ? lq.isPending : false))}
        bare={byCountry}
        groups={groups}
        brief={brief}
        g={g}
        setG={x => go(to({ g: x }), true)}
        scope={place ? placeName || place : t ? where(brief, t) : null}
        clearT={() => go(to({ th: undefined, place: undefined }))}
        sel={open}
        select={id => go({ v: 'signal', id })}
        phone={phone}
      />
    )
  const src = byCountry ? csq : sq
  if (src.isError && !src.data)
    return (
      <Failed
        what={byCountry ? 'the signals by country' : 'the signals'}
        error={src.error}
        retry={() => src.refetch()}
        back={
          byCountry
            ? ['Signals by theatre', () => go({ v: 'signals' }, true)]
            : ['Back to World', () => go({ v: 'brief' })]
        }
      />
    )
  /* the phone: one page (proposal 22): the grid of where it is unusual fills the first screen, then the build-up wall, then the
     list, with three pinned chips that jump between them; a square scrolls down to the list it filters */
  if (phone)
    return (
      <div className="pb-4">
        <div className="px-4 pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-lg font-semibold leading-tight tracking-tighter">Signals</h1>
            {switcher}
          </div>
          {opening && <div className="mt-2">{opening}</div>}
          <AmberKey className="mt-2" />
        </div>
        <div className="mt-2">
          <JumpChips
            label="Parts of Signals"
            items={[
              ['sg-where', 'Where'],
              ['sg-wall', 'Build-up'],
              ['sg-list', 'All signals'],
            ]}
          />
        </div>
        <div className="@min-[740px]:grid @min-[740px]:grid-cols-[400px_minmax(0,1fr)] @min-[740px]:items-start">
          <div id="sg-where" className="px-3 pt-2">
            {matrix}
          </div>
          <div id="sg-wall" className="px-3 pt-3 @min-[740px]:pt-2">
            {chart}
          </div>
        </div>
        <div id="sg-list" className="scroll-mt-[112px] px-3 pt-3">
          <div className="mb-2 grid gap-2 [&_[data-filter]]:h-11">
            {filter}
            {placePick}
          </div>
          <div className="mb-2 [&_[role=radiogroup]]:w-full">{onlySegs}</div>
          {lst}
        </div>
        <div className="px-3">
          <Door to={{ v: 'ground' }} go={go} label="Satellite" sub="Sites on satellite radar, heat and the sea lanes" />
        </div>
      </div>
    )
  return (
    /* under 800 px tall the page scrolls down and the list keeps room for eight rows or more (proposal 32) */
    <div className="relative flex h-full min-h-0 flex-col px-5 pb-4 pt-4 short:h-auto">
      <div className="flex shrink-0 flex-wrap items-center gap-x-8 gap-y-2">
        <h1 className="text-xl font-semibold leading-none tracking-tighter">Signals</h1>
        {switcher}
        <div className="ml-auto flex min-w-[min(100%,720px)] items-center gap-2">
          {filter}
          {placePick}
          {onlySegs}
        </div>
      </div>
      {/* the opening's room is held while the signals load, so the grid and the list do not drop when it lands (click-through audit) */}
      {opening ? <div className="mt-2 shrink-0">{opening}</div> : pending && <OpeningHold className="mt-2 shrink-0" />}
      <AmberKey className="mt-2 shrink-0" />
      <div className="mt-3 grid min-h-0 flex-1 grid-cols-[288px_minmax(0,1fr)] gap-3 short:h-[860px] short:flex-none">
        {/* the grid scrolls inside its pane when the screen is too short for it, instead of losing its last rows and note */}
        <div className="scroll-thin min-h-0 overflow-y-auto">{matrix}</div>
        <div className="flex min-h-0 min-w-0 flex-col gap-3">
          <div className="shrink-0">{chart}</div>
          {lst}
        </div>
      </div>
    </div>
  )
}

/* ---------------------------------------------------------------- the week's tripwires */
/* The dispatch's tripwire door lands here: every tripwire that fired in the last 7 days, newest first, a page at a time.
   A row opens its theatre; a theatre picked on the grid narrows the list to it. */
function WireWeek({ brief, t, go, phone }: { brief: Brief; t: string | null; go: Go; phone: boolean }) {
  /* the tripwires lit now, the same count as the dispatch's figure; each with its latest firing from the feed when the feed holds it */
  const names = brief.replay?.tripwires || {}
  const from = new Date(Date.parse(brief.generated.slice(0, 10) + 'T00:00Z') - 6 * 864e5).toISOString().slice(0, 10)
  const rows = useMemo(
    () =>
      brief.theatres
        .filter(x => !t || x.id === t)
        .flatMap(x =>
          (x.tellsLit || []).map(id => {
            const name = names[id] || wireName({ id, name: id })
            const f = brief.feed
              .filter(f => f.kind === 'tell' && f.theatre === x.id && f.title === name)
              .sort((a, b) => b.date.localeCompare(a.date))[0]
            return {
              theatre: x.id,
              id,
              name,
              date: f?.date.slice(0, 10) || null,
              detail: f?.detail || 'Tripwire',
              to: { view: 'theatre', id: x.id },
            }
          }),
        )
        .sort((a, b) => (b.date || '').localeCompare(a.date || '')),
    [brief, t, names],
  )
  /* a short list: it scrolls in its pane (audit U1: no pager) */
  return (
    <section
      aria-label="Tripwires this week"
      className={`flex min-w-0 flex-col rounded-r3 border border-line bg-s1 ${phone ? '' : 'min-h-0 flex-1'}`}
    >
      <div className="flex shrink-0 items-center gap-3 px-4 pb-1 pt-2">
        <h2 className="text-sm font-semibold">
          Tripwires this week{' '}
          <span className="font-normal text-fg3">
            {rows.length} lit, fired since {shortDate(from)}
            {t ? `, ${where(brief, t)}` : ''}
          </span>
        </h2>
      </div>
      <ul className={phone ? 'px-4' : 'scroll-thin min-h-0 flex-1 overflow-y-auto px-4'}>
        {rows.length === 0 ? (
          <li className="py-3 text-xs text-fg3">No tripwire fired in the last 7 days{t ? ' here' : ''}.</li>
        ) : (
          rows.map(f => (
            <li key={f.theatre + f.id} className="border-t border-line first:border-0">
              <Lnk
                to={{ v: 'theatre', id: f.theatre }}
                go={go}
                className="grid grid-cols-[64px_minmax(0,1fr)] items-baseline gap-3 py-2 hover:bg-s2"
              >
                <span className="num font-mono text-2xs text-fg3">{f.date ? shortDate(f.date) : '–'}</span>
                <span className="min-w-0">
                  <span className="flex items-baseline gap-2 text-xs">
                    <i aria-hidden className="h-1.5 w-1.5 shrink-0 translate-y-[-1px] rounded-full bg-z2" />
                    <b className="font-medium">{where(brief, f.theatre)}</b>
                    <span className="text-fg2">{f.name}</span>
                  </span>
                  <span className="block text-2xs text-fg3">{f.detail}</span>
                </span>
              </Lnk>
            </li>
          ))
        )}
      </ul>
      <div className="flex h-10 shrink-0 items-center gap-3 border-t border-line px-4">
        <span className="text-2xs text-fg3">Each tripwire's record is on Record, Tripwires</span>
      </div>
    </section>
  )
}

/* ---------------------------------------------------------------- the build-up wall */
/* Breadth counts the groups that read high that day; a group reads high at 2 or more, the step the theatre dossier's build-up strips
   start their amber at (groupTone), which is also the pipeline's line for a group that is firing (config.THRESH_WATCH). */
const HIGH = 2
type WallView = 'Breadth' | Group
const GROUP_COUNT = ['no', 'one', 'two', 'three', 'four', 'five']
/* the five groups in the one order the app uses everywhere (GROUPS, audit U6) */
const WALL_VIEWS: WallView[] = ['Breadth', ...GROUPS]
/* Breadth is a count, not a distance from usual, so it is drawn in ink, not amber (audit U6: amber means one thing on this page) */
const BREADTH_TONE = [
  'var(--z0)',
  'color-mix(in oklab, var(--fg) 28%, transparent)',
  'color-mix(in oklab, var(--fg) 55%, transparent)',
  'var(--fg2)',
]
const groupWord = (z: number) => (z >= 3 ? 'very high' : z >= 2 ? 'high' : z >= 1 ? 'raised' : 'usual')
const BREADTH_KEY: [string, string][] = [
  [BREADTH_TONE[0], 'no group high'],
  [BREADTH_TONE[1], 'one'],
  [BREADTH_TONE[2], 'two'],
  [BREADTH_TONE[3], 'three or more'],
]
type Cell = { v: number | null; text: string }
type Row = { id: string; name: string; cells: Cell[]; last: number | null; recent: number; high: Group[] }
type RC = [number, number]

function wallRows(b: Buildup, view: WallView, n: number, groups: readonly Group[]): Row[] {
  const fit = (h?: (number | null)[] | null) => {
    const x = (h || []).slice(-n)
    return [...Array(n - x.length).fill(null), ...x] as (number | null)[]
  }
  return b.theatres
    .map(r => {
      const hs = Object.fromEntries(GROUPS.map(gr => [gr, fit(r.groups?.[gr])])) as Record<Group, (number | null)[]>
      const cells: Cell[] = Array.from({ length: n }, (_, i) => {
        if (view !== 'Breadth') {
          const z = hs[view][i]
          return { v: z, text: z == null ? 'No data' : `${view} reads ${stepFixed(z)}, ${groupWord(z)}` }
        }
        const read = GROUPS.filter(gr => hs[gr][i] != null),
          high = read.filter(gr => hs[gr][i]! >= HIGH)
        return {
          v: read.length ? high.length : null,
          text: !read.length
            ? 'No data'
            : high.length
              ? `${high.length} of ${groups.length} groups high: ${high.join(', ')}`
              : 'No group high',
        }
      })
      return {
        id: r.id,
        name: short(r.name),
        cells,
        last: cells[n - 1]?.v ?? null,
        recent: cells.slice(-14).reduce((a, c) => a + (c.v || 0), 0),
        high: GROUPS.filter(gr => (hs[gr][n - 1] ?? 0) >= HIGH),
      }
    })
    .sort((a, b) => (b.last ?? -1) - (a.last ?? -1) || b.recent - a.recent || a.name.localeCompare(b.name))
}

/* the wall's last day in one line; theatres that tie at the top are all named */
function wallSummary(rows: Row[], view: WallView, day: string, many = 'theatres'): string {
  const one = many === 'theatres' ? 'theatre' : 'country'
  const lit = rows.filter(r => (r.last ?? 0) >= (view === 'Breadth' ? 1 : HIGH))
  if (!lit.length)
    return view === 'Breadth'
      ? `On ${day}, no ${one} had a group far from its usual.`
      : `On ${day}, no ${one} read high in ${view}.`
  if (view === 'Breadth') {
    const top = rows.filter(r => r.last === rows[0].last),
      k = rows[0].last!
    const named = top.length > 4 ? `${top.length} ${many}` : andList(top.map(r => `${r.name} (${r.high.join(', ')})`))
    return `On ${day}, ${lit.length} of ${rows.length} ${many} had at least one group high. The most: ${named}, with ${k}${top.length > 1 ? ' each' : ''}.`
  }
  const v = stepFixed(rows[0].last!),
    top = rows.filter(r => r.last != null && stepFixed(r.last) === v)
  return `On ${day}, ${lit.length} of ${rows.length} ${many} read high in ${view}. The highest: ${top.length > 4 ? `${top.length} ${many}` : andList(top.map(r => r.name))} at ${v}${top.length > 1 ? ' each' : ''}.`
}

/* The wall draws its 1,000 or so cells once per view (WallGrid is memoised and its cells hold no handlers); hover, focus and the
   tooltip live in the small WallTip beside it, and the roving tab stop moves in the DOM, so pointing at a day redraws one box */
const Wall = memo(function Wall({
  go,
  b,
  groups,
  pending,
  hold,
  by,
  own,
}: {
  go: Go
  b?: Buildup
  groups: readonly Group[]
  pending: boolean
  /* the rows to hold the room for while it loads */
  hold: number
  by: 'theatre' | 'country'
  /* the one row that is a country, among its theatres' */
  own?: string
}) {
  const [asked, setView] = useState<WallView>('Breadth')
  const view = asked === 'Breadth' || groups.includes(asked) ? asked : 'Breadth'
  const [hover, setHover] = useState<RC | null>(null)
  const [focus, setFocus] = useState<RC | null>(null)
  const gridRef = useRef<HTMLDivElement>(null),
    tipBox = useRef<HTMLDivElement>(null),
    touched = useRef(false)
  const n = b ? Math.min(60, b.dates.length) : 0
  const dates = useMemo(() => (b ? b.dates.slice(-n) : []), [b, n])
  const rows = useMemo(() => (b && n ? wallRows(b, view, n, groups) : []), [b, view, n, groups])
  const draw = !!b && n >= 2 && rows.length > 0
  /* a tooltip opened by touch clears on a tap anywhere else */
  useEffect(() => {
    if (!hover || !touched.current) return
    const off = (e: PointerEvent) => {
      if (!gridRef.current?.contains(e.target as Node) || !(e.target as HTMLElement).closest('[data-rc]')) {
        touched.current = false
        setHover(null)
      }
    }
    document.addEventListener('pointerdown', off, true)
    return () => document.removeEventListener('pointerdown', off, true)
  }, [hover])
  const open = useCallback(
    (id: string) => go(by === 'country' || id === own ? { v: 'country', id } : { v: 'theatre', id }),
    [go, by, own],
  )
  const head = (
    <div className="mb-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
      <h2 id="wall-h" className="text-sm font-semibold text-fg">
        Build-up{n > 1 ? `, last ${n} days` : n === 1 ? ', one day so far' : ''}{' '}
        {/* under 960 px tall the line under the wall says it, and the switches share the title's line */}
        <span className="text-2xs font-normal text-fg3 mid:sr-only">
          {view === 'Breadth'
            ? `how many of the ${GROUP_COUNT[groups.length]} groups read high each day`
            : `how unusual ${view} reads each day`}
        </span>
      </h2>
      {(draw || pending) && (
        <div role="group" aria-label="Colour the wall by" className="flex flex-wrap gap-1">
          {WALL_VIEWS.filter(v => v === 'Breadth' || groups.includes(v)).map(v => (
            <button
              key={v}
              disabled={!draw}
              aria-pressed={view === v}
              onClick={() => {
                setView(v)
                setHover(null)
              }}
              className={`tap min-h-6 rounded-full border px-3 py-0.5 text-2xs transition-colors duration-hover ${view === v ? 'border-sel bg-sel font-medium text-selink' : 'border-edge text-fg2 hover:text-fg'}`}
            >
              {v}
            </button>
          ))}
        </div>
      )}
    </div>
  )
  const frame = (body: ReactNode) => (
    <section
      aria-labelledby="wall-h"
      className="rounded-r3 border border-line bg-s1 px-4 pb-2 pt-2 [--wr:19px] mid:[--wr:13px]"
    >
      {head}
      {body}
    </section>
  )
  /* the wall's own size while it loads: a row per theatre, the dates and the legend, so the list under it does not move (audit P3) */
  if (pending)
    return frame(
      <div aria-hidden className="rounded-r2 bg-z0" style={{ height: `calc(var(--wr) * ${hold} + 45px)` }} />,
    )
  if (!draw)
    return frame(
      <p className="text-xs text-fg3">
        {!b
          ? 'The build-up wall is not in this data run.'
          : !b.theatres.length
            ? 'No group of signals is read here yet.'
            : 'Too few days to draw the wall yet.'}{' '}
        Each {by === 'country' ? 'country' : 'theatre'}'s page shows its own signals.
      </p>,
    )

  const day = longDate(dates[n - 1])
  return frame(
    <>
      <div ref={tipBox} className="relative">
        <div
          className="scroll-thin -mx-1 overflow-x-auto px-1 pb-1 max-[899px]:overflow-x-hidden"
          onScroll={() => {
            if (hover) setHover(null)
          }}
        >
          <WallGrid
            gridRef={gridRef}
            rows={rows}
            dates={dates}
            view={view}
            setHover={setHover}
            setFocus={setFocus}
            touched={touched}
            open={open}
            by={by}
            own={own}
          />
        </div>
        <WallTip at={hover || focus} rows={rows} dates={dates} gridRef={gridRef} tipBox={tipBox} />
      </div>
      <div
        className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-2xs text-fg3"
        aria-label="Legend"
        role="group"
      >
        {view === 'Breadth' ? (
          <>
            <span className="font-medium text-fg2">Groups high that day</span>
            {BREADTH_KEY.map(([c, l]) => (
              <span key={l} className="inline-flex items-center gap-2">
                <i aria-hidden className="h-2.5 w-2.5 rounded-r1" style={{ background: c }} />
                {l}
              </span>
            ))}
          </>
        ) : (
          <span>{view}: amber as in the key at the top of the page</span>
        )}
        <span className="inline-flex items-center gap-2">
          <i aria-hidden className="h-2.5 w-2.5 rounded-r1 shadow-[inset_0_0_0_1px_var(--line2)]" />
          no data
        </span>
      </div>
      <p className="sr-only">{wallSummary(rows, view, day, by === 'country' ? 'countries' : 'theatres')}</p>
    </>,
  )
})

const rcOf = (el: EventTarget | null): RC | null => {
  const s = (el as HTMLElement | null)?.closest?.('[data-rc]')?.getAttribute('data-rc')
  return s ? (s.split('-').map(Number) as RC) : null
}

const WallGrid = memo(function WallGrid({
  gridRef,
  rows,
  dates,
  view,
  setHover,
  setFocus,
  touched,
  open,
  by,
  own,
}: {
  gridRef: RefObject<HTMLDivElement | null>
  rows: Row[]
  dates: string[]
  view: WallView
  setHover: (x: RC | null) => void
  setFocus: (x: RC | null) => void
  touched: RefObject<boolean>
  open: (id: string) => void
  by: 'theatre' | 'country'
  own?: string
}) {
  const n = dates.length
  /* a country's name can be long: its column is wider, and what still does not fit is cut, whole in its title */
  const cols = by === 'country' ? 'grid-cols-[148px_minmax(0,1fr)_40px]' : 'grid-cols-[118px_minmax(0,1fr)_40px]'
  const cellAt = (r: number, c: number) => gridRef.current?.querySelector<HTMLElement>(`[data-rc="${r}-${c}"]`)
  /* one tab stop: the cell that last had focus keeps tabindex 0 */
  const rove = (el: HTMLElement) => {
    gridRef.current?.querySelectorAll<HTMLElement>('[data-rc][tabindex="0"]').forEach(x => {
      if (x !== el) x.tabIndex = -1
    })
    el.tabIndex = 0
  }
  const key = (e: KeyboardEvent) => {
    const at = rcOf(e.target)
    if (!at) return
    const [r, c] = at
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      open(rows[r].id)
      return
    }
    const to: RC | null =
      e.key === 'ArrowRight'
        ? [r, Math.min(n - 1, c + 1)]
        : e.key === 'ArrowLeft'
          ? [r, Math.max(0, c - 1)]
          : e.key === 'ArrowDown'
            ? [Math.min(rows.length - 1, r + 1), c]
            : e.key === 'ArrowUp'
              ? [Math.max(0, r - 1), c]
              : e.key === 'Home'
                ? [r, 0]
                : e.key === 'End'
                  ? [r, n - 1]
                  : null
    if (!to) return
    e.preventDefault()
    cellAt(to[0], to[1])?.focus()
  }
  const point = (e: SyntheticEvent) => setHover(rcOf(e.target))
  return (
    <div
      ref={gridRef}
      role="grid"
      aria-label={`Build-up wall, ${view === 'Breadth' ? 'how many groups of signals read high' : `how unusual ${view} reads`}, each ${by} over ${n} days from ${longDate(dates[0])} to ${longDate(dates[n - 1])}. Enter opens a ${by}.`}
      aria-rowcount={rows.length}
      className="min-w-[620px] max-[899px]:min-w-0"
      onPointerOver={e => {
        if (e.pointerType === 'mouse') point(e)
      }}
      onPointerDown={e => {
        if (e.pointerType !== 'mouse') {
          e.preventDefault()
          touched.current = true
          point(e)
        }
      }} // a tap shows the day without taking focus, so the tip clears with the tap
      onPointerCancel={() => {
        touched.current = false
        setHover(null)
      }}
      onPointerLeave={e => {
        if (e.pointerType === 'mouse') setHover(null)
      }}
      onFocus={e => {
        const at = rcOf(e.target)
        if (at) {
          rove(e.target as HTMLElement)
          setFocus(at)
        }
      }}
      onBlur={() => setFocus(null)}
      onKeyDown={key}
    >
      {rows.map((row, r) => (
        <div key={row.id} role="row" className={`grid h-[var(--wr)] items-center gap-3 ${cols}`}>
          <span role="rowheader" title={row.name} className="min-w-0 truncate text-2xs leading-tight">
            <a
              href={routeHref(
                by === 'country' || row.id === own ? { v: 'country', id: row.id } : { v: 'theatre', id: row.id },
              )}
              tabIndex={-1}
              onClick={e => {
                if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
                e.preventDefault()
                open(row.id)
              }}
              className="tap text-fg2 hover:text-fg hover:underline hover:decoration-line2 hover:underline-offset-[3px]"
            >
              {row.name}
            </a>
          </span>
          <span
            role="none"
            className="grid h-[calc(var(--wr)-4px)] gap-px"
            style={{ gridTemplateColumns: `repeat(${n}, minmax(0,1fr))` }}
          >
            {row.cells.map((c, i) => (
              <span
                key={i}
                role="gridcell"
                data-rc={`${r}-${i}`}
                tabIndex={r === 0 && i === n - 1 ? 0 : -1}
                aria-label={`${row.name}, ${longDate(dates[i])}: ${c.text}`}
                className="rounded-r1 focus-visible:outline-offset-1"
                style={{
                  background:
                    c.v == null ? 'transparent' : view === 'Breadth' ? BREADTH_TONE[Math.min(3, c.v)] : groupTone(c.v),
                  boxShadow: c.v == null ? 'inset 0 0 0 1px var(--line)' : undefined,
                }}
              />
            ))}
          </span>
          <span role="gridcell" className="num text-right text-2xs font-medium text-fg">
            {row.last == null ? '–' : view === 'Breadth' ? row.last : stepFixed(row.last)}
          </span>
        </div>
      ))}
      <div className={`mt-1 grid gap-3 font-mono text-2xs leading-none text-fg3 ${cols}`} aria-hidden>
        <span />
        <span className="flex justify-between">
          <span>{longDate(dates[0])}</span>
          <span>{longDate(dates[Math.floor((n - 1) / 2)])}</span>
          <span />
        </span>
        <span className="whitespace-nowrap text-right">{longDate(dates[n - 1])}</span>
      </div>
    </div>
  )
})

/* the day under the pointer or the focus: a ring on its cell and a line of text above it (below, near the top) */
function WallTip({
  at,
  rows,
  dates,
  gridRef,
  tipBox,
}: {
  at: RC | null
  rows: Row[]
  dates: string[]
  gridRef: RefObject<HTMLDivElement | null>
  tipBox: RefObject<HTMLDivElement | null>
}) {
  if (!at || !gridRef.current || !tipBox.current || !rows[at[0]]) return null
  const el = gridRef.current.querySelector(`[data-rc="${at[0]}-${at[1]}"]`) as HTMLElement | null
  if (!el) return null
  const o = tipBox.current.getBoundingClientRect(),
    r = el.getBoundingClientRect(),
    row = rows[at[0]]
  const x = Math.max(4, Math.min(o.width - 224, r.left - o.left + r.width / 2 - 110))
  return (
    <>
      <i
        aria-hidden
        className="pointer-events-none absolute z-raised rounded-r1 shadow-[0_0_0_1.5px_var(--fg)]"
        style={{ left: r.left - o.left, top: r.top - o.top, width: r.width, height: r.height }}
      />
      <div
        role="presentation"
        className="pointer-events-none absolute z-raised w-[220px] rounded-r1 border border-line2 bg-s2 px-2 py-1 text-2xs leading-snug text-fg2 shadow-[var(--shadow)]"
        style={
          r.top - o.top < 48
            ? { left: x, top: r.bottom - o.top + 8 }
            : { left: x, top: r.top - o.top - 8, transform: 'translateY(-100%)' }
        }
      >
        <b className="font-medium text-fg">{row.name}</b> · {longDate(dates[at[1]])}
        <br />
        {row.cells[at[1]].text}
      </div>
    </>
  )
}

/* ---------------------------------------------------------------- where it is unusual */
/* a square's colour is its most unusual signal on the page's one amber scale, or the key's grey where only the calm side is far from
   usual; how many of its signals are strong is a figure in it */
type MCell = { n: number; unusual: number; strong: number; top: number }
const calmOnly = (c: MCell) => c.top < 1 && c.unusual + c.strong > 0
const mTone = (c?: MCell) =>
  !c || !c.n ? 'var(--z0)' : calmOnly(c) ? 'color-mix(in oklab, var(--fg3) 55%, transparent)' : groupTone(c.top)
const Matrix = memo(function Matrix({
  all,
  rows: named,
  groups,
  hold,
  pending,
  t,
  g,
  pick,
  note = '',
}: {
  all: LRow[]
  /* a row for each place: its id, which the signals carry as their theatre, and its name */
  rows: [string, string][]
  groups: readonly Group[]
  /* the rows to hold the room for while the places load */
  hold: number
  pending: boolean
  t: string | null
  g: Group | null
  pick: (t: string, g: Group) => void
  note?: string
}) {
  const m = useMemo(() => {
    const out: Record<string, MCell> = {}
    for (const s of all) {
      if (!scoring(s)) continue
      const c = (out[s.theatre + '|' + s.group] ||= { n: 0, unusual: 0, strong: 0, top: 0 })
      c.n++
      c.top = Math.max(c.top, s.z!)
      if (Math.abs(s.z!) >= 3) c.strong++
      else if (Math.abs(s.z!) >= 2) c.unusual++
    }
    return out
  }, [all])
  const rows = named.length || !pending ? named.map(r => r[0]) : Array.from({ length: hold }, (_, i) => `hold${i}`)
  /* one tab stop: the picked square, else the first; arrow keys, Home and End move between squares */
  const [cur, setCur] = useState<RC | null>(null)
  const ref = useRef<HTMLDivElement>(null)
  /* while the signals load, the grid draws its rows empty at their final size, so nothing below it moves when they arrive (audit P3) */
  if (!all.length && !pending)
    return (
      <section aria-labelledby="mx-h" className="rounded-r3 border border-line bg-s1 px-4 py-3">
        <h2 id="mx-h" className="eyebrow mb-2">
          Where it is unusual
        </h2>
        <p className="text-xs text-fg3">No signal is in this data run.</p>
      </section>
    )
  const picked = t && g ? ([rows.indexOf(t), groups.indexOf(g)] as RC) : null
  const [cr, cc] = cur && cur[0] < rows.length ? cur : picked && picked[0] >= 0 ? picked : [0, 0]
  const key = (e: KeyboardEvent, r: number, c: number) => {
    const to: RC | null =
      e.key === 'ArrowRight'
        ? [r, Math.min(groups.length - 1, c + 1)]
        : e.key === 'ArrowLeft'
          ? [r, Math.max(0, c - 1)]
          : e.key === 'ArrowDown'
            ? [Math.min(rows.length - 1, r + 1), c]
            : e.key === 'ArrowUp'
              ? [Math.max(0, r - 1), c]
              : e.key === 'Home'
                ? [e.ctrlKey ? 0 : r, 0]
                : e.key === 'End'
                  ? [e.ctrlKey ? rows.length - 1 : r, groups.length - 1]
                  : null
    if (!to) return
    e.preventDefault()
    setCur(to)
    ref.current?.querySelector<HTMLElement>(`[data-mc="${to[0]}-${to[1]}"]`)?.focus()
  }
  return (
    <section
      aria-labelledby="mx-h"
      aria-busy={pending || undefined}
      className="flex h-full flex-col rounded-r3 border border-line bg-s1 px-4 pb-3 pt-3"
    >
      <h2 id="mx-h" className="eyebrow mb-2">
        Where it is unusual
      </h2>
      <div className="scroll-thin overflow-x-auto">
        {/* the names take the room the squares leave, and a long one wraps, so no square is ever cut */}
        <div
          ref={ref}
          role="grid"
          aria-labelledby="mx-h"
          className="grid gap-x-1 [--sq:28px] max-[899px]:[--sq:44px]"
          style={{ gridTemplateColumns: `minmax(0,1fr) repeat(${groups.length}, var(--sq))` }}
        >
          <div
            className="col-span-full grid h-[18px] grid-cols-subgrid items-center text-center font-mono text-2xs text-fg3"
            aria-hidden
          >
            <span />
            {groups.map(x => (
              <span key={x} title={x}>
                {x.slice(0, 3)}
              </span>
            ))}
          </div>
          {rows.map((id, r) => {
            const name = named[r]?.[1] ?? ''
            return (
              <div
                key={id}
                role="row"
                className="col-span-full grid h-[27px] grid-cols-subgrid items-center mid:h-[24px] max-[899px]:h-[47px]"
              >
                <span role="rowheader" className="min-w-0 pr-1 text-2xs leading-none text-fg2">
                  {name}
                </span>
                {groups.map((gr, c) => {
                  const x = m[id + '|' + gr],
                    on = t === id && g === gr
                  const label = `${name}, ${gr}: ${x?.n ? `${plural(x.n, 'signal', 'signals')} scoring, ${x.strong} strong, ${x.unusual} more unusual${calmOnly(x) ? ', on the calm side' : ''}` : 'no signal scoring'}`
                  return (
                    <span key={gr} role="gridcell" className="contents">
                      <button
                        data-mc={`${r}-${c}`}
                        disabled={pending}
                        tabIndex={r === cr && c === cc ? 0 : -1}
                        aria-pressed={on}
                        aria-label={label}
                        title={label}
                        onClick={() => {
                          setCur([r, c])
                          pick(id, gr)
                        }}
                        onFocus={() => setCur([r, c])}
                        onKeyDown={e => key(e, r, c)}
                        className="num grid h-6 place-items-center rounded-r1 text-2xs font-medium leading-none text-[var(--on-z3)] transition-transform duration-hover hover:scale-110 max-[899px]:h-11"
                      >
                        {/* under 960 px tall the square is drawn 20 px high, while the button keeps its 24 px to hit */}
                        <span
                          aria-hidden
                          className={`grid h-full w-full place-items-center rounded-r1 mid:h-5 ${on ? 'outline outline-[1.5px] outline-offset-1 outline-sel' : ''}`}
                          style={{ background: mTone(x), color: (x?.top ?? 0) < 1 ? 'var(--fg)' : undefined }}
                        >
                          {x?.strong || null}
                        </span>
                      </button>
                    </span>
                  )
                })}
              </div>
            )
          })}
        </div>
      </div>
      <p className="mt-2 text-2xs leading-normal text-fg3">
        {note}A square's colour is its most unusual signal, on the key at the top of the page; the figure is how many of
        its signals are strong, on either side. <Explain k="unusual">Unusual</Explain> is 2 or more from usual,{' '}
        <Explain k="strong">strong</Explain> 3 (<Explain k="sd">SD</Explain> for most series). Pick a square to list its
        signals; pick it again to clear. Arrow keys move between squares.
      </p>
    </section>
  )
})

/* ---------------------------------------------------------------- the list */
/* Every signal in one scrolling list, most unusual first (audit U1: it was a pager, four rows a page). Only the rows in view are
   drawn. The count is said once, at the top of the page (the title says how many a filter leaves); the group chips and the theatre filter sit beside it, and the column names stick
   at the top as the list scrolls. A label wraps and is never cut; each row is measured once drawn. */
function SignalList({
  list,
  total,
  pending,
  brief,
  g,
  setG,
  scope,
  clearT,
  sel,
  select,
  phone,
  bare = false,
  groups,
}: {
  list: LRow[]
  total: number
  pending: boolean
  brief: Brief
  g: Group | null
  setG: (g: Group | null) => void
  scope: string | null
  clearT: () => void
  sel?: string
  select: (id: string) => void
  phone: boolean
  /* by country: no line of the last 60 days, which only the country's own file has */
  bare?: boolean
  groups: readonly Group[]
}) {
  const at = sel ? list.findIndex(s => s.id === sel) : -1
  /* the 50 most unusual, then 50 more at a time; the arrow keys in the drawer can step past them, and the list follows */
  const gr = useGrow(list, PAGE, PAGE, list)
  const shown = at < gr.shown.length ? gr.shown : list.slice(0, Math.ceil((at + 1) / PAGE) * PAGE)
  const chip = (on: boolean) =>
    `tap h-7 shrink-0 rounded-full border px-3 text-2xs transition-colors duration-hover ${on ? 'border-sel bg-sel font-medium text-selink' : 'border-line text-fg2 hover:text-fg'}`
  const line = !phone && !bare
  const cols = phone
    ? 'grid-cols-[minmax(0,1fr)_96px]'
    : bare
      ? 'grid-cols-[minmax(0,1fr)_150px]'
      : 'grid-cols-[minmax(0,1fr)_84px_150px]'
  const rowH = phone ? 60 : 48
  const head = (
    <div
      aria-hidden
      className={`grid ${cols} gap-3 border-b border-line px-4 py-1 font-mono text-2xs uppercase tracking-wide text-fg3`}
    >
      <span>Signal</span>
      {line && <span>60 days</span>}
      <span className="text-right">From usual</span>
    </div>
  )
  return (
    <section
      aria-label="All signals"
      className={`flex min-w-0 flex-col rounded-r3 border border-line bg-s1 ${phone ? '' : 'min-h-0 flex-1'}`}
    >
      <div className="flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 px-4 pb-1 pt-2">
        <h2 className="text-sm font-semibold">
          {list.length === total
            ? 'All signals'
            : `${list.length.toLocaleString('en-GB')} of ${total.toLocaleString('en-GB')}`}{' '}
          <span className="font-normal text-fg3">
            {shown.length < list.length ? `· the ${shown.length} most unusual first` : '· most unusual first'}
          </span>
        </h2>
        <span
          role="group"
          aria-label="Signal group"
          className={`flex gap-1 ${phone ? 'flex-wrap gap-2 [&>button]:h-9 [&>button]:px-3' : 'flex-wrap'}`}
        >
          {groups.map(x => (
            <button key={x} aria-pressed={g === x} onClick={() => setG(g === x ? null : x)} className={chip(g === x)}>
              {x}
            </button>
          ))}
          {scope && (
            <button
              onClick={clearT}
              className={`${chip(true)} inline-flex items-center gap-1`}
              aria-label={`Showing ${scope} only. Show every place`}
            >
              {scope}
              <X size={12} aria-hidden />
            </button>
          )}
        </span>
      </div>
      {pending ? (
        <Shape kind="rows" n={6} />
      ) : total === 0 ? (
        <p className="px-4 py-6 text-xs text-fg3">No signal is in this data run.</p>
      ) : list.length === 0 ? (
        <p className="px-4 py-6 text-xs text-fg3">No signal matches. Clear a filter to see more.</p>
      ) : (
        <VList
          items={shown}
          foot={<More more={list.length - shown.length} step={PAGE} onClick={gr.grow} />}
          rowH={rowH}
          phone={phone}
          label="Signals"
          head={head}
          at={at}
          keyOf={s => s.id}
          measure
          className="px-2 pb-2"
          row={s => {
            const z = s.z,
              on = sel === s.id
            return (
              <div data-sid={s.id} className="border-t border-line">
                <button
                  type="button"
                  onClick={() => select(s.id)}
                  aria-current={on ? 'true' : undefined}
                  className={`grid w-full ${cols} items-center gap-3 rounded-r1 px-2 py-1 text-left ${phone ? 'min-h-[60px]' : 'min-h-12'} transition-colors duration-hover ${on ? 'bg-s3 shadow-[inset_2px_0_0_var(--sel)]' : 'hover:bg-s2'}`}
                >
                  <span className="min-w-0">
                    <span className="block text-xs leading-tight text-fg [overflow-wrap:anywhere]">{s.label}</span>
                    <span className="mt-0.5 block truncate text-2xs leading-tight text-fg3">
                      {s.place ?? where(brief, s.theatre)} · {kindOf({ group: s.group ?? 'Sight only', sub: s.sub })}
                      {s.untested ? ' · not tested' : ''}
                      {s.basis === 'summed'
                        ? s.context
                          ? ' · its countries added up, shown for comparison'
                          : ' · its countries added up'
                        : s.replacedBy
                          ? ' · not scored: its countries added up are used instead'
                          : ''}
                      {!scoring(s) ? ` · ${STATUS[s.status] || s.status}` : s.stale ? ' · last good copy' : ''}
                    </span>
                  </span>
                  {line && <Spark v={s.spark} w={80} h={20} stroke="var(--fg3)" dot={zMark(z)} variant="line" />}
                  <ZBar z={z} />
                </button>
              </div>
            )
          }}
        />
      )}
    </section>
  )
}

/* how far from usual, as a bar from the centre (left below usual, right above, full at 5 SD); the bar is the mark, the number ink */
function ZBar({ z }: { z: number | null }) {
  const w = z == null ? 0 : (Math.min(Math.abs(z), 5) / 5) * 50
  return (
    <span className="grid grid-cols-[minmax(0,1fr)_38px] items-center gap-2">
      <span className="relative h-1.5 rounded-r1 bg-z0" aria-hidden>
        <i className="absolute -bottom-[3px] -top-[3px] left-1/2 w-px bg-fg3" />
        {z != null && w > 0 && (
          <i
            className="absolute inset-y-0 rounded-r1"
            style={{
              [z >= 0 ? 'left' : 'right']: '50%',
              width: `${w}%`,
              background: zMark(z) === 'var(--fg2)' ? 'var(--fg3)' : zMark(z),
            }}
          />
        )}
      </span>
      <span className="num text-right text-xs font-medium text-fg">{fmtZ(z)}</span>
    </span>
  )
}

/* the place filter's field (section 8.8): any place in places.json, by name or alias, accents ignored; up to 8 matches, the arrow
   keys move through them, Enter picks, Escape empties the field */
const KIND_WORD: Record<PlaceRow['k'], string> = { c: 'Country', t: 'Theatre', l: 'Sea lane', s: 'Site' }
function PlacePick({ places, pick }: { places?: PlaceRow[]; pick: (r: PlaceRow) => void }) {
  const [v, setV] = useState(''),
    [at, setAt] = useState(0)
  const hits = useMemo(() => {
    const n = fold(v.trim())
    if (!n || !places) return []
    const score = (r: PlaceRow) => {
      const names = [r.n, ...(r.a || [])].map(fold)
      return names.some(x => x.startsWith(n)) ? 0 : names.some(x => x.includes(n)) || r.id === n ? 1 : 2
    }
    return places
      .map(r => [r, score(r)] as const)
      .filter(([, k]) => k < 2)
      .sort((a, b) => a[1] - b[1] || a[0].n.localeCompare(b[0].n))
      .slice(0, 8)
      .map(([r]) => r)
  }, [v, places])
  const take = (r: PlaceRow) => {
    setV('')
    pick(r)
  }
  return (
    <div className="relative min-w-0 flex-1" data-place-pick>
      <label
        data-filter
        className="flex h-9 min-w-0 items-center gap-2 rounded-r2 border border-line bg-s1 px-3 focus-within:border-line2"
      >
        <MapPin size={14} className="shrink-0 text-fg3" aria-hidden />
        <input
          value={v}
          role="combobox"
          aria-expanded={hits.length > 0}
          aria-controls="sg-place-list"
          aria-autocomplete="list"
          aria-activedescendant={hits.length ? `sg-place-${hits[Math.min(at, hits.length - 1)].id}` : undefined}
          onChange={e => {
            setV(e.target.value)
            setAt(0)
          }}
          onKeyDown={e => {
            if (e.key === 'ArrowDown' && hits.length) {
              e.preventDefault()
              setAt(i => Math.min(hits.length - 1, i + 1))
            } else if (e.key === 'ArrowUp' && hits.length) {
              e.preventDefault()
              setAt(i => Math.max(0, i - 1))
            } else if (e.key === 'Enter' && hits.length) {
              e.preventDefault()
              take(hits[Math.min(at, hits.length - 1)])
            } else if (e.key === 'Escape' && v) {
              e.preventDefault()
              e.stopPropagation()
              setV('')
            }
          }}
          placeholder="Filter by place"
          aria-label="Filter signals by place: a country, theatre, sea lane or site"
          className="w-full bg-transparent text-sm outline-none placeholder:text-fg3"
        />
      </label>
      {hits.length > 0 && (
        <ul
          id="sg-place-list"
          role="listbox"
          aria-label="Places"
          className="absolute inset-x-0 top-full z-overlay mt-1 rounded-r2 border border-line bg-s1 py-1 shadow-lg"
        >
          {hits.map((r, i) => (
            <li
              key={`${r.k}:${r.id}`}
              id={`sg-place-${r.id}`}
              role="option"
              aria-selected={i === at}
              onMouseDown={e => e.preventDefault()}
              onClick={() => take(r)}
              className={`flex min-h-8 cursor-pointer items-center justify-between gap-3 px-3 text-xs max-[899px]:min-h-11 ${i === at ? 'bg-s3 text-fg' : 'text-fg2'}`}
            >
              <span className="truncate">{r.n}</span>
              <span className="shrink-0 text-2xs text-fg3">{KIND_WORD[r.k]}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------- one signal, in the drawer */
export function SignalDetail({ s, brief, go, close }: { s: Signal; brief: Brief; go: Go; close: ReactNode }) {
  const hq = useSeries(s.id)
  const theatre = brief.theatres.find(t => t.id === s.theatre)
  const z = s.z
  const word = !scoring(s) ? STATUS[s.status] || s.status : zWord(z!)
  const host = (() => {
    try {
      return new URL(s.url).hostname.replace(/^www\./, '')
    } catch {
      return ''
    }
  })()
  return (
    <div className="pb-4">
      <div className="px-5 pt-4">
        <div className="flex items-start justify-between gap-3">
          <p className="eyebrow pt-1">
            {s.group}
            {s.sub ? ` · ${s.sub}` : ''}
          </p>
          {close}
        </div>
        <h2 className="mt-1 text-md font-semibold leading-tight tracking-tighter text-fg">{s.label}</h2>
        {s.why && <p className="mt-2 font-serif text-md leading-normal text-fg [text-wrap:pretty]">{s.why}</p>}
        {s.untested && (
          <p className="mt-2 text-2xs text-fg3">New, not yet tested on past events, so it is kept out of the score.</p>
        )}
        {s.basis && (
          <p className="mt-2 text-2xs text-fg3" data-basis={s.basis}>
            {s.basis === 'summed'
              ? s.context
                ? "The theatre's core countries added up. It does not yet move closely enough with the count over the theatre's whole area, so that count stays in the score and this one is shown for comparison."
                : "The theatre's core countries added up, from each country's own record."
              : s.replacedBy
                ? "Counted over the theatre's area. The theatre is now scored on its countries added up, so this one is kept out of the score."
                : "Counted over the theatre's area: none of its countries has this signal on its own yet."}
          </p>
        )}
        <Facts
          className="mt-3"
          items={[
            [fmtZ(z), word],
            [
              s.last ? longDate(s.last, s.kind === 'monthly') : '–',
              `latest reading, ${s.kind === 'monthly' ? 'monthly' : 'daily'}${s.stale ? `; a copy kept from ${longDate(s.stale)}` : ''}`,
            ],
            [
              s.lagging ? 'Confirms' : 'Leads',
              s.lagging ? 'published late, so it confirms' : 'published in time to warn',
            ],
          ]}
        />
      </div>
      <div className="px-5 pt-4">
        {hq.isPending ? (
          <Skeleton lines={3} />
        ) : hq.data && hq.data.points.length > 1 ? (
          <SeriesChart s={s} f={hq.data} />
        ) : s.spark.filter(x => x != null).length > 1 ? (
          <RecentOnly s={s} />
        ) : (
          <p className="text-xs text-fg3">No stored history for this signal yet.</p>
        )}
      </div>
      <dl className="mx-5 mt-3 border-t border-line text-xs">
        {(
          [
            [
              'Where',
              theatre ? (
                <Lnk to={{ v: 'theatre', id: s.theatre }} go={go} className="lnk tap inline-flex items-center">
                  {theatre.name}
                </Lnk>
              ) : (
                where(brief, s.theatre)
              ),
            ],
            ['Series id', <code className="font-mono text-2xs text-fg">{s.id}</code>],
            ...(s.url
              ? [
                  [
                    'Source',
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noreferrer"
                      className="tap inline-flex items-center gap-1 text-fg hover:underline hover:decoration-line2 hover:underline-offset-[3px]"
                    >
                      <span className="max-w-[220px] truncate font-mono text-2xs">{host || s.url}</span>
                      <ExternalLink size={11} aria-hidden />
                      <span className="sr-only"> (opens the source)</span>
                    </a>,
                  ],
                ]
              : []),
          ] as [string, ReactNode][]
        ).map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between gap-4 border-b border-line py-2">
            <dt className="text-fg3">{k}</dt>
            <dd className="min-w-0 text-right text-fg">{v}</dd>
          </div>
        ))}
      </dl>
      <div className="flex flex-wrap gap-2 px-5 pt-3">
        {theatre && (
          <Lnk
            to={{ v: 'theatre', id: s.theatre }}
            go={go}
            className="inline-flex min-h-6 items-center rounded-r2 bg-sel px-3 py-1 text-xs font-medium text-selink max-[899px]:min-h-11"
          >
            Open {short(theatre.name)}
          </Lnk>
        )}
      </div>
    </div>
  )
}

/* Past events a series carries in its own points: an action series ("step", travel-advisory level sums) changes on the day of each
   step; a rating series ("event", CrisisWatch) reads above zero in each month it rated (dashboard.CW_WORDS) */
const CW = ['no alert', 'deteriorated', 'conflict-risk alert', 'conflict-risk alert, deteriorated']
const num = (n: number) => String(Math.round(n * 100) / 100)
function pastEvents(s: Signal, pts: [string, number | null][]): { date: string; text: string }[] {
  if (s.event !== 'step' && s.event !== 'event') return []
  const out: { date: string; text: string }[] = []
  let prev: number | null = null
  for (const [d, v] of pts) {
    if (v == null) continue
    if (s.event === 'step' ? prev != null && v !== prev : v > 0)
      out.push({
        date: d,
        text:
          s.event === 'step'
            ? `${num(prev!)} to ${num(v)}`
            : s.id.startsWith('crisiswatch_')
              ? CW[Math.max(0, Math.min(3, Math.round(v)))]
              : `reads ${num(v)}`,
      })
    prev = v
  }
  return out
}
/* what the ticks are, in the series' own terms: steps of an action series, or the months (days) a rating series read above zero */
const evWords = (s: Signal, n: number) =>
  s.event === 'step'
    ? plural(n, 'step', 'steps')
    : `${plural(n, s.kind === 'monthly' ? 'month' : 'day', s.kind === 'monthly' ? 'months' : 'days')} ${s.id.startsWith('crisiswatch') ? 'rated' : 'reading'} above zero`
const tms = (d: string) => Date.parse((d.length === 7 ? d + '-01' : d.slice(0, 10)) + 'T00:00Z')

/* "from 1 to 30 September 2026", for each stretch without readings; past two, how many there are */
const gapWords = (gaps: Gap[], p: [string, number][], ld: (d: string) => string) =>
  gaps.length > 2
    ? `in ${gaps.length} stretches`
    : gaps.map(g => `between ${ld(p[g.from][0])} and ${ld(p[g.to][0])}`).join(', and ')

/* the series' values on a time axis (at most 500 points drawn), past events as quiet ivory ticks, and under it the distance from
   usual over time as a strip of the same width */
function SeriesChart({ s, f }: { s: Signal; f: SeriesFile }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  /* B: the date labels' band under the plot, deep enough that the lowest value's label at the plot's foot never meets
     them (audit G: "425.4k" sat on "Sep 2021") */
  const H = 116,
    B = 22
  const all = f.points.filter((p): p is [string, number] => p[1] != null && Number.isFinite(tms(p[0])))
  const ev = useMemo(() => pastEvents(s, f.points), [s, f])
  if (all.length < 2) return <p className="text-xs text-fg3">Not enough history to draw yet.</p>
  const step = Math.max(1, Math.ceil(all.length / 500))
  const p = all.filter((_, i) => i % step === 0 || i === all.length - 1)
  const t0 = tms(p[0][0]),
    t1 = tms(p[p.length - 1][0]),
    lo = Math.min(...p.map(x => x[1])),
    hi = Math.max(...p.map(x => x[1])),
    r = hi - lo || 1
  const X = (d: string) => 2 + ((tms(d) - t0) / (t1 - t0 || 1)) * (w - 4),
    Y = (y: number) => 6 + (1 - (y - lo) / r) * (H - B - 12)
  const gaps = gapsIn(p.map(x => tms(x[0])))
  const { d, area } = linePath(
    p.map(x => [X(x[0]), Y(x[1])]),
    gaps,
    H - B,
  )
  const fmt = (n: number) =>
    Math.abs(n) >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : Math.abs(n) >= 1e3 ? `${(n / 1e3).toFixed(1)}k` : num(n)
  const last = p[p.length - 1]
  const zz = f.zHistory.filter((x): x is [string, number] => x[1] != null)
  const shownEv = ev.filter(e => tms(e.date) >= t0),
    m = s.kind === 'monthly',
    ld = (d: string) => longDate(d, m)
  return (
    <div ref={ref}>
      {w > 0 && (
        <svg
          width={w}
          height={H}
          className="block"
          role="img"
          aria-label={`${s.label}: values from ${ld(p[0][0])} to ${ld(last[0])}, between ${fmt(lo)} and ${fmt(hi)}; latest ${fmt(last[1])}.${gaps.length ? ` No readings ${gapWords(gaps, p, ld)}.` : ''}${shownEv.length ? ` ${evWords(s, shownEv.length)} marked.` : ''}`}
        >
          {shownEv.map((e, i) => (
            <line
              key={i}
              x1={X(e.date)}
              x2={X(e.date)}
              y1={2}
              y2={H - B}
              stroke="var(--happened)"
              strokeOpacity={0.5}
              strokeWidth={1}
            />
          ))}
          <path d={area} fill="var(--fg2)" opacity={0.07} />
          <path d={d} fill="none" stroke="var(--fg)" strokeWidth={1.3} strokeLinejoin="round" />
          <circle cx={X(last[0])} cy={Y(last[1])} r={3} fill={zMark(s.z) === 'var(--fg2)' ? 'var(--fg)' : zMark(s.z)} />
          {/* the value labels sit on the plot with a halo of the drawer's surface, so the line never runs through them */}
          <text
            x={2}
            y={11}
            style={{ fontSize: 'var(--text-2xs)' }}
            fill="var(--fg3)"
            fontFamily="var(--font-mono)"
            stroke="var(--s1)"
            strokeWidth={3}
            paintOrder="stroke"
          >
            {fmt(hi)}
          </text>
          <text
            x={2}
            y={H - B - 3}
            style={{ fontSize: 'var(--text-2xs)' }}
            fill="var(--fg3)"
            fontFamily="var(--font-mono)"
            stroke="var(--s1)"
            strokeWidth={3}
            paintOrder="stroke"
          >
            {fmt(lo)}
          </text>
          <text x={2} y={H - 3} style={{ fontSize: 'var(--text-2xs)' }} fill="var(--fg3)" fontFamily="var(--font-mono)">
            {ld(p[0][0])}
          </text>
          <text
            x={w - 2}
            y={H - 3}
            style={{ fontSize: 'var(--text-2xs)' }}
            fill="var(--fg3)"
            fontFamily="var(--font-mono)"
            textAnchor="end"
          >
            {ld(last[0])}
          </text>
        </svg>
      )}
      {gaps.length > 0 && (
        <p className="mt-1 text-2xs leading-normal text-fg3">
          The line stops where there are no readings: {gapWords(gaps, p, ld)}.
        </p>
      )}
      {shownEv.length > 0 && (
        <p className="mt-1 text-2xs leading-normal text-fg3">
          <span className="mr-1 inline-block h-2.5 w-px translate-y-[1px] bg-happened opacity-70" aria-hidden />
          {s.event === 'step' ? 'Steps' : 'Ratings above zero'}:{' '}
          {shownEv
            .slice(-6)
            .reverse()
            .map(e => `${ld(e.date)}, ${e.text}`)
            .join('; ')}
          {shownEv.length > 6 ? `; and ${shownEv.length - 6} earlier` : ''}.
        </p>
      )}
      {zz.length > 1 && (
        <>
          <div
            className="mt-2 grid h-2.5 gap-px"
            style={{ gridTemplateColumns: `repeat(${zz.length}, minmax(0,1fr))` }}
            role="img"
            aria-label={`Distance from its own usual, ${ld(zz[0][0])} to ${ld(zz[zz.length - 1][0])}: highest ${fmtZ(Math.max(...zz.map(x => x[1])))}, lowest ${fmtZ(Math.min(...zz.map(x => x[1])))}`}
          >
            {zz.map(([dt, v], i) => (
              <i
                key={i}
                title={`${ld(dt)}: ${fmtZ(v)} SD`}
                className="rounded-r1"
                style={{
                  background:
                    v <= -2
                      ? 'color-mix(in oklab, var(--fg3) 55%, transparent)'
                      : v >= 3
                        ? 'var(--z3)'
                        : v >= 2
                          ? 'var(--z2)'
                          : v >= 1
                            ? 'var(--z1)'
                            : 'var(--z0)',
                }}
              />
            ))}
          </div>
          <div className="mt-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-2xs text-fg3">
            <span>
              Distance from its own usual, {ld(zz[0][0])} to {ld(zz[zz.length - 1][0])}
            </span>
            <AmberKey brief />
          </div>
        </>
      )}
    </div>
  )
}

/* when the series file is missing: the recent readings the list carries */
function RecentOnly({ s }: { s: Signal }) {
  const k = s.spark.length
  return (
    <div>
      <Spark
        v={s.spark}
        w="fill"
        h={60}
        stroke="var(--fg)"
        dot={zMark(s.z) === 'var(--fg2)' ? 'var(--fg)' : zMark(s.z)}
        variant="line"
        label={`The last ${k} readings of ${s.label}`}
      />
      <p className="mt-1 text-2xs text-fg3">The last {k} readings. The full history is not in this data run.</p>
    </div>
  )
}
