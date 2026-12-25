import { useQueries, useQuery, useQueryClient } from '@tanstack/react-query'

/* The data contract (kestrel/contract.py, schema kestrel/v1). Positions are [lon, lat]. */
export type Level = 'Normal' | 'Watch' | 'Elevated' | 'Critical'
export type LonLat = [number, number]
export type { Route, PlacesQuery } from '../app/address'
import type { Route } from '../app/address'
import { parsePath, pathFor, isLegacyPath } from '../app/address'
import { countryOf, onePlace, setPairs } from '../app/pairs'
import type { CountrySignals } from './bycountry'
import { signed } from './num'
export { parsePath, legacyHash, CONTINENT } from '../app/address'
/* tier (added November 2026, contract.tier): 'key' for the few changes worth a notification, 'routine' for the rest; older data has
   none, and then a tripwire is key and everything else routine. kind 'level' (added November 2026) is a level change.
   kind 'alert' (added December 2026, countrydata.alert_feed) is an official alert: GDACS, USGS, WHO or IODA. It names a place
   (where: one country, a few, or "16 countries"), a hazard for its glyph, and the authority's own level; its theatre is '' when
   none of its countries is in one, and it links to a country page. kind 'place' (from K8, placechanges.feed_items) is what changed for
   a country, sea lane or site, or a theatre's Now, from the daily snapshot: it names its place (where) and links to it. kind 'attack'
   (added 21 December 2026, contract.attack_items) is ships attacked in one sea lane on one day, from UKMTO's official list. */
export type FeedItem = {
  date: string
  kind: 'tell' | 'base' | 'fire' | 'official' | 'level' | 'alert' | 'attack' | 'place' | 'method'
  theatre: string
  title: string
  detail: string
  to: { view: string; id: string; tab?: string }
  tier?: 'key' | 'routine'
  hazard?: string
  where?: string
  level?: string | null
  /* Added December 2026 (feedgroups.stamp): a name that stays the same from run to run, and on items that tell of one event the name of
     the one that leads. An item that stands alone has no group. */
  id?: string
  group?: string
}
/* the one way Kestrel says how many signals it reads (audit B2; share.signals_phrase says it the same way on the cards and previews) */
export const signalsPhrase = (signals: number, scored: number) =>
  `${signals.toLocaleString('en-GB')} public ${signals === 1 ? 'signal' : 'signals'}, ${scored.toLocaleString('en-GB')} scored`
export const isKey = (f: FeedItem) => (f.tier ? f.tier === 'key' : f.kind === 'tell' || f.kind === 'level')
/* the "Now" answer: from a theatre's core countries (UCDP's and ACLED's counts), or a fresh hand entry (config.CONTEXT) */
export type Now = 'war' | 'strikes' | 'tension'
/* Added 21 December 2026 (theatrelife.member_levels): how many of a theatre's core countries (n) stand at each level */
export type MemberLevels = { n: number } & Partial<Record<Exclude<Level, 'Normal'>, number>>
/* Added 22 December 2026 (kestrel/warning.py): a theatre's early warning, from two signs kept apart: betting markets on a coming
   attack, and the jump in weekly attack counts. `by` is the stronger sign, `what` the attack a market names, `p` its chance within 28
   days. A theatre flaring up has seen the jump already, so it carries no chance. Neither does one kept on Watch because an
   attack a market asked about landed there in the last 28 days ("hit"), or because attacks jumped to fewer than ten in four weeks
   ("few"). */
export type WarnState = 'steady' | 'watch' | 'warning' | 'flaring'
export type WarningRow = {
  state: WarnState
  p: number
  by: 'attacks' | 'markets' | 'hit' | 'few' | null
  what: string | null
  since?: string | null
  /* in the brief: attacks in the last four weeks counted, the usual four, and the day they run to */
  last4?: number
  usual4?: number
  to?: string
}
export type WarningSource = 'UCDP' | 'ACLED'
export type Warning = {
  state: WarnState
  p: number
  by: 'attacks' | 'markets' | 'hit' | 'few' | null
  since?: string | null
  hit?: { what: string; day: string; url: string }
  attacks: {
    p: number | null
    to: string | null
    source: WarningSource
    last4: number
    usual4: number
    flaring?: boolean
    jump?: string
  } | null
  /* those that count for this theatre first; counts is false on a bet about an attack its countries would make elsewhere */
  markets: { what: string; p: number; q: string; price: number; by: string; url: string; n: number; counts?: false }[]
  /* what past weeks at each state came to, with counts from the same source (docs/WARNING.md) */
  record?: {
    from: string
    to: string
    flareups: number
    warned: number
    flaring: number
    watch: number
    steady: number
    notice: number
    came: Record<WarnState, number>
  } | null
}
/* a theatre with no labelled history: an early warning, and no reading of its signals */
export type NewerTheatre = {
  id: string
  /* the country it shares its page with (app/pairs.ts) */
  country?: string
  name: string
  region: string
  level: Level
  levelFrom: 'warning'
  warning: Warning & Pick<WarningRow, 'last4' | 'usual4' | 'to'>
  now?: Now | null
  center: LonLat | null
  memberLevels?: MemberLevels
  months?: (number | null)[]
}
export type BriefTheatre = {
  warning?: WarningRow
  /* on the board only: one of the brief's `newer` theatres (boardTheatres) */
  newer?: boolean
  /* the country it shares its page with (app/pairs.ts) */
  country?: string
  /* Added 21 December 2026 (theatrelife.roll_theatres): 'chance', a one-country theatre with that country's level, from its chance of
     escalation within 30 days (rollup); 'members', a theatre of several countries, which has no level of its own (level null) and
     shows memberLevels instead. ownLevel is the level its own reading would give. Absent while the level is the reading's. */
  levelFrom?: 'chance' | 'members' | 'warning'
  memberLevels?: MemberLevels
  rollup?: number | null
  ownLevel?: Level | null
  id: string
  name: string
  region: string
  level: Level | null
  score: number | null
  standingRisk: number | null
  tellsOn: number
  tellsTotal: number
  strong: number
  context: string | null
  contextChecked: string | null
  spillover: boolean
  parents: string[]
  center: LonLat | null
  groups: Record<Group, number | null>
  lines?: Lines | null
  /* Added November 2026 (contract.day_levels): [day, level] for the last 30 days, the level the page showed at each day's first run,
     only for days the model was off. A day that is missing was not kept. Older data has none: the replay then shows no level. */
  levels?: [string, Level][]
  /* Added November 2026 (contract.day_wires): [day, tripwire ids] for the last 30 days, the tripwires lit at each day's first run.
     A day that is missing was not kept; an empty list is a day with nothing lit. Older data has none: the replay says not kept. */
  wires?: [string, string[]][]
  /* Added November 2026: the ids of the tripwires lit now, so a notification is sent when one turns on, not every day it stays lit */
  tellsLit?: string[]
  /* Added November 2026: what is happening now, the reading over the last 30 days rebuilt from the group histories
     (contract.trend; the last value is on trendEnd) and its change over 7 days. Older data has none: the board then shows no change. */
  now?: Now | null
  nowBy?: 'hand' | 'members' | null
  trend?: (number | null)[]
  trendEnd?: string | null
  change7?: number | null
  /* attacks in each of the last 18 months, oldest first; the newest is counted to the brief's monthsTo (null: not covered yet) */
  months?: (number | null)[]
}
export type Brief = {
  generated: string
  demo: boolean
  eventsThrough: string
  headline: string
  counts: {
    tells: number
    bases: number
    theatres: number
    signals: number
    scored?: number
    strong: number
    strongKinds?: Partial<Record<Group, number>> /* how many of the strong ones are of each kind, the most first */
    basesWatched?: number
  }
  global: { level: Level; score: number | null; lead: string }
  regions: { id: string; name: string; theatres: string[]; level: Level; lead: string }[]
  theatres: BriefTheatre[]
  /* Added 22 December 2026: the theatres with no labelled history, and the day a theatre's level became its early warning */
  newer?: NewerTheatre[]
  warningSince?: string
  monthsTo?: string
  /* Added 21 December 2026 (share.country_levels): countries at each level today, and how many usually are (the median, and the
     10th and 90th percentiles of weeks since 2019), once levels come from the escalation chance */
  countries?: {
    now: Record<Exclude<Level, 'Normal'>, number>
    usual?: Record<Exclude<Level, 'Normal'>, { median: number; low: number; high: number }> & {
      from: string
      to: string
    }
  } | null
  feed: FeedItem[]
  model: { version: string; fitted: string | null; active: boolean; gates: Gates | null }
  health?: Health
  /* Added November 2026 (contract.replay_keep): the first day heat is kept (fewer days than the feed), and tripwire id to name */
  replay?: { heatFrom: string; tripwires: Record<string, string> } | null
  /* from K8 (section 5.9): what changed for every place in the last 7 days, newest first (at most 60), and the countries whose
     shown level is Watch or above (empty until the country gate passes) */
  changes?: Change[]
  places?: {
    watch: (PlaceRef & { level?: Level; in?: string[]; inNames?: Record<string, string> })[]
    /* docs/ROLLUP_PLAN.md: false until country levels show skill; then a country's level is drawn in colour (LevelChip country) */
    colour?: boolean
  } /* K2b: countries at Watch or above, with their theatres */
}
/* Added November 2026 (contract.health): signal statuses, the run's source problems with their reasons, and the run cadence the
   top bar judges the data's age by. Older data has none: the readout then shows the age alone. */
