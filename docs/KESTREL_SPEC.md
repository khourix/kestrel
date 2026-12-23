# Kestrel: implementation spec

Written on 19 December 2026, after Anthony approved the Kestrel proposal (the "Kestrel app design" page, 19 December). The
proposal said what the new app is. This spec says how to build it: every file, data shape, address, component, page, test
and pull request, in order. It is written for the builder. Where it says **must**, do exactly that; where it says
**should**, do it unless a reason is written in the PR; where it gives a number, use that number.

Three method plans go with it and are fixed before any result is read:

- `COUNTRY_LINES_PLAN.md`: which country signals join a country's reading, its weights and lines, and the calm-day gate.
- `COUNTRY_NOW_PLAN.md`: the written rule for a country's Now word, and when the hand word wins.
- `TRIPWIRES_BY_PLACE_PLAN.md`: which place each tripwire belongs to, and how a theatre rolls them up.

Read DESIGN.md and NAMING.md first. This spec changes NAMING.md (section 3) and adds to DESIGN.md (section 2); everything
else in DESIGN.md still holds.

## Contents

1. What changes and what stays
2. Design rules
3. Words
4. Places and addresses
5. Data contract
6. Engine work
7. App architecture
8. Pages
9. The map
10. Phone and tablet
11. Brand
12. Voice and copy
13. Accessibility
14. Performance
15. Tests
16. Pull requests, in order
17. Improvements made while writing this spec
18. Decisions left for Anthony

## 1. What changes and what stays

**Changes.**

- Countries become the unit. Every one of the 250 countries gets a page with a reading and a level (once their gate
  passes), a Now word, its own tripwires, its signals against its own usual, and how well the app sees it. A theatre becomes a named group of countries
  (core, party, neighbour) with its lanes and sites.
- Two new kinds of place: sea lanes (16, from `theatres.json`) and sites (from `bases.json` and SITES.md, today's "bases").
- One page shape for every place: the way back, the name and what is happening there, a row of sections, cards.
- A Places index replaces the country list, and search reads one index of every place.
- The map tints each country by its own level, hatches where the app sees little, and draws theatre outlines as a layer.
- The name becomes Kestrel, with a new mark, at the end of the rollout (section 16, step 2).

**Stays.**

- The engine (`engine.py` v7): z scores, redundancy groups, OWA, the Mazziotta-Pareto index, the calm-world lines. Countries
  use the same code (`COUNTRY_LINES_PLAN.md`).
- The rules in DESIGN.md: two themes, tokens, three faces, one screen per page on a laptop, colour only for data, nothing
  moves under the pointer.
- The 0 to 100 reading stays grey at every value until it passes a test of skill (section 16, step 3).
- The forward records, their hash chains and the rule that nobody edits them by hand.
- Theatre pages keep today's reading and model until Anthony signs off phase 5b (PER_COUNTRY.md, about 16 January 2027).
- Every address that works today keeps working (section 4.5).
- The repos, the Python package `kestrel/`, the data contract's schema id `kestrel/v1`, the `warwatch-bot` account, the
  lake's names, the BigQuery budget named `kestrel`, and the localStorage keys. None of these is reader text.

## 2. Design rules

The settled rules at the top of DESIGN.md come first. Kestrel adds four, which go into DESIGN.md as a new section "Places"
in the first app PR (K6):

1. **Name the place first.** Every lead sentence, share card, tooltip and notification starts with the place's name.
2. **Compare with its own usual.** A number is shown beside the place's own usual, never beside another place's. A country's
   reading is how far its signals sit from its own history, so two countries' readings are not ranked against each other in
   words ("higher than"), only listed.
3. **Say what isn't seen.** Where a domain has no live signal, the page says so in words and the map hatches it. Silence is
   never shown as calm.
4. **Colour must be earned.** A level gets its colour only after its gate passed (countries: the calm-day check in
   `COUNTRY_LINES_PLAN.md`). Until then a country shows its signals and build-up strips, but no reading, no lines and no
   level, and the head says "Reading not yet switched on". A place with too few live kinds of signal to read says "Not enough
   to read" instead, gate or no gate. A number whose lines are visible is a level in all but name.

## 3. Words

NAMING.md becomes version 2 in K10, the rename PR. Until then the app keeps every word in today's table, and the rows below
marked "now" are added in K6 because the new pages need them.

| Thing | Say | Not | When |
|---|---|---|---|
| The app | Kestrel | WarWatch, Kestrel Watch | K10 |
| Any country, theatre, sea lane or site | place | area, location | now |
| The index of every place | Places | Countries, Directory | now |
| A named group of countries watched together | theatre | region, zone | stays |
| A country a theatre is about | core member | primary | now |
| A country with forces in a theatre's fight | party | actor, belligerent | now |
| A country next door that feels a theatre's fight | neighbour | spillover (the data keeps `spillover`) | now |
| A strait, canal or sea that ships cross | sea lane | lane alone in headings, chokepoint | now |
| A base, port, plant or dam the satellites watch | site | base (except a military base by name) | now |
| How well the app sees a place | sight ("How well Kestrel sees here") | coverage, data quality | now |
| The reader's own list of places | watchlist | favourites, follows | later |
| A signal whose test has not run | not yet tested | untested, experimental | now |
| A signal shown but not in the reading | context number | ignored, excluded | stays |
| The 0 to 100 number | reading | score, index | stays |
| A fixed yes or no rule | tripwire | tell, trigger | stays |
| The record of past calls | Record | Track record | stays |

Code identifiers may keep `base`, `tell`, `spillover` and `score`. The rule is about what a reader sees.

## 4. Places and addresses

### 4.1 Kinds of place

| Kind | Id | How many | Has a reading | Has a level | Has Now | Has tripwires |
|---|---|---|---|---|---|---|
| Country | ISO3, lower case (`irq`) | 250 (`countries.csv`) | yes, when 2 domains are live | after its gate | yes | country ones |
| Theatre | today's id (`iran`, `gulf`) | 17, plus 8 provisional | yes (today's) | yes | hand word | rolled up |
| Sea lane | `theatres.json` lane id (`hormuz`, `red_sea`) | 16 | no (section 18) | no | no | sea, dark |
| Site | `bases.json` id (`al_udeid`) | 155 today (`bases.json`), plus tier 2 as SITES.md adds it | no | no | no | bases |

A watchlist (later) is a list of places, not a place.

### 4.2 Navigation

Laptop rail and tablet bar, in this order: **World, Places, Signals, Ground, Record, Guide**. `NAV` in `web/src/app/App.tsx`
gains `['places', 'Places', MapPin]` after World. On a phone the bottom bar holds World, Places, Signals, Ground and More;
More opens a sheet with Record, Guide and Settings (section 10).

### 4.3 Addresses

All addresses are paths under the site root, as today. The root is `/kestrel/` until the domain moves (section 11.5),
then `/`. The builder never writes the root by hand: `brand.SITE` (today `share.SITE`, moved in K1) and the `<base>` that
`pages.py` writes set it.

| Address | Opens | Route (`address.ts`) | New |
|---|---|---|---|
| `/` | World | `{ v: 'brief' }` | |
| `/places/` | Places, every kind | `{ v: 'places' }` | yes |
| `/places/?kind=country&cont=AF&level=watch` | Places, filtered | `{ v: 'places', q }` | yes |
| `/country/` | Places filtered to countries; the address bar becomes `/places/?kind=country` | `{ v: 'places', q: { kind: 'country' } }` | changed |
| `/country/<iso3>/` | Country, from its top | `{ v: 'country', id, tab: 'now' }` | changed |
| `/country/<iso3>/<tab>/` | the same page opened at a section: `signals`, `ground` (Places), `history` or `context` (Advice) | `{ v: 'country', id, tab }` | yes |
| `/<theatre>/` and `/<theatre>/<tab>/` | Theatre, as today (`now`, `ground`, `signals`, `history`) | `{ v: 'theatre', id, tab }` | |
| `/lane/<id>/` | Sea lane | `{ v: 'lane', id }` | yes |
| `/site/<id>/` | Site | `{ v: 'site', id }` | yes |
| `/base/<id>/` | Site; the address bar becomes `/site/<id>/` | `{ v: 'site', id }` | changed |
| `/signal/<id>/` | Signal; theatre ids as today (`firms_iran`), country ids `<family>.<iso3>` (`fires.irq`), lane ids `<family>.<lane>` | `{ v: 'signal', id }` | changed |
| `/signals/` and `/signals/<theatre>/` | Signals, as today | `{ v: 'signals', th }` | |
| `/signals/?place=irq&group=news` | Signals filtered to a place and a group | `{ v: 'signals', place, group }` | yes |
| `/ground/`, `/record/`, `/guide/`, `/map/`, `/wall/` | as today; from 22 December 2026 `/map/` is World's map over the whole window, and anything after one of these names is Not found | | |
| `/<theatre>/?wire=<id>`, `/signals/?show=strong`, `/places/?sort=-name`, `/record/?tab=wires`, `/ground/?show=changed`, `/site/<id>/?tab=history` | that page at that tripwire, list, order or tab | the route's `wire`, `show`, `q.sort`, `tab` | 22 December 2026 |
| `/?mark=<kind>:<name>`, and after a place's address, `/iran/?mark=ship:ukmto-2026-261` | the page of a mark of the globe, on World or on that place. The kinds are `ship`, `air`, `navy`, `heat`, `alert`, `airport`, `sea`, `flight`, `dark` and `loiter`; `web/src/data/marks.ts` gives the names. One that is no longer there opens the page under it and says so | `{ v: 'mark', id, over }` | 23 December 2026 |
| `/?list=ships`, `sites`, `tripwires`, `signals` or `health`; `/?list=ships&at=56.4,25.3&km=180` | one of World's lists, or only what lies within that many km of a point | `{ v: 'list', list, at, km, over }` | 23 December 2026 |
| `/<theatre>/?view=full`, and the same after a country, a site or a sea lane, at any of its sections | that place's full briefing, over all of World | the route's `full` | 23 December 2026 |
| `/?d=2026-12-19`, `/<theatre>/?d=2026-12-19` | World or a theatre on a day of the last 30 | the app's `day` | |
| `/watchlist/` | Watchlist (later) | `{ v: 'watchlist' }` | later |

Ids: a country is its ISO3 code in lower case; a lane and a site keep their data ids; a signal id for a place is the family,
a dot, and the place id. A dot never appears in a theatre signal id today, so the two cannot collide. `parsePath` must
reject an id that does not match `^[a-z]{3}$` for countries and `^[a-z0-9_]+$` for lanes and sites, and return
`notfound` with the kind.

### 4.4 `address.ts` changes

- `Route` gains `{ v: 'places'; q?: PlacesQuery }`, `{ v: 'lane'; id: string }`, `{ v: 'site'; id: string }`,
  `{ v: 'watchlist' }` (behind a flag until step 4). `country` becomes `{ v: 'country'; id: string; tab?: string }` (the
  list without an id is now `places`). `signals` gains `place?: string; group?: string`. `{ v: 'base' }` is removed:
  `parsePath` maps `base/<id>` to `site`. `notfound.kind` gains `'country' | 'lane' | 'site'`.
