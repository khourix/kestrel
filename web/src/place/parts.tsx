/* The parts every place page is built from (KESTREL_SPEC.md 7.5). Each takes what the contract wrote and draws every state of it,
   including the missing ones, so a page never has to explain an empty space in its own words: Absent does. Design rules (DESIGN.md,
   "Places"): name the place first, compare a number with its own usual, say what isn't seen, and colour must be earned, so a
   reading and its lines are drawn grey until the place's gate has passed. */
import type { ReactNode } from 'react'
import { Bookmark } from 'lucide-react'
import { useFollow } from '../app/follow'
import { Lnk, Spark, Tag } from '../components/ui'
import {
  DOMAIN_GROUP,
  fmtZ,
  levelWord,
  shortDate,
  usualOf,
  type Change,
  type CountrySignal,
  type Domain,
  type DomainGroup,
  type DomainPart,
  type Lines,
  type Route,
  type SignalRole,
} from '../data/data'
import { NAME } from '../data/brand'

type Go = (r: Route) => void

/* ---------------------------------------------------------------- Absent */
/* The one empty state for a missing part (section 12.3): what would be here, why it is not, and the next step */
export type AbsentWhy = 'not-watched' | 'not-enough' | 'not-tested' | 'provisional' | 'late' | 'switched-off'
export function absentWords(
  why: AbsentWhy,
  d: { what?: string; source?: string; name?: string; have?: string; date?: string } = {},
): string {
  switch (why) {
    case 'not-watched':
      return d.what && d.source && d.name
        ? `Not watched here. ${d.what} comes from ${d.source}, which does not cover ${d.name}.`
        : 'Not watched here.'
    case 'not-enough':
      return `Not enough to score. A score needs two kinds of signal, and ${NAME} has only ${d.have || 'one'} here.`
    case 'not-tested':
      return 'Not yet tested. Shown as a context number until it passes its test (Guide).'
    case 'provisional':
      return 'Provisional. This theatre has no labelled history yet, so its level means little.'
    case 'late':
      return `${d.source || 'This source'} is late: its newest day is ${d.date ? shortDate(d.date) : 'unknown'}.`
    case 'switched-off':
      return 'Its signals number is not yet switched on. It turns on once its calm-day check passes (Guide).'
  }
}
export function Absent({
  why,
  detail,
  className = '',
}: {
  why: AbsentWhy
  detail?: Parameters<typeof absentWords>[1]
  className?: string
}) {
  return (
    <p
      data-absent={why}
      className={`rounded-r2 border border-dashed border-line2 px-3 py-2 text-2xs leading-snug text-fg2 ${className}`}
    >
      {absentWords(why, detail)}
    </p>
  )
}

/* ---------------------------------------------------------------- ReadingBar */
/* The 0 to 100 reading as a grey bar with its three lines as ticks, and the 30-day trend beside it. Grey at every value: a reading
   is how far the place sits from its own usual, not a colour (rule 4). */
export function ReadingBar({
  score,
  lines,
  trend,
  label,
}: {
  score: number | null
  lines: Lines | null
  trend?: (number | null)[]
  label: string
}) {
  if (score == null) return <span className="text-2xs text-fg3">Not scored</span>
  const at = (v: number) => `${Math.max(0, Math.min(100, v))}%`
  return (
    <span className="flex min-w-0 items-center gap-3">
      <span className="num text-md font-semibold leading-none text-fg">{Math.round(score)}</span>
      <span
        role="img"
        aria-label={`${label}: signals ${Math.round(score)} of 100${lines ? `, Watch line ${Math.round(lines.watch)}` : ''}`}
        className="relative h-2 w-32 shrink-0 rounded-full bg-line"
      >
        <i className="absolute inset-y-0 left-0 rounded-full bg-fg3" style={{ width: at(score) }} />
        {lines &&
          [lines.watch, lines.elevated, lines.critical].map((v, i) => (
            <i key={i} className="absolute -inset-y-0.5 w-px bg-fg2" style={{ left: at(v) }} aria-hidden />
          ))}
      </span>
      {trend && trend.filter(v => v != null).length > 1 && (
        <Spark v={trend} w={72} h={20} variant="trend" stroke="var(--fg3)" label={`${label}, the last 30 days`} />
      )}
    </span>
  )
}

