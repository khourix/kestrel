/* One signal of a theatre or of the world: its page in the drawer over the Signals page (signaldrawer.tsx), and its line over time, which its
   page in World's panel (place/signal.tsx) draws too. */
import { useMemo, type ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import { fmtZ, short, useSeries, type Brief, type Route, type SeriesFile, type Signal } from '../data/data'
import { STATUS, basisWords, longDate, plural, scoring, where } from '../data/signalwords'
import { AmberKey, Facts, Lnk, Skeleton, Spark, useWidth } from '../components/ui'
import { gapsIn, linePath, type Gap } from '../components/line'
import { zMark, zWord } from './views'

type Go = (r: Route, replace?: boolean) => void

export function SignalDetail({ s, brief, go, close }: { s: Signal; brief: Brief; go: Go; close: ReactNode }) {
  const hq = useSeries(s.id)
  const theatre = brief.theatres.find(t => t.id === s.theatre)
  const z = s.z
  const word = !scoring(s) ? STATUS[s.status] || s.status : zWord(z!)
  const host = (() => {
    try {
      return new URL(s.url).hostname.replace(/^www\./, '')
    } catch {
      return ''
    }
  })()
  return (
    <div className="pb-4">
      <div className="px-5 pt-4">
        <div className="flex items-start justify-between gap-3">
          <p className="eyebrow pt-1">
            {s.group}
            {s.sub ? ` · ${s.sub}` : ''}
          </p>
          {close}
        </div>
        <h2 className="mt-1 text-md font-semibold leading-tight tracking-tighter text-fg">{s.label}</h2>
        {s.why && <p className="mt-2 font-serif text-md leading-normal text-fg [text-wrap:pretty]">{s.why}</p>}
        {s.untested && (
          <p className="mt-2 text-2xs text-fg3">New, not yet tested on past events, so it is kept out of the score.</p>
        )}
        {s.basis && (
          <p className="mt-2 text-2xs text-fg3" data-basis={s.basis}>
            {basisWords(s)}
          </p>
        )}
        <Facts
          className="mt-3"
          items={[
            [fmtZ(z), word],
            [
              s.last ? longDate(s.last, s.kind === 'monthly') : '–',
              `latest reading, ${s.kind === 'monthly' ? 'monthly' : 'daily'}${s.stale ? `; a copy kept from ${longDate(s.stale)}` : ''}`,
            ],
            [
              s.lagging ? 'Confirms' : 'Leads',
              s.lagging ? 'published late, so it confirms' : 'published in time to warn',
            ],
          ]}
        />
      </div>
      <div className="px-5 pt-4">
        {hq.isPending ? (
          <Skeleton lines={3} />
        ) : hq.data && hq.data.points.length > 1 ? (
          <SeriesChart s={s} f={hq.data} />
        ) : s.spark.filter(x => x != null).length > 1 ? (
          <RecentOnly s={s} />
        ) : (
          <p className="text-xs text-fg3">No stored history for this signal yet.</p>
        )}
      </div>
      <dl className="mx-5 mt-3 border-t border-line text-xs">
        {(
          [
            [
              'Where',
              theatre ? (
                <Lnk to={{ v: 'theatre', id: s.theatre }} go={go} className="lnk tap inline-flex items-center">
                  {theatre.name}
                </Lnk>
              ) : (
                where(brief, s.theatre)
              ),
            ],
            ['Series id', <code className="font-mono text-2xs text-fg">{s.id}</code>],
            ...(s.url
              ? [
                  [
                    'Source',
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noreferrer"
                      className="tap inline-flex items-center gap-1 text-fg hover:underline hover:decoration-line2 hover:underline-offset-[3px]"
                    >
                      <span className="max-w-[220px] truncate font-mono text-2xs">{host || s.url}</span>
                      <ExternalLink size={11} aria-hidden />
                      <span className="sr-only"> (opens the source)</span>
                    </a>,
                  ],
                ]
              : []),
          ] as [string, ReactNode][]
        ).map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between gap-4 border-b border-line py-2">
            <dt className="text-fg3">{k}</dt>
            <dd className="min-w-0 text-right text-fg">{v}</dd>
          </div>
        ))}
      </dl>
      <div className="flex flex-wrap gap-2 px-5 pt-3">
        {theatre && (
          <Lnk
            to={{ v: 'theatre', id: s.theatre }}
            go={go}
            className="inline-flex min-h-6 items-center rounded-r2 bg-sel px-3 py-1 text-xs font-medium text-selink max-[899px]:min-h-11"
          >
            Open {short(theatre.name)}
          </Lnk>
        )}
      </div>
    </div>
  )
}