- `PlacesQuery = { kind?: PlaceKind; cont?: string; level?: 'watch' | 'elevated' | 'critical'; now?: NowTier; sees?: 'poor'; q?: string }`,
  read from and written to the query string with `URLSearchParams`, in that key order, leaving out empty keys.
- `VIEWS` gains `places`, `lane`, `site`, `watchlist`. A theatre id may never equal one of them; `test_theatres.py` gains a
  check.
- `pathFor` writes `country/<id>/` for a country and `country/<id>/<tab>/` for a section of it, `lane/<id>/`, `site/<id>/`,
  `places/?…`.
- `tests/address.test.ts` gains every row of the table in 4.3 both ways (parse, then write, then parse again gives the same
  route), the three old forms in 4.5, and five bad ids (`/country/iraq/`, `/country/ir/`, `/lane/Red Sea/`, `/site/../x/`,
  `/signal/fires.zz9/`).

### 4.5 Old addresses

Every address in today's sitemap must open the same thing after every PR. The app swaps the address bar with
`replaceState` (never a new history step) for: `/base/<id>/` to `/site/<id>/`, `/country/` to `/places/?kind=country`, and
`/glossary/` to `/guide/` (as today). The hash links `legacyHash` reads stay. After the domain moves, GitHub's redirect from
`khourix.github.io/kestrel/<path>` to the domain carries the path; K11 checks ten addresses by hand once it is live and
writes the result in the PR.

## 5. Data contract

### 5.1 Rules

- Every change is additive inside `data/v1/`. A field the app reads may be absent; the app must show the right empty state
  (section 7.5), never crash.
- Python writes every new field in `kestrel/contract.py` (or a module it calls). The TypeScript types go in
  `web/src/data/data.ts`, beside the ones they extend, each with a comment naming its writer.
- Every file gains `"contract": "1.x"` beside `generated`; this spec's changes make it `1.1`, and the World
  page's fields (section 5.11) `1.2`. The app logs, once, a console
  info line (not an error) when it reads a newer minor version than it knows.
- JSON Schemas for the new files go in `kestrel/schema/` (`places.schema.json`, `country.schema.json`,
  `lane.schema.json`, `site.schema.json`). `test_contract.py` (new) validates the demo render's files against them with a
  small standard-library checker (types, required keys, enums), so the live build needs no new package.
- Names inside JSON stay short where the file is large (`places.json`), and full words elsewhere.

### 5.2 `data/v1/places.json` (new)

Every place, for Places, search and the map. Written by `contract.places()`.

```ts
export type PlaceKind = 'country' | 'theatre' | 'lane' | 'site'
export type NowTier = 'war' | 'strikes' | 'tension'
export type PlacesFile = {
  generated: string
  contract: string
  places: PlaceRow[]
}
export type PlaceRow = {
  k: 'c' | 't' | 'l' | 's'       // kind
  id: string                     // iso3 lower case, theatre id, lane id or site id
  n: string                      // name as the page heads it
  a?: string[]                   // other names for search (countries.csv `aliases`)
  c?: string                     // continent, countries only (AF, AN, AS, EU, NA, OC, SA)
  in?: string[]                  // theatres it belongs to (country: any role; lane: theatres listing it; site: its theatre)
  r?: 'core' | 'party' | 'neighbour'   // a country's strongest role across its theatres
  lv?: Level | null              // level when switched on, else absent
  sc?: number | null             // reading, rounded to a whole number, when switched on, else absent
  now?: NowTier | null
  tw?: number                    // tripwires on now
  se?: Sees                      // sight, one word
  ll?: LonLat                    // a point for the search preview and the map label
  p?: 1                          // provisional theatre
  co?: string                    // a theatre that shares its page with its own country: that country's id (theatres.pairs)
}
```

Budget: 30 KB gzipped. Sort order in the file: theatres, countries, lanes, sites, each by name.

### 5.3 `data/v1/countries.json` (changed)

`CountryRow` gains `level?: Level | null` and `score?: number | null` (both only when the reading is shown),
`now?: NowTier | null`, `tw?: number` and `role?: 'core' | 'party' | 'neighbour'`. Places reads `places.json`; `countries.json` stays for anything that reads it today and
for the share cards.

### 5.4 `data/v1/country/<iso3>.json` (changed)

`CountryFile` gains the fields below. `contract.country_file()` (moved from `countrydata.write` so the contract owns the
shape) writes them.

```ts
export type Domain = 'logistics' | 'financial' | 'behavioral' | 'geospatial' | 'information'   // config.DOMAINS
export type Membership = { theatre: string; name: string; role: 'core' | 'party' | 'neighbour'; provisional?: boolean }
export type DomainPart = { id: Domain; z: number; contrib: number; series: string[] }
export type Reading = {
  shown: boolean                 // false until the country gate passes (COUNTRY_LINES_PLAN.md): then the app shows no
                                 // score, lines or level, and the contract leaves them out of places.json and map/live.json
  score: number | null           // 0 to 100, one decimal; grey everywhere
  level: Level | null            // 'Normal' reads Steady; null when not enough to read; unused while shown is false
  lines: { watch: number; elevated: number; critical: number } | null
  pctl: number | null
  basis: '' | 'leading and lagging' | 'lagging only'
  domains: DomainPart[]          // live domains, strongest first
  missing: Domain[]              // domains with no live signal here
  trend: [string, number | null][]   // the last 30 days, oldest first, rebuilt as contract.trend does for theatres
  why?: string                   // set when score is null: "Not enough to read: only the news is watched here."
}
export type CountryNow = {
  tier: NowTier | null
  line: string | null            // the hand line, or the rule's: "UCDP counted 1,240 deaths in state-based fighting in 12 months"
  by: 'rule' | 'hand'
  month: string | null           // YYYY-MM: UCDP's month the counts run to, or the month a hand word was set
  basis: '' | 'war' | 'strikes_ucdp' | 'strikes_acled' | 'tension_ucdp' | 'tension_theatre' | 'hand' | 'hand_theatre' | 'theatre_member'
                                 // the part of the rule or the hand that gave the word; '' when there is none or it is withheld
                                 // 'theatre_member': the word of the theatre it shares its page with, from another core member
  theatre?: string               // with basis 'hand_theatre' or 'theatre_member': the theatre whose word it takes
  as_of?: string                 // YYYY-MM when UCDP's newest month is more than two months before today's
  counts: { deaths_state_12m: number; deaths_state_3m: number; acled_violence: number | null; acled_usual: number | null;
            ucdp_month: string | null; acled_month: string | null }   // each count runs to its own newest month
}
export type Tripwire = {
  id: string                     // tells.TELLS id
  short: string                  // tells.SHORT
  name: string
  on: boolean | null             // null: not watched here
  date: string | null            // newest day it fired in the window
  src: string | null             // the series that fired
  tested: boolean                // false for catalog.NOT_TESTED
  record?: { episodes: number; hits: number | null; without: number | null }   // this place's own replay
  place?: PlaceRef               // on a theatre: the member, lane or site that set it off
}
export type PlaceRef = { kind: PlaceKind; id: string; name: string }
export type Health = {
  checked: string                // the run's time
  families: { id: string; day: string | null; late: boolean }[]   // late: newer data expected (its usual delay + 2 days)
}
// CountryFile additions:
//   contract, members: Membership[], reading: Reading, now: CountryNow, tripwires: Tripwire[], health: Health,
//   lead: string, changes: Change[]  (section 5.9), lanes: PlaceRef[] (lanes off its coast), sites: PlaceRef[]
```

`CountrySignal` gains:

```ts
  role: 'reading' | 'context' | 'sight'   // the join rule's result (COUNTRY_LINES_PLAN.md)
  test: { pass: boolean | null; where: string }   // 'AF' or 'world': which result was read
  group: 'Logistics' | 'Markets' | 'People' | 'Physical' | 'News' | null   // the domain's reader name; null for sight
  z: number | null               // today's z in the warning direction, as the engine read it
  direction: 'up' | 'down'
  live: boolean                  // it has a score here: fresh, and not one value all through
  base: { median: number; sd: number; n: number; how: string } | null   // from K8: the usual of its 7-day means that z was
                                 // read against, for the Signal page's SD bands; null with no score
```

`neighbours` gains `level?`, `score?` and `now?` for the neighbours row. Budget for one country file: 100 KB gzipped;
`test_contract.py` fails above it on the demo render, and K2 records the largest live file in its PR.

### 5.5 `data/v1/theatres/<t>.json` (changed)

Gains `members: (PlaceRef & { role; level: Level | null; score: number | null; now: NowTier | null; tw: number; share?:
number })[]`, core first, then parties, then neighbours, each by name; `lanes: PlaceRef[]`; `sites: PlaceRef[]`. `share` is
written only once the theatre reads its members' summed signals (after the phase 5b sign-off): the member's part of the
theatre's z in its live domains, summing to 1 over core members. Before that, the members strip shows each member's own
level and reading (when shown) and no share.

### 5.6 `data/v1/lane/<id>.json` (new)

```ts
export type LaneFile = {
  generated: string; contract: string
  id: string; name: string
  box: Bounds | null             // the chokepoint box in theatres.json, when it has one
  shores: (PlaceRef & { level: Level | null; now: NowTier | null })[]
  theatres: PlaceRef[]
  signals: CountrySignal[]       // transits (PortWatch chokepoint), UKMTO incidents in the lane, sea warnings, dark share
  tripwires: Tripwire[]          // sea, dark
  incidents: { day: string; ll: LonLat; text: string; src: string; url: string }[]   // UKMTO, last 90 days
  lead: string
  health: Health
  sources: Record<string, LakeSource>
}
```

Lane shapes for the map go in `data/v1/map/lanes.json` (simplified GeoJSON from `kestrel/data/lanes.geojson`, 20 KB
gzipped or less), written once per build.

### 5.7 `data/v1/site/<id>.json` (new name)

Today's `bases/<id>.json` with `country: PlaceRef` (from `countrydata.country_at` on the site's point, since `bases.json`
has no country field), `tripwires: Tripwire[]` (the bases tripwire at this site) and `lead` added. The build writes both
`site/<id>.json` and `bases/<id>.json` (identical) until 90 days after K7 merges; then `bases/` stops and the app reads
only `site/`.

### 5.8 `data/v1/map/live.json` (changed)

