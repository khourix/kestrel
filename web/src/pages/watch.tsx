import {
  Fragment,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
  type KeyboardEvent,
  type PointerEvent,
} from 'react'
import {
  short,
  byLevel,
  boardTheatres,
  shortDate,
  parseGen,
  type Brief,
  type BriefTheatre,
  type FeedItem,
  type Route,
  type WarnState,
  wholeScore,
} from '../data/data'
import { byStatus, stateOf } from '../data/list'
import { usePrefs, fmtTime } from '../app/settings'
import { type Since } from '../app/since'
import { Lnk } from '../components/ui'
import { ChartTable } from '../components/charttable'
import { X, ChevronLeft, ChevronRight, PanelBottomClose, PanelBottomOpen, Play, Pause } from 'lucide-react'
import { useReplay, isWave, type Replay } from '../app/replay'

/* World: the dispatch, the theatre board, what changed, and the 30-day timeline under the map. Everything here is written
   from brief.json in the browser. The list of theatres and countries is board.tsx.
   One screen: all 25 theatres, What changed one day at a time (proposal 2). */

type Go = (r: Route) => void
const RANK: Record<string, number> = { Normal: 0, Watch: 1, Elevated: 2, Critical: 3 }
const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve']
const word = (n: number, cap = false) => {
  const w = WORDS[n] ?? String(n)
  return cap ? w[0].toUpperCase() + w.slice(1) : w
}
const byScore = (a: BriefTheatre, b: BriefTheatre) => (b.score ?? -1) - (a.score ?? -1)
/* theatres at Watch or above, highest level first; and the quiet theatre with the highest reading */
const above = (b: Brief) => b.theatres.filter(t => t.level && t.level !== 'Normal').sort(byLevel)
const closest = (b: Brief) => b.theatres.filter(t => t.level === 'Normal' && t.score != null).sort(byScore)[0]
/* the line sets a theatre's level while the model is off, or while the model passes but holds this sub-theatre (it then gives
   it no chance, so no standing risk); never once the level is its countries' (levelFrom) */
const lineSets = (b: Brief, t: BriefTheatre) => !t.levelFrom && (!b.model.active || t.standingRisk == null)
/* levels are the countries' chances of escalation, not lines on the reading (theatrelife.roll_theatres) */
export const byChance = (b: Brief) => b.theatres.some(t => t.levelFrom)
/* levels are early warnings (kestrel/warning.py) */
export const byWarning = (b: Brief) => b.theatres.some(t => t.levelFrom === 'warning')
const underLine = (b: Brief, t?: BriefTheatre) => !!t && lineSets(b, t) && t.score! < 50
const utcDay = (d: Date) => d.toISOString().slice(0, 10)
export const still = (m: string) => m === 'reduced' || matchMedia('(prefers-reduced-motion: reduce)').matches

/* ---------------------------------------------------------------- the top bar's status sentence */
export function Status({ brief }: { brief: Brief }) {
  const rp = useReplay()
  if (rp) return <ReplayStatus brief={brief} rp={rp} />
  /* World says the state of the theatres once, in the dispatch headline (audit U2): the header strip carries only the time and
     freshness (the data-health readout beside it), and the board's title only "Theatres" */
  return null
}

