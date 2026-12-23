import { Fragment, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import {
  short,
  byLevel,
  boardTheatres,
  shortDate,
  parseGen,
  type Brief,
  type BriefTheatre,
  type Route,
  type WarnState,
  wholeScore,
} from '../data/data'
import { byStatus, stateOf } from '../data/list'
import { usePrefs, fmtTime } from '../app/settings'
import { type Since } from '../app/since'
import { Lnk } from '../components/ui'
import { X } from 'lucide-react'
import { useReplay, type Replay } from '../app/replay'

/* World's sentence over the list of theatres (board.tsx), on a past day that day's, and what is new since the last visit. All of it is
   written from brief.json in the browser. */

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
  handle = false,
}: {
  brief: Brief
  heading: boolean
  go: Go
  /* a phone, which has no bar at the top with the time of the reading */
  compact?: boolean
  /* under the sheet's handle, which is all the air it needs above */
  handle?: boolean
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
      data-peek
      className={`@container shrink-0 px-4 pb-1 ${handle ? '' : 'pt-3'}`}
      style={floor ? { minHeight: floor[0] } : undefined}
    >
      {/* the time of the reading is in the bar at the top; a phone has no such bar, though it says over this which day it replays. The
          demo must always say so. */}
      {(compact !== !!rp || brief.demo) && (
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
