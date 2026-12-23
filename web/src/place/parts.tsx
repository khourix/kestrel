/* The parts every place page is built from (KESTREL_SPEC.md 7.5). Each takes what the contract wrote and draws every state of it,
   including the missing ones, so a page never has to explain an empty space in its own words: Absent does. Design rules (DESIGN.md,
   "Places"): name the place first, compare a number with its own usual, say what isn't seen, and colour must be earned, so a
   reading and its lines are drawn grey until the place's gate has passed. */
import type { ReactNode } from 'react'
import { Bookmark } from 'lucide-react'
import { useFollow } from '../app/follow'
import { Lnk, LevelChip, NowMark, Spark, Tag } from '../components/ui'
import {
  type TheatreMember,
  DOMAIN_GROUP,
  fmtZ,
  levelWord,
  shortDate,
  short,
  type Change,
  type CountrySignal,
  type Domain,
  type DomainGroup,
  type DomainPart,
  type Level,
  type Lines,
  type Membership,
  type NowTier,
  type PlaceHealth,
  type PlaceKind,
  type Route,
  type Sight,
  type SignalRole,
  type Tripwire,
  usePlaces,
} from '../data/data'
import { NAME } from '../data/brand'

type Go = (r: Route) => void
const plural = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`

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

/* ---------------------------------------------------------------- MembershipChips */
const ROLE_WORD: Record<Membership['role'], string> = { core: 'Core member', party: 'Party', neighbour: 'Neighbour' }
export function MembershipChips({ members, go }: { members: Membership[]; go: Go }) {
  if (!members.length) return <span className="text-2xs text-fg3">In no theatre</span>
  return (
    <ul className="flex flex-wrap gap-2" aria-label="Theatres">
      {members.map(m => (
        <li key={m.theatre}>
          <Lnk
            to={{ v: 'theatre', id: m.theatre }}
            go={go}
            className="tap inline-flex min-h-8 max-[899px]:min-h-11 items-center rounded-full border border-line2 px-3 text-2xs text-fg2 hover:border-fg3 hover:text-fg"
          >
            {ROLE_WORD[m.role]} {m.role === 'core' ? 'of' : 'in'} {short(m.name)}
            {m.provisional ? ' (provisional)' : ''}
          </Lnk>
        </li>
      ))}
    </ul>
  )
}

/* ---------------------------------------------------------------- MembersStrip */
/* A theatre's countries (KESTREL_SPEC.md 5.5 and 7.5): core, then parties, then neighbours, each with its Now, its level once
   shown, and its tripwires on. Each name opens the country. The number beside a level is the country's own chance of a serious
   escalation, from the list of places, as on its page and in Places. (It used to be the country's share of the theatre's signals,
   which put "Critical 100%" beside Iran, whose chance was 16%.) */
const MEMBER_ROLE: Record<TheatreMember['role'], [string, string]> = {
  core: ['Core', 'Core members'],
  party: ['Party', 'Parties'],
  neighbour: ['Neighbour', 'Neighbours'],
}
export type Beside = Pick<TheatreMember, 'id' | 'name' | 'level' | 'now'> & { tw?: number }
export function MembersStrip({
  members,
  land = [],
  go,
}: {
  members: TheatreMember[]
  /* land neighbours with no part in the theatre, on the page of a theatre and its own country */
  land?: Beside[]
  go: Go
}) {
  const places = usePlaces().data?.places
  const chance = (id: string) => places?.find(p => p.k === 'c' && p.id === id)?.ch
  const groups: [string, Beside[]][] = (['core', 'party', 'neighbour'] as const).map(r => {
    const xs = members.filter(m => m.role === r)
    return [MEMBER_ROLE[r][xs.length === 1 ? 0 : 1], xs]
  })
  if (land.length) groups.push(['Also beside it', land])
  const shown = groups.filter(([, xs]) => xs.length)
  if (!shown.length) return null
  return (
    <dl data-members className="grid gap-2">
      {shown.map(([title, xs]) => (
        <div key={title} className="grid grid-cols-[6.5rem_minmax(0,1fr)] items-baseline gap-x-3">
          <dt className="text-2xs text-fg3">{title}</dt>
          <dd className="flex min-w-0 flex-wrap items-baseline gap-x-5 gap-y-1 pointer-coarse:gap-y-3">
            {xs.map(m => (
              <Lnk
                key={m.id}
                to={{ v: 'country', id: m.id }}
                go={go}
                className="tap lnk inline-flex items-baseline gap-2 text-xs text-fg"
              >
                {m.name}
                {m.now && <NowMark now={m.now} word={false} />}
                {m.level && <LevelChip level={m.level} chance={chance(m.id)} />}
                {!!m.tw && <span className="text-2xs text-fg2">{plural(m.tw, 'tripwire')} on</span>}
              </Lnk>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  )
}

/* "Watched for Syria and Iran": the theatres a site or a sea lane belongs to, in words, so a theatre is never taken for the country */
export function WatchedFor({ theatres, go }: { theatres: { id: string; name: string }[]; go: Go }) {
  if (!theatres.length) return null
  return (
    <span className="text-2xs text-fg3">
      Watched for{' '}
      {theatres.map((t, i) => (
        <span key={t.id}>
          {i > 0 && (i === theatres.length - 1 ? ' and ' : ', ')}
          <Lnk to={{ v: 'theatre', id: t.id }} go={go} className="tap lnk text-fg2">
            {t.name}
          </Lnk>
        </span>
      ))}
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
  const role = s.role ?? 'sight'
  return (
    <li className="min-w-0 border-t border-line py-2" data-role={role}>
      <div className="flex items-baseline justify-between gap-3">
        <p className="min-w-0 truncate text-xs font-medium text-fg">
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
          {s.latest != null && s.usual != null && <span>usual {sigNum(s.unit, s.usual)}</span>}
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
          rule={s.usual ?? false}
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

/* ---------------------------------------------------------------- TripwirePanel */
/* Today's lamps for a place: on, off, not yet tested. The ones not watched there are counted in one line, not drawn as lamps: seven
   of Iraq's nine read "Not watched here". On a theatre a lamp that is on names the place that set it off ("On in Qatar since 12 Dec"). */
export function tripLine(t: Tripwire, scope: PlaceKind): string {
  if (t.on == null) return 'Not watched here'
  if (!t.on) return t.tested ? 'Off' : 'Off · not yet tested'
  const since = t.since || t.date
  const where = scope === 'theatre' && t.place ? ` in ${t.place.name}` : ''
  return `On${where}${since ? ` since ${shortDate(since)}` : ''}${t.tested ? '' : ' · not yet tested'}`
}
export function TripwirePanel({ rows, scope }: { rows: Tripwire[]; scope: PlaceKind }) {
  if (!rows.length) return <Absent why="not-watched" />
  const watched = rows.filter(r => r.on != null),
    rest = rows.length - watched.length
  if (!watched.length)
    return (
      <p data-tripwires className="text-2xs text-fg2">
        {rows.length === 1
          ? 'Its one tripwire is not watched here yet.'
          : `None of the ${rows.length} tripwires is watched here yet.`}
      </p>
    )
  return (
    <div data-tripwires>
      <p className="mb-2 text-2xs text-fg2">
        <b className="font-medium text-fg">
          {watched.filter(r => r.on).length} of {watched.length}
        </b>{' '}
        watched here {watched.length === 1 ? 'is' : 'are'} on
      </p>
      <ul
        className={`grid gap-px overflow-hidden rounded-r2 border border-line bg-line ${watched.length === 1 ? 'grid-cols-1' : watched.length === 2 || watched.length === 4 ? 'grid-cols-2' : 'grid-cols-2 @[520px]:grid-cols-3'}`}
      >
        {watched.map(t => (
          <li
            key={t.id}
            data-on={t.on ? 'on' : 'off'}
            className={`min-w-0 px-3 py-2 ${t.on ? 'bg-s3' : 'bg-s1'}`}
            title={t.says || undefined}
          >
            <p className="flex items-center gap-2 text-2xs font-medium text-fg">
              <i
                aria-hidden
                className={`h-2 w-2 shrink-0 rounded-full border ${t.on ? 'border-fg bg-fg' : 'border-fg3'}`}
              />
              <span className="min-w-0">{t.short}</span>
            </p>
            <p className="mt-0.5 text-2xs text-fg3">{tripLine(t, scope)}</p>
            {t.record && t.record.episodes > 0 && t.record.hits != null && (
              <p className="text-2xs text-fg3">
                {t.record.hits} of {t.record.episodes} before an event
              </p>
            )}
          </li>
        ))}
      </ul>
      {rest > 0 && (
        <p className="mt-2 text-2xs text-fg3">
          {rest} more {rest === 1 ? 'is' : 'are'} not watched here:{' '}
          {rows
            .filter(r => r.on == null)
            .map(r => r.short.toLowerCase())
            .join(', ')}
          .
        </p>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------- SightBlock */
const GRADE: Record<Sight['grade'], string> = { good: 'Good', fair: 'Fair', poor: 'Poor', unknown: 'Unknown' }
export function SightBlock({ sees, health }: { sees: Sight[]; health?: PlaceHealth }) {
  const late = (health?.families || []).filter(f => f.late)
  return (
    <div>
      {sees.length ? (
        <ul className="grid gap-px overflow-hidden rounded-r2 border border-line bg-line">
          {sees.map(s => (
            <li key={s.family} className="grid grid-cols-[minmax(0,1fr)_4rem] gap-3 bg-s1 px-3 py-2 text-2xs">
              <span className="min-w-0 text-fg2">
                <b className="font-medium text-fg">{s.family}</b> {s.says}
              </span>
              <span className="text-right text-fg">{GRADE[s.grade]}</span>
            </li>
          ))}
        </ul>
      ) : (
        <Absent why="not-watched" />
      )}
      {late.length > 0 && (
        <ul className="mt-2 grid gap-1">
          {late.map(f => (
            <li key={f.id}>
              <Absent why="late" detail={{ source: f.id.replace(/_/g, ' '), date: f.day ?? undefined }} />
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------- NeighboursRow */
export type Neighbour = { id: string; name: string; level?: Level | null; score?: number | null; now?: NowTier | null }
/* small multiples, ordered by name, never by reading (readings are not ranked across places, rule 2) */
export function NeighboursRow({ neighbours, go, more }: { neighbours: Neighbour[]; go: Go; more?: Route }) {
  if (!neighbours.length) return <p className="text-2xs text-fg3">No land neighbours.</p>
  const rows = [...neighbours].sort((a, b) => a.name.localeCompare(b.name))
  const shown = rows.slice(0, 8)
  return (
    <ul className="flex flex-wrap gap-2" aria-label="Neighbours">
      {shown.map(n => (
        <li key={n.id}>
          <Lnk
            to={{ v: 'country', id: n.id }}
            go={go}
            className="tap inline-flex min-h-8 max-[899px]:min-h-11 items-center gap-2 rounded-r2 border border-line px-3 text-xs text-fg2 hover:border-fg3 hover:text-fg"
          >
            {n.name}
            {n.now && <NowMark now={n.now} word={false} />}
            {n.level && <LevelChip level={n.level} />}
          </Lnk>
        </li>
      ))}
      {rows.length > 8 && (
        <li>
          {more ? (
            <Lnk
              to={more}
              go={go}
              className="tap inline-flex min-h-8 max-[899px]:min-h-11 items-center rounded-r2 px-3 text-xs text-fg2 hover:text-fg"
            >
              +{rows.length - 8}
            </Lnk>
          ) : (
            <span className="inline-flex min-h-8 items-center px-3 text-xs text-fg3">+{rows.length - 8}</span>
          )}
        </li>
      )}
    </ul>
  )
}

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
   without lines inside a card, and a band across the tab of an older page */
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