/* ---------------------------------------------------------------- the dispatch card */
/* full: with the week's tripwires (the Wall's sentence); the dispatch on World leaves them to its first figure */
/* "24 countries read Critical, about as many as usual." (share._countries_say says it the same way) */
function countriesSay(c: NonNullable<Brief['countries']>): string {
  const n = c.now.Critical,
    u = c.usual!.Critical
  const head = `${word(n, true)} ${n === 1 ? 'country reads' : 'countries read'} Critical`
  return n >= u.low && n <= u.high
    ? `${head}, about as many as usual.`
    : `${head}, ${n > u.high ? 'more' : 'fewer'} than the usual ${u.median}.`
}
/* the newest attacks on ships, when they are from today or yesterday: "Ships were attacked in the Strait of Hormuz today." */
function attacksSay(brief: Brief): ReactNode {
  const today = brief.generated.slice(0, 10),
    yest = utcDay(new Date(Date.parse(today + 'T12:00Z') - 864e5))
  const at = brief.feed.filter(f => f.kind === 'attack' && f.date.slice(0, 10) >= yest)
  const day = at.map(f => f.date.slice(0, 10)).sort()[at.length - 1]
  const where = [...new Set(at.filter(f => f.date.slice(0, 10) === day).map(f => f.where || ''))].filter(Boolean)
  if (!where.length) return null
  const the = where.map(w =>
    /^(Strait|Gulf|Red|Black|Persian|Arabian|Baltic|South|Caribbean|Taiwan|Suez|Panama)/.test(w) ? `the ${w}` : w,
  )
  return (
    <>
      Ships were attacked in{' '}
      <em>{the.length === 1 ? the[0] : `${the.slice(0, -1).join(', ')} and ${the[the.length - 1]}`}</em>{' '}
      {day === today ? 'today' : 'yesterday'}.{' '}
    </>
  )
}
/* "Yemen and Mozambique are flaring up. A warning is on for Iran.", on the wall (share.warnings_say says it the same way) */
function warningsSay(brief: Brief): ReactNode {
  const all = boardTheatres(brief).sort(byLevel)
  const names = (st: string) => all.filter(t => t.warning?.state === st).map(t => short(t.name))
  const some = (xs: string[]) => {
    const show = xs.length <= 3 ? xs : [...xs.slice(0, 2), `${word(xs.length - 2)} more`]
    return show.map((x, i) => (
      <span key={x}>
        {i > 0 && (i === show.length - 1 ? ' and ' : ', ')}
        {i === 2 && xs.length > 3 ? x : <em>{x}</em>}
      </span>
    ))
  }
  const on = names('warning'),
    hot = names('flaring')
  return (
    <>
      {hot.length > 0 && (
        <>
          {some(hot)} {hot.length === 1 ? 'is' : 'are'} flaring up.{' '}
        </>
      )}
      {on.length ? (
        <>
          {on.length === 1 ? 'A warning is' : 'Warnings are'} on for {some(on)}.{' '}
        </>
      ) : hot.length ? (
        'No other theatre has a warning on. '
      ) : (
        'No theatre has a warning on. '
      )}
    </>
  )
}
export function sentence(brief: Brief, full = true): ReactNode {
  const up = above(brief),
    near = closest(brief)
  const most = [...brief.theatres].sort((a, b) => b.tellsOn - a.tellsOn)[0],
    n = brief.counts.tells
  const warned = byWarning(brief)
  const counted = brief.countries?.usual ? brief.countries : null
  const lead = warned ? (
    <>
      {warningsSay(brief)}
      {attacksSay(brief)}
    </>
  ) : counted ? (
    <>
      {attacksSay(brief)}
      {countriesSay(counted)}{' '}
    </>
  ) : !up.length ? (
    <>Every theatre reads steady. </>
  ) : up.length === 1 ? (
    <>
      <em>{short(up[0].name)}</em> is at {up[0].level}; every other theatre reads steady.{' '}
    </>
  ) : (
    <>
      {word(up.length, true)} theatres are at Watch or above, led by <em>{short(up[0].name)}</em> at {up[0].level}.{' '}
    </>
  )
  const gap =
    warned || counted || !near ? null : underLine(brief, near) ? (
      <>
        {up.length ? 'Of the rest, ' : ''}
        <em>{short(near.name)}</em> comes closest to Watch, at {wholeScore(near.score!)} against a line of 50.{' '}
      </>
    ) : (
      <>
        {up.length ? 'Of the rest, ' : ''}
        <em>{short(near.name)}</em> has the most unusual signals, at {wholeScore(near.score!)} of 100.{' '}
      </>
    )
  if (!full)
    return (
      <>
        {lead}
        {gap}
      </>
    )
  const wires = !n
    ? 'No tripwire fired this week.'
    : n === 1
      ? `One tripwire fired this week, on ${short(most.name)}.`
      : `${word(n, true)} tripwires fired this week, ${most.tellsOn === n ? (n === 2 ? 'both' : 'all of them') : `${word(most.tellsOn)} of them`} on ${short(most.name)}.`
  return (
    <>
      {lead}
      {gap}
      {wires}
    </>
  )
}

/* The headline: every theatre that is flaring up and every one with a warning, in the list's order, each name a link to its page. A
   name keeps on one line with the comma or the full stop after it. */
