import { Glyph } from '../components/glyph'
import {
  shortDate,
  dayYear,
  type CountryFile,
  type Advice,
  type OfficialAlert,
  type LakeSource,
  type Outlook,
  type CrisisWatchEntry,
} from '../data/data'
import { NAME } from '../data/brand'

/* A country's context (December 2026, from pages/countrypage.tsx, whose list Places took over in K7): four governments' travel
   advice in their own words, the official alerts open there (GDACS, WHO, IODA, USGS) and the outside outlook, as the country
   dossier's Context tab shows them (place/country.tsx). None of it is the app's own judgement, so none of it takes a level colour:
   marks are ink, and a hazard is told by its glyph and its word (DESIGN.md). */
export const CONTINENT: Record<string, string> = {
  AF: 'Africa',
  AS: 'Asia',
  EU: 'Europe',
  NA: 'North America',
  SA: 'South America',
  OC: 'Oceania',
  AN: 'Antarctica',
}
const GOV: Record<Advice['gov'], string> = { us: 'United States', uk: 'United Kingdom', ca: 'Canada', de: 'Germany' }
export const SOURCE: Record<string, string> = {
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
export function Squares({ level, label }: { level: number | null; label?: string }) {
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
export function opening(c: CountryFile) {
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
    ? `None of the four governments ${NAME} reads publishes travel advice for it.`
    : all
      ? `${of(all)} ${t === 1 ? 'government advises' : 'governments advise'} against all travel${some ? `, and ${say(some)} against some` : ''}.`
      : some
        ? `${of(some)} ${t === 1 ? 'government advises' : 'governments advise'} against some travel.`
        : `No government that publishes advice warns against travel.`
  return `${alerts} ${advice}`
}

/* which lake files this page could not read, said once, so a quiet section is never read as calm */
export function Missing({ sources, keys }: { sources: Record<string, LakeSource>; keys: string[] }) {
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
export const monthName = (m: string, short = false) =>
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
   marine insurers' war-risk listing, each in its own figures and credited */
export function OutlookRows({ o, name }: { o: Outlook; name: string }) {
  const v = o.views,
    u = o.ucdp,
    f = o.cf,
    j = o.jwc,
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
    </ul>
  )
}

export function AdviceRows({ advice }: { advice: Advice[] }) {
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

export function AlertRows({ alerts }: { alerts: OfficialAlert[] }) {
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
