import { lazy, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ChevronRight } from 'lucide-react'
import { useSetWalk } from '../app/walk'
import { useReplay } from '../app/replay'
import { countryOf } from '../app/pairs'
import { PLACE_TABS, TAB_WORD } from '../app/address'
import {
  parseGen,
  GROUPS,
  useTheatre,
  useSignals,
  useCountry,
  useCountryFiles,
  summary,
  warningSay,
  countWord,
  gatesSentence,
  wireName,
  figName,
  groupTone,
  stepFixed,
  short,
  fmtZ,
  fmtChange,
  shortDate,
  useCountries,
  usePlaces,
  boardTheatres,
  type Brief,
  type BriefTheatre,
  type Change,
  type CountryFile,
  type LiveMap,
  type PlaceRef,
  type Route,
  type Signal,
  type Theatre,
  type Tell,
  type Group,
  dayWord,
  theatreWord,
  warnChance,
  type WarningRow,
} from '../data/data'
import { GroundTab } from '../pages/ground'
import { kindOf, recordLine, zMark } from '../pages/views'
import { ChangeList, FollowButton, GroupChips, MembersStrip, Part, ReadingBar, SignalRow, tripLine } from './parts'
import { EarlyWarning } from './warning'
import { PlaceHead, PlaceShell, useHeadFocus } from './shell'
import { ThreeFacts, dangerFact } from './facts'
import { MonthTrend, WhatHappened } from './history'
import { Squares } from './context'
import { figures } from '../data/facts'
import { NoSuch } from '../pages/notfound'
import { Spark, Lnk, Failed, Explain, Shape, Tabs, AmberKey, AmberRamp } from '../components/ui'
import { ChartTable } from '../components/charttable'
import { useTravel, calm, useGrow, More } from '../components/pane'
import { reducedMotion } from '../app/settings'

type Go = (r: Route, replace?: boolean) => void
/* Does the 30-day model set this theatre's level? Only when it is active and gives this theatre a chance: a sub-theatre the
   model has not passed for (model.py, "held") keeps its signal-pressure level and carries no chance. */
const modelOn = (b: Brief, t: Theatre) => b.model.active && t.chance?.p != null
const held = (b: Brief, t: Theatre) => b.model.active && t.chance?.p == null
type Tab = (typeof PLACE_TABS)[number]
/* the country's own tabs, on the page the two share; asked for with the country's file, so a tab opens whole */
const country = () => import('./country')
const CountrySignals = lazy(() => country().then(m => ({ default: m.CountrySignals })))
const CountryContext = lazy(() => country().then(m => ({ default: m.CountryContext })))

/* ---------------------------------------------------------------- Theatre */
/* A theatre's page, in the frame every place has (shell.tsx; KESTREL_SPEC.md 8.4): the name with its three facts, five tabs in one order,
   and a body that grows down. Three kinds of theatre share it. Seventeen have signals, tripwires and a history of their own. Eight are
   newer and have none yet, so theirs are read country by country. Thirteen, of either kind, share their name with their one country:
   that country's page is this page (app/pairs.ts), with what is counted for the country alone said as such, never mixed in. */