function Headline({ brief, go }: { brief: Brief; go: Go }) {
  if (!byWarning(brief)) return sentence(brief, false)
  const all = boardTheatres(brief).sort(byStatus)
  const say = (state: WarnState, end = '') =>
    all
      .filter(t => stateOf(t) === state)
      .map((t, i, xs) => (
        <Fragment key={t.id}>
          {i > 0 && (i === xs.length - 1 ? ' and ' : ' ')}
          <Lnk to={{ v: 'theatre', id: t.id }} go={go} className="lnk whitespace-nowrap">
            {short(t.name)}
          </Lnk>
          {i < xs.length - 2 ? ',' : i === xs.length - 1 ? end : ''}
        </Fragment>
      ))
  const hot = say('flaring'),
    on = say('warning', '.')
  return (
    <>
      {hot.length ? (
        <>
          {hot} {hot.length === 1 ? 'is' : 'are'} flaring up.
        </>
      ) : (
        'Nothing is flaring up.'
      )}{' '}
      {on.length ? (
        <>
          {on.length === 1 ? 'A warning for' : 'Warnings for'} {on}
        </>
      ) : (
        'No warnings.'
      )}
    </>
  )
}

/* The sentence is the page's heading on World; with a theatre or base open, that dossier's name is. The week's counts are Today's
   (today.tsx). */
export function Dispatch({
  brief,
  heading,
  go,
  compact = false,
}: {
  brief: Brief
  heading: boolean
  go: Go
  compact?: boolean
}) {
  const H = heading ? 'h1' : 'p'
  const { prefs } = usePrefs()
  const rp = useReplay()
  const at = parseGen(brief.generated)
  const date = at.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: prefs.tz === 'utc' ? 'UTC' : undefined,
  })
  /* while a day replays, the card only grows, never shrinks, so the list under it does not bob up and down as the days step past
     (click-through audit); back on today it takes its own height again */
  /* the sentence holds its lines too, so the counts under it stay where they were */
  const box = useRef<HTMLElement>(null),
    head = useRef<HTMLHeadingElement>(null),
    liveH = useRef<[number, number]>([0, 0]),
    [floor, setFloor] = useState<[number, number] | null>(null)
  useLayoutEffect(() => {
    const el = box.current,
      hd = head.current
    if (!el || !hd) return
    if (!rp) {
      liveH.current = [el.offsetHeight, hd.offsetHeight]
      if (floor != null) setFloor(null)
      return
    }
    const f: [number, number] = [
      Math.max(liveH.current[0], el.offsetHeight),
      Math.max(liveH.current[1], hd.offsetHeight),
    ]
    if (!floor || f[0] !== floor[0] || f[1] !== floor[1]) setFloor(f)
  })
  return (
    <section
      ref={box}
      aria-label="Dispatch"
      data-tour="dispatch"
      className="@container shrink-0 px-4 pb-1 pt-3"
      style={floor ? { minHeight: floor[0] } : undefined}
    >
      {/* the time of the reading is in the bar at the top; a phone has no such bar, and a replayed day or the demo must say so */}
      {(compact || rp || brief.demo) && (
        <div className={`eyebrow mb-1 flex flex-wrap items-center gap-x-2 ${compact ? 'min-h-6' : 'min-h-4'}`}>
          {rp ? (
            <>
              <span>Replay</span>
              <span>{shortDate(rp.day)}</span>
            </>
          ) : (
            <>
              <span>{date}</span>
              <span>{fmtTime(at, prefs.tz)}</span>
            </>
          )}
          {brief.demo && <span className="text-crit">demo data</span>}
        </div>
      )}
      <H
        ref={head}
        className="font-serif text-md font-normal leading-tight tracking-tight text-fg [text-wrap:pretty]"
        style={floor ? { minHeight: floor[1] } : undefined}
      >
        {rp ? daySentence(brief, rp) : <Headline brief={brief} go={go} />}
      </H>
    </section>
  )
}

/* the usual lit-tripwire count: the median and range of the totals lit at each kept day's run, today left out; null with under 7 days */
export function litUsual(brief: Brief): { median: number; low: number; high: number; n: number } | null {
  const by = new Map<string, number>(),
    today = brief.generated.slice(0, 10)
  for (const t of brief.theatres)
    for (const [d, ids] of t.wires || []) if (d < today) by.set(d, (by.get(d) || 0) + ids.length)
  const v = [...by.values()].sort((a, b) => a - b)
  if (v.length < 7) return null
  return { median: v[Math.floor(v.length / 2)], low: v[0], high: v[v.length - 1], n: v.length }
}

