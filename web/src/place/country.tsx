/* A country's page in World's panel (docs/DESIGN.md, "The right panel"): one scroll of cards in seven sections. Everything comes from
   data/v1/country/<iso3>.json as the contract wrote it, and what it says of other places from the list of places. The number its signals
   add up to stays hidden until the country gate has passed (reading.shown). A country that shares its name with a theatre opens on the
   theatre's page (app/pairs.ts), which draws OfficialCards from here. */
import { useMemo, useState, type ReactNode } from 'react'
import {
  briefTells,
  chanceWord,
  CONTINENT,
  short,
  shortDate,
  useBrief,
  useCountry,
  usePlaces,
  wireName,
  type Brief,
  type CountryFile,
  type LiveMap,
  type Route,
} from '../data/data'
import { followKey } from '../app/follow'
import { ChartTable } from '../components/charttable'
import { DANGER_FULL, Meter } from '../components/meter'
import { MonthsChart } from '../components/months'
import { Explain, Lnk, NowMark, Spark } from '../components/ui'
import { watched } from '../pages/ground'
import { NoSuch } from '../pages/notfound'
import { AdviceCard, AlertsCard, monthName, opening, OutlookCard, SightCard } from './context'
import { CountrySignalsCard } from './countrysignals'
import { WhatHappened } from './history'
import { Card, CardNote, PageSection, PlacePage, type SectionRow, useHeadFocus } from './page'
import { ChangeList, FollowButton } from './parts'
import { CountryRows, TheatreRows } from './placerows'
import { SeaCard, SitesCard } from './theatreground'
import { MonthsNote } from './warning'
import { WiresCard } from './wires'

type Go = (r: Route, replace?: boolean) => void
/* The sections, in their order. Four have an address of their own, the ones a country's tabs had. */
type Section = 'now' | 'signals' | 'advice' | 'attacks' | 'places' | 'alerts' | 'history'
const WORD: Record<Section, string> = {
  now: 'Now',
  signals: 'Signals',
  advice: 'Advice',
  attacks: 'Attacks',
  places: 'Places',
  alerts: 'Alerts',
  history: 'History',
}
const TAB: Partial<Record<Section, string>> = {
  signals: 'signals',
  advice: 'context',
  places: 'ground',
  history: 'history',
}
const sectionOf = (tab?: string) => (Object.entries(TAB) as [Section, string][]).find(([, t]) => t === tab)?.[0]
const ROLE = { core: 'Core', party: 'Party', neighbour: 'Neighbour' } as const

