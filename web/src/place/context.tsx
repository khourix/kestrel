import { Fragment, type ReactNode } from 'react'
import { lowerFirst } from '../data/signalwords'
import { trouble } from '../data/trouble'
import { Glyph } from '../components/glyph'
import {
  shortDate,
  dayYear,
  type CountryFile,
  type CountrySignal,
  type Advice,
  type OfficialAlert,
  type LakeSource,
  type Outlook,
  type CrisisWatchEntry,
  type PlaceHealth,
  type Sight,
} from '../data/data'
import { NAME } from '../data/brand'
import { Card, CardNote, Fold } from './page'
import { Absent } from './parts'

/* What others say about a country, each in its own words and figures: four governments' travel advice, the official alerts open there
   (GDACS, WHO, IODA, USGS), the outside forecasts and counts, and how well the app sees there. The country's page shows these cards, and so
   does the page of the theatre it shares its name with. None of it is the app's own judgement, so none of it takes a level's colour. */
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

/* a step out of four, or out of `of`, as ink dots filled up to it: it reads without colour */
export function Squares({ level, label, of = 4 }: { level: number | null; label?: string; of?: number }) {
  return (
    <span
      className="inline-flex shrink-0 items-center gap-0.5"
      role="img"
      aria-label={label ?? (level ? `level ${level} of ${of}` : 'no level')}
    >
      {Array.from({ length: of }, (_, i) => i + 1).map(i => (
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
      Not read this run:{' '}
      {gone
        .map(k => `${SOURCE[k] || k.replace(/_/g, ' ')}: ${trouble({ source: k, why: sources[k].why || '' }).says}`)
        .join(' ')}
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

/* one voice: who speaks, what they say, and where that is from */
function Voice({
  who,
  note,
  from,
  children,
}: {
  who: ReactNode
  note?: ReactNode
  from: ReactNode
  children: ReactNode
}) {
  return (
    <li className="border-t border-line py-3 first:border-0 first:pt-0 last:pb-0">
      <p className="text-2xs leading-snug text-fg3">{who}</p>
      <div className="mt-0.5 text-xs leading-snug text-fg [text-wrap:pretty]">{children}</div>
      {note && <p className="mt-1 text-2xs leading-snug text-fg2">{note}</p>}
      <p className="mt-1 text-2xs leading-snug text-fg3">{from}</p>
    </li>
  )
}
const Source = ({ url, children }: { url: string; children: ReactNode }) => (
  <a href={url} target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
    {children}
  </a>
)

/* the outside forecast and the counts it can be read against: VIEWS's expected deaths, conflictforecast.org's chances of
   an outbreak, Crisis Group's monthly lists, UCDP's recorded deaths, ACLED's events, IOM's displacement counts, and the
   marine insurers' war-risk listing, each in its own figures and credited. One with nothing on the country is named in the note. */
type Said = { id: string; who: string; row: ReactNode }
function voices(o: Outlook, name: string): Said[] {
  const v = o.views,
    u = o.ucdp,
    f = o.cf,
    j = o.jwc,
    w = o.cw,
    d = o.dtm,
    a = o.acled
  const of = (id: string, who: string, row: ReactNode): Said => ({ id, who, row })
  return [
    of(
      'views',
      'VIEWS',
      v && (
        <Voice
          who="Deaths expected"
          from={
            <>
              <Source url={v.url}>VIEWS, Uppsala University and PRIO</Source>
              {v.data ? `, from data through ${monthName(v.data)}` : ''}
            </>
          }
        >
          {v.expected < 1
            ? 'Fewer than one death'
            : `About ${deaths(v.expected)} ${deaths(v.expected) === '1' ? 'death' : 'deaths'}`}{' '}
          in state-based armed conflict in {monthName(v.month)}, and {v.year < 1 ? 'fewer than one' : deaths(v.year)}{' '}
          over the {v.months.length} months from then.
          {v.year >= 1 && <Bars months={v.months} first={v.month} />}
        </Voice>
      ),
    ),
    of(
      'cf',
      'conflictforecast.org',
      f && (
        <Voice
          who="Chance of an outbreak"
          note="Built for outbreaks in countries at peace; where fighting goes on, both read near certain."
          from={
            <>
              <Source url={f.url}>conflictforecast.org, Mueller and Rauh</Source>
              {f.data ? `, from data through ${monthName(f.data)}` : ''}
            </>
          }
        >
          Armed conflict breaking out: {chance(f.armed3)} within 3 months, {chance(f.armed12)} within 12. Any deadly
          violence: {chance(f.any3)} within 3 months, {chance(f.any12)} within 12.
        </Voice>
      ),
    ),
    of(
      'cw',
      'CrisisWatch',
      w && (
        <Voice
          who="CrisisWatch"
          note={
            w.prev ? `${monthName(w.prev.issue)} issue: ${cwSay(w.prev.entries, w.prev.issue, name, false)}` : undefined
          }
          from={
            <>
              <Source url={w.url}>Crisis Group CrisisWatch</Source>, issue of {monthName(w.issue)}
            </>
          }
        >
          {w.entries.length ? cwSay(w.entries, w.issue, name) : `Not on its lists in the ${monthName(w.issue)} issue.`}
        </Voice>
      ),
    ),
    of(
      'ucdp',
      'UCDP',
      u && (
        <Voice
          who="Deaths recorded"
          note="Candidate data: UCDP checks and revises it for its yearly release."
          from={
            <>
              <Source url={u.url}>Uppsala Conflict Data Program</Source>
              {u.version ? `, release ${u.version}` : ''}
            </>
          }
        >
          {u.deaths ? counted(u.deaths, 'death') : 'No deaths'} in state-based armed conflict in {monthName(u.month)}.
        </Voice>
      ),
    ),
    of(
      'acled',
      'ACLED',
      a && (
        <Voice
          who="Events recorded"
          note={
            a.usual &&
            `A usual month in the year before: ${a.usual.violence.toLocaleString('en-GB')} political violence events, ${a.usual.civilians.toLocaleString('en-GB')} targeting civilians, ${a.usual.demonstrations.toLocaleString('en-GB')} demonstrations. The kinds can overlap; the newest months are revised as reports come in.`
          }
          from={
            <>
              <Source url={a.url}>ACLED</Source>, through HDX HAPI
            </>
          }
        >
          {counted(a.violence, 'political violence event')}
          {a.violence ? ` with ${counted(a.deaths, 'reported death')}` : ''}, {counted(a.civilians, 'event')} targeting
          civilians and {counted(a.demonstrations, 'demonstration')} in {monthName(a.month)}.
        </Voice>
      ),
    ),
    of(
      'dtm',
      'the IOM',
      d && (
        <Voice
          who="People displaced"
          note={
            d.rounds.length > 1 && 'Each IOM operation surveys its own areas, so their counts are not added together.'
          }
          from={<Source url={d.url}>IOM Displacement Tracking Matrix</Source>}
        >
          {d.rounds.map((x, i) => (
            <p key={i} className={i ? 'mt-1' : ''}>
              {x.idps.toLocaleString('en-GB')} internally displaced {x.idps === 1 ? 'person' : 'people'} counted on{' '}
              {dayName(x.date)}
              {x.operation ? ` (${x.operation}${x.round ? `, round ${x.round}` : ''})` : ''}
              {x.prev ? `, against ${x.prev.idps.toLocaleString('en-GB')} on ${dayName(x.prev.date)}` : ''}.
            </p>
          ))}
        </Voice>
      ),
    ),
    of(
      'jwc',
      "the insurers' Joint War Committee",
      j && (
        <Voice
          who="War-risk listing"
          note={
            (j.scope || j.waters.length > 0) &&
            `${[j.scope, ...j.waters.map(x => `Waters: ${x}`)].filter(Boolean).join('. ')}.`
          }
          from={
            <>
              <Source url={j.url}>Joint War Committee</Source>, circular {j.ref}
              {j.issued ? ` of ${dayName(j.issued)}` : ''}
            </>
          }
        >
          {j.country
            ? `${name} is a listed area: marine insurers must be told of a voyage there and may charge for war risk.`
            : `${name} is not listed itself, but listed waters reach it.`}
          {j.country && j.waters.length > 0 ? ' Listed waters reach it too.' : ''}
        </Voice>
      ),
    ),
  ]
}
const SAY = 2
export function OutlookCard({ c }: { c: CountryFile }) {
  if (!c.outlook) return null
  const all = voices(c.outlook, c.name),
    said = all.filter(x => x.row),
    none = all.filter(x => !x.row).map(x => x.who)
  const list = (xs: Said[]) => (
    <ul>
      {xs.map(x => (
        <Fragment key={x.id}>{x.row}</Fragment>
      ))}
    </ul>
  )
  return (
    <Card id="outlook" title="Outside forecasts and counts" figure="in their own figures">
      {said.length ? list(said.slice(0, SAY)) : <p className="text-xs text-fg2">None of the seven covers {c.name}.</p>}
      {said.length > SAY && (
        <Fold name="outlook" closed={`All ${said.length} of them`} open={`Show only the first ${SAY}`}>
          {() => <div className="mt-2 border-t border-line pt-3">{list(said.slice(SAY))}</div>}
        </Fold>
      )}
      {said.length > 0 && none.length > 0 && (
        <CardNote>
          Nothing on {c.name} from {none.length > 1 ? `${none.slice(0, -1).join(', ')} or ${none.at(-1)}` : none[0]}.
        </CardNote>
      )}
      <Missing sources={c.sources} keys={['views', 'conflictforecast', 'ucdp_candidate', 'acled', 'dtm']} />
    </Card>
  )
}

/* four governments, each with its step out of four on the US scale, its sentence, what it last changed, and the day */
export function AdviceCard({ c }: { c: CountryFile }) {
  const none = (['us', 'uk', 'ca', 'de'] as const).filter(g => !c.advice.some(a => a.gov === g))
  return (
    <Card id="advice" title="What governments tell their travellers">
      {c.advice.length > 0 ? (
        <ul>
          {c.advice.map(a => (
            <Voice
              key={a.gov}
              who={
                <span className="flex items-center justify-between gap-3">
                  <span className="text-xs font-medium text-fg">{GOV[a.gov]}</span>
                  <Squares
                    level={a.level}
                    label={
                      a.level ? `${GOV[a.gov]}: level ${a.level} of 4 on the US scale` : `${GOV[a.gov]}: no level given`
                    }
                  />
                </span>
              }
              note={
                a.parts.length > 0 &&
                a.parts.map((p, i) => (
                  <span key={i} className="block">
                    {p}
                  </span>
                ))
              }
              from={
                <>
                  {a.url ? <Source url={a.url}>{a.who}</Source> : a.who}
                  {a.date ? `, ${dayYear(a.date)}` : ''}
                </>
              }
            >
              {a.says.replace(/^Level \d: /, '')}
            </Voice>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-fg2">
          None of the four governments {NAME} reads publishes travel advice for {c.name}.
        </p>
      )}
      {c.advice.length > 0 && (
        <CardNote>
          The dots put each on the US scale of four, where four is “do not travel”.
          {none.length > 0 && ` No advice from ${none.map(g => GOV[g]).join(' or ')}.`}
        </CardNote>
      )}
      <Missing sources={c.sources} keys={['travel_us', 'travel_uk', 'travel_ca', 'travel_de']} />
    </Card>
  )
}

const ALERTS = 4
export function AlertsCard({ c }: { c: CountryFile }) {
  const n = c.alerts.length
  const list = (xs: OfficialAlert[]) => (
    <ul>
      {xs.map((a, i) => (
        <li
          key={i}
          className="grid grid-cols-[16px_minmax(0,1fr)] gap-x-3 border-t border-line py-2 first:border-0 first:pt-0"
        >
          <span className="grid h-5 place-items-center">
            <Glyph kind={a.kind} />
          </span>
          <span className="min-w-0">
            <a href={a.url} target="_blank" rel="noreferrer" className="lnk text-xs leading-snug text-fg">
              {a.title}
            </a>
            <span className="mt-0.5 block text-2xs leading-snug text-fg3">
              {[
                cap(a.kind),
                a.level ? `${a.source} ${a.level}` : a.source,
                a.date && `${dayYear(a.date)}${a.until && a.until !== a.date ? ` to ${dayYear(a.until)}` : ''}`,
              ]
                .filter(Boolean)
                .join(', ')}
            </span>
          </span>
        </li>
      ))}
    </ul>
  )
  return (
    <Card id="alerts" title="Official alerts" figure={n ? `${n} open` : undefined}>
      {n ? (
        <>
          {list(c.alerts.slice(0, ALERTS))}
          {n > ALERTS && (
            <Fold name="alerts" closed={`All ${n} alerts`} open={`Show only the first ${ALERTS}`}>
              {() => <div className="mt-2 border-t border-line pt-2">{list(c.alerts.slice(ALERTS))}</div>}
            </Fold>
          )}
        </>
      ) : (
        <p className="text-xs leading-snug text-fg2">
          None open. GDACS, WHO, IODA and USGS have nothing current for {c.name}.
        </p>
      )}
      <Missing sources={c.sources} keys={['gdacs', 'who_don', 'ioda', 'usgs']} />
    </Card>
  )
}

/* how well the app sees there: each kind of source, good, fair or poor, with what that rests on; and the ones that run late */
const GRADE: Record<Sight['grade'], [string, number]> = {
  good: ['good', 3],
  fair: ['fair', 2],
  poor: ['poor', 1],
  unknown: ['unknown', 0],
}
export const SightCard = ({ c }: { c: CountryFile }) => (
  <Card id="sight" title={`How well ${NAME} sees here`}>
    <SightRows sees={c.sees} health={c.health} signals={c.signals} />
  </Card>
)
function SightRows({ sees, health, signals = [] }: { sees: Sight[]; health?: PlaceHealth; signals?: CountrySignal[] }) {
  /* the name its signal has on this page; a source that gives no signal here has only its id */
  const nameOf = (id: string) => lowerFirst(signals.find(s => s.id === id)?.label ?? id.replace(/_/g, ' '))
  const late = (health?.families ?? []).filter(f => f.late)
  if (!sees.length) return <Absent why="not-watched" />
  return (
    <>
      <ul className="grid gap-3">
        {sees.map(s => (
          <li key={s.family}>
            <span className="flex items-center justify-between gap-3 text-xs leading-snug text-fg">
              {s.family}
              <span className="flex items-center gap-2 text-2xs text-fg3">
                {GRADE[s.grade][0]}
                <Squares level={GRADE[s.grade][1]} of={3} label={`${s.family}: ${GRADE[s.grade][0]}`} />
              </span>
            </span>
            <span className="block text-2xs leading-snug text-fg3">{s.says}</span>
          </li>
        ))}
      </ul>
      {late.length > 0 && (
        <CardNote>
          Running late:{' '}
          {late.map(f => `${nameOf(f.id)}, ${f.day ? `newest on ${shortDate(f.day)}` : 'never read'}`).join('; ')}.
        </CardNote>
      )}
    </>
  )
}