/* a replayed day in words: the levels kept for it (each theatre's level at that day's first run) and the tripwires lit at that run */
function daySentence(brief: Brief, rp: Replay): ReactNode {
  const d = shortDate(rp.day),
    kept = brief.theatres.filter(t => rp.theatres[t.id].level)
  const up = kept
    .filter(t => rp.theatres[t.id].level !== 'Normal')
    .sort((x, y) => RANK[rp.theatres[y.id].level!] - RANK[rp.theatres[x.id].level!])
  const missing = brief.theatres.length - kept.length
  const lead = !kept.length ? (
    <>No theatre's level was kept for {d}. </>
  ) : !up.length ? (
    <>
      At the first run of {d}, {missing ? `all ${kept.length} theatres with a level kept` : 'every theatre'} read
      steady.{' '}
    </>
  ) : up.length === 1 ? (
    <>
      At the first run of {d}, <em>{short(up[0].name)}</em> was at {rp.theatres[up[0].id].level};{' '}
      {missing ? 'the others with a level kept' : 'every other theatre'} read steady.{' '}
    </>
  ) : (
    <>
      At the first run of {d}, {word(up.length)} theatres were at Watch or above, led by <em>{short(up[0].name)}</em> at{' '}
      {rp.theatres[up[0].id].level}.{' '}
    </>
  )
  const gap =
    missing && kept.length ? (
      <>
        {word(missing, true)} {missing === 1 ? 'theatre has' : 'theatres have'} no level for that day.{' '}
      </>
    ) : null
  if (!rp.wiresKept)
    return (
      <>
        {lead}
        {gap}Which tripwires were lit that day was not kept.
      </>
    )
  const by = brief.theatres.map(t => [t, rp.theatres[t.id].wires?.length ?? 0] as const).sort((a, b) => b[1] - a[1])
  const w = by.reduce((a, x) => a + x[1], 0),
    top = by[0]
  const wires = !w
    ? 'No tripwire was on at that run.'
    : w === 1
      ? `One tripwire was on at that run, in ${short(top[0].name)}.`
      : `${word(w, true)} tripwires were on at that run, ${top[1] === w ? (w === 2 ? 'both' : 'all of them') : `${word(top[1])} of them`} in ${short(top[0].name)}.`
  return (
    <>
      {lead}
      {gap}
      {wires}
    </>
  )
}

/* the top bar's sentence while replaying: the day, and its levels as kept, never today's */
function ReplayStatus({ brief, rp }: { brief: Brief; rp: Replay }) {
  const sep = <i className="mx-2 inline-block h-3.5 w-px translate-y-[2px] bg-line2" aria-hidden />
  const kept = brief.theatres.filter(t => rp.theatres[t.id].level),
    up = kept.filter(t => rp.theatres[t.id].level !== 'Normal')
  return (
    <>
      <b className="font-medium text-fg">Replaying {shortDate(rp.day)}</b>
      {sep}
      <span>
        {!kept.length
          ? 'No level kept for that day'
          : kept.length === brief.theatres.length
            ? `${up.length} of ${kept.length} at Watch or above`
            : `${up.length} of ${kept.length} theatres with a level kept at Watch or above`}
      </span>
    </>
  )
}

/* What changed is one stream with two tiers (contract.tier): Key (a tripwire or strike wave, a build-up level change, a base that
   differed on two radar passes, a government raising its advice) and All (heat, single passes, advice rewritten, ratings) */
