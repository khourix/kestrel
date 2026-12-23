/* The right panel's parts on the ?kit page (docs/DESIGN.md, "The right panel"): the cards of Today and of a theatre's page in every state,
   fed sample data. Links here go nowhere. */
import type { Brief, FeedItem, LiveMap, Route, Tell, Theatre, Warning, WarnState } from '../data/data'
import { byDay, eventRows } from '../data/events'
import type { Figure } from '../data/facts'
import { EventDays } from '../components/eventlist'
import { DANGER_FULL, Meter } from '../components/meter'
import { MonthsChart } from '../components/months'
import { Tiles } from '../pages/today'
import { Card, CardNote, Fold, PageHead } from './page'
import { AttacksCard, Bettors, NextFourWeeks, warnColour } from './warning'
import { NumberRow } from './theatreground'
import { Wire } from './theatre'

const go = (_: Route) => {}
const MONTHS = [42, 48, 40, 51, 60, 52, 38, 44, 41, 39, 36, 40, 43, 47, 38, 36, 34, 41, 39, 37, 62, 130, 218, 190, 104]
const RECORD = {
  from: '2023-01-02',
  to: '2026-11-30',
  weeks: 4900,
  flareups: 132,
  flagged: 69,
  steady: 63,
  came: { flaring: 0.07, warning: 0.28, watch: 0.13, steady: 0.07 },
}
const bet = (what: string, p: number, more = {}) => ({
  what,
  p,
  price: p,
  by: '2026-12-31',
  url: `https://polymarket.com/${encodeURIComponent(what)}`,
  q: `Will it happen: ${what}?`,
  ...more,
})
const warning = (state: WarnState, more = {}) =>
  ({
    state,
    p: 0,
    by: 'attacks',
    what: null,
    since: '2026-12-22',
    markets: [],
    attacks: { source: 'ACLED', last4: 190, usual4: 22, jump: state === 'flaring', to: '2026-12-13', p: null },
    record: RECORD,
    ...more,
  }) as unknown as Warning
const CALM = warning('steady', {
  attacks: { source: 'ACLED', last4: 20, usual4: 22, jump: false, to: '2026-12-13', p: 0.01 },
})
const theatre = (more = {}) =>
  ({ id: 'yemen', name: 'Yemen', months: MONTHS, monthsTo: '2026-12-13', ...more }) as unknown as Theatre
const tripwire = (short: string, on: boolean, more = {}) =>
  ({ id: short, short, name: short, on, date: on ? '2026-12-19' : null, record: null, ...more }) as unknown as Tell
const number = (more = {}) =>
  ({
    id: 'n',
    label: 'Ships through the strait, a day',
    value: 29,
    last: '2026-12-20',
    source: 'IMF PortWatch',
    url: 'https://portwatch.imf.org/',
    usual: { median: 74, low: 61, high: 88, days: 91 },
    change7: -4,
    also: [],
    ...more,
  }) as unknown as Figure

/* What changed and the tiles, from one small feed of every kind of item */
const DAY = '2026-12-23'
const item = (kind: FeedItem['kind'], title: string, detail: string, more = {}): FeedItem =>
  ({
    date: DAY,
    kind,
    theatre: 'yemen',
    title,
    detail,
    to: { view: 'theatre', id: 'yemen' },
    tier: 'key',
    ...more,
  }) as FeedItem
const FEED = [
  item('attack', '2 ships attacked', '', { where: 'Red Sea', to: { view: 'lane', id: 'red_sea' } }),
  item('base', 'Hodeidah port: Far more bright objects than usual', '', { to: { view: 'base', id: 'hodeidah' } }),
  item('tell', 'Ships go dark', 'Tripwire. An event followed 14 of 358 past firings'),
  item('official', 'US travel advice', 'US State Department. Level 4: Do Not Travel'),
  item('level', 'Watch, from Steady', 'Early warning'),
  item('place', '1 tripwire on, up from 0', '', { where: 'Djibouti' }),
  item('fire', '19 unusual fires, one near Marib', '', { tier: 'all' }),
  item('alert', 'M 4.7 - 62 km NW of Abra Pampa, Argentina', 'USGS', {
    theatre: '',
    hazard: 'earthquake',
    tier: 'all',
  }),
  item('attack', 'Ship attacked', '', {
    date: '2026-12-22',
    where: 'Gulf of Aden',
    to: { view: 'lane', id: 'gulf_of_aden' },
  }),
]
const BRIEF = {
  generated: `${DAY} 09:00 UTC`,
  feed: FEED,
  counts: {
    bases: 9,
    basesWatched: 155,
    tells: 13,
    strong: 67,
    strongKinds: { Physical: 42, News: 17, People: 6, Logistics: 2 },
  },
  theatres: [{ id: 'yemen', name: 'Yemen', tellsOn: 1 }],
  health: { statuses: { ok: 1198 } },
} as unknown as Brief
const DAYS = Array.from({ length: 30 }, (_, i) =>
  new Date(Date.parse(DAY + 'T12:00Z') - (29 - i) * 864e5).toISOString().slice(0, 10),
)
const LIVE = { bases: [] } as unknown as LiveMap

