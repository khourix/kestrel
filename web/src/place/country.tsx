/* A country's dossier (KESTREL_SPEC.md 8.3): it opens beside World's map, which flies to the country's box. Head, lead sentence,
   then five tabs: Overview, Signals, Ground, History, Context. Everything comes from data/v1/country/<iso3>.json as the contract
   wrote it; the page composes no sentence of its own beyond saying what is missing. The reading, its lines and its level stay
   hidden until the country gate passes (reading.shown), as design rule 4 asks. */
import { useMemo, useState } from 'react'
import { Lnk, Door, Spark, Tabs } from '../components/ui'
import { ChartTable } from '../components/charttable'
import {
  useBrief,
  useCountry,
  usePlaces,
  useTheatre,
  briefTells,
  wireName,
  type LiveMap,
  shortDate,
  short,
  DOMAIN_GROUP,
  GROUP_ORDER,
  type CountryFile,
  type CountrySignal,
  type DomainGroup,
  type Route,
  chanceWord,
  CONTINENT,
} from '../data/data'
import { NAME } from '../data/brand'
import { NoSuch } from '../pages/notfound'
import { AdviceRows, AlertRows, Missing, OutlookRows, monthName, opening } from './context'
import { PlaceHead, PlaceShell, useHeadFocus, type HeadState } from './shell'
import { ThreeFacts, nextFact } from './facts'
import {
  Absent,
  ChangeList,
  GroupStrips,
  ReadingBar,
  NeighboursRow,
  Part,
  SightBlock,
  SignalRow,
  TripwirePanel,
  type Span,
  FollowButton,
} from './parts'
import { followKey } from '../app/follow'

import { useSetWalk } from '../app/walk'
type Go = (r: Route, replace?: boolean) => void
export const COUNTRY_TAB_WORD: Record<string, string> = {
  now: 'Overview',
  signals: 'Signals',
  ground: 'Ground',
  history: 'History',
  context: 'Context',
}
type Tab = 'now' | 'signals' | 'ground' | 'history' | 'context'
const TABS: Tab[] = ['now', 'signals', 'ground', 'history', 'context']
const SPANS = [
  ['days', '30 days'],
  ['year', 'Year'],
  ['all', 'All'],
] as const
const ROLE_WORD = { core: 'Core member', party: 'Party', neighbour: 'Neighbour' } as const

/* the head's state. A place that can't be read says so whether or not the gate has passed: that is a fact about coverage, not
   about the gate. Only a score that exists and is hidden reads "switched off". */
export const headState = (c: Pick<CountryFile, 'reading'>): HeadState =>
  c.reading?.score == null ? 'not-enough' : c.reading.shown ? 'shown' : 'switched-off'