/* Past events a series carries in its own points: an action series ("step", travel-advisory level sums) changes on the day of each
   step; a rating series ("event", CrisisWatch) reads above zero in each month it rated (dashboard.CW_WORDS) */
const CW = ['no alert', 'deteriorated', 'conflict-risk alert', 'conflict-risk alert, deteriorated']
const num = (n: number) => String(Math.round(n * 100) / 100)
function pastEvents(s: Signal, pts: [string, number | null][]): { date: string; text: string }[] {
  if (s.event !== 'step' && s.event !== 'event') return []
  const out: { date: string; text: string }[] = []
  let prev: number | null = null
  for (const [d, v] of pts) {
    if (v == null) continue
    if (s.event === 'step' ? prev != null && v !== prev : v > 0)
      out.push({
        date: d,
        text:
          s.event === 'step'
            ? `${num(prev!)} to ${num(v)}`
            : s.id.startsWith('crisiswatch_')
              ? CW[Math.max(0, Math.min(3, Math.round(v)))]
              : `reads ${num(v)}`,
      })
    prev = v
  }
  return out
}
/* what the ticks are, in the series' own terms: steps of an action series, or the months (days) a rating series read above zero */
const evWords = (s: Signal, n: number) =>
  s.event === 'step'
    ? plural(n, 'step', 'steps')
    : `${plural(n, s.kind === 'monthly' ? 'month' : 'day', s.kind === 'monthly' ? 'months' : 'days')} ${s.id.startsWith('crisiswatch') ? 'rated' : 'reading'} above zero`
const tms = (d: string) => Date.parse((d.length === 7 ? d + '-01' : d.slice(0, 10)) + 'T00:00Z')

/* "from 1 to 30 September 2026", for each stretch without readings; past two, how many there are */
const gapWords = (gaps: Gap[], p: [string, number][], ld: (d: string) => string) =>
  gaps.length > 2
    ? `in ${gaps.length} stretches`
    : gaps.map(g => `between ${ld(p[g.from][0])} and ${ld(p[g.to][0])}`).join(', and ')

/* the series' values on a time axis (at most 500 points drawn), past events as quiet ivory ticks, and under it the distance from
   usual over time as a strip of the same width */
