/* A sea lane's page in World's panel (docs/DESIGN.md, "The right panel"): the ships that pass, the attacks and threats of the last 90 days,
   its tripwires, what changed, and the theatres and shores it belongs to. A lane has no early warning and no danger of its own. */
import { useMemo, type ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import {
  shortDate,
  useLane,
  usePlaces,
  useSeries,
  type LaneFile,
  type LaneSignal,
  type PlaceRef,
  type Route,
} from '../data/data'
import { followKey } from '../app/follow'
import { ChartTable } from '../components/charttable'
import { Lnk, Spark } from '../components/ui'
import { WeekBars } from '../components/weeks'
import { NoSuch } from '../pages/notfound'
import { MARK_ROW, ShipSign } from './markrows'
import { Card, CardNote, Fold, PlacePage, useHeadFocus } from './page'
import { ChangeList, FollowButton } from './parts'
import { CountryRows, TheatreRows } from './placerows'
import { LaneRow } from './theatreground'
import { WiresCard } from './wires'

type Go = (r: Route, replace?: boolean) => void

export function LanePage({ id, go, phone = false }: { id: string; go: Go; phone?: boolean }) {
  const q = useLane(id),
    l = q.data
  const places = usePlaces()
  const focus = useHeadFocus('lane/' + id)
  const row = places.data?.places.find(p => p.k === 'l' && p.id === id)
  if (q.isError && /HTTP 404/.test(String(q.error)) && !row && !places.isPending) return <NoSuch kind="lane" id={id} />
  const name = l?.name || row?.n || 'Sea lane'
  return (
    <PlacePage
      data="lane"
      name={name}
      eyebrow="Sea lane"
      sub={l && l.shores.length > 0 && `Between ${shoresSay(l.shores)}`}
      section="now"
      onSection={() => {}}
      back={{ v: 'places', q: { kind: 'lane' } }}
      go={go}
      phone={phone}
      aside={<FollowButton id={followKey('l', id)} name={name} />}
      state={q.isPending ? 'loading' : l ? 'ready' : 'failed'}
      error={q.error}
      retry={() => q.refetch()}
      headRef={el => {
        focus.current = el
      }}
    >
      {l && (
        <>
          <ShipsCard l={l} phone={phone} go={go} />
          <AttackedCard l={l} go={go} />
          <WiresCard rows={l.tripwires} />
          {l.changes && (
            <Card id="changed" title="What changed here" figure="7 days">
              <ChangeList changes={l.changes} from={l.changesFrom} />
            </Card>
          )}
          {l.theatres.length > 0 && (
            <Card id="theatres" title="Theatres it is watched for">
              <TheatreRows rows={l.theatres} go={go} />
            </Card>
          )}
          <Card id="shores" title="Its shores" figure="standing danger">
            {l.shores.length ? (
              <CountryRows rows={l.shores} go={go} />
            ) : (
              <p className="text-xs text-fg2">No country is listed for its shores.</p>
            )}
            <CardNote>A sea lane has no early warning and no danger of its own.</CardNote>
          </Card>
        </>
      )}
    </PlacePage>
  )
}
/* one of its signals on its own, for the signal's page (signal.tsx) */
export const LaneSignalCard = ({ l, s, phone, go }: { l: LaneFile; s: LaneSignal; phone: boolean; go: Go }) =>
  s.id === 'sea_incidents' ? <AttackedCard l={l} go={go} /> : <ShipsCard l={l} phone={phone} go={go} />

/* the first three shores by name, and how many more */
const shoresSay = (xs: PlaceRef[]) => {
  const names = xs.map(x => x.name),
    first = names.length > 4 ? [...names.slice(0, 3), `${names.length - 3} more`] : names
  return first.length > 1 ? `${first.slice(0, -1).join(', ')} and ${first.at(-1)}` : first[0]
}
/* a source the lane's health marks late, or that was never read, shows no number as if it were today's */
const lateOn = (l: LaneFile, id: string) => {
  const f = l.health?.families.find(x => x.id === id)
  return !!f && (f.late || !f.day)
}

/* ---------------------------------------------------------------- the ships */
const DAYS = 180
/* Ships a day over the last week against a normal year's, the days before it, and what every source that counts them says. Where nobody
   counts a lane's ships, the nearest one that is counted. */
export function ShipsCard({ l, phone, go }: { l: LaneFile; phone: boolean; go: Go }) {
  const s = l.signals.find(x => x.id === 'transits') ?? l.signals.find(x => x.id === 'hours')
  if (!s)
    return (
      <Card id="ships" title="Ships through" figure="not counted">
        <p className="text-xs leading-snug text-fg2">
          Nobody counts the ships that pass here.{l.nearest && ' The nearest place where they are counted:'}
        </p>
        {l.nearest && (
          <div className="mt-1">
            <LaneRow l={l.nearest} go={go} />
          </div>
        )}
      </Card>
    )
  return s.id === 'hours' ? <Hours l={l} s={s} /> : <Transits l={l} s={s} phone={phone} />
}
function Transits({ l, s, phone }: { l: LaneFile; s: LaneSignal; phone: boolean }) {
  const all = useSeries(s.src).data?.points
  const pts = useMemo(() => (all ?? []).filter(p => p[1] != null).slice(-DAYS), [all])
  const late = lateOn(l, s.id),
    day = s.week_to ?? s.day,
    by = s.by ?? 'IMF PortWatch'
  const usual = s.usual != null ? `usually ${s.usual}${s.usual_of ? ` in ${s.usual_of}` : ''}` : 'no usual level kept'
  return (
    <Card id="ships" title="Ships through" figure={day ? `week to ${shortDate(day)}` : undefined}>
      {late || s.latest == null ? (
        <p data-late className="text-xs leading-snug text-fg2">
          {by} is late{day ? `: its newest day is ${shortDate(day)}` : ''}, so there is no count for this week.
        </p>
      ) : (
        <p data-ships className="flex flex-wrap items-baseline gap-x-2">
          <b className="num text-xl font-medium leading-none tracking-tighter text-fg">{count(s.week ?? s.latest)}</b>
          <span className="text-xs text-fg2">
            {s.week == null ? 'that day' : 'a day'}, {usual}
          </span>
        </p>
      )}
      {pts.length > 1 && (
        <figure className="mt-3">
          <Spark
            v={pts.map(p => p[1])}
            w="fill"
            h={96}
            variant="line"
            zero
            rule={s.usual ?? false}
            stroke="var(--fg)"
            label={`${l.name}: ships through each day from ${shortDate(pts[0][0])} to ${shortDate(pts[pts.length - 1][0])}, ${count(pts[pts.length - 1][1]!)} on the last${s.usual != null ? `, against a usual ${s.usual}` : ''}`}
          />
          <figcaption aria-hidden className="mt-1 flex justify-between font-mono text-2xs text-fg3">
            <span>{shortDate(pts[0][0])}</span>
            {s.usual != null && <span className="font-sans">dotted: usually {s.usual}</span>}
            <span>{shortDate(pts[pts.length - 1][0])}</span>
          </figcaption>
        </figure>
      )}
      <CardNote>
        Counted by {by} from ships' own transponders; one that switches its off is not counted.
        {s.also?.map(a => ` ${a.by} counts ${count(a.value)} a day, to ${shortDate(a.last)}.`)}
        {pts.length > 1 && (
          <>
            {' '}
            <ChartTable
              label={`${l.name}: ships through each day`}
              head={['Day', 'Ships']}
              rows={[...pts].reverse().map(p => [p[0].slice(0, 10), p[1]] as [string, number | null])}
              phone={phone}
              flat
            />
          </>
        )}
      </CardNote>
    </Card>
  )
}
const count = (v: number) => (v < 10 ? v.toFixed(1).replace(/\.0$/, '') : Math.round(v).toLocaleString('en-GB'))
/* where only the hours ships spent there are known */
const Hours = ({ l, s }: { l: LaneFile; s: LaneSignal }) => (
  <Card id="ships" title="Ships through" figure={s.day ? shortDate(s.day) : undefined}>
    <p className="text-xs leading-snug text-fg2">
      {s.latest == null || lateOn(l, s.id) ? 'No count for this week.' : `${s.label}: ${count(s.latest)}.`}
    </p>
    <CardNote>From ships' transponders, through Global Fishing Watch. Not yet tested on past events.</CardNote>
  </Card>
)

/* ---------------------------------------------------------------- attacks and threats */
const FIRST = 8
const attack = (text: string) => /^(Attack|Hijack)/.test(text)
/* the reports by week, then one line each. A source that is late says so and shows no count, so it never reads as a calm lane. */
export function AttackedCard({ l, go }: { l: LaneFile; go: Go }) {
  const rows = l.incidents.map(x => ({ ...x, attack: attack(x.text) })),
    hits = rows.filter(r => r.attack).length,
    rest = rows.length - hits
  const read = l.health?.families.find(f => f.id === 'sea_incidents')?.day
  const title = 'Attacks and threats'
  if (!l.signals.some(s => s.id === 'sea_incidents'))
    return (
      <Card id="attacked" title={title} figure="not read">
        <p className="text-xs leading-snug text-fg2">
          The list read here is the UK Navy's (UKMTO), which covers the Indian Ocean, the Red Sea and the Gulf. No list
          of ship reports is read for this sea.
        </p>
      </Card>
    )
  if (lateOn(l, 'sea_incidents'))
    return (
      <Card id="attacked" title={title}>
        <p data-late className="text-xs leading-snug text-fg2">
          UKMTO's list is late{read ? `: it last answered on ${shortDate(read)}` : ''}, so there is no count now.
        </p>
      </Card>
    )
  /* a report opens its own page; one with no number has none, and opens the UK Navy's list */
  const row = `${MARK_ROW} grid-cols-[16px_minmax(0,1fr)_auto]`
  const list = (xs: typeof rows) => (
    <ul data-lane-incidents>
      {xs.map((x, i) => {
        const says = (
          <>
            <ShipSign attack={x.attack} />
            <span className="min-w-0 leading-5 text-fg">
              {where(x.text, l.name)}
              {!x.id && <ExternalLink size={11} className="ml-1 inline text-fg3 group-hover:text-fg" aria-hidden />}
            </span>
            <span className="num whitespace-nowrap leading-5 text-fg3">{shortDate(x.day)}</span>
          </>
        )
        return (
          <li key={i} className="border-t border-line first:border-0">
            {x.id ? (
              <Lnk to={{ v: 'mark', id: `ship:${x.id}` }} go={go} className={row}>
                {says}
              </Lnk>
            ) : (
              <a href={x.url} target="_blank" rel="noreferrer" className={row}>
                {says}
              </a>
            )}
          </li>
        )
      })}
    </ul>
  )
  return (
    <Card id="attacked" title={title} figure="90 days">
      {rows.length ? (
        <>
          <p className="mb-3 text-xs text-fg2">{tally(hits, rest)}</p>
          {rows.length > 2 && (
            <div className="mb-2">
              <WeekBars rows={rows} to={read ?? rows[0].day} name={l.name} />
            </div>
          )}
          {list(rows.slice(0, FIRST))}
          {rows.length > FIRST && (
            <Fold name="incidents" closed={`All ${rows.length} reports`} open={`Show only the latest ${FIRST}`}>
              {() => <div className="mt-2 border-t border-line pt-1">{list(rows.slice(FIRST))}</div>}
            </Fold>
          )}
        </>
      ) : (
        <p className="text-xs text-fg2">None reported here in the last 90 days.</p>
      )}
      <CardNote>Reported by ships to the UK Navy (UKMTO). A bar is a week; its ivory part is attacks.</CardNote>
    </Card>
  )
}
/* "63 attacks and 5 other reports" */
const tally = (hits: number, rest: number): ReactNode => {
  const say = (n: number, one: string) => (
    <>
      <b className="num font-medium text-fg">{n}</b> {n === 1 ? one : `${one}s`}
    </>
  )
  return (
    <>
      {hits > 0 && say(hits, 'attack')}
      {hits > 0 && rest > 0 && ' and '}
      {rest > 0 && say(rest, hits ? 'other report' : 'report of a threat')}
    </>
  )
}
/* a report's words without the lane's own name, which the page has said */
const where = (text: string, lane: string) => text.replace(new RegExp(` near the ${lane}$`), '')
