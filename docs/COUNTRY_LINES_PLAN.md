# Plan: a reading and a level for every country

Written on 19 December 2026, before any country reading was computed. It fixes which country signals join a country's
reading, how they are grouped and weighted, where the Watch, Elevated and Critical lines sit, and the checks that decide
whether country pages may show the level. Nothing here changes after the first run. A change is a new dated section at the
end that gives its reason, and the first run's numbers stay in the report (`docs/COUNTRY_LINES.md`).

This is method item 1 of the Kestrel spec (KESTREL_SPEC.md, section 6.2). Country pages show no reading and no
level until the calm-day check below passes.

## What it builds

- `warwatch/countryreading.py`, standard library only, like `engine.py`. For each country it turns the country record
  (`countrysignals.load`, the last 450 days of every family) into series rows in the shape `engine.theatre_composite` reads,
  scores each with `stats.score_series`, and calls `engine.theatre_composite(rows, iso3, WEIGHTS)`. It returns, per country:
  `reading` (0 to 100), `level`, `lines`, `pctl`, `zc`, `th`, `domains` (each live group's z and contribution), `firing`,
  `basis`, and the list of series that were read, left out, or shown as context. `run.py` calls it after `countrydata`.
- `forward/country/reading.csv`: the build appends one row per country per day (`day,iso3,reading,level,zc,live,active,hash`),
  hash-chained under the same rules as `forward/log.csv`. `active` stays 0 until the gate below passes. Nobody edits it by
  hand.
- `tools/country-lines-check.py` runs the checks below on committed data and writes `docs/COUNTRY_LINES.md`. It may use numpy.
- The contract adds the result to `data/v1/country/<iso3>.json` and a short form to `data/v1/countries.json`
  (KESTREL_SPEC.md, section 5). Until the gate passes, the app shows a country's signals and build-up strips
  but not its reading, lines or level (KESTREL_SPEC.md, section 2, rule 4).

## Series

Each country family becomes one series row with the theatre conventions of `catalog.SERIES`, so the engine treats a country
signal exactly as it treats the same source in a theatre. The direction and kind are the ones `validate_country.FAMILIES`
tested, so the reading uses the same warning direction the signal tests used.

| Family (`countrysignals.METRICS`) | Domain | Direction | Kind | Lagging (x0.25) |
|---|---|---|---|---|
| news_conflict, news_preforce, tr_conflict, tr_preforce | information | up | count | no |
| news_headlines, wiki_en, wiki_local | information | up | level | no |
| net_blocked | information | up | share | no |
| web_attacks | information | up | level | no |
| fires | geospatial | up | count | no |
| air_mil, airspace_warn, sea_incidents | geospatial | up | count | no |
| air_badgps | geospatial | up | share | no |
| air_aircraft | geospatial | down | count | no |
| net_bgp, net_ping, web_traffic, net_flows, lights | geospatial | down | level | no |
| deaths | geospatial | up | count | yes |
| port_calls | logistics | down | count | no |
| power_mean, no2 | logistics | down | level | no |
| news_events, tr_events, net_tests | none: sight only | | | |

Notes on the table:

- `fires` is the sum of the two FIRMS satellites per day, as the country page already shows it.
- `deaths` is UCDP's count, and escalation weeks are made from it. It can never pass a test against escalation weeks without
  testing itself, so it is a context number on every country, always, and never joins the reading. The row above records
  how it would be treated if a later plan finds a fair test.
- There is no financial or behavioral country family yet. Travel advice is a level the page shows in Context, not a daily
  series, and the markets families are theatre-wide. Country readings therefore use at most three domains: information,
  geospatial and logistics.

## The join rule

A family joins a country's reading only when its signal test passed where the country is. The test is the one already in
`warwatch/data/signal_tests.json` (written by `validate_country.py`): false alarms per hit below 1 at the best of the five
z lines, on escalation weeks.

1. Read the family's result for the country's continent (`country_weights.json`, `continent_of`).
2. If that continent's result is `null` (fewer than 20 weeks with a reading), read the world result.
3. `pass: true` joins. `pass: false` and `null` everywhere are context numbers: the page shows them with their usual and
   their SD, and they never move the reading or the level.
4. A family the file does not list (today `web_attacks` and `no2`) is not yet tested, so it is a context number too.

On 19 December 2026 that gives, by continent (for reference; the build reads the file each day):

- Joins everywhere: news_preforce, tr_preforce, fires, net_blocked, sea_incidents, air_aircraft.
- Joins except in Africa: news_conflict, tr_conflict.
- Joins except in Africa and North America: air_badgps.
- Joins except in South America: port_calls.
- Joins only in Asia: air_mil.
- Not yet tested, so context everywhere: airspace_warn, news_headlines, wiki_en, wiki_local, net_bgp, net_ping, web_traffic,
  net_flows, web_attacks, lights, power_mean, no2.

When `validate_country.py` is refitted and the file changes, the join list changes with it on the next build. That is the
rule working, not a change to this plan. The country page's Signals tab names the result each family took ("in the
reading", "context number", "not yet tested").

## Groups, weights and the minimum

- Redundancy groups, the OWA within a domain (orness 0.7, top 6, a lone group x0.7) and the weighted Mazziotta-Pareto index
  across domains are the engine's, unchanged.
- Weights: equal, 0.2 for each of the five domains in `config.DOMAINS`. Domains with no live series drop out of the index as
  they do for a theatre, so a country reading on three domains weighs each a third. Reason: no weights were ever fitted on
  countries, and the theatre weights (`docs/weights_1.0.0.csv`) were set for 17 theatres, most in the Middle East. Their
  mean would be a set no theatre was tested with. Equal weights are the plain default, and the calm-day check tests them.
- A country needs at least two live domains, the engine's rule. A country with fewer shows no reading and no level, and the
  page says which domains are missing ("Not enough to read: only the news is watched here").
- A series is live when `stats.score_series` returns a score, as for a theatre. A family whose newest value is older than 7
  days is not live that day.

## The lines

The lines are the engine's calm-world simulation (`engine.thresholds`), run on each country's own shape: its live domains,
their groups and the weights above. The 90th, 95th and 99th percentiles of the simulated composite are the Watch, Elevated
and Critical lines, `NULL_N` 2000 draws, `SEED` 20261007, the calm-day z quantiles in `data/null_z.json`. Countries that
share a shape share their lines (the engine caches by shape). No line is set by hand and no country gets its own tuning.

## The checks

All checks use only committed data, score each day from data up to that day (no look-ahead), and run on every Wednesday
from 1 April 2024 to 30 November 2026. April 2024 is when the aircraft, IODA and Radar records all exist.

**Calm days.** A country-day is calm when no escalation week (`escalation_weeks.csv`, the rule in COUNTRY_MODEL_PLAN.md)
starts in the 28 days before it or the 56 days after it, and the country's UCDP deaths in the 28 days up to it are fewer
than 25.

**Check 1, the level means what it says (the gate).** On calm country-days with a reading:

- the share at Watch or above is between 5% and 15% (10% by construction if country z behaves like theatre z);
- the share at Critical is 3% or less;
- no continent with at least 2,000 calm country-days has more than 25% at Watch or above.

**Check 2, the reading before escalation weeks (reported, not a gate).** The AUC of the reading on country-days 1 to 30 days
before an escalation week against calm country-days, with a 95% interval by country blocks, and the shifted control of
COUNTRY_MODEL_PLAN.md (the same readings moved by 365 days). This is the evidence step 3 of the rollout will need before the
reading may leave grey (KESTREL_SPEC.md, section 16). This plan does not give the number colour.

**Check 3, agreement with today's theatres (reported).** For the seven theatres that are one country (Iran, Iraq, Lebanon,
Syria, Libya, Taiwan, DR Congo), the share of days on which the country's level equals the theatre's live level. They read
different series, so disagreement is expected; the report lists the ten largest gaps so a reader can see why.

