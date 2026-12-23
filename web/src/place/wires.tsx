import type { ReactNode } from 'react'
import { shortDate, type Tripwire } from '../data/data'
import { Explain } from '../components/ui'
import { Card, Fold } from './page'

/* ---------------------------------------------------------------- one tripwire */
/* Whether it is on, since when, and what followed each time it fired before: a bar and the count in words. */
export function Lamp({
  id,
  name,
  says,
  on,
  unknown = false,
  since,
  past,
  whose = '',
  untested = false,
  asked = false,
}: {
  id: string
  name: string
  /* what it watches, on hover */
  says?: string
  on: boolean
  /* a past day whose tripwires were not kept */
  unknown?: boolean
  since?: string
  /* null: too new to have a record */
  past?: { episodes: number; hits: number | null } | null
  whose?: string
  untested?: boolean
  /* the one the page was opened at */
  asked?: boolean
}) {
  const n = past?.episodes ?? 0,
    hits = past?.hits ?? 0
  return (
    <li
      data-wire={id}
      data-on={on || undefined}
      title={says || undefined}
      className={`grid grid-cols-[16px_minmax(0,1fr)] gap-x-3 ${asked ? '-mx-2 rounded-r2 bg-s3 px-2 py-2' : ''}`}
    >
      <span className="grid h-5 place-items-center" aria-hidden>
        <i
          className={`h-2 w-2 rounded-full ${on ? 'bg-z2' : unknown ? 'border border-dashed border-fg3' : 'border border-fg3'}`}
        />
      </span>
      <span className="min-w-0">
        <b className={`block text-xs font-medium leading-5 ${on ? 'text-fg' : 'text-fg2'}`}>{name}</b>
        {on && since && <span className="block text-2xs leading-snug text-fg2">{since}</span>}
        <span className="mt-1 flex items-center gap-3 text-2xs leading-snug text-fg3">
          {n > 0 && (
            <span aria-hidden className="h-1 w-16 shrink-0 overflow-hidden rounded-full bg-z0">
              <i
                className={`block h-full rounded-full ${on ? 'bg-z2' : 'bg-edge'}`}
                style={{ width: `${Math.max(hits ? 3 : 0, (100 * hits) / n)}%` }}
              />
            </span>
          )}
          <span className="min-w-0">
            {n
              ? `An event followed ${hits} of ${n} past firings${whose}`
              : untested
                ? 'Not yet tested on past events'
                : past
                  ? on
                    ? 'It had never fired before'
                    : 'It has never fired since the record began'
                  : 'New, with no record yet'}
          </span>
        </span>
      </span>
    </li>
  )
}

/* ---------------------------------------------------------------- a place's own */
export const onSince = (t: Tripwire) => {
  const at = t.since || t.date
  return at ? `On since ${shortDate(at)}` : undefined
}
const one = (t: Tripwire) => {
  return (
    <Lamp
      key={t.id}
      id={t.id}
      name={t.name}
      says={t.says}
      on={!!t.on}
      since={onSince(t)}
      past={t.record}
      untested={!t.tested}
    />
  )
}
/* The tripwires watched at a country, a site or a sea lane: the ones that are on, the quiet ones behind a button, and in one line the
   ones nobody watches there. Where it is only one, it is shown on or off. */
export function WiresCard({ rows, children }: { rows: Tripwire[]; children?: ReactNode }) {
  const seen = rows.filter(t => t.on != null),
    on = seen.filter(t => t.on),
    quiet = seen.filter(t => !t.on),
    blind = rows.length - seen.length
  return (
    <Card
      id="wires"
      title={<Explain k="tripwire">{seen.length === 1 ? 'Tripwire' : 'Tripwires'}</Explain>}
      figure={seen.length ? `${on.length} of ${seen.length} on` : undefined}
    >
      {seen.length === 1 ? (
        <ul>{seen.map(one)}</ul>
      ) : (
        <>
          {on.length > 0 && <ul className="grid gap-3">{on.map(one)}</ul>}
          {!on.length && seen.length > 0 && <p className="text-xs text-fg2">None is on today.</p>}
          {quiet.length > 0 && (
            <Fold
              name="wires"
              closed={
                on.length
                  ? quiet.length === 1
                    ? 'The one that is quiet'
                    : `The ${quiet.length} that are quiet`
                  : `${seen.length === 2 ? 'Both' : `All ${seen.length}`} tripwires`
              }
              open="Hide the quiet ones"
            >
              {() => <ul className="mt-3 grid gap-3 border-t border-line pt-3">{quiet.map(one)}</ul>}
            </Fold>
          )}
        </>
      )}
      {!seen.length && <p className="text-xs text-fg2">No tripwire is watched here yet.</p>}
      {children}
      {blind > 0 && seen.length > 0 && (
        <p className="mt-2 text-2xs leading-normal text-fg3" title={blindSay(rows)}>
          {blind} more {blind === 1 ? 'is' : 'are'} not watched here.
        </p>
      )}
    </Card>
  )
}
const blindSay = (rows: Tripwire[]) =>
  rows
    .filter(t => t.on == null)
    .map(t => t.short)
    .join(', ')
