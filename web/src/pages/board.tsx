import { memo, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { m } from 'motion/react'
import NumberFlow from '@number-flow/react'
import {
  short,
  byLevel,
  boardTheatres,
  dayWord,
  theatreWord,
  warnChance,
  warnWhy,
  levelSay,
  levelWord,
  chanceWord,
  fmtChange,
  shortDate,
  NOW_WORD,
  type Brief,
  type BriefTheatre,
  type PlaceRow,
  type Route,
  wholeScore,
  levelVar,
  membersSay,
  membersTop,
  usePlaces,
  usePrefetchTheatre,
} from '../data/data'
import { usePrefs } from '../app/settings'
import { Tabs, Explain, NowMark, hoverTheatre, useHoveredTheatre, LevelChip, Lnk } from '../components/ui'
import { CircleHelp, Pin } from 'lucide-react'
import { followKey, keyRoute, parseKey, useFollow } from '../app/follow'
import { useReplay, type DayTheatre } from '../app/replay'
import { ListHead } from '../components/listpanel'
import { Keys, markTravel, EASE, T } from '../components/pane'
import { EASE_CSS, EASE_X, MS } from '../app/motion'
import { byChance, still } from './watch'

/* World's list: every theatre on one line, or every country on one line, behind two tabs. A row gives three things in the same order
   as a place's own page: what is happening now, what may come in the next four weeks (a theatre) or how dangerous the place is at any
   time (a country), and how unusual its signals are today, 0 to 100. The signals number has shown no skill at telling what comes
   next, so it stays grey at every value. The five signal groups and the 30-day line are on the place's own page. */

type Go = (r: Route) => void
const RANK: Record<string, number> = { Normal: 0, Watch: 1, Elevated: 2, Critical: 3 }

/* ---------------------------------------------------------------- the theatre board */
export type Order = 'closest' | 'region'
/* A newer theatre has no signals number of its own yet: its most unusual country stands in for it, by name. */
function useLeads() {
  const places = usePlaces().data?.places
  return useMemo(() => {
    const m: Record<string, PlaceRow> = {}
    for (const p of places ?? [])
      if (p.k === 'c' && p.sc != null) for (const id of p.in ?? []) if (!m[id] || p.sc > (m[id].sc ?? -1)) m[id] = p
    return m
  }, [places])
}
/* the board in its live order: the highest warning first, and the steady theatres, which carry no chance to compare, by the signals
   number their rows show. A replayed day's is by that day's level, then its lit tripwires. */
export function useBoardOrder(brief: Brief) {
  const rp = useReplay(),
    leads = useLeads()
  return useMemo(() => {
    if (rp)
      return brief.theatres
        .map((t, k) => [t, k] as const)
        .sort(
          ([a, i], [b, j]) =>
            RANK[rp.theatres[b.id].level ?? 'Normal'] - RANK[rp.theatres[a.id].level ?? 'Normal'] ||
            (rp.theatres[b.id].wires?.length ?? 0) - (rp.theatres[a.id].wires?.length ?? 0) ||
            i - j,
        )
        .map(x => x[0])
    const shown = (t: BriefTheatre) => t.score ?? leads[t.id]?.sc ?? -1
    const all = boardTheatres(brief)
    if (!byChance(brief)) return all.sort((a, b) => shown(b) - shown(a))
    const up = all.filter(t => RANK[t.level ?? 'Normal'] > 0).sort(byLevel)
    return [...up, ...all.filter(t => !up.includes(t)).sort((a, b) => shown(b) - shown(a))]
  }, [brief, rp, leads])
}
/* ↑ ↓ move a highlight through the rows, Enter opens it (the board); on a theatre, ↑ ↓ switch to the next theatre (the switcher) */
function useRowKeys(ids: string[], on: boolean, open: (id: string) => void, cur: string | null, live = false) {
  const [at, setAt] = useState<string | null>(null)
  const r = useRef({ ids, at, cur, open })
  r.current = { ids, at, cur, open }
  useEffect(() => {
    if (!on) return
    const k = (e: globalThis.KeyboardEvent) => {
      if (
        e.defaultPrevented ||
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        (e.target as HTMLElement)?.closest?.(
          'input,textarea,select,[contenteditable],[role=slider],[role=tablist],[role=grid],[role=listbox],[role=tab],[cmdk-root]',
        ) ||
        document.querySelector('[aria-modal="true"]')
      )
        return
      const { ids, at, cur, open } = r.current,
        from = ids.indexOf((live ? cur : at) ?? cur ?? '')
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault()
        const i = from < 0 ? 0 : Math.max(0, Math.min(ids.length - 1, from + (e.key === 'ArrowDown' ? 1 : -1)))
        if (live) open(ids[i])
        else {
          setAt(ids[i])
          document.querySelector<HTMLElement>(`[data-row="${ids[i]}"]`)?.scrollIntoView({ block: 'nearest' })
        }
      } else if (e.key === 'Enter' && !live && at && !(e.target as HTMLElement)?.closest?.('button,a')) {
        e.preventDefault()
        open(at)
      }
    }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [on, live])
  return at
}

/* ---------------------------------------------------------------- the two lists */
export type List = 'theatres' | 'countries' | 'changes'
export type CountryOrder = 'danger' | 'signals'
/* the tabs over World's left column. Below 1180 px What changed shares the column, so it is a third tab there. The order of the open
   list sits beside them. */
export function WorldTabs({
  brief,
  value,
  onChange,
  order,
  setOrder,
  by,
  setBy,
  changes,
}: {
  brief: Brief
  value: List
  onChange: (v: List) => void
  order: Order
  setOrder: (o: Order) => void
  by: CountryOrder
  setBy: (o: CountryOrder) => void
  changes?: boolean
}) {
  const rp = useReplay()
  const countries = usePlaces().data?.places.filter(p => p.k === 'c').length
  const n = rp ? brief.theatres.length : boardTheatres(brief).length
  return (
    <div className="flex shrink-0 items-center justify-between gap-2 border-y border-line pr-3" data-tour="board">
      <Tabs
        label="World's lists"
        value={value}
        onChange={onChange}
        className="!gap-0 !px-1"
        tabs={[
          ['theatres', 'Theatres', changes ? undefined : n] as const,
          ['countries', 'Countries', changes ? undefined : countries] as const,
          ...(changes ? [['changes', 'What changed'] as const] : []),
        ]}
      />
      {value === 'theatres' && (
        <Tabs
          variant="seg"
          size="sm"
          label="Order of the theatres"
          value={order}
          onChange={setOrder}
          tabs={[
            ['closest', 'Highest'],
            ['region', 'Region'],
          ]}
        />
      )}
      {value === 'countries' && (
        <Tabs
          variant="seg"
          size="sm"
          label="Order of the countries"
          value={by}
          onChange={setBy}
          tabs={[
            ['danger', 'Danger'],
            ['signals', 'Signals'],
          ]}
        />
      )}
    </div>
  )
}

const COUNTRY_PHONE = 25 /* a phone lists this many countries in World's page; Places has them all */
const rowBox = (flow: boolean) => (flow ? '' : 'max-h-9 shrink-0 grow')

/* The open list. On a laptop the rows share the height there is, from 24 to 36 px each, so all the theatres fit one screen; the page
   itself never scrolls, the list does when the window is short. On a phone (flow) every row is 48 px, in the page's own scroll. */
export function Board({
  brief,
  sel,
  go,
  list,
  setList,
  order,
  by,
  setBy,
  keys = true,
  flow = false,
}: {
  brief: Brief
  sel: string | null
  go: Go
  list: Exclude<List, 'changes'>
  setList: (l: List) => void
  order: Order
  by: CountryOrder
  setBy: (o: CountryOrder) => void
  keys?: boolean
  flow?: boolean
}) {
  const first = useRef(true)
  useEffect(() => {
    first.current = false
  }, [])
  const rp = useReplay()
  const { keys: followed } = useFollow()
  const places = usePlaces().data?.places
  const byId = useMemo(
    () => Object.fromEntries((rp ? brief.theatres : boardTheatres(brief)).map(t => [t.id, t])),
    [brief, rp],
  )
  /* the board's regions, each with its watched theatres and then its newer ones */
  const regions = brief.regions.map(r => ({
    ...r,
    theatres: [...r.theatres, ...(rp ? [] : (brief.newer ?? []).filter(n => n.region === r.id).map(n => n.id))],
  }))
  const sorted = useBoardOrder(brief)
  const countries = useMemo(
    () =>
      (places ?? [])
        .filter(p => p.k === 'c')
        .sort((a, b) =>
          by === 'signals'
            ? (b.sc ?? -1) - (a.sc ?? -1) || a.n.localeCompare(b.n)
            : (b.ch ?? -1) - (a.ch ?? -1) || (b.sc ?? -1) - (a.sc ?? -1) || a.n.localeCompare(b.n),
        ),
    [places, by],
  )
  const leads = useLeads()
  /* every followed place, of any kind, first and under its own heading, whichever list is open */
  const pinned = followed.filter(k => {
    const { k: kind, id } = parseKey(k)
    return kind === 't' ? !!byId[id] : !rp && !!places?.some(p => p.k === kind && p.id === id)
  })
  const isPinned = (k: string) => pinned.includes(k)
  const rest = (L: BriefTheatre[]) => L.filter(t => !isPinned(followKey('t', t.id)))
  const nations = countries.filter(c => !isPinned(followKey('c', c.id)))
  const shown = flow ? nations.slice(0, COUNTRY_PHONE) : nations
  const theatres =
    order === 'closest' ? rest(sorted) : regions.flatMap(r => rest(r.theatres.map(id => byId[id]).filter(Boolean)))
  const ids = [
    ...pinned.map(k => (k.startsWith('t:') ? k.slice(2) : k)),
    ...(list === 'theatres' ? theatres.map(t => t.id) : shown.map(c => followKey('c', c.id))),
  ]
  const at = useRowKeys(
    ids,
    keys,
    id => {
      const to = keyRoute(id)
      if (to) go(to)
    },
    sel,
  )
  const row = (t: BriefTheatre, i: number) => (
    <BoardRow
      key={t.id}
      t={t}
      i={i}
      rise={first.current}
      on={sel === t.id}
      at={at === t.id}
      lead={leads[t.id]}
      go={go}
      flow={flow}
      day={rp ? rp.theatres[t.id] : null}
      dayIs={rp ? (l: string) => dayWord(l, rp.day, brief.warningSince) : undefined}
    />
  )
  const place = (p: PlaceRow) => (
    <PlaceLine key={p.k + p.id} p={p} at={at === followKey(p.k, p.id)} go={go} flow={flow} />
  )
  const head = (t: string, k?: string) => (
    <div key={k} className="shrink-0 px-4 pb-1 pt-2 text-2xs font-medium text-fg2">
      {t}
    </div>
  )
  return (
    <section
      aria-label={list === 'theatres' ? 'Theatres' : 'Countries'}
      className={flow ? 'ww-tall flex flex-col' : '@container flex min-h-0 flex-1 flex-col'}
    >
      {/* the column heads, on the rows' own grid, so each head sits over its column */}
      {!flow && (
        <div
          className={`grid h-5 shrink-0 items-end px-4 pt-1 text-2xs leading-none text-fg3 ${list === 'theatres' ? BOARD_COLS : PLACE_COLS}`}
          aria-hidden
        >
          <span>Now</span>
          <span>{list === 'theatres' ? 'Theatre' : 'Country'}</span>
          <span>{list === 'theatres' ? (rp ? 'That day' : 'Next 4 weeks') : 'Standing danger'}</span>
          <span className="text-right" title="How unusual today's signals are, 0 to 100. It is not a chance of war.">
            Signals
          </span>
        </div>
      )}
      <div
        className={flow ? '' : 'scroll-thin flex min-h-0 flex-1 flex-col overflow-y-auto overflow-x-hidden pt-1'}
        data-list={list}
      >
        {pinned.length > 0 && (
          <div role="group" aria-label="Following" data-following className="shrink-0">
            {head('Following')}
            {pinned.map((k, i) => {
              const { k: kind, id } = parseKey(k)
              if (kind === 't') return row(byId[id], i)
              const p = places?.find(x => x.k === kind && x.id === id)
              return p && place(p)
            })}
            {head(list === 'theatres' ? 'All theatres' : 'All countries')}
          </div>
        )}
        {list === 'countries' ? (
          <>
            {shown.map(place)}
            {!places && <p className="px-4 py-3 text-xs text-fg3">Loading the countries.</p>}
            {rp && (
              <p className="px-4 py-3 text-2xs leading-normal text-fg3">
                Countries are not kept per day: these are today's.
              </p>
            )}
          </>
        ) : order === 'closest' ? (
          rest(sorted).map(row)
        ) : (
          regions.map(r => {
            const L = rest(r.theatres.map(id => byId[id]).filter(Boolean))
            return (
              L.length > 0 && (
                <div key={r.id} role="group" aria-label={r.name} className="shrink-0">
                  {head(r.name)}
                  {L.map(row)}
                </div>
              )
            )
          })
        )}
        {rp && list === 'theatres' && (
          <p className="mx-4 mb-2 mt-2 text-2xs leading-normal text-fg3">
            Each theatre's level is the one shown at the first run of {shortDate(rp.day)}.{' '}
            {rp.wiresKept ? (
              <>
                The dot counts the <Explain k="tripwire">tripwires</Explain> lit at that run.
              </>
            ) : (
              <>
                Which <Explain k="tripwire">tripwires</Explain> were lit that day was not kept.
              </>
            )}{' '}
            The signals number, 0 to 100, is not kept per day.
          </p>
        )}
      </div>
      <Foot
        list={list}
        countries={places?.filter(p => p.k === 'c')}
        go={go}
        flow={flow}
        more={() => {
          setBy('signals')
          setList('countries')
        }}
      />
    </section>
  )
}

/* under the theatres: the three countries whose signals are most unusual today, which no theatre row says; under the countries: the
   way to Places and its filters */
function Foot({
  list,
  countries,
  go,
  flow,
  more,
}: {
  list: Exclude<List, 'changes'>
  countries?: PlaceRow[]
  go: Go
  flow: boolean
  more: () => void
}) {
  const rp = useReplay()
  const top = [...(countries ?? [])].filter(c => c.sc != null).sort((a, b) => b.sc! - a.sc!)
  const box = `@container flex shrink-0 items-center gap-x-3 border-t border-line px-4 text-2xs ${flow ? 'flex-wrap py-1' : 'h-8'}`
  const link = 'tap lnk inline-flex min-h-6 shrink-0 items-center text-fg2 max-[899px]:min-h-11'
  if (list === 'countries')
    return (
      <div className={box}>
        <Lnk to={{ v: 'places', q: { kind: 'country' } }} go={go} className={link}>
          {flow ? `All ${countries?.length ?? ''} countries, with filters` : 'Filter them in Places'}
        </Lnk>
      </div>
    )
  return (
    <div className={box} data-unusual>
      {!rp && top.length > 0 && (
        <>
          <button onClick={more} title="All countries, most unusual first" className={link}>
            Most unusual
          </button>
          {top.slice(0, 3).map((c, i) => (
            <Lnk
              key={c.id}
              to={{ v: 'country', id: c.id }}
              go={go}
              className={`tap lnk min-h-6 min-w-0 items-center gap-1 text-fg max-[899px]:min-h-11 ${i === 2 && !flow ? 'hidden @min-[350px]:inline-flex' : 'inline-flex'}`}
            >
              <span className="truncate">{c.n}</span>
              <span className="num text-fg2">{wholeScore(c.sc!)}</span>
            </Lnk>
          ))}
        </>
      )}
      <button
        onClick={() => go({ v: 'glossary', term: 'read' })}
        aria-label="How to read a row"
        title="How to read a row"
        className="tap ml-auto grid h-6 w-6 shrink-0 place-items-center rounded-full text-fg3 hover:text-fg max-[899px]:h-11 max-[899px]:w-11"
      >
        <CircleHelp size={14} aria-hidden />
      </button>
    </div>
  )
}

/* a name with a mark tied to its last word (a tripwire count or dot), so the mark never sits alone on a line */
function NameWith({ name, nameClass, mark }: { name: string; nameClass: string; mark: ReactNode }) {
  const k = name.lastIndexOf(' ')
  return (
    <span data-name className={nameClass}>
      {k > 0 ? name.slice(0, k + 1) : ''}
      <span className="whitespace-nowrap">
        {k > 0 ? name.slice(k + 1) : name}
        {mark}
      </span>
    </span>
  )
}
/* the space before a row's level: its own box, so a level that wraps to a second line starts under the name */
const Gap = () => <i aria-hidden className="inline-block w-2" />

/* The columns, the same four facts for a theatre and a country: now, the name, the next four weeks or the standing danger, the signals
   number. The heads and every row share them, so they line up. In a narrow column (a tablet on its side) the number stands without
   its bar, and the name takes the room: "Thailand and Cambodia" stays on one line. */
export const BOARD_COLS =
  'grid-cols-[22px_minmax(0,1fr)_84px_38px] gap-x-2 @min-[410px]:grid-cols-[22px_minmax(0,1fr)_84px_96px]'
const PLACE_COLS = 'grid-cols-[22px_minmax(0,1fr)_122px_44px] gap-x-2'
const FLOW_COLS = 'grid-cols-[14px_minmax(0,1fr)_auto_26px] gap-x-2'

/* the follow pin, shown over the start of a row on hover or focus; it takes no column, so no name is shortened for it */
function FollowPin({ k, name }: { k: string; name: string }) {
  const { has, toggle } = useFollow()
  const pin = has(k)
  return (
    <button
      onClick={() => toggle(k, name)}
      data-follow={k.replace(/^t:/, '')}
      aria-pressed={pin}
      aria-label={pin ? `Following ${name}, press to stop` : `Follow ${name}`}
      title={pin ? `Following ${name}. Press to stop.` : `Follow ${name}: keep it at the top of World`}
      className={`tap absolute left-0 top-0 grid h-full w-4 place-items-center pointer-coarse:hidden transition-opacity duration-hover ${pin ? 'text-fg opacity-0 group-hover:opacity-100 focus-visible:opacity-100' : 'text-fg3 opacity-0 hover:text-fg focus-visible:opacity-100 group-hover:opacity-100'}`}
    >
      <Pin size={10} strokeWidth={pin ? 2.2 : 1.7} fill={pin ? 'currentColor' : 'none'} aria-hidden />
    </button>
  )
}
const Mark = ({ on }: { on: boolean }) => (
  <i className={`absolute inset-y-0 left-0 w-[2px] ${on ? 'bg-sel' : 'bg-fg3'}`} aria-hidden />
)

/* A theatre on one line. Replaying (day), the level and the tripwire count are that day's, and the signals number is left empty
   because it is not kept per day. A number that changes while the page is open (a new run) rolls to its new value and the row washes
   once in ivory. Rows slide to a new rank. On a phone the line under the name says what a warning rests on. */
export function BoardRow({
  t,
  i,
  rise,
  on,
  at,
  lead,
  go,
  day,
  flow = false,
  dayIs = levelWord,
}: {
  t: BriefTheatre
  i: number
  rise: boolean
  on: boolean
  at: boolean
  /* a newer theatre's most unusual country */
  lead?: PlaceRow
  go: Go
  day: DayTheatre | null
  flow?: boolean
  /* a past day's level in the words of that day */
  dayIs?: (l: string) => string
}) {
  const prefetch = usePrefetchTheatre()
  const lit = useHoveredTheatre() === t.id
  const { prefs } = usePrefs()
  const st = still(prefs.motion)
  const name = short(t.name)
  const from = !day && t.score == null ? lead : undefined
  const raw = day ? null : (t.score ?? from?.sc ?? null)
  const score = raw == null ? null : Math.max(0, Math.min(100, raw))
  const level = day ? day.level : t.level,
    wires = day ? (day.wires?.length ?? 0) : t.tellsOn
  const ch = day ? null : (t.change7 ?? null)
  /* a new run that moved the whole number: wash the row once (1.8 s), never on first paint */
  const prev = useRef(score == null ? null : wholeScore(score)),
    [wash, setWash] = useState(0)
  useEffect(() => {
    const w = score == null ? null : wholeScore(score)
    if (prev.current !== w && prev.current != null && w != null) setWash(k => k + 1)
    prev.current = w
  }, [score])
  const lvSay = !day ? levelSay(t) : level ? dayIs(level).toLowerCase() : 'none for this day'
  const w = day ? null : t.warning,
    why = w && w.state !== 'steady' ? warnWhy(w) : null
  const word = level ? (day ? dayIs(level) : theatreWord(t)) : day ? 'not kept' : 'no level'
  const chance = warnChance(w) ?? (!day && t.levelFrom === 'chance' && t.rollup != null ? chanceWord(t.rollup) : null)
  const moved = ch == null ? '' : Math.round(ch) === 0 ? ', unchanged over 7 days' : `, ${fmtChange(ch)} over 7 days`
  const sig =
    score == null
      ? 'Signals not available'
      : from
        ? `Signals ${wholeScore(score)} of 100 in ${from.n}, its most unusual country`
        : `Signals ${wholeScore(score)} of 100${moved}`
  const say = `${t.name}. Now: ${t.now && !day ? NOW_WORD[t.now].toLowerCase() : 'nothing set'}. ${day ? 'That day' : 'Next four weeks'}: ${lvSay}.${why ? ` ${why}.` : ''}${day ? '' : ` ${sig}.`}${day && !day.wires ? ' Tripwires not kept for this day.' : wires ? ` ${wires} ${wires === 1 ? 'tripwire' : 'tripwires'} ${day ? "lit at that day's run" : 'fired this week'}.` : ''}`
  const steady = !level || level === 'Normal'
  const sub = flow && !day ? (why ?? (from && from.n !== name ? `Most unusual: ${from.n}` : null)) : null
  return (
    <m.div
      layout={st ? false : 'position'}
      transition={{ layout: { duration: T.travel, ease: EASE_X } }}
      data-row={t.id}
      className={`group relative border-b border-line/60 transition-colors duration-hover ${rowBox(flow)} ${on ? 'bg-s3' : lit || at ? 'bg-s2' : 'hover:bg-s2'} ${rise ? 'rise' : ''}`}
      style={{ ['--i' as string]: i }}
      onPointerEnter={e => {
        if (e.pointerType === 'mouse') {
          hoverTheatre(t.id)
          prefetch(t.id)
        }
      }}
      onPointerDown={() => prefetch(t.id)}
      onFocus={() => prefetch(t.id)}
      onPointerLeave={() => hoverTheatre(null)}
    >
      {wash > 0 && !st && <i key={wash} aria-hidden className="ww-wash pointer-events-none absolute inset-0" />}
      <button
        onClick={e => {
          markTravel(t.id, e.currentTarget.querySelector('[data-name]'))
          go({ v: 'theatre', id: t.id })
        }}
        aria-current={on ? 'true' : undefined}
        title={why ?? undefined}
        data-line
        className={`relative grid h-full min-h-6 w-full ${flow ? FLOW_COLS : BOARD_COLS} items-center px-4 text-left`}
      >
        {(on || at) && <Mark on={on} />}
        <span aria-hidden className={flow ? '' : 'pl-1'}>
          <NowMark now={day ? null : t.now} word={false} />
        </span>
        <span className="min-w-0 text-sm leading-tight" aria-hidden>
          <NameWith
            name={name}
            nameClass="font-medium [overflow-wrap:break-word]"
            mark={
              wires > 0 && (
                <span className="ml-2 inline-flex items-center gap-1 align-[1px] font-mono text-2xs font-medium leading-none text-z2t">
                  <i className="h-1.5 w-1.5 rounded-full bg-z2 shadow-[0_0_6px_color-mix(in_srgb,var(--z2)_70%,transparent)]" />
                  {wires}
                </span>
              )
            }
          />
          {sub && <span className="block text-2xs leading-snug text-fg3">{sub}</span>}
        </span>
        <span
          className={`whitespace-nowrap text-2xs ${steady ? 'text-fg3' : 'font-medium'} ${flow ? 'text-right' : ''}`}
          style={steady ? undefined : { color: levelVar(level!) }}
          aria-hidden
        >
          {word[0].toUpperCase() + word.slice(1)}
          {chance && !steady && <span className="num ml-1 font-normal text-fg2">{chance}</span>}
        </span>
        <span className="flex min-w-0 items-center justify-end gap-2" aria-hidden title={sig}>
          {!flow &&
            (from && from.n !== name ? (
              /* a long name takes two tight lines, since a name is never cut; the row keeps its height */
              <span className="hidden min-w-0 flex-1 text-right text-2xs leading-none text-fg3 @min-[410px]:block">
                {from.n}
              </span>
            ) : (
              <span className="relative hidden h-1 min-w-0 flex-1 rounded-r1 bg-z0 @min-[410px]:block">
                <m.i
                  className="absolute inset-0 origin-left rounded-r1 bg-fg3"
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: (score ?? 0) / 100 }}
                  transition={{ duration: st ? 0 : T.travel, ease: EASE_X, delay: rise ? Math.min(i, 8) * 0.02 : 0 }}
                />
              </span>
            ))}
          <b className="num w-[22px] shrink-0 text-right text-xs font-medium leading-none text-fg max-[899px]:w-full">
            {score == null ? (
              '–'
            ) : (
              <NumberFlow
                value={wholeScore(score)}
                animated={!st}
                transformTiming={{ duration: MS.arrive, easing: EASE_CSS }}
                spinTiming={{ duration: MS.arrive, easing: EASE_CSS }}
              />
            )}
          </b>
        </span>
        {/* the row's name for a screen reader: the drawn parts above are hidden from it (a label would not contain their text) */}
        <span className="sr-only">{say}</span>
      </button>
      <FollowPin k={followKey('t', t.id)} name={name} />
    </m.div>
  )
}

