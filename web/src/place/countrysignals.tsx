/* A country's own signals, read inside its borders: the ones furthest from their usual, every one of them by kind, and how they add up to
   one number. The country's page shows them, and so does the page of the theatre it shares its name with and that of a newer theatre
   (theatresignals.tsx). */
import { useMemo, useState } from 'react'
import {
  chanceWord,
  DOMAIN_GROUP,
  GROUPS,
  type CountryFile,
  type CountrySignal,
  type DomainGroup,
  type Route,
} from '../data/data'
import { NAME } from '../data/brand'
import { useSetWalk } from '../app/walk'
import { ChartTable } from '../components/charttable'
import { Explain, Tabs } from '../components/ui'
import { FarLine } from './farrow'
import { Card, CardNote, Fold } from './page'
import { Absent, GroupChips, GroupStrips, Part, ReadingBar, SignalRow, type Span } from './parts'

type Go = (r: Route, replace?: boolean) => void
const SPANS = [
  ['days', '30 days'],
  ['year', 'Year'],
  ['all', 'All'],
] as const
const far = (s: CountrySignal) => Math.abs(s.z ?? -1)
/* what a signal is, for a row that has only its name: the kind it counts under, or that it counts under none */
const sort = (s: CountrySignal) =>
  s.role === 'reading' && s.live !== false ? s.group! : `${s.group ?? 'Sight'}, not scored`

/* the kinds nobody watches there, in one line */
export const unwatched = (c: CountryFile) =>
  (c.reading?.missing ?? []).map(d => DOMAIN_GROUP[d].toLowerCase()).join(' or ')

/* ---------------------------------------------------------------- the card */
export function CountrySignalsCard({ c, open, phone, go }: { c: CountryFile; open: boolean; phone: boolean; go: Go }) {
  const n = c.signals?.length ?? 0
  if (!n)
    return (
      <Card id="signals" title="Signals">
        <Absent why="not-watched" />
      </Card>
    )
  return (
    <Card id="signals" title="Furthest from its usual" figure="30 days">
      <FurthestRows c={c} show={6} go={go} />
      <CardNote>
        Each signal is in <Explain k="sd">SD</Explain> from its own usual here, never against another country.
        {unwatched(c) && ` ${NAME} reads no signal on ${unwatched(c)} for ${c.name}.`}
      </CardNote>
      <Fold name="signals" start={open} closed={`All ${n} signals`} open="Show only the six furthest">
        {() => <AllRows c={c} go={go} />}
      </Fold>
      <Fold name="adds-up" closed="How the signals add up" open="Hide how the signals add up">
        {() => <AddsUp c={c} phone={phone} />}
      </Fold>
    </Card>
  )
}

/* the signals furthest from their own usual, the scored and the others alike */
export function FurthestRows({ c, show, go }: { c: CountryFile; show: number; go: Go }) {
  const top = useMemo(
    () =>
      (c.signals ?? [])
        .filter(s => s.z != null)
        .sort((a, b) => far(b) - far(a))
        .slice(0, show),
    [c, show],
  )
  useSetWalk(useMemo(() => top.map(s => `${s.id}.${c.id}`), [top, c.id]))
  if (!top.length) return <p className="text-xs text-fg2">None of them has a usual level here yet.</p>
  return (
    <ul>
      {top.map(s => (
        <li key={s.id} className="border-t border-line first:border-0">
          <FarLine
            to={{ v: 'signal', id: `${s.id}.${c.id}` }}
            name={s.label}
            sub={sort(s)}
            z={s.z!}
            line={s.points.map(p => p[1])}
            go={go}
          />
        </li>
      ))}
    </ul>
  )
}

