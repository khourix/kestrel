/* What can be seen and counted at a theatre: its sites from space, the numbers worth knowing, its sea lanes, what changed there and what was
   reported. The military aircraft are pages/ground.tsx's AirPicture. */
import { useMemo } from 'react'
import { Ship } from 'lucide-react'
import {
  countWord,
  figName,
  short,
  shortDate,
  useCountryFiles,
  useLane,
  type Brief,
  type Change,
  type CountryFile,
  type LiveMap,
  type MapBase,
  type PlaceRef,
  type Route,
  type Theatre,
} from '../data/data'
import { NAME } from '../data/brand'
import { byDay, eventRows } from '../data/events'
import { figures, siteCounts, type Figure } from '../data/facts'
import { Explain, Lnk, Shape } from '../components/ui'
import { EventDays } from '../components/eventlist'
import { BaseCell, PlaceLinks, Reports, type reports } from '../pages/ground'
import { ChangeList } from './parts'
import { Card, CardNote, Fold } from './page'

type Go = (r: Route) => void

/* ---------------------------------------------------------------- sites */
const FIRST = 6
export function SitesCard({
  id,
  bases,
  sites,
  brief,
  live,
  go,
}: {
  /* the theatre they are watched for; a country has none, and counts none twice */
  id?: string
  /* the watched ones, those that changed first */
  bases: MapBase[]
  sites: PlaceRef[]
  brief?: Brief
  live?: LiveMap
  go: Go
}) {
  const shared =
      id && brief
        ? siteCounts(
            bases,
            id,
            brief.theatres.map(t => t.id),
          ).shared
        : 0,
    other = sites.filter(s => !bases.some(b => b.id === s.id))
  const cells = (list: MapBase[]) => (
    <ul className="grid grid-cols-3 gap-x-2 gap-y-3 @min-[620px]:grid-cols-6">
      {list.map(b => (
        <li key={b.id}>
          <BaseCell b={b} go={go} />
        </li>
      ))}
    </ul>
  )
  return (
    <Card id="sites" title="Sites, seen from space" figure={bases.length ? `${bases.length} watched` : undefined}>
      {!live ? (
        <Shape kind="rows" n={4} />
      ) : bases.length ? (
        <>
          {cells(bases.slice(0, FIRST))}
          {bases.length > FIRST && (
            <Fold name="sites" closed={`All ${bases.length} sites`} open={`Show only the first ${FIRST}`}>
              {() => <div className="mt-3">{cells(bases.slice(FIRST))}</div>}
            </Fold>
          )}
        </>
      ) : (
        <p className="text-xs text-fg2">No site here is watched yet.</p>
      )}
      {live && other.length > 0 && (
        <div className="mt-3">
          <p className="mb-1 text-2xs text-fg3">
            {bases.length ? 'Listed here, but not watched from space' : 'Listed here'}
          </p>
          <PlaceLinks rows={other} v="site" go={go} />
        </div>
      )}
      {live && bases.length > 0 && (
        <CardNote>
          Sentinel-1 radar passes about every two days. The sites that changed come first.
          {shared ? ` ${countWord(shared)} ${shared === 1 ? 'is' : 'are'} counted at another theatre too.` : ''}
        </CardNote>
      )}
    </Card>
  )
}

/* ---------------------------------------------------------------- numbers to know */
const fmtN = (x: number) =>
  Math.abs(x) >= 100
    ? Math.round(x).toLocaleString('en-GB')
    : Math.abs(x) >= 10
      ? x.toFixed(0)
      : x.toFixed(1).replace(/\.0$/, '')