export type Health = {
  statuses: Record<string, number>
  sources: { source: string; why: string }[]
  everyMinutes: number
  lateAfterMinutes: number
}
/* Added November 2026 (contract.lines): where the Watch, Elevated and Critical lines sit on the 0 to 100 reading for one theatre.
   Watch is 50 and Critical 90 by construction; older data has no field, and then the app draws 50 and 90 and no Elevated line. */
export type Lines = { watch: number; elevated: number; critical: number }
export type Gates = {
  bss: number
  auc: number
  auc_lo: number
  auc_hi: number
  shuffle_p_auc: number
  shuffle_p_bss?: number
  bss_positive: boolean
  auc_lo_above_half: boolean
  beats_shuffled: boolean
  pass: boolean
}
/* short: an optional label written by the contract (proposal 17); where it is missing the full name wraps, never cut */
export type Tell = {
  id: string
  name: string
  short?: string
  on: boolean
  date: string | null
  says: string
  cases: string
  record: TellRecord | null
  place?: PlaceRef /* K9: the member, lane or site that set a rolled-up tripwire off */
  line?: string /* "On in Iraq since 3 Dec" */
  recordOf?: 'places' | 'box' /* K9: a rolled-up tripwire's record is its places' own, or still the theatre rule's */
  placeRecord?: {
    episodes: number
    hits: number | null
    without: number | null
    first?: string
    last?: string
  } /* K9: the roll-up's own record; `record` stays the box rule's, summed over every theatre */
}
/* a tripwire's past: fired `episodes` times since `first`, `hits` of them followed by an event; it fired before `caught` of `events` past events */
export type TellRecord = {
  hits?: number
  episodes?: number
  caught?: number
  events?: number
  first?: string
  last?: string
  theatres?: number
}
/* military aircraft broadcasting over a theatre, about every half hour for 48 hours: [time, count] */
export type AirKey = 'mil' | 'fighter' | 'isr' | 'lift' | 'tanker'
export type Air48 = Partial<Record<AirKey, [string, number | null][]>>
export type GroupDetail = {
  z: number | null
  fast: boolean
  history: (number | null)[]
  /* the furthest from usual, up to six; short and sub as in the full list (Signal) */
  top: { id: string; label: string; short?: string; sub?: string; z: number }[]
}
export type Theatre = {
  /* a theatre with no labelled history: no score, no tripwire and no group of its own; its page shows its countries' (contract.newer_theatre) */
  newer?: boolean
  status?: 'provisional' | 'emerging' | string | null
  warning?: Warning
  country?: string /* the country it shares its page with (app/pairs.ts) */
  changes?: Change[] /* its own of the last 7 days, once the build has read a day to compare with */
  changesFrom?: string
  /* as BriefTheatre's */
  levelFrom?: 'chance' | 'members' | 'warning'
  memberLevels?: MemberLevels
  rollup?: number | null
  ownLevel?: Level | null
  generated: string
  id: string
  name: string
  region: string
  level: Level | null
  score: number | null
  standingRisk: number | null
  signals: { scored: number; total: number; strong: number }
  chance: {
    p: number | null
    lo: number | null
    hi: number | null
    usual: number | null
    change: [number, number] | null
  }
  confidence: string
  context: string | null
  contextChecked: string | null
  spillover: boolean
  parents: string[]
  center: LonLat | null
  view: [LonLat, LonLat] | null
  countries: string[]
  tells: Tell[]
  groups: Record<Group, GroupDetail>
  official: { name: string; id: string; date: string; value: string }[]
  history: [string, number | null, number | null, string][]
  items: { date: string; kind: string; text: string; signal: string }[]
  events: { date: string; kind: string; text: string }[]
  aircraft48h?: Air48 | null
  lines?: Lines | null
  /* Added November 2026 (all optional): the Now answer, the rebuilt 30-day reading, each group's share of the reading, the page's
     question with its answer, and the context numbers of the Situation panel */
  now?: Now | null
  nowBy?: 'hand' | 'members' | null
  trend?: [string, number | null][]
  shares?: Partial<Record<Group, number>> | null
  question?: Question | null
  situation?: ContextNumber[]
  /* KESTREL_SPEC.md 5.5 (contract.theatre_places, K7): its countries, core first, then parties, then neighbours, each with its
     level and reading only once shown; its sea lanes and sites. Absent in an older file. */
  members?: TheatreMember[]
  lanes?: PlaceRef[]
  sites?: PlaceRef[]
  /* Added December 2026: why its early warning stands where it does, in words (lead.warned_why), and attacks in each of the last 25
     months, the newest counted to monthsTo */
  why?: string
  months?: (number | null)[]
  monthsTo?: string
}
export type TheatreMember = PlaceRef & {
  role: 'core' | 'party' | 'neighbour'
  level: Level | null
  score: number | null
  now: NowTier | null
  tw: number
  share?: number
}
export type Usual = { median: number; low: number; high: number; days: number }
export type Question = {
  q: string
  word: string
  say: string
  series: string
  label: string
  url: string
  last: string
  value: number
  usual: Usual | null
  /* a strait's ships: who counted them, and what other sources count (lanes.flow, the same on the lane's own page) */
  by?: string
  also?: Counted[]
}
export type Counted = { series: string; by: string; last: string; value: number }
export type ContextNumber = {
  id: string
  label: string
  short?: string
  value: number
  last: string
  change7: number | null
  usual: Usual | null
  source: string
  licence: string
  url: string
  untested: boolean
}
export type Signal = {
  id: string
  label: string
  /* its name on its theatre's own page, without the place, the source and how it is scored (shortnames.py) */
  short?: string
  group: Group
  sub: string
  theatre: string
  z: number | null
  status: string
  stale: string
  last: string
  lagging: boolean
  kind: string
  why: string
  url: string
  event: string | null
  untested?: boolean
  basis?: 'summed' | 'box' /* K9: summed over the theatre's core members, or the theatre's own box */
  replacedBy?: string /* a box series the members' sum replaced in the reading */
  context?: boolean /* a members' sum shown beside the box it does not replace, kept out of the score */
  part?: 1 /* its newest point covers only part of a day: a line leaves it out or draws it hatched */
  spark: (number | null)[]
}
export type Signals = { generated: string; groups: Record<Group, string>; signals: Signal[] }
/* west, south, east, north: the ground a satellite chip covers, so the map can lay it in place */
export type Bounds = [number, number, number, number]
export type MapBase = {
  id: string
  name: string
  kind: string
  side: string
  theatres: string[]
  state: string
  z: number | null
  last: string
  ll: LonLat
  why: string
  radar: number[]
  thumb: string
  small?: string /* 300 by 200, for lists */
  part: string
  bounds?: Bounds | null
}
/* the Sentinel-2 check of an unusual fire (firereview.py): before (b), after (a) and short-wave infrared (s) chips, their dates, and the verdict */
export type FireImages = { b: string; a: string; s: string; bd: string; ad: string; v: string; bb?: Bounds }
export type MapFire = {
  ll: LonLat
  mw: number
  date: string
  time: string
  class: string
  score: number
  why: string
  site: string
  theatre: string
  night: boolean
  images?: FireImages | null
}
export type MapAircraft = {
  ll: LonLat
  call: string
  class: string
  t?: string
  d?: string
  r?: string
  rt?: string
  trk?: number
  hex?: string
  th?: string
  o?: string
  ct?: string
  alt?: number
  gs?: number
  sq?: string
  emergency: boolean
}
export type MapShip = {
  ll: LonLat
  name: string
  k?: string
  loc?: string
  g?: string
  d?: string
  tx?: string
  u?: string
  flag?: string
  dest?: string
  spd?: number
  note?: string
  th?: string
  trail?: LonLat[]
}
/* Added October 2026 (docs/FLIGHTS.md, docs/SHIPS.md): theatre airports and diversions from the flight archive (a day behind),
   dark-ship radar cells and loitering ships from Global Fishing Watch (about five days behind). Optional in the file. */