export function CountryDossier({
  id,
  tab,
  go,
  live,
  phone = false,
}: {
  id: string
  tab?: string
  go: Go
  live?: LiveMap
  phone?: boolean
}) {
  const q = useCountry(id)
  const sub: Tab = (TABS as string[]).includes(tab || '') ? (tab as Tab) : 'now'
  const c = q.data
  const headRef = useHeadFocus(`${id}:${!!c}`)
  const setTab = (t: Tab) => go({ v: 'country', id, tab: t }, true)
  /* until its file comes, its name from the list of places; before that, a still bar, never the code */
  const places = usePlaces().data?.places
  const listed = places?.find(p => p.k === 'c' && p.id === id)?.n
  const name = c?.name ?? listed ?? 'Country'
  const crumbs: [string, Route?][] = [
    ['World', { v: 'brief' }],
    ['Countries', { v: 'places', q: { kind: 'country' } }],
    [name],
  ]
  const tabs = TABS.map(t => [t, COUNTRY_TAB_WORD[t]] as const)
  const next = nextFact(
    places,
    (c?.members ?? []).filter(m => m.role === 'core').map(m => m.theatre),
    name,
  )
  const notFound = !c && q.error && /404/.test(String((q.error as Error)?.message ?? q.error))
  const common = { kind: 'country' as const, tid: 'ct', crumbs, back: { v: 'brief' } as Route, go, name, tabs, phone }
  if (notFound && !listed && places) return <NoSuch kind="country" id={id} />
  if (q.isPending)
    return (
      <PlaceShell
        {...common}
        state="loading"
        tab={sub}
        onTab={setTab}
        head={<PlaceHead kind="country" name={listed ?? ''} state="loading" phone={phone} />}
      />
    )
  if (!c)
    return (
      <PlaceShell
        {...common}
        state={notFound ? 'notfound' : 'failed'}
        error={q.error}
        retry={() => q.refetch()}
        tab={sub}
        onTab={setTab}
        head={null}
      />
    )
  const rd = c.reading
  const state = headState(c)
  return (
    <PlaceShell
      {...common}
      aside={<FollowButton id={followKey('c', c.id)} name={c.name} />}
      tab={sub}
      onTab={setTab}
      lead={c.lead || opening(c)}
      head={
        <PlaceHead
          kind="country"
          where={CONTINENT[c.continent]}
          name={c.name}
          headRef={headRef}
          state={state}
          phone={phone}
          facts={
            <ThreeFacts
              now={c.now?.tier}
              next={next}
              danger={state !== 'switched-off' && rd?.level ? { level: rd.level, chance: rd.chance } : null}
              dangerNone={state === 'switched-off' ? 'Not yet switched on' : undefined}
              go={go}
            />
          }
        />
      }
    >
      {sub === 'now' && <OverviewTab c={c} go={go} />}
      {sub === 'signals' && <SignalsTab c={c} go={go} />}
      {sub === 'ground' && <GroundTab c={c} go={go} live={live} />}
      {sub === 'history' && <HistoryTab c={c} phone={phone} />}
      {sub === 'context' && <ContextTab c={c} />}
      <div className="px-5 pb-5 max-[899px]:px-4">
        {sub !== 'context' ? (
          <Door
            to={{ v: 'country', id, tab: TABS[TABS.indexOf(sub) + 1] }}
            go={go}
            label={`${c.name}: ${COUNTRY_TAB_WORD[TABS[TABS.indexOf(sub) + 1]]}`}
          />
        ) : (
          <Door
            to={{ v: 'places', q: { kind: 'country' } }}
            go={go}
            label="All countries"
            sub="Advice and alerts everywhere"
          />
        )}
      </div>
    </PlaceShell>
  )
}

/* the level is the escalation chance (docs/ROLLUP.md, round 2), the bar the reading against the country's own usual */
const chanceNote = (p: number) =>
  `How unusual today's signals are, from 0 to 100. It is not the standing danger: that is the chance of a serious escalation within 30 days, ${chanceWord(p)}, most of it from recent fighting and past escalations.`

/* ---------------------------------------------------------------- Overview */
function OverviewTab({ c, go }: { c: CountryFile; go: Go }) {
  const rd = c.reading
  return (
    <>
      <Part title="Kinds of signal" aside={rd ? `${rd.domains.length} of 5 watched here` : undefined}>
        {rd ? (
          <>
            <GroupStrips domains={rd.domains} missing={rd.missing} />
            {rd.why && <p className="mt-2 text-2xs text-fg3">{rd.why}</p>}
          </>
        ) : (
          <Absent why="not-enough" detail={{ have: 'no kind of signal read yet' }} />
        )}
      </Part>
      <Part title="Tripwires">
        {c.tripwires ? (
          <TripwirePanel rows={c.tripwires} scope="country" />
        ) : (
          <Absent why="not-watched" detail={{ what: 'Tripwires', source: 'the place replay', name: c.name }} />
        )}
        {(c.members || [])
          .filter(m => m.role === 'core')
          .map(m => (
            <TheatreWires key={m.theatre} id={m.theatre} country={c.name} go={go} />
          ))}
      </Part>
      {c.changes && (
        <Part title="What changed here" aside="the last 7 days">
          <ChangeList changes={c.changes} from={c.changesFrom} />
        </Part>
      )}
      <Part title="Neighbours" aside="by name">
        <NeighboursRow neighbours={c.neighbours} go={go} more={{ v: 'places', q: { kind: 'country' } }} />
      </Part>
      {((c.members && c.members.length > 0) || (c.lanes && c.lanes.length > 0)) && (
        <Part title="Where it sits">
          <ul className="grid gap-1 text-xs">
            {(c.members || []).map(m => (
              <li key={m.theatre}>
                <Lnk
                  to={{ v: 'theatre', id: m.theatre }}
                  go={go}
                  className="lnk inline-flex min-h-6 min-w-6 items-center max-[899px]:min-h-11 max-[899px]:min-w-11"
                >
                  {short(m.name)}
                </Lnk>
                <span className="text-fg3"> · {ROLE_WORD[m.role].toLowerCase()}</span>
              </li>
            ))}
            {(c.lanes || []).map(l => (
              <li key={l.id}>
                <LaneLink id={l.id} name={l.name} go={go} />
                <span className="text-fg3"> · sea lane off its coast</span>
              </li>
            ))}
          </ul>
        </Part>
      )}
    </>
  )
}