export function SeriesChart({ s, f, on = 'var(--s1)' }: { s: Signal; f: SeriesFile; on?: string }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  /* B: the date labels' band under the plot, deep enough that the lowest value's label at the plot's foot never meets
     them (audit G: "425.4k" sat on "Sep 2021") */
  const H = 116,
    B = 22
  const all = f.points.filter((p): p is [string, number] => p[1] != null && Number.isFinite(tms(p[0])))
  const ev = useMemo(() => pastEvents(s, f.points), [s, f])
  if (all.length < 2) return <p className="text-xs text-fg3">Not enough history to draw yet.</p>
  const step = Math.max(1, Math.ceil(all.length / 500))
  const p = all.filter((_, i) => i % step === 0 || i === all.length - 1)
  const t0 = tms(p[0][0]),
    t1 = tms(p[p.length - 1][0]),
    lo = Math.min(...p.map(x => x[1])),
    hi = Math.max(...p.map(x => x[1])),
    r = hi - lo || 1
  const X = (d: string) => 2 + ((tms(d) - t0) / (t1 - t0 || 1)) * (w - 4),
    Y = (y: number) => 6 + (1 - (y - lo) / r) * (H - B - 12)
  const gaps = gapsIn(p.map(x => tms(x[0])))
  const { d, area } = linePath(
    p.map(x => [X(x[0]), Y(x[1])]),
    gaps,
    H - B,
  )
  const fmt = (n: number) =>
    Math.abs(n) >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : Math.abs(n) >= 1e3 ? `${(n / 1e3).toFixed(1)}k` : num(n)
  const last = p[p.length - 1]
  const zz = f.zHistory.filter((x): x is [string, number] => x[1] != null)
  const shownEv = ev.filter(e => tms(e.date) >= t0),
    m = s.kind === 'monthly',
    ld = (d: string) => longDate(d, m)
  return (
    <div ref={ref}>
      {w > 0 && (
        <svg
          width={w}
          height={H}
          className="block"
          role="img"
          aria-label={`${s.label}: values from ${ld(p[0][0])} to ${ld(last[0])}, between ${fmt(lo)} and ${fmt(hi)}; latest ${fmt(last[1])}.${gaps.length ? ` No readings ${gapWords(gaps, p, ld)}.` : ''}${shownEv.length ? ` ${evWords(s, shownEv.length)} marked.` : ''}`}
        >
          {shownEv.map((e, i) => (
            <line
              key={i}
              x1={X(e.date)}
              x2={X(e.date)}
              y1={2}
              y2={H - B}
              stroke="var(--happened)"
              strokeOpacity={0.5}
              strokeWidth={1}
            />
          ))}
          <path d={area} fill="var(--fg2)" opacity={0.07} />
          <path d={d} fill="none" stroke="var(--fg)" strokeWidth={1.3} strokeLinejoin="round" />
          <circle cx={X(last[0])} cy={Y(last[1])} r={3} fill={zMark(s.z) === 'var(--fg2)' ? 'var(--fg)' : zMark(s.z)} />
          {/* the value labels sit on the plot with a halo of the surface under it, so the line never runs through them */}
          <text
            x={2}
            y={11}
            style={{ fontSize: 'var(--text-2xs)' }}
            fill="var(--fg3)"
            fontFamily="var(--font-mono)"
            stroke={on}
            strokeWidth={3}
            paintOrder="stroke"
          >
            {fmt(hi)}
          </text>
          <text
            x={2}
            y={H - B - 3}
            style={{ fontSize: 'var(--text-2xs)' }}
            fill="var(--fg3)"
            fontFamily="var(--font-mono)"
            stroke={on}
            strokeWidth={3}
            paintOrder="stroke"
          >
            {fmt(lo)}
          </text>
          <text x={2} y={H - 3} style={{ fontSize: 'var(--text-2xs)' }} fill="var(--fg3)" fontFamily="var(--font-mono)">
            {ld(p[0][0])}
          </text>
          <text
            x={w - 2}
            y={H - 3}
            style={{ fontSize: 'var(--text-2xs)' }}
            fill="var(--fg3)"
            fontFamily="var(--font-mono)"
            textAnchor="end"
          >
            {ld(last[0])}
          </text>
        </svg>
      )}
      {gaps.length > 0 && (
        <p className="mt-1 text-2xs leading-normal text-fg3">
          The line stops where there are no readings: {gapWords(gaps, p, ld)}.
        </p>
      )}
      {shownEv.length > 0 && (
        <p className="mt-1 text-2xs leading-normal text-fg3">
          <span className="mr-1 inline-block h-2.5 w-px translate-y-[1px] bg-happened opacity-70" aria-hidden />
          {s.event === 'step' ? 'Steps' : 'Ratings above zero'}:{' '}
          {shownEv
            .slice(-6)
            .reverse()
            .map(e => `${ld(e.date)}, ${e.text}`)
            .join('; ')}
          {shownEv.length > 6 ? `; and ${shownEv.length - 6} earlier` : ''}.
        </p>
      )}
      {zz.length > 1 && (
        <>
          <div
            className="mt-2 grid h-2.5 gap-px"
            style={{ gridTemplateColumns: `repeat(${zz.length}, minmax(0,1fr))` }}
            role="img"
            aria-label={`Distance from its own usual, ${ld(zz[0][0])} to ${ld(zz[zz.length - 1][0])}: highest ${fmtZ(Math.max(...zz.map(x => x[1])))}, lowest ${fmtZ(Math.min(...zz.map(x => x[1])))}`}
          >
            {zz.map(([dt, v], i) => (
              <i
                key={i}
                title={`${ld(dt)}: ${fmtZ(v)} SD`}
                className="rounded-r1"
                style={{
                  background:
                    v <= -2
                      ? 'color-mix(in oklab, var(--fg3) 55%, transparent)'
                      : v >= 3
                        ? 'var(--z3)'
                        : v >= 2
                          ? 'var(--z2)'
                          : v >= 1
                            ? 'var(--z1)'
                            : 'var(--z0)',
                }}
              />
            ))}
          </div>
          <div className="mt-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-2xs text-fg3">
            <span>
              Distance from its own usual, {ld(zz[0][0])} to {ld(zz[zz.length - 1][0])}
            </span>
            <AmberKey brief />
          </div>
        </>
      )}
    </div>
  )
}

/* when the series file is missing: the recent readings the list carries */
export function RecentOnly({ s }: { s: Signal }) {
  const k = s.spark.length
  return (
    <div>
      <Spark
        v={s.spark}
        w="fill"
        h={60}
        stroke="var(--fg)"
        dot={zMark(s.z) === 'var(--fg2)' ? 'var(--fg)' : zMark(s.z)}
        variant="line"
        label={`The last ${k} readings of ${s.label}`}
      />
      <p className="mt-1 text-2xs text-fg3">The last {k} readings. The full history is not in this data run.</p>
    </div>
  )
}
