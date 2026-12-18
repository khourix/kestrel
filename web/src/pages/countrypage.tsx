import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Search, ArrowLeft, MapPin } from 'lucide-react'
import { Lnk, Door, Opening, Failed, Shape, Spark, Tabs } from '../components/ui'
import { Glyph } from '../components/glyph'
import { focusOnMap } from '../map/sat'
import {
  useCountries,
  useCountry,
  routeHref,
  shortDate,
  dayYear,
  short,
  type Brief,
  type Route,
  type CountryRow,
  type CountryFile,
  type Advice,
  type OfficialAlert,
  type Sight,
  type CountrySignal,
  type LakeSource,
  type Outlook,
  type CrisisWatchEntry,
} from '../data/data'

/* Countries (December 2026): every country on one list, and a page for each, built from the lake's newest files by
   countrydata.py. A country page opens with one sentence, then four governments' travel advice in their own words, the official
   alerts open there (GDACS, WHO, IODA, USGS) and how well WarWatch can see it. None of it is WarWatch's own judgement, so none of
   it takes a level colour: marks are ink, and a hazard is told by its glyph and its word (DESIGN.md). Wide: the list on the left,
   the country on the right, as in the Guide. Phone: the list, or the country with a way back. */
type Go = (r: Route) => void
const CONTINENT: Record<string, string> = {
  AF: 'Africa',
  AS: 'Asia',
  EU: 'Europe',
  NA: 'North America',
  SA: 'South America',
  OC: 'Oceania',
  AN: 'Antarctica',
}
const ORDER = ['AF', 'AS', 'EU', 'NA', 'SA', 'OC', 'AN']
const GOV: Record<Advice['gov'], string> = { us: 'United States', uk: 'United Kingdom', ca: 'Canada', de: 'Germany' }
const SOURCE: Record<string, string> = {
  travel_us: 'US advice',
  travel_uk: 'UK advice',
  travel_ca: 'Canada advice',
  travel_de: 'Germany advice',
  gdacs: 'GDACS',
  who_don: 'WHO',
  views: 'VIEWS',
  ucdp_candidate: 'UCDP',
  conflictforecast: 'conflictforecast.org',
  jwc: 'Joint War Committee',
  marad: 'US Maritime Administration',
  dtm: 'IOM DTM',
  acled: 'ACLED',
  ioda: 'IODA',
  usgs: 'USGS',
  gdelt: 'GDELT',
}
const plural = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`
const counted = (n: number, one: string) => `${n.toLocaleString('en-GB')} ${n === 1 ? one : one + 's'}`
const WORDS = ['no', 'one', 'two', 'three', 'four']
const say = (n: number) => WORDS[n] ?? String(n)

/* the advice level as four ink squares, filled up to the level: it reads without colour */
function Squares({ level, label }: { level: number | null; label?: string }) {
  return (
    <span
      className="inline-flex shrink-0 items-center gap-0.5"
      role="img"
      aria-label={label ?? (level ? `level ${level} of 4` : 'no level')}
    >
      {[1, 2, 3, 4].map(i => (
        <i
          key={i}
          className={`h-2 w-2 rounded-r1 border ${level && i <= level ? 'border-fg2 bg-fg2' : 'border-line2 bg-transparent'}`}
          aria-hidden
        />
      ))}
    </span>
  )
}

/* the opening: one sentence from the data, in the serif voice */
const cap = (x: string) => x[0].toUpperCase() + x.slice(1)
function opening(c: CountryFile) {
  const n = c.alerts.length
  const kinds = [...new Set(c.alerts.map(a => a.kind))]
  const alerts = n
    ? `${cap(plural(n, 'official alert'))} ${n === 1 ? 'is' : 'are'} open here: ${kinds.slice(0, 3).join(', ')}${kinds.length > 3 ? ' and more' : ''}.`
    : 'No official alert is open here.'
  const t = c.advice.length
  const all = c.advice.filter(a => (a.level ?? 0) >= 4).length
  const some = c.advice.filter(a => (a.level ?? 0) >= 2 && (a.level ?? 0) < 4).length
  const of = (k: number) => (k === t && t > 1 ? `All ${say(t)}` : `${cap(say(k))} of ${say(t)}`)
  const advice = !t
    ? 'None of the four governments WarWatch reads publishes travel advice for it.'
    : all
      ? `${of(all)} ${t === 1 ? 'government advises' : 'governments advise'} against all travel${some ? `, and ${say(some)} against some` : ''}.`
      : some
        ? `${of(some)} ${t === 1 ? 'government advises' : 'governments advise'} against some travel.`
        : `No government that publishes advice warns against travel.`
  return `${alerts} ${advice}`
}

/* which lake files this page could not read, said once, so a quiet section is never read as calm */
function Missing({ sources, keys }: { sources: Record<string, LakeSource>; keys: string[] }) {
  const gone = keys.filter(k => sources[k] && !sources[k].ok)
  if (!gone.length) return null
  return (
    <p className="mt-2 text-2xs leading-snug text-fg3">
      Not read this run: {gone.map(k => `${SOURCE[k] || k} (${sources[k].why})`).join('; ')}.
    </p>
  )
}

/* a forecast count in words a reader can hold: "under 1" below one, whole numbers below 100, then two significant figures
   (4,177 reads "4,200"): VIEWS gives a mean, and more digits would claim a precision it does not have */
const deaths = (n: number) => {
  if (n < 1) return 'under 1'
  const k = n < 100 ? 1 : 10 ** (Math.floor(Math.log10(n)) - 1)
  return (Math.round(n / k) * k).toLocaleString('en-GB')
}
/* a chance as a reader holds it: whole percents, and the two ends said in words rather than as 0% or 100% */
const chance = (x: number | null) =>
  x === null ? 'no figure' : x >= 0.995 ? 'over 99%' : x < 0.005 ? 'under 1%' : `${Math.round(x * 100)}%`
const dayName = (d: string) =>
  new Date(d + 'T00:00Z').toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  })
const monthName = (m: string, short = false) =>
  new Date(m + '-01T00:00Z').toLocaleDateString('en-GB', {
    month: short ? 'short' : 'long',
    year: 'numeric',
    timeZone: 'UTC',
  })
const monthAt = (first: string, i: number) => {
  const [y, m] = first.split('-').map(Number)
  const k = y * 12 + m - 1 + i
  return `${Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, '0')}`
}

/* one CrisisWatch issue's lists for a country in words. An issue is filed under the month its alerts look ahead to, so its
   deteriorated and improved situations are the month before; an entry that is not the country itself (Korean Peninsula)
   is named */
const cwSay = (entries: CrisisWatchEntry[], issue: string, name: string, lead = true) =>
  entries
    .map((e, i) => {
      const up = lead || i > 0
      const said = e.lists.map(l =>
        l === 'alert'
          ? `a conflict risk alert for ${monthName(issue)}`
          : l === 'resolution'
            ? `a resolution opportunity for ${monthName(issue)}`
            : `${l} in ${monthName(monthAt(issue, -1))}`,
      )
      const what = said.length > 1 ? `${said.slice(0, -1).join(', ')} and ${said[said.length - 1]}` : said[0]
      if (e.entry !== name) return `${up ? 'Its' : 'its'} ${e.entry} entry: ${what}`
      return up ? what[0].toUpperCase() + what.slice(1) : what
    })
    .join('. ') + '.'

/* VIEWS's months as plain bars in neutral ink: the shape of the forecast, not a level */
function Bars({ months, first }: { months: number[]; first: string }) {
  const top = Math.max(...months, 1)
  return (
    <div className="mt-2 max-w-[28rem]">
      <div
        role="img"
        aria-label={`VIEWS expected deaths by month: ${months.map((v, i) => `${monthName(monthAt(first, i), true)} ${deaths(v)}`).join(', ')}`}
        className="flex h-8 items-end gap-0.5"
      >
        {months.map((v, i) => (
          <i
            key={i}
            title={`${monthName(monthAt(first, i))}: about ${deaths(v)}`}
            className="min-h-px flex-1 rounded-r1 bg-fg3"
            style={{ height: `${Math.max(3, (v / top) * 100)}%` }}
          />
        ))}
      </div>
      <div className="mt-0.5 flex justify-between text-2xs text-fg3">
        <span>{monthName(first, true)}</span>
        <span>{monthName(monthAt(first, months.length - 1), true)}</span>
      </div>
    </div>
  )
}

/* the outside forecast and the counts it can be read against: VIEWS's expected deaths, conflictforecast.org's chances of
   an outbreak, Crisis Group's monthly lists, UCDP's recorded deaths, ACLED's events, IOM's displacement counts, and the
   marine insurers' war-risk listing and the US government's maritime advisories, each in its own figures and credited */
function OutlookRows({ o, name }: { o: Outlook; name: string }) {
  const v = o.views,
    u = o.ucdp,
    f = o.cf,
    j = o.jwc,
    m = o.marad,
    w = o.cw,
    d = o.dtm,
    a = o.acled
  const row = 'grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)] gap-x-4 gap-y-1 bg-s1 px-4 py-3 max-[640px]:grid-cols-1'
  return (
    <ul className="grid gap-px overflow-hidden rounded-r3 border border-line bg-line">
      <li className={row}>
        <span className="text-xs font-medium text-fg">VIEWS forecast</span>
        {v ? (
          <div className="min-w-0">
            <p className="text-sm leading-snug text-fg">
              About {deaths(v.expected)} {deaths(v.expected) === '1' ? 'death' : 'deaths'} in state-based armed conflict
              expected in {monthName(v.month)}, and {deaths(v.year)} over the {v.months.length} months from then.
            </p>
            {v.year >= 1 && <Bars months={v.months} first={v.month} />}
            <p className="mt-1 text-2xs text-fg3">
              <a href={v.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                VIEWS, Uppsala University and PRIO
              </a>
              {v.data ? ` · from data through ${monthName(v.data)}` : ''}
            </p>
          </div>
        ) : (
          <p className="text-sm leading-snug text-fg3">No VIEWS forecast for {name}</p>
        )}
      </li>
      <li className={row}>
        <span className="text-xs font-medium text-fg">conflictforecast.org</span>
        {f ? (
          <div className="min-w-0">
            <p className="text-sm leading-snug text-fg">
              Armed conflict breaking out: {chance(f.armed3)} within 3 months, {chance(f.armed12)} within 12. Any deadly
              violence: {chance(f.any3)} within 3 months, {chance(f.any12)} within 12.
            </p>
            <p className="mt-0.5 text-2xs leading-snug text-fg2">
              Built for outbreaks in countries at peace; where fighting goes on, both read near certain.
            </p>
            <p className="mt-1 text-2xs text-fg3">
              <a href={f.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                conflictforecast.org, Mueller and Rauh
              </a>
              {f.data ? ` · from data through ${monthName(f.data)}` : ''}
            </p>
          </div>
        ) : (
          <p className="text-sm leading-snug text-fg3">No conflictforecast.org forecast for {name}</p>
        )}
      </li>
      <li className={row}>
        <span className="text-xs font-medium text-fg">CrisisWatch</span>
        {w ? (
          <div className="min-w-0">
            <p className="text-sm leading-snug text-fg">
              {w.entries.length
                ? cwSay(w.entries, w.issue, name)
                : `Not on its lists in the ${monthName(w.issue)} issue.`}
            </p>
            {w.prev && (
              <p className="mt-0.5 text-2xs leading-snug text-fg2">
                {monthName(w.prev.issue)} issue: {cwSay(w.prev.entries, w.prev.issue, name, false)}
              </p>
            )}
            <p className="mt-1 text-2xs text-fg3">
              <a href={w.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                Crisis Group CrisisWatch
              </a>
              {` · issue of ${monthName(w.issue)}`}
            </p>
          </div>
        ) : (
          <p className="text-sm leading-snug text-fg3">Not on CrisisWatch's lists</p>
        )}
      </li>
      <li className={row}>
        <span className="text-xs font-medium text-fg">UCDP count</span>
        {u ? (
          <div className="min-w-0">
            <p className="text-sm leading-snug text-fg">
              {u.deaths ? `${u.deaths.toLocaleString('en-GB')} ${u.deaths === 1 ? 'death' : 'deaths'}` : 'No deaths'} in
              state-based armed conflict recorded in {monthName(u.month)}.
            </p>
            <p className="mt-0.5 text-2xs leading-snug text-fg2">
              Candidate data: UCDP checks and revises it for its yearly release.
            </p>
            <p className="mt-1 text-2xs text-fg3">
              <a href={u.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                Uppsala Conflict Data Program
              </a>
              {u.version ? ` · release ${u.version}` : ''}
            </p>
          </div>
        ) : (
          <p className="text-sm leading-snug text-fg3">No UCDP count this run</p>
        )}
      </li>
      <li className={row}>
        <span className="text-xs font-medium text-fg">ACLED count</span>
        {a ? (
          <div className="min-w-0">
            <p className="text-sm leading-snug text-fg">
              {counted(a.violence, 'political violence event')}
              {a.violence ? ` with ${counted(a.deaths, 'reported death')}` : ''}, {counted(a.civilians, 'event')}{' '}
              targeting civilians and {counted(a.demonstrations, 'demonstration')} recorded in {monthName(a.month)}.
            </p>
            {a.usual && (
              <p className="mt-0.5 text-2xs leading-snug text-fg2">
                A usual month in the year before: {a.usual.violence.toLocaleString('en-GB')} political violence events,{' '}
                {a.usual.civilians.toLocaleString('en-GB')} targeting civilians,{' '}
                {a.usual.demonstrations.toLocaleString('en-GB')} demonstrations. The kinds can overlap; the newest
                months are revised as reports come in.
              </p>
            )}
            <p className="mt-1 text-2xs text-fg3">
              <a href={a.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                ACLED
              </a>
              {' · through HDX HAPI'}
            </p>
          </div>
        ) : (
          <p className="text-sm leading-snug text-fg3">No ACLED count for {name}</p>
        )}
      </li>
      <li className={row}>
        <span className="text-xs font-medium text-fg">Displacement</span>
        {d ? (
          <div className="min-w-0">
            {d.rounds.map((x, i) => (
              <p key={i} className={`text-sm leading-snug text-fg ${i ? 'mt-1' : ''}`}>
                {x.idps.toLocaleString('en-GB')} internally displaced {x.idps === 1 ? 'person' : 'people'} counted on{' '}
                {dayName(x.date)}
                {x.operation ? ` (${x.operation}${x.round ? `, round ${x.round}` : ''})` : ''}
                {x.prev ? `, against ${x.prev.idps.toLocaleString('en-GB')} on ${dayName(x.prev.date)}` : ''}.
              </p>
            ))}
            {d.rounds.length > 1 && (
              <p className="mt-0.5 text-2xs leading-snug text-fg2">
                Each IOM operation surveys its own areas, so their counts are not added together.
              </p>
            )}
            <p className="mt-1 text-2xs text-fg3">
              <a href={d.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                IOM Displacement Tracking Matrix
              </a>
            </p>
          </div>
        ) : (
          <p className="text-sm leading-snug text-fg3">No IOM displacement count for {name}</p>
        )}
      </li>
      <li className={row}>
        <span className="text-xs font-medium text-fg">War-risk listing</span>
        {j ? (
          <div className="min-w-0">
            <p className="text-sm leading-snug text-fg">
              {j.country
                ? `${name} is a listed area: marine insurers must be told of a voyage there and may charge for war risk.`
                : `${name} is not listed itself, but listed waters reach it.`}
              {j.country && j.waters.length > 0 ? ' Listed waters reach it too.' : ''}
            </p>
            {(j.scope || j.waters.length > 0) && (
              <p className="mt-0.5 text-2xs leading-snug text-fg2">
                {[j.scope, ...j.waters.map(w => `Waters: ${w}`)].filter(Boolean).join('. ')}.
              </p>
            )}
            <p className="mt-1 text-2xs text-fg3">
              <a href={j.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                Joint War Committee
              </a>
              {` · circular ${j.ref}`}
              {j.issued ? ` of ${dayName(j.issued)}` : ''}
            </p>
          </div>
        ) : (
          <p className="text-sm leading-snug text-fg3">
            Not on the Joint War Committee's listed areas for marine war risk
          </p>
        )}
      </li>
      {m && (
        <li className={row}>
          <span className="text-xs font-medium text-fg">US maritime advisories</span>
          {m.advisories.length ? (
            <div className="min-w-0">
              <p className="text-sm leading-snug text-fg">
                {m.advisories.length === 1
                  ? `An advisory in force names ${name} or the waters off it.`
                  : `${m.advisories.length} advisories in force name ${name} or the waters off it.`}
              </p>
              {m.advisories.map(a => (
                <p key={a.num} className="mt-0.5 text-2xs leading-snug text-fg2">
                  <a href={a.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg2">
                    {a.num}
                  </a>
                  {`: ${a.title}`}
                  {a.from ? `. From ${dayName(a.from)}` : ''}
                  {a.until ? ` to ${dayName(a.until)}` : ''}.
                </p>
              ))}
              <p className="mt-1 text-2xs text-fg3">
                <a href={m.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                  US Maritime Administration, MSCI advisories
                </a>
              </p>
            </div>
          ) : (
            <p className="text-sm leading-snug text-fg3">No US maritime advisory in force names {name} or its waters</p>
          )}
        </li>
      )}
    </ul>
  )
}

function AdviceRows({ advice }: { advice: Advice[] }) {
  return (
    <ul className="grid gap-px overflow-hidden rounded-r3 border border-line bg-line">
      {(['us', 'uk', 'ca', 'de'] as const).map(g => {
        const a = advice.find(x => x.gov === g)
        return (
          <li
            key={g}
            className="grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)] gap-x-4 gap-y-1 bg-s1 px-4 py-3 max-[640px]:grid-cols-1"
          >
            <div className="flex items-center gap-2">
              <Squares
                level={a?.level ?? null}
                label={a?.level ? `${GOV[g]}: level ${a.level} of 4 on the US scale` : `${GOV[g]}: no advice`}
              />
              <span className="text-xs font-medium text-fg">{GOV[g]}</span>
            </div>
            {a ? (
              <div className="min-w-0">
                <p className="text-sm leading-snug text-fg">{a.says}</p>
                {a.parts.map((p, i) => (
                  <p key={i} className="mt-0.5 text-2xs leading-snug text-fg2">
                    {p}
                  </p>
                ))}
                <p className="mt-1 text-2xs text-fg3">
                  {a.url ? (
                    <a href={a.url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                      {a.who}
                    </a>
                  ) : (
                    a.who
                  )}
                  {a.date ? ` · ${shortDate(a.date)} ${a.date.slice(0, 4)}` : ''}
                </p>
              </div>
            ) : (
              <p className="text-sm leading-snug text-fg3">No advice published for this country</p>
            )}
          </li>
        )
      })}
    </ul>
  )
}

function AlertRows({ alerts }: { alerts: OfficialAlert[] }) {
  return (
    <ul className="grid gap-px overflow-hidden rounded-r3 border border-line bg-line">
      {alerts.map((a, i) => (
        <li key={i} className="flex items-start gap-3 bg-s1 px-4 py-3">
          <span className="mt-0.5">
            <Glyph kind={a.kind} />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-sm leading-snug text-fg">{a.title}</p>
            <p className="mt-0.5 text-2xs leading-snug text-fg2">
              {cap(a.kind)}
              {a.level ? ` · ${a.source} ${a.level}` : ''}
              {a.date ? ` · ${dayYear(a.date)}` : ''}
              {a.until && a.until !== a.date ? ` to ${dayYear(a.until)}` : ''}
            </p>
          </div>
          <a href={a.url} target="_blank" rel="noreferrer" className="tap lnk mt-0.5 shrink-0 text-2xs !text-fg3">
            {a.source}
          </a>
        </li>
      ))}
    </ul>
  )
}

const GRADE: Record<Sight['grade'], [string, number]> = {
  good: ['Good', 3],
  fair: ['Fair', 2],
  poor: ['Poor', 1],
  unknown: ['Not known', 0],
}
function SightRows({ sees }: { sees: Sight[] }) {
  return (
    <ul className="grid gap-px overflow-hidden rounded-r3 border border-line bg-line">
      {sees.map(s => (
        <li
          key={s.family}
          className="grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)] items-baseline gap-x-4 gap-y-1 bg-s1 px-4 py-3 max-[640px]:grid-cols-1"
        >
          <span className="text-xs font-medium text-fg">{s.family}</span>
          <div className="min-w-0">
            <p className="flex items-center gap-2 text-sm text-fg">
              <span className="inline-flex gap-0.5" aria-hidden>
                {[1, 2, 3].map(i => (
                  <i key={i} className={`h-2.5 w-1.5 rounded-r1 ${i <= GRADE[s.grade][1] ? 'bg-fg2' : 'bg-line2'}`} />
                ))}
              </span>
              {GRADE[s.grade][0]}
            </p>
            <p className="mt-0.5 text-2xs leading-snug text-fg2">{s.says}</p>
          </div>
        </li>
      ))}
    </ul>
  )
}

/* the per-country daily signals (countrysignals.py): the newest value, its day, the last 30 days as a line, and the usual once
   two weeks are kept. Counts of what the feeds hold, not WarWatch's judgement, so the ink stays neutral */
const sigNum = (s: CountrySignal, v: number) =>
  s.unit === 'percent'
    ? `${v.toFixed(v < 10 ? 1 : 0)}%`
    : v.toLocaleString('en-GB', { maximumFractionDigits: v < 100 && v % 1 ? 1 : 0 })
type Span = 'days' | 'year' | 'all'
const SPANS = [
  ['days', '30 days'],
  ['year', 'Year'],
  ['all', 'All'],
] as const
const SPAN_LINE: Record<Span, string> = {
  days: 'the last 30 days',
  year: 'the last year, a week at a time',
  all: 'the whole record, a month at a time',
}
const monthYear = (d: string) =>
  new Date(d.slice(0, 7) + '-01T00:00Z').toLocaleDateString('en-GB', {
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  })
function SignalTiles({ signals, name, span }: { signals: CountrySignal[]; name: string; span: Span }) {
  return (
    <ul className="grid gap-px overflow-hidden rounded-r3 border border-line bg-line @[640px]:grid-cols-2">
      {signals.map(s => {
        const pts = span === 'all' ? (s.months ?? []) : span === 'year' ? (s.weeks ?? []) : s.points,
          v = pts.map(p => p[1])
        return (
          <li key={s.id} className="min-w-0 bg-s1 px-4 py-3">
            <div className="flex items-baseline justify-between gap-3">
              <p className="min-w-0 truncate text-xs font-medium text-fg">{s.label}</p>
              <a href={s.url} target="_blank" rel="noreferrer" className="tap lnk shrink-0 text-2xs !text-fg3">
                {s.source}
              </a>
            </div>
            <div className="mt-0.5 grid grid-cols-[minmax(0,1fr)_minmax(0,8rem)] items-center gap-4">
              <p className="flex min-w-0 items-baseline gap-2">
                <span className="num text-base font-semibold text-fg">
                  {s.latest == null ? '–' : sigNum(s, s.latest)}
                </span>
                {s.unit !== 'percent' && s.latest != null && (
                  <span className="truncate text-2xs text-fg2">{s.unit}</span>
                )}
                {s.day && <span className="shrink-0 text-2xs text-fg3">· {shortDate(s.day)}</span>}
              </p>
              <Spark
                v={v}
                w="fill"
                h={24}
                variant="line"
                zero={s.unit !== 'percent'}
                rule={s.usual ?? false}
                label={`${s.label} in ${name}, ${SPAN_LINE[span]}`}
              />
            </div>
            <p className="mt-1 text-2xs leading-snug text-fg2">
              {s.says}.{' '}
              <span className="text-fg3">
                {s.latest == null ? 'Too few to give a value yet. ' : ''}
                {s.since ? `On record since ${monthYear(s.since)}. ` : ''}
                {s.usual != null
                  ? `Usual ${sigNum(s, s.usual)}, the median of the 90 days before.`
                  : s.latest != null
                    ? `${plural(s.kept, 'day')} kept; a usual from 14.`
                    : ''}
              </span>
            </p>
          </li>
        )
      })}
    </ul>
  )
}

function Part({ title, aside, children }: { title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="mt-6">
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <h2 className="eyebrow">{title}</h2>
        {aside && <span className="text-2xs text-fg3">{aside}</span>}
      </div>
      {children}
    </section>
  )
}

/* the map shows the country: back to World's map, flown to its box */
function showOnMap(c: CountryFile, go: Go) {
  const b = c.box
  const ll: [number, number] | null = b ? [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2] : c.ll
  if (!ll) return
  const span = b ? Math.max(b[2] - b[0], (b[3] - b[1]) * 1.4, 0.5) : 4
  const zoom = Math.max(2, Math.min(7, Math.log2(360 / span) - 0.6))
  go({ v: 'map' })
  setTimeout(() => focusOnMap({ kind: 'place', ll, zoom }), 350)
}

function CountryPage({ id, go, phone }: { id: string; go: Go; phone: boolean }) {
  const q = useCountry(id)
  const [span, setSpan] = useState<Span>('days')
  if (q.isPending) return <Shape kind="page" />
  if (q.error || !q.data)
    return (
      <Failed
        what="this country"
        error={q.error}
        retry={() => q.refetch()}
        back={['All countries', () => go({ v: 'country' })]}
        className=""
      />
    )
  const c = q.data
  const facts = [
    c.capital && `Capital ${c.capital}`,
    c.population
      ? `${c.population >= 1e6 ? (c.population / 1e6).toFixed(c.population >= 1e7 ? 0 : 1) + ' million' : c.population.toLocaleString('en-GB')} people`
      : null,
    CONTINENT[c.continent],
    c.iso3,
  ].filter(Boolean) as string[]
  const lake = Object.values(c.sources)
    .map(s => s.stored)
    .filter(Boolean)
    .sort() as string[]
  return (
    <article aria-labelledby="country-h" className="max-w-[920px]">
      <p className="eyebrow">Country</p>
      <h1
        id="country-h"
        className={`mt-1 font-semibold leading-tight tracking-tighter ${phone ? 'text-lg' : 'text-xl'}`}
      >
        {c.name}
      </h1>
      <p className="mt-1 text-2xs text-fg3">{facts.join(' · ')}</p>
      <Opening
        className="mt-3"
        sentence={opening(c)}
        how={
          <>
            Advice is each government's own words, with its date and a link. The squares put it on the US scale of 1 to
            4 so the four can be compared; the UK's and Germany's own scales are worded differently. Alerts are the
            authorities' own: GDACS disasters at Orange or Red, WHO outbreak notices of the last 90 days, internet
            outages IODA saw in the last 7 days, and earthquakes USGS reports. WarWatch adds no level here.
          </>
        }
      />
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {c.theatres.map(t => (
          <Lnk
            key={t.id}
            to={{ v: 'theatre', id: t.id }}
            go={go}
            className="inline-flex min-h-8 max-[899px]:min-h-11 items-center gap-2 rounded-r2 border border-line2 px-3 text-xs text-fg hover:border-fg3"
          >
            Open the {short(t.name)} theatre
          </Lnk>
        ))}
        {(c.box || c.ll) && (
          <button
            type="button"
            onClick={() => showOnMap(c, go)}
            className="tap inline-flex min-h-8 max-[899px]:min-h-11 items-center gap-2 rounded-r2 border border-line2 px-3 text-xs text-fg2 hover:border-fg3 hover:text-fg"
          >
            <MapPin size={14} aria-hidden />
            Show on the map
          </button>
        )}
      </div>

      <Part title="Travel advice" aside="four governments, in their own words">
        <AdviceRows advice={c.advice} />
        <Missing sources={c.sources} keys={['travel_us', 'travel_uk', 'travel_ca', 'travel_de']} />
      </Part>

      <Part title="Official alerts" aside={c.alerts.length ? `${c.alerts.length} open` : undefined}>
        {c.alerts.length ? (
          <AlertRows alerts={c.alerts} />
        ) : (
          <p className="rounded-r3 border border-line bg-s1 px-4 py-3 text-sm text-fg2">
            None open. GDACS, WHO, IODA and USGS have nothing current for {c.name}.
          </p>
        )}
        <Missing sources={c.sources} keys={['gdacs', 'who_don', 'ioda', 'usgs']} />
      </Part>

      {c.outlook && (
        <Part
          title="Outside forecast"
          aside={`${c.outlook.marad ? 'eight' : 'seven'} outside sources, in their own figures`}
        >
          <OutlookRows o={c.outlook} name={c.name} />
          <Missing sources={c.sources} keys={['views', 'conflictforecast', 'ucdp_candidate', 'acled', 'dtm']} />
        </Part>
      )}

      {c.signals && c.signals.length > 0 && (
        <Part
          title="Daily signals"
          aside={
            <Tabs
              tabs={SPANS}
              value={span}
              onChange={setSpan}
              label="How far back the lines go"
              variant="seg"
              size="sm"
            />
          }
        >
          <SignalTiles signals={c.signals} name={c.name} span={span} />
          <p className="mt-2 text-2xs leading-snug text-fg3">
            The same counts for every country, from the files WarWatch stores each day and, before those began, each
            source's own archive: GDELT's news events from 2013, OONI's internet tests from 2012, the aircraft GPSJam
            heard from 2022 and NASA's fire detections from 2018. A week or a month is drawn as its mean per day. They
            show what the feeds hold here, not a level; the theatres read many more signals.
          </p>
        </Part>
      )}

      <Part title="How well WarWatch sees here">
        <SightRows sees={c.sees} />
        <p className="mt-2 text-2xs leading-snug text-fg3">
          Where WarWatch sees poorly, a quiet page is not a calm country.
        </p>
      </Part>

      {c.neighbours.length > 0 && (
        <Part title="Neighbours">
          <ul className="flex flex-wrap gap-2">
            {c.neighbours.map(n => (
              <li key={n.id}>
                <Lnk
                  to={{ v: 'country', id: n.id }}
                  go={go}
                  className="inline-flex min-h-8 max-[899px]:min-h-11 items-center rounded-r2 border border-line px-3 text-xs text-fg2 hover:border-fg3 hover:text-fg"
                >
                  {n.name}
                </Lnk>
              </li>
            ))}
          </ul>
        </Part>
      )}
      <p className="mt-6 text-2xs leading-snug text-fg3">
        From the files WarWatch stores of each feed
        {lake.length ? `, the newest stored ${lake[lake.length - 1].slice(0, 16).replace('T', ' ')} UTC` : ''}. Codes
        from GeoNames (CC BY 4.0) and the governments' own lists.
      </p>
      {c.theatres[0] ? (
        <Door
          to={{ v: 'theatre', id: c.theatres[0].id }}
          go={go}
          label={short(c.theatres[0].name)}
          sub="The theatre that covers it"
        />
      ) : (
        <Door to={{ v: 'country' }} go={go} label="All countries" sub="Advice and alerts everywhere" />
      )}
    </article>
  )
}

/* no country picked (wide): where the alerts and the strongest advice are now */
function Overview({ rows, go }: { rows: CountryRow[]; go: Go }) {
  const alerts = [...rows].filter(r => r.alerts).sort((a, b) => b.alerts - a.alerts || a.name.localeCompare(b.name))
  const top = rows.filter(r => r.advice === 4).sort((a, b) => a.name.localeCompare(b.name))
  const fc = rows
    .filter(r => (r.expected ?? 0) >= 1)
    .sort((a, b) => (b.expected ?? 0) - (a.expected ?? 0))
    .slice(0, 12)
  /* a blind spot matters most where a government warns: WarWatch sees these poorly (thin news, few aircraft heard, few internet
     tests, no theatre; countrydata.overall)
     though at least one of the four governments advises reconsidering travel or more */
  const poor = rows.filter(r => r.sees === 'poor'),
    warned = poor
      .filter(r => (r.advice ?? 0) >= 3)
      .sort((a, b) => (b.advice ?? 0) - (a.advice ?? 0) || a.name.localeCompare(b.name))
  /* two columns when there is room, read down each column; a row never splits */
  const list = (xs: CountryRow[], side: (r: CountryRow) => ReactNode) =>
    xs.length ? (
      <ul className="gap-x-6 @[640px]:columns-2">
        {xs.map(r => (
          <li key={r.id} className="break-inside-avoid border-t border-line">
            <Lnk
              to={{ v: 'country', id: r.id }}
              go={go}
              className="flex min-h-10 items-center justify-between gap-3 px-1 py-2 text-sm text-fg hover:bg-s2"
            >
              <span className="min-w-0 truncate">{r.name}</span>
              <span className="shrink-0 text-2xs text-fg2">{side(r)}</span>
            </Lnk>
          </li>
        ))}
      </ul>
    ) : (
      <p className="border-t border-line px-1 py-2 text-sm text-fg2">None.</p>
    )
  return (
    <div className="max-w-[920px]">
      <Part title="Where official alerts are open" aside={plural(alerts.length, 'country', 'countries')}>
        {alerts.length ? (
          list(alerts, r => plural(r.alerts, 'alert'))
        ) : (
          <p className="text-sm text-fg2">None open anywhere.</p>
        )}
      </Part>
      <Part title="Where a government advises against all travel" aside={plural(top.length, 'country', 'countries')}>
        {list(top, r => (r.theatres.length ? 'in a theatre' : ''))}
      </Part>
      {fc.length > 0 && (
        <Part title="Where VIEWS expects the most conflict deaths" aside="this month, as VIEWS forecasts it">
          {list(fc, r => `about ${deaths(r.expected ?? 0)}`)}
        </Part>
      )}
      {poor.length > 0 && (
        <Part
          title="Where governments warn but WarWatch sees poorly"
          aside={`${warned.length} of the ${poor.length} where the news, aircraft and internet tests are all thin`}
        >
          {list(warned, r => `advice level ${r.advice} of 4`)}
        </Part>
      )}
    </div>
  )
}

function Heading({ id, className }: { id?: string; className: string }) {
  return id ? <h2 className={className}>Countries</h2> : <h1 className={className}>Countries</h1>
}

export function CountryView({ id, go, phone = false }: { id?: string; brief?: Brief; go: Go; phone?: boolean }) {
  const q = useCountries()
  const [find, setFind] = useState('')
  useEffect(() => {
    if (phone) document.querySelector('[data-phone-scroll]')?.scrollTo({ top: 0 })
  }, [id, phone])
  const rows = useMemo(() => q.data?.countries || [], [q.data])
  const shown = useMemo(() => {
    const f = find.trim().toLowerCase()
    return f
      ? rows.filter(r => `${r.name} ${r.iso2} ${r.id} ${CONTINENT[r.continent] || ''}`.toLowerCase().includes(f))
      : rows
  }, [rows, find])
  const groups = useMemo(
    () =>
      ORDER.map(
        k => [k, shown.filter(r => r.continent === k).sort((a, b) => a.name.localeCompare(b.name))] as const,
      ).filter(([, xs]) => xs.length),
    [shown],
  )
  const withAlerts = rows.filter(r => r.alerts).length
  const nav = (
    <nav aria-label="Countries" className="flex h-full min-h-0 flex-col">
      {/* one h1 a page: with a country open beside it, the list's heading steps down */}
      <Heading id={id} className={`font-semibold leading-none tracking-tighter ${phone ? 'text-lg' : 'text-xl'}`} />
      <Opening
        className="mt-2"
        sentence={
          rows.length
            ? `${rows.length} countries and territories. Official alerts are open in ${plural(withAlerts, 'of them', 'of them')}.`
            : 'Every country: travel advice from four governments and the official alerts open there.'
        }
        how="The squares beside a name are the strongest travel advice of the four governments, on the US scale of 1 to 4. The number is how many official alerts are open there."
      />
      <label className="mt-3 flex h-9 max-[899px]:h-11 shrink-0 items-center gap-2 rounded-r2 border border-line bg-s1 px-3 focus-within:border-line2">
        <Search size={14} className="text-fg3" aria-hidden />
        <input
          value={find}
          onChange={e => setFind(e.target.value)}
          placeholder="Find a country"
          aria-label="Find a country"
          className="w-full bg-transparent text-sm outline-none placeholder:text-fg3"
        />
      </label>
      <div className="scroll-thin mt-3 min-h-0 flex-1 overflow-y-auto pr-1">
        {q.isPending && <Shape kind="rows" n={10} />}
        {q.error && <Failed what="the country list" error={q.error} retry={() => q.refetch()} className="" />}
        {groups.map(([k, xs]) => (
          <div key={k} className="mb-3">
            <p className="eyebrow mb-1 px-3">{CONTINENT[k]}</p>
            <ul>
              {xs.map(r => (
                <li key={r.id}>
                  <a
                    href={routeHref({ v: 'country', id: r.id })}
                    onClick={e => {
                      if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
                      e.preventDefault()
                      go({ v: 'country', id: r.id })
                    }}
                    aria-current={id === r.id ? 'page' : undefined}
                    className={`flex min-h-8 pointer-coarse:min-h-11 max-[899px]:min-h-11 items-center justify-between gap-2 rounded-r2 px-3 py-1 text-sm transition-colors duration-hover ${id === r.id ? 'bg-s3 font-medium text-fg' : 'text-fg2 hover:bg-s2 hover:text-fg'}`}
                  >
                    <span className="min-w-0 truncate">{r.name}</span>
                    <span className="flex shrink-0 items-center gap-2">
                      {r.alerts > 0 && (
                        <span className="num text-2xs text-fg2" aria-label={plural(r.alerts, 'official alert')}>
                          {r.alerts}
                        </span>
                      )}
                      <Squares
                        level={r.advice}
                        label={r.advice ? `strongest advice: level ${r.advice} of 4` : 'no advice'}
                      />
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </div>
        ))}
        {!q.isPending && !groups.length && rows.length > 0 && (
          <p className="px-3 text-sm text-fg2">No country matches.</p>
        )}
      </div>
    </nav>
  )
  const known = !id || !rows.length || rows.some(r => r.id === id)
  const page = !known ? (
    <div className="max-w-[640px]">
      <p className="eyebrow">Country</p>
      <h1 className="mt-1 text-xl font-semibold tracking-tighter">No country with that code</h1>
      <p className="mt-2 text-sm text-fg2">
        Country addresses use the three-letter ISO code in lower case, such as /country/cod/.
      </p>
      <Door to={{ v: 'country' }} go={go} label="All countries" />
    </div>
  ) : id ? (
    <CountryPage key={id} id={id} go={go} phone={phone} />
  ) : (
    <Overview rows={rows} go={go} />
  )
  if (phone)
    return (
      <div className="flex flex-col px-3 pb-4 pt-3">
        {id ? (
          <>
            <Lnk
              to={{ v: 'country' }}
              go={go}
              className="tap mb-2 inline-flex h-9 shrink-0 items-center gap-2 self-start text-xs text-fg2"
            >
              <ArrowLeft size={14} aria-hidden />
              All countries
            </Lnk>
            {page}
          </>
        ) : (
          nav
        )}
      </div>
    )
  return (
    <div className="grid h-full min-h-0 grid-cols-[clamp(240px,22vw,320px)_minmax(0,1fr)]">
      <div className="min-h-0 border-r border-line px-4 pb-3 pt-5">{nav}</div>
      <div className="@container scroll-thin min-h-0 overflow-y-auto px-8 pb-4 pt-5">{page}</div>
    </div>
  )
}