export function TheatreView({
  id,
  tab,
  wire,
  of,
  brief,
  live,
  go,
  phone = false,
}: {
  id: string
  tab?: string
  /* the tripwire the page was opened at (What changed) */
  wire?: string
  /* the Signals tab: the signals of the country alone */
  of?: 'country'
  brief: Brief
  live?: LiveMap
  go: Go
  phone?: boolean
}) {
  const row = useMemo(() => boardTheatres(brief).find(t => t.id === id), [brief, id])
  const q = useTheatre(row ? id : '')
  const twin = countryOf(id)
  const cq = useCountry(twin ?? '')
  const rp = useReplay(),
    day = rp?.theatres[id] ?? null
  const t = q.data,
    c = twin ? cq.data : undefined
  const waiting = q.isPending || (!!twin && cq.isPending)
  useEffect(() => {
    if (twin) void country().catch(() => {})
  }, [twin])
  const travel = useTravel<HTMLHeadingElement>(id, reducedMotion()),
    focus = useHeadFocus(`theatre/${id}:${waiting}`)
  const pq = usePlaces(),
    places = pq.data?.places
  const [sites, lanes] = useMemo(() => {
    const join = (a: PlaceRef[] = [], b: PlaceRef[] = []) => [...a, ...b.filter(x => !a.some(y => y.id === x.id))]
    return [join(t?.sites, c?.sites), join(t?.lanes, c?.lanes)]
  }, [t, c])
  if (!row) {
    /* on the list of places but not in this run's early warnings: a page that could not be read, not one that does not exist */
    const listed = places?.find(p => p.k === 't' && p.id === id)?.n
    if (pq.isPending) return <Shape kind="theatre" />
    if (!listed) return <NoSuch kind="theatre" id={id} />
    return (
      <PlaceShell
        kind="theatre"
        tid="th"
        crumbs={[['World', { v: 'brief' }], [listed]]}
        back={{ v: 'brief' }}
        go={go}
        name={listed}
        head={null}
        tabs={null}
        tab="now"
        onTab={() => {}}
        state="failed"
        error={new Error('This run has no early warning for it')}
        retry={() => pq.refetch()}
        phone={phone}
      />
    )
  }
  const name = t?.name ?? row.name
  /* a tab with nothing in it is left out; for the seventeen all five are known before the file is here */
  const has = PLACE_TABS.filter(k => k !== 'ground' || !row.newer || sites.length > 0 || lanes.length > 0)
  const sub: Tab = has.find(k => k === tab) ?? 'now'
  const setTab = (s: Tab) => go({ v: 'theatre', id, tab: s }, true)
  /* a newer theatre is in no region's list; its row names the region by id */
  const regionName = brief.regions.find(r => r.theatres.includes(id) || r.id === row.region)?.name || row.region || ''
  const core = t?.members
    ? t.members.filter(m => m.role === 'core').map(m => m.id)
    : (places ?? []).filter(p => p.k === 'c' && p.r === 'core' && p.in?.includes(id)).map(p => p.id)
  const status = t?.status === 'provisional' || t?.status === 'emerging' ? t.status : null
  return (
    <PlaceShell
      kind="theatre"
      tid="th"
      crumbs={[['World', { v: 'brief' }], ...(regionName ? [[regionName] as [string]] : []), [name]]}
      back={{ v: 'brief' }}
      go={go}
      name={name}
      phone={phone}
      aside={<FollowButton id={id} name={name} />}
      tabs={waiting && row.newer ? null : has.map(k => [k, TAB_WORD[k]] as const)}
      tab={sub}
      onTab={setTab}
      state={waiting ? 'loading' : t ? 'ready' : 'failed'}
      error={q.error}
      retry={() => q.refetch()}
      end={{ to: { v: 'brief' }, label: 'Back to World', sub: 'All theatres on the board' }}
      lead={t && <Lead t={t} brief={brief} day={rp && day ? { ...day, day: rp.day } : null} />}
      head={
        <PlaceHead
          kind="theatre"
          kindWord={twin ? 'Theatre and country' : undefined}
          where={regionName}
          name={name}
          state={status ?? 'none'}
          phone={phone}
          headRef={el => {
            travel(el)
            focus.current = el
          }}
          facts={<Facts t={t ?? row} brief={brief} danger={dangerFact(places, core, name, twin)} go={go} />}
          members={
            status && (
              <Lnk to={{ v: 'glossary', term: 'provisional' }} go={go} className="tap lnk text-2xs text-fg2">
                What {status} means
              </Lnk>
            )
          }
        />
      }
    >
      {t && (
        <Suspense fallback={<Shape kind="rows" n={8} />}>
          {sub === 'now' && <Overview t={t} row={row} c={c} core={core} wire={wire} go={go} />}
          {sub === 'signals' &&
            (c ? (
              <TwinSignals t={t} c={c} own={of === 'country'} brief={brief} go={go} phone={phone} />
            ) : t.newer ? (
              <MemberSignals name={name} ids={core} go={go} />
            ) : (
              <TheatreSignals t={t} brief={brief} go={go} phone={phone} />
            ))}
          {sub === 'ground' && (
            <GroundTab id={id} name={name} t={t} sites={sites} lanes={lanes} live={live} brief={brief} go={go} />
          )}
          {sub === 'history' && <History t={t} c={c} core={core} brief={brief} phone={phone} />}
          {sub === 'context' && (
            <>
              <Situation t={t} />
              <Official t={t} />
              {c ? <CountryContext c={c} /> : <Countries ids={core} go={go} />}
            </>
          )}
        </Suspense>
      )}
    </PlaceShell>
  )
}

/* ---------------------------------------------------------------- the head and the lead */
/* the theatre's file, or its brief row while the file loads: both carry what its three facts show */
type FactSource = Pick<Theatre, 'level' | 'levelFrom' | 'now' | 'nowBy'> &
  Partial<Pick<Theatre, 'context' | 'contextChecked'>> & { warning?: Pick<WarningRow, 'state' | 'by' | 'p'> }
function Facts({
  t,
  brief,
  danger,
  go,
}: {
  t: FactSource
  brief: Brief
  danger: ReturnType<typeof dangerFact>
  go: Go
}) {
  const rp = useReplay(),
    day = rp?.theatres[(t as { id?: string }).id ?? ''] ?? null
  const lv = rp && day ? day.level : t.level,
    [what, more] = (t.context ?? '').split(/: (.*)/)
  return (
    <>
      <ThreeFacts
        now={rp ? null : t.now}
        nowSays={rp ? 'Not kept for past days' : what || null}
        nowTitle={
          t.now
            ? `${t.nowBy === 'members' ? 'Counted from recorded deaths and attacks' : 'Set by hand'}${t.contextChecked ? `, ${t.nowBy === 'members' ? 'to' : 'checked'} ${shortDate(t.contextChecked)}` : ''}. It never changes the early warning.`
            : 'No fighting or stand-off is on record for its core countries.'
        }
        next={
          lv
            ? {
                level: lv,
                says: rp ? dayWord(lv, rp.day, brief.warningSince) : theatreWord({ ...t, level: lv }),
                chance: rp ? null : warnChance(t.warning),
              }
            : null
        }
        danger={rp ? null : danger}
        dangerNone={rp ? 'Not kept for past days' : undefined}
        go={go}
      />
      {!rp && more && <p className="mt-1 text-2xs text-fg3">{more}</p>}
    </>
  )
}
/* one or two sentences that answer the page's question before anything else: the answer to its own question where it has one, the
   summary otherwise, and what was lit on a replayed day */
function Lead({
  t,
  brief,
  day,
}: {
  t: Theatre
  brief: Brief
  day: { day: string; level: string | null; wires: string[] | null } | null
}) {
  if (day) {
    const lit = wiresOn(t, day.wires)
    return <p>{daySummary(t.name, day.day, day.level, lit && lit.map(x => wireName(x)), brief.warningSince)}</p>
  }
  if (t.question) return <QuestionLine q={t.question} />
  if (!t.newer) return <p>{summary(t, modelOn(brief, t))}</p>
  return (
    <p>
      {t.warning && warningSay(t.warning)}
      {t.status === 'emerging' &&
        ' This theatre opened on its own, after fighting there crossed a border, and closes after 60 calm days.'}
    </p>
  )
}

