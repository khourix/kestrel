import { memo, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { m } from 'motion/react'
import {
  short,
  boardTheatres,
  dayWord,
  theatreWord,
  warnChance,
  warnWhy,
  levelSay,
  levelWord,
  chanceWord,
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
import {
  attacksLine,
  byStatus,
  COUNTRY_ORDER,
  findsPlace,
  HIGH,
  isTall,
  stateOf,
  timesUsual,
  timesWord,
  type CountryOrder,
  type Order,
} from '../data/list'
import { usePrefs } from '../app/settings'
import { Tabs, Explain, NowMark, hoverTheatre, useHoveredTheatre, Lnk } from '../components/ui'
import { MonthsSpark } from '../components/months'
import { VList } from '../components/vlist'
import { Bookmark, CircleHelp } from 'lucide-react'
import { followKey, keyRoute, parseKey, useFollow } from '../app/follow'
import { useReplay, type DayTheatre } from '../app/replay'
import { ListHead } from '../components/listpanel'
import { HideButton } from '../components/panelbar'
import { countryOf } from '../app/pairs'
import { Keys, markTravel, EASE, T } from '../components/pane'
import { EASE_X } from '../app/motion'
import { still } from './watch'

/* World's list: every theatre, or every country, behind two tabs. A theatre's row reads from now to next: what is happening there, the
   attacks of the last 18 months, the last four weeks against the usual four, and the early warning for the next four weeks. The rows
   that say most (Flaring up, Warning) are taller and give the two counts under the name. A country's row gives its standing danger and
   how unusual its signals are today. A name never wraps and is never cut: the widths below leave room for the longest at every window
   width, and scripts/smoke.mjs checks it. */

type Go = (r: Route, replace?: boolean) => void
const RANK: Record<string, number> = { Normal: 0, Watch: 1, Elevated: 2, Critical: 3 }

/* ---------------------------------------------------------------- the theatres in order */
/* the theatres in the list's order (data/list.ts). A replayed day's is by that day's level, then its lit tripwires. */
export function useBoardOrder(brief: Brief) {
  const rp = useReplay()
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
    return boardTheatres(brief).sort(byStatus)
  }, [brief, rp])
}
/* ↑ ↓ move a highlight through the rows, Enter opens it (the board); on a theatre, ↑ ↓ switch to the next theatre (the switcher) */
function useRowKeys(
  ids: string[],
  on: boolean,
  open: (id: string, step?: boolean) => void,
  cur: string | null,
  live = false,
) {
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
        document.querySelector('[aria-modal="true"]') ||
        /* inside the open page the arrows scroll it. Its title is not inside: the focus lands there by itself as the page opens
           (place/shell.tsx), and the arrows go on through the list */
        (live && (e.target as HTMLElement)?.closest?.('[data-panel="detail"]:not(:has(h1:focus))'))
      )
        return
      const { ids, at, cur, open } = r.current,
        from = ids.indexOf((live ? cur : at) ?? cur ?? '')
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault()
        const i = from < 0 ? 0 : Math.max(0, Math.min(ids.length - 1, from + (e.key === 'ArrowDown' ? 1 : -1)))
        if (live) open(ids[i], true)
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
export type List = 'theatres' | 'countries'
/* the tabs over World's list. The order of the theatres sits beside them; the countries have theirs in a row of its own, with the
   field that finds one. Last comes the button that closes the panel, on a laptop. */
export function WorldTabs({
  brief,
  value,
  onChange,
  order,
  setOrder,
  counts = true,
}: {
  brief: Brief
  value: List
  onChange: (v: List) => void
  order: Order
  setOrder: (o: Order) => void
  /* how many of each, where the row has room for the numbers */
  counts?: boolean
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
          ['theatres', 'Theatres', counts ? n : undefined] as const,
          ['countries', 'Countries', counts ? countries : undefined] as const,
        ]}
      />
      <span className="flex shrink-0 items-center gap-1">
        {value === 'theatres' && (
          <Tabs
            variant="seg"
            size="sm"
            label="Order of the theatres"
            value={order}
            onChange={setOrder}
            tabs={[
              ['status', 'Status'],
              ['region', 'Region'],
            ]}
          />
        )}
        <HideButton className="-mr-2" />
      </span>
    </div>
  )
}