export function PanelKit({ part, h }: { part: string; h: string }) {
  return (
    <>
      <h2 className="mb-2 mt-6 eyebrow">The right panel, every state</h2>
      <div data-panel="kit" className="grid grid-cols-[repeat(auto-fill,minmax(340px,1fr))] gap-3">
        <section className={part} aria-label="Page head and cards">
          <h2 className={h}>R1 · Page head, card, fold</h2>
          <div className="overflow-hidden rounded-r3 border border-line bg-s1">
            <PageHead back={{ v: 'brief' }} name="Yemen" go={go} />
          </div>
          <Card title="A card" figure="its one figure">
            <p className="text-xs text-fg2">What it says.</p>
            <Fold closed="All 12 of them" open="Show only the first six">
              {() => <p className="mt-2 text-xs text-fg2">The rest, drawn once it is opened.</p>}
            </Fold>
            <CardNote>Its note: where it comes from and how late it runs.</CardNote>
          </Card>
          <Card tint={warnColour('warning')} title="In the colour of a state">
            <p className="text-xs text-fg2">Only for the card that carries the state.</p>
          </Card>
        </section>
        <section className={part} aria-label="Next four weeks">
          <h2 className={h}>R2 · Next four weeks</h2>
          <NextFourWeeks
            w={warning('flaring')}
            why="Attacks jumped in the week of 7 Dec. 190 in four weeks, usually 22."
          />
          <NextFourWeeks w={warning('warning', { p: 0.19 })} why="The pattern of weekly attacks gives a 19% chance." />
          <NextFourWeeks
            w={warning('watch', { p: 0.06, by: 'markets' })}
            why="Bettors give an attack on it a 6% chance."
          />
          <NextFourWeeks w={CALM} why="No sign of a jump: 20 attacks in four weeks, close to the usual 22." />
        </section>
        <section className={part} aria-label="Attacks and bets">
          <h2 className={h}>R3 · Attacks each month, bets</h2>
          <AttacksCard t={theatre({ warning: warning('flaring') })} phone={false} />
          <AttacksCard t={theatre({ warning: warning('steady'), months: undefined })} phone={false} />
          <AttacksCard t={theatre()} phone={false} />
          <MonthsChart months={MONTHS} to="2026-12-13" usual4={null} name="Sample, no usual level" />
          <Bettors
            w={warning('watch', {
              markets: [
                bet('one country attacks another', 0.18),
                bet('another attacks it', 0.06),
                bet('a third sends troops', 0.004),
                bet('it attacks elsewhere', 0.11, { counts: false }),
              ],
              hit: { what: 'a strike on the port', url: 'https://polymarket.com/', day: '2026-12-02' },
            })}
          />
          <Bettors w={warning('steady')} />
        </section>
        <section className={part} aria-label="Rows of a theatre's page">
          <h2 className={h}>R4 · Tripwire, number and danger rows</h2>
          <Card title="Tripwires" figure="1 of 4 on">
            <ul className="grid gap-3">
              <Wire
                x={tripwire('Ships go dark', true, { record: { episodes: 358, hits: 14 } })}
                unknown={false}
                asked={false}
              />
              <Wire
                x={tripwire('Bases emptying', false, { record: { episodes: 34, hits: 1 } })}
                unknown={false}
                asked
              />
              <Wire x={tripwire('Airspace closed', false)} unknown={false} asked={false} />
              <Wire
                x={tripwire('Not kept for that day', false, { record: { episodes: 0, hits: 0 } })}
                unknown
                asked={false}
              />
            </ul>
          </Card>
          <Card title="Numbers to know">
            <ul className="grid gap-4">
              <NumberRow c={number()} t={theatre()} />
              <NumberRow c={number({ value: 71, change7: 0 })} t={theatre()} />
              <NumberRow c={number({ usual: null, change7: null })} t={theatre()} />
            </ul>
          </Card>
          <Card title="Danger bars">
            <div className="grid grid-cols-[minmax(0,1fr)_48px_36px] items-center gap-3 text-xs">
              <span>At its highest</span>
              <Meter share={0.31 / DANGER_FULL} fill="bg-risk">
                31%
              </Meter>
              <span>Next to none</span>
              <Meter share={0.002 / DANGER_FULL} fill="bg-risk">
                0.2%
              </Meter>
            </div>
          </Card>
        </section>
        <section className={part} aria-label="Today">
          <h2 className={h}>R5 · Today's counts, What changed</h2>
          <Tiles brief={BRIEF} days={DAYS} at={29} rp={null} go={go} />
          <Tiles
            brief={BRIEF}
            days={DAYS}
            at={20}
            rp={{ day: DAYS[20], theatres: {}, wiresKept: false, heatFrom: DAYS[25] } as never}
            go={go}
          />
          <EventDays
            days={byDay(eventRows(FEED), DAY)}
            today={DAY}
            brief={BRIEF}
            live={LIVE}
            name={() => 'Yemen'}
            go={go}
          />
          <EventDays days={[[DAY, []]]} today={DAY} brief={BRIEF} live={LIVE} name={() => ''} go={go} />
        </section>
      </div>
    </>
  )
}
