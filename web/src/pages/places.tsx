/* Places (KESTREL_SPEC.md 8.2, K7): every place on one list, from places.json. The header counts each kind; the filter bar picks a
   kind, a continent, a level, what is already happening (Now) and places seen poorly, and a search box filters by name and other
   names, accents and case aside. Every choice is in the address (address.ts, PlacesQuery), so a filtered list can be shared and
   survives a reload. On a laptop the list is a table in its own scrolling pane, sortable by any column; on a phone it is a card a
   place, with the kinds in view, the other filters behind one "Filters" button beside a menu that sorts, and buttons pinned above
   the list that jump to a letter, a level or whatever else the order makes (sectionsOf). A tablet held upright scrolls as a phone
   does and has the room for the laptop's table (TABLE). A row opens the place. The danger and Signals columns appear only once
   some place's score is shown. With no filter it opens on the countries, highest first (address.ts, placesKind); a search looks
   through every kind. Took over the country list from pages/countrypage.tsx. */
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronDown, SlidersHorizontal } from 'lucide-react'
import {
  PLACE_KIND,
  usePlaces,
  routeHref,
  type Level,
  type PlaceRow,
  type PlacesQuery,
  type Route,
  type Sees,
  fold,
  warnChance,
  membersSay,
  short,
  CONTINENT,
} from '../data/data'
import { placesKind, type PLACES_SORT } from '../app/address'
import { chip, Field, PAGE, PageTop, Select } from '../components/control'
import { Failed, LevelChip, NowMark, Opening, Shape, Tabs, useWidth } from '../components/ui'
import { VList } from '../components/vlist'
import { LEVEL_RANK, sectionsOf } from '../data/sections'
import { NAME } from '../data/brand'
import { Absent } from '../place/parts'

type Go = (r: Route, replace?: boolean) => void
const KIND_WORD: Record<PlaceRow['k'], [string, string]> = {
  c: ['Country', 'countries'],
  t: ['Theatre', 'theatres'],
  l: ['Sea lane', 'sea lanes'],
  s: ['Site', 'sites'],
}
const KINDS = [
  ['all', 'All'],
  ['country', 'Countries'],
  ['theatre', 'Theatres'],
  ['lane', 'Sea lanes'],
  ['site', 'Sites'],
] as const
const LEVELS: [NonNullable<PlacesQuery['level']>, Level[]][] = [
  ['watch', ['Watch', 'Elevated', 'Critical']],
  ['elevated', ['Elevated', 'Critical']],
  ['critical', ['Critical']],
]
/* a country's step is its standing danger and a theatre's its early warning, so the column and the menu are named for the kind on
   show, and for both when both are */
const STEP_WORDS: Record<'country' | 'theatre' | 'both', { name: string; steps: [string, string, string] }> = {
  country: { name: 'Standing danger', steps: ['Watch or above', 'Elevated or above', 'Critical'] },
  theatre: { name: 'Next four weeks', steps: ['Watch or above', 'Warning or above', 'Flaring up'] },
  both: {
    name: 'Warning or danger',
    steps: ['Watch or above', 'Warning, Elevated or above', 'Flaring up or Critical'],
  },
}
const NOWS: [NonNullable<PlacesQuery['now']>, string][] = [
  ['war', 'War'],
  ['strikes', 'Strikes'],
  ['tension', 'Tension'],
]
const SEES: Record<Sees, string> = { good: 'Sees well', fair: 'Sees fairly', poor: 'Sees little', unknown: 'Not known' }
/* a warning's chance, where the state carries one (a theatre at Watch or with a warning on) */
const warned = (p: PlaceRow) => warnChance(p.wn)
type Col = (typeof PLACES_SORT)[number]
/* the columns that hold a figure: set right, so ones stand under ones */
const FIGURE = new Set<Col>(['reading', 'tw'])
/* what the first press of a column puts on top, said on its button */
const FIRST: Record<Col, string> = {
  name: ', now A to Z',
  kind: ', now by kind',
  in: ', now A to Z',
  now: ', now war first',
  level: ', now highest first',
  reading: ', now highest first',
  tw: ', now most first',
  sees: ', now least seen first',
}
/* the same orders in the phone's Sort menu, which has no column to press */
const SORT_WORDS: Record<Col, string> = {
  level: 'Highest first',
  name: 'Name, A to Z',
  now: 'War first',
  reading: 'Most unusual signals first',
  tw: 'Most tripwires first',
  sees: 'Least seen first',
  in: 'By theatre',
  kind: 'By kind',
}
const NOW_RANK: Record<string, number> = { war: 0, strikes: 1, tension: 2 }
const SEES_RANK: Record<string, number> = { poor: 0, unknown: 1, fair: 2, good: 3 }

