# Country readings: the checks

Written by `tools/country-lines-check.py` on 2026-12-20, on committed data, under the rules of `COUNTRY_LINES_PLAN.md`
(written on 19 December 2026, before any country reading was computed) with its section of 20 December 2026: a family
whose window holds one value all through (for a count, all zeros) is not live. Nothing in this report is edited by hand;
rerun the tool to rewrite it. The first run, under the original live rule, is kept unchanged at the end.

Days: every Wednesday from 2024-04-01 to 2026-11-30, every country in `countries.csv` (250), each scored as the build would
have scored it that day (each family from its points up to the day minus its usual delay). Equal weights, the engine's
calm-world lines on each country's own shape, the join rule on `signal_tests.json` as committed.

UCDP is published through 2026-10-31, so a day's 56 days after are known only up to 2026-09-05. Later days are neither
calm nor positive here; they count again when UCDP's next months are in.

## Check 1: the level means what it says (the gate)

Calm country-days with a reading: **24,346** (3,668 calm country-days had no reading: fewer than two live domains).

| Test | Result | Rule | Pass |
|---|---|---|---|
| Share at Watch or above | 5.9% (1,436) | 5% to 15% | yes |
| Share at Critical | 0.9% (215) | 3% or less | yes |
| Worst continent with at least 2,000 calm country-days, at Watch or above | AS: 8.8% of 4,938 | 25% or less | yes |

By continent (calm country-days with a reading, and the share at Watch or above):

| Continent | Calm country-days | At Watch or above |
|---|---|---|
| AF | 5,638 | 6.9% |
| AN | 125 | 1.6% |
| AS | 4,938 | 8.8% |
| EU | 5,457 | 4.0% |
| NA | 4,300 | 5.2% |
| OC | 2,623 | 2.7% |
| SA | 1,265 | 7.8% |

**Check 1 passes.** By the plan, the gate PR (K2b) may set `reading_active` to 1, after Anthony says so.

## Check 2: the reading before escalation weeks (reported, not a gate)

AUC of the reading on country-days 1 to 30 days before an escalation week starts, against calm country-days, with a
95% interval from 1000 resamples of countries. The shifted control pairs each day's label with the same country's
reading 365 days earlier; a reading with skill should beat it.

| | AUC | 95% interval | Positive country-days | Calm country-days |
|---|---|---|---|---|
| Reading | 0.572 | 0.530 to 0.624 | 1,206 | 24,346 |
| Shifted control (365 days) | 0.565 | 0.532 to 0.598 | 1,203 | 24,365 |

This is evidence for step 3 of the rollout (KESTREL_SPEC.md, section 16). It gives the reading no colour.

A caveat for that step: `signal_tests.json`, which decides the join rule, was fitted on years that overlap these days,
so this AUC is if anything optimistic.

## Check 3: agreement with today's theatres (reported)

The seven theatres that are one country, on the Wednesdays on which both the country reading and the theatre's live
level (`forward/log.csv`, which begins on 7 October 2026) exist. They read different series, so disagreement is expected.

| Theatre | Country | Same level | Days |
|---|---|---|---|
| iran | IRN | 87.5% | 8 |
| iraq | IRQ | 100.0% | 7 |
| lebanon | LBN | 100.0% | 7 |
| syria | SYR | 100.0% | 7 |
| libya | LBY | 87.5% | 8 |
| taiwan | TWN | 100.0% | 8 |
| drc | COD | 100.0% | 8 |

The largest gaps (steps between the two levels), of 2 days on which they differ:

| Day | Theatre | Theatre level | Country level | Country reading |
|---|---|---|---|---|
| 2026-10-07 | iran | Critical | Normal | 1.0 |
| 2026-10-07 | libya | Elevated | Normal | 1.9 |

## First run, 20 December 2026 (the original live rule)

Written by `tools/country-lines-check.py` on 2026-12-20, on committed data, under the rules of `COUNTRY_LINES_PLAN.md`
(written on 19 December 2026, before any country reading was computed). Nothing in this report is edited by hand; rerun
the tool to rewrite it.

Days: every Wednesday from 2024-04-01 to 2026-11-30, every country in `countries.csv` (250), each scored as the build would
have scored it that day (each family from its points up to the day minus its usual delay). Equal weights, the engine's
calm-world lines on each country's own shape, the join rule on `signal_tests.json` as committed.

UCDP is published through 2026-10-31, so a day's 56 days after are known only up to 2026-09-05. Later days are neither
calm nor positive here; they count again when UCDP's next months are in.

### Check 1: the level means what it says (the gate)

Calm country-days with a reading: **27,927** (87 calm country-days had no reading: fewer than two live domains).

