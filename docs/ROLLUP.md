# Country levels and theatres built from them: the study

Written by `tools/rollup-study.py` on 2026-12-21, on committed data, under `docs/ROLLUP_PLAN.md`
(written on 21 December 2026, before any of these numbers were computed). Nothing here is edited by hand; rerun the
tool to rewrite it.

Fit days: Wednesdays 2024-04-01 to 2025-03-31. Test days: Wednesdays 2025-04-01 to 2026-09-05 (UCDP is
published through 2026-10-31, so a day needs its 56 days after inside that).

## Countries, on the fit days

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| C0 | today's rule | 5.5% | 0.7% | yes | 0.601 (0.536 to 0.663) | 0.623 (0.575 to 0.677) | 10.4% | 512 / 10,005 |
| C1 | breadth (two groups at z 1 or more) | 3.4% | 0.6% | no | 0.601 (0.536 to 0.664) | 0.622 (0.574 to 0.677) | 6.1% | 512 / 10,005 |
| C2 | persistence (three-day mean) | 5.3% | 0.5% | yes | 0.599 (0.535 to 0.662) | 0.624 (0.576 to 0.679) | 10.0% | 512 / 10,005 |
| C3 | no fires | 3.3% | 0.5% | no | 0.568 (0.463 to 0.646) | 0.584 (0.511 to 0.651) | 4.4% | 473 / 9,850 |
| C4 | breadth, no fires | 1.5% | 0.3% | no | 0.568 (0.462 to 0.646) | 0.583 (0.510 to 0.650) | 1.9% | 473 / 9,850 |
| C5 | breadth, persistence, no fires | 1.5% | 0.3% | no | 0.564 (0.459 to 0.640) | 0.587 (0.512 to 0.654) | 1.1% | 473 / 9,850 |