export type MapAirport = {
  ll: LonLat
  icao: string
  name: string
  theatre: string
  date: string
  departures: number
  usual: number
  divertedAway: number
  divertedIn: number
  turnbacks: number
  holds: number
  bizjets: number
  bizjetsOut: number
}
export type MapDiversion = {
  ll: LonLat
  kind: 'diversion' | 'turnback'
  call: string
  type: string
  from: string
  planned: string
  landed: string
  time: number
  date: string
  theatre: string
}
export type MapDark = { ll: LonLat; count: number; date: string; theatre: string }
export type MapLoiter = {
  ll: LonLat
  name: string
  flag: string
  type: string
  hours: number
  start: string
  theatre: string
}
export type MapWarning = { ll: LonLat; id: string; text: string; issued: string; theatre: string }
export type MapIncident = {
  ll: LonLat
  t?: string
  d?: string
  src?: string
  u?: string
  loc?: string
  th?: string
  tx?: string
}
export type Pic = { src: string; date: string } | null
export type BasePart = {
  part: string
  what: string
  where: string
  state: string
  z: number | null
  dates: string
  note: string
  tested: boolean
  now: number | null
  usual: number | null
  low: number | null
  high: number | null
  history: [string, number, number | null, number | null, number | null][]
  marks: { date: string; before: string; objects: number; new: number | null; gone: number | null } | null
  images: { marked: Pic; before: Pic }
}
export type BaseFile = {
  generated: string
  id: string
  name: string
  type: string
  side: string
  theatres: string[]
  state: string
  z: number | null
  last: string
  previous: string
  ll: LonLat
  radar: number[]
  why: string
  about: string
  note: string
  mainPart: string
  bounds?: Bounds | null
  images: { radar: Pic; radarBefore: Pic; optical: Pic; opticalBefore: Pic }
  parts: BasePart[]
  /* KESTREL_SPEC.md 5.7 (contract.site, K7): the country the site's point is in, the bases tripwire at this site, and its lead.
     Absent in bases/<id>.json from before K7. */
  country?: PlaceRef | null
  tripwires?: Tripwire[]
  lead?: string
  thumb?: string /* 300 by 200 once the imagery job has cut it, else its latest picture */
}
export type LiveMap = {
  generated: string
  theatres: Record<string, { center: LonLat | null; view: [LonLat, LonLat] | null; countries: string[] }>
  bases: MapBase[]
  fires: MapFire[]
  aircraft: MapAircraft[]
  squawks: MapAircraft[]
  ships: MapShip[]
  warnings: MapWarning[]
  incidents: MapIncident[]
  cities: { ll: LonLat; name: string; theatre: string }[]
  chokepoints: { ll: LonLat; name: string; theatre: string; id?: string; gfw?: boolean }[]
  seas?: { ll: LonLat; name: string }[]
  /* KESTREL_SPEC.md 5.8 (K7): ISO3 to 1, 2 or 3 for countries whose shown level is above Steady, present only once country
     levels are shown; ISO3 to poor or unknown; each theatre's core members */
  tint?: Record<string, 1 | 2 | 3>
  /* docs/ROLLUP_PLAN.md: 'outline' until country levels show skill, then 'fill' (absent in older files: fill) */
  tintStyle?: 'fill' | 'outline'
  sight?: Record<string, 'poor' | 'unknown'>
  outlines?: { id: string; members: string[] }[]
  airports?: MapAirport[]
  diversions?: MapDiversion[]
  darkShips?: MapDark[]
  loitering?: MapLoiter[]
}
/* forward_score.scorecard: one target's forward record. days: matured forecast days scored so far; need: days before the first
   interim report (FORWARD_DAYS); read: days before the full read (READ_DAYS; the planned harder test, which does not switch the model on today); final: that read is in */
export type Forward = {
  k: string
  name: string
  h?: number
  chain?: boolean
  first: string | null
  logged: number
  days: number
  need: number
  read?: number
  through: string
  ready: boolean
  pass: boolean
  final?: boolean
  bss?: number | null
  auc?: number | null
  auc_lo?: number | null
  shuffle_p?: number | null
  err?: string
}
/* contract.past_events (added November 2026): a past event, the tripwires watched there on its date and the ones that started in the
   week before, and each group's highest reading in that week (null where the 60-day strips do not reach) */
export type PastEvent = {
  date: string
  theatre: string
  site: string
  kind: string
  text: string
  window: number
  tripwires: { watched: number; started: { id: string; name: string }[] }
  groups: Partial<Record<Group, number | null>>
}
/* one rule on ROLLUP.md's test days, in percent of days; auc and shifted (the same chance a year earlier) run from 0.5 to 1 */
export type RuleTest = {
  watch: number
  critical: number
  passes: boolean
  auc: number
  shifted: number
  caught: number
  before: number
  calm: number
}
/* contract.chance_record, added 21 December 2026: the test and the forward count of the chance that sets every country's level */
export type LevelsChance = {
  lines: Record<Exclude<Level, 'Normal'>, number>
  limits: { watch: number; critical: number }
  test: RuleTest | null
  theatres: { highest: RuleTest | null; own: RuleTest | null }
  forward: {
    since: string
    days: number
    countries: number
    last: string | null
    through: string | null
    horizon: number
    judgedFrom: string
    levels: { level: Level; days: number; judged: number; followed: number; expected: number }[]
  } | null
}
export type CountryRecord = {
  rows: number
  days: number
  countries: number
  first: string | null
  last: string | null
  active: boolean
  shown: boolean
  before?: {
    through: string | null
    horizon: number
    levels: { level: Level; days: number; judged: number; followed: number }[]
  } | null /* K2b: how often each shown level came before an escalation week, counts only */
  chance?: LevelsChance | null
  check1: {
    made: string | null
    calm: number | null
    pass: boolean
    tests: { test: string; result: string; rule: string; pass: boolean }[]
  } | null
}
export type PlaceWire = {
  id: string
  name: string
  kind: 'country' | 'site'
  places: number
  firings: number
  watched: number
  followed: number
  tested: number
}
export type RecordFile = {
  generated: string
  forward: Forward[] | null
  model: { v: string; fitted: string; active: boolean; gates: Gates } | null
  health: {
    statuses: Record<string, number>
    errors: unknown[]
    unavailable: { n: string; w: string }[]
    updates: { s: string; e: string; l: string }[]
  }
  past?: PastEvent[]
  /* from K8 (section 8.10, contract.country_record and place_wires): the country reading's forward record in counts with check 1's
     result, and the tripwire record by place kind. Levels and escalation weeks stay out until the level is shown. */
  countries?: CountryRecord | null
  placeWires?: { made: string | null; window: number; rows: PlaceWire[] } | null
}