/* The question the theatre opens with (config.QUESTIONS) and its one-line answer from a named series. Context: not in the reading. */
function QuestionLine({ q }: { q: NonNullable<Theatre['question']> }) {
  return (
    <p>
      <span className="text-fg2">{q.q}</span> <b className="font-medium">{q.word}</b> {q.say}{' '}
      <span className="whitespace-nowrap font-sans text-2xs text-fg3">
        {q.url ? (
          <a href={q.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
            {(q.label.match(/\(([^)]*)\)\s*$/) || [])[1] || 'source'}
          </a>
        ) : (
          'source'
        )}{' '}
        · {shortDate(q.last.slice(0, 10))} · <Explain k="context">context</Explain>, not scored
      </span>
    </p>
  )
}

/* ---------------------------------------------------------------- Overview */
/* What may be coming and why, the tripwires that are lit, who is involved and what changed. Everything else has its own tab. */
function Overview({
  t,
  row,
  c,
  core,
  wire,
  go,
}: {
  t: Theatre
  row: BriefTheatre
  c?: CountryFile
  core: string[]
  wire?: string
  go: Go
}) {
  const rp = useReplay()
  const others = (c?.members ?? []).filter(m => m.theatre !== t.id)
  const members = (t.members ?? []).filter(m => m.id !== c?.id)
  const land = (c?.neighbours ?? [])
    .filter(n => !members.some(m => m.id === n.id))
    .map(n => ({ id: n.id, name: n.name, level: n.level ?? null, now: n.now ?? null }))
    .sort((a, b) => a.name.localeCompare(b.name))
  return (
    <>
      {/* a replayed day keeps only its level, so the card is today's alone */}
      {t.warning && !rp && (
        <div className="border-b border-line px-5 pb-4 pt-3 max-[899px]:px-4">
          <EarlyWarning w={t.warning} />
        </div>
      )}
      {t.tells.length > 0 && <Wires t={t} row={row} wire={wire} c={c} />}
      {!t.tells.length && c && <OwnWires c={c} name={short(t.name)} alone />}
      {(members.length > 0 || land.length > 0) && (
        <Part title={c ? 'Who else is involved' : 'Who is involved'}>
          <MembersStrip members={members} land={land} go={go} />
          {others.length > 0 && (
            <p className="mt-3 text-2xs leading-relaxed text-fg3">
              {short(t.name)} also counts in {others.length === 1 ? 'the theatre of' : 'the theatres of'}{' '}
              {others.map((m, i) => (
                <span key={m.theatre}>
                  {i > 0 && (i === others.length - 1 ? ' and ' : ', ')}
                  <Lnk to={{ v: 'theatre', id: m.theatre }} go={go} className="tap lnk text-fg2">
                    {short(m.name)}
                  </Lnk>
                </span>
              ))}
              .
            </p>
          )}
        </Part>
      )}
      {!rp && <Changed t={t} c={c} core={core} />}
    </>
  )
}

/* The tripwires (rule 5: the first screen answers). The lit ones are named, each with what set it off and what followed it before; the
   rest are one press away. "2 of 12 lit" is said here, once. */
