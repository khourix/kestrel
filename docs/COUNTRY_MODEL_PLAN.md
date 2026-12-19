# Phase 5a plan: country chances in shadow

Written on 18 December 2026, before any escalation week was counted and before any country model was fitted. It fixes the
labels, the evidence, the test and the gate for phase 5a of PER_COUNTRY.md. Nothing here changes after the first run. A change
is a new dated section at the end that gives its reason, and the first run's numbers stay in the report.

Phase 5a gives every country a 30-day chance and writes it to its own forward record. The page does not change. The gate at
the end decides whether phase 5b may build theatre chances from these country chances.

## What it builds

- `warwatch/escalation.py` reads UCDP's deaths in the country record and writes `warwatch/data/escalation_weeks.csv`. It
  rebuilds the whole file each time from the record, so the file is never edited by hand.
- `warwatch/validate_country.py` builds the evidence table, runs the test below, writes `docs/COUNTRY_MODEL.md` and, after a
  passing or failing run alike, `warwatch/data/country_weights.json` and `warwatch/data/signal_tests.json`. Like
  `validate.py`, it needs numpy, pandas and scipy, and it reads only committed data.
- `warwatch/countrymodel.py` uses only the standard library. The build calls it once a day: it reads the weights and the
  country record and appends one row per country to `forward/country/log.csv`. That file is hash-chained under the same rules
  as `forward/log.csv`. Its `active` column stays 0 until the gate below passes and Anthony moves the page to phase 5b.

## Labels

Three targets. Each is a country-day that is positive when its event starts 1 to 30 days later. The 30 days from an event's
start onward are left out for that country, as the theatre model does, so a war that is already under way does not count as
a success. A day whose 30-day window is not wholly inside the labels' end date is left out too.

1. **Hit (codebook).** An event in `events.csv` whose `where` list in `event_scope.csv` holds the country. The codebook has
   watched only the theatres, so this target has rows only for the 48 countries that `theatres.json` lists in any role. For
   every other country these labels are unknown, not zero. The labels end on the date in `events_through.txt`. This is the
   chance a country page will show.
2. **Acts (codebook).** The same, with the `acting` list, for the same 48 countries. A country that uses force abroad
   raises its theatre's chance in route A of phase 5b. It is fitted and reported here, and it does not count for the gate.
3. **Escalation week (UCDP), used for training only and never published.**
   - The count is UCDP's best estimate of deaths in organised violence: the country record's `deaths`, which covers
     state-based, non-state and one-sided violence, in UCDP's own country as `countrysignals` assigns it.
   - Weeks run Monday to Sunday.
   - A week is an escalation week when its deaths are at least 25 and also at least three times the median weekly deaths of
     the 52 weeks before it. A week needs those 52 weeks inside UCDP's record, so the first weeks that can qualify are in
     January 1990.
   - The event date is the week's Monday. Escalation labels exist for all 250 countries, because UCDP covers the world: a
     country with no UCDP row had no deaths that UCDP recorded. They end on the last day the record has read from UCDP.

The thresholds (25 deaths, three times the median, 52 weeks, weeks from Monday) are fixed here and were chosen before the data
was read, from the spec of 14 December.

## Rows

One row per country for each Monday from 6 January 2014 to the labels' end. Daily rows would add little, because neighbouring
days carry nearly the same evidence and the same label, and they would make the table seven times larger. The theatre model
keeps its daily rows. A Monday row's evidence uses data through the day before (one day's lag), and IMF PortWatch's data through
eight days before, because PortWatch posts a week at a time.

## Evidence

Each family is one metric from the country record. Its value is that metric's z-score, scored the way the build scores a daily
series (`stats.score_series` with its year baseline, which leaves out the newest 30 days, compares a 7-day mean, uses a
modified z and caps it at 5). Counts use the "count" noise floor, shares a floor of one percentage point, and levels no floor.
The evidence is the z in the family's warning direction, from 0 to 5. A family with no reading that day reads 0, as in the
theatre model. The table computes this in a vectorised form. A check compares that form with `stats.score_series` on 2,000
random cells, and the run stops if any of them differ by more than 1e-6.

| Warning direction | Families |
|---|---|
| Up | material conflict in the news and in other-language news, threats and shows of force in both, fires, military aircraft, aircraft with bad GPS, web tests interfered with, airspace warnings, crisis headlines, incidents at sea, Wikipedia page views (English and local) |
| Down | aircraft heard, internet routing and probing (IODA), web traffic and network flows (Radar), port calls, night lights, electricity demand |

Left out: news events of every kind and internet tests, which measure how much WarWatch can see rather than trouble; all
NOTAMs; the four aircraft kinds, which are inside military aircraft; nitrogen dioxide, which has no agreed direction; and UCDP's
deaths, which make the labels and enter as conflict history instead. A family enters the fit once it has 5,000 training rows
with a reading. Families that started in 2024 or later will have few rows before the last test year, so expect them to carry
little weight in this first run.