export const GROUPS = ['Logistics', 'Markets', 'People', 'News', 'Physical'] as const
export type Group = (typeof GROUPS)[number]
export const GROUP_HINT: Record<Group, string> = {
  Logistics: 'Contracts, tenders, trade. Moves months ahead, arrives late.',
  Markets: 'Defence stocks, oil, shipping, prediction markets. Moves days ahead.',
  People: 'Advisories, evacuations, sirens, flights cancelled. Days to hours.',
  News: 'Warning language and military-posture events. Hours to days.',
  Physical: 'Aircraft, ships, fires, sites, jamming. Hours.',
}

/* The app is served from the site root (/kestrel/). Every page the build writes (/kestrel/iran/, the 404 page) carries
   <base href> pointing there, so data, images and routes resolve from the root at any path. Without one (dev), the root is /. */
export const ROOT = document.querySelector('base') ? document.baseURI : new URL('/', location.href).href
const DATA = new URL('data/v1/', ROOT).href
async function get<T>(rel: string): Promise<T> {
  const r = await fetch(DATA + rel, { cache: 'no-cache' })
  if (!r.ok) throw new Error(`${rel}: HTTP ${r.status}`)
  return r.json()
}
/* a feed item or theatre row that is not whole (a date that is not a string, a row with no id) is left out on arrival, so one bad
   row cannot stop the parts of the page that read every row (the timeline, since-you-last-looked, the bell) */
const str = (x: unknown) => typeof x === 'string'
function wholeBrief(b: Brief): Brief {
  if (!b || typeof b !== 'object') throw new Error('brief.json: not an object')
  setPairs(b)
  return {
    ...b,
    theatres: (Array.isArray(b.theatres) ? b.theatres : []).filter(t => t && str(t.id) && str(t.name)),
    feed: (Array.isArray(b.feed) ? b.feed : []).filter(
      f => f && str(f.date) && str(f.kind) && str(f.theatre) && str(f.title) && f.to && typeof f.to === 'object',
    ),
  }
}
/* the brief the build wrote into the page (pages.py inline_brief, audit P8): the first paint needs no fetch; it counts as stale at
   once, so brief.json is still asked for right after and replaces it */
const inlined: Brief | undefined = (() => {
  try {
    const el = document.getElementById('ww-brief')
    return el?.textContent ? wholeBrief(JSON.parse(el.textContent)) : undefined
  } catch {
    return undefined
  }
})()
export const useBrief = () =>
  useQuery({
    queryKey: ['brief'],
    queryFn: () => get<Brief>('brief.json').then(wholeBrief),
    initialData: inlined,
    initialDataUpdatedAt: inlined ? 0 : undefined,
    refetchInterval: 10 * 60_000,
    refetchIntervalInBackground: true,
  })
const theatreQuery = (id: string) => ({ queryKey: ['theatre', id], queryFn: () => get<Theatre>(`theatres/${id}.json`) })
export const useTheatre = (id: string) => useQuery({ ...theatreQuery(id), enabled: !!id })
/* ask for a theatre's file as the pointer comes onto its row (or a finger goes down on it), so the dossier usually opens whole
   instead of in its loading shape (click-through audit); the query's own cache keeps it from being asked twice */
export function usePrefetchTheatre() {
  const qc = useQueryClient()
  return (id: string) => {
    void qc.prefetchQuery(theatreQuery(id))
    const c = countryOf(id)
    if (c) void qc.prefetchQuery(countryQuery(c))
  }
}
export const useSignals = (on = true) =>
  useQuery({ queryKey: ['signals'], queryFn: () => get<Signals>('signals/index.json'), enabled: on })
export const useLiveMap = (on = true) =>
  useQuery({
    queryKey: ['map'],
    queryFn: () => get<LiveMap>('map/live.json'),
    refetchInterval: 5 * 60_000, // a build lands about every 30 minutes; an open map shows it within five, and an unchanged file costs a 304
    enabled: on,
  })
/* a site's file (KESTREL_SPEC.md 7.4): site/<id>.json, and its old name bases/<id>.json when that is missing, until bases/ stops */
export const useBase = (id: string, on = true) =>
  useQuery({
    queryKey: ['base', id],
    queryFn: () => get<BaseFile>(`site/${id}.json`).catch(() => get<BaseFile>(`bases/${id}.json`)),
    enabled: on && !!id,
  })
export const useSite = useBase
/* a sea lane's file (KESTREL_SPEC.md 5.6, K8): its shores with their level and Now, the theatres that list it, its signals (transits
   or vessel-hours where it has a PortWatch chokepoint, UKMTO incidents inside it), its tripwires, the incidents of the last 90 days */
export type LaneSignal = {
  id: 'transits' | 'hours' | 'sea_incidents'
  label: string
  latest: number | null
  day: string | null
  src: string
  usual_share?: number | null
  /* a normal day's ships, and the years it is the average of (null: the best year in the record); lanes.normal */
  usual?: number
  usual_of?: string | null
  /* ships a day over the last 7 days, to week_to, who counted them, and what other sources count (lanes.flow) */
  week?: number
  week_to?: string
  by?: string
  also?: Counted[]
  window?: number
}
export type LaneFile = {
  generated: string
  id: string
  name: string
  box: { lat: [number, number]; lon: [number, number] } | null
  shores: (PlaceRef & { level: Level | null; now: NowTier | null })[]
  theatres: PlaceRef[]
  signals: LaneSignal[]
  tripwires: Tripwire[]
  /* id: the report's own, as in ships.json; absent in data from before December 2026, and for a row of the list with no number */
  incidents: { day: string; ll: LonLat; text: string; src: string; url: string; id?: string }[]
  lead: string
  /* where nobody counts its ships: the nearest lane where somebody does */
  nearest?: PlaceRef
  health?: PlaceHealth
  changes?: Change[]
  changesFrom?: string /* the oldest day read, while fewer than 7 days are kept */
}
export const useLane = (id: string, on = true) =>
  useQuery({ queryKey: ['lane', id], queryFn: () => get<LaneFile>(`lane/${id}.json`), enabled: on && !!id, retry: 1 })
/* UKMTO's reports on ships in the last 90 days, newest first, in its own words (shipreports.py). checked: the day its list last
   answered. approx: placed by the words of the report, because its position was wrong. */
export type ShipReport = {
  id: string
  n: number
  ll: LonLat
  day: string
  what: string
  attack: boolean
  where: string
  text: string
  url: string
  approx?: 1
  lane?: string
  theatre?: string
}
type ShipsFile = { generated: string; days: number; checked: string | null; reports: ShipReport[] }
export const useShips = (on = true) =>
  useQuery({ queryKey: ['ships'], queryFn: () => get<ShipsFile>('ships.json'), enabled: on, retry: 1 })
/* the lanes' shapes for the map (map/lanes.json): one feature per lane, its id the lane's */
export type LaneShapes = { generated: string; type: 'FeatureCollection'; features: GeoJSON.Feature[] }
export const useLaneShapes = (on = true) =>
  useQuery({ queryKey: ['lanes'], queryFn: () => get<LaneShapes>('map/lanes.json'), enabled: on, staleTime: Infinity })
export type SeriesFile = {
  generated: string
  id: string
  points: [string, number | null][]
  zHistory: [string, number | null][]
}
export const useSeries = (id: string, on = true) =>
  useQuery({
    queryKey: ['series', id],
    queryFn: () => get<SeriesFile>(`signals/series/${id}.json`),
    enabled: on && !!id,
    retry: 1,
  })
/* Added November 2026: the build-up wall's file, every theatre's five group histories over the last 60 days (contract.buildup) */
export type Buildup = {
  generated: string
  dates: string[]
  theatres: { id: string; name: string; region?: string; groups: Partial<Record<Group, (number | null)[]>> }[]
}
export const useBuildup = (on = true) =>
  useQuery({ queryKey: ['buildup'], queryFn: () => get<Buildup>('signals/buildup.json'), retry: 1, enabled: on })
/* every country's signals in one file (contract.country_signals); a run from before 22 December 2026 has none */
export const useCountrySignals = (on = true) =>
  useQuery({
    queryKey: ['signals-countries'],
    queryFn: () => get<CountrySignals>('signals/countries.json'),
    retry: 1,
    enabled: on,
  })
export const useRecord = (on = true) =>
  useQuery({ queryKey: ['record'], queryFn: () => get<RecordFile>('record.json'), enabled: on })

