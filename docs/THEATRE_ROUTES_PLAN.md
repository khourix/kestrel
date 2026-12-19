# Phase 5b plan: theatre chances built from their countries

Written on 19 December 2026, before any theatre series was built from the country record and before either route was fitted.
It fixes the theatres, the labels, the evidence, the test and the choice between routes for phase 5b of PER_COUNTRY.md. Nothing
here changes after the first run. A change is a new dated section at the end that gives its reason, and the first run's numbers
stay in the report.

Phase 5a's gate failed on 19 December (COUNTRY_MODEL.md): country hit chances rank countries well but do no better when shifted
in time, while escalation-week chances pass. Under COUNTRY_MODEL_PLAN.md, route A as the spec drew it, from hit chances, would
wait. On 19 December Anthony chose instead to run route A on each member's escalation-week chance (see Route A). So both routes
run, and the rule that chooses between them is the spec's.

The page does not change in 5b. `forward/log.csv` and its siblings keep running as they are.

## What it builds

- `warwatch/data/theatres.json` gains eight provisional theatres (below). Each carries `"status": "provisional"` and
  `"opened": "2026-12-19"`. The 17 keep their members and roles.
- `warwatch/theatresums.py`, standard library only, builds each theatre's daily series from its core members' country record
  (the step 2 sums below). The fit and the build both call it, so they add up the same way.
- `warwatch/validate_theatres.py` runs both routes' tests and the choice between them. Like `validate.py`, it needs numpy, pandas and scipy and reads only
  committed data. It writes `docs/THEATRE_ROUTES.md` and, after a passing or failing run alike, `warwatch/data/theatre_weights.json`.
- `warwatch/theatremodel.py`, standard library only. The build calls it once a day: it appends one row per theatre, the 17 and
  the eight, to `forward/theatre/log.csv`. That file is hash-chained under the same rules as `forward/log.csv`, and its `active`
  column stays 0.

## The theatres

| Theatre | Core | Party | Spillover |
|---|---|---|---|
| Horn of Africa (`horn`) | ETH | ERI, SOM | |
| Lake Chad (`lake_chad`) | NGA, TCD, CMR | | NER |
| Central Sahel (`sahel`) | MLI, BFA, NER | | |
| Central African Republic (`car`) | CAF | | |
| Mozambique (`mozambique`) | MOZ | | |
| Myanmar (`myanmar`) | MMR | | |
| Afghanistan and Pakistan (`afpak`) | AFG, PAK | | |
| Thailand and Cambodia (`thai_cambodia`) | THA, KHM | | |

These are the spec's eight candidates with the members it proposed. Pakistan stays in South Asia too, and Niger is core in the
Sahel and spillover in Lake Chad. Eritrea and Somalia join the Horn as parties and stay spillover in Yemen, so Yemen's labels do
not change in this phase; Anthony's sign-off can move them. China, a party in Taiwan and the South China Sea, and Russia, a party
in Ukraine and Eastern Europe, already have those roles from phase 3. None of the eight has a sea lane yet.

Only theatres without `status` count as watched by the codebook. `validate_country.py` and `countrymodel.py` keep reading the 48
countries of the 17 as the codebook's countries, so the new members do not gain codebook labels for years the codebook never
watched.

## Labels

- **Member rule.** An event labels a theatre when `theatres.touches` says so (docs/THEATRES.md): force used in a core member or
  by one, by a member in a spillover member, on one of its lanes, or a party's named exercise on members' ground. An event counts
  once per theatre. A theatre-day is positive when such an event starts 1 to 30 days later, and the 30 days from an event's start
  onward are left out for every theatre it labelled.
- **Filing labels.** The theatre each event is filed under in `events.csv`, as today's model uses them, are scored for reference
  only, so route B can be read beside today's report. They do not choose anything.
- **Known days.** A theatre's labels are known from the day the codebook began to watch it: 1 January 2018 for the 17, the day
  it opened for a provisional theatre. Before that they are unknown, not zero. The eight new theatres therefore have no labelled
  history yet: they are neither fitted nor scored in 5b, and their chances are logged as provisional. Their signals have their
  whole history; their codebook history starts on the day they open.
- Labels end on the date in `events_through.txt`.

## Rows

One row per theatre per day, from 1 January 2018 to the labels' end. A row's evidence uses data through the day before (IMF
PortWatch's through eight days before, as in 5a).

## Evidence: the step 2 sums

The families are the 21 of the country model, with the same metrics and warning directions. Only core members count
(`sum_weights`, decided on 16 December). For each theatre and day:

- **Counts, and levels that add up.** News conflict and threats (English and translated), fires, military aircraft, aircraft
  heard, airspace warnings, incidents at sea, port calls; electricity demand, networks reachable by routing and by probes,
  Wikipedia views (both), headlines with words of force. The theatre's value is the sum over core members. The members that
  count on a scoring day are those with a reading of the metric among the points the score sees (the newest 450 days). A day
  enters the series only when every one of them has a reading that day, so a missing member never reads as a fall.
- **Shares.** Bad GPS and web interference are pooled: each member's share times its own denominator (aircraft heard, internet
  tests), added up, over the sum of those denominators. Today's minimums apply to the pool: 20 aircraft, 50 tests.
- **Ratios and point readings.** Web traffic and network traffic (each a ratio to the country's own usual) and night lights (the
  capital only) cannot be added. Each core member is scored on its own series, and the theatre takes the strongest warning.
- Each theatre series is scored the way the build scores a daily series: `stats.score_series` with its year baseline, the count
  noise floor for counts, one percentage point for shares, and none for levels. Evidence is the z in the warning direction, from
  0 to 5, and a family with no value reads 0, as in today's model. The vectorised scorer of 5a does this, and the same 2,000-cell
  check against `stats.score_series` runs on theatre series before the fit.
