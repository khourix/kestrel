import type { ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import {
  levelVar,
  shortDate,
  warnPct,
  warningSay,
  WARN_WORD,
  type Level,
  type Theatre,
  type Warning,
  type WarnState,
} from '../data/data'
import { HIGH, timesUsual, timesWord } from '../data/list'
import { Explain } from '../components/ui'
import { MonthsChart, MonthsTable, usualMonth } from '../components/months'
import { Card, CardNote } from './page'

/* What may be coming at a theatre (kestrel/warning.py, docs/WARNING.md), as the first cards of its page: the state with the one figure
   that matters and why it stands there, the attacks it was worked out from, and what bettors expect. The two signs, the count of
   attacks and the betting markets, stand apart and are never added together. */
const AS_LEVEL: Record<WarnState, Level> = {
  steady: 'Normal',
  watch: 'Watch',
  warning: 'Elevated',
  flaring: 'Critical',
}
export const warnColour = (s: WarnState, steady = 'var(--fg)') => levelVar(AS_LEVEL[s], steady)
const n0 = (v: number) => Math.round(v).toLocaleString('en-US')
const cap = (s: string) => s[0].toUpperCase() + s.slice(1)
const per100 = (p: number) => <b className="num font-medium text-fg">{Math.round(100 * p)}</b>

/* the one figure: how far above usual where that is the news, else the chance; at Steady there is often none */
export function warnFigure(w: Warning): [string, string] | null {
  if (w.state !== 'steady' && w.state !== 'flaring' && (w.by === 'attacks' || w.by === 'markets'))
    return [warnPct(w.p), 'chance']
  const r = timesUsual(w.attacks)
  return r != null && (w.state === 'flaring' || r >= HIGH) ? [timesWord(w.attacks), 'usual'] : null
}

export function NextFourWeeks({ w, why }: { w: Warning; why?: string }) {
  const hot = w.state !== 'steady',
    colour = warnColour(w.state),
    fig = warnFigure(w),
    r = w.record
  return (
    <Card id="now" tint={hot ? colour : undefined}>
      <h2 className="text-2xs leading-tight text-fg3">
        <Explain k="warning">Next four weeks</Explain>
        {w.since && <span>, since {shortDate(w.since)}</span>}
      </h2>
      <div className="mt-1 flex items-baseline justify-between gap-3">
        <b className="text-lg font-medium leading-tight tracking-tight" style={{ color: colour }}>
          {WARN_WORD[w.state]}
        </b>
        {fig && (
          <span data-figure className="num whitespace-nowrap text-lg font-medium leading-tight tracking-tight">
            {fig[0]} <span className="text-2xs font-normal tracking-normal text-fg2">{fig[1]}</span>
          </span>
        )}
      </div>
      <p data-lead className="mt-2 font-serif text-md leading-snug text-fg [text-wrap:pretty]">
        {why || warningSay(w)}
      </p>
      {fig?.[1] === 'chance' && <ChanceScale p={w.p} />}
      {r && (
        <CardNote className="mt-3">
          {w.state === 'flaring' ? (
            <>
              Of 100 weeks at Flaring up, {per100(r.came.flaring)} were followed by a further{' '}
              <Explain k="flareup">flare-up</Explain> within four weeks. The jump itself has already happened.
            </>
          ) : (
            <>
              Of 100 weeks at {WARN_WORD[w.state]}, {per100(r.came[w.state])} were followed by a{' '}
              <Explain k="flareup">flare-up</Explain> within four weeks
              {w.state === 'steady' ? '' : `, against ${Math.round(100 * r.came.steady)} at Steady`}.
              {w.state === 'steady' &&
                ` ${r.steady} of ${r.flareups} flare-ups since ${r.from.slice(0, 4)} came with no sign before them.`}
            </>
          )}
        </CardNote>
      )}
    </Card>
  )
}

/* the chance on the line it is judged by: Watch starts at 5%, Warning at 15% (warning.LINES); the line ends at 40%, above which few are */
const END = 0.4,
  WATCH = 0.05,
  WARN = 0.15
const share = (p: number) => `${Math.min(100, (100 * p) / END)}%`
export function ChanceScale({ p }: { p: number }) {
  return (
    <div className="mt-3 pb-4" role="img" aria-label={`${warnPct(p)} chance. Watch starts at 5%, Warning at 15%.`}>
      <div className="relative h-1.5">
        <span className="absolute inset-0 flex gap-0.5 overflow-hidden rounded-full">
          <i style={{ width: share(WATCH) }} className="bg-edge opacity-60" />
          <i style={{ width: share(WARN - WATCH), background: levelVar('Watch') }} className="opacity-80" />
          <i style={{ background: levelVar('Elevated') }} className="flex-1 opacity-80" />
        </span>
        <i
          className="absolute -top-1 h-3.5 w-1 -translate-x-1/2 rounded-full bg-fg shadow-[0_0_0_2px_var(--s1)]"
          style={{ left: share(p) }}
        />
        {(
          [
            [WATCH, 'Watch, 5%'],
            [WARN, 'Warning, 15%'],
          ] as const
        ).map(([at, word]) => (
          <span
            key={word}
            className="num absolute top-3 whitespace-nowrap text-2xs leading-none text-fg3"
            style={{ left: share(at) }}
          >
            {word}
          </span>
        ))}
      </div>
    </div>
  )
}

/* ---------------------------------------------------------------- the attacks */
export function AttacksCard({ t, phone }: { t: Theatre; phone: boolean }) {
  const a = t.warning?.attacks
  if (!a)
    return (
      <Card id="attacks" title="Attacks each month">
        <p className="text-xs text-fg2">Nobody counts attacks for this theatre.</p>
      </Card>
    )
  const months = t.months?.length ? t.months : null,
    to = t.monthsTo ?? a.to
  return (
    <Card
      id="attacks"
      title="Attacks each month"
      figure={a.usual4 ? `usually ${n0(a.usual4)} in four weeks` : 'usually none'}
    >
      {months && to ? (
        <MonthsChart
          months={months}
          to={to}
          usual={usualMonth(a.usual4)}
          name={t.name}
          color={t.warning!.state === 'steady' ? undefined : warnColour(t.warning!.state)}
        />
      ) : (
        <p className="text-xs text-fg2">
          {n0(a.last4)} in the four weeks{a.to ? ` to ${shortDate(a.to)}` : ''}.
        </p>
      )}
      <MonthsNote months={months} to={to} name={t.name} phone={phone} by={a.source}>
        {a.p != null &&
          !a.jump &&
          t.warning!.by !== 'attacks' &&
          ` Its pattern gives a ${warnPct(a.p)} chance of a jump in four weeks.`}
        {a.source === 'ACLED' &&
          a.p != null &&
          !a.jump &&
          ' In tests such a pattern foresaw jumps in attacks, not single strikes between states.'}
      </MonthsNote>
    </Card>
  )
}

/* who counts, what, and how late; and the same numbers as a table */
export function MonthsNote({
  months,
  to,
  name,
  phone,
  by = 'ACLED',
  children,
}: {
  months: (number | null)[] | null
  to?: string | null
  name: string
  phone: boolean
  by?: string
  children?: ReactNode
}) {
  return (
    <CardNote>
      Violence between armed groups and against civilians, counted by{' '}
      {by === 'ACLED' ? (
        <a href="https://acleddata.com/" target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
          ACLED
        </a>
      ) : (
        by
      )}
      , which runs {by === 'UCDP' ? 'three to seven weeks' : 'a week or two'} late.
      {months && to && ` The hatched bar is this month so far, to ${shortDate(to)}.`}
      {children}
      {months && to && (
        <>
          {' '}
          <MonthsTable months={months} to={to} name={name} phone={phone} />
        </>
      )}
    </CardNote>
  )
}

/* ---------------------------------------------------------------- the bets */
/* A bet is about one attack by one country on another, so each has its own line; they are not added up. */
export function Bettors({ w }: { w: Warning }) {
  const rows = w.markets.slice(0, 5)
  return (
    <Card id="bets" title="What bettors expect" figure={rows.length ? 'within four weeks' : undefined}>
      {rows.length ? (
        <ul className="grid gap-2">
          {rows.map(m => (
            <li key={m.url + m.what}>
              <a
                href={m.url}
                target="_blank"
                rel="noreferrer"
                title={`“${m.q}” trades at ${Math.round(100 * m.price)}%, to ${shortDate(m.by)}`}
                className="group grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3 gap-y-1 text-xs leading-snug pointer-coarse:min-h-11"
              >
                <span
                  className={`min-w-0 group-hover:underline group-hover:decoration-line2 group-hover:underline-offset-4 ${m.counts === false ? 'text-fg2' : 'text-fg'}`}
                >
                  {cap(m.what)}
                  {m.counts === false && <span className="text-2xs text-fg3">, not counted here</span>}
                  <ExternalLink size={11} className="ml-1 inline text-fg3 group-hover:text-fg" aria-hidden />
                </span>
                <b className="num font-medium">{warnPct(m.p)}</b>
                <span aria-hidden className="col-span-2 h-1 overflow-hidden rounded-full bg-z0">
                  <i
                    className="block h-full rounded-full"
                    style={{
                      width: `${Math.max(1.5, 100 * m.p)}%`,
                      background:
                        m.counts === false || m.p < WATCH
                          ? 'var(--edge)'
                          : levelVar(m.p >= WARN ? 'Elevated' : 'Watch'),
                    }}
                  />
                </span>
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-fg2">No open bet asks about an attack here.</p>
      )}
      {w.hit && (
        <p className="mt-2 text-xs leading-snug text-fg2">
          Already happened: {w.hit.what}.{' '}
          <a href={w.hit.url} target="_blank" rel="noreferrer" className="tap lnk">
            The bet paid out on {shortDate(w.hit.day)}
          </a>
          , so its price is left out here for four weeks.
        </p>
      )}
      {rows.length > 0 && (
        <CardNote>Polymarket prices, put on four weeks and corrected for how such bets have turned out.</CardNote>
      )}
    </Card>
  )
}