**Chosen: C0** (today's rule). The highest fit AUC among the
variants that pass the calm test; a tie within 0.005 goes to the lower id.

## Theatres, on the fit days

Each roll-up reads the members' readings under C0. R3 and R4 lines from the fit period's calm theatre-days:
R3 48.4, 65.5, 92.0; R4 77.5, 87.1, 96.3 (Watch, Elevated, Critical).

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| R1 | highest core member | 19.0% | 2.0% | no | 0.473 (0.370 to 0.616) | 0.513 (0.381 to 0.671) | 12.9% | 411 / 358 |
| R2 | highest member, parties and neighbours at half | 21.5% | 2.0% | no | 0.497 (0.383 to 0.642) | 0.534 (0.395 to 0.683) | 20.0% | 411 / 358 |
| R3 | population-weighted mean of core | 10.1% | 1.1% | yes | 0.528 (0.430 to 0.635) | 0.583 (0.476 to 0.689) | 8.0% | 411 / 358 |
| R4 | any of several core members | 10.1% | 1.1% | yes | 0.455 (0.335 to 0.622) | 0.492 (0.344 to 0.668) | 5.4% | 411 / 358 |

**Chosen: R3** (population-weighted mean of core).

## The test days, read once

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| C0 | today's rule | 6.2% | 1.0% | yes | 0.551 (0.497 to 0.606) | 0.523 (0.473 to 0.567) | 13.1% | 694 / 14,341 |
| R1 | highest core member | 11.0% | 1.4% | yes | 0.581 (0.470 to 0.677) | 0.526 (0.400 to 0.638) | 19.0% | 601 / 493 |
| R3 | population-weighted mean of core | 4.3% | 0.2% | no | 0.594 (0.515 to 0.670) | 0.540 (0.435 to 0.627) | 14.5% | 601 / 493 |

Skill (the plan's rule): an AUC of 0.60 or more on the test days, with the lower end of its 95% interval above the
shifted control's AUC.

- Country level (C0): **no skill**. Its levels are drawn as outlines with grey chips.
- Theatre level (R3): **no skill**. Its levels are drawn as outlines with grey chips.

## Every theatre on 2026-11-25, under the chosen rules

| Theatre | Reading | Level |
|---|---|---|
| ukraine | 18.1 | Normal |
| europe_east | 33.7 | Normal |
| iran | 0.7 | Normal |
| iraq | 8.3 | Normal |
| gulf | 45.7 | Normal |
| lebanon | 0.6 | Normal |
| syria | 6.3 | Normal |
| yemen | 73.4 | Elevated |
| israel | 0.8 | Normal |
| taiwan | 1.7 | Normal |
| scs | 7.4 | Normal |
| korea | 3.2 | Normal |
| southasia | 2.6 | Normal |
| libya | 29.3 | Normal |
| sudan | 7.9 | Normal |
| drc | 1.3 | Normal |
| venezuela | 2.3 | Normal |
| horn | 81.5 | Elevated |
| lake_chad | 21.4 | Normal |
| sahel | 19.7 | Normal |
| car | 40.8 | Normal |
| mozambique | 11.8 | Normal |
| myanmar | 53.5 | Watch |
| afpak | 7.0 | Normal |
| thai_cambodia | 1.2 | Normal |

## Notes

- Positive and calm days follow the plan; a day in neither is left out. Theatre positives count an escalation week
  of any core member or an event in `events.csv` that labels the theatre by THEATRES.md's member rule.
- The shifted control pairs each day's label with the same place's reading 365 days earlier; a level with skill beats it.
- Today's theatre reading (route B, K9) has history only from October 2026, after the last labelled day, so it is not
  compared here.

## Round 2: the escalation chance (C6) and its roll-ups

Written by `tools/rollup-study2.py`, under the plan's round 2 section (written before these numbers). Same labels,
days, tests and skill rule as round 1.

C6 lines from the fit period's calm country-days: Watch 1.0%, Elevated 2.7%, Critical 9.9% chance.
Theatre lines, the same way: R5 12.0%, 14.8%, 17.9%; R6 12.0%, 14.8%, 17.8%; R7 8.3%, 13.7%, 17.8%.

### On the fit days

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| C6 | phase 5a escalation chance | 10.0% | 1.0% | yes | 0.990 (0.983 to 0.995) | 0.982 (0.964 to 0.993) | 98.2% | 512 / 11,480 |
| R5 | any core member: 1 - product of (1 - chance) | 10.1% | 1.1% | yes | 0.910 (0.817 to 0.966) | 0.882 (0.771 to 0.956) | 76.6% | 411 / 358 |
| R6 | highest core member's chance | 10.1% | 1.1% | yes | 0.914 (0.824 to 0.967) | 0.887 (0.784 to 0.956) | 76.6% | 411 / 358 |
| R7 | population-weighted mean of core chances | 10.1% | 1.1% | yes | 0.911 (0.820 to 0.967) | 0.886 (0.785 to 0.955) | 85.2% | 411 / 358 |

**Roll-up chosen: R5** (any core member: 1 - product of (1 - chance)).

### The test days, read once

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| C6 | phase 5a escalation chance | 12.1% | 1.6% | yes | 0.987 (0.975 to 0.993) | 0.981 (0.963 to 0.991) | 97.1% | 698 / 16,534 |
| R6 | highest core member's chance | 17.8% | 7.7% | no | 0.851 (0.726 to 0.933) | 0.858 (0.742 to 0.935) | 82.9% | 603 / 495 |
| R5 | any core member: 1 - product of (1 - chance) | 18.0% | 7.7% | no | 0.874 (0.772 to 0.944) | 0.875 (0.773 to 0.942) | 82.9% | 603 / 495 |

- Country level (C6): **no skill**. Round 1's rule stands.
- Theatre level (R5): **no skill**. R3 gives the level, as an outline and a grey chip.

## What was adopted (21 December 2026)

Neither round met the skill rule, so under the plan round 1's reading would have stayed, drawn in grey. Anthony chose
otherwise on 21 December 2026: the country level is the escalation chance (C6, lines 1.0%, 2.7%, 9.9%), in full colour,
and a theatre with no labelled history takes R5 on the members' chances. His reason: the point of the work is to switch
once. What the record says stays as it is. The chance ranks where escalation comes very well (test AUC 0.987), but no
better than the same chance a year earlier (0.981), so the level is shown as standing risk, and each country page says so.
The reading stays beside it as the change against the country's own usual. The 17 theatres watched since 2018 keep their
own reading from members' summed signals (K9). `country_weights.json` holds `"level_source": "chance"` and
`"level_colour": 1`; setting them back to `"reading"` and `0` restores the plan's rule.

Later the same day Anthony chose that all 25 theatres take their level from their countries. Each theatre reads its most
at-risk core country's chance on the countries' lines (R6 in round 2, with the country lines in place of the theatre lines).
R5 on its own lines read Ukraine at Watch beside a Critical Ukraine country page, and that contradiction is what the switch
was meant to remove. Regions and the world take the worst theatre, as before.

## Round 3: the theatre rule that was live, on the same test

Written by `tools/rollup-study3.py`. The rule that was live on 21 December 2026 (R8) had not been through the plan's calm
test. Here it is on round 2's test days, with round 2's labels, tests and skill rule. Nothing was fitted.

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| R8 | highest core member's chance, on the countries' lines | 74.9% | 21.6% | no | 0.853 (0.733 to 0.934) | 0.858 (0.742 to 0.935) | 94.4% | 603 / 495 |
| R8 one | R8, theatres with one core country | 90.2% | 35.2% | no | 0.815 (0.540 to 0.942) | 0.791 (0.508 to 0.944) | 98.6% | 283 / 244 |
| R8 several | R8, theatres with several core countries | 60.2% | 8.4% | no | 0.875 (0.720 to 0.970) | 0.903 (0.769 to 0.972) | 90.6% | 320 / 251 |

- The live rule: **fails the calm test** and has **no skill**.

### What was adopted after round 3 (21 December 2026)

Anthony chose the same day that a theatre's colour should count only the fighting between that theatre's own sides. Until a
rule that does so passes the calm test:

- A theatre with one core country shows that country's level and chance, so the two pages never disagree. The row above says
  what that means: these are dangerous countries, and they read Watch or above on 90.2% of their calm days.
- A theatre with several core countries has no level and no colour. It shows how many of its countries stand at each level.
- The site's summary counts the countries at each level instead of naming a worst theatre. Regions keep a level in the data,
  worked out from the theatres that have one, and no page shows it.

## Round 4: a theatre's own conflict

Written by `tools/rollup-study4.py`, under the plan's round 4 section (written before these numbers), for the 12 theatres with
several core countries. Each rule has two rows: on the own labels, then on round 1's. "Passes calm test" on the first row
needs both.

Own fighting is read from 200,270 UCDP events, 2017-01-01 to 2026-11-30. O2's lines: Watch 1.8%, Elevated 3.1%, Critical 3.9%.
O3: intercept -3.06, 0.04 per log own deaths in a year, 0.31 in 91 days, fitted on 3,864 theatre-days.

### On the fit days

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| O1 | own share of each country's chance, countries' lines | 15.1% | 0.0% | no | 0.911 (0.652 to 1.000) | 0.899 (0.659 to 1.000) | 87.0% | 92 / 403 |
| O1 old | O1, on round 1's labels | 15.3% | 0.0% | no | 0.824 (0.625 to 0.956) | 0.768 (0.514 to 0.955) | 54.2% | 203 / 249 |
| O2 | O1 on its own fitted lines | 10.2% | 1.2% | yes | 0.911 (0.652 to 1.000) | 0.899 (0.659 to 1.000) | 87.0% | 92 / 403 |
| O2 old | O2, on round 1's labels | 7.2% | 0.0% | yes | 0.824 (0.625 to 0.956) | 0.768 (0.514 to 0.955) | 54.2% | 203 / 249 |
| O3 | logistic on the theatre's own fighting, countries' lines | 100.0% | 5.7% | no | 0.908 (0.649 to 1.000) | 0.904 (0.659 to 1.000) | 100.0% | 92 / 403 |
| O3 old | O3, on round 1's labels | 100.0% | 0.0% | no | 0.832 (0.650 to 0.956) | 0.774 (0.542 to 0.958) | 100.0% | 203 / 249 |

**Rule chosen: O2** (O1 on its own fitted lines).

### The test days, read once

| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | Positive / calm days |
|---|---|---|---|---|---|---|---|---|
| O2 | O1 on its own fitted lines | 21.2% | 8.2% | no | 0.810 (0.582 to 0.942) | 0.808 (0.596 to 0.930) | 69.2% | 159 / 438 |
| O2 old | O2, on round 1's labels | 25.1% | 13.9% | no | 0.790 (0.541 to 0.940) | 0.858 (0.719 to 0.940) | 60.6% | 320 / 251 |

- O2 **does not pass**. Theatres with several countries stay without a level.

### Theatre by theatre

| Theatre | Own deaths, last 365 days read | Own escalation weeks since 2018 | Own positive / calm test days | Chosen rule on the last test day |
|---|---|---|---|---|
| europe_east | 0 | 0 | 10 / 53 | 0.0%, Steady |
| gulf | 161 | 0 | 21 / 22 | 5.1%, Critical |
| israel | 5,180 | 36 | 10 / 0 | 20.5%, Critical |
| scs | 0 | 0 | 8 / 51 | 0.0%, Steady |
| korea | 0 | 0 | 0 / 75 | 0.0%, Steady |
| southasia | 28 | 3 | 5 / 65 | 1.6%, Steady |
| sudan | 0 | 1 | 0 / 75 | 0.0%, Steady |
| venezuela | 81 | 1 | 12 / 47 | 2.3%, Watch |
| lake_chad | 3,075 | 62 | 34 / 0 | 16.3%, Critical |
| sahel | 4,445 | 50 | 20 / 0 | 48.8%, Critical |
| afpak | 3,471 | 40 | 31 / 0 | 21.3%, Critical |
| thai_cambodia | 162 | 2 | 8 / 50 | 6.5%, Critical |

### What was adopted after round 4 (21 December 2026)

No rule for theatres with several countries has passed, so they stay without a level and without colour, and say how many of
their countries stand at each one. Under the plan no other rule is tried on these test days; the next one needs new days.

Counting only a theatre's own fighting did what it was meant to: Pakistan's own war no longer colours India, and calm days at
Watch or above fell from 60.2% (R8, theatres with several countries) to 21.2%. It still fails for one reason. Looked at after
the test was read, all but 2 of its 93 false alarms come from three theatres that had a short clash and then went quiet:
Thailand and Cambodia (37 of 50 calm days), India and Pakistan (28 of 65) and Venezuela (26 of 47). The rule remembers a
year of fighting, so it stays up long after the shooting stops. Eight theatres have calm days; the
Sahel, Lake Chad, Afghanistan and Pakistan, and Israel and Palestine had none.