/* What is lit in a theatre the country is at the core of. A theatre's tripwires watch its whole area, so one can be lit beside a
   country whose own are all off: it is named here with the place that lit it, and never counted as the country's. */
function TheatreWires({ id, country, go }: { id: string; country: string; go: Go }) {
  const row = useBrief().data?.theatres.find(t => t.id === id)
  const t = useTheatre(row?.tellsOn ? id : '').data
  if (!row) return null
  const name = short(row.name)
  const lit = (t?.tells ?? briefTells(row.tellsLit)).filter(x => x.on)
  return (
    <div className="mt-3 border-t border-line pt-2" data-theatre-wires={id}>
      <p className="text-2xs text-fg2">
        <b className="font-medium text-fg">
          {lit.length ? `${lit.length} lit` : 'None lit'} in the {name === country ? 'wider ' : ''}
          {name} theatre
        </b>
        {lit.length > 0 && `, not counted as ${country}'s own`}
      </p>
      {lit.length > 0 && (
        <ul className="mt-1 grid gap-1">
          {lit.map(x => (
            <li key={x.id} className="flex items-baseline gap-2 text-2xs" title={x.says || undefined}>
              <i aria-hidden className="h-2 w-2 shrink-0 self-center rounded-full border border-fg bg-fg" />
              <span className="min-w-0 text-fg3">
                <b className="font-medium text-fg">{wireName(x)}</b>
                {x.line ? x.line.replace(/^On/, '') : x.date ? `, last met ${shortDate(x.date)}` : ''}
              </span>
            </li>
          ))}
        </ul>
      )}
      <Lnk to={{ v: 'theatre', id }} go={go} className="tap lnk mt-1 inline-block text-2xs text-fg2">
        See the {name} theatre
      </Lnk>
    </div>
  )
}

/* ---------------------------------------------------------------- Signals */
function SignalsTab({ c, go }: { c: CountryFile; go: Go }) {
  const [span, setSpan] = useState<Span>('days')
  const late = new Set((c.health?.families || []).filter(f => f.late).map(f => f.id))
  const groups = useMemo(() => {
    const by = new Map<DomainGroup | 'sight', CountrySignal[]>()
    for (const s of c.signals || []) {
      const k = s.role === 'sight' || !s.group ? 'sight' : s.group
      by.set(k, [...(by.get(k) || []), s])
    }
    return [...GROUP_ORDER, 'sight' as const].filter(k => by.has(k)).map(k => [k, by.get(k)!] as const)
  }, [c.signals])
  useSetWalk(useMemo(() => groups.flatMap(([, xs]) => xs.map(x => `${x.id}.${c.id}`)), [groups, c.id]))
  if (!c.signals?.length)
    return (
      <Part title="Signals">
        <Absent why="not-watched" />
      </Part>
    )
  const missing = (c.reading?.missing || []).map(d => DOMAIN_GROUP[d])
  return (
    <>
      <div className="flex items-center justify-between gap-3 px-5 pt-3 max-[899px]:px-4">
        <p className="text-2xs text-fg3">Each against its own usual, never against another country.</p>
        <Tabs tabs={SPANS} value={span} onChange={setSpan} label="How far back the lines go" variant="seg" size="sm" />
      </div>
      <Part title="Today's signals together">
        {c.reading?.score != null && c.reading.shown ? (
          <ReadingBar
            score={c.reading.score}
            lines={c.reading.levelFrom === 'chance' ? null : c.reading.lines}
            trend={c.reading.trend.map(p => p[1])}
            label={c.name}
          />
        ) : (
          <p className="text-xs text-fg2">
            {c.reading?.score == null ? 'Not enough signals to score' : 'Not yet switched on'}
          </p>
        )}
        {c.reading?.levelFrom === 'chance' && c.reading.chance != null && (
          <p className="mt-2 max-w-prose text-2xs text-fg2">{chanceNote(c.reading.chance)}</p>
        )}
      </Part>
      {groups.map(([k, xs]) => (
        <Part key={k} title={k === 'sight' ? 'Sight only' : k} aside={`${xs.length}`}>
          <ul>
            {xs.map(s => (
              <SignalRow
                key={s.id}
                s={s}
                span={span}
                place={c.name}
                late={late.has(s.id)}
                to={{ v: 'signal', id: `${s.id}.${c.id}` }}
                go={go}
              />
            ))}
          </ul>
        </Part>
      ))}
      {missing.length > 0 && (
        <Part title="Not watched here">
          <p className="text-2xs text-fg2">
            {missing.join(', ')}: no live signal for {c.name}, so these groups add nothing to its score.
          </p>
        </Part>
      )}
    </>
  )
}

