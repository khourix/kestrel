/* A theatre's signals (docs/DESIGN.md, "The right panel"): the five groups over the last 60 days, the six signals furthest from their own
   usual, and behind buttons all of them and how they add up to one number. On a page shared with its country the country's own signals,
   read inside its borders, are a second card. A newer theatre has none of its own and is read through its countries. */
import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { ChevronRight } from 'lucide-react'
import {
  countWord,
  fmtChange,
  fmtZ,
  groupTone,
  GROUPS,
  parseGen,
  short,
  shortDate,
  stepFixed,
  useCountryFiles,
  useSeries,
  useSignals,
  type Brief,
  type CountryFile,
  type Group,
  type GroupDetail,
  type Route,
  type Signal,
  type Theatre,
} from '../data/data'
import { NAME } from '../data/brand'
import { useReplay } from '../app/replay'
import { useSetWalk } from '../app/walk'
import { AmberKey, Explain, Failed, Lnk, Shape, Spark } from '../components/ui'
import { ChartTable } from '../components/charttable'
import { kindOf, zMark, zWord } from '../pages/views'
import { GroupChips, ReadingBar, SignalRow } from './parts'
import { Card, CardNote, Fold, useNear } from './page'

type Go = (r: Route, replace?: boolean) => void
/* Does the 30-day model set this theatre's level? Only when it is active and gives this theatre a chance: a sub-theatre the
   model has not passed for (model.py, "held") keeps its signal-pressure level and carries no chance. */
export const modelOn = (b: Brief, t: Theatre) => b.model.active && t.chance?.p != null
export const held = (b: Brief, t: Theatre) => b.model.active && t.chance?.p == null
const CountrySignals = lazy(() => import('./country').then(m => ({ default: m.CountrySignals })))
const far = (z?: number | null) => (z == null ? -1 : Math.abs(z))
const HOLD = <Shape kind="rows" n={6} />

export function SignalCards({
  t,
  c,
  core,
  own,
  brief,
  phone,
  go,
}: {
  t: Theatre
  /* the country it shares its page with */
  c?: CountryFile
  core: string[]
  /* opened for the country's own signals */
  own: boolean
  brief: Brief
  phone: boolean
  go: Go
}) {
  if (t.newer) return <Through ids={core} open={own} go={go} />
  return (
    <>
      <OwnSignals t={t} brief={brief} phone={phone} go={go} />
      {!!c?.signals?.length && <Alone c={c} open={own} go={go} />}
    </>
  )
}

/* ---------------------------------------------------------------- the theatre's own */
type Top = GroupDetail['top'][number]
function OwnSignals({ t, brief, phone, go }: { t: Theatre; brief: Brief; phone: boolean; go: Go }) {
  const live = !!useReplay()
  /* the six furthest: each group's file keeps its own six, so the six of the whole are always among them */
  const six = useMemo(
    () =>
      GROUPS.flatMap(g => (t.groups[g]?.top ?? []).map(s => ({ ...s, group: g })))
        .sort((a, b) => far(b.z) - far(a.z))
        .slice(0, 6),
    [t],
  )
  /* ↑ and ↓ on a signal step through the list it was opened from */
  const [list, setList] = useState<string[] | null>(null)
  useSetWalk(useMemo(() => list ?? six.map(s => s.id), [list, six]))
  return (
    <Card
      id="signals"
      title="Signals"
      figure={`${t.signals.scored} read, ${t.signals.strong} strong${live ? ', today' : ''}`}
    >
      <Strips t={t} brief={brief} phone={phone} />
      {six.length > 0 && (
        <>
          <h3 className="mb-1 mt-4 text-2xs leading-tight text-fg3">
            Furthest from usual, in <Explain k="sd">SD</Explain>
          </h3>
          <ul>
            {six.map(s => (
              <li key={s.id} className="border-t border-line first:border-0">
                <FarRow s={s} go={go} />
              </li>
            ))}
          </ul>
        </>
      )}
      <Fold name="signals" closed={`All ${t.signals.total} signals`} open="Show only the six furthest">
        {() => <AllSignals t={t} onList={setList} go={go} />}
      </Fold>
      <Fold name="adds-up" closed="How the signals add up" open="Hide how the signals add up">
        {() => <AddsUp t={t} brief={brief} />}
      </Fold>
    </Card>
  )
}