/* ---------------------------------------------------------------- all of them */
type Kind = DomainGroup | 'sight'
export function AllRows({ c, go }: { c: CountryFile; go: Go }) {
  const [span, setSpan] = useState<Span>('days')
  const [pick, setPick] = useState<Kind | 'all'>('all')
  const late = new Set((c.health?.families || []).filter(f => f.late).map(f => f.id))
  const groups = useMemo(() => {
    const by = new Map<Kind, CountrySignal[]>()
    for (const s of c.signals || []) {
      const k = s.role === 'sight' || !s.group ? 'sight' : s.group
      by.set(k, [...(by.get(k) || []), s])
    }
    return [...GROUPS, 'sight' as const].filter(k => by.has(k)).map(k => [k, by.get(k)!] as const)
  }, [c.signals])
  const shown = useMemo(() => {
    const only = groups.filter(([k]) => k === pick)
    return only.length ? only : groups
  }, [groups, pick])
  useSetWalk(useMemo(() => shown.flatMap(([, xs]) => xs.map(x => `${x.id}.${c.id}`)), [shown, c.id]))
  return (
    <div data-all-signals className="mt-3 grid grid-cols-[minmax(0,1fr)] gap-3 border-t border-line pt-3">
      <GroupChips
        groups={[
          ['all', 'All', c.signals!.length] as const,
          ...groups.map(([k, xs]) => [k, k === 'sight' ? 'Sight only' : k, xs.length] as const),
        ]}
        value={shown.length < groups.length ? pick : 'all'}
        onPick={setPick}
      />
      <div>
        <Tabs tabs={SPANS} value={span} onChange={setSpan} label="How far back the lines go" variant="seg" size="sm" />
      </div>
      {shown.map(([k, xs]) => (
        <Part key={k} title={k === 'sight' ? 'Sight only' : k} aside={`${xs.length}`}>
          <ul>
            {xs.map(s => (
              <SignalRow
                key={s.id}
                s={s}
                span={span}
                place={c.name}
                late={late.has(s.id)}
                to={{ v: 'signal', id: `${s.id}.${c.id}` }}
                go={go}
              />
            ))}
          </ul>
        </Part>
      ))}
    </div>
  )
}

/* ---------------------------------------------------------------- one number */
/* the number its scored signals add up to, over 30 days, what it is not, and how far each kind of signal is from its usual */
export function AddsUp({ c, phone }: { c: CountryFile; phone: boolean }) {
  const rd = c.reading,
    on = rd?.score != null && rd.shown
  return (
    <div data-adds-up className="mt-3 border-t border-line pt-3">
      <p className="mb-2 flex items-baseline justify-between gap-3 text-2xs text-fg3">
        <span>
          <Explain k="unusual">Today's signals together</Explain>, 0 to 100, and the last 30 days
        </span>
        {on && (
          <ChartTable
            label={`${c.name}: signals, 0 to 100, over the last 30 days`}
            head={['Day', 'Signals']}
            rows={rd.trend.map(([d, v]) => [d, v == null ? null : Math.round(v)])}
            phone={phone}
            flat
          />
        )}
      </p>
      {on ? (
        <ReadingBar
          score={rd.score}
          lines={rd.levelFrom === 'chance' ? null : rd.lines}
          trend={rd.trend.map(p => p[1])}
          label={c.name}
        />
      ) : (
        <p className="text-xs text-fg2">{rd?.score == null ? 'Not enough signals to score' : 'Not yet switched on'}</p>
      )}
      {rd?.levelFrom === 'chance' && rd.chance != null && (
        <p className="mt-2 text-xs leading-snug text-fg2">
          It says how unusual today is, not how dangerous. The standing danger is the chance of a serious escalation
          within 30 days, {chanceWord(rd.chance)}, most of it from recent fighting and past escalations.
        </p>
      )}
      {rd && (
        <>
          <p className="mb-2 mt-4 text-2xs text-fg3">
            Each <Explain k="group">kind of signal</Explain>, in SD from its usual
          </p>
          <GroupStrips domains={rd.domains} missing={rd.missing} />
          {rd.why && <CardNote>{rd.why}</CardNote>}
        </>
      )}
    </div>
  )
}