const SHOWN = 7
/* the theatre's context numbers (contract.situation), each on its usual range: none of them counts in the signals */
export function NumbersCard({ t }: { t: Theatre }) {
  const all = useMemo(() => figures(t.situation ?? []), [t])
  if (!all.length) return null
  const rows = (list: Figure[]) => (
    <ul className="grid gap-4">
      {list.map(c => (
        <NumberRow key={c.id} c={c} t={t} />
      ))}
    </ul>
  )
  return (
    <Card
      id="numbers"
      title="Numbers to know"
      figure={
        <>
          <Explain k="context">context</Explain>, not scored
        </>
      }
    >
      {rows(all.slice(0, SHOWN))}
      {all.length > SHOWN && (
        <Fold name="numbers" closed={`All ${all.length} numbers`} open={`Show only the first ${SHOWN}`}>
          {() => <div className="mt-4">{rows(all.slice(SHOWN))}</div>}
        </Fold>
      )}
    </Card>
  )
}
export function NumberRow({ c, t }: { c: Figure; t: Theatre }) {
  const u = c.usual,
    /* the daily figure the theatre's question answers from is given as the question gives it, the mean of the last week, with the newest
       day under it; one that is itself a count over some days stays as it is */
    week = t.question?.series === c.id && !/ \d+ days/.test(figName(c)) ? (t.question.value ?? null) : null,
    v = week ?? c.value
  /* the track runs a little past the usual range, or past the number where that lies outside it */
  const ends = u ? [Math.min(u.low, v), Math.max(u.high, v)] : [0, 1],
    room = (ends[1] - ends[0]) * 0.08 || 1
  const at = (x: number) => `${(100 * (x - ends[0] + room)) / (ends[1] - ends[0] + 2 * room)}%`
  const change =
    week == null && c.change7 ? `${c.change7 > 0 ? 'up' : 'down'} ${fmtN(Math.abs(c.change7))} in a week` : null
  const more = [
    ...(week != null ? [`${fmtN(c.value)} on ${shortDate(c.last.slice(0, 10))}`] : []),
    ...c.also.map(a => `${a.source} counts ${fmtN(a.value)} on ${shortDate(a.last.slice(0, 10))}`),
  ]
  return (
    <li data-number={c.id}>
      <p className="flex items-baseline justify-between gap-3 text-xs leading-snug">
        <span className="min-w-0 text-fg [text-wrap:pretty]">
          {figName(c)}
          {week != null && ', a day this past week'}
        </span>
        <b className="num shrink-0 font-medium">{fmtN(v)}</b>
      </p>
      {u && (
        <span aria-hidden className="relative my-2 block h-1 rounded-full bg-z0">
          <i
            className="absolute inset-y-0 rounded-full bg-edge"
            style={{ left: at(u.low), right: `calc(100% - ${at(u.high)})` }}
          />
          <i className="absolute -inset-y-0.5 w-px bg-fg3" style={{ left: at(u.median) }} />
          <i
            className="absolute -top-1 h-3 w-3 -translate-x-1/2 rounded-full border-2 border-s2 bg-fg"
            style={{ left: at(v) }}
          />
        </span>
      )}
      <p className={`text-2xs leading-snug text-fg3 ${u ? '' : 'mt-0.5'}`}>
        {[
          u ? `Usually ${fmtN(u.median)} (${fmtN(u.low)} to ${fmtN(u.high)})` : 'No usual level yet',
          ...(change ? [change] : []),
        ].join(', ')}
        . {more.length > 0 && `${more.join('. ')}. `}
        {c.url ? (
          <a
            href={c.url}
            target="_blank"
            rel="noreferrer"
            title={`Newest on ${shortDate(c.last.slice(0, 10))}`}
            className="tap lnk !text-fg3"
          >
            {c.source || 'Source'}
          </a>
        ) : (
          c.source
        )}
      </p>
    </li>
  )
}

/* ---------------------------------------------------------------- at sea */
export function SeaCard({ lanes, go }: { lanes: PlaceRef[]; go: Go }) {
  return (
    <Card id="sea" title={lanes.length === 1 ? 'Sea lane' : 'Sea lanes'}>
      <ul>
        {lanes.map(l => (
          <li key={l.id} className="border-t border-line first:border-0">
            <LaneRow l={l} go={go} />
          </li>
        ))}
      </ul>
    </Card>
  )
}
const many = (n: number, one: string) => `${n.toLocaleString('en-GB')} ${n === 1 ? one : `${one}s`}`
/* the ships through a strait against their usual, or where nobody counts them the reports of attacks and threats. A count whose source
   is late is left out: it would read as now. */
export function LaneRow({ l, go }: { l: PlaceRef; go: Go }) {
  const q = useLane(l.id),
    d = q.data
  const late = (id: string) => {
    const f = d?.health?.families.find(x => x.id === id)
    return !!f && (f.late || !f.day)
  }
  const ships = d?.signals.find(s => s.id === 'transits' && s.latest != null && !late(s.id)),
    seen = d?.signals.find(s => s.id === 'sea_incidents' && s.latest != null && !late(s.id))
  /* the week's mean where it is kept, the figure the share beside it is made of; else the newest day */
  const passed = ships && {
    n: Math.round(ships.week ?? ships.latest!),
    when: ships.week != null ? `a day to ${shortDate(ships.week_to!)}` : `on ${shortDate(ships.day!)}`,
  }
  const said = [
    ...(passed
      ? [
          `${many(passed.n, 'ship')} ${passed.when}${ships!.usual != null ? `, usually ${Math.round(ships!.usual)}` : ''}`,
        ]
      : []),
    ...(seen
      ? [
          seen.latest
            ? `${many(seen.latest, 'report')} of attacks or threats in ${seen.window ?? 30} days`
            : `No attack or threat reported in ${seen.window ?? 30} days`,
        ]
      : []),
  ]
  return (
    <Lnk
      to={{ v: 'lane', id: l.id }}
      go={go}
      className="group -mx-2 grid min-h-11 grid-cols-[16px_minmax(0,1fr)_auto] items-start gap-x-3 rounded-r2 px-2 py-2 transition-colors duration-hover hover:bg-s3"
    >
      <span className="grid h-5 place-items-center text-fg2" aria-hidden>
        <Ship size={14} strokeWidth={1.8} />
      </span>
      <span className="min-w-0">
        <span className="block text-xs leading-5 text-fg">{l.name}</span>
        <span className="block text-2xs leading-snug text-fg3">
          {said.length
            ? said.join('. ')
            : q.isPending
              ? '\u00a0'
              : q.isError
                ? 'Could not load its counts'
                : 'Nobody counts its ships'}
        </span>
      </span>
      {ships?.usual_share != null && (
        <span className="num whitespace-nowrap text-xs leading-5 text-fg">
          {Math.round(ships.usual_share * 100)}%<span className="ml-1 text-2xs text-fg3">of usual</span>
        </span>
      )}
    </Lnk>
  )
}