Gains `tint: Record<string, 1 | 2 | 3>` (ISO3 upper case to Watch, Elevated, Critical; only countries whose level is
shown and above Steady), `sight: Record<string, 'poor' | 'unknown'>` (only those two words), and `outlines: { id: string;
members: string[] }[]` (each theatre's core ISO3 codes). The map draws them as in section 9.

### 5.9 `data/v1/brief.json` (changed): What changed for places

`Brief` gains `changes: Change[]` and `places: { watch: PlaceRef[] }`.

```ts
export type Change = {
  day: string                    // YYYY-MM-DD
  place: PlaceRef
  what: 'level' | 'now' | 'tripwire' | 'advice' | 'alert'
  from: string | null
  to: string | null
  text: string                   // one sentence, place first: "Iraq moved from Steady to Watch."
}
```

The build keeps a daily snapshot of every place (`history/places/<year>.csv`: `day,kind,id,level,now,tw,advice`), append
only, merged by union like the other history files. Each row is labelled with the day it closes: the first build after 00:00
UTC writes yesterday's row, then reads the last 7 days. `contract.changes()` compares today with each of the last 7 days and
writes one change per place and kind, newest first, at most 60 on World and the place's own on its page (`changes` in
5.4). A level change is written only when the level is shown.

### 5.10 What the app reads where

| View | Reads |
|---|---|
| World | `brief.json`, `map/live.json`, `places.json` (for the list and hover names) |
| Places | `places.json` |
| Country | `country/<iso3>.json`; Ground also `map/live.json`; History also `record.json` |
| Theatre | `theatres/<t>.json`, `brief.json` |
| Sea lane | `lane/<id>.json`, `map/lanes.json` |
| Site | `site/<id>.json` |
| Signal | `signals/series/<id>.json`; for a place signal, the place's file |
| Search | `places.json`, loaded on first open |

### 5.11 What the World page reads (23 December 2026, contract 1.2)

All of it optional: a page that finds a field missing shows what it showed before.

| File | New | From |
|---|---|---|
| `brief.json` | on each theatre `months` (attacks in each of the last 18 months, null before the country was covered) and `warning.last4`, `usual4`, `to`; `monthsTo`, the day the last month is counted to | `countryacled.last_months`, `warning.py` |
| `brief.json` | on each item of `feed` an `id` that no later run changes, and `group`, the id of the item that says most about the same event; an item alone in its event has none | `feedgroups.py` |
| `ships.json` (new file) | UKMTO's reports on ships in the last 90 days: `id` (`ukmto-2026-261`: the numbers begin again each January), place, lane, theatre, what happened and the report's own words; `approx` where its words, not its position, placed it; `checked`, the day the list last answered | `shipreports.py` |
| `theatres/<t>.json` | `why`, the sentence in the page's first card; `months` (25) and `monthsTo`; `view`, a frame that holds every core country, now for all theatres | `lead.warned_why`, `contract._view` |
| `country/<iso3>.json` | `months` and `monthsTo` | `countryacled.last_months` |
| `lane/<id>.json` | on `transits`: `week` and `week_to`, `by` (who counted) and `also` (other sources' counts of the same strait), the numbers the theatre's question gives too | `lanes.flow` |
| `lane/<id>.json` | `nearest`: the nearest lane whose ships are counted, within 1,000 km, on a lane where nobody counts them | `lanes.nearest_counted` |
| `site/<id>.json`, `map/live.json` | `thumb`, and `small` on `bases`: a picture of 300 by 200 for lists | `basewatch.small_pictures` |
| `map/live.json` | `theatres` holds all theatres, the ones with no labelled history too | `contract.map_theatres` |
| `places.json` | `s`, a short form of the eight names too long for a table row | `shortnames.PLACE` |
| `signals/index.json` | `short`, the signal's name on its own theatre's page; `part`: 1 where the newest day is not whole | `shortnames.signals`, `contract._part` |
| `alerts.json` | `id` | `countrydata.alert_id` |

Limits, checked by `test_contract.py`: these fields add 4 KB gzipped to `brief.json` at most, and `ships.json` holds 15 KB gzipped at most. Of ACLED's
counts the files hold monthly sums by country and four-week totals by theatre, and nothing finer.

## 6. Engine work

All new modules use only the standard library, like the rest of the live build. Each has a unit test file in
`kestrel/tests/` and a `demo()` that the demo render (`run.py --demo`) calls, so `verify.sh` exercises it offline.

### 6.1 One list of country families: `kestrel/countryfamilies.py` (new)

Today a family's warning direction and kind live in `validate_country.FAMILIES` (which needs numpy), its label in
`countrysignals.METRICS`, and its reader group nowhere. Move the facts into one standard-library module that both import:

```python
FAMILIES = {
    # id: (sources, kind, warning direction, delay in days, domain or None for sight only, lagging)
    "news_conflict": (("gdelt",), "count", "up", 1, "information", False),
    ...
    "deaths": (("ucdp",), "count", "up", 45, "geospatial", True),
    "news_events": (("gdelt",), "count", "up", 1, None, False),
}
SCALE = {"count": "count", "share": ("share", 1.0), "level": None}
GROUP = {"logistics": "Logistics", "financial": "Markets", "behavioral": "People", "geospatial": "Physical", "information": "News"}
```

The rows are the table in `COUNTRY_LINES_PLAN.md`. `validate_country.FAMILIES` becomes a view of it (same keys and values
for the four fields it uses today), and a test asserts the two agree, so a refit reads exactly what the page reads.

From 22 December 2026 a level that is shown but is not in the reading is scored with `shown_scale(family)`: one SD is at least
1% of its usual, and at least one address block for `net_bgp` and `net_ping`. The same rule scores a theatre's summed level
when it is shown beside its box. No reading changes, because a level that joins one keeps `SCALE`, the scale of its test.

### 6.2 Country reading: `kestrel/countryreading.py` (new)

Implements `COUNTRY_LINES_PLAN.md`. Public functions:

```python
def rows(record, iso3, continent, tests):
    """-> (engine rows, roles). One row per family with a domain: id '<family>.<iso3>', theatre iso3, domain, direction,
    lag, kind, points, score (stats.score_series with SCALE[kind]). roles: {family: 'reading' | 'context' | 'sight'} by the
    join rule; context rows carry scored False so the engine skips them."""

def read(record, iso3, continent, tests, weights=EQUAL):
    """-> the Reading dict of section 5.4, from engine.theatre_composite(rows, iso3, weights)."""

def trend(record, iso3, continent, tests, days=30):
    """-> [[day, score or None]] rebuilt from each day's own scores, as contract.trend does for theatres."""

def append_forward(readings, day, path=FORWARD):
    """Appends one row per country to forward/country/reading.csv with the chain helper forward/log.csv uses."""
```

`EQUAL = {d: 0.2 for d in config.DOMAINS}`. `shown` is true only when `country_weights.json` holds
`"reading_active": 1`, which the gate PR sets (section 16, K2b). `run.py` calls `read` for every country after
`countrydata`, then the contract writes the result.

### 6.3 Country Now: `kestrel/countrynow.py` (new)

Implements `COUNTRY_NOW_PLAN.md`. `now(record, acled, iso3, theatres, context, country_context, today) -> CountryNow`.
`config.COUNTRY_CONTEXT = {}` is added beside `config.CONTEXT`. Until Anthony signs off the first list, `now()` returns
the hand word for core members and `tier: None` elsewhere, and the rule's word is written only to
`docs/COUNTRY_NOW.md` (a flag, `config.COUNTRY_NOW_RULE = False`).

### 6.4 Tripwires by place: `kestrel/tells.py` (changed) and `kestrel/placeseries.py` (new)

Implements `TRIPWIRES_BY_PLACE_PLAN.md`.

- Each `TELLS` entry gains `"place": "country" | "lane" | "site"` and `"pseries": [...]`, the place series patterns with
  `{p}` for the place id (`"air_tanker.{p}"`). `series` (the theatre patterns) stays for theatre pages until phase 5b.
- New `evaluate_places(lookup, places, today, record)` returns `{(kind, id): [Tripwire]}` with the same row fields as
  `evaluate`, plus `tested` and the place's own `record`.
- New `rollup(theatre, place_rows, members, lanes, sites)` returns the theatre's rows with `place` set, written beside
  today's rows as `tripwires_places` in `theatres/<t>.json` until phase 5b; after it, it replaces them.
- `placeseries.py` builds the place series the table in the plan marks as needing a build: departures and advisories per
  country from the advisory fetch the build already makes, aircraft and flights re-binned by country from the adsb.lol
  archive files the `adsb-daily` job already reads, warnings and radar passes re-binned by lane shape. It stores each with
  `store.append` under its dotted id, append-only like every series. Where the plan says "history: reread", the backfill
  goes in `backfill/` as its own job, never in the live build.

### 6.5 Sea lanes: `kestrel/lanes.py` (new) and `tools/lanes-build.py` (new)

- `tools/lanes-build.py` is run once by hand and its output committed: it reads Natural Earth's 10 m marine polygons
  (public domain), takes the polygon for each of the nine seas in `theatres.json`, clips it to 200 nautical miles from the
  listed shores, keeps the seven chokepoint boxes as they are, simplifies to 0.05 degrees, and writes
  `kestrel/data/lanes.geojson` with each feature's `id`. It prints each lane's area so the PR can show them.
- `lanes.py` builds each lane's file (section 5.6): its signals (the PortWatch chokepoint series where the lane has one;
  UKMTO incidents inside its shape from the list the build keeps; sea warnings and dark share from `placeseries`), its
  tripwires (`evaluate_places`), its shores with their levels and Now words, and its theatres.

### 6.6 Lead sentences: `kestrel/lead.py` (new)

One module writes every place's one-sentence summary, so the page, the link preview, the share card, the feed and the
bell all say the same thing. `country(c)`, `theatre(t)`, `lane(l)`, `site(s)`, each returning one sentence of at most 160
characters, from the templates in section 12. `contract` writes it as `lead`; `pages.py` uses it as the og description;
`share.py` prints it on the card; the app shows it under the head and never builds its own. `test_lead.py` holds one case
per template branch.

### 6.7 What changed and the daily snapshot

`contract.snapshot(places, index, day)` appends a row per place to `history/places/<year>.csv` (5.9), labelled with the day
it closes (yesterday), once a day (the first build after 00:00 UTC), before the build reads the last 7 days. A change then
keeps the day it was first seen on. `contract.changes(snapshots, today)` writes the changes. The snapshot is history, not a forward
record: it is not hash-chained, and like other history it is appended by the build and never edited.

