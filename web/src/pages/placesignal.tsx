/* A place's signal (KESTREL_SPEC.md 8.7): /signal/<family>.<iso3>/ for a country's series, /signal/<family>.<lane>/ for a sea
   lane's. The head names the place first ("Iraq: fire detections"); the chart draws the series against the place's own usual
   with its SD bands (countryreading.base); a side note gives the join rule's result in words. The source and its link are as
   on a theatre signal. Everything comes from the place's own file, so the page needs nothing the place's page did not load. */
import { useMemo, type ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import {
  fmtZ,
  shortDate,
  useCountry,
  useLane,
  usePlaces,
  type CountryFile,
  type CountrySignal,
  type LaneFile,
  type LaneSignal,
  type PlaceHealth,
  type Route,
} from '../data/data'
import { Facts, Failed, Lnk, Shape, useWidth } from '../components/ui'
import { gapsIn, linePath } from '../components/line'
import { RoleTag, joinWords, sigNum } from '../place/parts'
import { Crumbs } from './views'

type Go = (r: Route, replace?: boolean) => void

/* "fires.irq" -> {family: 'fires', place: 'irq', kind: 'country'}; a place id of three letters is a country's code (section 4.3) */
export function placeSignalId(id: string) {
  const dot = id.indexOf('.')
  if (dot < 0) return null
  const family = id.slice(0, dot),
    place = id.slice(dot + 1)
  return { family, place, kind: place.length === 3 ? ('country' as const) : ('lane' as const) }
}
/* a label inside a sentence: "Fire detections" reads "fire detections"; "UKMTO incidents" keeps its capitals */
const lowerFirst = (s: string) => (/^[A-Z][a-z]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s)
const isLate = (health: PlaceHealth | undefined, family: string) => {
  const f = health?.families.find(x => x.id === family)
  return !!f && (f.late || !f.day)
}
const hostOf = (url: string) => {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
}

export function PlaceSignalView({ id, go }: { id: string; go: Go }) {
  /* a country or a lane by places.json's kind; the id's length (a country's code has three letters) only until it loads */
  const pq = usePlaces()
  const p0 = placeSignalId(id)!
  const k = pq.data?.places.find(r => r.id === p0.place && (r.k === 'c' || r.k === 'l'))?.k
  const p = k ? { ...p0, kind: k === 'c' ? ('country' as const) : ('lane' as const) } : p0
  const cq = useCountry(p.place, p.kind === 'country')
  const lq = useLane(p.place, p.kind === 'lane')
  const q = p.kind === 'country' ? cq : lq
  const name = q.data?.name
  const back: Route = p.kind === 'country' ? { v: 'country', id: p.place, tab: 'signals' } : { v: 'lane', id: p.place }
  const crumbs = (
    <Crumbs
      back={back}
      items={[['Signals', { v: 'signals' }], ...(name ? [[name, back] as [string, Route]] : []), ['Signal']]}
      go={go}
    />
  )
  const shell = (body: ReactNode) => (
    <>
      {crumbs}
      {body}
    </>
  )
  if (q.isPending) return shell(<Shape kind="rows" n={6} />)
  if (q.isError && !q.data)
    return shell(
      <>
        <h1 className="px-5 pt-2 text-lg font-semibold">Signal</h1>
        <Failed
          what={`the ${p.kind === 'country' ? 'country' : 'sea lane'}`}
          error={q.error}
          retry={() => q.refetch()}
        />
      </>,
    )
  if (p.kind === 'country') {
    const c = cq.data!
    const s = c.signals?.find(x => x.id === p.family)
    if (!s) return shell(<Missing id={id} name={c.name} />)
    return shell(<PlaceSignalDetail s={s} c={c} go={go} page />)
  }
  const l = lq.data!
  const s = l.signals.find(x => x.id === p.family)
  if (!s) return shell(<Missing id={id} name={l.name} />)
  return shell(<LaneSignalDetail s={s} l={l} go={go} />)
}

function Missing({ id, name }: { id: string; name: string }) {
  return (
    <>
      <h1 className="px-5 pt-2 text-lg font-semibold">Signal</h1>
      <p className="px-5 py-4 text-xs text-fg3">
        {name} has no signal called “{id}” in this run.
      </p>
    </>
  )
}

/* one country's series: on its own page, or in the Signals drawer when a place filter lists it */
export function PlaceSignalDetail({
  s,
  c,
  go,
  page,
  onClose,
}: {
  s: CountrySignal
  c: CountryFile
  go: Go
  page?: boolean
  onClose?: ReactNode
}) {
  const H = page ? 'h1' : 'h2'
  const late = isLate(c.health, s.id)
  const role = s.role ?? 'sight'
  const z = s.z ?? null
  const word =
    z == null
      ? role === 'sight'
        ? 'not scored: sight only'
        : 'not scored here'
      : Math.abs(z) >= 3
        ? 'strong'
        : Math.abs(z) >= 2
          ? 'unusual'
          : 'in its usual range'
  const host = hostOf(s.url)
  return (
    <div className={page ? 'pb-6' : 'pb-4'} data-place-signal={`${s.id}.${c.id}`}>
      <div className={`px-5 ${page ? 'pt-2' : 'pt-4'}`}>
        <div className="flex items-start justify-between gap-3">
          <p className="eyebrow pt-1">
            {s.group ?? 'Sight'} · {c.name}
          </p>
          {onClose}
        </div>
        <H className={`mt-1 font-semibold leading-tight tracking-tighter text-fg ${page ? 'text-lg' : 'text-md'}`}>
          {c.name}: {lowerFirst(s.label)}
        </H>
        {s.says && <p className="mt-2 font-serif text-md leading-normal text-fg [text-wrap:pretty]">{s.says}</p>}
        <Facts
          className="mt-3"
          items={[
            [z == null ? '–' : fmtZ(z), word],
            [
              late ? 'Late' : s.latest == null ? 'No data' : sigNum(s.unit, s.latest),
              late
                ? `its newest day is ${s.day ? shortDate(s.day) : 'unknown'}`
                : `latest${s.day ? `, ${shortDate(s.day)}` : ''}`,
            ],
            [s.usual == null ? '–' : sigNum(s.unit, s.usual), 'its usual here'],
          ]}
        />
      </div>
      <div className="px-5 pt-4">
        <PlaceChart s={s} place={c.name} />
      </div>
      <aside
        className="mx-5 mt-3 flex items-start justify-between gap-3 rounded-r2 border border-line bg-s2 px-3 py-2 text-xs text-fg2"
        data-join
      >
        <p className="min-w-0 [text-wrap:pretty]">{joinWords(c.name, role, s.test, s.live)}</p>
        <RoleTag role={role} test={s.test} live={s.live} />
      </aside>
      <Rows
        rows={[
          [
            'Where',
            <Lnk
              to={{ v: 'country', id: c.id }}
              go={go}
              className="lnk inline-flex min-h-6 min-w-6 items-center justify-end max-[899px]:min-h-11 max-[899px]:min-w-11"
            >
              {c.name}
            </Lnk>,
          ],
          ['Series id', <span className="font-mono text-2xs text-fg">{`${s.id}.${c.id}`}</span>],
          ['Source', <Source name={s.source} url={s.url} host={host} />],
        ]}
      />
      <div className="flex flex-wrap gap-2 px-5 pt-3">
        <Lnk
          to={{ v: 'country', id: c.id, tab: 'signals' }}
          go={go}
          className="inline-flex min-h-6 items-center rounded-r2 bg-sel px-3 py-1 text-xs font-medium text-selink max-[899px]:min-h-11"
        >
          Every signal in {c.name}
        </Lnk>
        {!page && (
          <Lnk
            to={{ v: 'signal', id: `${s.id}.${c.id}` }}
            go={go}
            className="inline-flex min-h-6 items-center rounded-r2 border border-line2 px-3 py-1 text-xs text-fg2 hover:text-fg max-[899px]:min-h-11"
          >
            Its own page
          </Lnk>
        )}
      </div>
    </div>
  )
}

/* a lane's signal: the lane file keeps only its newest value, so there is no chart yet; a late one says so (K5) */
function LaneSignalDetail({ s, l, go }: { s: LaneSignal; l: LaneFile; go: Go }) {
  const late = isLate(l.health, s.id)
  const value =
    late || s.latest == null
      ? late
        ? 'Late'
        : 'No data'
      : s.id === 'sea_incidents'
        ? String(s.latest)
        : Math.round(s.latest).toLocaleString('en-GB')
  return (
    <div className="pb-6" data-place-signal={`${s.id}.${l.id}`}>
      <div className="px-5 pt-2">
        <p className="eyebrow pt-1">Logistics · {l.name}</p>
        <h1 className="mt-1 text-lg font-semibold leading-tight tracking-tighter text-fg">
          {l.name}: {lowerFirst(s.label)}
        </h1>
        <Facts
          className="mt-3"
          items={[
            [
              value,
              late
                ? `its newest day is ${s.day ? shortDate(s.day) : 'unknown'}`
                : s.id === 'sea_incidents'
                  ? `in ${s.window ?? 30} days`
                  : `latest${s.day ? `, ${shortDate(s.day)}` : ''}`,
            ],
            [!late && s.usual_share != null ? `${Math.round(s.usual_share * 100)}%` : '–', 'of its usual'],
            [s.src || '–', 'source'],
          ]}
        />
        <p className="mt-3 text-2xs text-fg3">
          The lane&apos;s file keeps only the newest value of this signal, so it has no chart yet.
        </p>
      </div>
      <Rows
        rows={[
          [
            'Where',
            <Lnk
              to={{ v: 'lane', id: l.id }}
              go={go}
              className="lnk inline-flex min-h-6 min-w-6 items-center justify-end max-[899px]:min-h-11 max-[899px]:min-w-11"
            >
              {l.name}
            </Lnk>,
          ],
          ['Series id', <span className="font-mono text-2xs text-fg">{`${s.id}.${l.id}`}</span>],
          ['Source', <span className="text-fg">{s.src}</span>],
        ]}
      />
    </div>
  )
}

function Rows({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="mx-5 mt-3 border-t border-line text-xs">
      {rows.map(([k, v]) => (
        <div key={k} className="flex items-baseline justify-between gap-4 border-b border-line py-2">
          <dt className="text-fg3">{k}</dt>
          <dd className="min-w-0 text-right text-fg">{v}</dd>
        </div>
      ))}
    </dl>
  )
}

function Source({ name, url, host }: { name: string; url: string; host: string }) {
  if (!url) return <span>{name}</span>
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className="tap inline-flex items-center gap-1 text-fg hover:underline hover:decoration-line2 hover:underline-offset-[3px]"
    >
      <span className="max-w-[220px] truncate">{name || host}</span>
      <ExternalLink size={11} aria-hidden />
      <span className="sr-only"> (opens the source)</span>
    </a>
  )
}