/* each group as 60 cells, a day to a cell, in the app's one order of groups; the numbers are in the table */
function Strips({ t, brief, phone }: { t: Theatre; brief: Brief; phone: boolean }) {
  const days = (g: Group) => (t.groups[g]?.history ?? []).slice(-60)
  const n = Math.max(0, ...GROUPS.map(g => days(g).length))
  if (!n) return null
  const end = parseGen(brief.generated).getTime(),
    dayAt = (i: number) => shortDate(new Date(end - (n - 1 - i) * 864e5).toISOString().slice(0, 10))
  const cols = 'grid grid-cols-[64px_minmax(0,1fr)_28px] items-center gap-x-3'
  return (
    <div data-strips>
      <ul className="grid gap-2">
        {GROUPS.map(g => {
          const h = days(g),
            z = t.groups[g]?.z
          return (
            <li key={g} className={`${cols} text-2xs leading-none`}>
              <span className="text-fg2">{g}</span>
              <span
                aria-hidden
                className="grid h-3 gap-px"
                style={{ gridTemplateColumns: `repeat(${n}, minmax(0,1fr))` }}
              >
                {Array.from({ length: n }, (_, i) => {
                  const v = h[i - (n - h.length)]
                  return (
                    <i
                      key={i}
                      title={v == null ? undefined : `${dayAt(i)}: ${stepFixed(v)} SD`}
                      className="rounded-r1"
                      style={{ background: groupTone(v) }}
                    />
                  )
                })}
              </span>
              <span className="num text-right text-fg">
                {z == null ? '–' : stepFixed(z)}
                <span className="sr-only">{z == null ? ' no data today' : ' SD from usual today'}</span>
              </span>
            </li>
          )
        })}
      </ul>
      <div className={`${cols} mt-2 text-2xs text-fg3`}>
        <span />
        <span className="flex justify-between font-mono" aria-hidden>
          <span>{dayAt(0)}</span>
          <span>{dayAt(n - 1)}</span>
        </span>
        <span />
      </div>
      <div className="mt-2 flex items-center justify-between gap-3">
        <AmberKey brief />
        <ChartTable
          label={`${short(t.name)}, each group's distance from usual, last ${n} days`}
          head={['Day', ...GROUPS]}
          rows={Array.from({ length: n }, (_, k) => {
            const i = n - 1 - k
            return [
              dayAt(i),
              ...GROUPS.map(g => {
                const h = days(g),
                  z = h[i - (n - h.length)]
                return z == null ? '–' : stepFixed(z)
              }),
            ]
          })}
          note="In SD from each group's usual level; – no data that day."
          phone={phone}
          width={440}
          flat
        />
      </div>
    </div>
  )
}

/* one of the six: its name without the place, which the page has said, and its line over the last half year, asked for once it is near */
function FarRow({ s, go }: { s: Top & { group: Group }; go: Go }) {
  const [ref, near] = useNear<HTMLSpanElement>()
  const line = useSeries(s.id, near).data?.points.slice(-180)
  const calm = s.z < 0
  return (
    <Lnk
      to={{ v: 'signal', id: s.id }}
      go={go}
      className="group -mx-2 grid min-h-11 grid-cols-[minmax(0,1fr)_84px_36px] items-center gap-3 rounded-r2 px-2 py-2 transition-colors duration-hover hover:bg-s3"
    >
      <span className="min-w-0">
        <span className="block text-xs leading-snug text-fg [text-wrap:pretty]">{s.short ?? s.label}</span>
        <span className="block text-2xs leading-snug text-fg3">
          {s.sub ?? s.group}
          {calm && ', on the calm side'}
        </span>
      </span>
      <span ref={ref} className="block h-7">
        {line && <Spark v={line.map(p => p[1])} w={84} h={28} variant="line" stroke="var(--fg3)" dot={zMark(s.z)} />}
      </span>
      <span className="num text-right text-xs text-fg" title={zWord(s.z)}>
        {fmtZ(s.z)}
      </span>
    </Lnk>
  )
}