function Wires({ t: today, row, wire, c }: { t: Theatre; row: BriefTheatre; wire?: string; c?: CountryFile }) {
  const rp = useReplay(),
    day = rp?.theatres[today.id],
    unknown = !!day && !day.wires
  const tells = useMemo(() => {
    if (!day) return today.tells
    const on = new Set((wiresOn(today, day.wires) || []).map(x => x.id))
    return today.tells.map(x => ({ ...x, on: on.has(x.id), date: null, line: undefined }))
  }, [today, day])
  const lit = tells.filter(x => x.on),
    rest = tells.filter(x => !x.on)
  const [all, setAll] = useState(() => !!wire && rest.some(x => x.id === wire))
  const at = useRef<HTMLLIElement>(null)
  useLayoutEffect(() => {
    if (!wire) return
    if (rest.some(x => x.id === wire)) setAll(true)
    requestAnimationFrame(() => at.current?.scrollIntoView({ block: 'nearest', behavior: calm() ? 'auto' : 'smooth' }))
  }, [wire])
  /* the usual count lit at a run here, from the days the record kept (brief.wires) */
  const usual = useMemo(() => {
    const v = (row.wires || [])
      .filter(([d]) => d < (row.wires?.[row.wires.length - 1]?.[0] ?? ''))
      .map(([, ids]) => ids.length)
      .sort((a, b) => a - b)
    return v.length >= 7 ? [v[0], v[v.length - 1]] : null
  }, [row])
  const line = (x: Tell) => (
    <li
      key={x.id}
      ref={x.id === wire ? at : undefined}
      data-wire={x.id}
      data-on={x.on || undefined}
      className={`grid scroll-my-24 grid-cols-[10px_minmax(0,1fr)] gap-x-3 border-t border-line py-2 text-xs leading-snug ${x.id === wire ? '-mx-2 rounded-r1 px-2 outline outline-1 outline-sel' : ''}`}
      title={x.says || undefined}
    >
      <i
        aria-hidden
        className={`mt-1 h-2.5 w-2.5 rounded-full border-[1.5px] ${x.on ? 'border-fg bg-fg' : unknown ? 'border-dashed border-line2' : 'border-line2'}`}
      />
      <span className="min-w-0">
        <b className={`font-medium ${x.on ? 'text-fg' : 'text-fg2'}`}>{wireName(x)}</b>
        <span className="text-fg2">
          {x.on
            ? x.line
              ? `, ${x.line[0].toLowerCase()}${x.line.slice(1)}`
              : rp
                ? `, lit at the run of ${shortDate(rp.day)}`
                : x.date
                  ? `, fired ${shortDate(x.date)}`
                  : ', fired this week'
            : ''}
        </span>
        <span className="mt-0.5 block text-2xs text-fg3">{pastFirings(x)}</span>
      </span>
    </li>
  )
  return (
    <Part
      title={<Explain k="tripwire">Tripwires</Explain>}
      aside={
        unknown ? (
          `not kept for ${shortDate(rp!.day)}`
        ) : (
          <>
            <b className="font-medium text-fg">
              {lit.length} of {tells.length}
            </b>{' '}
            lit{rp ? ` at the run of ${shortDate(rp.day)}` : usual ? ` · usually ${usual[0]} to ${usual[1]}` : ''}
          </>
        )
      }
    >
      {lit.length > 0 ? (
        <ul data-lit className="[&>li:first-child]:border-0 [&>li:first-child]:pt-0">
          {lit.map(line)}
        </ul>
      ) : (
        !unknown && <p className="text-xs text-fg2">None is lit{rp ? '' : ' today'}.</p>
      )}
      {all && <ul data-rest>{rest.map(line)}</ul>}
      {rest.length > 0 && (
        <button
          type="button"
          aria-expanded={all}
          onClick={() => setAll(!all)}
          className="tap mt-1 inline-flex h-8 items-center text-2xs text-fg2 underline decoration-line2 underline-offset-[3px] hover:text-fg pointer-coarse:h-11"
        >
          {all ? 'Show only the lit ones' : `Show all ${tells.length} tripwires`}
        </button>
      )}
      {c && !rp && <OwnWires c={c} name={short(today.name)} />}
    </Part>
  )
}
/* what followed a tripwire's past firings, from its places' own record where it has one */
function pastFirings(x: Tell): string {
  const r = x.placeRecord ?? x.record
  if (!r?.episodes) return recordLine(x) + '.'
  const whose = x.recordOf === 'places' ? ' at its places' : x.recordOf === 'box' ? " (the theatre rule's record)" : ''
  return `An event followed ${r.hits ?? 0} of ${r.episodes} past firings${whose}.`
}
/* the tripwires counted inside the country alone: on a shared page they are said apart from the theatre's, which watch its whole area */
function OwnWires({ c, name, alone = false }: { c: CountryFile; name: string; alone?: boolean }) {
  const seen = (c.tripwires ?? []).filter(x => x.on != null),
    on = seen.filter(x => x.on)
  if (!seen.length) return null
  const say = on.length ? (
    <>
      Counted inside {name} alone,{' '}
      <b className="font-medium text-fg">
        {on.length} of {seen.length}
      </b>{' '}
      {on.length === 1 ? 'is' : 'are'} on:{' '}
      {on.map(x => `${x.short.toLowerCase()}, ${tripLine(x, 'country').toLowerCase()}`).join('; ')}.
    </>
  ) : seen.length === 1 ? (
    `Counted inside ${name} alone, the one tripwire watched there, ${seen[0].short.toLowerCase()}, is not on.`
  ) : (
    `Counted inside ${name} alone, none of the ${seen.length} watched is on.`
  )
  return alone ? (
    <Part title={<Explain k="tripwire">Tripwires</Explain>}>
      <p className="text-2xs leading-normal text-fg2">{say}</p>
    </Part>
  ) : (
    <p data-own-wires className="mt-2 border-t border-line pt-2 text-2xs leading-normal text-fg2">
      {say}
    </p>
  )
}

/* What changed here: the theatre's own, with its country's on a shared page and its countries' on a newer one. A tripwire count of the
   country alone says so, since the theatre has a count of its own. */
function Changed({ t, c, core }: { t: Theatre; c?: CountryFile; core: string[] }) {
  const files = useCountryFiles(t.newer && !c ? core : [])
  const all = c ? [c] : files.flatMap(f => (f.data ? [f.data] : []))
  if (!t.changes && !all.some(f => f.changes)) return null
  const rows: Change[] = [
    ...(t.changes ?? []),
    ...all.flatMap(f =>
      (f.changes ?? []).map(x =>
        c && x.what === 'tripwire' ? { ...x, text: `${x.text} Counted inside ${short(t.name)} alone.` } : x,
      ),
    ),
  ]
  rows.sort((a, b) => b.day.localeCompare(a.day))
  return (
    <Part title="What changed here" aside="the last 7 days">
      <ChangeList changes={rows} from={t.changesFrom ?? all[0]?.changesFrom} />
    </Part>
  )
}

/* the theatre's tripwires lit at a replayed day's run (the ids contract.day_wires kept); null when that day was not kept */
function wiresOn(t: Theatre, ids: string[] | null): Tell[] | null {
  return ids && t.tells.filter(x => ids.includes(x.id))
}
function daySummary(
  name: string,
  day: string,
  level: string | null,
  wires: string[] | null,
  since?: string | null,
): string {
  const d = shortDate(day)
  const a = level
    ? `At the first run of ${d}, ${name} was ${level === 'Normal' ? 'steady' : `at ${dayWord(level, day, since)}`}.`
    : `${name} has no level for ${d}.`
  const b = !wires
    ? ` Which tripwires were lit that day was not kept.`
    : wires.length
      ? ` ${countWord(wires.length)} ${wires.length === 1 ? 'tripwire was' : 'tripwires were'} lit at the run of ${d}: ${wires.map(w => w.toLowerCase()).join(', ')}.`
      : ` No tripwire was lit at the run of ${d}.`
  return a + b
}
/* ---------------------------------------------------------------- Signals */
/* a theatre and its own country: two sets of signals, one at a time. Around it is read over the whole area, its waters and its
   neighbours; alone is read inside the border. */