| Test | Result | Rule | Pass |
|---|---|---|---|
| Share at Watch or above | 4.6% (1,283) | 5% to 15% | no |
| Share at Critical | 0.7% (206) | 3% or less | yes |
| Worst continent with at least 2,000 calm country-days, at Watch or above | AS: 7.3% of 5,192 | 25% or less | yes |

By continent (calm country-days with a reading, and the share at Watch or above):

| Continent | Calm country-days | At Watch or above |
|---|---|---|
| AF | 5,769 | 5.5% |
| AN | 625 | 0.3% |
| AS | 5,192 | 7.3% |
| EU | 6,461 | 3.4% |
| NA | 4,951 | 4.4% |
| OC | 3,520 | 1.7% |
| SA | 1,409 | 6.4% |

**Check 1 fails.** By the plan, country pages show no reading and no level. The one fallback written before the run (a pooled calibration fitted on 1 April 2024 to 31 March 2025, checked on the days after) is the next step.

### Check 2: the reading before escalation weeks (reported, not a gate)

AUC of the reading on country-days 1 to 30 days before an escalation week starts, against calm country-days, with a
95% interval from 1000 resamples of countries. The shifted control pairs each day's label with the same country's
reading 365 days earlier; a reading with skill should beat it.

| | AUC | 95% interval | Positive country-days | Calm country-days |
|---|---|---|---|---|
| Reading | 0.678 | 0.635 to 0.720 | 1,206 | 27,927 |
| Shifted control (365 days) | 0.672 | 0.639 to 0.706 | 1,203 | 27,930 |

This is evidence for step 3 of the rollout (KESTREL_SPEC.md, section 16). It gives the reading no colour.

### Check 3: agreement with today's theatres (reported)

The seven theatres that are one country, on the Wednesdays on which both the country reading and the theatre's live
level (`forward/log.csv`, which begins on 7 October 2026) exist. They read different series, so disagreement is expected.

| Theatre | Country | Same level | Days |
|---|---|---|---|
| iran | IRN | 87.5% | 8 |
| iraq | IRQ | 100.0% | 7 |
| lebanon | LBN | 100.0% | 7 |
| syria | SYR | 100.0% | 7 |
| libya | LBY | 87.5% | 8 |
| taiwan | TWN | 100.0% | 8 |
| drc | COD | 100.0% | 8 |

The largest gaps (steps between the two levels), of 2 days on which they differ:

| Day | Theatre | Theatre level | Country level | Country reading |
|---|---|---|---|---|
| 2026-10-07 | iran | Critical | Normal | 1.0 |
| 2026-10-07 | libya | Elevated | Normal | 1.9 |

### The fallback: one pooled calibration

Check 1 failed, so the plan's one fallback runs. One calibration `(mu, kappa)` for `engine.thresholds`, pooled over
every country, is fitted on the calm country-days from 2024-04-01 to 2025-03-31 (11,480 with a reading). The fit
picks the pair whose shares above the Watch, Elevated and Critical lines come closest to the 10%, 5% and 1% the lines
are drawn at (squared relative error; a grid in steps of 0.1, then 0.01 around the best). Check 1 then runs again on
the calm days from 2025-04-01 to 2026-11-30 only, which the fit never saw.

Fitted: **mu = -0.70, kappa = 1.22**. On the fit days it puts 10.2% at Watch or above, 4.9% at
Elevated or above and 1.0% at Critical.

Check 1 again, on 16,447 calm country-days with a reading from 2025-04-01 (without the calibration, 4.9% of these are at Watch or above):

| Test | Result | Rule | Pass |
|---|---|---|---|
| Share at Watch or above | 11.6% | 5% to 15% | yes |
| Share at Critical | 1.5% | 3% or less | yes |
| Worst continent with at least 2,000 calm country-days, at Watch or above | AS: 15.9% of 3,046 | 25% or less | yes |

| Continent | Calm country-days | At Watch or above |
|---|---|---|
| AF | 3,403 | 14.7% |
| AN | 365 | 1.4% |
| AS | 3,046 | 15.9% |
| EU | 3,809 | 10.6% |
| NA | 2,922 | 11.2% |
| OC | 2,084 | 4.7% |
| SA | 818 | 11.6% |

Check 2 with the calibration (all labelled days, as above; the calibration moves each day's score through its lines):

| | AUC | 95% interval | Positive country-days | Calm country-days |
|---|---|---|---|---|
| Reading, calibrated | 0.664 | 0.621 to 0.703 | 1,206 | 27,927 |
| Shifted control (365 days) | 0.656 | 0.623 to 0.689 | 1,203 | 27,930 |

**The fallback passes check 1.** By the plan, the build uses the pooled calibration: `reading_calib` in
`country_weights.json` holds it. The reading's level still shows only when `reading_active` is 1 (K2b, Anthony's sign-off).