/* Country pages (countrydata.py, December 2026): every country on one list, and one file per country, from the lake's newest
   files. Advice and alerts are the authorities' own words; level is the advice on the US 1 to 4 scale, only to sort and mark. */
export type LakeSource = { stored: string | null; ok: boolean; why: string | null }
export type CountryRow = {
  id: string
  iso2: string
  name: string
  /* tripwires on (KESTREL_SPEC.md 5.3, K7); absent where none is watched */
  tw?: number
  /* the country's level and reading, only once country levels are shown (K2b) */
  level?: string | null
  score?: number | null
  continent: string
  theatres: string[]
  advice: number | null
  alerts: number
  /* VIEWS's expected deaths in state-based armed conflict this month; null when its file holds no row for the country */
  expected?: number | null
  /* how well Kestrel sees it, in one word (countrydata.overall), and the name the map's outlines carry (December 2026) */
  sees?: Sees
  map?: string | null
}
export type Sees = 'good' | 'fair' | 'poor' | 'unknown'
/* the outside forecast (December 2026): VIEWS's expected deaths by month from this month (months[0] is month), from data
   through `data`; UCDP's count of deaths in the candidate release's month; conflictforecast.org's chances (0 to 1) of an
   outbreak of armed conflict or of any violence within 3 and 12 months after `data`, null where it gives none; the Joint
   War Committee's listing for marine war risk (the country itself, waters off it, or both), null when not listed; and Crisis
   Group's CrisisWatch lists naming it in the newest issue and the one before (an issue is filed under the month its alerts
   look ahead to), null for a country CrisisWatch never listed; and IOM's displacement counts, each DTM operation's newest
   round (never added together: operations can overlap), null where IOM lists none. Each null when its file was not read */
export type Outlook = {
  views: {
    month: string
    expected: number
    year: number
    months: number[]
    run: string | null
    data: string | null
    url: string
  } | null
  ucdp: { month: string; deaths: number; version: string | null; url: string } | null
  cf: {
    data: string | null
    armed3: number | null
    armed12: number | null
    any3: number | null
    any12: number | null
    url: string
  } | null
  jwc: {
    ref: string
    issued: string | null
    country: boolean
    scope: string | null
    waters: string[]
    url: string
  } | null
  cw?: {
    issue: string
    entries: CrisisWatchEntry[]
    prev: { issue: string; entries: CrisisWatchEntry[] } | null
    url: string
  } | null
  dtm?: {
    rounds: {
      operation: string | null
      idps: number
      date: string
      round: number | null
      prev: { idps: number; date: string } | null
    }[]
    url: string
  } | null
  acled?: {
    month: string
    violence: number
    deaths: number
    civilians: number
    demonstrations: number
    usual: { violence: number; deaths: number; civilians: number; demonstrations: number } | null
    url: string
  } | null
}
export type CrisisWatchEntry = { entry: string; lists: ('alert' | 'deteriorated' | 'improved' | 'resolution')[] }
export type CountryIndex = { generated: string; countries: CountryRow[]; sources: Record<string, LakeSource> }
export type Advice = {
  gov: 'us' | 'uk' | 'ca' | 'de'
  who: string
  level: number | null
  says: string
  date: string | null
  url: string | null
  parts: string[]
}
export type OfficialAlert = {
  source: string
  kind: string
  level: string | null
  title: string
  date: string | null
  until?: string | null
  url: string
}
/* alerts.json: every open official alert once, with a point for the map. at 'event': the event's own point (GDACS, USGS);
   'country': the capital of the country it names (WHO, IODA). lines: a country's IODA outages, one per way of seeing them */
export type MapAlert = OfficialAlert & {
  /* its own number at its source, which no edit to its title changes: "usgs-us7000u7x6" (countrydata.alert_id) */
  id?: string
  ll: LonLat
  at: 'event' | 'country'
  countries: { id: string; name: string }[]
  lines: string[]
}
export type AlertsFile = { generated: string; alerts: MapAlert[]; sources: Record<string, LakeSource> }
export type Sight = { family: string; grade: 'good' | 'fair' | 'poor' | 'unknown'; says: string }
/* a per-country daily signal from the lake's whole-world files and, before the lake, each source's own archive
   (countrysignals.py, countrybackfill.py; December 2026): its newest value and day, its last 30 days as [day, value], the
   last year as weekly means [Monday, mean per day], the whole record as monthly means [YYYY-MM, mean per day], the first day
   on record and how many days are, and its usual (the median of the 90 days before the latest) once 14 are kept.
   unit 'percent' is a share; the rest are counts */
export type CountrySignal = {
  id: string
  label: string
  unit: string
  says: string
  source: string
  url: string
  points: [string, number][]
  weeks?: [string, number][]
  months?: [string, number][]
  day: string | null
  latest: number | null
  since?: string | null
  kept: number
  usual: number | null
  /* from K2 (contract.country_extras, the country reading's join rule, COUNTRY_LINES_PLAN.md): its role, which test result was
     read ('AF' or 'world'), the domain's reader name (null for sight only), today's z in the warning direction */
  role?: SignalRole
  test?: { pass: boolean | null; where: string } /* where 'always': context by rule (deaths) */
  group?: DomainGroup | null
  z?: number | null
  direction?: 'up' | 'down'
  /* the series has a score here (fresh, and not one value all through); a reading-role series that is not live is not in today's
     reading and is tagged "Not live here" */
  live?: boolean
  /* from K8 (countryreading.base): the usual of its 7-day means that z was read against, for the Signal page's SD bands */
  base?: { median: number; sd: number; n: number; how: string } | null
}
/* The usual a signal is shown against: the one its distance is read from, the median of a year; only one that is not scored has just that
   of its last 90 days. Two different usuals once stood on one page, 6.6% beside a reading of 6.4% that was "3.7 SD above its usual". */
export const usualOf = (s: Pick<CountrySignal, 'usual' | 'base'>) => s.base?.median ?? s.usual
/* KESTREL_SPEC.md section 5: the place fields, written by kestrel/contract.py (country_extras, place_tripwires, place_health)
   and countrynow.py. Every one may be absent in an older file; the page then shows the empty state (Absent). */
export type PlaceKind = 'country' | 'theatre' | 'lane' | 'site'
export type NowTier = Now
export type SignalRole = 'reading' | 'context' | 'sight'
export type DomainGroup = 'Logistics' | 'Markets' | 'People' | 'Physical' | 'News'
export type Domain = 'logistics' | 'financial' | 'behavioral' | 'geospatial' | 'information'
export const DOMAIN_GROUP: Record<Domain, DomainGroup> = {
  logistics: 'Logistics',
  financial: 'Markets',
  behavioral: 'People',
  geospatial: 'Physical',
  information: 'News',
}
/* the order a country's page lists its groups in (section 8.3) */
export type Membership = { theatre: string; name: string; role: 'core' | 'party' | 'neighbour'; provisional?: boolean }
export type DomainPart = { id: Domain; z: number; contrib: number; series: string[] }
export type Reading = {
  shown: boolean
  score: number | null
  level: Level | null
  lines: Lines | null
  pctl: number | null
  basis: '' | 'leading and lagging' | 'lagging only'
  domains: DomainPart[]
  missing: Domain[]
  trend: [string, number | null][]
  why?: string
  /* the level's source: the escalation chance (docs/ROLLUP.md, round 2) once country_weights.json says so */
  levelFrom?: 'reading' | 'chance'
  chance?: number | null
}
export type CountryNow = {
  tier: NowTier | null
  line: string | null
  by: 'rule' | 'hand'
  month: string | null
  basis: string
  theatre?: string
  as_of?: string
  counts: {
    deaths_state_12m: number
    deaths_state_3m: number
    acled_violence: number | null
    acled_usual: number | null
    ucdp_month: string | null
    acled_month: string | null
  }
}
export type PlaceRef = { kind: PlaceKind; id: string; name: string }
/* contract.place_tripwires (K6): a place's own tripwires; on null: not watched here. On a theatre (K9) place names the member,
   lane or site that set it off */