function TwinSignals({
  t,
  c,
  own,
  brief,
  go,
  phone,
}: {
  t: Theatre
  c: CountryFile
  own: boolean
  brief: Brief
  go: Go
  phone: boolean
}) {
  if (t.newer) return <CountrySignals c={c} go={go} />
  const name = short(t.name)
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 pt-3 max-[899px]:px-4">
        <Tabs
          variant="seg"
          size="sm"
          label={`Which signals of ${name}`}
          tabs={[
            ['around', `Around ${name}`],
            ['alone', `${name} alone`],
          ]}
          value={own ? 'alone' : 'around'}
          onChange={v =>
            go({ v: 'theatre', id: t.id, tab: 'signals', ...(v === 'alone' ? { of: 'country' as const } : {}) }, true)
          }
        />
        <p className="min-w-0 flex-1 basis-[14rem] text-2xs leading-snug text-fg3">
          {own ? 'Read inside its borders.' : 'Read over the whole theatre: its waters, bases and neighbours too.'}
        </p>
      </div>
      {own ? <CountrySignals c={c} go={go} /> : <TheatreSignals t={t} brief={brief} go={go} phone={phone} />}
    </>
  )
}

/* How unusual today's signals are, what makes that up, and the signals themselves with the most unusual first; a kind picked in either
   place filters the list. A label wraps; it is never cut. */
function TheatreSignals({ t, brief, go, phone }: { t: Theatre; brief: Brief; go: Go; phone: boolean }) {
  const q = useSignals()
  const rp = useReplay()
  const [g, setG] = useState<Group | 'all'>('all')
  const all = useMemo(() => (q.data?.signals || []).filter(s => s.theatre === t.id), [q.data, t.id])
  const shown = useMemo(
    () =>
      all
        .filter(s => g === 'all' || s.group === g)
        .sort((a, b) => (b.z == null ? -1 : Math.abs(b.z)) - (a.z == null ? -1 : Math.abs(a.z))),
    [all, g],
  )
  useSetWalk(useMemo(() => shown.map(s => s.id), [shown]))
  const gr = useGrow(shown, 10, 20, g)
  const tr = (t.trend || []).map(x => x[1]),
    last = tr[tr.length - 1],
    before = tr.length >= 8 ? tr[tr.length - 8] : null
  const week = last != null && before != null ? last - before : null
  return (
    <>
      <Part
        title={
          <>
            <Explain k="unusual">Today's signals together</Explain>, 0 to 100{rp ? ', live' : ''}
          </>
        }
        aside={`${t.confidence || 'No'} confidence`}
      >
        <ReadingBar score={t.score} lines={t.levelFrom ? null : (t.lines ?? null)} trend={tr} label={t.name} />
        <p className="mt-2 text-2xs leading-normal text-fg2">
          {t.score != null &&
            `${t.score >= 90 ? 'Very unusual' : t.score >= 50 ? 'Unusual' : 'Near usual'} for these signals${week == null ? '' : `, ${fmtChange(week)} over 7 days`}. `}
          <b className="num font-medium text-fg">{t.signals.strong}</b> <Explain k="strong">strong</Explain> of{' '}
          {t.signals.scored} scored, {t.signals.total} in all. {notAChance(t, brief)}
        </p>
      </Part>
      <MakeUp t={t} brief={brief} picked={g} onPick={k => setG(g === k ? 'all' : k)} phone={phone} />
      <Part title="Most unusual now" aside="SD from usual">
        <GroupChips
          groups={[
            ['all', 'All', all.length] as const,
            ...GROUPS.map(k => [k, k, all.filter(s => s.group === k).length] as const),
          ]}
          value={g}
          onPick={setG}
        />
        {q.isPending ? (
          <Shape kind="rows" n={8} />
        ) : q.isError && !q.data ? (
          <Failed what="the signals" error={q.error} retry={() => q.refetch()} className="my-3" />
        ) : (
          <ul className="mt-1">
            {gr.shown.length === 0 ? (
              <li className="py-3 text-xs text-fg3">No signal for this theatre is scored today.</li>
            ) : (
              gr.shown.map(s => (
                <li key={s.id} className="border-t border-line first:border-0">
                  <UnusualRow s={s} go={go} />
                </li>
              ))
            )}
          </ul>
        )}
        <More more={gr.more} step={gr.step} onClick={gr.grow} label="signals" />
        <Lnk
          to={{ v: 'signals', th: t.id }}
          go={go}
          className="mt-2 inline-flex min-h-8 items-center gap-1 text-2xs text-fg2 hover:text-fg pointer-coarse:min-h-11"
        >
          <span className="underline decoration-line2 underline-offset-[3px]">Open all {all.length} in Signals</span>
          <ChevronRight size={13} aria-hidden />
        </Lnk>
      </Part>
    </>
  )
}
/* what the number is not, and where the level comes from instead */
const notAChance = (t: Theatre, brief: Brief): string =>
  t.levelFrom === 'warning'
    ? "This says how unusual today's signals are, not a chance of war. The early warning comes from betting markets and the count of attacks."
    : t.levelFrom === 'chance'
      ? `This is not the level: that is ${t.name}'s chance of a serious escalation within 30 days, most of it from recent fighting.`
      : t.levelFrom === 'members'
        ? 'This is not a chance of war. Each of its countries has a level of its own.'
        : modelOn(brief, t)
          ? 'This is not a chance of war. The level comes from the 30-day model, which has passed its checks.'
          : held(brief, t)
            ? 'This sets the level and is not a chance of war: the 30-day model has not passed its checks for this theatre.'
            : 'This sets the level and is not a chance of war. The 30-day chance model runs in shadow, on the History tab.'

