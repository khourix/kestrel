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
  type CountrySignal,
  useBuildup,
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
import { Drawer, Keys, useArrowKeys, takeIntent, useBackCloses, JumpChips, pinTop } from '../components/pane'
import { VList } from '../components/vlist'
import { NotFound } from './notfound'
import { Crumbs, zMark } from './views'
import { PlaceSignalDetail } from './placesignal'

/* Signals: the build-up wall (every theatre against the last 60 days), where the unusual readings sit (theatre by group), and
   every series in one virtual list (921 rows, about 25 in the DOM) with a detail panel. A signal also has a page of its own,
   /signal/<id>/, which phones open instead of the panel. The open panel is in the address as ?s=<id>, a theatre filter as
   /signals/<theatre>/, so a reload keeps them and Back steps through them. */

type Go = (r: Route, replace?: boolean) => void
/* a row of the list: a theatre's signal, or with a place filter a place's own (ps: its CountrySignal; a lane's has none and opens
   its page), each labelled with its place */
type LRow = Omit<Signal, 'group'> & { group: Group | null; place?: string; ps?: CountrySignal }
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
type Only = 'all' | 'unusual' | 'strong' | 'off' | 'wires'
const ONLY: [Only, string][] = [
  ['all', 'All'],
  ['unusual', 'Unusual'],
  ['strong', 'Strong'],
  ['off', 'Not scoring'],
  ['wires', 'Tripwires'],
]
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

/* One screen (proposal 6): the title with the filter, one opening sentence that gives the counts once (audit U1, B4), the theatre-by-group grid on the left as the navigator,
   the build-up wall at full width, and the list a page at a time ("1–6 of 980"). A signal opens in a drawer over the right side
   (proposal 7): ↑ ↓ step through the list, Esc closes, and ?s=<id> keeps it in the address. /signal/<id>/ opens the same drawer.
   On a phone the page opens on the wall, with a switch for the grid and the list. */