As built in K8 (`kestrel/placechanges.py`, exposed as `contract.snapshot` and `contract.changes`): the snapshot takes
countries.json's rows too, for the advice column. An empty value is one that was not read. It is skipped, so a move is read
from the last read value to the next. Now is `none` when read with no word. A country's Now moves on or before
`config.COUNTRY_NOW_SINCE` and the day after are left out (K3b sets it; the day after covers a merge near midnight), and so are
a theatre's by `config.THEATRE_NOW_SINCE`, the day its Now began to come from its members. A place
with fewer than 7 days kept carries `changesFrom` (the day after the oldest row, which closes the day before it was watched), and its page says "Nothing changed here since" that day. Official
alerts are already in the feed (`countrydata.alert_feed`), so the snapshot leaves them out. World's What changed shows the
changes as feed items of kind `place` (where: the place's name). A theatre adds only its Now there, since its level and
tripwires are already feed items. Each country and lane file gets its own `changes` once the build has read a snapshot. The
demo makes its own last 7 days, in which a few places moved today.

### 6.8 Data health per place

`contract.place_health(place)` (`contract.health` already builds the brief's data health) lists each family the place reads with its newest day, and `late` when the newest day is older
than today minus the family's delay (6.1) minus 2 days. The country's `sees` grade (`countrydata.overall`) is unchanged.
The app's health readout (section 8.12) lists late families for the open place.

### 6.9 `pages.py`: addresses, sitemap, previews

- Writes the app shell at `/places/`, `/country/<iso3>/` and its four tabs for all 250 countries, `/lane/<id>/` for the 16
  lanes, `/site/<id>/` for every site with a file, and keeps `/base/<id>/`. From K8, `/signal/<family>.<place>/` for each
  signal in a country or lane file (about 3,000), written from the shell without the inlined brief (3 KB a page, not 34).
- Each gets its own `<title>` ("Iraq · WarWatch", then "Iraq · Kestrel" after K10), og title, og description (the lead
  sentence), og image (the place's card when drawn, else the site's), and canonical URL. The page of a section carries its name:
  "Iraq, Signals · Kestrel".
- `sitemap.xml` adds `/places/`, each country's Overview, each lane and each watched site (one a run watches on radar). Tab addresses stay out of
  the sitemap, as theatre tabs do today.
- `robots.txt` is unchanged.

### 6.10 Share cards: `kestrel/share.py` (changed)

- `place_card_html(data, topo, place)` replaces nothing: it is a new card for a country or a lane, drawn from the same
  `globe_svg` with `focus` on the place's own outline (a lane: its shape in `cool` at 0.6 opacity).
- The card shows the wordmark, the kind and continent in mono (`COUNTRY · ASIA`), the place's name in Sentient, the Now word
  when there is one, the level word with its colour only when the level is shown, and the lead sentence. No reading number.
- The workflow draws cards (`og/<kind>-<id>.jpg`) only for countries with a shown level at Watch or above, a Now word, or a
  theatre role, and for every lane. Other places use the site's `og.jpg`. This keeps the screenshot step under 2 minutes;
  the PR records its time.

As built in K8 (`share.carded`, `share.place_card_html`, `share.write_place_cards`): `write_cards` writes
`og-card-country-<iso3>.html` and `og-card-lane-<id>.html` next to the theatre cards, and the workflow's existing card loop
screenshots them into `og/country-<iso3>.jpg` and `og/lane-<id>.jpg`. A country's outline comes from `countrydata.shapes`,
filled in its level's colour when shown; a lane's shape from `map/lanes.json`. `pages.py` uses a place's image on its page,
its tabs and its signal pages when the file exists, else `og.jpg`. On the demo render 61 countries and 16 lanes get a card,
and the 77 screenshots took 45 seconds on a 4-core container with one headless Chromium per card, as the workflow runs them.

### 6.11 Build time

The new steps together (6.2 to 6.10) may add at most 4 minutes to a `kestrel.yml` build. Each PR that adds one records
its time from the Actions log in the PR body. If the total passes 4 minutes, cache the calm-world lines by shape across
runs in `history/cache/country_null.json` (the shape key is already a tuple the engine builds).

## 7. App architecture

### 7.1 One table of routes: `web/src/app/routes.tsx` (new)

`App.tsx` decides a route's title, its Back target, whether it shows the map, whether it is a dossier or a page, and which
theatre the board marks, each in its own chain of `route.v === …` checks (lines 120, 184, 187, 513, 529, 544 and 553 at
commit 9f5ec9b). Adding three kinds of place to each chain would multiply them. Replace them with one table:

```ts
export type RouteSpec<R extends Route> = {
  layout: 'dossier' | 'page' | 'wall'     // dossier: a pane beside World's map; page: full width
  map: boolean                            // World's map stays mounted behind
  title: (r: R, d: TitleData) => string   // "Iraq, Signals · Kestrel"
  back: (r: R, d: BackData) => Route      // where Back and Escape go when the page was opened by its address (DESIGN.md, Getting around)
  mark: (r: R, d: BackData) => string | null   // the theatre the board marks
  view: React.LazyExoticComponent<…>
}
export const ROUTES: { [K in Route['v']]: RouteSpec<Extract<Route, { v: K }>> } = { … }
```

`App.tsx` reads `ROUTES[route.v]` everywhere it now branches. This PR (K6) changes no behaviour for today's routes;
`smoke.mjs` screenshots before and after must match on every existing address.

### 7.2 Every place is a dossier

Theatres and sites already open as a pane beside World's map; countries open as a full page. In Kestrel every place opens
the same way: a **dossier** pane beside the map, the map fitted to the place's box (`CountryFile.box`, the theatre's view,
the lane's shape, the site's point). Places, Signals, Satellite, Record and Guide are pages. On a phone a dossier is in the
sheet over the globe (section 10).

From step 5 and step 6 of World's redesign (23 December 2026) the pane is World's right panel, and a dossier is one page of cards to
scroll, with a row that jumps to its sections where it has more than three (DESIGN.md, "The right panel"). Nothing has tabs.

### 7.3 Files

| File | What | PR |
|---|---|---|
| `web/src/app/routes.tsx` | the route table (7.1) | K6 |
| `web/src/app/address.ts` | the routes and parsing of section 4.4 | K6 |
| `web/src/place/page.tsx` | the frame of every page in the right panel: `PlacePage`, `PageSection`, `Card`, `Fold` | step 5 |
| `web/src/place/parts.tsx` | the place components of 7.5 | K6 |
| `web/src/place/country.tsx`, with `countrysignals.tsx` and `context.tsx` | a country's page | K6, step 6 |
| `web/src/pages/places.tsx` | Places; takes over `Overview` (the list) from `pages/countrypage.tsx`, which is then deleted | K7 |
| `web/src/place/theatre.tsx` | the theatre dossier (`TheatreView`), moved out of `pages/views.tsx` with the members strip added | K7 |
| `web/src/place/site.tsx`, with `farrow.tsx` | a site's page: its picture, what changed, each part's passes | K7, step 6 |
| `web/src/place/lane.tsx` | a sea lane's page | K8, step 6 |
| `web/src/place/signal.tsx`, with `data/onesignal.ts` | a signal's page in the right panel (8.7) | step 6 |
| `web/src/place/wires.tsx`, `web/src/place/placerows.tsx` | the tripwires card, and the rows that lead to another place | step 6 |
| `web/src/data/marks.ts`, `web/src/place/mark.tsx`, with `rows.tsx` and `markrows.tsx` | the names of the globe's marks, and a page for each | step 7 |
| `web/src/place/lists.tsx` | World's five lists | step 7 |
| `web/src/components/timeline.tsx` | the 30 days along the globe's foot | step 7 |
| `web/src/app/panels.ts` | where World's panels and the phone's sheet stand, and what they leave of the globe | step 3, step 8 |
| `web/src/components/panelbar.tsx`, `web/src/components/sheet.tsx` | the panels with the bars they close to, and the phone's sheet | step 3, step 8 |
| `web/src/app/steps.ts` | what the arrow keys and the two arrows in the head go through (8.4) | step 6 |
| `web/src/components/passes.tsx`, `web/src/components/weeks.tsx` | the chart of radar passes, and the chart of a count by week | step 6 |
| `web/src/data/data.ts` | the types of section 5 and the hooks of 7.4 | K6 onward |

There is no `lead.ts`: the app shows `lead` as the contract wrote it and composes no sentence of its own.
`pages/views.tsx` (1,627 lines) and `pages/ground.tsx` (1,436 lines) keep only what World's board and the Ground page
share once the theatre and site dossiers move out.

### 7.4 Data hooks

Added to `data.ts`, all with react-query, the same `staleTime` and retry rules as today's hooks:

- `usePlaces()` reads `places.json`. World, Places and search share the one cached copy.
- `useCountry(id)` exists; it reads the new fields.
- `useLane(id)` reads `lane/<id>.json`; `useSite(id)` reads `site/<id>.json` and falls back to `bases/<id>.json` on a 404
  until `bases/` stops (5.7).
- `useLanesShape()` reads `map/lanes.json`, only when the lanes layer is on or a lane is open.
- `usePlaceSignal(id)` resolves a dotted signal id to its place file and the signal inside it.

### 7.5 Components

New components live in `web/src/place/parts.tsx` unless named otherwise. Every one gets an entry on the `?kit` page
(`pages/kit.tsx`) showing each state below, in both themes, so a reviewer sees every state without finding live data for it.

| Component | Props | States it must draw | Notes |
|---|---|---|---|
| `PlacePage` | `data, name, eyebrow, sub, sections, section, onSection, back, state` | loading (the shape of the cards after 180 ms), failed (`Failed`), ready | The one frame of every place (`place/page.tsx`) |
| `ReadingBar` | `score, lines, trend` | normal; no lines; null | Extracted from today's theatre Reading card so country and theatre draw it the same way. Grey at every value |
| `WiresCard`, `Lamp` | `rows: Tripwire[]` | on (since when, and what followed before); quiet, behind a button; not watched, in one line; not yet tested | `place/wires.tsx`. One card on a country, a site and a sea lane |
| `SignalRow` | `s: CountrySignal, span` | in the reading; context number; sight only; late; no data | Name, latest against its own usual, SD, spark, and a `RoleTag` |
| `RoleTag` | `role, test` | reading; context; sight; not yet tested | Text only, `fg2`, `Tag` style. "In the reading", "Context number", "Sight only", "Not yet tested". Hover text names the test result's place ("Passed in Africa", "Failed in Africa, so shown as context") |
| `GroupStrips` | `domains: DomainPart[], missing` | live group; missing group | Today's build-up strips, one per group, plus a hatched empty strip for each missing group with "Not watched here" |
| `SightCard` | `c: CountryFile` | good; fair; poor; unknown; late family | "How well Kestrel sees here": a row for each family with one to four dots |
| `CountryRows`, `TheatreRows` | `rows` | none; some | `place/placerows.tsx`. Name, Now, and the standing danger or the early warning. Ordered by name, never by danger |
| `ChangeList` | `changes: Change[]` | empty ("Nothing changed here in 7 days."); items | Today's What changed rows, with the place name first |
| `Absent` | `why: 'not-watched' \| 'not-enough' \| 'not-tested' \| 'provisional' \| 'late' \| 'switched-off'`, `detail?` | each `why` | The one empty state for a missing part. Says what will appear, why it is not here, and the next step (section 12) |
| `PlaceSearchItem` | `row: PlaceRow` | each kind | One row in search: kind icon, name, the theatre or continent in `fg3`, level chip when shown |

Existing components reused as they are: `LevelChip`, `NowMark`, `Spark`, `Strip`, `Section`, `Tabs`, `Tag`, `Facts`,
`Note`, `Skeleton`, `Shape`, `Failed`, `Door`, `ChartTable`, `VList` (`components/vlist.tsx`).

## 8. Pages

Sizes below are the laptop at 1440 × 900 and the phone at 390 × 844. Every page fits one screen on a laptop, as today.

### 8.1 World (`/`)

- The globe fills the page, tinted by country (section 9). From 900 px the list, the details and the timeline float over it, and each
  closes to a bar (rebuilt 23 December 2026, step 3 of the World build; the rules are in `web/src/app/panels.ts`, the sizes in
  DESIGN.md). The list stays when a place is open, with that place marked, and the place opens in the details at the right.
- The list opens with one sentence that names every theatre flaring up and every one with a warning, each
  name a link. Under it, two lists (rebuilt 23 December 2026, step 2 of the World build; the rules are in `web/src/data/list.ts`):
  - **Theatres**, all 25: the Now sign, the name, 18 months of attacks, the last four weeks over the usual four, and the early
    warning with its chance. Flaring up and Warning rows are taller and give both counts under the name. The order is by status
    (Flaring up by × usual, Warning and Watch by chance, Steady by Now and then by attacks), or the same by region.
  - **Countries**, all 250: the Now sign, the name, standing danger in violet and how unusual today is in grey, ordered by either or
    by name, with a field that finds one by any of its spellings.
  - A name stays on one line and is never cut, from 360 to 2560 px wide; `web/scripts/smoke.mjs` checks every row at 19 widths. Names
    too long for a row have a short form (`shortnames.PLACE`).
  - A followed theatre or country has a bookmark beside its name and keeps its place in the order. Followed sea lanes and sites, which
    have no row of their own, stand under the theatres. The foot names the three most unusual countries.
- **Today** (the details' first page, `pages/today.tsx`): four counts with their last 30 days (ships attacked, sites that look different,
  tripwires on, and signals far from usual by kind, `counts.strongKinds`), each opening the list it counts; the theatre furthest above its
  usual with its 25 months; what is new since the last visit; and **What changed**, which reads `brief.feed`, one row to an event, seven
  days and then the month. A past day has its own four counts and its own list.
- **The marks and the lists** (step 7 of World's redesign, 23 December 2026): a press on a mark opens its page in the panel, in place of
  the old card over the map, and a ring with a number opens the list of what it holds. What each says is in DESIGN.md, "The right panel".
- **The timeline** (`components/timeline.tsx`): the last 30 days in five rows (ships attacked, sites changed, tripwires, unusual heat,
  official alerts), of the world or of the open theatre. A day chosen there is in the address (`?d=`). DESIGN.md, "The timeline".
- **A full briefing** (step 8, 23 December 2026): any place's page over the whole of World, with the globe as its head and its cards in
  two or three columns. DESIGN.md, "A full briefing".
- **The tour**: four steps on the first visit (the list, the globe, the right panel, closing a panel), and again from the Guide.
- The health readout (8.12) sits in the header with the live dot.

### 8.2 Places (`/places/`)

- Header: "Places", then the count of each kind from `places.json` (never written by hand).
- Opened with no filter it lists countries, highest level first (from 22 December 2026; it opened on every kind from A to Z).
  All stays the first choice, and a search or filter that names no kind looks through every kind.
- Filter bar, in this order: kind (All, Countries, Theatres, Sea lanes, Sites), continent, level (Watch or above, Elevated or
  above, Critical), Now (War, Strikes, Tension), sight ("Sees little"). Each is a segmented control or a menu; the choice is
  in the address (4.4). A search box filters by name and other names.
- Body on a laptop: a table in its own scrolling pane (`VList`), columns Name, Kind, Theatres, Now, Level, Reading,
  Tripwires on, Sight. Sortable by any column; level sorts Critical, Elevated, Watch, Steady,
  none. The Level and Reading columns appear only once some country's reading is shown. A row opens the place.
- Body on a phone: one card per place (name, kind and theatre, Now, level, tripwires on), in the same order. The kinds stay in
  view above the list; the other filters fold behind Filters, which says how many are on. A Sort menu holds the table's columns,
  and each card shows the figure the list is sorted by. Sorted by name or level, buttons pinned over the list jump to a
  letter or a level (`data/sections.ts`).
- Empty state: "No place matches these filters." with "Clear filters".
- Right pane on a laptop (from 1180 px): a small map with the filtered countries outlined, so a filter shows where they
  are. It never moves on hover.

### 8.3 Country (`/country/<iso3>/`)

A page in World's right panel (7.2), in seven sections (rebuilt 23 December 2026, step 6 of World's redesign). A section with nothing in
it is left out. The addresses `signals/`, `ground/`, `history/` and `context/` open it at Signals, Places, History and Advice.

- **Now**: the lead sentence, and three facts: what is happening, standing danger with its chance in violet, and how unusual today is in
  grey, 0 to 100. A country with too few signals says so in place of the numbers. Then its tripwires, and what changed here in 7 days.
- **Signals**: the six signals furthest from their own usual, then a button for all of them, grouped as News, Physical, People,
  Logistics, Markets and Sight only. "How the signals add up" opens the number they make, its last 30 days and each group's distance.
  A row opens `/signal/<family>.<iso3>/`.
- **Advice**: what four governments tell their travellers, in their own words, each on the US scale of four.
- **Attacks**: attacks and deaths a month for 25 months, in ACLED's monthly sums. Left out where ACLED counts none.
- **Places**: the theatres it is part of with its role, its neighbours, its sites and the sea lanes off its coast. `ground/` opens at the
  sites where it has some.
- **Alerts**: the official alerts open there, and what outside forecasts and counts say, in their own figures.
- **History**: the labelled events since 2018, each scored signal's last year behind a button, and how well Kestrel sees here.

From 22 December 2026 a country that carries its theatre's name (`theatres.pairs`, 13 of them) has no page of its own: its address
opens the theatre's page (8.4) at the same section, and `signals/` opens at the country's own signals (`/iran/signals/?of=country`).

### 8.4 Theatre (`/<theatre>/`)

From step 5 of World's redesign a theatre is one page to scroll, in seven sections: Now, Signals, Sites, At sea, Events, History, Who
(DESIGN.md, "The right panel"; `place/theatre.tsx`). The old tabs' addresses open it at their section: `signals/`, `ground/` (Sites),
`history/` and `context/` (Who). At sea and Events have no address of their own.

From 22 December 2026 all 25 theatres have the same page. The 8 newer ones have a theatre file like the rest (`contract.newer_theatre`, `newer: true`), with the parts they have no data
for left out. On a page shared with the theatre's own country, the country's own signals are a second card under the theatre's, the
tripwires say in one line which are on inside the country alone, and Who carries the country's advice, alerts and outside forecasts. Before that date:

- Provisional theatres (`p: 1`) show "Provisional" beside the name with a Guide link, and no level until the phase 5b
  sign-off (and until they have a theatre file to sum their members into), because their level means little without a labelled history (PER_COUNTRY.md).
- After phase 5b: tripwires rolled up from places (`place` line on each lamp) and member shares on the strip.

### 8.5 Site (`/site/<id>/`)

One page in the right panel: its picture (radar or photo, and which part, where it has both), what changed there in one sentence, a card
for each part that is counted, the site's tripwire with its record, the theatres it is watched for and its country, and where it is.
A part's card says how many bright objects radar saw on the last pass against its usual, and draws every pass: a bar for the usual range
of that pass and a dot for what was seen. Each pass has a range of its own, because the satellite looks from one side and then the
other, and the dots are never joined. A site no run watches yet says so.

### 8.6 Sea lane (`/lane/<id>/`)

One page in the right panel, without sections:

1. **Ships through**: ships a day over the last week against a normal year's, and the 180 days before. Where the source is late, the card
   gives no number. Where nobody counts a lane's ships, it names the nearest lane that is counted (`lanes.nearest_counted`, within
   1,000 km).