const KIND_SAY = { c: 'Country', t: 'Theatre', l: 'Sea lane', s: 'Site' }
/* a country on one line, and a followed sea lane or site in the same row. Memoised: the list holds all 250. */
const PlaceLine = memo(function PlaceLine({ p, at, go, flow }: { p: PlaceRow; at: boolean; go: Go; flow: boolean }) {
  const k = followKey(p.k, p.id),
    to = keyRoute(k)!
  const lv = p.lv ?? null,
    steady = !lv || lv === 'Normal'
  const say =
    p.k === 'c'
      ? `${p.n}. Now: ${p.now ? NOW_WORD[p.now].toLowerCase() : 'nothing set'}. Standing danger: ${lv ? `${levelWord(lv)}${p.ch != null ? `, ${chanceWord(p.ch)} within 30 days` : ''}` : 'not rated'}. ${p.sc == null ? 'Signals not available' : `Signals ${wholeScore(p.sc)} of 100`}.`
      : `${p.n}. ${KIND_SAY[p.k]}.`
  return (
    <div
      data-row={k}
      className={`group relative border-b border-line/60 transition-colors duration-hover [content-visibility:auto] [contain-intrinsic-size:auto_28px] ${flow ? '' : 'min-h-7 shrink-0'} ${at ? 'bg-s2' : 'hover:bg-s2'}`}
    >
      <Lnk
        to={to}
        go={go}
        className={`relative grid h-full min-h-7 w-full ${flow ? FLOW_COLS : PLACE_COLS} items-center px-4 text-left`}
      >
        {at && <Mark on={false} />}
        <span aria-hidden className={flow ? '' : 'pl-1'}>
          <NowMark now={p.now} word={false} />
        </span>
        <span data-name className="min-w-0 text-sm font-medium leading-tight [overflow-wrap:break-word]" aria-hidden>
          {p.n}
        </span>
        <span className="whitespace-nowrap text-2xs text-fg3" aria-hidden>
          {p.k !== 'c' ? (
            KIND_SAY[p.k]
          ) : steady ? (
            <>
              {lv ? levelWord(lv) : 'Not rated'}
              {p.ch != null && <span className="num ml-1">{chanceWord(p.ch)}</span>}
            </>
          ) : (
            <LevelChip level={lv!} chance={p.ch} plain />
          )}
        </span>
        <b className="num text-right text-xs font-medium leading-none text-fg" aria-hidden>
          {p.k !== 'c' ? '' : p.sc == null ? '–' : wholeScore(p.sc)}
        </b>
        <span className="sr-only">{say}</span>
      </Lnk>
      <FollowPin k={k} name={p.n} />
    </div>
  )
})