export function CountryPage({
  id,
  tab,
  live,
  go,
  phone = false,
}: {
  id: string
  tab?: string
  live?: LiveMap
  go: Go
  phone?: boolean
}) {
  const q = useCountry(id),
    c = q.data
  const brief = useBrief().data
  const focus = useHeadFocus(`${id}:${!!c}`)
  /* until its file comes, its name from the list of places */
  const places = usePlaces().data?.places
  const listed = places?.find(p => p.k === 'c' && p.id === id)?.n
  /* a section with no address that was pressed last */
  const [pressed, setPressed] = useState<Section | null>(null)
  const sites = useMemo(() => (c ? watched(live, c.sites ?? []) : []), [live, c])
  if (q.error && /404/.test(String(q.error)) && places && !listed) return <NoSuch kind="country" id={id} />
  const sections: SectionRow<Section> = (Object.keys(WORD) as Section[])
    .filter(k => k !== 'attacks' || !c || !!c.months?.length)
    .map(k => [k, WORD[k]] as const)
  const name = c?.name ?? listed ?? 'Country'
  return (
    <PlacePage
      data="country"
      name={name}
      eyebrow={`Country${c ? `, ${CONTINENT[c.continent]}` : ''}`}
      sub={
        c && [c.capital && `Capital ${c.capital}`, c.population > 0 && people(c.population)].filter(Boolean).join(', ')
      }
      sections={sections}
      section={tab && tab !== 'now' ? (sectionOf(tab) ?? 'now') : (pressed ?? 'now')}
      onSection={k => {
        setPressed(TAB[k] || k === 'now' ? null : k)
        go({ v: 'country', id, tab: TAB[k] }, true)
      }}
      anchor={
        tab === 'ground' && (c?.sites?.length || c?.lanes?.length) ? (c.sites?.length ? 'sites' : 'sea') : undefined
      }
      back={{ v: 'brief' }}
      go={go}
      phone={phone}
      aside={<FollowButton id={followKey('c', id)} name={name} />}
      state={q.isPending ? 'loading' : c ? 'ready' : 'failed'}
      error={q.error}
      retry={() => q.refetch()}
      headRef={el => {
        focus.current = el
      }}
    >
      {c && (
        <>
          <PageSection k="now" label="Now">
            <NowCard c={c} />
            {!!c.changes?.length && (
              <Card id="changed" title="What changed here" figure="7 days">
                <ChangeList changes={c.changes} />
              </Card>
            )}
          </PageSection>
          <PageSection k="signals" label="Signals">
            <CountrySignalsCard c={c} open={tab === 'signals'} phone={phone} go={go} />
            <WiresCard rows={c.tripwires ?? []}>
              <TheatreWires c={c} brief={brief} go={go} />
            </WiresCard>
          </PageSection>
          <PageSection k="advice" label="Advice">
            <AdviceCard c={c} />
          </PageSection>
          {!!c.months?.length && (
            <PageSection k="attacks" label="Attacks">
              <CountryAttacks c={c} phone={phone} />
            </PageSection>
          )}
          <PageSection k="places" label="Places">
            {!!c.members?.length && (
              <Card
                id="theatres"
                title={c.members.length === 1 ? 'The theatre it is part of' : 'Theatres it is part of'}
              >
                <TheatreRows rows={c.members.map(m => ({ id: m.theatre, name: m.name, note: ROLE[m.role] }))} go={go} />
              </Card>
            )}
            <Card
              id="neighbours"
              title="Neighbours"
              figure={c.neighbours.length ? <Explain k="buildup">standing danger</Explain> : undefined}
            >
              {c.neighbours.length ? (
                <CountryRows rows={[...c.neighbours].sort((a, b) => a.name.localeCompare(b.name))} go={go} />
              ) : (
                <p className="text-xs text-fg2">It has no land border.</p>
              )}
            </Card>
            {!!c.sites?.length && <SitesCard bases={sites} sites={c.sites} live={live} go={go} />}
            {!!c.lanes?.length && <SeaCard lanes={c.lanes} go={go} />}
          </PageSection>
          <PageSection k="alerts" label="Alerts">
            <AlertsCard c={c} />
            <OutlookCard c={c} />
          </PageSection>
          <PageSection k="history" label="History">
            <WhatHappened events={c.events ?? []} through={brief?.eventsThrough ?? ''}>
              <YearOfSignals c={c} phone={phone} />
            </WhatHappened>
            <SightCard c={c} />
          </PageSection>
        </>
      )}
    </PlacePage>
  )
}
/* "212 million people", "3,500 people" */
const people = (n: number) =>
  n >= 1e6
    ? `${(n / 1e6).toLocaleString('en-GB', { maximumFractionDigits: n < 1e7 ? 1 : 0 })} million people`
    : `${Number(n.toPrecision(3)).toLocaleString('en-GB')} people`

/* ---------------------------------------------------------------- Now */
/* the page's first sentence, and three facts: what is happening, how dangerous it is as a rule, and how unusual today is */
function NowCard({ c }: { c: CountryFile }) {
  const rd = c.reading,
    danger = rd?.shown && rd.level ? rd.chance : null,
    unusual = rd?.shown ? rd.score : null
  return (
    <Card id="now">
      <p data-lead className="font-serif text-md leading-snug text-fg [text-wrap:pretty]">
        {c.lead || opening(c)}
      </p>
      <dl data-facts className="mt-3 border-t border-line">
        <Fact id="now" name={<Explain k="now">Now</Explain>}>
          <span className="col-span-2 text-right">
            {c.now?.tier ? <NowMark now={c.now.tier} /> : <span className="text-fg2">No fighting on record</span>}
          </span>
        </Fact>
        <Fact id="danger" name={<Explain k="buildup">Standing danger</Explain>}>
          {danger != null ? (
            <Meter share={danger / DANGER_FULL} fill="bg-risk">
              {chanceWord(danger)}
            </Meter>
          ) : (
            <None on={rd?.shown} />
          )}
        </Fact>
        <Fact id="unusual" name={<Explain k="unusual">How unusual today is</Explain>}>
          {unusual != null ? (
            <Meter share={unusual / 100} fill="bg-fg3">
              {Math.round(unusual)}
              <span className="text-fg3"> of 100</span>
            </Meter>
          ) : (
            <None on={rd?.shown} />
          )}
        </Fact>
      </dl>
      <CardNote>
        {fought(c)}
        {!c.changes?.length &&
          (c.changesFrom
            ? ` Nothing has changed here since ${shortDate(c.changesFrom)}.`
            : ' Nothing changed here in 7 days.')}
      </CardNote>
    </Card>
  )
}
const Fact = ({ id, name, children }: { id: string; name: ReactNode; children: ReactNode }) => (
  <div
    data-fact={id}
    className="grid min-h-9 grid-cols-[minmax(0,1fr)_72px_64px] items-center gap-3 border-b border-line py-1 text-xs"
  >
    <dt className="leading-snug text-fg2">{name}</dt>
    <dd className="contents">{children}</dd>
  </div>
)
/* why a number is missing: the country gate has not passed, or too little is read there */
const None = ({ on }: { on?: boolean }) => (
  <span className="col-span-2 text-right text-fg2">{on ? 'Too few signals' : 'Not yet switched on'}</span>
)
/* what "Now" rests on, in the record's words, or the count that found nothing */
function fought(c: CountryFile): string {
  const n = c.now
  if (!n) return ''
  if (n.line) return `${n.line}.`
  const k = n.counts.deaths_state_12m
  return `UCDP counted ${k ? k.toLocaleString('en-GB') : 'no'} ${k === 1 ? 'death' : 'deaths'} in state-based fighting in 12 months${n.counts.ucdp_month ? `, to ${monthName(n.counts.ucdp_month)}` : ''}.`
}