/* every signal the theatre has, the furthest first, a kind at a time where one is picked */
function AllSignals({ t, onList, go }: { t: Theatre; onList: (ids: string[] | null) => void; go: Go }) {
  const q = useSignals()
  const [g, setG] = useState<Group | 'all'>('all')
  const all = useMemo(() => (q.data?.signals ?? []).filter(s => s.theatre === t.id), [q.data, t.id])
  const shown = useMemo(
    () => all.filter(s => g === 'all' || s.group === g).sort((a, b) => far(b.z) - far(a.z)),
    [all, g],
  )
  useEffect(() => {
    onList(shown.map(s => s.id))
    return () => onList(null)
  }, [shown])
  if (q.isPending) return HOLD
  if (!q.data) return <Failed what="the signals" error={q.error} retry={() => q.refetch()} className="my-3" />
  return (
    <div className="mt-3 border-t border-line pt-3">
      <GroupChips
        groups={[
          ['all', 'All', all.length] as const,
          ...GROUPS.map(k => [k, k, all.filter(s => s.group === k).length] as const),
        ]}
        value={g}
        onPick={setG}
      />
      <ul className="mt-2">
        {shown.map(s => (
          <li key={s.id} className="border-t border-line first:border-0">
            <SmallRow s={s} go={go} />
          </li>
        ))}
      </ul>
      <Lnk
        to={{ v: 'signals', th: t.id }}
        go={go}
        className="tap mt-2 inline-flex min-h-6 items-center gap-1 text-xs text-fg2 hover:text-fg pointer-coarse:min-h-11"
      >
        <span className="underline decoration-line2 underline-offset-4">Open them on the Signals page</span>
        <ChevronRight size={14} aria-hidden />
      </Lnk>
    </div>
  )
}
const SmallRow = ({ s, go }: { s: Signal; go: Go }) => (
  <Lnk
    to={{ v: 'signal', id: s.id }}
    go={go}
    className="-mx-2 grid min-h-10 grid-cols-[minmax(0,1fr)_64px_36px] items-center gap-3 rounded-r2 px-2 py-1 transition-colors duration-hover hover:bg-s3 pointer-coarse:min-h-11"
  >
    <span className="min-w-0">
      <span className="block text-xs leading-snug text-fg [overflow-wrap:anywhere]">{s.short ?? s.label}</span>
      <span className="block text-2xs leading-snug text-fg3">
        {kindOf(s).replace(' · ', ', ')}
        {s.lagging ? ', confirms' : ''}
        {s.stale ? ', last good copy' : ''}
      </span>
    </span>
    <Spark v={s.spark} w={64} h={20} stroke="var(--fg3)" dot={zMark(s.z)} variant="line" />
    <span className="num text-right text-xs text-fg">{fmtZ(s.z)}</span>
  </Lnk>
)