/* a newer theatre has no signals of its own: each core country's number, and its most unusual signals */
function MemberSignals({ name, ids, go }: { name: string; ids: string[]; go: Go }) {
  const files = useCountryFiles(ids)
  const top = files.map(f =>
    (f.data?.signals ?? [])
      .filter(s => s.z != null)
      .sort((a, b) => Math.abs(b.z!) - Math.abs(a.z!))
      .slice(0, 3),
  )
  useSetWalk(files.flatMap((f, i) => top[i].map(s => `${s.id}.${f.data!.id}`)))
  return (
    <>
      <p className="px-5 pt-3 text-2xs leading-snug text-fg3 max-[899px]:px-4">
        {name} has no signals of its own yet, so these are its core countries', each against its own usual.
      </p>
      {files.map((f, i) =>
        f.data ? (
          <Part
            key={ids[i]}
            title={f.data.name}
            aside={
              <Lnk
                to={{ v: 'country', id: ids[i], tab: 'signals' }}
                go={go}
                className="tap lnk"
              >{`All ${f.data.signals?.length ?? 0} signals`}</Lnk>
            }
          >
            <ReadingBar
              score={f.data.reading?.shown ? f.data.reading.score : null}
              lines={null}
              trend={f.data.reading?.trend.map(p => p[1])}
              label={f.data.name}
            />
            {top[i].length > 0 && (
              <ul className="mt-3">
                {top[i].map(s => (
                  <SignalRow
                    key={s.id}
                    s={s}
                    span="days"
                    place={f.data!.name}
                    to={{ v: 'signal', id: `${s.id}.${f.data!.id}` }}
                    go={go}
                  />
                ))}
              </ul>
            )}
          </Part>
        ) : f.isPending ? (
          <Shape key={ids[i]} kind="rows" n={4} />
        ) : null,
      )}
    </>
  )
}

/* What makes up the reading: each group's share today, its last 60 days as cells (the board's own steps) and its SD today.
   The groups keep the app's one order (GROUPS, audit U6). A row filters the list under it to that group.
   On a phone (audit V8) the 60 days sit under the rows in one strip that shows the last 30, dated at both ends, and scrolls
   sideways for the 30 before. */
function MakeUp({
  t,
  brief,
  picked,
  onPick,
  phone = false,
}: {
  t: Theatre
  brief: Brief
  picked: Group | 'all'
  onPick: (g: Group) => void
  phone?: boolean
}) {
  const sh = t.shares || {}
  const rows = GROUPS.map(g => [g, sh[g] ?? 0] as const)
  const n = Math.max(0, ...GROUPS.map(g => (t.groups[g]?.history || []).slice(-60).length))
  const cols = phone
    ? 'grid grid-cols-[72px_minmax(40px,1fr)_36px_30px] items-center gap-x-3'
    : 'grid grid-cols-[72px_minmax(40px,96px)_36px_minmax(0,1fr)_30px] items-center gap-x-3'
  const strip = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const el = strip.current
    if (el) el.scrollLeft = el.scrollWidth
  }, [n, phone])
  const end = parseGen(brief.generated).getTime(),
    dayAt = (i: number) => new Date(end - (n - 1 - i) * 864e5).toISOString().slice(0, 10)
  const cells = (h: (number | null)[]) => (
    <span
      className="grid h-2 gap-px"
      aria-hidden
      style={{ gridTemplateColumns: `repeat(${Math.max(h.length, 1)}, minmax(0,1fr))` }}
    >
      {h.map((z, i) => (
        <i key={i} className="rounded-r1" style={{ background: groupTone(z) }} />
      ))}
    </span>
  )
  /* the strips' values, a day to a row, newest first: what the cells draw but do not print */
  const table = n > 0 && (
    <ChartTable
      label={`${short(t.name)}, each group's distance from usual, last ${n} days`}
      head={['Day', ...GROUPS]}
      rows={Array.from({ length: n }, (_, k) => {
        const i = n - 1 - k
        return [
          shortDate(dayAt(i)),
          ...GROUPS.map(g => {
            const h = (t.groups[g]?.history || []).slice(-60),
              z = h[i - (n - h.length)]
            return z == null ? '–' : stepFixed(z)
          }),
        ]
      })}
      note="In SD from each group's usual level; – no data that day."
      phone={phone}
      width={440}
    />
  )
  return (
    <Part
      title={<Explain k="group">What makes up today's signals</Explain>}
      aside={
        phone ? (
          'share · SD today'
        ) : (
          <span className="flex items-center justify-end gap-3">
            <span>{n || 60} days</span>
            {n > 0 && <AmberRamp />}
            <span>SD</span>
            {table}
          </span>
        )
      }
    >
      <ul>
        {rows.map(([g, p]) => {
          const d = t.groups[g],
            h = (d?.history || []).slice(-60)
          return (
            <li key={g}>
              <button
                type="button"
                onClick={() => onPick(g)}
                aria-pressed={picked === g}
                title={`Show only the ${g} signals below`}
                className={`${cols} -mx-2 min-h-6 pointer-coarse:min-h-11 w-[calc(100%+16px)] rounded-r1 px-2 text-left text-xs transition-colors duration-hover hover:bg-s3 ${picked === g ? 'bg-s3' : ''}`}
              >
                <span className="text-fg">{g}</span>
                <span className="relative h-1.5 rounded-r1 bg-z0" aria-hidden>
                  <i
                    className="absolute inset-y-0 left-0 rounded-r1 bg-fg2"
                    style={{ width: `${Math.max(p, p > 0 ? 2 : 0)}%` }}
                  />
                </span>
                <span className="num text-right text-fg">{Math.round(p)}%</span>
                {!phone && cells(h)}
                <span className="num text-right text-fg2">{d?.z == null ? '–' : stepFixed(d.z)}</span>
                <span className="sr-only">{`: ${Math.round(p)}% of the score, ${d?.z == null ? 'no data today' : `${stepFixed(d.z)} standard deviations from usual today`}. Show only its signals.`}</span>
              </button>
            </li>
          )
        })}
      </ul>
      {phone && n > 0 && (
        <div className="mt-2 border-t border-line pt-2">
          <div className="mb-1 flex items-center justify-between gap-3 text-2xs text-fg3">
            <span>
              Last {n} days{n > 30 ? '; scroll back for the earlier days' : ''}
            </span>
            {table}
          </div>
          <div ref={strip} className="scroll-thin overflow-x-auto pb-1" aria-hidden>
            <div style={{ width: n > 30 ? `${(n / 30) * 100}%` : '100%' }}>
              <div className="grid gap-1">
                {rows.map(([g]) => (
                  <div key={g}>{cells((t.groups[g]?.history || []).slice(-60))}</div>
                ))}
              </div>
              <div className="mt-1 flex font-mono text-2xs text-fg3">
                {n > 30 && (
                  <>
                    <span className="flex-1">{shortDate(dayAt(0))}</span>
                    <span className="flex-1 text-right">{shortDate(dayAt(n - 31))}</span>
                  </>
                )}
                <span className="flex-1 pl-1">{shortDate(dayAt(Math.max(0, n - 30)))}</span>
                <span className="flex-1 text-right">{shortDate(dayAt(n - 1))}</span>
              </div>
            </div>
          </div>
          <AmberKey brief className="mt-1" />
        </div>
      )}
    </Part>
  )
}