export type Kind = 'key' | 'all'
/* ---------------------------------------------------------------- since you last looked (since.ts keeps the snapshot) */
/* One line: how many key and other items are new since the last visit, a switch to show only those, and a dismiss. */
export function SinceBlock({
  since,
  dismiss,
  newOnly,
  setNewOnly,
  className = 'mx-4 mb-2',
}: {
  since: Since
  dismiss: () => void
  newOnly: boolean
  setNewOnly: (b: boolean) => void
  className?: string
}) {
  const { prefs } = usePrefs()
  const when = `${since.at.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: prefs.tz === 'utc' ? 'UTC' : undefined })}, ${fmtTime(since.at, prefs.tz)}`
  const n = since.fresh.size,
    k = since.key
  return (
    <section
      aria-label="Since you last looked"
      className={`${className} flex shrink-0 items-center gap-2 rounded-r2 border border-line bg-s2 py-1 pl-3 pr-1`}
    >
      <i className="h-1.5 w-1.5 shrink-0 rounded-full bg-sel" aria-hidden />
      <p className="min-w-0 flex-1 text-2xs leading-snug text-fg2">
        <span className="text-fg">{n ? `${n} new` : 'Nothing new'}</span>
        {n ? `, ${k} key,` : ''} since {when}
      </p>
      {n > 0 && (
        <button
          onClick={() => setNewOnly(!newOnly)}
          aria-pressed={newOnly}
          className={`tap h-7 shrink-0 rounded-r1 px-2 text-2xs transition-colors duration-hover ${newOnly ? 'bg-sel font-medium text-selink' : 'text-fg2 hover:bg-s3 hover:text-fg'}`}
        >
          {newOnly ? 'Showing new' : 'Show new'}
        </button>
      )}
      <button
        onClick={dismiss}
        aria-label="Dismiss since you last looked"
        className="tap grid h-7 w-7 shrink-0 place-items-center rounded-r1 text-fg3 hover:bg-s3 hover:text-fg"
      >
        <X size={14} />
      </button>
    </section>
  )
}

/* ---------------------------------------------------------------- the 30-day timeline */
const LANES: [Exclude<FeedItem['kind'], 'level' | 'alert' | 'attack' | 'place' | 'method'>, string, string][] = [
  ['tell', 'Tripwires', 'var(--z2)'],
  ['base', 'Sites', 'var(--z3)'],
  ['fire', 'Heat', 'color-mix(in srgb, var(--z3) 55%, var(--z0))'],
  ['official', 'Official', 'var(--fg2)'],
]
const WORD_OF: Record<string, [string, string]> = {
  tell: ['tripwire', 'tripwires'],
  base: ['site change', 'site changes'],
  fire: ['heat report', 'heat reports'],
  official: ['official step', 'official steps'],
}
/* The timeline is also the replay: picking a day (a click or tap, a drag across the days, or the arrow keys) shows that day on the
   board, the dispatch, the tripwires and the feed (replay.tsx). Today is live. "Today" or Escape returns to it. The play
   button replays the month a day at a time, and the board re-ranks in place as it goes. th: count one theatre's changes only (a
   theatre is open). inline: drawn in the flow of a column (the phone) instead of over the foot of the map. fold: over the map it
   folds to one row, with the days as small bars of everything logged; days false where there is no room for them. */
