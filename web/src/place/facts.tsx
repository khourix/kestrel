import { type ReactNode } from 'react'
import {
  short,
  warnChance,
  theatreWord,
  levelVar,
  NOW_WORD,
  type Level,
  type NowTier,
  type PlaceRow,
  type Route,
} from '../data/data'
import { dangerFor, nextFor } from '../data/facts'
import { Explain, LevelChip, Lnk, NowMark } from '../components/ui'

type Go = (r: Route) => void

/* The three facts under a place's name, the same three in the same order on every place (data/facts.ts): Now, Next four weeks,
   Standing danger. Every other number is on the Signals tab. A fact borrowed from the place's theatre or country says whose it
   is; one nobody keeps for this place says so, and is never left out, so the three columns never move. */
export function ThreeFacts({
  now,
  nowSays,
  nowTitle,
  next,
  danger,
  dangerNone = 'Not measured here',
  go,
}: {
  now?: NowTier | null
  /* the short words for what is happening, where the record has them */
  nowSays?: string | null
  nowTitle?: string
  next: Fact | null
  danger: Fact | null
  /* why there is no danger to give, where it is not that nobody measures it */
  dangerNone?: string
  go: Go
}) {
  return (
    <dl
      data-facts
      className="mt-2 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.2fr)] min-[600px]:grid-cols-3 overflow-hidden rounded-r2 border border-line [&>div]:row-span-2 [&>div]:grid [&>div]:min-w-0 [&>div]:grid-rows-subgrid [&>div]:px-2 [&>div]:py-2 min-[600px]:[&>div]:px-3 [&>div+div]:border-l [&>div+div]:border-line"
    >
      <div data-fact="now" title={nowTitle}>
        <Term k="now">Now</Term>
        <dd className="mt-1 text-xs leading-snug">
          {now ? (
            <span className="inline-flex items-baseline gap-2">
              <NowMark now={now} word={false} />
              <span className="text-happened">{nowSays || NOW_WORD[now]}</span>
            </span>
          ) : (
            <span className="text-fg2">{nowSays || 'Nothing set'}</span>
          )}
        </dd>
      </div>
      <div data-fact="next">
        <Term k="warning">Next four weeks</Term>
        <Value f={next} none="No forecast here" go={go} warning />
      </div>
      <div data-fact="danger">
        <Term k="buildup">Standing danger</Term>
        <Value f={danger} none={dangerNone} go={go} />
      </div>
    </dl>
  )
}
/* of: the place the fact belongs to, when it is not this one */
export type Fact = { level: Level; chance?: string | number | null; says?: string; of?: { name: string; id: string } }

const Term = ({ k, children }: { k: 'now' | 'warning' | 'buildup'; children: ReactNode }) => (
  <dt className="text-2xs leading-tight text-fg3">
    <Explain k={k}>{children}</Explain>
  </dt>
)
function Value({ f, none, go, warning = false }: { f: Fact | null; none: string; go: Go; warning?: boolean }) {
  return (
    <dd className="mt-1 flex flex-wrap items-baseline gap-x-2 gap-y-0.5 text-xs leading-snug">
      {!f ? (
        <span className="text-fg2">{none}</span>
      ) : warning ? (
        <>
          <b className="font-medium" style={{ color: levelVar(f.level, 'var(--fg)') }}>
            {f.says}
          </b>
          {f.chance != null && <span className="num text-fg2">{f.chance}</span>}
        </>
      ) : (
        <LevelChip level={f.level} chance={f.chance} plain />
      )}
      {f?.of && (
        <Lnk
          to={warning ? { v: 'theatre', id: f.of.id } : { v: 'country', id: f.of.id }}
          go={go}
          className="tap lnk text-2xs text-fg2"
        >
          {f.of.name}
        </Lnk>
      )}
    </dd>
  )
}

/* a country's next four weeks: the early warning of the theatre it is at the core of */
export function nextFact(places: PlaceRow[] | undefined, theatres: string[], name?: string): Fact | null {
  const t = places && nextFor(places, theatres)
  if (!t) return null
  return {
    level: t.lv!,
    says: theatreWord({ level: t.lv!, levelFrom: t.wn ? 'warning' : undefined }),
    chance: warnChance(t.wn),
    of: short(t.n) === name ? undefined : { name: short(t.n), id: t.id },
  }
}
/* a theatre's standing danger: its most dangerous core country's */
export function dangerFact(
  places: PlaceRow[] | undefined,
  countries: string[],
  name?: string,
  /* the country it shares its page with: its danger is the page's own */
  twin?: string,
): Fact | null {
  const c = places && dangerFor(places, twin ? [twin] : countries)
  if (!c) return null
  return { level: c.lv!, chance: c.ch, of: twin || c.n === name ? undefined : { name: c.n, id: c.id } }
}