export function SignalsView({
  th,
  place,
  group,
  open: openId,
  brief,
  go,
  phone = false,
}: {
  th?: string
  place?: string
  group?: string
  open?: string
  brief: Brief
  go: Go
  phone?: boolean
}) {
  const sq = useSignals()
  const all = useMemo(() => sq.data?.signals || [], [sq.data])
  const [q, setQ] = useState(''),
    [only, setOnly] = useState<Only>(() => (takeIntent('only') as Only) || 'all'),
    [g, setG] = useState<Group | null>(() => GROUPS.find(x => x.toLowerCase() === group?.toLowerCase()) ?? null)
  const t = place ? null : th || null // the theatre filter is the address: /signals/<theatre>/; a place filter replaces it
  /* the place filter (section 8.8): ?place=<id>. A country lists its own signals (from its file) and the theatre signals of its
     theatres; a lane its own and its theatres'; a theatre or a site the signals of its theatres. */
  const pq = usePlaces()
  const prow = place ? pq.data?.places.find(r => r.id === place) : undefined
  const pk = prow?.k ?? (place?.length === 3 ? 'c' : undefined)
  const cq = useCountry(place || '', pk === 'c')
  const lq = useLane(place || '', pk === 'l')
  const placeName = prow?.n ?? cq.data?.name ?? lq.data?.name ?? place
  const lateC = useMemo(
    () => new Set((cq.data?.health?.families || []).filter(f => f.late || !f.day).map(f => f.id)),
    [cq.data],
  )
  const placeRows = useMemo<LRow[] | null>(() => {
    if (!place) return null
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
            ps: x,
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
  }, [place, pk, prow, cq.data, lq.data, all, brief, lateC])
  const base: LRow[] = placeRows ?? all
  /* the group is in the address too (?group=news), so a filtered list can be sent on */
  useEffect(() => {
    if (openId) return
    const u = new URL(location.href)
    const want = g ? g.toLowerCase() : null
    if (u.searchParams.get('group') === want) return
    if (want) u.searchParams.set('group', want)
    else u.searchParams.delete('group')
    history.replaceState(history.state, '', u.href)
  }, [g, openId])
  const dq = useDeferredValue(q) // typing stays quick; the list follows a frame later
  const [sel, setSel] = useState<string | null>(() => {
    if (openId) return openId
    try {
      return new URLSearchParams(location.search).get('s')
    } catch {
      return null
    }
  })
  useEffect(() => {
    if (openId) setSel(openId)
  }, [openId])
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
    if (phone && (only === 'wires' || place || group) && !sq.isPending) requestAnimationFrame(() => toList())
  }, [sq.isPending])
  const list = useMemo(() => {
    const needle = dq.toLowerCase().trim()
    return base
      .filter(
        s =>
          (!g || s.group === g) &&
          (!t || s.theatre === t) &&
          (only === 'all' ||
            only === 'wires' ||
            (only === 'unusual' && isUnusual(s)) ||
            (only === 'strong' && isStrong(s)) ||
            (only === 'off' && !scoring(s))) &&
          (!needle ||
            `${s.label} ${s.sub} ${s.id} ${s.group ?? ''} ${s.place ?? where(brief, s.theatre)}`
              .toLowerCase()
              .includes(needle)),
      )
      .sort((a, b) => (b.z == null ? -1 : Math.abs(b.z)) - (a.z == null ? -1 : Math.abs(a.z)))
  }, [base, dq, g, t, only, brief])
  const open: LRow | undefined = base.find(s => s.id === sel) ?? all.find(s => s.id === sel)
  const close0 = useCallback(() => setSel(null), [])
  const close = close0
  /* The open signal is in the address (?s=<id>) and takes one step in history, so Back closes it before it leaves Signals
     (proposal 26). /signal/<id>/ opens over /signals/: Back from it lands on the list. ↑ ↓ change the id in place. */
  const sansS = () => {
    const u = new URL(openId ? routeHref({ v: 'signals', th, ...(place ? { place } : {}) }) : location.href)
    u.searchParams.delete('s')
    return u.href
  }
  const withS = (id: string) => {
    const u = new URL(sansS())
    u.searchParams.set('s', id)
    return u.href
  }
  const openRef = useRef(open)
  openRef.current = open
  useBackCloses(!!open, close0, { base: sansS, href: () => withS(openRef.current!.id) })
  useEffect(() => {
    if (!open) return
    const u = new URL(location.href)
    if (u.searchParams.get('s') !== open.id) {
      u.searchParams.set('s', open.id)
      history.replaceState(history.state, '', u.href)
    }
  }, [open])
  /* a grid square filters by theatre (the address, so Back undoes it) and by group */
  const gFrom = useRef<string | null>(null)
  const pick = useCallback(
    (id: string, gr: Group) => {
      if (t === id && g === gr) {
        setG(null)
        gFrom.current = null
        go({ v: 'signals' })
      } else {
        setG(gr)
        gFrom.current = id
        if (t !== id) go({ v: 'signals', th: id })
      }
      if (phone) requestAnimationFrame(() => toList())
    },
    [t, g, go, phone],
  )
  useEffect(() => {
    if (gFrom.current && gFrom.current !== t) {
      gFrom.current = null
      setG(null)
    }
  }, [t])
  const pickG = useCallback((x: Group | null) => {
    gFrom.current = null
    setG(x)
  }, [])
  /* ↑ ↓ in the drawer step through the list as filtered */
  const at = open ? list.findIndex(s => s.id === open.id) : -1
  useArrowKeys(
    !!open,
    () => at > 0 && setSel(list[at - 1].id),
    () => at >= 0 && at < list.length - 1 && setSel(list[at + 1].id),
    'y',
  )
  /* Escape clears the filter box before the app's own Escape (the drawer closes itself first) */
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
      unusual readings sit, by theatre and group; the build-up wall shows how many groups read high each day; the list
      holds every signal, most unusual first. A signal is one input, never a verdict.
    </>
  )
  const opening = all.length ? <Opening sentence={ledeOf(all)} how={how} /> : null
  const filter = (
    <label
      data-filter
      className="flex h-9 min-w-0 flex-1 items-center gap-2 rounded-r2 border border-line bg-s1 px-3 focus-within:border-line2"
    >
      <Search size={14} className="shrink-0 text-fg3" aria-hidden />
      <input
        value={q}
        onChange={e => setQ(e.target.value)}
        placeholder="Filter by name, source or theatre"
        aria-label="Filter signals by name, source or theatre"
        className="w-full bg-transparent text-sm outline-none placeholder:text-fg3"
      />
    </label>
  )
  const placePick = (
    <PlacePick
      places={pq.data?.places}
      pick={id => go({ v: 'signals', place: id, ...(g ? { group: g.toLowerCase() } : {}) })}
    />
  )
  const onlySegs = <Tabs variant="seg" label="Show" value={only} onChange={setOnly} tabs={ONLY} />
  const matrix = <Matrix all={all} pending={sq.isPending} brief={brief} t={t} g={g} pick={pick} />
  const lst =
    only === 'wires' ? (
      <WireWeek brief={brief} t={t} go={go} phone={phone} />
    ) : (
      <SignalList
        list={list}
        total={base.length}
        pending={sq.isPending || (!!place && (pk === 'c' ? cq.isPending : pk === 'l' ? lq.isPending : false))}
        brief={brief}
        g={g}
        setG={pickG}
        scope={place ? placeName || place : t ? where(brief, t) : null}
        clearT={() => go({ v: 'signals' })}
        sel={open?.id}
        select={id => {
          const r = base.find(x => x.id === id)
          /* a lane's signal has no drawer: its page says what the lane file keeps */
          if (r && r.id.includes('.') && !r.ps) go({ v: 'signal', id })
          else setSel(id)
        }}
        phone={phone}
      />
    )
  const drawer = (
    <Drawer open={!!open} onClose={close} label="The selected signal" width="min(520px, 40vw)" phone={phone}>
      {open && (
        <div className="scroll-thin flex min-h-0 flex-1 flex-col overflow-y-auto">
          {open.ps && cq.data ? (
            <PlaceSignalDetail key={open.id} s={open.ps} c={cq.data} go={go} onClose={<CloseX onClose={close} />} />
          ) : (
            <SignalDetail key={open.id} s={open as Signal} brief={brief} go={go} onClose={close} />
          )}
        </div>
      )}
      {open && (
        <div className="flex h-10 shrink-0 items-center justify-between border-t border-line px-5">
          <Keys
            items={[
              [['↑', '↓'], 'next signal'],
              [['Esc'], 'close'],
            ]}
          />
          <span className="num text-2xs text-fg3">
            {at + 1} of {list.length}
          </span>
        </div>
      )}
    </Drawer>
  )
  /* /signal/<id>/ for a signal this run does not have says so (proposal 28) */
  if (openId && sq.data && !open && sel === openId) return <NotFound kind="signal" id={openId} go={go} phone={phone} />
  if (sq.isError && !sq.data)
    return (
      <Failed
        what="the signals"
        error={sq.error}
        retry={() => sq.refetch()}
        back={['Back to World', () => go({ v: 'brief' })]}
      />
    )
  /* the phone: one page (proposal 22): the grid of where it is unusual fills the first screen, then the build-up wall, then the
     list, with three pinned chips that jump between them; a square scrolls down to the list it filters */
  if (phone)
    return (
      <div className="pb-4">
        <div className="px-4 pt-3">
          <h1 className="text-lg font-semibold leading-tight tracking-tighter">Signals</h1>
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
            <Wall go={go} theatres={brief.theatres.length} />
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
          <Door
            to={{ v: 'ground' }}
            go={go}
            label="Ground"
            sub="Bases on satellite radar, heat and the sea chokepoints"
          />
        </div>
        {drawer}
      </div>
    )
  return (
    /* under 800 px tall the page scrolls down and the list keeps room for eight rows or more (proposal 32) */
    <div className="relative flex h-full min-h-0 flex-col px-5 pb-4 pt-4 short:h-auto">
      <div className="flex shrink-0 flex-wrap items-center gap-x-8 gap-y-2">
        <h1 className="text-xl font-semibold leading-none tracking-tighter">Signals</h1>
        <div className="ml-auto flex min-w-[min(100%,720px)] items-center gap-2">
          {filter}
          {placePick}
          {onlySegs}
        </div>
      </div>
      {/* the opening's room is held while the signals load, so the grid and the list do not drop when it lands (click-through audit) */}
      {opening ? (
        <div className="mt-2 shrink-0">{opening}</div>
      ) : (
        sq.isPending && <OpeningHold className="mt-2 shrink-0" />
      )}
      <AmberKey className="mt-2 shrink-0" />
      <div className="mt-3 grid min-h-0 flex-1 grid-cols-[288px_minmax(0,1fr)] gap-3 short:h-[860px] short:flex-none">
        {/* the grid scrolls inside its pane when the screen is too short for it, instead of losing its last rows and note */}
        <div className="scroll-thin min-h-0 overflow-y-auto">{matrix}</div>
        <div className="flex min-h-0 min-w-0 flex-col gap-3">
          <div className="shrink-0">
            <Wall go={go} theatres={brief.theatres.length} />
          </div>
          {lst}
        </div>
      </div>
      {drawer}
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

function wallRows(b: Buildup, view: WallView, n: number): Row[] {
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
          return { v: z, text: z == null ? 'No reading' : `${view} reads ${stepFixed(z)}, ${groupWord(z)}` }
        }
        const read = GROUPS.filter(gr => hs[gr][i] != null),
          high = read.filter(gr => hs[gr][i]! >= HIGH)
        return {
          v: read.length ? high.length : null,
          text: !read.length
            ? 'No reading'
            : high.length
              ? `${high.length} of 5 groups high: ${high.join(', ')}`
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
function wallSummary(rows: Row[], view: WallView, day: string): string {
  const lit = rows.filter(r => (r.last ?? 0) >= (view === 'Breadth' ? 1 : HIGH))
  if (!lit.length)
    return view === 'Breadth'
      ? `On ${day}, no theatre had a group reading high.`
      : `On ${day}, no theatre read high in ${view}.`
  if (view === 'Breadth') {
    const top = rows.filter(r => r.last === rows[0].last),
      k = rows[0].last!
    const named = top.length > 4 ? `${top.length} theatres` : andList(top.map(r => `${r.name} (${r.high.join(', ')})`))
    return `On ${day}, ${lit.length} of ${rows.length} theatres had at least one group high. The most: ${named}, with ${k}${top.length > 1 ? ' each' : ''}.`
  }
  const v = stepFixed(rows[0].last!),
    top = rows.filter(r => r.last != null && stepFixed(r.last) === v)
  return `On ${day}, ${lit.length} of ${rows.length} theatres read high in ${view}. The highest: ${top.length > 4 ? `${top.length} theatres` : andList(top.map(r => r.name))} at ${v}${top.length > 1 ? ' each' : ''}.`
}

/* The wall draws its 1,000 or so cells once per view (WallGrid is memoised and its cells hold no handlers); hover, focus and the
   tooltip live in the small WallTip beside it, and the roving tab stop moves in the DOM, so pointing at a day redraws one box */
const Wall = memo(function Wall({ go, theatres }: { go: Go; theatres: number }) {
  const bq = useBuildup()
  const [view, setView] = useState<WallView>('Breadth')
  const [hover, setHover] = useState<RC | null>(null)
  const [focus, setFocus] = useState<RC | null>(null)
  const gridRef = useRef<HTMLDivElement>(null),
    tipBox = useRef<HTMLDivElement>(null),
    touched = useRef(false)
  const b = bq.data
  const n = b ? Math.min(60, b.dates.length) : 0
  const dates = useMemo(() => (b ? b.dates.slice(-n) : []), [b, n])
  const rows = useMemo(() => (b && n ? wallRows(b, view, n) : []), [b, view, n])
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
  const onTheatre = useCallback((id: string) => go({ v: 'theatre', id }), [go])
  const head = (
    <div className="mb-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
      <h2 id="wall-h" className="text-sm font-semibold text-fg">
        Build-up{n > 1 ? `, last ${n} days` : n === 1 ? ', one day so far' : ''}{' '}
        {/* under 960 px tall the line under the wall says it, and the switches share the title's line */}
        <span className="text-2xs font-normal text-fg3 mid:sr-only">
          {view === 'Breadth' ? 'how many of the five groups read high each day' : `how unusual ${view} reads each day`}
        </span>
      </h2>
      {(draw || bq.isPending) && (
        <div role="group" aria-label="Colour the wall by" className="flex flex-wrap gap-1">
          {WALL_VIEWS.map(v => (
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
  if (bq.isPending)
    return frame(
      <div aria-hidden className="rounded-r2 bg-z0" style={{ height: `calc(var(--wr) * ${theatres} + 45px)` }} />,
    )
  if (!draw)
    return frame(
      <p className="text-xs text-fg3">
        {!b ? 'The build-up wall is not in this data run.' : 'Too few days to draw the wall yet.'} Each theatre's page
        shows its own build-up.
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
            onTheatre={onTheatre}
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
          no reading
        </span>
      </div>
      <p className="sr-only">{wallSummary(rows, view, day)}</p>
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
  onTheatre,
}: {
  gridRef: RefObject<HTMLDivElement | null>
  rows: Row[]
  dates: string[]
  view: WallView
  setHover: (x: RC | null) => void
  setFocus: (x: RC | null) => void
  touched: RefObject<boolean>
  onTheatre: (id: string) => void
}) {
  const n = dates.length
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
      onTheatre(rows[r].id)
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
      aria-label={`Build-up wall, ${view === 'Breadth' ? 'how many of the five signal groups read high' : `how unusual ${view} reads`}, each theatre over ${n} days from ${longDate(dates[0])} to ${longDate(dates[n - 1])}. Enter opens a theatre.`}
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
        <div
          key={row.id}
          role="row"
          className="grid h-[var(--wr)] grid-cols-[118px_minmax(0,1fr)_40px] items-center gap-3"
        >
          <span role="rowheader" className="min-w-0 whitespace-nowrap text-2xs leading-none">
            <a
              href={routeHref({ v: 'theatre', id: row.id })}
              tabIndex={-1}
              onClick={e => {
                if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
                e.preventDefault()
                onTheatre(row.id)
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
      <div
        className="mt-1 grid grid-cols-[118px_minmax(0,1fr)_40px] gap-3 font-mono text-2xs leading-none text-fg3"
        aria-hidden
      >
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
/* a square's colour is its most unusual signal on the page's one amber scale; how many of its signals are strong is a figure in it */
type MCell = { n: number; unusual: number; strong: number; top: number }
const mTone = (c?: MCell) => (!c || !c.n ? 'var(--z0)' : groupTone(c.top))
const Matrix = memo(function Matrix({
  all,
  pending,
  brief,
  t,
  g,
  pick,
}: {
  all: Signal[]
  pending: boolean
  brief: Brief
  t: string | null
  g: Group | null
  pick: (t: string, g: Group) => void
}) {
  const m = useMemo(() => {
    const out: Record<string, MCell> = {}
    for (const s of all) {
      if (!scoring(s)) continue
      const c = (out[s.theatre + '|' + s.group] ||= { n: 0, unusual: 0, strong: 0, top: 0 })
      c.n++
      c.top = Math.max(c.top, Math.abs(s.z!))
      if (Math.abs(s.z!) >= 3) c.strong++
      else if (Math.abs(s.z!) >= 2) c.unusual++
    }
    return out
  }, [all])
  const rows = useMemo(
    () => [
      ...(pending || all.some(s => s.theatre === 'global') ? ['global'] : []),
      ...[...brief.theatres].sort((a, b) => (b.score ?? -1) - (a.score ?? -1)).map(x => x.id),
    ],
    [all, brief, pending],
  )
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
  const picked = t && g ? ([rows.indexOf(t), GROUPS.indexOf(g)] as RC) : null
  const [cr, cc] = cur || (picked && picked[0] >= 0 ? picked : [0, 0])
  const key = (e: KeyboardEvent, r: number, c: number) => {
    const to: RC | null =
      e.key === 'ArrowRight'
        ? [r, Math.min(GROUPS.length - 1, c + 1)]
        : e.key === 'ArrowLeft'
          ? [r, Math.max(0, c - 1)]
          : e.key === 'ArrowDown'
            ? [Math.min(rows.length - 1, r + 1), c]
            : e.key === 'ArrowUp'
              ? [Math.max(0, r - 1), c]
              : e.key === 'Home'
                ? [e.ctrlKey ? 0 : r, 0]
                : e.key === 'End'
                  ? [e.ctrlKey ? rows.length - 1 : r, GROUPS.length - 1]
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
        {/* the names' column is as wide as the longest name in it, so no square ever covers one; the rows share the columns */}
        <div
          ref={ref}
          role="grid"
          aria-labelledby="mx-h"
          className="grid grid-cols-[minmax(max-content,1fr)_repeat(5,28px)] gap-x-1 max-[899px]:grid-cols-[minmax(max-content,1fr)_repeat(5,44px)]"
        >
          <div
            className="col-span-full grid h-[18px] grid-cols-subgrid items-center text-center font-mono text-2xs text-fg3"
            aria-hidden
          >
            <span />
            {GROUPS.map(x => (
              <span key={x} title={x}>
                {x.slice(0, 3)}
              </span>
            ))}
          </div>
          {rows.map((id, r) => {
            const name = where(brief, id)
            return (
              <div
                key={id}
                role="row"
                className="col-span-full grid h-[27px] grid-cols-subgrid items-center mid:h-[24px] max-[899px]:h-[47px]"
              >
                <span role="rowheader" className="whitespace-nowrap text-2xs text-fg2">
                  {name}
                </span>
                {GROUPS.map((gr, c) => {
                  const x = m[id + '|' + gr],
                    on = t === id && g === gr
                  const label = `${name}, ${gr}: ${x?.n ? `${plural(x.n, 'signal', 'signals')} scoring, ${x.strong} strong, ${x.unusual} more unusual` : 'no signal scoring'}`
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
                          style={{ background: mTone(x) }}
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
        A square's colour is its most unusual signal, on the key at the top of the page; the figure is how many of its
        signals are strong. <Explain k="unusual">Unusual</Explain> is 2 or more from usual,{' '}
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
}) {
  const at = sel ? list.findIndex(s => s.id === sel) : -1
  const chip = (on: boolean) =>
    `tap h-7 shrink-0 rounded-full border px-3 text-2xs transition-colors duration-hover ${on ? 'border-sel bg-sel font-medium text-selink' : 'border-line text-fg2 hover:text-fg'}`
  const cols = phone ? 'grid-cols-[minmax(0,1fr)_96px]' : 'grid-cols-[minmax(0,1fr)_84px_150px]'
  const rowH = phone ? 60 : 48
  const head = (
    <div
      aria-hidden
      className={`grid ${cols} gap-3 border-b border-line px-4 py-1 font-mono text-2xs uppercase tracking-wide text-fg3`}
    >
      <span>Signal</span>
      {!phone && <span>60 days</span>}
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
          {list.length === total ? 'All signals' : `${list.length} of ${total}`}{' '}
          <span className="font-normal text-fg3">most unusual first</span>
        </h2>
        <span
          role="group"
          aria-label="Signal group"
          className={`flex gap-1 ${phone ? 'flex-wrap gap-2 [&>button]:h-9 [&>button]:px-3' : 'flex-wrap'}`}
        >
          {GROUPS.map(x => (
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
          items={list}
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
                      {s.place ?? where(brief, s.theatre)} · {s.group ?? 'Sight only'}
                      {s.sub ? ` · ${s.sub}` : ''}
                      {s.untested ? ' · not tested' : ''}
                      {s.basis === 'summed'
                        ? s.context
                          ? ' · members’ sum, beside the box'
                          : ' · summed over core members'
                        : s.replacedBy
                          ? " · replaced by the members' sum"
                          : ''}
                      {!scoring(s) ? ` · ${STATUS[s.status] || s.status}` : s.stale ? ' · last good copy' : ''}
                    </span>
                  </span>
                  {!phone && <Spark v={s.spark} w={80} h={20} stroke="var(--fg3)" dot={zMark(z)} variant="line" />}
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
function PlacePick({ places, pick }: { places?: PlaceRow[]; pick: (id: string) => void }) {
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
    pick(r.id)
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

function CloseX({ onClose }: { onClose: () => void }) {
  return (
    <button
      onClick={onClose}
      aria-label="Close the signal"
      className="-mr-2 -mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-r1 text-fg3 hover:bg-s2 hover:text-fg"
    >
      <X size={15} />
    </button>
  )
}

/* ---------------------------------------------------------------- one signal: the panel, or its own page */
export function SignalView({ id, brief, go }: { id: string; brief: Brief; go: Go }) {
  const sq = useSignals()
  const s = sq.data?.signals.find(x => x.id === id)
  const inTheatre = s && brief.theatres.some(t => t.id === s.theatre)
  const back: Route = s && inTheatre ? { v: 'theatre', id: s.theatre, tab: 'signals' } : { v: 'signals' }
  const crumbs = (
    <Crumbs
      back={back}
      items={[
        ['Signals', { v: 'signals' }],
        ...(s && inTheatre
          ? [[where(brief, s.theatre), { v: 'theatre', id: s.theatre, tab: 'signals' }] as [string, Route]]
          : []),
        ['Signal'],
      ]}
      go={go}
    />
  )
  if (sq.isPending)
    return (
      <>
        {crumbs}
        <Shape kind="rows" n={6} />
      </>
    )
  if (sq.isError && !sq.data)
    return (
      <>
        {crumbs}
        <h1 className="px-5 pt-2 text-lg font-semibold">Signal</h1>
        <Failed what="the signals" error={sq.error} retry={() => sq.refetch()} />
      </>
    )
  if (!s)
    return (
      <>
        {crumbs}
        <h1 className="px-5 pt-2 text-lg font-semibold">Signal</h1>
        <p className="px-5 py-4 text-xs text-fg3">No signal called “{id}” in this run.</p>
      </>
    )
  return (
    <>
      {crumbs}
      <SignalDetail s={s} brief={brief} go={go} page />
    </>
  )
}

function SignalDetail({
  s,
  brief,
  go,
  page,
  onClose,
}: {
  s: Signal
  brief: Brief
  go: Go
  page?: boolean
  onClose?: () => void
}) {
  const hq = useSeries(s.id)
  const theatre = brief.theatres.find(t => t.id === s.theatre)
  const z = s.z
  const word = !scoring(s)
    ? STATUS[s.status] || s.status
    : Math.abs(z!) >= 3
      ? 'strong'
      : Math.abs(z!) >= 2
        ? 'unusual'
        : 'in its usual range'
  const H = page ? 'h1' : 'h2'
  const host = (() => {
    try {
      return new URL(s.url).hostname.replace(/^www\./, '')
    } catch {
      return ''
    }
  })()
  return (
    <div className={page ? 'pb-6' : 'pb-4'}>
      <div className={`px-5 ${page ? 'pt-2' : 'pt-4'}`}>
        <div className="flex items-start justify-between gap-3">
          <p className="eyebrow pt-1">
            {s.group}
            {s.sub ? ` · ${s.sub}` : ''}
          </p>
          {onClose && (
            <button
              onClick={onClose}
              aria-label="Close the signal"
              className="-mr-2 -mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-r1 text-fg3 hover:bg-s2 hover:text-fg"
            >
              <X size={15} />
            </button>
          )}
        </div>
        <H className={`mt-1 font-semibold leading-tight tracking-tighter text-fg ${page ? 'text-lg' : 'text-md'}`}>
          {s.label}
        </H>
        {s.why && <p className="mt-2 font-serif text-md leading-normal text-fg [text-wrap:pretty]">{s.why}</p>}
        {s.untested && (
          <p className="mt-2 text-2xs text-fg3">New, not yet tested on past events, so it is kept out of the score.</p>
        )}
        {s.basis && (
          <p className="mt-2 text-2xs text-fg3" data-basis={s.basis}>
            {s.basis === 'summed'
              ? s.context
                ? "Summed over the theatre's core member countries. It does not yet track the theatre's own box (the phase 3 gate), so the box stays in the score and this sum is shown beside it."
                : "Summed over the theatre's core member countries, from each country's own record."
              : s.replacedBy
                ? "The theatre's own box. Its reading now comes from the members' sum, so this one is kept out of the score."
                : "The theatre's own box: no member country files this signal yet."}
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
            ['Series id', <span className="font-mono text-2xs text-fg">{s.id}</span>],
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
            className="inline-flex items-center rounded-r2 bg-sel px-3 py-1 text-xs font-medium text-selink"
          >
            Open {short(theatre.name)}
          </Lnk>
        )}
        {!page && (
          <a
            href={routeHref({ v: 'signal', id: s.id })}
            onClick={e => {
              if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
              e.preventDefault()
              go({ v: 'signal', id: s.id })
            }}
            className="inline-flex items-center rounded-r2 border border-line2 px-3 py-1 text-xs text-fg2 hover:text-fg"
          >
            Its own page
          </a>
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
                    Math.abs(v) >= 3
                      ? 'var(--z3)'
                      : Math.abs(v) >= 2
                        ? 'var(--z2)'
                        : Math.abs(v) >= 1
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