/* ---------------------------------------------------------------- Signals */
/* What is on in a theatre the country is at the core of. A theatre's tripwires watch its whole area, so one can be on beside a country
   whose own are all off: it is named here, and never counted as the country's. */
function TheatreWires({ c, brief, go }: { c: CountryFile; brief?: Brief; go: Go }) {
  const rows = (c.members ?? [])
    .filter(m => m.role === 'core')
    .flatMap(m => brief?.theatres.find(t => t.id === m.theatre) ?? [])
    .map(t => ({ id: t.id, name: short(t.name), on: briefTells(t.tellsLit).filter(x => x.on) }))
    .filter(t => t.on.length)
  return rows.map(t => (
    <p key={t.id} data-theatre-wires={t.id} className="mt-3 text-2xs leading-normal text-fg3">
      In the wider{' '}
      <Lnk to={{ v: 'theatre', id: t.id }} go={go} className="tap lnk text-fg2">
        {t.name}
      </Lnk>{' '}
      theatre {t.on.length === 1 ? 'one is' : `${t.on.length} are`} on:{' '}
      {t.on.map(x => wireName(x).toLowerCase()).join(', ')}. {t.on.length === 1 ? 'It is' : 'They are'} not counted as{' '}
      {c.name}'s own.
    </p>
  ))
}

/* ---------------------------------------------------------------- Attacks */
function CountryAttacks({ c, phone }: { c: CountryFile; phone: boolean }) {
  const usual = c.now?.counts.acled_usual
  return (
    <Card
      id="attacks"
      title="Attacks each month"
      figure={usual ? `usually ${Math.round(usual).toLocaleString('en-GB')}` : undefined}
    >
      <MonthsChart months={c.months!} to={c.monthsTo!} usual={usual} name={c.name} />
      <MonthsNote months={c.months!} to={c.monthsTo!} name={c.name} phone={phone} />
    </Card>
  )
}

/* ---------------------------------------------------------------- History */
/* each scored signal's last year, a week to a point, on its own scale */
function YearOfSignals({ c, phone }: { c: CountryFile; phone: boolean }) {
  const rows = (c.signals ?? []).filter(s => s.role === 'reading' && s.live !== false && (s.weeks?.length ?? 0) > 1)
  if (!rows.length) return <p className="mt-3 text-xs text-fg2">No scored signal has a year behind it yet.</p>
  return (
    <div data-year className="mt-3 border-t border-line pt-3">
      <ul className="grid gap-2">
        {rows.map(s => (
          <li key={s.id} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-center gap-3 text-2xs">
            <span className="leading-snug text-fg2">{s.label}</span>
            <Spark
              v={s.weeks!.map(p => p[1])}
              w="fill"
              h={24}
              variant="line"
              label={`${c.name}: ${s.label}, the last year`}
            />
          </li>
        ))}
      </ul>
      <CardNote>
        A point is the mean of a week.{' '}
        <ChartTable
          label={`${c.name}: weekly means`}
          head={['Week', ...rows.map(s => s.label)]}
          rows={rows[0].weeks!.map(([w], i) => [w, ...rows.map(s => s.weeks?.[i]?.[1] ?? null)])}
          phone={phone}
          flat
        />
      </CardNote>
    </div>
  )
}

/* ---------------------------------------------------------------- on a theatre's page */
/* the country's own official word, on the page it shares with its theatre */
export const OfficialCards = ({ c }: { c: CountryFile }) => (
  <>
    <Card id="counted" title={`Counted in ${c.name} alone`}>
      <p className="text-xs leading-snug text-fg2">{fought(c)}</p>
    </Card>
    <AdviceCard c={c} />
    <AlertsCard c={c} />
    <OutlookCard c={c} />
    <SightCard c={c} />
  </>
)