/* ---------------------------------------------------------------- the theatre switcher */
/* With a theatre or a base open, the board narrows to a switcher beside the map: change theatre without going back to World.
   ↑ ↓ move through them all. */
export function Switcher({
  brief,
  sel,
  tab,
  go,
  keys = true,
}: {
  brief: Brief
  sel: string | null
  /* the tab the open theatre is on: the next one opens on it too, so one tab can be read down the list */
  tab?: string
  go: Go
  keys?: boolean
}) {
  const to = (id: string) => ({ v: 'theatre' as const, id, ...(tab ? { tab } : {}) })
  const rp = useReplay()
  const sorted = useBoardOrder(brief),
    leads = useLeads()
  const prefetch = usePrefetchTheatre()
  useRowKeys(
    sorted.map(t => t.id),
    keys,
    id => go(to(id)),
    sel,
    true,
  )
  /* ↑ ↓ step to the theatre above or below: have both files ready */
  useEffect(() => {
    const k = sorted.findIndex(t => t.id === sel)
    if (k < 0) return
    for (const t of [sorted[k - 1], sorted[k + 1]]) if (t) prefetch(t.id)
  }, [sel])
  return (
    <nav aria-label="Switch theatre" className="flex h-full min-h-0 flex-col">
      <ListHead up="World" onUp={() => go({ v: 'brief' })} count={`${sorted.length} theatres`} />
      {/* rows give up height before a name is cut (proposal 32), and a name on three lines makes its row taller */}
      <ul className="scroll-thin grid min-h-0 flex-1 auto-rows-[minmax(min-content,42px)] content-start overflow-y-auto pointer-coarse:auto-rows-[minmax(45px,auto)]">
        {sorted.map(t => {
          const on = sel === t.id,
            /* a newer theatre's number is its most unusual country's, as on the board */
            s = rp ? null : (t.score ?? leads[t.id]?.sc ?? null),
            wires = rp ? (rp.theatres[t.id]?.wires?.length ?? 0) : t.tellsOn,
            lv = rp ? rp.theatres[t.id]?.level : t.level
          return (
            <li key={t.id} data-row={t.id} className="min-h-8 border-b border-line">
              <button
                onClick={e => {
                  markTravel(t.id, e.currentTarget.querySelector('[data-name]'))
                  go(to(t.id))
                }}
                aria-current={on ? 'true' : undefined}
                onPointerEnter={e => {
                  if (e.pointerType === 'mouse') {
                    hoverTheatre(t.id)
                    prefetch(t.id)
                  }
                }}
                onPointerDown={() => prefetch(t.id)}
                onFocus={() => prefetch(t.id)}
                onPointerLeave={() => hoverTheatre(null)}
                className={`relative grid h-full w-full grid-cols-[12px_minmax(0,1fr)_40px_22px] items-center gap-2 px-3 py-0.5 text-left transition-colors duration-hover ${on ? 'bg-s3' : 'hover:bg-s2'}`}
              >
                {on && (
                  <m.i
                    layoutId="switcher"
                    className="absolute inset-y-0 left-0 w-[2px] bg-sel"
                    transition={{ duration: T.leave, ease: EASE }}
                    aria-hidden
                  />
                )}
                <span className="grid place-items-center">
                  <NowMark now={rp ? null : t.now} word={false} />
                </span>
                <span className="min-w-0 text-xs leading-tight">
                  <NameWith
                    name={short(t.name)}
                    nameClass={`[overflow-wrap:break-word] ${on ? 'font-medium text-fg' : 'text-fg'}`}
                    mark={
                      wires > 0 && (
                        <i
                          className="ml-2 inline-block h-1.5 w-1.5 rounded-full bg-z2 align-middle"
                          title={`${wires} ${wires === 1 ? 'tripwire' : 'tripwires'}`}
                        />
                      )
                    }
                  />
                  {(lv ? lv !== 'Normal' : !rp && membersTop(t.memberLevels)) && <Gap />}
                  {lv && lv !== 'Normal' && (
                    <span className="inline-block text-2xs font-medium" style={{ color: levelVar(lv) }}>
                      {rp ? dayWord(lv, rp.day, brief.warningSince) : theatreWord(t)}
                    </span>
                  )}
                  {!rp && !lv && membersTop(t.memberLevels) && (
                    <span className="inline-block text-2xs text-fg2">{membersSay(t.memberLevels)}</span>
                  )}
                </span>
                <span className="relative h-1 rounded-r1 bg-z0" aria-hidden>
                  {s != null && (
                    <i
                      className="absolute inset-y-0 left-0 rounded-r1 bg-fg2"
                      style={{ width: `${Math.max(2, Math.min(100, s))}%` }}
                    />
                  )}
                  {!rp && !t.levelFrom && <i className="absolute -inset-y-1 left-1/2 w-px bg-fg3" />}
                </span>
                <span className="num text-right text-2xs text-fg2">{s == null ? '–' : wholeScore(s)}</span>
              </button>
            </li>
          )
        })}
      </ul>
      {/* the keys step through theatres, so the hint shows only where one is open */}
      {keys && (
        <div className="flex h-9 shrink-0 items-center border-t border-line px-3 pointer-coarse:hidden">
          <Keys items={[[['↑', '↓'], 'switch theatre']]} />
        </div>
      )}
    </nav>
  )
}