/* ---------------------------------------------------------------- what changed */
const ROWS = 8
/* the last 30 days, one row to an event, the ones that matter most; and behind a button all of them. A country's own changes of the
   last week, its level, its tripwires and its advice, are sentences of their own and stand under them. */
export function ChangedCard({
  t,
  c,
  core,
  brief,
  live,
  today,
  go,
}: {
  t: Theatre
  c?: CountryFile
  core: string[]
  brief: Brief
  live?: LiveMap
  today: string
  go: Go
}) {
  const rows = useMemo(() => eventRows(brief.feed.filter(f => f.theatre === t.id)), [brief.feed, t.id])
  const files = useCountryFiles(t.newer && !c ? core : [])
  const all = c ? [c] : files.flatMap(f => (f.data ? [f.data] : []))
  const said: Change[] = [
    ...(t.changes ?? []),
    ...all.flatMap(f =>
      (f.changes ?? []).map(x =>
        c && x.what === 'tripwire' ? { ...x, text: `${x.text} Counted inside ${short(t.name)} alone.` } : x,
      ),
    ),
  ].sort((a, b) => b.day.localeCompare(a.day))
  const key = rows.filter(r => r.key),
    first = (key.length ? key : rows).slice(0, ROWS)
  const list = { brief, live, today, go, name: () => '', here: true }
  /* today is in the list only where something happened: the page is about a month, not about the day */
  const days = (xs: typeof rows) => byDay(xs, today).filter(d => d[1].length)
  return (
    <Card id="changed" title="What changed here" figure="30 days">
      {first.length ? <EventDays days={days(first)} {...list} /> : !said.length && <Quiet t={t} c={c ?? all[0]} />}
      {rows.length > first.length && (
        <Fold name="changed" closed={`All ${rows.length} changes`} open="Show only the main ones">
          {() => (
            <div className="mt-3 border-t border-line pt-3">
              <EventDays days={days(rows.filter(r => !first.includes(r)))} {...list} />
            </div>
          )}
        </Fold>
      )}
      {said.length > 0 && (
        <div className={first.length ? 'mt-4' : ''}>
          <h3 className="mb-1 text-xs font-medium text-fg">Levels, tripwires and advice, the last week</h3>
          <ChangeList changes={said} />
        </div>
      )}
    </Card>
  )
}
const Quiet = ({ t, c }: { t: Theatre; c?: CountryFile }) => {
  const from = t.changesFrom ?? c?.changesFrom
  return (
    <p className="text-xs text-fg2">
      {from ? `Nothing has changed here since ${shortDate(from)}.` : 'Nothing has changed here.'}
    </p>
  )
}

/* ---------------------------------------------------------------- what was reported */
const NEWS = 3
export function ReportsCard({ name, live, rows }: { name: string; live?: LiveMap; rows: ReturnType<typeof reports> }) {
  return (
    <Card id="reports" title="Reported on the ground" figure={rows.length ? many(rows.length, 'report') : undefined}>
      {!live ? (
        <Shape kind="rows" n={3} />
      ) : rows.length ? (
        <>
          <Reports live={live} rows={rows.slice(0, NEWS)} />
          {rows.length > NEWS && (
            <Fold name="reports" closed={`All ${rows.length} reports`} open={`Show only the first ${NEWS}`}>
              {() => (
                <div className="mt-2 border-t border-line pt-2">
                  <Reports live={live} rows={rows.slice(NEWS)} />
                </div>
              )}
            </Fold>
          )}
          <CardNote>
            <Explain k="evidence">Graded by source</Explain>, not checked by {NAME}.
          </CardNote>
        </>
      ) : (
        <p className="text-xs text-fg2">No report from {name} in the last week.</p>
      )}
    </Card>
  )
}