export function Timeline({
  brief,
  day,
  setDay,
  inline = false,
  th = null,
  fold,
}: {
  brief: Brief
  day: string | null
  setDay: (d: string | null) => void
  inline?: boolean
  th?: string | null
  fold?: { open: boolean; toggle: () => void; days: boolean }
}) {
  const end = parseGen(brief.generated).getTime()
  const days = useMemo(() => Array.from({ length: 30 }, (_, i) => utcDay(new Date(end - (29 - i) * 864e5))), [end])
  const feed = useMemo(() => (th ? brief.feed.filter(f => f.theatre === th) : brief.feed), [brief.feed, th])
  const { counts, waves } = useMemo(() => {
    const c = Object.fromEntries(LANES.map(([k]) => [k, days.map(() => 0)])) as Record<FeedItem['kind'], number[]>,
      w = days.map(() => 0)
    for (const f of feed) {
      const i = days.indexOf(f.date.slice(0, 10))
      if (i >= 0 && c[f.kind]) {
        c[f.kind][i] += 1
        if (isWave(f)) w[i] += 1
      }
    }
    return { counts: c, waves: w }
  }, [feed, days])
  /* heat before heatFrom and tripwire days the record did not keep are not zeros: their cells are left open and say so */
  const heatFrom = brief.replay?.heatFrom ?? null
  const litKept = useMemo(() => new Set(brief.theatres.flatMap(t => (t.wires || []).map(x => x[0]))), [brief.theatres])
  const noHeat = (i: number) => !!heatFrom && days[i] < heatFrom
  const at = day ? days.indexOf(day) : 29
  const strip = useRef<HTMLDivElement>(null),
    drag = useRef<{ x: number; y: number; on: boolean } | null>(null)
  /* index 29 is today: live, so it clears the replay */
  const pick = (k: number, focus = false) => {
    const i = Math.max(0, Math.min(29, k))
    setDay(i === 29 ? null : days[i])
    if (focus) strip.current?.focus()
  }
  /* play: a day every 700 ms from the first day kept, ending on today (live); any pick stops it */
  const [playing, setPlaying] = useState(false)
  const atRef = useRef(at)
  atRef.current = at
  useEffect(() => {
    if (!playing) return
    if (atRef.current >= 29) pick(0)
    const id = setInterval(() => {
      const n = atRef.current + 1
      if (n >= 29) {
        pick(29)
        setPlaying(false)
      } else pick(n)
    }, 700)
    return () => clearInterval(id)
  }, [playing])
  const key = (e: KeyboardEvent) => {
    const to =
      e.key === 'ArrowLeft'
        ? at - 1
        : e.key === 'ArrowRight'
          ? at + 1
          : e.key === 'Home'
            ? 0
            : e.key === 'End'
              ? 29
              : null
    if (to == null) return
    e.preventDefault()
    setPlaying(false)
    pick(to, true)
  }
  const fromX = (x: number) => {
    const r = strip.current!.getBoundingClientRect()
    return Math.floor(((x - r.left) / r.width) * 30)
  }
  const say = (i: number) => {
    const n = (k: FeedItem['kind']) => (k === 'tell' ? counts.tell[i] - waves[i] : counts[k][i])
    const parts = LANES.map(([k]) =>
      n(k) ? `${n(k)} ${WORD_OF[k][n(k) === 1 ? 0 : 1]} ${k === 'tell' ? 'fired' : ''}`.trim() : '',
    ).filter(Boolean)
    if (waves[i]) parts.splice(1, 0, `${waves[i]} ${waves[i] === 1 ? 'strike wave began' : 'strike waves began'}`)
    const gaps = [
      noHeat(i) ? 'heat not kept that far back' : '',
      i < 29 && litKept.size && !litKept.has(days[i]) ? 'tripwires on not kept' : '',
    ].filter(Boolean)
    return `${i === 29 ? 'Today, live, ' : ''}${shortDate(days[i])}: ${parts.length ? parts.join(', ') : 'nothing logged'}${gaps.length ? `; ${gaps.join(', ')}` : ''}`
  }
  const thName = th ? short(brief.theatres.find(t => t.id === th)?.name || '') : ''
  /* what the strip covers: the theatres whose days are kept. The newer ones have no days yet, so it does not say "all". */
  const some = !!brief.newer?.length
  const covers = th ? thName : some ? `${brief.theatres.length} theatres` : 'all theatres'
  /* the strip's counts as a table, newest day first (04-charts 4): a strike wave is its own column only when one began */
  const anyWave = waves.some(Boolean)
  const table = (
    <ChartTable
      label={`Last 30 days, ${covers}`}
      head={['Day', 'Tripwires', ...(anyWave ? ['Strike waves'] : []), 'Bases', 'Heat', 'Official']}
      rows={days
        .map((d, i): [string, ...(number | null)[]] => [
          i === 29 ? `Today, ${shortDate(d)}` : shortDate(d),
          counts.tell[i] - waves[i],
          ...(anyWave ? [waves[i]] : []),
          counts.base[i],
          noHeat(i) ? null : counts.fire[i],
          counts.official[i],
        ])
        .reverse()}
      note={heatFrom ? `Heat is kept from ${shortDate(heatFrom)}.` : undefined}
      phone={inline}
      flat
    />
  )
  const step =
    'tap grid h-7 min-w-7 place-items-center rounded-r1 border border-edge text-fg2 hover:border-fg3 hover:text-fg'
  const play = (
    <button
      onClick={() => setPlaying(p => !p)}
      aria-pressed={playing}
      aria-label={playing ? 'Stop the replay of the month' : 'Replay the month, a day at a time'}
      title={playing ? 'Stop' : 'Replay the month'}
      className={`tap grid shrink-0 place-items-center rounded-full bg-sel text-selink ${inline ? 'h-9 w-9' : 'h-7 w-7'}`}
    >
      {playing ? (
        <Pause size={12} fill="currentColor" aria-hidden />
      ) : (
        <Play size={12} fill="currentColor" className="translate-x-px" aria-hidden />
      )}
    </button>
  )
  /* the arrows keep their place under the pointer (click-through audit): Today appears to the left of the day, and the day's chip
     holds one width whether it reads "Today, 11 Dec" or "10 Dec" */
  const when = (
    <span className="flex shrink-0 items-center gap-2 text-2xs text-fg3">
      {day && (
        <button
          onClick={() => {
            setPlaying(false)
            setDay(null)
          }}
          aria-label="Today: back to the live day"
          className="tap min-h-7 rounded-r1 border border-sel bg-sel px-2 font-medium text-selink"
        >
          Today
        </button>
      )}
      <span
        className={`num inline-flex h-7 min-w-[104px] items-center justify-center rounded-full border px-3 text-2xs ${day ? 'border-line text-fg2' : 'border-line2 text-fg'}`}
      >
        {day ? shortDate(day) : `Today, ${shortDate(days[29])}`}
      </span>
      <button
        onClick={() => {
          setPlaying(false)
          pick(at - 1, false)
        }}
        disabled={at === 0}
        aria-label="One day earlier"
        className={step}
      >
        <ChevronLeft size={13} aria-hidden />
      </button>
      <button
        onClick={() => {
          setPlaying(false)
          pick(at + 1, false)
        }}
        disabled={at === 29}
        aria-label="One day later"
        className={step}
      >
        <ChevronRight size={13} aria-hidden />
      </button>
      {fold && (
        <button
          onClick={fold.toggle}
          aria-expanded={fold.open}
          aria-label={fold.open ? 'Fold the timeline' : 'Open the timeline'}
          title={fold.open ? 'Fold the timeline' : 'Open the timeline'}
          className="tap grid h-7 min-w-7 place-items-center rounded-r1 text-fg2 hover:bg-s2 hover:text-fg"
        >
          {fold.open ? <PanelBottomClose size={16} aria-hidden /> : <PanelBottomOpen size={16} aria-hidden />}
        </button>
      )}
    </span>
  )
  /* one control (audit U3, U7): the strip is a single slider over the 30 days, the whole strip its hit area; the days in it are a
     picture, not 30 small buttons */
  const slider = {
    ref: strip,
    role: 'slider',
    tabIndex: 0,
    'aria-label': 'Day to show, last 30 days',
    'aria-valuemin': 1,
    'aria-valuemax': 30,
    'aria-valuenow': at + 1,
    'aria-valuetext': say(at),
    onKeyDown: key,
    /* a day is picked on a tap (lifted within 8 px of where it went down) or once a drag is clearly sideways; a swipe that starts here
       going up or down scrolls and picks nothing */
    onPointerDown: (e: PointerEvent) => {
      if (e.button) return
      setPlaying(false)
      drag.current = { x: e.clientX, y: e.clientY, on: false }
    },
    onPointerMove: (e: PointerEvent) => {
      const g = drag.current
      if (!g) return
      const dx = Math.abs(e.clientX - g.x),
        dy = Math.abs(e.clientY - g.y)
      if (!g.on) {
        if (dy > 8 && dy >= dx) {
          drag.current = null
          return
        }
        if (dx > 8 && dx > dy * 1.5) {
          g.on = true
          ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
        } else return
      }
      const k = fromX(e.clientX)
      if (k >= 0 && k < 30 && k !== at) pick(k)
    },
    onPointerUp: (e: PointerEvent) => {
      const g = drag.current
      drag.current = null
      if (!g || g.on || Math.hypot(e.clientX - g.x, e.clientY - g.y) > 8) return
      const k = fromX(e.clientX)
      if (k >= 0 && k < 30) pick(k, true)
    },
    onPointerCancel: () => {
      drag.current = null
    },
    style: { gridTemplateColumns: 'repeat(30, minmax(0, 1fr))' },
  } as const
  if (fold && !fold.open) {
    const all = days.map((_, i) => LANES.reduce((n, [k]) => n + counts[k][i], 0)),
      most = Math.max(1, ...all)
    return (
      <div data-tour="timeline" data-time="row" className="flex h-full items-center gap-3 px-3">
        {play}
        {fold.days ? (
          <div
            {...slider}
            className="grid h-8 min-w-0 flex-1 cursor-pointer touch-pan-y items-end gap-0.5 rounded-r1 outline-offset-2"
          >
            {all.map((n, i) => (
              <span key={days[i]} aria-hidden title={say(i)} className="group flex h-full items-end">
                <i
                  className={`block w-full rounded-r1 ${i === at ? 'bg-sel' : 'bg-edge group-hover:bg-fg3'}`}
                  style={{ height: `${Math.max(8, (n / most) * 100)}%` }}
                />
              </span>
            ))}
          </div>
        ) : (
          <span className="flex-1" />
        )}
        {when}
      </div>
    )
  }
  return (
    <div
      data-tour="timeline"
      className={
        inline ? '@container rounded-r3 border border-line bg-s2 px-3 pb-2 pt-2' : '@container h-full px-4 pt-2'
      }
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="flex min-w-0 items-center gap-3">
          {play}
          {/* on a narrow strip the dates under it say "30 days", so the title keeps only what it covers and no name is cut */}
          <span
            className="eyebrow min-w-0 truncate @max-[399px]:hidden"
            title={
              !th && some
                ? `A picked day shows ${brief.theatres.length} theatres. The ${brief.newer!.length} newer ones have no record of past days yet.`
                : undefined
            }
          >
            {day ? (
              <>
                Replaying<span className="@max-[479px]:hidden"> {shortDate(day)}</span>
              </>
            ) : (
              <>
                <span className="@max-[479px]:hidden">Last 30 days, </span>
                {covers}
              </>
            )}
          </span>
        </span>
        {when}
      </div>
      <div className="flex gap-0">
        <div className="flex w-[62px] shrink-0 flex-col gap-1 text-2xs leading-none text-fg3" aria-hidden>
          {LANES.map(([k, label]) => (
            <span key={k} className="h-[11px]">
              {label}
            </span>
          ))}
        </div>
        <div
          {...slider}
          className="grid min-w-0 flex-1 cursor-pointer touch-pan-y gap-0.5 rounded-r1 py-1 outline-offset-2"
        >
          {/* a hovered day gets a hairline outline; its cells keep their size, so nothing in the strip moves under the pointer */}
          {days.map((d, i) => {
            const on = i === at,
              today = i === 29
            return (
              <div
                key={d}
                aria-hidden
                title={say(i)}
                data-today={today || undefined}
                className={`group flex flex-col gap-1 rounded-r1 outline-offset-1 ${on ? 'outline outline-1 outline-sel' : 'hover:outline hover:outline-1 hover:outline-fg3'} ${day && i > at ? 'opacity-40' : ''}`}
              >
                {LANES.map(([k, , tone]) => {
                  const n = counts[k][i],
                    mx = Math.max(1, ...counts[k]),
                    open = k === 'fire' && noHeat(i)
                  return (
                    <i
                      key={k}
                      className={`h-[11px] w-full rounded-r1 ${open ? 'border border-dashed border-line2' : ''}`}
                      style={{
                        background: open ? 'transparent' : n ? tone : 'var(--z0)',
                        opacity: !n ? 1 : n / mx > 0.6 ? 1 : n / mx > 0.25 ? 0.7 : 0.45,
                      }}
                    />
                  )
                })}
              </div>
            )
          })}
        </div>
      </div>
      {/* under the lane names, the strip's values as a table; the dates beside it */}
      <div className="mt-0.5 flex items-center">
        <span className="flex w-16 shrink-0">{table}</span>
        <div
          className="grid min-w-0 flex-1 gap-0.5 font-mono text-2xs leading-none text-fg3"
          style={{ gridTemplateColumns: 'repeat(30, minmax(0, 1fr))' }}
          aria-hidden
        >
          {days.map((d, i) => (
            <span
              key={d}
              className={`whitespace-nowrap ${i === 29 ? 'text-right font-medium text-fg2' : ''}`}
              style={i === 29 ? { direction: 'rtl' } : undefined}
            >
              {i === 29 ? 'today' : i % (inline || (fold && !fold.days) ? 10 : 7) === 0 && i < 25 ? shortDate(d) : ''}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