/* accent and case insensitive: "cote" finds Côte d'Ivoire */
export const placeMatches = (p: PlaceRow, q: string) => {
  const f = fold(q.trim())
  return !f || fold(p.n).includes(f) || (p.a || []).some(a => fold(a).includes(f)) || p.id === f
}
export function placeRoute(p: PlaceRow): Route | null {
  if (p.k === 'c') return { v: 'country', id: p.id }
  if (p.k === 't') return { v: 'theatre', id: p.id }
  if (p.k === 's') return { v: 'site', id: p.id }
  return { v: 'lane', id: p.id }
}
/* levels: whether any country's level is shown yet; until then a level in the address is not applied (its menu is hidden, and the
   page says the reading is switched off instead of answering "no place matches", which would read as calm) */
export function filterPlaces(rows: PlaceRow[], q: PlacesQuery = {}, levels = true) {
  const lv = levels ? LEVELS.find(l => l[0] === q.level)?.[1] : undefined
  const hits = rows.filter(
    p =>
      (!q.kind || q.kind === 'all' || PLACE_KIND[p.k] === q.kind) &&
      (!q.cont || p.c === q.cont) &&
      (!lv || (p.lv != null && lv.includes(p.lv))) &&
      (!q.now || p.now === q.now) &&
      (!q.sees || p.se === 'poor' || p.se === 'unknown') &&
      (!q.q || placeMatches(p, q.q)),
  )
  /* a theatre and its own country are one place with one page (app/pairs.ts), so a list of every kind gives them one row; a list of
     countries keeps the country's, with its danger */
  if (q.kind && q.kind !== 'all') return hits
  const shared = new Set(hits.filter(p => p.k === 't' && p.co).map(p => p.co))
  return shared.size ? hits.filter(p => p.k !== 'c' || !shared.has(p.id)) : hits
}
/* the width from which the list is a table */
const TABLE = 720
const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-GB')} ${n === 1 ? one : many}`