/* ---------------------------------------------------------------- GroupChips */
/* the kinds of signal as chips over a list, the app's one order (audit U6); one with nothing in it cannot be picked */
export function GroupChips<K extends string>({
  groups,
  value,
  onPick,
}: {
  groups: readonly (readonly [K, string, number])[]
  value: K
  onPick: (k: K) => void
}) {
  return (
    <div role="group" aria-label="Filter by kind of signal" className="flex flex-wrap gap-2">
      {groups.map(([k, l, n]) => (
        <button
          key={k}
          type="button"
          aria-pressed={value === k}
          disabled={!n}
          onClick={() => onPick(k)}
          className={`tap h-7 shrink-0 rounded-full border px-3 text-2xs transition-colors duration-hover ${value === k ? 'border-sel bg-sel font-medium text-selink' : 'border-edge text-fg2 enabled:hover:border-fg3 enabled:hover:text-fg disabled:text-fg3'}`}
        >
          {l} <span className="num font-normal">{n}</span>
        </button>
      ))}
    </div>
  )
}

/* ---------------------------------------------------------------- RoleTag */
const ROLE_TAG: Record<SignalRole | 'untested' | 'unlive', string> = {
  reading: 'Scored',
  context: 'Context number',
  sight: 'Sight only',
  untested: 'Not yet tested',
  unlive: 'Not live here',
}
const CONT: Record<string, string> = {
  AF: 'Africa',
  AS: 'Asia',
  EU: 'Europe',
  NA: 'North America',
  SA: 'South America',
  OC: 'Oceania',
  AN: 'Antarctica',
  world: 'the world',
}
export function roleHint(role: SignalRole, test?: { pass: boolean | null; where: string }, live?: boolean) {
  const where = test?.where ? CONT[test.where] || test.where : ''
  if (role === 'sight') return 'Tells how well the app sees here; never scored'
  if (test?.where === 'always') return 'Always a context number: it counts what has already happened'
  if (role === 'reading' && live === false)
    return `Passed in ${where}, but not live here: its source is late or has shown one value all through, so it is not scored today`
  if (!test || test.pass == null) return 'Not yet tested, so shown as a context number'
  return test.pass ? `Passed in ${where}` : `Failed in ${where}, so shown as context`
}
/* the join rule's result in words, with the place named first (section 8.7): "In Iraq's reading: passed its test in Asia." */
export function joinWords(
  place: string,
  role: SignalRole,
  test?: { pass: boolean | null; where: string },
  live?: boolean,
) {
  const where = test?.where ? CONT[test.where] || test.where : ''
  if (role === 'sight') return `Not scored for ${place}: it tells how well the app sees here, and is never scored.`
  if (test?.where === 'always')
    return `Not scored for ${place}: it counts what has already happened, so it is always a context number.`
  if (role === 'reading' && live === false)
    return `Passed its test in ${where}, but not live in ${place}: its source is late or has shown one value all through, so it is not scored today.`
  if (!test || test.pass == null) return `Not scored for ${place}: not yet tested, so shown as a context number.`
  return test.pass
    ? `Scored for ${place}: passed its test in ${where}.`
    : `Not scored for ${place}: failed its test in ${where}, so shown as a context number.`
}
export function RoleTag({
  role,
  test,
  live,
}: {
  role: SignalRole
  test?: { pass: boolean | null; where: string }
  live?: boolean
}) {
  const always = test?.where === 'always'
  const untested = role !== 'sight' && !always && (!test || test.pass == null)
  const tag = role === 'reading' && live === false ? 'unlive' : untested && role === 'context' ? 'untested' : role
  return (
    <span title={roleHint(role, test, live)} className="inline-flex" data-tag={tag}>
      <Tag>{ROLE_TAG[tag]}</Tag>
    </span>
  )
}