function UnusualRow({ s, go }: { s: Signal; go: Go }) {
  const z = s.z,
    w = z == null ? 0 : Math.min(50, Math.abs(z) * 10)
  return (
    <Lnk
      to={{ v: 'signal', id: s.id }}
      go={go}
      className="group grid min-h-[47px] grid-cols-[minmax(0,1fr)_72px_64px_40px] items-center gap-3 py-1"
    >
      <span className="min-w-0">
        <span className="block text-xs leading-tight text-fg [overflow-wrap:anywhere] group-hover:underline group-hover:decoration-line2 group-hover:underline-offset-[3px]">
          {s.label}
        </span>
        <span className="block text-2xs text-fg3">
          {kindOf(s)}
          {s.lagging ? ' · confirms' : ''}
          {s.stale ? ' · last good copy' : ''}
        </span>
      </span>
      <Spark v={s.spark} w={72} h={22} stroke="var(--fg3)" dot={zMark(z)} variant="line" />
      <span className="relative h-1 rounded-full bg-z0" aria-hidden>
        <i className="absolute inset-y-0 w-px bg-fg3" style={{ left: '50%' }} />
        {z != null && (
          <i
            className="absolute inset-y-0 rounded-full"
            style={{ background: zMark(z), left: z < 0 ? `${50 - w}%` : '50%', width: `${w}%` }}
          />
        )}
      </span>
      <span className="num text-right text-2xs font-medium text-fg">{fmtZ(z)}</span>
    </Lnk>
  )
}

/* ---------------------------------------------------------------- History */
/* its last 30 days, every past event since 2018, and the test model's line; a newer theatre's 30 days are its countries' */
function History({
  t,
  c,
  core,
  brief,
  phone,
}: {
  t: Theatre
  c?: CountryFile
  core: string[]
  brief: Brief
  phone: boolean
}) {
  const files = useCountryFiles(t.newer && !c ? core : [])
  const on = !t.newer && modelOn(brief, t)
  const rows = t.history.filter((x): x is [string, number, number, string] => x[1] != null && Number.isFinite(x[1]))
  const last = rows[rows.length - 1],
    p = t.chance?.p,
    pct = (x: number) => `${Math.round(x * 100)}%`
  const trend = t.trend?.length ? t.trend : c?.reading?.shown ? c.reading.trend : []
  const events = t.events.length ? t.events : (c?.events ?? [])
  return (
    <>
      <MonthTrend name={t.name} trend={trend} phone={phone} />
      {files.some(f => f.data?.reading?.shown) && (
        <Part title="Its countries' signals, 0 to 100, over the last 30 days">
          <ul className="grid gap-3 pt-1">
            {files.map(
              f =>
                f.data?.reading?.shown && (
                  <li
                    key={f.data.id}
                    className="grid grid-cols-[8rem_minmax(0,1fr)_2rem] items-center gap-3 text-xs text-fg2"
                  >
                    <span>{f.data.name}</span>
                    <Spark
                      v={f.data.reading.trend.map(x => x[1])}
                      w="fill"
                      h={28}
                      variant="trend"
                      label={`${f.data.name}: signals, 30 days`}
                    />
                    <span className="num text-right text-fg">
                      {f.data.reading.score == null ? '–' : Math.round(f.data.reading.score)}
                    </span>
                  </li>
                ),
            )}
          </ul>
        </Part>
      )}
      <WhatHappened events={events} through={brief.eventsThrough} warning={t.warning} name={t.name} />
      {rows.length > 1 && (
        <Part
          title={
            <>
              <Explain k="standing">The test model against its usual</Explain>, since {shortDate(rows[0][0])}
            </>
          }
          aside={
            <span className="num">
              <b className="font-medium text-fg">{last[1].toFixed(2)}×</b> usual, today
            </span>
          }
        >
          <Spark
            v={rows.map(x => x[1])}
            w="fill"
            h={48}
            variant="line"
            label={`The test model against its usual since ${shortDate(rows[0][0])}, from ${rows[0][1]} to ${last[1]} times the usual chance.`}
          />
          <p className="mt-1 text-2xs leading-normal text-fg3">
            {p == null
              ? held(brief, t)
                ? 'The 30-day model has passed its checks overall but not yet for this theatre.'
                : 'The model gives no chance here today.'
              : `${on ? 'Model' : 'Shadow model'}: ${pct(p)} chance in 30 days${t.chance.usual != null ? `, against a usual ${pct(t.chance.usual)}` : ''}.`}{' '}
            {gatesSentence(brief.model.gates, on)}
          </p>
        </Part>
      )}
    </>
  )
}

/* ---------------------------------------------------------------- Situation */
/* The theatre's context numbers (contract.situation): each with its value, its change over 7 days, a
   strip of its usual range with today's mark, and its source. Grey and tagged: none of them is in the reading. */