**Signal tests.** A family counts for a country only where it passed its test for that country's continent (the `continent`
column of `countries.csv`).
- The test uses the escalation target on training rows only, so the years being tested stay unseen.
- At the best of the thresholds 1, 1.5, 2, 2.5 and 3, the false-alarm rate divided by the hit rate must be below 1.
- The test needs at least 20 escalation weeks with a reading in that continent. With fewer, the family's worldwide test
  decides.
- Where a family has not passed, its evidence reads 0.
- The final fit's results are written to `signal_tests.json`, which a later change lets the coverage grade read.

**Conflict history** comes from UCDP for every country, known 60 days late because UCDP publishes a month at a time, one to two
months behind:
- escalation weeks that started in the year before, divided by 3 and capped at 1;
- escalation weeks that started in the three years before, divided by 5 and capped at 1;
- the log of the days since the latest escalation week (at most 3,650), divided by the log of 3,650;
- the log of one plus the deaths in the 365 days before, divided by the log of 10,001 and capped at 1.

## The model

The log-odds of each target is a sum of these terms:
- an intercept for the target;
- an offset for the continent, pulled toward 0 (ridge 10);
- an offset for the country, pulled toward its continent's (ridge 10);
- the four history terms (ridge 1);
- the family weights times the evidence divided by 5. Every weight is zero or more.

Hit and escalation are fitted together. They share the family weights, the history terms and the country offsets, and each has
its own intercept. This is how civil wars such as Ethiopia's, which the codebook never labelled, teach the weights and give
countries outside the theatres an offset of their own. Acts is fitted alone, with its own weights. The ridge strength on the
family weights is chosen from 0.3, 1, 3, 10, 30 and 100 by out-of-sample Brier score on the hit target. The published chance is
pulled toward the country's base rate and floored at a share of it (gamma and phi, from the same grid as `validate.py`, fitted on
earlier test years only). The base rate is the country's rate on training rows, mixed with its continent's rate at 150
pseudo-weeks. The intervals come from 40 refits on resampled country-years. The level bands stay those of the theatre model:
Watch at 5%, Elevated at 10%, Critical at 25%.

## The test

Rolling origin. Each test year from 2019 to 2026 is scored by a model fitted on the years before it only, from 2014. Training
rows whose label window reaches into the test year are dropped (a 30-day embargo).

## The gate

Two parts must both pass, each on out-of-sample rows:

1. **Hit, on the 48 countries the codebook watched.**
2. **Escalation weeks, on every country.**

Each part uses the three gates of `validate.py`:
- the Brier skill against each country's own base rate is above zero;
- the lower end of the 95% interval of the AUC is above 0.5, with country-years resampled 500 times;
- the AUC beats a control that shifts each country's chances in time (300 circular shifts per country, each at least 8 weeks):
  p must be below 0.05.

When both parts pass, phase 5a's gate in the spec has passed: `validate_country.py` passes the country model on country-years.
The forward record keeps running either way. When either part fails, country chances stay in shadow, the report says which
gate failed and by how much, and phase 5b's route A waits. A failure is not fixed by changing these rules. A new idea is a new
dated section and a new run, and the failed run stays in the report.

The report also gives the acts target's three gates, the hit target's reliability table and bands, results for each continent,
the signal tests, and the family weights. It also lists the escalation weeks of the last 12 months beside the codebook events,
as candidates for the weekly review that the spec proposes. Adding one to `events.csv` stays a step by hand under the codebook.

## Left out of 5a

VIEWS and UCDP's outlook, the second pull on the intercepts in the spec, have no archive in the repository for the test years,
so they cannot be tested. They wait until the lake's own copies have a year of history. Markets wait for 5b. So do theatre
chances, the coverage grade's use of the signal tests, and any change to a page.

## 19 December 2026: a labelling error in the first run

The first run read the hit and acts labels as zero for 2014 to 2017. The codebook begins in January 2018 (`docs/EVENTS.md`), so
it did not watch those years, and the rule above already says codebook labels are unknown, not zero, where the codebook did not
watch. This is a fix to the code so that it follows that rule, not a new rule: `validate_country.py` now marks hit and acts rows
unknown before 1 January 2018. Escalation-week labels are unchanged, because UCDP covers those years.

The test years, 2019 to 2026, were labelled correctly in the first run. The training rows of every fold were not, so every fitted
model and every gate changed. The corrected run fails the gate: hit's AUC no longer beats chances shifted in time (p 0.22,
needed below 0.05). As the gate section says, country chances stay in shadow and phase 5b's route A waits. The first run's
numbers stay in the report, and the model's version moves from 0.1.0 to 0.1.1 so the forward record can tell the two apart.