/* ---------------------------------------------------------------- SignalRow */
export type Span = 'days' | 'year' | 'all'
export const sigNum = (unit: string, v: number) =>
  unit === 'percent'
    ? `${v.toFixed(v < 10 ? 1 : 0)}%`
    : v.toLocaleString('en-GB', { maximumFractionDigits: v < 100 && v % 1 ? 1 : 0 })
const SPAN_LINE: Record<Span, string> = {
  days: 'the last 30 days',
  year: 'the last year, a week at a time',
  all: 'the whole record, a month at a time',
}
/* name, the newest value against its own usual, how far it sits in SD, its line, and its role. A late signal says so; one with no
   value says so instead of showing a zero. */
export function SignalRow({
  s,
  span,
  place,
  late,
  to,
  go,
}: {
  s: CountrySignal
  span: Span
  place: string
  late?: boolean
  to?: Route
  go?: Go
}) {
  const pts = span === 'all' ? (s.months ?? []) : span === 'year' ? (s.weeks ?? []) : s.points
  const v = pts.map(p => p[1])
  const role = s.role ?? 'sight',
    usual = usualOf(s)
  return (
    <li className="min-w-0 border-t border-line py-2" data-role={role}>
      <div className="flex items-baseline justify-between gap-3">
        <p className="min-w-0 text-xs font-medium leading-snug text-fg">
          {to && go ? (
            <Lnk to={to} go={go} className="lnk inline-flex min-h-6 items-center max-[899px]:min-h-11">
              {s.label}
            </Lnk>
          ) : (
            s.label
          )}
        </p>
        <RoleTag role={role} test={s.test} live={s.live} />
      </div>
      <div className="mt-1 grid grid-cols-[minmax(0,1fr)_minmax(0,8rem)] items-center gap-4">
        <p className="flex min-w-0 flex-wrap items-baseline gap-x-2 text-2xs text-fg2">
          <span className="num text-sm font-semibold text-fg">
            {s.latest == null ? 'No data' : sigNum(s.unit, s.latest)}
          </span>
          {s.latest != null && usual != null && <span>usual {sigNum(s.unit, usual)}</span>}
          {s.z != null && <span className="num">{fmtZ(s.z)} SD</span>}
          {s.day && <span className="text-fg3">{shortDate(s.day)}</span>}
          {late && <span className="text-fg">late</span>}
        </p>
        <Spark
          v={v}
          w="fill"
          h={22}
          variant="line"
          zero={s.unit !== 'percent'}
          rule={usual ?? false}
          label={`${place}: ${s.label}, ${SPAN_LINE[span]}`}
        />
      </div>
    </li>
  )
}

/* ---------------------------------------------------------------- GroupStrips */
/* One strip per live group with its z today and its share of the reading, and a hatched strip for each group with no live signal
   here, so a missing group never looks calm (rule 3). Each live one opens its signals (onPick), as the same rows do on a theatre. */
export function GroupStrips({
  domains,
  missing,
  onPick,
}: {
  domains: DomainPart[]
  missing: Domain[]
  onPick?: (g: DomainGroup) => void
}) {
  if (!domains.length && !missing.length) return <Absent why="not-enough" detail={{ have: 'no kind of signal' }} />
  const most = Math.max(1, ...domains.map(d => Math.abs(d.z)))
  return (
    <ul className="grid gap-1" aria-label="Kinds of signal">
      {domains.map(d => {
        const g = DOMAIN_GROUP[d.id]
        const row = (
          <>
            <span className="text-fg">{g}</span>
            <span className="relative h-3 overflow-hidden rounded-r1 bg-line" aria-hidden>
              <i
                className="absolute inset-y-0 left-0 rounded-r1 bg-fg3"
                style={{ width: `${(Math.max(0, d.z) / most) * 100}%` }}
              />
            </span>
            <span className="num text-right text-fg2">{fmtZ(d.z)} SD</span>
          </>
        )
        return (
          <li key={d.id}>
            {onPick ? (
              <button
                type="button"
                onClick={() => onPick(g)}
                title={`Open the ${g} signals`}
                className={`${STRIP} -mx-2 min-h-6 w-[calc(100%+16px)] rounded-r1 px-2 text-left transition-colors duration-hover hover:bg-s3 pointer-coarse:min-h-11`}
              >
                {row}
              </button>
            ) : (
              <span className={STRIP}>{row}</span>
            )}
          </li>
        )
      })}
      {missing.map(id => (
        <li key={id} className={`${STRIP} min-h-6`}>
          <span className="text-fg3">{DOMAIN_GROUP[id]}</span>
          <span className="ww-hatch h-3 rounded-r1 border border-line2" aria-hidden />
          <span className="text-right text-fg3">Not watched here</span>
        </li>
      ))}
    </ul>
  )
}