## The gate

Check 1 passes: the build sets `active` to 1 in `forward/country/reading.csv` from the next day, and country pages show the
reading with its lines and the level with its level colour (Watch z2, Elevated z3, Critical crit), the same rule theatres
follow. The reading stays grey.

Check 1 fails: country pages show no reading and no level. One fallback is allowed, written here before the first run: fit one pooled
calibration `(mu, kappa)` for `engine.thresholds` on calm country-days from 1 April 2024 to 31 March 2025, then rerun check 1
on calm days from 1 April 2025 to 30 November 2026 only. If that passes, the build uses the pooled calibration. If it fails
too, the level stays in shadow and a dated section here says what comes next.

## Left out

- Country weights fitted on countries. They need a plan of their own and enough escalation weeks per continent.
- A lane reading. Sea lanes show their signals and tripwires but no reading (KESTREL_SPEC.md, section 8.6).
- Theatre readings built from their members. That is phase 5b's route B, logged in shadow since 19 December
  (THEATRE_ROUTES_PLAN.md). A theatre's page keeps today's reading until Anthony signs off phase 5b.

## 20 December 2026: two changes after the first run

Written after the first run and its fallback (both kept in `docs/COUNTRY_LINES.md` as they were), and before the checks run
again.

**The fallback's objective.** The section above names the fallback's fit window but not what the fit minimises. The first
run chose it after check 1 had failed, so it is written down here. The pooled `(mu, kappa)` is the pair whose shares of calm
country-days above the Watch, Elevated and Critical lines come closest to 10%, 5% and 1%, in squared relative error, found on
a grid in steps of 0.1 and then 0.01 around the best pair. The reason: the lines are defined as the 90th, 95th and 99th
percentiles of the calm world, so matching those shares on calm days is the lines' own definition, not a tuning toward the
gate's 5% to 15%.

**The live rule.** A family whose points in the window it is scored on hold one value all through is not live. For a count,
that is a window of zeros: the source never saw anything there. Found in review, not prompted by any check's result (the
fallback had already passed). Under the old rule a count family reads a read day with no row as 0, so a source that never
sees a place scored z 0 every day and counted as a live domain: on the record of 20 December, 55 of 250 places had a reading
only from such windows, among them Bouvet Island and Heard Island, where nobody lives, Tuvalu, and Malta, which the aircraft
source does not cover. This plan's own words ("Not enough to read: only the news is watched here") and KESTREL_SPEC.md
section 12.2 need places that cannot be read, and a source that never sees a place is not watching it. The rule applies in
`countryreading.rows()`, so the build, the trend and the checks' `asof` scoring all use it.

**What runs next.** Every country is scored again under the amended rule and check 1 runs again on the same days. If it
fails, the same one fallback runs, with the same fit window and the objective above. If that fails too, the level stays in
shadow and a dated section here says what comes next. Checks 2 and 3 are reported as before, check 3 also under the
calibration when the build uses one.
