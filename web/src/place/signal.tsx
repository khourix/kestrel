/* One signal's page in World's right panel (docs/DESIGN.md, "The right panel"): what it says today, how far that is from its own usual, its
   line, where it comes from, and four signals next to it. It opens over the page it was pressed on, at its own address, and Back returns
   there. The Signals page opens the same signal in a drawer beside its list (pages/signaldrawer.tsx). */
import { useEffect, type ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import {
  fmtZ,
  shortDate,
  useSeries,
  usualOf,
  type Brief,
  type CountryFile,
  type CountrySignal,
  type LaneFile,
  type LaneSignal,
  type Route,
  type Signal,
} from '../data/data'
import { nameOf, useOneSignal } from '../data/onesignal'
import { STATUS, basisWords, inSD, longDate, scoring, where } from '../data/signalwords'
import { Lnk, Shape } from '../components/ui'
import { hostOf, isLate, PlaceChart } from '../pages/placesignal'
import { RecentOnly, SeriesChart } from '../pages/signaldetail'
import { kindOf, zMark, zWord } from '../pages/views'
import { FarLine } from './farrow'
import { LaneSignalCard } from './lane'
import { Card, CardNote, PlacePage, useHeadFocus } from './page'
import { joinWords, sigNum } from './parts'

type Go = (r: Route, replace?: boolean) => void
const upper = (s: string) => s[0].toUpperCase() + s.slice(1)

export function SignalPage({
  id,
  brief,
  under,
  go,
  onName,
  onMissing,
  phone = false,
}: {
  id: string
  brief: Brief
  /* the page it was opened from, by name, where Back leads */
  under: { name: string; to: Route }
  go: Go
  /* the signal's name, for the page's title */
  onName: (name: string) => void
  /* this run has no such signal */
  onMissing: (id: string) => void
  phone?: boolean
}) {
  const { found, missing, failed, error, retry } = useOneSignal(id)
  const focus = useHeadFocus('signal/' + id)
  const whole = found && nameOf(found)
  useEffect(() => {
    if (whole) onName(whole)
  }, [whole])
  useEffect(() => {
    if (missing) onMissing(id)
  }, [missing, id])
  const at = !found
    ? ''
    : found.of === 'theatre'
      ? where(brief, found.s.theatre)
      : found.of === 'country'
        ? found.c.name
        : found.l.name
  const name = !found ? 'Signal' : found.of === 'theatre' ? (found.s.short ?? found.s.label) : found.s.label
  return (
    <PlacePage
      data="signal"
      name={name}
      eyebrow={at ? `Signal, ${at}` : 'Signal'}
      section="now"
      onSection={() => {}}
      back={under.to}
      trail={under.to.v === 'brief' ? undefined : [under.name, under.to]}
      go={go}
      phone={phone}
      state={found ? 'ready' : failed ? 'failed' : 'loading'}
      error={error}
      retry={retry}
      headRef={el => {
        focus.current = el
      }}
    >
      <div data-signal-open={found ? id : undefined} className="contents">
        {found?.of === 'theatre' ? (
          <OfTheatre s={found.s} all={found.all} brief={brief} go={go} />
        ) : found?.of === 'country' ? (
          <OfCountry s={found.s} c={found.c} go={go} />
        ) : (
          found && <OfLane s={found.s} l={found.l} phone={phone} go={go} />
        )}
      </div>
    </PlacePage>
  )
}

/* ---------------------------------------------------------------- the cards */
/* what it says, in a sentence, and under it where today's reading lies */
const Says = ({ text, children }: { text?: string; children?: ReactNode }) => (
  <Card id="says">
    {text && <p className="font-serif text-md leading-snug text-fg [text-wrap:pretty]">{text}</p>}
    {children}
  </Card>
)
/* From calmer to toward trouble, five either way, with the usual range in the middle. The dot takes the colour its size has everywhere
   else, so a reading on the calm side stays grey however far it is. */
const FULL = 5
export function DistanceScale({ z, sd = true }: { z: number; sd?: boolean }) {
  const x = (v: number) => `${((Math.max(-FULL, Math.min(FULL, v)) + FULL) / (2 * FULL)) * 100}%`
  const says = `${upper(zWord(z))}: ${fmtZ(z)}${sd ? ' SD' : ''} from its own usual${Math.abs(z) >= 2 && z > 0 ? ', toward trouble' : ''}`
  return (
    <figure data-scale className="mt-4">
      <figcaption className="mb-2 flex items-baseline justify-between gap-3 text-xs text-fg2">
        <span>{upper(zWord(z))}</span>
        <b className="num text-sm font-medium text-fg">
          {fmtZ(z)}
          {sd && <span className="font-normal text-fg3"> SD</span>}
        </b>
      </figcaption>
      <div role="img" aria-label={`${says}.`} className="relative h-2 rounded-full bg-z0">
        <i className="absolute inset-y-0 bg-line2" style={{ left: x(-2), width: '40%' }} />
        <i className="absolute -inset-y-1 left-1/2 w-px bg-fg3" />
        <i
          className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-s2"
          style={{ left: `clamp(6px, ${x(z)}, 100% - 6px)`, background: zMark(z) }}
        />
      </div>
      <div aria-hidden className="mt-2 grid grid-cols-3 text-2xs text-fg3">
        <span>calmer</span>
        <span className="text-center">its usual</span>
        <span className="text-right">toward trouble</span>
      </div>
    </figure>
  )
}
/* name and value in two columns, the way a site's page says where it is */
function From({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <Card id="from" title="Where it comes from">
      <dl className="grid gap-2 text-xs">
        {rows.map(([k, v]) => (
          <div key={k} className="grid grid-cols-[84px_minmax(0,1fr)] gap-3">
            <dt className="text-fg3">{k}</dt>
            <dd className="min-w-0 text-fg [overflow-wrap:anywhere]">{v}</dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}
const Source = ({ name, url }: { name?: string; url: string }) =>
  url ? (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className="tap underline decoration-line2 underline-offset-4 hover:decoration-fg3"
    >
      {name || hostOf(url) || url}
      <ExternalLink size={11} className="ml-1 inline text-fg3" aria-hidden />
      <span className="sr-only"> (opens the source)</span>
    </a>
  ) : (
    <>{name || 'Not named'}</>
  )
const Id = ({ children }: { children: string }) => <code className="font-mono text-2xs">{children}</code>
const Place = ({ to, go, children }: { to: Route; go: Go; children: ReactNode }) => (
  <Lnk to={to} go={go} className="tap underline decoration-line2 underline-offset-4 hover:decoration-fg3">
    {children}
  </Lnk>
)
type Near = { id: string; name: string; sub: string; z: number; line: (number | null)[] }
/* four signals of the same kind in the same place, the furthest from their usual first */
const NextTo = ({ kind, rows, go }: { kind: string; rows: Near[]; go: Go }) =>
  rows.length > 0 && (
    <Card id="near" title={`${upper(kind)} signals next to it`}>
      <ul>
        {rows.map(r => (
          <li key={r.id} className="border-t border-line first:border-0">
            <FarLine to={{ v: 'signal', id: r.id }} name={r.name} sub={r.sub} z={r.z} line={r.line} go={go} />
          </li>
        ))}
      </ul>
    </Card>
  )
const nearest = <T extends { z?: number | null }>(xs: T[]) =>
  xs
    .filter(x => x.z != null)
    .sort((a, b) => Math.abs(b.z!) - Math.abs(a.z!))
    .slice(0, 4)

/* ---------------------------------------------------------------- a theatre's, or the world's */
function OfTheatre({ s, all, brief, go }: { s: Signal; all: Signal[]; brief: Brief; go: Go }) {
  const q = useSeries(s.id)
  const near = nearest(all.filter(x => x.theatre === s.theatre && x.group === s.group && x.id !== s.id && scoring(x)))
  const world = s.theatre === 'global'
  return (
    <>
      <Says text={s.why}>
        {scoring(s) ? (
          <DistanceScale z={s.z!} sd={inSD(s)} />
        ) : (
          <p className="mt-2 text-xs text-fg2">Not scored now: {STATUS[s.status] || s.status}.</p>
        )}
        {s.untested && <CardNote>New, not yet tested on past events, so it is kept out of the score.</CardNote>}
        {s.basis && <CardNote>{basisWords(s)}</CardNote>}
      </Says>
      <Card id="line" title="Over time" figure={s.last ? `to ${longDate(s.last, s.kind === 'monthly')}` : undefined}>
        {q.isPending ? (
          <Shape kind="rows" n={2} />
        ) : q.data && q.data.points.length > 1 ? (
          <SeriesChart s={s} f={q.data} on="var(--s2)" />
        ) : s.spark.filter(x => x != null).length > 1 ? (
          <RecentOnly s={s} />
        ) : (
          <p className="text-xs text-fg2">No stored history for this signal yet.</p>
        )}
      </Card>
      <From
        rows={[
          [
            'Where',
            world ? (
              'Worldwide'
            ) : (
              <Place to={{ v: 'theatre', id: s.theatre }} go={go}>
                {where(brief, s.theatre)}
              </Place>
            ),
          ],
          ['What it is', kindOf(s).replace(' · ', ', ')],
          [
            'Read',
            `${s.kind === 'monthly' ? 'Each month' : 'Each day'}, ${s.lagging ? 'late, so it confirms' : 'in time to warn'}${s.stale ? `. This is a copy kept from ${longDate(s.stale)}` : ''}`,
          ],
          ['Source', <Source url={s.url} />],
          ['Its id', <Id>{s.id}</Id>],
        ]}
      />
      <NextTo
        kind={s.group}
        rows={near.map(x => ({
          id: x.id,
          name: x.short ?? x.label,
          sub: x.sub || x.group,
          z: x.z!,
          line: x.spark,
        }))}
        go={go}
      />
    </>
  )
}
/* ---------------------------------------------------------------- a country's */
function OfCountry({ s, c, go }: { s: CountrySignal; c: CountryFile; go: Go }) {
  const late = isLate(c.health, s.id),
    day = s.day ? shortDate(s.day) : null,
    usual = usualOf(s)
  const near = nearest((c.signals ?? []).filter(x => x.group === s.group && x.id !== s.id))
  return (
    <>
      <Says text={s.says}>
        {s.z != null && <DistanceScale z={s.z} />}
        <CardNote className="mt-3">{joinWords(c.name, s.role ?? 'sight', s.test, s.live)}</CardNote>
      </Says>
      <Card id="line" title="Over time" figure={day ? `to ${day}` : undefined}>
        <p className="mb-3 text-xs text-fg2">
          {late ? (
            `Late: its newest day is ${day ?? 'not known'}.`
          ) : s.latest == null ? (
            'No reading now.'
          ) : (
            <>
              <b className="num text-md font-medium text-fg">{sigNum(s.unit, s.latest)}</b> on the latest day
              {usual != null && `, usually ${sigNum(s.unit, usual)} here`}
            </>
          )}
        </p>
        <PlaceChart s={s} place={c.name} on="var(--s2)" />
      </Card>
      <From
        rows={[
          [
            'Where',
            <Place to={{ v: 'country', id: c.id }} go={go}>
              {c.name}
            </Place>,
          ],
          ['What it is', s.group ?? 'Sight only'],
          ['Source', <Source name={s.source} url={s.url} />],
          ['Its id', <Id>{`${s.id}.${c.id}`}</Id>],
        ]}
      />
      <NextTo
        kind={s.group ?? 'other'}
        rows={near.map(x => ({
          id: `${x.id}.${c.id}`,
          name: x.label,
          sub: x.role === 'reading' && x.live !== false ? 'Scored' : 'Not scored',
          z: x.z!,
          line: x.points.map(p => p[1]),
        }))}
        go={go}
      />
    </>
  )
}

/* ---------------------------------------------------------------- a sea lane's */
/* the card its lane's page has, on its own */
function OfLane({ s, l, phone, go }: { s: LaneSignal; l: LaneFile; phone: boolean; go: Go }) {
  return (
    <>
      <LaneSignalCard s={s} l={l} phone={phone} go={go} />
      <From
        rows={[
          [
            'Where',
            <Place to={{ v: 'lane', id: l.id }} go={go}>
              {l.name}
            </Place>,
          ],
          ['Its id', <Id>{`${s.id}.${l.id}`}</Id>],
        ]}
      />
    </>
  )
}