export type Tripwire = {
  id: string
  short: string
  name: string
  on: boolean | null
  date: string | null
  since?: string | null
  src: string | null
  tested: boolean
  says?: string
  record?: { episodes: number; hits: number | null; without: number | null }
  place?: PlaceRef
}
export type PlaceHealth = { checked: string; families: { id: string; day: string | null; late: boolean }[] }
/* What changed for a place (section 5.9, placechanges.py): one per place and kind in the last 7 days; text names the place first */
export type Change = {
  day: string
  place: PlaceRef
  what: 'level' | 'now' | 'tripwire' | 'advice' | 'alert'
  from: string | null
  to: string | null
  text: string
}
export type PlaceEvent = { date: string; kind?: string; text: string; theatre: string }
export type CountryFile = {
  generated: string
  id: string
  iso2: string
  iso3: string
  name: string
  continent: string
  capital: string | null
  ll: LonLat | null
  box: Bounds | null
  population: number
  neighbours: { id: string; name: string; level?: Level | null; score?: number | null; now?: NowTier | null }[]
  theatres: { id: string; name: string }[]
  advice: Advice[]
  alerts: OfficialAlert[]
  outlook?: Outlook
  sees: Sight[]
  signals?: CountrySignal[]
  sources: Record<string, LakeSource>
  /* the place fields (section 5.4): K1 members, health, lead, lanes, sites; K2 reading; K3 now; K6 tripwires and events */
  contract?: string
  members?: Membership[]
  health?: PlaceHealth
  lead?: string
  lanes?: PlaceRef[]
  sites?: PlaceRef[]
  reading?: Reading
  now?: CountryNow
  tripwires?: Tripwire[]
  events?: PlaceEvent[]
  changes?: Change[]
  changesFrom?: string /* the oldest day read, while fewer than 7 days are kept */
  /* attacks in each of the last 25 months, oldest first, the newest counted to monthsTo */
  months?: (number | null)[]
  monthsTo?: string
}
export const useCountries = (on = true) =>
  useQuery({ queryKey: ['countries'], queryFn: () => get<CountryIndex>('countries.json'), enabled: on, retry: 1 })
export const useAlerts = (on = true) =>
  useQuery({
    queryKey: ['alerts'],
    queryFn: () => get<AlertsFile>('alerts.json'),
    refetchInterval: 30 * 60_000,
    enabled: on,
    retry: 1,
  })
/* KESTREL_SPEC.md 5.2 (contract.places): every place once, with short keys. World, Places and search share the one copy. */
export type PlaceRow = {
  k: 'c' | 't' | 'l' | 's'
  id: string
  n: string
  /* a short form of a name too long for a table row; the full one stays the tooltip */
  s?: string
  a?: string[]
  c?: string
  in?: string[]
  r?: 'core' | 'party' | 'neighbour'
  lv?: Level | null
  sc?: number | null
  now?: NowTier | null
  tw?: number
  se?: Sees
  ll?: LonLat
  /* provisional or emerging: a theatre with no labelled history that is not yet confirmed */
  p?: 1
  /* emerging: opened by rule (theatrelife.py), not by hand */
  e?: 1
  /* a theatre's early warning, once its level comes from it */
  wn?: WarningRow
  /* the level is its country's (theatrelife.one_country) */
  lm?: 1
  /* a theatre: the country it shares its page with (app/pairs.ts) */
  co?: string
  /* the chance of escalation within 30 days the level comes from */
  ch?: number
  /* a theatre of several countries: how many of them stand at each level; it has none of its own */
  ml?: MemberLevels
}
export type PlacesFile = { generated: string; contract?: string; colour?: boolean; places: PlaceRow[] }
/* lower case with the accents taken off, for matching place names ("cote" finds Côte d'Ivoire) */
export const fold = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
export const PLACE_KIND: Record<PlaceRow['k'], PlaceKind> = { c: 'country', t: 'theatre', l: 'lane', s: 'site' }
/* poll: fetched again every 10 minutes, also in a background tab, as the brief is, for the notifier's followed places */
export const usePlaces = (on = true, poll = false) =>
  useQuery({
    queryKey: ['places'],
    queryFn: () => get<PlacesFile>('places.json'),
    enabled: on,
    retry: 1,
    staleTime: 10 * 60_000,
    refetchInterval: poll ? 10 * 60_000 : false,
    refetchIntervalInBackground: poll,
  })
const countryQuery = (id: string) => ({
  queryKey: ['country', id],
  queryFn: () => get<CountryFile>(`country/${id}.json`),
  retry: 1,
})
export const useCountry = (id: string, on = true) => useQuery({ ...countryQuery(id), enabled: on && !!id })
/* several countries' files, for a theatre that is read through its countries */
export const useCountryFiles = (ids: string[]) => useQueries({ queries: ids.map(countryQuery) })

/* Images and tiles sit at the site root: img/bases/…, basemap.pmtiles */
export const asset = (src: string) => new URL(src, ROOT).href

/* Base states as basewatch.py writes them */
export const BASE_STATE: Record<string, [string, string]> = {
  out: ['Far fewer bright objects than usual', 'var(--z3-text)'],
  in: ['Far more bright objects than usual', 'var(--z3-text)'],
  changed: ['One pass differed', 'var(--z2-text)'],
  normal: ['Usual on the latest pass', 'var(--fg3)'],
  optical: ['Optical images only', 'var(--fg3)'],
  nodata: ['No recent pass', 'var(--fg3)'],
}
export const baseState = (s: string) => BASE_STATE[s] || [s, 'var(--fg3)']

/* an aircraft in an emergency: flagged so by the source, or squawking hijack (7500), radio failure (7600) or emergency (7700) */
export const emergency = (a: MapAircraft) => a.emergency || ['7500', '7600', '7700'].includes(a.sq || '')
/* heat follows the fire score everywhere (map, lists, cards): orange from 70, faint orange from 40, grey below */
export const HEAT = { faint: 40, strong: 70 }
/* natural heat (a volcano) is drawn grey whatever its score: it is not a sign of anything people did */
export const NATURAL = new Set(['volc'])
export const heatColour = (score: number, cls?: string) =>
  cls && NATURAL.has(cls)
    ? 'var(--fg3)'
    : score >= HEAT.strong
      ? 'var(--z3)'
      : score >= HEAT.faint
        ? 'color-mix(in oklab, var(--z3) 45%, var(--fg3))'
        : 'var(--fg3)'

/* Words and colours (text colours: the level word and base state are read as text) */
export const LEVELS: Level[] = ['Normal', 'Watch', 'Elevated', 'Critical']
/* the level word's colour; Steady takes `steady` (grey by default, ink where the word sits in a sentence) */
export const levelVar = (l: string | null | undefined, steady = 'var(--fg3)') =>
  l === 'Critical' ? 'var(--crit)' : l === 'Elevated' ? 'var(--z3-text)' : l === 'Watch' ? 'var(--z2-text)' : steady
export const levelWord = (l: string) => (l === 'Normal' ? 'Steady' : l)
/* a theatre's level is its early warning, which has words of its own (warning.WORD) */
export const WARN_WORD: Record<WarnState, string> = {
  steady: 'Steady',
  watch: 'Watch',
  warning: 'Warning',
  flaring: 'Flaring up',
}
const WARN_LEVEL: Record<string, string> = { Normal: 'Steady', Elevated: 'Warning', Critical: 'Flaring up' }
export const warnWord = (l: string) => WARN_LEVEL[l] ?? l
/* a theatre's level in words, now or on a past day (the level was its countries' until brief.warningSince) */
export const theatreWord = (t: { level: Level | null; levelFrom?: string }) =>
  !t.level ? 'no level' : t.levelFrom === 'warning' ? warnWord(t.level) : levelWord(t.level)
export const dayWord = (l: string, day: string, since?: string | null) =>
  since && day >= since ? warnWord(l) : levelWord(l)
/* a warning's chance in words, or null where its state carries none */
export const warnChance = (w: Pick<WarningRow, 'state' | 'by' | 'p'> | null | undefined) =>
  w && w.by !== 'hit' && w.by !== 'few' && (w.state === 'watch' || w.state === 'warning') ? warnPct(w.p) : null