const COUNTRY_PHONE = 25 /* a phone lists this many countries in World's page; Places has them all */

/* The open list. On a laptop the rows share the height there is, so all the theatres fit one screen; the page itself never scrolls,
   the list does when the window is short. On a phone (flow) every row is 54 px, in the page's own scroll. */
export function Board({
  brief,
  sel,
  open,
  go,
  list,
  setList,
  order,
  by,
  setBy,
  find,
  setFind,
  keys = true,
  flow = false,
}: {
  brief: Brief
  sel: string | null
  /* the page beside the list, where there is one: its row is marked, and ↑ ↓ step from it to the place above or below */
  open?: Route
  go: Go
  list: List
  setList: (l: List) => void
  order: Order
  by: CountryOrder
  setBy: (o: CountryOrder) => void
  /* what is typed in Find a country */
  find: string
  setFind: (q: string) => void
  keys?: boolean
  flow?: boolean
}) {
  const first = useRef(true)
  useEffect(() => {
    first.current = false
  }, [])
  /* the foot's "Most unusual": the countries, in that order */
  const more = () => {
    setBy('unusual')
    setFind('')
    setList('countries')
  }
  const rp = useReplay()
  const { keys: followed } = useFollow()
  const places = usePlaces().data?.places
  const sorted = useBoardOrder(brief)
  /* a region's watched theatres and its newer ones, in the list's order */
  const regions = brief.regions
    .map(r => ({ ...r, rows: sorted.filter(t => t.region === r.id || r.theatres.includes(t.id)) }))
    .filter(r => r.rows.length)
  const countries = useMemo(
    () => (places ?? []).filter(p => p.k === 'c' && findsPlace(p, find)).sort(COUNTRY_ORDER[by]),
    [places, by, find],
  )
  const shown = flow ? countries.slice(0, COUNTRY_PHONE) : countries
  /* a followed theatre or country has a bookmark in its own row; a followed sea lane or site has no row here, so it gets one */
  const kept = rp
    ? []
    : followed
        .map(k => parseKey(k))
        .filter(k => k.k === 'l' || k.k === 's')
        .flatMap(k => places?.find(p => p.k === k.k && p.id === k.id) ?? [])
  const ids =
    list === 'countries'
      ? shown.map(c => followKey('c', c.id))
      : [
          ...(order === 'status' ? sorted : regions.flatMap(r => r.rows)).map(t => t.id),
          ...kept.map(p => followKey(p.k, p.id)),
        ]
  /* the rows the open page answers to: a country and the theatre it shares its page with are one page */
  const here = new Set<string>()
  if (open?.v === 'theatre') {
    here.add(open.id)
    const c = countryOf(open.id)
    if (c) here.add(followKey('c', c))
  } else if (open?.v === 'country' || open?.v === 'lane' || open?.v === 'site')
    here.add(followKey(open.v === 'country' ? 'c' : open.v === 'lane' ? 'l' : 's', open.id))
  const cur = ids.find(id => here.has(id)) ?? null,
    live = here.size > 0
  const at = useRowKeys(
    ids,
    keys && (!live || !!cur),
    (id, step) => {
      const to = keyRoute(id)
      if (to) go(to, step)
    },
    live ? cur : sel,
    live,
  )
  /* the open row is on the screen, and the files of the places above and below it are ready for ↑ ↓ */
  const prefetch = usePrefetchTheatre()
  useEffect(() => {
    if (!cur) return
    const row = document.querySelector<HTMLElement>(`[data-list] [data-row="${cur}"]`)
    if (row?.closest('[data-panel]')) row.scrollIntoView({ block: 'nearest' })
    if (list !== 'theatres') return
    const k = ids.indexOf(cur)
    for (const id of [ids[k - 1], ids[k + 1]]) if (id && !id.includes(':')) prefetch(id)
  }, [cur, list])
  const row = (t: BriefTheatre, i: number, all: BriefTheatre[]) => (
    <BoardRow
      key={t.id}
      t={t}
      i={i}
      rise={first.current}
      on={sel === t.id}
      at={!live && at === t.id}
      go={go}
      flow={flow}
      day={rp ? rp.theatres[t.id] : null}
      dayIs={rp ? (l: string) => dayWord(l, rp.day, brief.warningSince) : undefined}
      parts={
        order === 'status' &&
        i < all.length - 1 &&
        (rp ? rp.theatres[all[i + 1].id].level !== rp.theatres[t.id].level : stateOf(all[i + 1]) !== stateOf(t))
      }
    />
  )
  const place = (p: PlaceRow) => (
    <PlaceLine
      key={p.k + p.id}
      p={p}
      by={by}
      on={here.has(followKey(p.k, p.id))}
      at={!live && at === followKey(p.k, p.id)}
      go={go}
      flow={flow}
    />
  )
  const head = (t: string) => (
    <div className="shrink-0 px-4 pb-1 pt-2 text-2xs font-medium text-fg2 @max-[397px]:px-3">{t}</div>
  )
  const none = !places ? (
    <p className="px-4 py-3 text-xs text-fg3">Loading the countries.</p>
  ) : (
    !countries.length && <p className="px-4 py-3 text-xs text-fg3">No country by that name.</p>
  )
  if (list === 'countries')
    return (
      <section aria-label="Countries" className={`@container flex flex-col ${flow ? 'ww-tall' : 'min-h-0 flex-1'}`}>
        <div className="flex shrink-0 items-center gap-2 px-4 py-2 @max-[397px]:px-3">
          <Tabs
            variant="seg"
            size="sm"
            label="Order of the countries"
            value={by}
            onChange={setBy}
            tabs={[
              ['danger', 'Danger'],
              ['unusual', 'Unusual'],
              ['name', 'Name'],
            ]}
          />
          <input
            type="search"
            value={find}
            onChange={e => setFind(e.target.value)}
            aria-label="Find a country"
            placeholder="Find a country"
            className="h-7 min-w-0 flex-1 rounded-r2 border border-edge bg-s1 px-2 text-xs text-fg placeholder:text-fg3 max-[899px]:h-11"
          />
        </div>
        <Heads cols={flow ? PLACE_FLOW : PLACE_COLS}>
          <span />
          <span>Country</span>
          <span
            className={`text-right ${flow && by === 'unusual' ? NARROW_OFF : ''}`}
            title="Standing danger: the chance of a serious escalation within 30 days, from the past record."
          >
            Danger
          </span>
          <span
            className={`text-right ${flow && by !== 'unusual' ? NARROW_OFF : ''}`}
            title="How unusual today's signals are, 0 to 100, against the country's own past. It is not a chance of war."
          >
            Unusual
          </span>
        </Heads>
        <div data-list="countries" className={flow ? '' : 'flex min-h-0 flex-1 flex-col'}>
          {none ||
            (flow ? (
              shown.map(place)
            ) : (
              <VList
                items={shown}
                rowH={28}
                phone={false}
                label="Countries"
                row={place}
                keyOf={p => p.id}
                measure
                at={live ? (cur ? ids.indexOf(cur) : undefined) : at ? ids.indexOf(at) : undefined}
              />
            ))}
          {rp && (
            <p className="shrink-0 px-4 py-2 text-2xs leading-normal text-fg3">
              Countries are not kept per day: these are today's.
            </p>
          )}
        </div>
        <Foot list={list} countries={places?.filter(p => p.k === 'c')} go={go} flow={flow} more={more} />
      </section>
    )
  return (
    <section aria-label="Theatres" className={`@container flex flex-col ${flow ? 'ww-tall' : 'min-h-0 flex-1'}`}>
      {/* the column heads, on the rows' own grid, so each head sits over its column */}
      {!flow && (
        <Heads cols={BOARD_COLS}>
          <span />
          <span>Theatre</span>
          <span
            className={rp ? 'invisible' : '@max-[381px]:invisible'}
            title="Attacks each month, the last 18 months. Each theatre is on its own scale."
          >
            Trend
          </span>
          <span
            className={rp ? 'invisible' : 'flex justify-end'}
            title="Attacks in the last four weeks counted, over the usual four weeks. 2× is twice the usual."
          >
            × usual
          </span>
          <span title="The early warning: the chance of a jump in attacks in the next four weeks.">
            {rp ? 'That day' : 'Next 4 weeks'}
          </span>
        </Heads>
      )}
      <div
        className={flow ? '' : 'scroll-thin flex min-h-0 flex-1 flex-col overflow-y-auto overflow-x-hidden'}
        data-list="theatres"
      >
        {order === 'status'
          ? sorted.map(row)
          : regions.map(r => (
              <div key={r.id} role="group" aria-label={r.name} className="contents">
                {head(r.name)}
                {r.rows.map(row)}
              </div>
            ))}
        {kept.length > 0 && (
          <div role="group" aria-label="Sea lanes and sites you follow" data-following className="shrink-0">
            {head('Sea lanes and sites you follow')}
            {kept.map(place)}
          </div>
        )}
        {rp && (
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
            The attacks against their usual are not kept per day.
          </p>
        )}
      </div>
      <Foot list={list} countries={places?.filter(p => p.k === 'c')} go={go} flow={flow} more={more} />
    </section>
  )
}