const fmtN = (x: number) =>
  Math.abs(x) >= 100
    ? Math.round(x).toLocaleString('en-GB')
    : Math.abs(x) >= 10
      ? x.toFixed(0)
      : x.toFixed(1).replace(/\.0$/, '')
function Situation({ t }: { t: Theatre }) {
  const L = useMemo(() => figures(t.situation || []), [t])
  if (!L.length) return null
  return (
    <Part
      title="Situation"
      aside={
        <>
          <Explain k="context">context</Explain>, not scored
        </>
      }
    >
      <ul className="grid grid-cols-2 gap-2 @min-[560px]:grid-cols-3 @min-[860px]:grid-cols-4">
        {L.map(c => {
          const u = c.usual,
            /* the figure the theatre's question answers from is given as the question gives it, the mean of the last week, with
               the newest day under it */
            week = t.question?.series === c.id && t.question.value != null ? t.question.value : null,
            v = week ?? c.value,
            hi = u ? Math.max(u.high, v) * 1.1 || 1 : 1
          return (
            <li key={c.id} className="flex min-w-0 flex-col gap-0.5 rounded-r2 border border-line bg-s1 px-3 py-2">
              <span className="flex items-baseline gap-2">
                <b className="num text-lg font-medium leading-none tracking-tighter">{fmtN(v)}</b>
                {week == null && c.change7 != null && c.change7 !== 0 && (
                  <span className="num text-2xs text-fg3">
                    {(c.change7 > 0 ? '+' : '−') + fmtN(Math.abs(c.change7))} in 7 d
                  </span>
                )}
              </span>
              <span className="text-2xs leading-snug text-fg2" title={c.label}>
                {figName(c)}
                {week != null && `, past week`}
              </span>
              {(week != null || c.also.length > 0) && (
                <span className="text-2xs leading-snug text-fg3">
                  {[
                    ...(week != null ? [`${fmtN(c.value)} on ${shortDate(c.last.slice(0, 10))}`] : []),
                    ...c.also.map(a => `${a.source} counts ${fmtN(a.value)} on ${shortDate(a.last.slice(0, 10))}`),
                  ].join('. ')}
                  .
                </span>
              )}
              <span className="flex-1" />
              {u ? (
                <span className="relative mt-1 block h-1 rounded-full bg-z0" aria-hidden>
                  <i
                    className="absolute inset-y-0 rounded-full bg-line2"
                    style={{ left: `${(u.low / hi) * 100}%`, right: `${100 - (u.high / hi) * 100}%` }}
                  />
                  <i
                    className="absolute -inset-y-1 w-[2px] bg-fg"
                    style={{ left: `${Math.min(99, (v / hi) * 100)}%` }}
                  />
                </span>
              ) : (
                <span className="mt-1 block border-t border-dashed border-line2" aria-hidden />
              )}
              {/* nothing here is cut (audit U5): the usual range and the source's own name wrap to a second line when they must */}
              <span className="text-2xs leading-snug text-fg3 [overflow-wrap:anywhere]">
                {u ? (
                  <span className="num whitespace-nowrap">
                    usual {fmtN(u.median)} ({fmtN(u.low)}–{fmtN(u.high)})
                  </span>
                ) : (
                  'no usual level yet'
                )}
              </span>
              <span
                className="text-2xs leading-snug text-fg3 [overflow-wrap:anywhere]"
                title={shortDate(c.last.slice(0, 10))}
              >
                {c.url ? (
                  <a href={c.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                    {c.source || 'source'}
                  </a>
                ) : (
                  c.source || 'source'
                )}
              </span>
            </li>
          )
        })}
      </ul>
    </Part>
  )
}
/* the official word: each government step, its value and its date */
function Official({ t }: { t: Theatre }) {
  if (!t.official.length) return null
  return (
    <Part title="Official word" aside="government steps, as published">
      <dl className="grid gap-px overflow-hidden rounded-r2 border border-line bg-line">
        {t.official.map(o => (
          <div key={o.id} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] gap-3 bg-s1 px-3 py-2">
            <dt className="text-2xs leading-snug text-fg2">{o.name}</dt>
            <dd className="text-2xs font-medium leading-snug text-fg">{o.value.split(';')[0]}</dd>
            <dd className="num text-2xs leading-snug text-fg3">{shortDate(o.date)}</dd>
          </div>
        ))}
      </dl>
    </Part>
  )
}
/* its core countries' travel advice and official alerts, each a door to the country's own Context tab, where they are given in full */
function Countries({ ids, go }: { ids: string[]; go: Go }) {
  const all = useCountries(true).data?.countries
  const rows = ids.flatMap(id => all?.find(r => r.id === id) ?? [])
  if (!rows.length) return null
  return (
    <Part title="Travel advice and alerts" aside="its core countries">
      <ul className="grid gap-px overflow-hidden rounded-r2 border border-line bg-line">
        {rows.map(r => (
          <li key={r.id} className="bg-s1">
            <Lnk
              to={{ v: 'country', id: r.id, tab: 'context' }}
              go={go}
              className="grid min-h-10 grid-cols-[minmax(0,1fr)_auto_7rem] items-center gap-3 px-3 py-2 text-xs text-fg hover:bg-s2 pointer-coarse:min-h-11"
            >
              {r.name}
              <Squares
                level={r.advice}
                label={r.advice ? `highest travel advice level ${r.advice} of 4` : 'no travel advice'}
              />
              <span className="text-right text-2xs text-fg2">
                {r.alerts ? `${r.alerts} ${r.alerts === 1 ? 'alert' : 'alerts'} open` : 'No alert open'}
              </span>
            </Lnk>
          </li>
        ))}
      </ul>
    </Part>
  )
}