- Route B does not gate families by the 5a signal tests, as today's theatre model does not: the fit's weights, all zero or more,
  decide. The report gives each family's false alarms per hit on theatre labels.
- **Lanes are left out of the first run.** Their series (ship traffic, GNSS jamming boxes, maritime warnings) are still filed by
  theatre box in the build, not by lane. They join route B in a dated section once the catalog names them by lane. UKMTO's
  incidents, which the country record files under the nearest country, are in.
- VIEWS has no archive for the test years, as in 5a, so outside forecasts wait.

## The model (route B)

`validate.py`'s form, unchanged:
- a global intercept;
- an offset for each of the 17 theatres, pulled toward the global intercept (ridge 10);
- three conflict-history terms counted from the theatre's member-rule labels: events in the year before (divided by 3, capped
  at 1), in the three years before (divided by 5, capped at 1), and the log of the days since the latest (at most 3,650);
- the family weights times the evidence divided by 5, every weight zero or more, the ridge strength chosen from 0.3, 1, 3, 10,
  30 and 100 by out-of-sample Brier score.

The published chance is pulled toward the theatre's base rate and floored at a share of it (gamma and phi from `validate.py`'s
grid, fitted on earlier test years only, with its defaults for the first two). The base rate is the theatre's rate on training
rows, mixed with the pooled rate of the 17 at 1,000 pseudo-days. Intervals come from 40 refits on resampled theatre-years. The
bands stay Watch at 5%, Elevated at 10%, Critical at 25%.

One change from today: Iraq, the Gulf, Lebanon and Syria are full theatres in `theatres.json`, each with its own core, so each
gets its own offset like the others instead of pooling toward a parent.

A provisional theatre has no offset and no labelled history, so its chance is the global intercept, history terms that read "no
event in ten years", and the shared family weights on its own evidence, pulled toward the pooled base rate.

## The test

Rolling origin. Each test year from 2021 to 2026 is scored by a model fitted on the years before it only, from 2018, with a
30-day embargo. The spec named 2018 to 2026, but a year cannot be held out with nothing before it to fit on. 2021 to 2026 are
also `validate.py`'s test years, so today's model's report can be read beside this one. That is context, not a contest: the two
read different series.

Route B is scored on the 17 theatres with `validate.py`'s three gates:
- the Brier skill against each theatre's own base rate is above zero;
- the lower end of the 95% interval of the AUC is above 0.5, with theatre-years resampled 500 times;
- the AUC beats a control that shifts each theatre's chances in time (300 circular shifts, each at least 60 days): p below 0.05.

The report also gives each theatre's skill and AUC, the reliability table and bands, the same gates on filing labels, and the
family weights. Today's model fails the third gate (MODEL.md, p 0.18), so a failure there would not set route B behind it.

## Route A

The spec built route A from members' hit chances. Those failed phase 5a's gate, and Anthony chose on 19 December to use each
member's escalation-week chance, which passed, until a hit model passes. Escalation weeks are surges in UCDP's death count, not
codebook events, so route A's calibration on the theatre's own labels does the translating, and route A must still beat or tie
route B to count.

- **Members' chances.** Each core and spillover member's 30-day escalation-week chance from the country model, pulled toward
  its base rate as `countrymodel.py` publishes it. In the test, a member's chance on a day comes from the country model's fold
  that held that year out (fitted on earlier years only, as in 5a, with 5a's ridge strength), applied to that day's evidence and
  history, so it never sees the test year.
- **Weights.** Core 1, spillover 0.5 (`chance_weights`). Parties count through their acts chance in the spec, and acts failed
  its test in 5a, so parties weigh 0 in route A until an acts model passes.
- **Combining.** raw = 1 − Π(1 − w × p) over those members.
- **Calibration.** logit P = a + b × logit(raw): an a for each of the 17 theatres, pulled toward a shared a (ridge 10), and one
  b, all fitted on training theatre-days with the member-rule labels. A provisional theatre uses the shared a.
- **Published** the same way as route B: pulled toward the theatre's base rate with gamma and phi fitted on earlier test years.
- The same rows, test years, embargo and three gates as route B, on the 17 theatres.

## Choosing the route

When both routes have run on the same rows, the choice is the difference of their Brier scores on the 17 theatres, with a 95%
interval from 500 theatre-year resamples. If the interval leaves out zero, the better route wins. Otherwise the theatre chance
is an even blend of the two in log-odds. One choice covers every theatre, the provisional ones included. The side-by-side run
logs the chosen chance, and both routes beside it, whether or not they pass their gates; the report says which passed.

## Floor and drivers

The floor (a theatre's chance is never below its hottest core member's) waits. It was drawn for hit chances, which measure the
theatre's own kind of event; an escalation-week chance measures a death surge, and flooring a codebook chance at it would mix the
two. It returns when a hit model passes. The drivers are additive in log-odds: each logged row names the three terms, families,
history or members, that raised the chance most.

## The side-by-side run

From the first daily build after the merge, `theatremodel.py` appends one row per theatre a day to `forward/theatre/log.csv`:
date, theatre, provisional, the chosen route, p, lo, hi, base, level, route A's chance, route B's chance, the three top
drivers, active (0), model version, and the hash chain. It runs for four weeks beside today's `forward/log.csv`. After 28 days a short section of the report compares the two
for the 17 theatres: the days their levels differ, and by how much their chances move together.

## The gate

Phase 5b ends when Anthony signs off three things: the comparison (this report and the four weeks), the eight new theatres, and
their members. Nothing on the page switches until then; that is phase 5c.

## Left out of 5b

The page, the World map, the monthly script that proposes theatres to open or put to sleep, and the LLM's country shortlist wait
for 5c. Lanes and VIEWS wait as above.