/* the heads over the columns, hidden from a screen reader: each row says its own facts in full */
const Heads = ({ cols, children }: { cols: string; children: ReactNode }) => (
  <div
    aria-hidden
    className={`grid h-5 shrink-0 items-center whitespace-nowrap text-2xs leading-none text-fg3 ${cols}`}
  >
    {children}
  </div>
)

/* under both lists: the three countries whose signals are most unusual today, which no theatre's row says. A phone lists only the
   first countries, so there the foot leads to all of them. */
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
  const box = `flex shrink-0 items-center gap-x-3 border-t border-line px-4 text-2xs @max-[397px]:px-3 ${flow ? 'flex-wrap py-1' : 'h-7'}`
  const link = 'tap lnk inline-flex min-h-6 shrink-0 items-center text-fg2 max-[899px]:min-h-11'
  if (list === 'countries' && flow)
    return (
      <div className={box}>
        <Lnk to={{ v: 'places', q: { kind: 'country' } }} go={go} className={link}>
          {`All ${countries?.length ?? ''} countries, with filters`}
        </Lnk>
      </div>
    )
  return (
    <div className={box} data-unusual>
      {!rp && top.length > 0 && (
        <>
          <button
            onClick={more}
            title="How unusual a country's signals are today, 0 to 100, against its own past. Opens them all, most unusual first."
            className={link}
          >
            Most unusual
          </button>
          {top.slice(0, 3).map((c, i) => (
            <Lnk
              key={c.id}
              to={{ v: 'country', id: c.id }}
              go={go}
              className={`tap lnk min-h-6 min-w-0 items-center gap-1 text-fg max-[899px]:min-h-11 inline-flex ${i === 2 && !flow ? '@max-[381px]:hidden' : ''}`}
            >
              <span className="truncate">{c.s ?? c.n}</span>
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

/* The columns. The heads and every row share them, so they line up, and each step down in width takes from the figures what the names
   need. A theatre: its sign, the name, the trend, the attacks over their usual, the next four weeks. A country: its sign, the name, the
   standing danger, how unusual today is. FLOW: the same in a phone's page, where the row has no × usual (the line under the name says
   it) and, in the narrowest, no trend; a country shows the one figure the list is sorted by, so that its name stays whole. */
const PAD = 'gap-x-2 px-4 @max-[397px]:px-3'
export const BOARD_COLS = `${PAD} grid-cols-[12px_minmax(0,1fr)_44px_40px_90px] @max-[397px]:grid-cols-[12px_minmax(0,1fr)_35px_36px_86px] @max-[381px]:grid-cols-[12px_minmax(0,1fr)_28px_34px_84px]`
const FLOW_COLS =
  'gap-x-3 px-4 grid-cols-[12px_minmax(0,1fr)_48px_96px] @max-[430px]:gap-x-2 @max-[430px]:grid-cols-[12px_minmax(0,1fr)_36px_90px] @max-[390px]:grid-cols-[12px_minmax(0,1fr)_88px]'
const PLACE_COLS = `${PAD} grid-cols-[12px_minmax(0,1fr)_92px_78px] @max-[397px]:grid-cols-[12px_minmax(0,1fr)_84px_70px]`
const PLACE_FLOW =
  'gap-x-3 px-4 grid-cols-[12px_minmax(0,1fr)_88px_76px] @max-[560px]:grid-cols-[12px_minmax(0,1fr)_84px]'
/* the narrowest list has room for 14 of the 18 months at a whole pixel each: the oldest four go */
const TREND_FIT = '@max-[381px]:[&>:nth-last-child(n+15)]:hidden'
const NARROW_OFF = '@max-[560px]:hidden'

/* the follow mark, shown over the start of a row on hover or focus; it takes no column, so no name is shortened for it */
function FollowMark({ k, name }: { k: string; name: string }) {
  const { has, toggle } = useFollow()
  const on = has(k)
  return (
    <button
      onClick={() => toggle(k, name)}
      data-follow={k.replace(/^t:/, '')}
      aria-pressed={on}
      aria-label={on ? `Following ${name}, press to stop` : `Follow ${name}`}
      title={on ? `Following ${name}. Press to stop.` : `Follow ${name}: be told when it changes, or start on it`}
      className={`tap absolute left-0 top-0 grid h-full w-4 place-items-center opacity-0 transition-opacity duration-hover focus-visible:opacity-100 group-hover:opacity-100 pointer-coarse:hidden @max-[397px]:w-3 ${on ? 'text-fg' : 'text-fg3 hover:text-fg'}`}
    >
      <Bookmark size={10} strokeWidth={on ? 2.2 : 1.7} fill={on ? 'currentColor' : 'none'} aria-hidden />
    </button>
  )
}
/* beside a followed place's name */
const Followed = () => (
  <Bookmark size={11} fill="currentColor" aria-hidden className="shrink-0 text-fg2" data-followed />
)
const Mark = ({ on }: { on: boolean }) => (
  <i className={`absolute inset-y-0.5 left-0 rounded-r-r1 ${on ? 'w-[3px] bg-sel' : 'w-[2px] bg-fg3'}`} aria-hidden />
)
/* the line under a row starts at the name; a stronger one across the whole width parts one state from the next */
const Rule = ({ parts, flow }: { parts?: boolean; flow?: boolean }) => (
  <i
    aria-hidden
    data-rule={parts ? 'state' : 'row'}
    className={`pointer-events-none absolute bottom-0 h-px ${parts ? 'inset-x-0 bg-line2' : `right-4 bg-line/70 ${flow ? 'left-10 @max-[430px]:left-9' : 'left-9 @max-[397px]:left-8 @max-[397px]:right-3'}`}`}
  />
)

/* A theatre's row. Replaying (day), the state and the tripwire count are that day's; the trend and the attacks against their usual are
   not kept per day, so they stay empty. When a new run changes what the row says, the row washes once in ivory. Rows slide to a new
   rank. */
export function BoardRow({
  t,
  i,
  rise,
  on,
  at,
  go,
  day,
  flow = false,
  parts = false,
  dayIs = levelWord,
}: {
  t: BriefTheatre
  i: number
  rise: boolean
  on: boolean
  at: boolean
  go: Go
  day: DayTheatre | null
  flow?: boolean
  /* the last row of its state */
  parts?: boolean
  /* a past day's level in the words of that day */
  dayIs?: (l: string) => string
}) {
  const prefetch = usePrefetchTheatre()
  const lit = useHoveredTheatre() === t.id
  const { prefs } = usePrefs()
  const followed = useFollow().has(followKey('t', t.id))
  const st = still(prefs.motion)
  const name = short(t.name)
  const level = day ? day.level : t.level,
    wires = day ? (day.wires?.length ?? 0) : t.tellsOn
  const w = day ? null : t.warning,
    why = w && w.state !== 'steady' ? warnWhy(w) : null
  const word = level ? (day ? dayIs(level) : theatreWord(t)) : day ? 'not kept' : 'no level'
  const steady = !level || level === 'Normal'
  const chance = warnChance(w) ?? (!day && t.levelFrom === 'chance' && t.rollup != null ? chanceWord(t.rollup) : null)
  const times = timesWord(w),
    line = attacksLine(w)
  const tall = !day && !flow && isTall(stateOf(t))
  /* a new run that changed the state or the figures: wash the row once (1.8 s), never on first paint */
  const now = day ? null : `${word} ${chance} ${times}`,
    prev = useRef(now),
    [wash, setWash] = useState(0)
  useEffect(() => {
    if (prev.current !== now && prev.current != null && now != null) setWash(k => k + 1)
    prev.current = now
  }, [now])
  const lvSay = !day ? levelSay(t) : level ? dayIs(level).toLowerCase() : 'none for this day'
  const say = [
    `${t.name}.`,
    `Now: ${t.now && !day ? NOW_WORD[t.now].toLowerCase() : 'nothing set'}.`,
    `${day ? 'That day' : 'Next four weeks'}: ${lvSay}.`,
    why && `${why}.`,
    line && `${line}, in the last four weeks counted.`,
    day && !day.wires && 'Tripwires not kept for this day.',
    wires > 0 &&
      `${wires} ${wires === 1 ? 'tripwire' : 'tripwires'} ${day ? "lit at that day's run" : 'fired this week'}.`,
    followed && 'You follow this.',
  ]
    .filter(Boolean)
    .join(' ')
  return (
    <m.div
      layout={st ? false : 'position'}
      transition={{ layout: { duration: T.travel, ease: EASE_X } }}
      data-row={t.id}
      data-tall={tall || undefined}
      className={`group relative transition-colors duration-hover ${flow ? '' : `shrink-0 grow pointer-coarse:max-h-none ${tall ? 'max-h-[50px]' : 'max-h-[33px]'}`} ${on ? 'bg-s3' : lit || at ? 'bg-s2' : 'hover:bg-s2'} ${rise ? 'rise' : ''}`}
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
        className={`relative grid h-full w-full items-center text-left ${flow ? FLOW_COLS : `${BOARD_COLS} ${tall ? 'min-h-[34px]' : 'min-h-6'}`}`}
      >
        {(on || at) && <Mark on={on} />}
        <span aria-hidden>
          <NowMark now={day ? null : t.now} word={false} />
        </span>
        <span className="grid min-w-0" aria-hidden>
          <span
            data-name-line
            className={`flex min-w-0 items-center gap-2 whitespace-nowrap leading-tight ${flow ? 'text-sm' : 'text-xs'}`}
          >
            <span data-name>{name}</span>
            {followed && <Followed />}
            {wires > 0 && (
              <span className="num inline-flex shrink-0 items-center gap-1 text-2xs leading-none text-z2t">
                <i className="h-1.5 w-1.5 rounded-full bg-z2" />
                {wires}
              </span>
            )}
          </span>
          {(tall || (flow && !day)) && line && (
            <span data-count className="num whitespace-nowrap text-2xs leading-tight text-fg3">
              {line}
            </span>
          )}
        </span>
        <MonthsSpark
          months={day ? undefined : t.months}
          color={steady ? undefined : levelVar(level!)}
          className={flow ? 'h-6 @max-[390px]:hidden' : `${tall ? 'h-[26px]' : 'h-[15px]'} ${TREND_FIT}`}
        />
        {!flow && (
          <span
            aria-hidden
            data-times
            className={`num text-right text-xs ${(timesUsual(w) ?? 0) >= HIGH || times === 'new' ? 'font-medium text-fg' : 'text-fg2'}`}
          >
            {day ? '' : times}
          </span>
        )}
        <span
          aria-hidden
          data-next
          className="flex items-baseline justify-between gap-1 whitespace-nowrap text-xs"
          style={{ color: levelVar(level) }}
        >
          <span>{word[0].toUpperCase() + word.slice(1)}</span>
          {chance && !steady && <span className="num">{chance}</span>}
        </span>
        {/* the row's name for a screen reader: the drawn parts above are hidden from it (a label would not contain their text) */}
        <span className="sr-only">{say}</span>
      </button>
      <Rule parts={parts} flow={flow} />
      <FollowMark k={followKey('t', t.id)} name={name} />
    </m.div>
  )
}

const KIND_SAY = { c: 'Country', t: 'Theatre', l: 'Sea lane', s: 'Site' }
const DANGER_FULL = 0.3 /* the chance that fills the danger bar: few countries are ever above it */
const UNUSUAL = 60 /* from here on the bar turns to ink */
/* a figure on a small bar, on the row's right edge */
const Meter = ({ share, fill, children }: { share: number; fill: string; children: ReactNode }) => (
  <>
    <span className="h-1 overflow-hidden rounded-full bg-z0">
      <i className={`block h-full rounded-full ${fill}`} style={{ width: `${Math.min(100, share * 100)}%` }} />
    </span>
    <span className="num text-right text-xs text-fg2">{children}</span>
  </>
)
/* a country's row, and a followed sea lane or site in the same shape. Memoised: the list holds all 250. */
export const PlaceLine = memo(function PlaceLine({
  p,
  by,
  on,
  at,
  go,
  flow,
}: {
  p: PlaceRow
  by: CountryOrder
  on: boolean
  at: boolean
  go: Go
  flow: boolean
}) {
  const k = followKey(p.k, p.id),
    to = keyRoute(k)!,
    country = p.k === 'c',
    lv = p.lv ?? null
  const followed = useFollow().has(k)
  const say = country
    ? `${p.n}. Now: ${p.now ? NOW_WORD[p.now].toLowerCase() : 'nothing set'}. Standing danger: ${lv ? `${levelWord(lv)}${p.ch != null ? `, ${chanceWord(p.ch)} within 30 days` : ''}` : 'not rated'}. ${p.sc == null ? 'Signals not available' : `Signals ${wholeScore(p.sc)} of 100`}.${followed ? ' You follow this.' : ''}`
    : `${p.n}. ${KIND_SAY[p.k]}.`
  const meter = 'grid grid-cols-[minmax(0,1fr)_38px] items-center gap-1'
  return (
    <div
      data-row={k}
      className={`group relative transition-colors duration-hover ${on ? 'bg-s3' : at ? 'bg-s2' : 'hover:bg-s2'}`}
      title={p.s ? p.n : undefined}
    >
      <Lnk
        to={to}
        go={go}
        current={on}
        className={`relative grid min-h-7 w-full items-center pointer-coarse:min-h-11 ${flow ? PLACE_FLOW : country ? PLACE_COLS : `${PAD} grid-cols-[12px_minmax(0,1fr)_max-content]`}`}
      >
        {(on || at) && <Mark on={on} />}
        <span aria-hidden>
          <NowMark now={p.now} word={false} />
        </span>
        <span
          data-name-line
          aria-hidden
          className={`flex min-w-0 items-center gap-2 leading-tight ${country ? 'whitespace-nowrap' : ''} ${flow ? 'text-sm' : 'text-xs'}`}
        >
          <span data-name>{p.s ?? p.n}</span>
          {followed && country && <Followed />}
        </span>
        {country ? (
          <>
            <span aria-hidden className={`${meter} ${flow && by === 'unusual' ? NARROW_OFF : ''}`}>
              <Meter share={(p.ch ?? 0) / DANGER_FULL} fill="bg-risk">
                {p.ch == null ? '–' : chanceWord(p.ch)}
              </Meter>
            </span>
            <span aria-hidden className={`${meter} ${flow && by !== 'unusual' ? NARROW_OFF : ''}`}>
              <Meter share={(p.sc ?? 0) / 100} fill={(p.sc ?? 0) >= UNUSUAL ? 'bg-fg' : 'bg-edge'}>
                {p.sc == null ? '–' : wholeScore(p.sc)}
              </Meter>
            </span>
          </>
        ) : (
          <span aria-hidden className="whitespace-nowrap text-right text-2xs text-fg3">
            {KIND_SAY[p.k]}
          </span>
        )}
        <span className="sr-only">{say}</span>
      </Lnk>
      <Rule flow={flow} />
      <FollowMark k={k} name={p.n} />
    </div>
  )
})

/* ---------------------------------------------------------------- the theatre switcher */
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
/* the space before a level: its own box, so a level that wraps to a second line starts under the name */
const Gap = () => <i aria-hidden className="inline-block w-2" />

/* A newer theatre has no signals number of its own yet: its most unusual country stands in for it. */
function useLeads() {
  const places = usePlaces().data?.places
  return useMemo(() => {
    const m: Record<string, PlaceRow> = {}
    for (const p of places ?? [])
      if (p.k === 'c' && p.sc != null) for (const id of p.in ?? []) if (!m[id] || p.sc > (m[id].sc ?? -1)) m[id] = p
    return m
  }, [places])
}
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
            /* a newer theatre's number is its most unusual country's */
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
