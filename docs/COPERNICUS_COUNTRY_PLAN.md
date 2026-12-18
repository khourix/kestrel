# Copernicus per country: test plan

Fixed on 2026-12-13, before any per-country result below is read. The result goes in
[COPERNICUS_COUNTRY.md](COPERNICUS_COUNTRY.md), written by `warwatch/studies/sarcountry.py`.

## Why

The country pages now hold every feed per country (PER_COUNTRY.md), and phase 5 will score signals per
country before building a theatre from its countries. Radar vessel presence (Sentinel-1 detections served by
Global Fishing Watch) is the one back-filled fast feed that clears the single-feed bar at theatre level
(BACKTEST_FASTFEEDS.md: AUC 0.526, interval 0.510 to 0.592, NSR 0.58). This test asks whether it holds when the
box is a country's own waters and the events are that country's own.

## Data

- **Events:** `warwatch/data/events.csv`, each with the countries where it happened in
  `warwatch/data/event_countries.csv` (`where`, ISO2 codes, the first being the main one). An event counts for
  every country in its `where`. The country column was assigned by hand from each description before this test.
- **Series:** for each country in any `where` that has an exclusive economic zone in GFW's `public-eez-areas`
  (matched on ISO3), daily Sentinel-1 vessel detections in that zone from `public-global-sar-presence:latest`,
  2017-01-01 to the newest day GFW serves, 90 days a call. A day with no rows is 0, as in `sources_fast.cmd_gfw`.
  Zones of one country are added up. Files: `backfill/data/country_sar/<ISO2>.csv`.

## Method (as `fastfeeds.py`, per country)

- Each day is scored point in time with `stats.score_series(..., "daily")` on at most `validate.KEEP` points,
  with **four days of publication delay** (GFW posts about four days late; the theatre-level result did not change
  between one and six days).
- Direction: down (fewer vessels is the warning), as declared in `fastfeeds.DOWN`.
- Labels per country: a day is positive when an event in that country follows in 1 to 30 days; the 30 days after
  an event in that country are left out; all other scored days are calm. Days from 2018-01-01.
- AUC within country, averaged over countries with at least 20 positive days and 100 calm days, weighted by
  positive days; 95% interval by resampling country-years (300 draws, `validate.cluster_boot_auc` on
  within-country percentile ranks).
- Hit: the trailing 30-day maximum of max(0, -z), clipped at 5, read the day before the event, reached 2.
  False alarm: share of calm days where that trailing maximum reached 2. NSR = false alarm / hit.

## Pass rule

Passes when the lower end of the AUC interval is above 0.5 **and** NSR is below 1, the same bar as the theatre
test. Reported beside it: the theatre-level numbers above, the per-country AUCs, and the result on events
dated 2024 or later alone (a check, not part of the rule).

## What follows

- Pass: per-country radar vessel presence for every coastal country goes into PER_COUNTRY.md phase 4 (GFW by
  zone), shown on the country page and counted in the coverage grade as a satellite signal that works there.
  It stays out of the probability model until the model's own gates are run with it.
- Fail: it stays at theatre level only, and no per-country GFW collector is built for it.

## Recorded alongside (already read, not part of this plan)

The base watch re-scored with each pass known one day after it was taken (the live lag is a median of about
20 hours through Planetary Computer) was read on 2026-12-13 before this plan: p 0.176, so the two-pass rule does
not pass at a one-day lag. It is recorded in COPERNICUS_COUNTRY.md from `sarcountry.py baselag` so it can be
re-run, and it is the reason for the faster Sentinel-1 source (`basewatch.py`, `WARWATCH_S1_SOURCE=cdse`). From 18 December 2026 the
imagery job runs that source in compare mode first, under a rule written before the comparison (CDSE_S1_PLAN.md).