const LaneLink = ({ id, name, go }: { id: string; name: string; go: Go }) => (
  <Lnk
    to={{ v: 'lane', id }}
    go={go}
    className="lnk inline-flex min-h-6 min-w-6 items-center max-[899px]:min-h-11 max-[899px]:min-w-11"
  >
    {name}
  </Lnk>
)

/* ---------------------------------------------------------------- Ground */
function GroundTab({ c, go, live }: { c: CountryFile; go: Go; live?: LiveMap }) {
  const sites = c.sites || []
  /* a site opens its page when the run watched it (map/live.json's bases); the rest are named only, until site pages come (K7) */
  const open = new Set((live?.bases || []).map(b => b.id))
  return (
    <>
      <Part title="On the map" aside="beside this dossier">
        <p className="text-2xs leading-snug text-fg2">
          The map is fitted to {c.name}: fire detections, official alerts, the sites the satellites watch and incidents
          at sea, where those layers are on.
        </p>
      </Part>
      <Part title="Sites" aside={sites.length ? `${sites.length}` : undefined}>
        {sites.length ? (
          <ul className="grid gap-px overflow-hidden rounded-r2 border border-line bg-line">
            {sites.map(s => (
              <li key={s.id} className="bg-s1">
                {open.has(s.id) ? (
                  <Lnk
                    to={{ v: 'site', id: s.id }}
                    go={go}
                    className="flex min-h-10 items-center px-3 py-2 text-xs text-fg hover:bg-s2 max-[899px]:min-h-11"
                  >
                    {s.name}
                  </Lnk>
                ) : (
                  <span className="flex min-h-10 items-center px-3 py-2 text-xs text-fg2">{s.name}</span>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-2xs text-fg3">No site the satellites watch is in {c.name}.</p>
        )}
      </Part>
      {c.lanes && c.lanes.length > 0 && (
        <Part title="Sea lanes off its coast">
          <ul className="flex flex-wrap gap-x-4 text-xs">
            {c.lanes.map(l => (
              <li key={l.id}>
                <LaneLink id={l.id} name={l.name} go={go} />
              </li>
            ))}
          </ul>
        </Part>
      )}
    </>
  )
}

/* ---------------------------------------------------------------- History */
function HistoryTab({ c, phone }: { c: CountryFile; phone: boolean }) {
  const rd = c.reading
  const year = new Date(Date.parse(c.generated.slice(0, 10) + 'T00:00Z') - 365 * 864e5).toISOString().slice(0, 10)
  const events = (c.events || []).filter(e => e.date >= year)
  const fired = (c.tripwires || []).filter(t => t.on)
  const reading = (c.signals || []).filter(s => s.role === 'reading' && s.live !== false && (s.weeks?.length ?? 0) > 1)
  return (
    <>
      {rd?.shown && rd.score != null ? (
        <Part
          title="Signals, 0 to 100, over the last 30 days"
          aside={
            <ChartTable
              label={`${c.name}: signals, 0 to 100, over the last 30 days`}
              head={['Day', 'Signals']}
              rows={rd.trend.map(([d, v]) => [d, v == null ? null : Math.round(v)])}
              phone={phone}
              flat
            />
          }
        >
          <Spark v={rd.trend.map(p => p[1])} w="fill" h={64} variant="trend" label={`${c.name}: signals, 30 days`} />
        </Part>
      ) : (
        <Part
          title="Its scored signals, the last year"
          aside={
            reading.length ? (
              <ChartTable
                label={`${c.name}: weekly means`}
                head={['Week', ...reading.map(s => s.label)]}
                rows={(reading[0].weeks || []).map(([w], i) => [w, ...reading.map(s => s.weeks?.[i]?.[1] ?? null)])}
                phone={phone}
                flat
              />
            ) : undefined
          }
        >
          {reading.length ? (
            <ul className="grid gap-2">
              {reading.map(s => (
                <li key={s.id} className="grid grid-cols-[12rem_minmax(0,1fr)] items-center gap-3 text-2xs">
                  <span className="truncate text-fg2">{s.label}</span>
                  <Spark
                    v={(s.weeks || []).map(p => p[1])}
                    w="fill"
                    h={22}
                    variant="line"
                    label={`${c.name}: ${s.label}, the last year`}
                  />
                </li>
              ))}
            </ul>
          ) : (
            <Absent why="not-enough" detail={{ have: 'no signal with a year of weeks' }} />
          )}
        </Part>
      )}
      <Part title="Events here, the last year" aside={`from the labelled record`}>
        {events.length ? (
          <ul className="grid gap-1">
            {events.map((e, i) => (
              <li key={i} className="flex gap-3 border-t border-line pt-1 text-2xs">
                <span className="num w-12 shrink-0 text-happened">{shortDate(e.date)}</span>
                <span className="min-w-0 text-fg2">{e.text}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-2xs text-fg3">No labelled event named {c.name} in the last year.</p>
        )}
      </Part>
      <Part title="Tripwires on">
        {fired.length ? (
          <ul className="grid gap-1 text-2xs text-fg2">
            {fired.map(t => (
              <li key={t.id}>
                <b className="font-medium text-fg">{t.short}</b> since {shortDate(t.since || t.date || '')}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-2xs text-fg3">None on now.</p>
        )}
      </Part>
    </>
  )
}

/* ---------------------------------------------------------------- Context */
function ContextTab({ c }: { c: CountryFile }) {
  const n = c.now
  return (
    <>
      <Part title="Now" aside={n?.month ? `to ${monthName(n.month)}` : undefined}>
        {n ? (
          <div className="text-2xs leading-snug text-fg2">
            {n.line ? <p className="text-xs text-fg">{n.line}</p> : <p>No word for {c.name} yet.</p>}
            <p className="mt-1">
              UCDP counted {n.counts.deaths_state_12m.toLocaleString('en-GB')} deaths in state-based fighting in 12
              months
              {n.counts.ucdp_month ? `, to ${monthName(n.counts.ucdp_month)}` : ''}
              {n.counts.acled_violence != null
                ? `. ACLED counted ${n.counts.acled_violence.toLocaleString('en-GB')} violent events${n.counts.acled_month ? ` in ${monthName(n.counts.acled_month)}` : ''}${n.counts.acled_usual != null ? `, against a usual of ${n.counts.acled_usual.toLocaleString('en-GB')}` : ''}`
                : ''}
              .
            </p>
          </div>
        ) : (
          <Absent why="not-watched" />
        )}
      </Part>
      <Part title="Travel advice" aside="four governments, in their own words">
        <AdviceRows advice={c.advice} />
        <Missing sources={c.sources} keys={['travel_us', 'travel_uk', 'travel_ca', 'travel_de']} />
      </Part>
      <Part title="Official alerts" aside={c.alerts.length ? `${c.alerts.length} open` : undefined}>
        {c.alerts.length ? (
          <AlertRows alerts={c.alerts} />
        ) : (
          <p className="text-2xs text-fg2">None open. GDACS, WHO, IODA and USGS have nothing current for {c.name}.</p>
        )}
        <Missing sources={c.sources} keys={['gdacs', 'who_don', 'ioda', 'usgs']} />
      </Part>
      {c.outlook && (
        <Part title="Outside forecasts" aside="in their own figures">
          <OutlookRows o={c.outlook} name={c.name} />
          <Missing sources={c.sources} keys={['views', 'conflictforecast', 'ucdp_candidate', 'acled', 'dtm']} />
        </Part>
      )}
      <Part title={`How well ${NAME} sees here`}>
        <SightBlock sees={c.sees} health={c.health} />
      </Part>
    </>
  )
}
