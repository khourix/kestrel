import { type ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import { levelVar, shortDate, warnPct, WARN_WORD, type Level, type Warning, type WarnState } from '../data/data'
import { Tile } from '../pages/views'
import { Explain } from '../components/ui'

/* The early warning (warwatch/warning.py, docs/WARNING.md): one card that says what may be coming here in the next four weeks, what
   that rests on, and how often such a warning has been right. The two signs stand side by side and are never added together. */
export const WARN_AS_LEVEL: Record<WarnState, Level> = {
  steady: 'Normal',
  watch: 'Watch',
  warning: 'Elevated',
  flaring: 'Critical',
}
const n0 = (v: number) => Math.round(v).toLocaleString('en-GB')
const per100 = (p: number) => `${Math.round(100 * p)} of 100`
const cap = (s: string) => s[0].toUpperCase() + s.slice(1)

function Sign({ title, on, children }: { title: ReactNode; on: boolean; children: ReactNode }) {
  return (
    <section className={`min-w-0 border-l-2 pl-3 ${on ? 'border-fg2' : 'border-line2'}`}>
      <h3 className="text-2xs font-medium text-fg2">{title}</h3>
      <div className="mt-1 grid gap-1 text-xs leading-normal text-fg">{children}</div>
    </section>
  )
}

export function EarlyWarning({ w }: { w: Warning }) {
  const colour = levelVar(WARN_AS_LEVEL[w.state], 'var(--fg)'),
    a = w.attacks,
    r = w.record
  const say =
    w.state === 'flaring'
      ? 'Attacks have jumped to at least three times their usual. This is no longer a warning: it is happening.'
      : w.state === 'steady'
        ? a?.jump
          ? `Attacks already jumped in the week of ${shortDate(a.jump)}. Nothing points to a new attack in the next four weeks.`
          : 'Neither sign points to worse in the next four weeks.'
        : w.by === 'few' && a
          ? `Attacks jumped in the week of ${shortDate(a.jump ?? '')}, but they are few: ${a.last4} in four weeks.`
          : w.by === 'hit' && w.hit
            ? `${cap(w.hit.what)} around ${shortDate(w.hit.day)}. Neither sign points to more, but it stays on Watch for four weeks.`
            : w.by === 'markets' && w.markets[0]
              ? `${cap(w.markets[0].what)}: ${warnPct(w.p)} chance in the next four weeks.`
              : `A jump in attacks: ${warnPct(w.p)} chance in the next four weeks.`
  return (
    <Tile
      title={
        <>
          <Explain k="warning">Early warning</Explain>, next four weeks
        </>
      }
      className="border-line2 shadow-[var(--shadow-1)]"
      foot={
        r && (
          <span>
            {w.state === 'flaring' ? (
              <>
                Since {r.from.slice(0, 4)}, {r.warned + r.flaring + r.watch} of {r.flareups} flare-ups came with some
                sign before them.
              </>
            ) : (
              <>
                Since {r.from.slice(0, 4)}, <b className="num font-medium text-fg">{per100(r.came[w.state])}</b> weeks
                at {WARN_WORD[w.state]} were followed by a <Explain k="flareup">flare-up</Explain> within four weeks
                {w.state === 'steady' ? '' : `, against ${Math.round(100 * r.came.steady)} of 100 at Steady`}.{' '}
                {r.steady} of {r.flareups} flare-ups came with no sign before them.
              </>
            )}
          </span>
        )
      }
    >
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <b className="text-lg font-semibold leading-tight tracking-tight" style={{ color: colour }}>
          {WARN_WORD[w.state]}
        </b>
        <p className="min-w-0 flex-1 basis-[15rem] text-sm leading-snug text-fg [text-wrap:pretty]">{say}</p>
        {w.since && <span className="text-2xs text-fg3">since {shortDate(w.since)}</span>}
      </div>
      <div className="mt-3 grid gap-3 @min-[520px]:grid-cols-2">
        <Sign title="Betting markets" on={w.by === 'markets'}>
          {w.markets.length ? (
            w.markets.slice(0, 3).map(m => (
              <a
                key={m.url + m.what}
                href={m.url}
                target="_blank"
                rel="noreferrer"
                title={`“${m.q}” trades at ${Math.round(100 * m.price)}%, to ${shortDate(m.by)}`}
                className="tap group -my-0.5 flex min-h-6 items-center justify-between gap-3 max-[899px]:min-h-10"
              >
                <span className={`min-w-0 ${m.counts === false ? 'text-fg2' : ''}`}>
                  {cap(m.what)}
                  {m.counts === false && <span className="text-2xs text-fg3">, not counted here</span>}
                  <ExternalLink size={11} className="ml-1 inline text-fg3 group-hover:text-fg" aria-hidden />
                </span>
                <b className="num shrink-0 font-medium">{warnPct(m.p)}</b>
              </a>
            ))
          ) : (
            <p className="text-fg2">No open market asks about an attack here.</p>
          )}
          {w.hit && (
            <a href={w.hit.url} target="_blank" rel="noreferrer" className="tap group text-2xs leading-normal text-fg2">
              Already happened: {w.hit.what}. The bet paid out on {shortDate(w.hit.day)}, so its price is left out here
              for four weeks.
              <ExternalLink size={11} className="ml-1 inline text-fg3 group-hover:text-fg" aria-hidden />
            </a>
          )}
          {w.markets.length > 0 && (
            <p className="text-2xs leading-normal text-fg3">
              Polymarket prices, put on four weeks and corrected for how such bets have turned out.
            </p>
          )}
        </Sign>
        <Sign title="Attack counts" on={w.by === 'attacks' || w.by === 'few' || w.state === 'flaring'}>
          {a ? (
            <>
              <p className="flex items-baseline justify-between gap-3">
                <span>{a.jump ? 'Attacks have jumped' : 'A jump in attacks'}</span>
                <b className="num shrink-0 font-medium">
                  {a.jump ? `week of ${shortDate(a.jump)}` : a.p == null ? 'too few to say' : warnPct(a.p)}
                </b>
              </p>
              <p className="text-2xs leading-normal text-fg3">
                {n0(a.last4)} attacks in the four weeks{a.to ? ` to ${shortDate(a.to)}` : ''}, usually {n0(a.usual4)}.
                Counted by{' '}
                {a.source === 'ACLED' ? (
                  <a href="https://acleddata.com/" target="_blank" rel="noreferrer" className="tap lnk !text-fg3">
                    ACLED
                  </a>
                ) : (
                  a.source
                )}
                , which runs {a.source === 'UCDP' ? 'three to seven weeks' : 'a week or two'} late.
              </p>
              {a.source === 'ACLED' && a.p != null && !a.jump && (
                <p className="text-2xs leading-normal text-fg3">
                  In tests this foresaw jumps in attacks, not single strikes between states.
                </p>
              )}
            </>
          ) : (
            <p className="text-fg2">No attack counts for this theatre.</p>
          )}
        </Sign>
      </div>
    </Tile>
  )
}