/* what the warning rests on, in a line: "The US attacks Iran, say betting markets" */
export function warnWhy(w: Pick<WarningRow, 'state' | 'by' | 'what'>): string | null {
  if (w.state === 'flaring') return 'Attacks have jumped'
  if (w.state === 'steady') return null
  if (w.by === 'few') return 'Attacks have jumped, but they are few'
  if (w.by === 'hit' && w.what) return `${w.what[0].toUpperCase()}${w.what.slice(1)} in the last four weeks`
  if (w.by === 'markets' && w.what) return `${w.what[0].toUpperCase()}${w.what.slice(1)}, from betting markets`
  return 'From the pattern of its recent attacks'
}
export const NOW_WORD: Record<Now, string> = { war: 'War', strikes: 'Strikes', tension: 'Tension' }
/* the 7-day change of a reading, signed, to a whole number; "0" when it held */
export const fmtChange = (d: number | null | undefined) =>
  d == null ? '–' : Math.round(d) === 0 ? '0' : (d > 0 ? '+' : '−') + Math.abs(Math.round(d))
/* "South Asia (India-Pakistan)" reads "South Asia" on the board, the map and in sentences */
export const short = (name: string) => name.replace(/\s*\(.*\)/, '')
/* a signal group's cell on the board: below 1 SD plain, then three steps of warmth */
export const groupTone = (z: number | null | undefined) =>
  z == null || z < 1 ? 'var(--z0)' : z < 2 ? 'var(--z1)' : z < 3 ? 'var(--z2)' : 'var(--z3)'
/* feed details written before the rename still say "Timing tell" */
export const feedDetail = (d: string) => d.replace(/^Timing tell/, 'Tripwire')
/* an official alert's hazard as a word beside its glyph (a hazard is told by shape and word, never colour), unless its title
   already starts with it ("Internet outage", "Drought across 4 countries") */
export const hazardWord = (f: FeedItem) =>
  f.kind === 'alert' && f.hazard && !f.title.toLowerCase().startsWith(f.hazard)
    ? f.hazard[0].toUpperCase() + f.hazard.slice(1)
    : ''
export const zColor = (z: number | null | undefined) =>
  z == null
    ? 'transparent'
    : Math.abs(z) >= 3
      ? 'var(--z3)'
      : Math.abs(z) >= 2
        ? 'var(--z2)'
        : Math.abs(z) >= 1
          ? 'color-mix(in oklab, var(--z2) 38%, transparent)'
          : 'color-mix(in oklab, var(--fg3) 22%, transparent)'
/* the 0 to 100 reading as a whole number; just under a line it stays under it (49.6 reads 49, 89.7 reads 89), so a number never reads as reaching a line it has not */
export const wholeScore = (s: number) =>
  s < 50 ? Math.min(49, Math.round(s)) : s < 90 ? Math.min(89, Math.round(s)) : Math.round(s)
/* the same rule against a theatre's own lines: a line prints as the whole number at or above it (66.4 prints 67), a reading under a
   line prints below that number and a reading at or past it prints at least that number, so the two always compare as they should */
export const lineWhole = (l: number) => Math.ceil(l - 1e-9)
export function wholeAt(s: number, lines: number[]): number {
  let r = Math.round(s)
  for (const l of lines) r = s < l ? Math.min(r, lineWhole(l) - 1) : Math.max(r, lineWhole(l))
  return r
}
/* a reading to one decimal that never rounds up onto a step it has not reached (1.99 prints 1.9, not 2.0), so the number agrees
   with the colour the steps at 1, 2 and 3 give it (groupTone) */
export const stepFixed = (z: number) => {
  const r = Math.round(z * 10) / 10
  for (const k of [1, 2, 3]) if (z < k && r >= k) return (k - 0.1).toFixed(1)
  return r.toFixed(1)
}
export const fmtZ = (z: number | null | undefined) => (z == null ? 'n/a' : signed(z))
export const parseGen = (g: string) => new Date(g.replace(' UTC', 'Z').replace(' ', 'T'))
export const shortDate = (d: string) => {
  const x = new Date(d + (d.length === 7 ? '-01' : '') + 'T00:00Z')
  return x
    .toLocaleDateString('en-GB', { day: d.length === 7 ? undefined : 'numeric', month: 'short', timeZone: 'UTC' })
    .replace('Sept', 'Sep')
}
/* a day, with its year when that is not this year (a drought GDACS has followed since last December) */
export const dayYear = (d: string) =>
  shortDate(d) + (d.slice(0, 4) === String(new Date().getUTCFullYear()) ? '' : ` ${d.slice(0, 4)}`)
export const daysBetween = (now: Date, d: string) =>
  Math.round((now.getTime() - new Date(d.slice(0, 10) + 'T12:00Z').getTime()) / 864e5)
export const ago = (now: Date, d: string) => {
  const n = daysBetween(now, d)
  return n <= 0 ? 'Today' : n === 1 ? 'Yesterday' : n < 7 ? `${n} days ago` : shortDate(d.slice(0, 10))
}

/* Tripwires by their short names (the feed and the prototype's), falling back to the name the data carries */
const WIRE: Record<string, string> = {
  departure: 'Embassy drawdown',
  leave: 'Advisories raised',
  airlines: 'Airliners thin out',
  tankers: 'Tankers forward',
  airspace: 'Airspace closed',
  sea: 'Sea firing warnings',
  wave: 'Strike waves',
  bases: 'Bases emptying',
  diverted: 'Flights diverted',
  bizjets: 'Bizjets fly out',
  dark: 'Ships go dark',
  civil: 'Civil defence',
}
export const wireName = (x: { id: string; name: string; short?: string }) => x.short || WIRE[x.id] || x.name
/* the twelve tripwires as the brief already knows them (which are lit, from tellsLit), drawn while a theatre's own file is on its way,
   so a panel arrives in its final shape (click-through audit) */
export const briefTells = (lit: string[] = []): Tell[] =>
  Object.keys(WIRE).map(id => ({
    id,
    name: WIRE[id],
    on: lit.includes(id),
    date: null,
    says: '',
    cases: '',
    record: null,
  }))
/* a situation figure's label: its short label, else the label without its trailing source in brackets and without the name of the box
   of sea it is counted in ("…, blacksea waters"), which the page's own name says better (never cut) */
export const figName = (c: { label: string; short?: string }) =>
  c.short || c.label.replace(/\s*\([^)]*\)\s*$/, '').replace(/, [a-z]+ waters$/, '')
const NUM = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve']
export const countWord = (n: number) => NUM[n] ?? String(n)

/* the chance of escalation as the app prints it beside a level: 14%, 6.2% */
export const chanceWord = (p: number) => `${p < 0.1 ? (100 * p).toFixed(1) : Math.round(100 * p)}%`
/* a warning's chance, to a whole number: its record is not fine enough for more */
export const warnPct = (p: number) => (p < 0.01 ? 'under 1%' : `${Math.round(100 * p)}%`)
/* the highest level any of a theatre's countries stands at, for sorting; null when all are steady */
export const membersTop = (m?: MemberLevels | null): Exclude<Level, 'Normal'> | null =>
  !m ? null : m.Critical ? 'Critical' : m.Elevated ? 'Elevated' : m.Watch ? 'Watch' : null
/* "2 of 6 Critical": what a theatre of several countries shows where a level would be */
export function membersSay(m?: MemberLevels | null): string | null {
  const top = membersTop(m)
  if (!m) return null
  if (!top) return m.n === 2 ? 'both steady' : `all ${m.n} steady`
  const k = m[top]!
  return `${k === m.n ? (k === 2 ? 'both' : `all ${k}`) : `${k} of ${m.n}`} ${top}`
}
/* how high a theatre sorts: by its level, or by its countries' highest when it has none */
export const levelRank = (t: { level: Level | null; memberLevels?: MemberLevels | null }) =>
  LEVELS.indexOf(t.level ?? membersTop(t.memberLevels) ?? 'Normal')
/* its level in words for a screen reader and the side lists: "Critical, 14% chance", "2 of 6 countries Critical" */
/* the board's order: the highest level first, then the highest chance. A theatre of several countries follows the one-country
   theatres at its highest member's level, since it has no chance of its own; then the readings decide */