export function PlacesView({ q = {}, go, phone = false }: { q?: PlacesQuery; go: Go; phone?: boolean }) {
  const [box, w] = useWidth<HTMLDivElement>()
  const table = !phone || w >= TABLE
  const places = usePlaces()
  const rows = useMemo(() => places.data?.places || [], [places.data])
  /* highest first; another order is part of the address, a minus for the other way round */
  const sort: [Col, 1 | -1] = q.sort ? [q.sort.replace(/^-/, '') as Col, q.sort.startsWith('-') ? -1 : 1] : ['level', 1]
  const setSort = ([col, dir]: [Col, 1 | -1]) =>
    set({ sort: col === 'level' && dir === 1 ? undefined : `${dir === -1 ? '-' : ''}${col}` })
  /* the search box answers each key at once; the address follows it in place, never as a new step in history */
  const [find, setFind] = useState(q.q || '')
  useEffect(() => setFind(q.q || ''), [q.q])
  const set = (patch: Partial<PlacesQuery>) => {
    /* the kind on show stays when another filter is picked; a search with no kind picked looks through every kind */
    const next: PlacesQuery = { ...q, ...('q' in patch ? {} : { kind: placesKind(q) }), ...patch }
    for (const k of Object.keys(next) as (keyof PlacesQuery)[]) if (!next[k]) delete next[k]
    go(Object.keys(next).length ? { v: 'places', q: next } : { v: 'places' }, true)
  }
  const theatreName = useMemo(() => new Map(rows.filter(p => p.k === 't').map(p => [p.id, p.n])), [rows])
  /* the danger menu and the danger and Signals columns wait for the first country whose score is shown (K2b); theatres alone do
     not bring them */
  const anyLevel = rows.some(p => p.k === 'c' && p.lv != null)
  const kind = placesKind({ ...q, ...(find.trim() ? { q: find } : {}) })
  const shown = useMemo(() => filterPlaces(rows, { ...q, kind, q: find }, anyLevel), [rows, q, kind, find, anyLevel])
  const sorted = useMemo(() => {
    const [col, dir] = sort
    const key = (p: PlaceRow): number | string => {
      switch (col) {
        case 'kind':
          return 'tcls'.indexOf(p.k)
        case 'in':
          return (p.in || []).map(t => theatreName.get(t) || t).join(', ') || '~'
        case 'now':
          return p.now ? NOW_RANK[p.now] : 9
        case 'level':
          return p.lv ? LEVEL_RANK[p.lv] - (p.ch ?? p.wn?.p ?? 0) : 9
        case 'reading':
          return p.sc == null ? Infinity : -p.sc
        case 'tw':
          return -(p.tw || 0)
        case 'sees':
          return p.se ? SEES_RANK[p.se] : 9
        default:
          return fold(p.n)
      }
    }
    /* a place with nothing in the column (no Now, no level, no reading, not watched) sorts last whichever way the column runs */
    const blank = (p: PlaceRow) =>
      (col === 'now' && !p.now) ||
      (col === 'level' && !p.lv) ||
      (col === 'reading' && p.sc == null) ||
      (col === 'tw' && p.tw == null) ||
      (col === 'sees' && !p.se) ||
      (col === 'in' && !p.in?.length)
    return [...shown].sort((a, b) => {
      const ba = blank(a),
        bb = blank(b)
      if (ba !== bb) return ba ? 1 : -1
      const x = key(a),
        y = key(b)
      return (x < y ? -1 : x > y ? 1 : 0) * dir || fold(a.n).localeCompare(fold(b.n))
    })
  }, [shown, q.sort, theatreName])
  const counts = (['t', 'c', 'l', 's'] as const)
    .map(k => [k, rows.filter(p => p.k === k).length] as const)
    .filter(([, n]) => n)
  const filtered = !!(
    (q.kind && q.kind !== 'country') ||
    q.cont ||
    (anyLevel && q.level) ||
    q.now ||
    q.sees ||
    find.trim()
  )
  /* the filters behind the phone's button: it says how many are on, and starts open when the address brings one */
  const on = [q.cont, anyLevel && q.level, q.now, q.sees].filter(Boolean).length
  const [more, setMore] = useState(!!(q.cont || q.level || q.now || q.sees))
  const levelOff = !anyLevel && !!q.level && rows.length > 0
  const conts = Object.entries(CONTINENT).filter(([k]) => rows.some(p => p.c === k))
  const step = STEP_WORDS[kind === 'country' || kind === 'theatre' ? kind : 'both']
  const kinds = (
    <Tabs
      variant="seg"
      label="Kind of place"
      value={kind}
      onChange={k => set({ kind: k })}
      tabs={KINDS}
      className={table ? '' : 'w-full [&>button]:flex-auto'}
    />
  )
  const filters = (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filters">
      <Select label="Continent" value={q.cont || ''} on={!!q.cont} onChange={v => set({ cont: v || undefined })}>
        <option value="">Every continent</option>
        {conts.map(([k, w]) => (
          <option key={k} value={k}>
            {w}
          </option>
        ))}
      </Select>
      {anyLevel && (
        <Select
          label={step.name}
          value={q.level || ''}
          on={!!q.level}
          onChange={v => set({ level: (v || undefined) as PlacesQuery['level'] })}
        >
          <option value="">{step.name}: any</option>
          {LEVELS.map(([k], i) => (
            <option key={k} value={k}>
              {step.steps[i]}
            </option>
          ))}
        </Select>
      )}
      <Select
        label="Now"
        value={q.now || ''}
        on={!!q.now}
        onChange={v => set({ now: (v || undefined) as PlacesQuery['now'] })}
      >
        <option value="">Now: any</option>
        {NOWS.map(([k, w]) => (
          <option key={k} value={k}>
            {w}
          </option>
        ))}
      </Select>
      <button
        aria-pressed={!!q.sees}
        onClick={() => set({ sees: q.sees ? undefined : 'poor' })}
        className={chip(!!q.sees, 'tall')}
      >
        <i aria-hidden className="ww-hatch h-3 w-3 rounded-r1 border border-line2" />
        Sees little
      </button>
    </div>
  )
  const search = (
    <Field
      label="Find a place by name"
      placeholder="Find a place by name"
      value={find}
      onChange={e => {
        setFind(e.target.value)
        set({ q: e.target.value.trim() ? e.target.value.slice(0, 60) : undefined })
      }}
      className={table ? 'w-[260px]' : 'flex-1'}
    />
  )
  const clear = (
    <button
      onClick={() => {
        setFind('')
        go({ v: 'places' }, true)
      }}
      className="tap lnk text-xs text-fg"
    >
      Clear filters
    </button>
  )
  const empty = (
    <div className="px-1 py-6 text-sm text-fg2" data-empty>
      <p>No place matches these filters.</p>
      <p className="mt-2 flex flex-wrap gap-4">
        {find.trim() && kind !== 'all' && (
          <button onClick={() => set({ kind: 'all' })} className="tap lnk text-xs text-fg">
            Search every kind of place
          </button>
        )}
        {clear}
      </p>
    </div>
  )
  const head = (
    <PageTop
      title="Places"
      tools={table && search}
      lead={
        <Opening
          sentence={
            counts.length
              ? `${counts.map(([k, n]) => plural(n, KIND_WORD[k][0].toLowerCase(), KIND_WORD[k][1])).join(', ')}.`
              : `Every place ${NAME} watches: countries, theatres, sea lanes and sites.`
          }
          how="Now is what is already happening there, in words from the record. Tripwires on counts the place's own rules that are on today. Sight says how well the public data sees it."
        />
      }
    >
      {table && kinds}
    </PageTop>
  )
  const count = (
    <p className="text-2xs text-fg3" aria-live="polite">
      {!places.isPending && plural(sorted.length, 'place', 'places')}
      {filtered && sorted.length > 0 && <> · {clear}</>}
    </p>
  )
  const cols: [Col, string, string][] = [
    ['name', 'Name', 'minmax(0,1.6fr)'],
    /* a list of one kind has no column that says it on every row, and a theatre is in no theatre */
    ...((kind === 'all' || kind === 'theatre' || sort[0] === 'kind' ? [['kind', 'Kind', '7.5rem']] : []) as [
      Col,
      string,
      string,
    ][]),
    ...((kind !== 'theatre' || sort[0] === 'in' ? [['in', 'Theatres', 'minmax(0,1.3fr)']] : []) as [
      Col,
      string,
      string,
    ][]),
    ['now', 'Now', phone ? '5rem' : '5.5rem'],
    ...(anyLevel
      ? ([
          ['level', step.name, phone ? '8rem' : '8.5rem'],
          ['reading', 'Signals', phone ? '4rem' : '5rem'],
        ] as [Col, string, string][])
      : []),
    ['tw', phone ? 'Tripwires' : 'Tripwires on', phone ? '5rem' : '7rem'],
    ['sees', 'Sight', phone ? '6rem' : '6.5rem'],
  ]
  const grid = { gridTemplateColumns: cols.map(c => c[2]).join(' ') }
  const sortBtn = ([k, w]: [Col, string, string]) => (
    <button
      key={k}
      onClick={() => setSort(sort[0] === k ? [k, sort[1] === 1 ? -1 : 1] : [k, 1])}
      aria-pressed={sort[0] === k}
      aria-label={`Sort by ${w.toLowerCase()}${sort[0] === k ? (sort[1] === 1 ? FIRST[k] : ', now the other way round') : ''}`}
      className={`flex min-h-8 min-w-0 items-center gap-1 text-left text-2xs ${FIGURE.has(k) ? `justify-end ${phone ? 'pr-1' : 'pr-4'}` : ''} ${sort[0] === k ? 'text-fg' : 'text-fg3 hover:text-fg'}`}
    >
      <span className="truncate">{w}</span>
      {sort[0] === k && (sort[1] === 1 ? <ArrowDown size={12} aria-hidden /> : <ArrowUp size={12} aria-hidden />)}
    </button>
  )
  const cell = (p: PlaceRow, k: Col): ReactNode => {
    /* an upright tablet's column takes the theatre's short name, so that none is cut */
    const theatres = (p.in || []).map(t => theatreName.get(t) || t).map(n => (phone ? short(n) : n))
    switch (k) {
      case 'name':
        return (
          <span className="line-clamp-3 font-medium text-fg" title={p.n}>
            {p.n}
          </span>
        )
      case 'kind':
        return (
          <span className="truncate text-fg2">
            {p.p && kind === 'theatre' ? 'Provisional' : p.co ? 'Theatre, country' : KIND_WORD[p.k][0]}
          </span>
        )
      case 'in':
        return (
          <span
            className={`line-clamp-3 ${phone ? 'text-2xs leading-tight' : ''} ${p.in?.length || p.p ? 'text-fg2' : 'text-fg3'}`}
            title={p.in?.map(t => theatreName.get(t) || t).join(', ')}
          >
            {p.p ? 'Provisional' : p.k === 't' ? '–' : !theatres.length ? 'No theatre' : theatres.join(', ')}
          </span>
        )
      case 'now':
        return p.now ? <NowMark now={p.now} /> : <span className="text-fg3">–</span>
      case 'level':
        return p.lv ? (
          <LevelChip level={p.lv} warning={!!p.wn} chance={p.ch ?? warned(p)} />
        ) : p.ml ? (
          <span className="text-2xs text-fg2">{membersSay(p.ml)}</span>
        ) : (
          <span className="text-fg3">–</span>
        )
      case 'reading':
        return (
          <span
            className="num text-fg2"
            title={p.sc == null ? undefined : `Today's signals: ${p.sc} of 100 against their usual`}
          >
            {p.sc ?? '–'}
          </span>
        )
      case 'tw':
        return <span className={`num ${p.tw ? 'text-fg' : 'text-fg3'}`}>{p.tw ?? '–'}</span>
      case 'sees':
        return (
          <span
            className={`inline-flex items-center gap-2 truncate ${p.se === 'poor' || p.se === 'unknown' ? 'text-fg' : 'text-fg2'}`}
          >
            {(p.se === 'poor' || p.se === 'unknown') && (
              <i aria-hidden className="ww-hatch h-2.5 w-2.5 shrink-0 rounded-r1 border border-line2" />
            )}
            {p.se ? SEES[p.se] : '–'}
          </span>
        )
    }
  }
  /* a row opens the place; a sea lane is named until its page comes (K8) */
  const open = (p: PlaceRow, e: React.MouseEvent) => {
    const r = placeRoute(p)
    if (!r || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    go(r)
  }
  const rowEl = (p: PlaceRow, body: ReactNode, className: string, style?: React.CSSProperties) => {
    const r = placeRoute(p)
    return r ? (
      <a
        href={routeHref(r)}
        onClick={e => open(p, e)}
        className={className}
        style={style}
        data-place-row={`${p.k}:${p.id}`}
      >
        {body}
      </a>
    ) : (
      <div
        className={className}
        style={style}
        data-place-row={`${p.k}:${p.id}`}
        title="This sea lane's page comes soon"
      >
        {body}
      </div>
    )
  }
  const state = places.isPending ? (
    <Shape kind="rows" n={10} />
  ) : places.error ? (
    <Failed what="the list of places" error={places.error} retry={() => places.refetch()} className="" />
  ) : null
  const tableHead = (
    <div className="grid items-center gap-3 border-b border-line px-2" style={grid}>
      {cols.map(sortBtn)}
    </div>
  )
  const tableRow = (p: PlaceRow) =>
    rowEl(
      p,
      cols.map(([k]) => (
        <span
          key={k}
          className={`flex min-w-0 items-center text-xs leading-tight ${FIGURE.has(k) ? `justify-end ${phone ? 'pr-1' : 'pr-4'}` : ''}`}
        >
          {cell(p, k)}
        </span>
      )),
      'grid h-full items-center gap-3 border-b border-line px-2 transition-colors duration-hover hover:bg-hover',
      grid,
    )
  const card = (p: PlaceRow) =>
    rowEl(
      p,
      <>
        <span className="flex items-baseline justify-between gap-3">
          <span className="min-w-0 truncate text-sm font-medium text-fg">{p.n}</span>
          {p.lv ? (
            <LevelChip level={p.lv} warning={!!p.wn} chance={p.ch ?? warned(p)} />
          ) : (
            p.ml && <span className="shrink-0 text-2xs text-fg2">{membersSay(p.ml)}</span>
          )}
        </span>
        <span className="mt-0.5 flex items-baseline gap-2 text-2xs text-fg2">
          {/* one kind on show needs no word for it on every row */}
          <span className="min-w-0 truncate">
            {[
              (kind === 'all' || !p.in?.length) && (kind === 'country' ? 'No theatre' : KIND_WORD[p.k][0]),
              p.in?.map(t => theatreName.get(t) || t).join(', '),
            ]
              .filter(Boolean)
              .join(' · ')}
          </span>
          {p.now && <NowMark now={p.now} className="shrink-0" />}
          {(p.tw || 0) > 0 && (
            <span className="shrink-0">
              {p.tw} {p.tw === 1 ? 'tripwire' : 'tripwires'} on
            </span>
          )}
          {/* the figure or the word an order goes by is on the row it orders */}
          {sort[0] === 'reading' && p.sc != null && <span className="num shrink-0 text-fg">Signals {p.sc}</span>}
          {sort[0] === 'sees' && p.se && <span className="shrink-0 text-fg">{SEES[p.se]}</span>}
        </span>
      </>,
      'block h-full border-b border-line px-1 py-2',
    )
  return (
    <div ref={box} className={`flex flex-col ${PAGE} ${phone ? 'pb-4' : 'h-full min-h-0 pb-3'}`} data-places>
      {head}
      {table ? (
        <div className="mt-4 flex shrink-0 flex-wrap items-center justify-between gap-x-4 gap-y-2">
          {filters}
          {count}
        </div>
      ) : (
        <>
          <div className="mt-3 flex">{search}</div>
          <div className="mt-2 flex">{kinds}</div>
          <div className="mt-2 grid grid-cols-2 gap-2">
            <button
              type="button"
              aria-expanded={more}
              aria-controls="places-filters"
              onClick={() => setMore(!more)}
              className={`${chip(on > 0, 'tall')} w-full`}
            >
              <SlidersHorizontal size={14} aria-hidden /> Filters
              {on > 0 && <span className="num font-normal text-fg2">{on} on</span>}
              <ChevronDown size={14} aria-hidden className={`ml-auto ${more ? 'rotate-180' : ''}`} />
            </button>
            <Select
              label="Sort by"
              icon={ArrowUpDown}
              value={`${sort[1] === -1 ? '-' : ''}${sort[0]}`}
              onChange={v => setSort([v.replace(/^-/, '') as Col, v.startsWith('-') ? -1 : 1])}
            >
              {(Object.keys(SORT_WORDS) as Col[])
                .filter(
                  k =>
                    ((anyLevel || (k !== 'level' && k !== 'reading')) && (kind === 'all' || k !== 'kind')) ||
                    k === sort[0],
                )
                .map(k => (
                  <option key={k} value={k}>
                    {SORT_WORDS[k]}
                  </option>
                ))}
              {/* an order only a laptop's column gives can come with a shared address: it is named, never shown as another */}
              {sort[1] === -1 && <option value={`-${sort[0]}`}>{SORT_WORDS[sort[0]]}, reversed</option>}
            </Select>
          </div>
          {more && (
            <div id="places-filters" className="mt-2">
              {filters}
            </div>
          )}
          <div className="mt-3">{count}</div>
        </>
      )}
      {levelOff && <Absent why="switched-off" className="mt-2 shrink-0" />}
      {state}
      {!state && !sorted.length && empty}
      {!state && sorted.length > 0 && (
        <VList
          items={sorted}
          rowH={table ? (phone ? 48 : 40) : 64}
          phone={phone}
          label="Places"
          className="mt-1"
          head={table && tableHead}
          sections={phone ? sectionsOf(sorted, sort[0], kind) : undefined}
          keyOf={p => p.k + p.id}
          row={table ? tableRow : card}
        />
      )}
    </div>
  )
}
