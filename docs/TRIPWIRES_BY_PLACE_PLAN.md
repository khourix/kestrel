# Plan: tripwires that belong to a place

Written on 19 December 2026, before any tripwire was replayed on a country, a sea lane or a site. It fixes which place each
tripwire belongs to, the series each needs there, how its record is counted, and how a theatre's tripwires are rolled up
from its places. The rules themselves (`tells.TELLS`: thresholds, windows, episodes) do not change. Nothing here changes after
the first run. A change is a new dated section at the end that gives its reason, and the first replay's numbers stay in the
report (`docs/TELLS.md`, which the replay already writes).

This is method item 3 of the Kestrel spec (KESTREL_SPEC.md, section 6.4).

## Why

A tripwire is a costly act that someone takes in one place: an embassy orders staff home from one country, aerial tankers
park over one country, warnings go out for one stretch of sea, aircraft leave one base. Today each is counted over a
theatre's whole box, so a tanker surge over Qatar fires the Iran theatre's tripwire, and a theatre's record mixes places.
Counting each at its own place lets a country page show its own tripwires and lets a theatre say which member set one off.

## Which place each tripwire belongs to

| Tripwire (`id`, short name) | Place | Series at the place | Exists today |
|---|---|---|---|
| departure (Embassy drawdown) | country | `state_dep.<iso3>`: 1 on days the US has an ordered or authorised departure | Live: yes, `sources.state_departures` with one code. History: the weekly archive copies, reread per country |
| leave (Advisories raised) | country | `state.<iso3>` (US level) and `fcdo.<iso3>` (UK change times) | Yes: the advisory rows `countrydata` reads, and the lake's daily `travel_uk` file |
| airlines (Airliners thin out) | country | `air_aircraft.<iso3>` (country record) or `flights_dep.<iso3>` | Aircraft heard: yes, from February 2022. Departures: re-bin the adsb.lol archive by airport country |
| tankers (Tankers forward) | country | `air_tanker.<iso3>`: aerial tankers in the country's airspace per day | Yes: the `adsb` country backfill counts tankers by kind, from 20 March 2024 |
| airspace (Airspace closed) | country | `czib.<iso3>` and `airspace_warn.<iso3>` | NOTAMs: yes, from the first pull. EASA bulletins: build by the countries each bulletin names |
| diverted (Flights diverted) | country | `flights_div.<iso3>`, `flights_turnback.<iso3>` by destination airport | Re-bin the adsb.lol archive by airport country |
| bizjets (Bizjets fly out) | country | `bizjet_out.<iso3>` by departure airport | Re-bin the adsb.lol archive by airport country |
| wave (Strike waves) | country | `tzeva_israel` on ISR, `uaair_ukraine` on UKR | Yes: the same series, given to their countries |
| civil (Civil defence) | country | none | Not watched, as today |
| sea (Sea firing warnings) | sea lane | `navwarn.<lane>`, `msa.<lane>`, `jcg.<lane>`: warnings whose area touches the lane | Re-bin the warnings by lane shape |
| dark (Ships go dark) | sea lane | `darkshare.<lane>` | Re-bin the radar passes the GFW job already reads, where they cover the lane |
| bases (Bases emptying) | site | `bases_out.<site>`, `bases_in.<site>` | Yes: each watched site's own reading, before the theatre sums |

Notes:

- Aerial tankers are aircraft, so "Tankers forward" belongs to countries. The approved proposal listed it under sea lanes by
  mistake; this table corrects it.
- Lane shapes: the six chokepoints keep the boxes in `theatres.json`. The ten seas get shapes from Natural Earth's marine
  polygons (public domain), clipped to 200 nautical miles from the listed shores, written once to `warwatch/data/lanes.geojson`
  by `tools/lanes-build.py`, and committed. A warning or a radar pass counts on every lane its area touches.
- A place watches a tripwire when its series has at least 90 days of data before the day. A place that does not watch it
  shows "Not watched here", never "off".
- Series ids use a dot between the source and the place (`air_tanker.irq`, `navwarn.red_sea`, `bases_out.al_udeid`), as the
  country signal ids do (KESTREL_SPEC.md, section 4.3). Theatre ids keep their underscore form, so the two never collide.

## The record

`python3 warwatch/tells.py record` already replays every rule over the stored history. It gains one pass per place kind:

- **Country tripwires.** A hit is a firing followed within 7 days by an event in `events.csv` whose `where` list in
  `event_scope.csv` holds the country. Countries outside the codebook's 48 have no event labels, so their record is "no
  events watched here" and only their firing count is shown.
- **Lane tripwires.** A hit is a firing followed within 7 days by an event whose `areas` list (lane ids) holds the lane.
- **Site tripwires.** A hit is as today for bases: an event in the site's theatre within 7 days.
- Episodes, the 7-day window and the 7 quiet days are the ones in `tells.py` (`WINDOW`, `QUIET`).

The record adds a `places` section to `warwatch/data/tells_record.json`:
`{tell: {kind: {"places": n watched, "episodes", "hits", "without", "days"}}}`, and per place
`{tell: {place: {"episodes", "hits", "without", "first"}}}` for the page. `docs/TELLS.md` gains a table per place kind.

## Rolling a theatre up from its places

A theatre's tripwire is on when it is on for any of its core members (country tripwires), any of its lanes (lane tripwires),
or any of its watched sites (site tripwires). The row names the place: "On in Qatar since 12 Dec". Parties and neighbours
do not set a theatre's tripwire; their pages show their own.

The replay writes, for each of the 17 theatres and each tripwire, today's theatre-box version beside the roll-up over the
same years: episodes, hits and firings without an event, in `docs/TELLS.md`. This comparison is reported, not a gate: a
tripwire never sets a level, and each shows its own record. Theatre pages switch to the roll-up together with the rest of
phase 5b, when Anthony signs it off (THEATRE_ROUTES_PLAN.md). Until then theatre pages keep today's tripwires and country,
lane and site pages show their own.

## The forward record

The build appends to `forward/tells_place.csv`, hash-chained like `forward/tells.csv`: one row per place and tripwire that
is on that day (`day,kind,place,tell,src`), and one closing row per day (`day,*,*,*,`) so a day with nothing on is told
apart from a day not run. Nobody edits it by hand.

## Left out

- New rules or new thresholds. A rule tuned on places would need its own plan.
- Civil-defence notices. Still not watched.
- Lane tripwires for lanes no radar pass covers. They stay "Not watched here" until a GFW budget for them is set.