/* the daily values faint, their 7-day mean in ink (the scale z is read on), and the place's own usual as a median line with bands
   1 and 2 SD either side (countryreading.base). With no base the series is drawn against its plain usual, and the note says why
   there is no band. */
const tms = (d: string) => Date.parse(d.slice(0, 10) + 'T00:00Z')
function mean7(pts: [string, number][]): [string, number][] {
  const out: [string, number][] = []
  for (let i = 0; i < pts.length; i++) {
    const t = tms(pts[i][0])
    const w = pts.slice(Math.max(0, i - 6), i + 1).filter(p => t - tms(p[0]) < 7 * 864e5)
    if (w.length >= 4) out.push([pts[i][0], w.reduce((a, p) => a + p[1], 0) / w.length])
  }
  return out
}
export function PlaceChart({ s, place }: { s: CountrySignal; place: string }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const pts = useMemo(
    () => s.points.filter(p => p[1] != null && Number.isFinite(tms(p[0]))).sort((a, b) => tms(a[0]) - tms(b[0])),
    [s.points],
  )
  const m7 = useMemo(() => mean7(pts), [pts])
  if (pts.length < 2) return <p className="text-xs text-fg3">Not enough history to draw yet.</p>
  const H = 132,
    B = 22
  const b = s.base ?? null
  const vals = pts.map(p => p[1])
  const lo0 = Math.min(...vals, ...(b ? [b.median - 2 * b.sd] : s.usual != null ? [s.usual] : [])),
    hi0 = Math.max(...vals, ...(b ? [b.median + 2 * b.sd] : s.usual != null ? [s.usual] : []))
  const lo = s.unit === 'percent' || lo0 >= 0 ? Math.max(0, lo0) : lo0,
    hi = hi0,
    r = hi - lo || 1
  const t0 = tms(pts[0][0]),
    t1 = tms(pts[pts.length - 1][0])
  const X = (d: string) => 2 + ((tms(d) - t0) / (t1 - t0 || 1)) * (w - 4),
    Y = (y: number) => 6 + (1 - (Math.min(hi, Math.max(lo, y)) - lo) / r) * (H - B - 12)
  const path = (xs: [string, number][]) =>
    linePath(
      xs.map(x => [X(x[0]), Y(x[1])]),
      gapsIn(xs.map(x => tms(x[0]))),
    ).d
  const fmt = (n: number) => sigNum(s.unit, n)
  const last = pts[pts.length - 1],
    lastM = m7[m7.length - 1]
  const band = (k: number) =>
    b && (
      <rect
        x={0}
        width={w}
        y={Y(b.median + k * b.sd)}
        height={Math.max(0, Y(b.median - k * b.sd) - Y(b.median + k * b.sd))}
      />
    )
  const why =
    s.role === 'sight' || !s.role
      ? 'a sight-only series is never scored'
      : s.live === false
        ? `it is not live in ${place}, so it has no score today`
        : 'it has no baseline here yet'
  return (
    <div ref={ref}>
      {w > 0 && (
        <svg
          width={w}
          height={H}
          className="block"
          role="img"
          aria-label={`${place}: ${s.label}, ${shortDate(pts[0][0])} to ${shortDate(last[0])}, between ${fmt(Math.min(...vals))} and ${fmt(Math.max(...vals))}; latest ${fmt(last[1])}.${b ? ` Its usual is ${fmt(b.median)}, with 1 SD of ${fmt(b.sd)}.` : ''}`}
        >
          {b && (
            <g data-bands>
              <g fill="var(--fg2)" opacity={0.07}>
                {band(2)}
              </g>
              <g fill="var(--fg2)" opacity={0.1}>
                {band(1)}
              </g>
              <line x1={0} x2={w} y1={Y(b.median)} y2={Y(b.median)} stroke="var(--line2)" strokeDasharray="3 3" />
            </g>
          )}
          {!b && s.usual != null && (
            <line x1={0} x2={w} y1={Y(s.usual)} y2={Y(s.usual)} stroke="var(--line2)" strokeDasharray="3 3" />
          )}
          <path d={path(pts)} fill="none" stroke="var(--fg3)" strokeWidth={1} strokeLinejoin="round" />
          {m7.length > 1 && (
            <path d={path(m7)} fill="none" stroke="var(--fg)" strokeWidth={1.4} strokeLinejoin="round" />
          )}
          <circle cx={X((lastM ?? last)[0])} cy={Y((lastM ?? last)[1])} r={3} fill="var(--fg)" />
          {[
            [hi, 11],
            [lo, H - B - 3],
          ].map(([v, y]) => (
            <text
              key={y}
              x={2}
              y={y}
              style={{ fontSize: 'var(--text-2xs)' }}
              fill="var(--fg3)"
              fontFamily="var(--font-mono)"
              stroke="var(--s1)"
              strokeWidth={3}
              paintOrder="stroke"
            >
              {fmt(v)}
            </text>
          ))}
          <text x={2} y={H - 3} style={{ fontSize: 'var(--text-2xs)' }} fill="var(--fg3)" fontFamily="var(--font-mono)">
            {shortDate(pts[0][0])}
          </text>
          <text
            x={w - 2}
            y={H - 3}
            style={{ fontSize: 'var(--text-2xs)' }}
            fill="var(--fg3)"
            fontFamily="var(--font-mono)"
            textAnchor="end"
          >
            {shortDate(last[0])}
          </text>
        </svg>
      )}
      <p className="mt-1 text-2xs leading-normal text-fg3">
        {m7.length > 1 ? 'Dark line: the 7-day mean; light line: each day. ' : 'Each day. '}
        {b
          ? `Dashed: its usual in ${place}, the median of ${b.n} past 7-day means; the bands run 1 and 2 SD either side (${b.how}).`
          : `${s.usual != null ? `Dashed: its usual in ${place}. ` : ''}No SD band: ${why}.`}
      </p>
    </div>
  )
}