2. **Attacks and threats**: 13 weeks of the reports ships made to the UK Navy (UKMTO), attacks in ivory, the newest eight under it.
   A sea outside the area UKMTO covers says that no list is read for it, and gives no count (`lanes.UKMTO_LANES`).
3. Its tripwires, what changed here, the theatres it is watched for, and each shore country with its Now and standing danger.

An incident is one row, and says what happened, to which ship and where (`lanes.incident_words`); the whole row opens the report.
A lane has no early warning and no danger of its own, and its page says so at the end.

### 8.7 Signal (`/signal/<id>/`)

Opened from a place, it takes the right panel in the place's stead, with the place's name on the way back (step 6 of World's redesign).
Opened from any other page it is a drawer over that page (from 22 December 2026), and a link to a theatre's signal opens it over the
Signals page; a link to a country's or a sea lane's opens it in the panel. The old `/signals/?s=<id>` becomes this address.

- What it says today in one sentence, and a scale from calmer to toward trouble with its usual range in the middle and today's dot.
- Its line over time against its usual, with SD bands for a country's signal.
- Where it comes from: the place, the source, how often it is read, its id. A country's signal says how it was tested there in words
  ("Scored for Iraq: passed its test in Asia").
- The four of the same kind and place that are furthest from their usual.

The arrows in the head, and ↑ and ↓, go through the list it was opened from.

### 8.8 Signals (`/signals/`)

As today, plus a place filter: a search field that takes any place from `places.json`. With a country chosen the list
shows that country's signals (from its file) and the theatre signals of its theatres, each labelled with its place. The
filter is in the address (`?place=irq&group=news`), as is what the list shows (`?show=unusual`, `strong`, `off`, `tripwires`).

From 22 December 2026:

- A switch reads the page by theatre or by country (`?by=country`). By country, the grid shows the 17 countries with the most
  strong signals today and the list holds each country's own signals, from `signals/countries.json`, one small file written with
  the country dossiers. A theatre's own address (`/signals/<theatre>/`) is always by theatre.
- A place filter acts on the whole page: the counts, the grid, the build-up chart and the list.
- The list starts with the 50 most unusual signals and says so, with a button for the rest.
- A group with no signal in the current view is left out of the filter.

### 8.9 Satellite (`/ground/`)

Called Ground until December 2026; its address did not change, so old links work. `ground/` is now only the address of a place's sites.

As today, with the country tint and the theatre outlines available as layers (section 9), and sites renamed from bases in
every reader word.

From 22 December 2026 the Sites tab leads with the sites that changed, each a card with its name, its theatre and its picture;
every other site is a row under them, sorted by name, theatre, kind or last picture (`?sort=`). The bar of states is a picture;
the words under it, with their counts, are the buttons that filter. A site with no picture says "No picture yet", and an old
picture carries its year. The Heat tab is left out on a day with no heat; its address still opens.

### 8.10 Record (`/record/`)

As today, plus:

- A "Countries" section: the country reading's forward record (`forward/country/reading.csv`) with its gate result and,
  once the level is shown, how often each level came before an escalation week (never the escalation weeks themselves,
  which are not published).
- The tripwire record by place kind, from the `places` section of `tells_record.json`.

As built in K8 (`contract.country_record`, `contract.place_wires`, `record.json`'s `countries` and `placeWires`): check 1's
result is read from `docs/COUNTRY_LINES.md`, the check's one written record, and is not recomputed. The country record is
published as counts only (days, countries, rows) until the level is shown. The Countries section is a Record tab of its own;
the record by place kind sits under the Tripwires tab.

### 8.11 Guide (`/guide/`)

Adds entries for place, core member, party, neighbour, sea lane, site, sight, not yet tested, country reading, country
Now, "Reading not yet switched on", and, after K10, a line: "Kestrel was called WarWatch until January 2027." Each new term
gets an anchor in `data/glossary.ts`.

### 8.12 Panels

- **Search** (`app/command.tsx`): reads `places.json` on first open; matches name and other names, case and accent
  insensitive; groups results by kind in the order Countries, Theatres, Sea lanes, Sites, then pages and signals as today;
  at most 8 per kind. Enter opens the first.
- **Follow and the bell** (`app/follow.ts`, `app/bell.tsx`): a reader can follow any place, not only theatres. A followed
  place notifies on a level change (only once shown), a Now change, and a tripwire turning on. The stored list keeps its
  key (`ww-follow`); entries gain a kind (`c:irq`, `t:iran`, `l:hormuz`, `s:al_udeid`); a bare old entry reads as a theatre.
- **Settings** (`app/settings.tsx`): four groups, Display, Map, Notifications and Data; Display has a "Start on" choice: World
  (default), or any followed place.
- **Health** (`app/health.tsx`): the header readout, "Updated 22:31", carries the live dot (moved from the mark, 11.2).
  The dot lights once, for 400 ms, when a new run arrives, and does not loop. Opening it counts the
  signals that score, collect and failed, and leads to the list Data health (`?list=health`), which gives each source's problem.
- **Since** and **Replay**: as today. Replay covers countries once the country reading has 30 days of forward record.

### 8.13 Watchlist (later, step 4)

`/watchlist/`: the followed places as a Places table, with their changes in one list. It ships after the rename and is
not specified further here.

## 9. The map

Rebuilt on 23 December 2026 with the World page. How it looks and behaves is in DESIGN.md, "The map". Bottom to top:

| # | Layer | Look | On by default |
|---|---|---|---|
| 1 | Sea and land | `ocean`, `land` | yes |
| 2 | The land's colour | one scale at a time, mixed into the land: early warning `crit` 0.66, `z3-text` 0.56, `z2-text` 0.42; against usual `happened` 0.66 and 0.3; standing danger `risk` 0.7, 0.42, 0.22 (`web/src/map/layerpanel.tsx`), keyed by country through `feature-state` | early warning |
| 3 | Relief and night lights | `web/src/map/earth.ts`, over the colour and under everything else | yes |
| 4 | War, sight | hatches in `happened` and in `fg3` over countries at war, and over those whose sight is poor or unknown | war yes, sight no |
| 5 | Borders and streets | `border`; the street map from zoom 6, where its file is there | yes |
| 6 | Outlines | the open theatre's core members' outer edge, or the open country; a sea lane's shape | with an open place |
| 7 | Marks | ship reports, sites, aircraft, warships, dark ships, heat, alerts, airports, sea warnings (`web/src/map/marks.ts`) | ship reports of 30 days and sites that look different |
| 8 | Names | HTML over the map, placed by `web/src/map/names.ts` | yes |

Rules:

- `web/src/map/layers.ts` holds which marks are on and for how many days the ship reports go back, in this browser (`ww-layers`) and
  in the address (`?l=incidents.bases.d7`). A choice kept from an older version is read as what the reader had changed.
- Hover on a country shows a tooltip, place first. It never moves the map.
- The hatch never hides a colour: it draws over it, so a country at war at Watch reads as both.
- A table equivalent for screen readers and for reading: Layers holds a `ChartTable` of every coloured or hatched country with its
  value and its sight.
- After the browser takes the graphics card away and gives it back, the map colours the countries and adds the relief again.

## 10. Phone and tablet

- Phone (under 600 px): bottom bar with World, Places, Signals, Ground, More. More opens a sheet with Record, Guide, Settings.
- World on a phone, rebuilt 23 December 2026 (step 8): the globe fills the screen between the two bars, and one sheet over it holds the
  list or the open page, at one of three heights. DESIGN.md, "On a phone", has the rules, and `web/tests/panels.test.ts` and
  `web/scripts/smoke.mjs` hold them, from 360 to 899 px wide.
- Upright tablet (600 to 899): the phone's layout; a full briefing has its cards in two columns from 740 px.
- Wide (900 up): the rail, and the globe with the list, the details and the timeline over it.
- Every tap target is 44 px; the Places filters become one "Filters" sheet on a phone with the same controls.

## 11. Brand

### 11.1 The name in one place

Before anything is renamed, K1 adds the name as one constant on each side: `kestrel/brand.py` (`NAME = "WarWatch"`,
`DESCRIPTION`, `SITE` moved here from `share.py`, which imports it) and `web/src/data/brand.ts` (`NAME`, `DESCRIPTION`).
Every reader string that names the app (titles, og tags, the feed title, share cards, the Guide, `Absent` texts, the
browser title chain) reads the constant. K10 then changes two lines, not 130 (today "WarWatch" appears 77 times in 23 app
files and 53 times in 12 engine files). `tools/check-agent-text.py` gains `brand-literal`: after K10 it fails on the
literal "WarWatch" in `web/src/**` and `kestrel/*.py` string literals, except in `brand.py`, `brand.ts` and the Guide's
one "formerly" line.

### 11.2 Mark and wordmark

The mark is a kestrel hovering: two arched wings and a fanned tail, drawn in ink. It replaces the trace-W in
`components/ui.tsx` (`Mark`, `Wordmark`), the static icons and the share cards.

```svg
<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
  <path d="M2.8 13.6Q9.4 5.6 16 14Q22.6 5.6 29.2 13.6" stroke-width="3.1"/>
  <path d="M16 14.5 13.2 25h5.6z" fill="currentColor" stroke-width="1.8"/>
</svg>
```

- Colour: `currentColor`, which is `fg` in the header. The mark is never amber, orange, red, slate or green, because those
  colours are data.
- Sizes: 22 px in the header, 16 px minimum. At 16 px and below use wing stroke 3.6 (`Mark` takes `size` and switches).
- Clear space: a quarter of the mark's height on every side.
- The live dot leaves the mark (it moves to the health readout, 8.12). `Mark`'s `live` prop is removed.
- Wordmark: the mark, a gap of 0.3 times the mark's size, then "Kestrel" in Switzer 600 at 0.8 times the mark's size,
  letter spacing -0.01 em, the tail's tip on the text's baseline. `Wordmark` keeps its props.
- Rejected, for the record: stick-figure marks (they read as people) and the W-shaped variant (it reads as the old mark).

### 11.3 Icons and manifest (`kestrel/static/`)

- `favicon.svg`: the mark with a `<style>` inside that sets `#161a20` by default and `#e8ecf2` under
  `prefers-color-scheme: dark`.
- `favicon-32.png`, `apple-touch-icon.png` (180), `icon-192.png`, `icon-512.png`: the mark in `#e8ecf2` on `#080b11`, the mark
  64% of the square's width, centred on its visual middle (the wings' top to the tail's tip).
- `icon-maskable.svg`, `icon-maskable-192.png`, `icon-maskable-512.png`: the same, the mark 48% wide, inside the 80% safe
  zone.
- `web/scripts/icons.mjs` (new) renders every PNG from the two SVGs with the preinstalled Playwright, so they can be
  rebuilt; the PNGs are committed.
- `site.webmanifest`: `name` and `short_name` "Kestrel"; `description` "Early warning for every country, from public data"
  (no hand-written count; today's says 17 theatres); colours unchanged (`#080b11`).
- `web/index.html`: `<title>` and the description from the same words. The service worker's cache names keep their
  `ww-` prefix and bump their version (`ww-shell-v2`), so the new shell and icons replace the old.

### 11.4 Share cards

Wordmark top left in ink, as today's. Everything else in 6.10. The site card (`og.jpg`) is redrawn with the new wordmark
by the same workflow step.

### 11.5 The domain (K11)

Anthony buys the domain (section 18). Then, in K11:

1. `brand.SITE` becomes the domain (`kestrel.observer` is the candidate, section 18), so `pages.py`'s root becomes `/`
   and every og URL, the sitemap and the feed follow.
2. `pages.py` writes `site/CNAME` with the domain.
3. DNS: the apex `A` and `AAAA` records and the `www` `CNAME` that GitHub Pages' documentation lists on the day (check them
   there; do not copy them from here). Then turn on "Enforce HTTPS" in the repo's Pages settings.
4. GitHub normally redirects `khourix.github.io/kestrel/<path>` to the domain. Once live, open ten old addresses (World, a
   theatre tab, a base, a signal, the Guide's old address, a country) and write what each did in the PR.

### 11.6 What keeps the old name

On 23 December 2026 Anthony asked for everything that can be renamed to be renamed, the repos and the address included. The
repos are `khourix/kestrel` and `khourix/kestrel-collect`, the site is at khourix.github.io/kestrel (GitHub redirects the old
repo addresses, not the old site address), the Python package is `kestrel/`, the schema id `kestrel/v1`, the main workflow
`kestrel.yml`, the verify skill `verify-kestrel`, and the environment settings `KESTREL_*`. What keeps the old name:

- the `warwatch-bot` account, which only its owner can rename on GitHub;
- the BigQuery budget `warwatch`, renamed only in the Google Cloud console;
- the repository variable `WARWATCH_S1_SOURCE`, still read after `KESTREL_S1_SOURCE` until it is renamed in the repo settings;
- localStorage keys (`ww-…`) and the service worker's caches (`ww-*-v2`): readers keep their follows, and the site's
  origin is the same at the new path;
- `brand.FORMER` and the Guide's one line, and the dated plans and studies in `docs/`, which say what was true when written;
- the forward and history records, which are hash-chained or append-only and never named the app.

## 12. Voice and copy

### 12.1 Rules

- Name the place first. "Iraq reads Watch", never "Watch in Iraq".
- Compare with the place's own usual. Say "above its usual", never "high" or "more than Iran".
- Say what is not seen. "Kestrel watches only the news here."
- Never write "peace", "safe", "calm" as a verdict, "predicts" or "will". Say "Steady" for the level and "usual" for the
  baseline.
- One lead per place, at most 160 characters: one main sentence and at most two short added ones (12.2). Sentient. No
  exclamation, no question.
- Numbers: whole numbers in sentences; dates as "12 Dec"; no percentages in a lead except a lane's transits.

### 12.2 Lead sentence templates (`kestrel/lead.py`)

Countries, the first matching row. "Scored" means at least one live series in the reading has a z today; "reading shown"
means the country gate has passed. A lead never says "near their usual" unless a scored reading or z says so.

| Case | Template | Example |
|---|---|---|
| Not enough to read | `{Name}: not enough to read yet. {App} watches only {have} here.` | "Tuvalu: not enough to read yet. Kestrel watches only the news here." |
| Nothing scored yet | `{Name}{now}: {App} watches {have} here.`, where `{now}` is `: {hand line}.` (then the sentence starts with `{App}`), `, {now phrase}`, or nothing | "Sudan, at war: Kestrel watches the news and physical signals here." |
| Hand Now line | `{Name}: {hand line}.` then `Its signals read {Level}.` when shown; else `{top1} and {top2} are furthest above their usual.` when a series is at z 2 or more; else `Its signals are near their usual.` | "Lebanon: Israeli strikes under way. Its signals read Watch." |
| Rule Now, reading shown, Watch or above | `{Name}, {now phrase}: its signals read {Level}, led by {top1} and {top2}.` | "Sudan, at war: its signals read Elevated, led by fire detections and translated news." |
| Rule Now, reading shown, Steady | `{Name}, {now phrase}: its signals are near their usual.` | "Myanmar, at war: its signals are near their usual." |
| Rule Now, reading not shown, a series at z 2 or more | `{Name}, {now phrase}: {top1} and {top2} are furthest above their usual.` | "Sudan, at war: fire detections are furthest above their usual." |
| Rule Now, reading not shown, otherwise | `{Name}, {now phrase}: its signals are near their usual.` | |
| No Now, reading shown, Watch or above | `{Name} reads {Level}: {top1} and {top2} are above their usual.` | "Iraq reads Watch: fire detections and bad GPS are above their usual." |
| No Now, reading shown, Steady | `{Name} reads Steady: its signals are near their usual.` | "Portugal reads Steady: its signals are near their usual." |
| No Now, reading not shown, a series at z 2 or more | `{Name}: {top1} and {top2} are furthest above their usual.` | "Iraq: fire detections and bad GPS are furthest above their usual." |
| No Now, reading not shown, otherwise | `{Name}: its signals are near their usual.` | |

Now phrases: war "at war", strikes "with strikes under way", tension "under tension". `{top1}` and `{top2}` are the two
strongest series in the reading (role `reading`, never a context number), by their labels in `countrysignals.METRICS`,
in lower case; one when only one is above 2. Then, while the
sentence stays within 160 characters, add in this order: the newest tripwire on (`Tankers forward since 12 Dec.`), and
`{App} sees little here.` when sight is poor.

Theatres: today's share sentence (`share.theatre_headline`, "Iran reads steady. No tripwires fired this week."), moved
into `lead.theatre` unchanged, with the hand Now line in front when there is one ("Ukraine: war under way. …"). Sea lanes:
`{Lane}: {n} incidents in 30 days, transits at {x}% of their usual.` (leaving out a part the lane has no data for).
Sites: `{Site}, {Country}: the last radar pass, on {date}, read {fewer|more|about the usual} aircraft.` ("ships" for a port).

### 12.3 Empty states (`Absent`)

| `why` | Words |
|---|---|
| `not-watched` | "Not watched here. {What} comes from {source}, which does not cover {Name}." |
| `not-enough` | "Not enough to read. A reading needs two kinds of signal, and {App} has only {have} here." |
| `not-tested` | "Not yet tested. Shown as a context number until it passes its test (Guide)." |
| `provisional` | "Provisional. This theatre has no labelled history yet, so its level means little." |
| `late` | "{Source} is late: its newest day is {date}." |
| `switched-off` | "Reading not yet switched on. It turns on once its calm-day check passes (Guide)." |

## 13. Accessibility

The target stays WCAG 2.2 AA, checked by axe on every page in `smoke.mjs`, at laptop and phone size, in both themes. In
addition:

- Every new address in section 4.3 is added to `smoke.mjs`'s list, with a demo id for each kind and one country that is
  not enough to read.
- Tabs follow the ARIA tabs pattern: arrow keys move, Home and End jump, the panel is labelled. Check that `Tabs` does all
  three and fix it in K6 if not.
- A dossier takes focus on its heading when it opens and returns it to the control that opened it on Escape.
- Level, Now, role and sight always carry a word. The hatch's colour is checked at 3:1 against bare land and against each
  tint, in both themes; if a pair fails, raise its opacity until it passes and record the value in DESIGN.md.
- The map's `ChartTable` lists every tinted or hatched country with its level and sight in words.
- Places' table is a real `<table>` with `scope` headers, sortable headers are buttons with `aria-sort`.

## 14. Performance

| Item | Budget | Checked by |
|---|---|---|
| World's first load, scripts | today's size plus 15 KB gzipped at most | `smoke.mjs` script budget |
| The place chunk (shell, parts, country) | 60 KB gzipped | `vite build` report in the PR |
| `places.json` | 30 KB gzipped | `test_contract.py` |
| One country file | 100 KB gzipped | `test_contract.py` |
| `map/lanes.json` | 20 KB gzipped | `test_contract.py` |
| Build time added | 4 minutes | the PR's Actions log (6.11) |

- Place views load lazily, as pages do today. A row in Places or a country on the map starts fetching its file on
  `pointerenter` (react-query `prefetchQuery`), so the dossier usually opens from cache. This only fetches; it never
  delays or ignores a click.
- The 1,250 country addresses are the same app shell; `pages.py` must not inline data into them.

## 15. Tests

| Where | New tests |
|---|---|
| `kestrel/tests/test_countryfamilies.py` | `validate_country.FAMILIES` agrees with `countryfamilies.FAMILIES`; every METRICS key has a row |
| `kestrel/tests/test_countryreading.py` | the join rule on a fixture `signal_tests.json` (continent pass, continent fail, continent null to world, untested); deaths is always context; fewer than 2 domains gives `why`; a fixture with known z gives a known level |
| `kestrel/tests/test_countrynow.py` | one case per rule branch and per override; a stale hand entry is ignored |
| `kestrel/tests/test_tells.py` (new) | each place kind resolves its series; a place without 90 days is not watched; the roll-up names the member; today's theatre rows are unchanged |
| `kestrel/tests/test_lanes.py` | an incident inside a lane shape counts, one outside does not; a chokepoint box is used as is |
| `kestrel/tests/test_lead.py` | one case per template row; 160 characters is never passed; the app name comes from `brand.NAME` |
| `kestrel/tests/test_contract.py` | the demo render's new files validate against `kestrel/schema/`; the size budgets; every `PlaceRow.in` names a real theatre |
| `kestrel/tests/test_theatres.py` (extended) | no theatre id equals a view name (`places`, `lane`, `site`, `watchlist`, today's) |
| `web/tests/address.test.ts` | section 4.4's list |
| `web/tests/places.test.ts` (new) | filter and sort of a fixture `places.json`; the query string round trip; accent-insensitive search |
| `web/tests/follow.test.ts` (new) | old bare entries read as theatres; kind-prefixed entries round trip |
| `web/scripts/smoke.mjs` | the new addresses, both themes, both sizes; after K10, no visible "WarWatch" except the Guide's line |

The verify skill's `full` run must pass before every PR, and its `summary.txt` goes in the PR body, as AGENTS.md says.

## 16. Pull requests, in order

The rollout has four steps, as the proposal set them. Each PR below is small enough to review in one sitting, leaves the
live site working, and lists its acceptance checks. "Smoke unchanged" means `smoke.mjs` screenshots of every address that
existed before the PR match, except the ones the PR names. Every PR runs `verify.sh full` and pastes `summary.txt`.

### Step 1: places under today's name (from now to mid-January)

**K1. Groundwork in the engine.** `countryfamilies.py` (6.1), `brand.py` and `brand.ts` (11.1), `lead.py` (6.6, with the
country rows that need no reading yet), `places.json` (5.2), country files gain `contract`, `members`, `health`, `lead`,
`lanes`, `sites` (5.4), `kestrel/schema/`, `test_contract.py`.
Accept when: the demo render's `places.json` validates and holds every country, theatre, lane and site exactly once;
`test_countryfamilies.py` passes; no reader text changes (smoke unchanged); the largest live country file's size is in the
PR.

**K2. Country reading in shadow.** `countryreading.py` (6.2), `forward/country/reading.csv` with its chain added to
`forward-chain`, `Reading` in country files with `shown: false`, `tools/country-lines-check.py` and the first
`docs/COUNTRY_LINES.md`.
Accept when: the tests in section 15 pass; `forward-chain` verifies the new file; the report holds checks 1 to 3 as
`COUNTRY_LINES_PLAN.md` defines them, on the stated days; the build time added is in the PR; smoke unchanged.

**K2b. Switch the country level on.** Only if check 1 passed. Sets `reading_active` to 1 in `country_weights.json`. One
line. Merges when Anthony says so. World's board section "Places at Watch or above" (8.1) reads `brief.places.watch`, which K8
writes (empty until then). Its app part ships with this step or before it. The Record's Countries tab says that, once the level
is shown, how often each level came before an escalation week is counted as the record grows: that count
(`record.countries.before`, per level, from `forward/country/reading.csv` against the labelled weeks) ships with this step,
so the promise and the code arrive together.
As built (K2b): `reading_active` is 1, check 1 having passed (docs/COUNTRY_LINES.md). `brief.places.watch` rows carry
`level` and `in`; the board's "Places at Watch or above" sits above Theatres, grouped under each country's first theatre in
region order, and scrolls past 160 px on a laptop. `contract.country_before` gives `record.countries.before`: per level, the
days published with it, the days judged (their 30 days inside `ucdp_through`), and the days an escalation week followed.
Smoke keeps the hidden reading and the theatre tint rule as fixtures, and checks Iran's shown head.

**K3. Country Now.** `countrynow.py` (6.3), `config.COUNTRY_CONTEXT`, `config.COUNTRY_NOW_RULE = False`,
`tools/country-now-check.py` and the first `docs/COUNTRY_NOW.md`.
Accept when: one test per rule branch passes; the report lists every core member's rule word beside its hand word; smoke
unchanged. **K3b** sets `COUNTRY_NOW_RULE = True` after Anthony has read the list. In the same PR it sets
`config.COUNTRY_NOW_SINCE` to the day the rule comes on, so the switch is not read as 250 Now changes.
As built (K3b): `COUNTRY_NOW_RULE = True` and `COUNTRY_NOW_SINCE = "2026-12-21"`, after Anthony signed off the first list
on 20 December 2026. With the day after, country Now moves first seen on or before 22 December are the switch. The demo's
made-up moves are not quieted (`changes(..., quiet=False)`), so smoke still sees a country's Now change.

**K4. Tripwires by place, first part.** `tells.py` place fields, `evaluate_places`, `rollup` (written beside today's rows,
not shown), `forward/tells_place.csv`, the record's `places` section and `docs/TELLS.md` tables, for the tripwires whose
place series exist today (tankers, airspace by NOTAM, wave, bases, airlines by aircraft heard, leave).
Accept when: today's theatre tables in `docs/TELLS.md` are byte for byte unchanged; `forward-chain` verifies the new file;
the place tables are filled. **K4b, K4c…** add each re-binned series (departures' history, flights diverted, bizjets,
EASA bulletins by country, lane warnings, lane dark share) one per PR, each with its job's call budget and run time.

**K5. Sea lanes.** `tools/lanes-build.py`, `kestrel/data/lanes.geojson`, `lanes.py`, `lane/<id>.json`, `map/lanes.json`.
Accept when: all 16 lane files validate; the PR lists each lane's area; a fixture incident inside and one outside a shape
count correctly; smoke unchanged.

**K6. The place shell and the country dossier.** `routes.tsx` (7.1, first with no behaviour change, in its own commit),
`address.ts` (4.4), `place/shell.tsx`, `place/parts.tsx`, `place/country.tsx` with its five tabs, `?kit` entries for every
state of every new component, DESIGN.md's "Places" section, NAMING.md's rows marked "now".
Accept when: the address tests pass; smoke covers `/country/irq/`, its four tabs, a country that is not enough to read and
`/country/` (which becomes Places in K7, so here it shows today's list); every other address is smoke unchanged; axe is
clean; each country tab fits one screen at 1440 × 900 and 1280 × 800.

**K7. Places, theatres and sites as dossiers, the map.** `pages/places.tsx` (8.2), `place/theatre.tsx` with the members strip
(8.4), `place/site.tsx` (8.5) and `/base/` to `/site/` (4.5), `site/<id>.json` written beside `bases/`, the map's tint,
hatch, outlines and lanes layers (9), search over places (8.12), follow any place (8.12), the Places tab in `NAV`.
Accept when: Places' filters survive a reload through the address; search finds "Côte d'Ivoire" from "cote"; `/base/<id>/`
opens the site and Back leaves it in one step; the tint keeps today's theatre rule while `reading_active` is 0 and switches
to countries when it is 1 (both shown in the PR's screenshots, the second from a fixture); old follow entries still work.

**K8. Sea lanes, place signals, What changed, previews.** `place/lane.tsx` (8.6), place signals on the Signal page and the
place filter on Signals (8.7, 8.8), the daily snapshot and `changes` (5.9, 6.7), the Record's additions (8.10), place share
cards (6.10), `pages.py`'s new addresses and sitemap (6.9).
Accept when: the sitemap lists every country's Overview, every lane and every watched site; each page's og description
equals its `lead`; the card step's time and count are in the PR; smoke covers a lane and a place signal.

### Step 2: Kestrel opens (after the phase 5b sign-off, about 16 January 2027)

**K9. Theatres from their members.** Only when Anthony signs off phase 5b (PER_COUNTRY.md). Theatre pages read the
members' summed signals, show member shares (5.5) and rolled-up tripwires (`TRIPWIRES_BY_PLACE_PLAN.md`), and show the
eight provisional theatres as provisional (8.4). This PR follows THEATRE_ROUTES_PLAN.md, not this spec, for the model.

As built (K9, 21 December 2026): `theatrefrommembers.py` adds one series per route B family, summed over the core members
(`sum_<family>_<theatre>`, `basis` "summed"). A sum replaces its box series in the composite (`scored` False, `replacedBy`)
only where `data/member_tracks.json` lists the theatre for that family, the sum has the points to be scored, and a box it
stands for is scored (a box kept out by `catalog.ZERO_WEIGHT` or `NOT_TESTED`, such as IODA and OONI, keeps its sum out too). That file is
written by `tools/member-tracks.py` from the phase 3 gate (tracks at r >= 0.5), from GDELT's shared construction for
`news_conflict`, and, for IODA and Cloudflare, from theatres whose one box country is their only core member. Elsewhere the box
stays in the score (`basis` "box") and the sum is shown beside it, unscored (`context`). The Signals page says which each is.
The inactive chance model keeps reading the box series it was fitted on, replaced or not (`model.evidence`). Core members carry
`share` (each member's push in the warning families, domain-weighted, none without a warning). Tripwires with a place reading
are the roll-up (`tells.apply_rollup`), with `place`, `line` and the roll-up's own record (or `recordOf` "box" while it
has none); a rolled lamp lit before the switch is not news in the feed. `config.THEATRE_SUMS_SINCE` quiets theatre level and
tripwire moves that day and the next (`contract.level_items`, `placechanges`), and the feed carries one routine "method" item.
The 30-day trend draws no switch line: it is rebuilt from today's series, so all 30 days read the sums. The chance model stays inactive, and provisional theatres stay
provisional with no level. PER_COUNTRY.md records that `composite_level` changes meaning that day.

**K10. The rename.** Only after Anthony has settled the name's clearance (section 18, item 5). `brand.NAME` and `brand.ts` to "Kestrel"; the mark and wordmark (11.2); icons and manifest (11.3); the
share cards (11.4); the Guide's "formerly" line (8.11); NAMING.md version 2 (section 3); README's first line ("Kestrel,
formerly WarWatch"); `brand-literal` in `check-agent-text.py` (11.1); the smoke check for visible "WarWatch"; the live dot
in the health readout (8.12); the service worker's cache versions.
Accept when: no address shows "WarWatch" except the Guide's line; the favicon, touch icon and both maskable icons render
in the `?kit` icon row in both themes; a link preview shows the new card; the PR shows the header, a theatre and a country
in both themes at both sizes.
As built (K10, 21 December 2026): Anthony chose Kestrel on 21 December and asked for the rename on the current address, the
domain to follow in K11. `brand.NAME` is "Kestrel" and `brand.FORMER` "WarWatch" (the same in `brand.ts`); the Guide's line reads
"Kestrel was called WarWatch until December 2026". `web/scripts/icons.mjs` draws `favicon.svg` and `icon-maskable.svg` and renders
the PNGs. The service worker's caches are `ww-*-v2`. `brand-literal` scans the app, the engine's top-level modules, `web/index.html`,
`sw.js` and the manifest; comments say Kestrel too. The live dot was already in the health readout, so `Mark` only lost its `live` prop.

**K11. The domain.** Section 11.5. Only after Anthony has picked and bought the domain and set DNS (section 18, item 4).
Accept when: the ten old addresses' results are written in the PR; `robots.txt`, `sitemap.xml` and `feed.xml` carry the
domain.

### Step 3: numbers earn colour (later, its own plan)

The reading stays grey until a written plan shows skill: the country reading's check 2 (`COUNTRY_LINES_PLAN.md`) and the
theatre model's shifted control both passing. That plan is written before its run, like every other.

### Step 4: watchlist (later)

Section 8.13.

## 17. Improvements made while writing this spec

Each is already placed in a PR above. Listed here so a reviewer can see what goes beyond the approved proposal and why.

| Improvement | Why | PR |
|---|---|---|
| A route table replaces seven chains of route checks in `App.tsx` | Three new kinds of place would otherwise touch every chain; one table is testable | K6 |
| Every place opens as a dossier beside the map | Countries open as full pages today and theatres as panes; one shape is simpler to learn and to build | K6, K7 |
| One family list (`countryfamilies.py`) | Direction and kind lived in a numpy-only module; the page and the refit must read the same facts | K1 |
| One lead sentence writer (`lead.py`) | The page, card, preview, feed and bell each composed their own; now they cannot disagree | K1 |
| The app's name in one constant on each side | The rename becomes two lines, and a lint stops the old name coming back | K1, K10 |
| A contract version and JSON schemas for the new files | The app can tell a newer file from a broken one; the demo render is checked against the shapes | K1 |
| The join rule reads the signal tests already run, and UCDP deaths are always context | No new test is invented, and a signal is never tested against labels made from itself | K2 |
| "Reading not yet switched on" until the country gate passes | Colour must be earned, and visible lines are a level (section 2) | K2, K6 |
| Aerial tankers belong to countries, not sea lanes | They are aircraft; the proposal's table was wrong | K4 |
| Lane shapes from Natural Earth instead of theatre boxes | A box over the Red Sea also covers Egypt and Saudi Arabia's land and their warnings | K5 |
| Data health per place, and late families in the health readout | Say what is not seen, also when a feed is merely late | K1, K7 |
| A hatch where the app sees little | Silence must never read as calm on the map | K7 |
| Places with every filter in the address | A filtered list can be shared and survives a reload | K7 |
| Search reads one index of every place, accent-insensitive | One file, cached once, serves World, Places and search | K7 |
| Follow any place; notify on Now and tripwires too; old entries keep working | Countries are the unit now; a reader's settings must not be lost | K7 |
| "Start on" a followed place | A reader who watches one country should not have to find it each visit | K7 |
| What changed for every place, from a daily snapshot | Changes were per theatre only, and the build had no memory of yesterday's places | K8 |
| A sitemap with every country, and cards only where they matter | 250 pages become findable without making the card step slow | K8 |
| `bases/` written beside `site/` for 90 days | Old links and cached apps keep working through the rename | K7 |
| No hand-written counts in the description and manifest | "17 war theatres" was already out of date; counts come from data or are left out | K10 |
| The live dot lights once instead of pulsing | DESIGN.md says nothing loops | K10 |
| No theatre id may equal a view name | A theatre named `places` would hide a page | K6 |
| Neighbours ordered by name, never by reading | Readings are not ranked across places (section 2, rule 2) | K6 |
| One empty state component (`Absent`) | Six kinds of missing were written six ways | K6 |
| `?kit` entries for every state of every new component | A reviewer can see each state without hunting for live data | K6 onward |
| Size and build-time budgets with tests | 250 pages and files must not slow the build or the app | K1, K2 |

## 18. Decisions for Anthony

Anthony answered on 20 December 2026: 1, 2, 3 and 6 as recommended; 4 and 5 stay open.

1. **Sea lane readings.** Decided: no lane reading in this rollout. Lanes get signals and tripwires only; a lane reading
   needs its own plan (which signals, which calm days).
2. **Escalation weeks on country pages.** Decided: they stay unpublished, as COUNTRY_MODEL_PLAN.md says. The Record shows
   only how the levels fared before them.
3. **Country weights.** Decided: equal weights, as `COUNTRY_LINES_PLAN.md` says. A later change needs a dated section there.
4. **The domain.** Open. The first candidate, `kestrelwatch.org`, was not taken up. Anthony is looking at
   `kestrel.observer`: on 20 December 2026 the `.observer` registry's name servers answered that the name does not exist,
   so it is probably unregistered (a registry can still hold a short word back or price it as premium, so check the price
   at a registrar). K11 waits until a domain is bought; until then this spec writes it as "the domain".
5. **The trade mark.** Open: Anthony did not take the recommended register search. "Kestrel" is used by other products,
   so K10 waits for Anthony's call on how to handle the name's clearance.
6. **The sign-offs already written into the plans.** Decided as written: the country gate (K2b), the Now list (K3b), and
   phase 5b (K9).