const STRIP = 'grid grid-cols-[6rem_minmax(0,1fr)_7rem] items-center gap-3 text-2xs'

/* ---------------------------------------------------------------- ChangeList */
/* a place's own changes, newest first; each sentence already names the place first (placechanges._words) */
export function ChangeList({ changes, from }: { changes: Change[]; from?: string }) {
  if (!changes.length)
    return (
      <p className="text-2xs text-fg3">
        {from ? `Nothing changed here since ${shortDate(from)}.` : 'Nothing changed here in 7 days.'}
      </p>
    )
  return (
    <ul className="grid gap-1" data-changes>
      {changes.map((c, i) => (
        <li key={i} className="flex gap-3 border-t border-line pt-1 text-2xs" data-what={c.what}>
          <span className="num w-12 shrink-0 text-fg3">{shortDate(c.day)}</span>
          <span className="min-w-0 text-fg2">{c.text}</span>
        </li>
      ))}
    </ul>
  )
}

/* a part of a place's page with a small heading: a card in a section of a page in World's panel (page.tsx), a band
   without lines inside a card */
export function Part({ title, aside, children }: { title: ReactNode; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="border-b border-line px-5 pb-4 pt-3 max-[899px]:px-4 [[data-card]_&]:border-b-0 [[data-card]_&]:px-0 [[data-sec]>&]:min-w-0 [[data-sec]>&]:rounded-r3 [[data-sec]>&]:border [[data-sec]>&]:bg-s2 [[data-sec]>&]:px-4 [[data-sec]>&]:pb-3">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
        <h2 className="text-xs font-semibold leading-tight text-fg [[data-sec]>*>*>&]:text-sm [[data-sec]>*>*>&]:font-medium">
          {title}
        </h2>
        {aside && <span className="text-2xs text-fg3">{aside}</span>}
      </div>
      {children}
    </section>
  )
}

export { levelWord }

/* follow any place (KESTREL_SPEC.md 8.12): a followed place has a bookmark in World's list, and any can notify and be started on; id is a
   follow key or a bare theatre id */
export function FollowButton({ id, name }: { id: string; name: string }) {
  const { has, toggle } = useFollow(),
    on = has(id)
  return (
    <button
      onClick={() => toggle(id, name)}
      data-follow={id}
      aria-pressed={on}
      aria-label={on ? `Following ${name}, press to stop` : `Follow ${name}`}
      title={
        on ? 'Following, in this browser' : 'Follow it in this browser: be notified when it changes, or start on it'
      }
      /* in World's panel it is the bookmark alone, so the way back beside it keeps to one line */
      className={`tap inline-flex h-7 shrink-0 items-center gap-2 rounded-r2 border px-3 text-2xs transition-colors duration-hover [[data-panel]_&]:h-8 [[data-panel]_&]:w-8 [[data-panel]_&]:justify-center [[data-panel]_&]:border-0 [[data-panel]_&]:px-0 ${on ? 'border-fg3 bg-s3 text-fg' : 'border-edge text-fg2 hover:border-fg3 hover:text-fg'}`}
    >
      <Bookmark
        size={12}
        className="[[data-panel]_&]:h-4 [[data-panel]_&]:w-4"
        aria-hidden
        fill={on ? 'currentColor' : 'none'}
      />
      {/* one width either way, so the crumbs beside it never move when it is pressed */}
      <span className="grid justify-items-center [[data-panel]_&]:hidden">
        <span className="invisible col-start-1 row-start-1" aria-hidden>
          Following
        </span>
        <span className="col-start-1 row-start-1">{on ? 'Following' : 'Follow'}</span>
      </span>
    </button>
  )
}