/* the one number the signals add up to, what it is not, and how much of it each group makes */
function AddsUp({ t, brief }: { t: Theatre; brief: Brief }) {
  const tr = (t.trend ?? []).map(x => x[1]),
    last = tr[tr.length - 1],
    before = tr.length >= 8 ? tr[tr.length - 8] : null,
    week = last != null && before != null ? last - before : null
  const shares = GROUPS.map(g => [g, t.shares?.[g] ?? 0] as const)
  return (
    <div data-adds-up className="mt-3 border-t border-line pt-3">
      <p className="mb-2 text-2xs text-fg3">
        <Explain k="unusual">Today's signals together</Explain>, 0 to 100, and the last 30 days
      </p>
      <ReadingBar score={t.score} lines={t.levelFrom ? null : (t.lines ?? null)} trend={tr} label={t.name} />
      <p className="mt-2 text-xs leading-snug text-fg2">
        {t.score != null &&
          `${t.score >= 90 ? 'Very unusual' : t.score >= 50 ? 'Unusual' : 'Near usual'} for these signals${week == null ? '' : `, ${fmtChange(week)} over 7 days`}, with ${(t.confidence || 'no').toLowerCase()} confidence. `}
        {notAChance(t, brief)}
      </p>
      {shares.some(x => x[1] > 0) && (
        <>
          <p className="mb-1 mt-3 text-2xs text-fg3">
            How much of it each <Explain k="group">group</Explain> makes
          </p>
          <ul className="grid gap-1">
            {shares.map(([g, p]) => (
              <li key={g} className="grid grid-cols-[64px_minmax(0,1fr)_32px] items-center gap-3 text-2xs">
                <span className="text-fg2">{g}</span>
                <span aria-hidden className="h-1 overflow-hidden rounded-full bg-z0">
                  <i className="block h-full rounded-full bg-fg3" style={{ width: `${p}%` }} />
                </span>
                <span className="num text-right text-fg">{Math.round(p)}%</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
/* what the number is not, and where the level comes from instead */
const notAChance = (t: Theatre, brief: Brief): string =>
  t.levelFrom === 'warning'
    ? "This says how unusual today's signals are, not a chance of war. The early warning comes from betting markets and the count of attacks."
    : t.levelFrom === 'chance'
      ? `This is not the level: that is ${t.name}'s chance of a serious escalation within 30 days, most of it from recent fighting.`
      : t.levelFrom === 'members'
        ? 'This is not a chance of war. Each of its countries has a level of its own.'
        : modelOn(brief, t)
          ? 'This is not a chance of war. The level comes from the 30-day model, which has passed its checks.'
          : held(brief, t)
            ? 'This sets the level and is not a chance of war: the 30-day model has not passed its checks for this theatre.'
            : 'This sets the level and is not a chance of war. The 30-day chance model runs in shadow, under History.'

/* ---------------------------------------------------------------- a country's */
/* a country's number and its signals furthest from their own usual */
function Furthest({ c, show = 3, go }: { c: CountryFile; show?: number; go: Go }) {
  const top = useMemo(
    () =>
      (c.signals ?? [])
        .filter(s => s.z != null)
        .sort((a, b) => far(b.z) - far(a.z))
        .slice(0, show),
    [c, show],
  )
  useSetWalk(useMemo(() => top.map(s => `${s.id}.${c.id}`), [top, c.id]))
  return (
    <>
      <div className="mb-1 text-2xs text-fg3">All of them together, 0 to 100, over 30 days</div>
      <ReadingBar
        score={c.reading?.shown ? c.reading.score : null}
        lines={null}
        trend={c.reading?.trend.map(p => p[1])}
        label={c.name}
      />
      {top.length > 0 && (
        <ul className="mt-2">
          {top.map(s => (
            <SignalRow
              key={s.id}
              s={s}
              span="days"
              place={c.name}
              to={{ v: 'signal', id: `${s.id}.${c.id}` }}
              go={go}
            />
          ))}
        </ul>
      )}
    </>
  )
}
/* the signals of the country alone, on the page it shares with its theatre */
function Alone({ c, open, go }: { c: CountryFile; open: boolean; go: Go }) {
  return (
    <Card id="alone" title={`${c.name} alone`} figure={`${c.signals!.length} read`}>
      <CardNote className="mb-3">
        Read inside its borders. The signals above are read over the whole theatre: its waters, bases and neighbours
        too.
      </CardNote>
      <Furthest c={c} go={go} />
      <Fold
        name="alone"
        start={open}
        closed={`All ${c.signals!.length} signals of ${c.name} alone`}
        open="Hide the signals"
      >
        {() => <Whole c={c} go={go} />}
      </Fold>
    </Card>
  )
}
const Whole = ({ c, go }: { c: CountryFile; go: Go }) => (
  <div className="mt-3 grid grid-cols-[minmax(0,1fr)] gap-3">
    <Suspense fallback={HOLD}>
      <CountrySignals c={c} folded go={go} />
    </Suspense>
  </div>
)
/* a newer theatre: each of its core countries, with its number and its three signals furthest from usual */
function Through({ ids, open, go }: { ids: string[]; open: boolean; go: Go }) {
  const files = useCountryFiles(ids)
  return (
    <Card
      id="signals"
      title="Signals"
      figure={ids.length > 1 ? `${countWord(ids.length).toLowerCase()} countries` : undefined}
    >
      <p className="text-xs leading-snug text-fg2">
        {NAME} reads this theatre through its {ids.length === 1 ? 'country' : 'countries'}, each signal against its own
        usual there.
      </p>
      {files.map((f, i) =>
        f.data ? (
          <section key={ids[i]} data-through={ids[i]} className="mt-3 border-t border-line pt-3">
            {ids.length > 1 && <h3 className="mb-2 text-xs font-medium text-fg">{f.data.name}</h3>}
            <Furthest c={f.data} go={go} />
            {ids.length > 1 ? (
              <Lnk
                to={{ v: 'country', id: ids[i], tab: 'signals' }}
                go={go}
                className="tap mt-2 inline-flex min-h-6 items-center text-xs text-fg2 underline decoration-line2 underline-offset-4 hover:text-fg pointer-coarse:min-h-11"
              >
                All {f.data.signals?.length ?? 0} signals in {f.data.name}
              </Lnk>
            ) : (
              <Fold
                name="alone"
                start={open}
                closed={`All ${f.data.signals?.length ?? 0} signals`}
                open="Show only the three furthest"
              >
                {() => <Whole c={f.data!} go={go} />}
              </Fold>
            )}
          </section>
        ) : f.isPending ? (
          <div key={ids[i]}>{HOLD}</div>
        ) : (
          <Failed key={ids[i]} what="its signals" error={f.error} retry={() => f.refetch()} className="mt-3" />
        ),
      )}
    </Card>
  )
}