export const byLevel = (a: BriefTheatre, b: BriefTheatre) =>
  levelRank(b) - levelRank(a) ||
  (b.warning?.p ?? b.rollup ?? 0) - (a.warning?.p ?? a.rollup ?? 0) ||
  (b.score ?? -1) - (a.score ?? -1)
/* every theatre for the board: the watched ones, and the newer ones, which have a warning and no signals of their own */
export const boardTheatres = (b: Brief): BriefTheatre[] => [
  ...b.theatres,
  ...(b.newer ?? []).map((n): BriefTheatre => ({
    ...n,
    newer: true,
    warning: {
      ...n.warning,
      what:
        (n.warning.by === 'markets' ? n.warning.markets[0]?.what : n.warning.by === 'hit' && n.warning.hit?.what) ||
        null,
    },
    score: null,
    standingRisk: null,
    tellsOn: 0,
    tellsTotal: 0,
    strong: 0,
    context: null,
    contextChecked: null,
    spillover: false,
    parents: [],
    groups: { Logistics: null, Markets: null, People: null, News: null, Physical: null },
  })),
]
export const levelSay = (t: Pick<BriefTheatre, 'level' | 'levelFrom' | 'rollup' | 'memberLevels' | 'warning'>) =>
  t.levelFrom === 'warning' && t.warning
    ? `${WARN_WORD[t.warning.state]}${warnChance(t.warning) ? `, ${warnChance(t.warning)} chance` : ''}`
    : t.level
      ? `${levelWord(t.level)}${t.levelFrom === 'chance' && t.rollup != null ? `, ${chanceWord(t.rollup)} chance` : ''}`
      : (membersSay(t.memberLevels)?.replace(/^(\d+ of \d+|all \d+|both)/, '$1 countries') ?? 'no level')

/* the warning in a sentence, for the theatre's summary */
export function warningSay(w: Warning): string {
  const top = w.markets[0],
    p = warnPct(w.p)
  if (w.state === 'flaring')
    return `It is flaring up: attacks jumped in the week of ${shortDate(w.attacks?.jump ?? '')}, to at least three times their usual.`
  if (w.state === 'steady' && w.attacks?.jump)
    return `Attacks jumped in the week of ${shortDate(w.attacks.jump)}, and nothing points to a new attack in the next four weeks.`
  if (w.state === 'steady')
    return 'Neither betting markets nor the count of attacks points to worse in the next four weeks.'
  if (w.by === 'few' && w.attacks)
    return `Attacks jumped in the week of ${shortDate(w.attacks.jump ?? '')}, but they are few: ${w.attacks.last4} in four weeks. That keeps it on Watch.`
  if (w.by === 'hit' && w.hit)
    return `${w.hit.what[0].toUpperCase()}${w.hit.what.slice(1)} around ${shortDate(w.hit.day)}. That keeps it on Watch for four weeks, though neither sign points to more.`
  const what =
    w.by === 'markets' && top
      ? `betting markets put a ${p} chance on this in the next four weeks: ${top.what}`
      : `its recent attacks look like past run-ups, with a ${p} chance of a jump in the next four weeks`
  return w.state === 'warning'
    ? `A warning is on: ${what}.`
    : `${what[0].toUpperCase()}${what.slice(1)}. That is enough for Watch.`
}

/* The theatre's summary, from its data. The line of 50 is named only while the model is off and the reading is under it
   (then it sets the level); a reading under 50 never prints as 50 (wholeScore). Otherwise the sentence gives the reading alone. */
export function summary(t: Theatre, modelActive: boolean): string {
  const s = t.score
  let a: string
  if (t.warning)
    a = `${warningSay(t.warning)}${s == null ? '' : ` Today's signals read ${wholeScore(s)} of 100 against their usual.`}`
  else if (t.levelFrom === 'chance' && t.rollup != null)
    a = `A serious escalation within 30 days has a ${chanceWord(t.rollup)} chance here, which sets the level.${s == null ? '' : ` Today's signals read ${wholeScore(s)} of 100 against their usual.`}`
  else if (t.levelFrom === 'members')
    a = `${t.name} covers several countries, so each has its own level and the theatre has none.${s == null ? '' : ` Today's signals read ${wholeScore(s)} of 100 against their usual.`}`
  else if (s == null) a = 'There is no signals number for this theatre today.'
  else if (!modelActive && s < 50) {
    const gap = 50 - wholeScore(s)
    a = `Its signals stand at ${wholeScore(s)} of 100, ${gap < 10 ? `${gap} ${gap === 1 ? 'point' : 'points'} below Watch` : 'far below Watch'}.`
  } else a = `Its signals stand at ${wholeScore(s)} of 100.`
  const on = t.tells.filter(x => x.on)
  const b = on.length
    ? ` ${countWord(on.length)} ${on.length === 1 ? 'tripwire' : 'tripwires'} fired this week: ${on.map(x => wireName(x).toLowerCase()).join(', ')}.`
    : ' No tripwire has fired this week.'
  const top = GROUPS.map(g => [g, t.groups[g]?.z ?? 0] as const).sort((x, y) => y[1] - x[1])[0]
  const c = top && top[1] >= 2 ? ` Most of the pressure is in ${top[0]}.` : ''
  return a + b + c
}

/* Routes are real paths under the root (src/app/address.ts holds the rules and their tests); these read the root and the address */
export const routePath = (r: Route) => pathFor(onePlace(r), location.pathname.slice(new URL(ROOT).pathname.length))
export const routeHref = (r: Route) => new URL(routePath(r), ROOT).href
export function currentRoute(): Route {
  const root = new URL(ROOT).pathname,
    path = location.pathname
  /* the query too: Places' filters and the Signals place filter live there */
  const r = parsePath((path.startsWith(root) ? path.slice(root.length) : '') + location.search)
  /* a glossary term is the page's anchor: /kestrel/guide/#sd */
  if (r.v === 'glossary' && /^#[A-Za-z]+$/.test(location.hash)) return { v: 'glossary', term: location.hash.slice(1) }
  return r
}
/* old hash links are read only where they lived: the root (the old page) and /next/ (the preview); elsewhere a hash is an anchor */
export const hashIsLegacy = () => {
  const root = new URL(ROOT).pathname
  return isLegacyPath(location.pathname.startsWith(root) ? location.pathname.slice(root.length) : '')
}

export const gatesPassed = (g: Gates) =>
  [g.auc_lo_above_half, g.bss_positive, g.beats_shuffled].filter(x => x === true).length
/* The model's three checks (record.tsx lists them) in one plain sentence, from brief.model.gates: which it has passed and which not */
export function gatesSentence(g: Gates | null, active: boolean): string {
  if (!g) return active ? 'It sets the level.' : 'Its checks have not been run yet, so it does not set the level.'
  /* a check whose result is not a true or false in this data has not been run: said as such, never counted as passed or failed */
  const checks: [boolean | undefined, string][] = [
    [g.auc_lo_above_half, 'ranks past theatre-days better than a coin flip'],
    [g.bss_positive, "beats each theatre's usual rate"],
    [g.beats_shuffled, 'beats the same signals with their timing shuffled'],
  ]
  const known = checks.filter(c => typeof c[0] === 'boolean'),
    notRun = checks.length - known.length
  const yes = known.filter(c => c[0]).map(c => c[1]),
    no = known.filter(c => !c[0]).map(c => c[1])
  const list = (a: string[]) => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1])
  const passed = !known.length
    ? 'None of its three checks has been run in this data'
    : !no.length
      ? notRun
        ? `It ${list(yes)}`
        : `It passes all three of its checks: it ${list(yes)}`
      : !yes.length
        ? `It has not shown that it ${list(no)}`
        : `It ${list(yes)}, but it has not shown that it ${list(no)}`
  const rest = notRun ? `; ${notRun === 1 ? 'one check has' : `${notRun} checks have`} not been run` : ''
  return active
    ? `${passed}${rest}. It sets the level.`
    : `${passed}${rest}, so it stays here and does not set the level.`
}
