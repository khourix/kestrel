# A forecast made for the theatre itself

Written by `tools/theatre-forecast-study.py` under `THEATRE_FORECAST_PLAN.md` (written before these numbers). UCDP deaths to 2026-11-30.
Nothing here is edited by hand; rerun the tool to rewrite it.

## T1: will the theatre's fighting escalate in the next four weeks?

### Choice, Mondays of 2021 and 2022 (2,600 theatre-weeks, 18.2% followed by an escalation)

| Forecast | What it is | Brier | Better than the theatre's own rate (95%) | AUC | AUC inside each theatre |
|---|---|---|---|---|---|
| base | the theatre's own rate | 0.1320 |  | 0.714 | 0.337 |
| R5 | any member's country chance | 0.1341 | -1.6% (-14.5% to 10.6%) | 0.770 | 0.448 |
| R6 | highest member's country chance | 0.1304 | 1.2% (-15.3% to 14.5%) | 0.783 | 0.456 |
| D1 | the theatre's own fighting, 60 days late | 0.1187 | 10.1% (-6.8% to 23.0%) | 0.814 | 0.430 |
| D2 | the theatre's own fighting, as published | 0.1137 | 13.8% (-3.1% to 27.5%) | 0.833 | 0.473 |
| D3 | D2 joined with R6 | 0.1145 | 13.2% (-4.3% to 27.3%) | 0.829 | 0.457 |

**Chosen: D2** (the theatre's own fighting, as published).

### Test, Mondays from 2023 to 2026-11-02 (5,025 theatre-weeks, 17.8% followed), read once

| Forecast | What it is | Brier | Better than the theatre's own rate (95%) | AUC | AUC inside each theatre |
|---|---|---|---|---|---|
| base | the theatre's own rate | 0.1511 |  | 0.624 | 0.492 |
| R5 | any member's country chance | 0.1510 | 0.1% (-11.0% to 8.2%) | 0.675 | 0.502 |
| R6 | highest member's country chance | 0.1381 | 8.6% (2.8% to 14.2%) | 0.694 | 0.497 |
| D2 | the theatre's own fighting, as published | 0.1268 | 16.1% (6.9% to 23.8%) | 0.767 | 0.490 |

| Test | Result | Passes |
|---|---|---|
| 1. Beats the theatre's own rate | 16.0% better, 95% interval 6.8% to 23.7% | yes |
| 2. Beats the old theatre chance, refitted to this target (3,366 theatre-weeks) | 19.8% better, 5.4% to 30.4%; AUC 0.809 against 0.508 | yes |
| 3. Beats itself moved in time | p = 0.206 | **no** |
| 4. Is honest in every band | see below | **no** |

**Does not pass.** The old chance itself is 3.1% better than the theatre's own rate on those rows.

| It said | Theatre-weeks | Said on average | Came true (95%) | Honest |
|---|---|---|---|---|
| 0% to 5% | 1,397 | 1.0% | 1.1% (0.3% to 2.3%) | yes |
| 5% to 10% | 359 | 7.8% | 15.3% (8.9% to 22.6%) | **no** |
| 10% to 20% | 1,049 | 14.6% | 13.4% (8.7% to 19.2%) | yes |
| 20% to 35% | 1,284 | 26.6% | 23.5% (19.3% to 28.2%) | yes |
| 35% to 100% | 936 | 45.8% | 40.6% (29.0% to 50.4%) | yes |

## T2: the old model's own target, a coded event within 30 days (reported, decides nothing)

On the 2,837 theatre-weeks the old model scores, AUC 0.581 for the old chance and 0.563 for D2, which was never fitted to it.

## T3 and T4: deaths in the next 13 weeks

| Forecast | Squared error in logs, choice years | Test years | Better than no change (95%) |
|---|---|---|---|
| no change | 1.813 | 1.517 |  |
| sum of country forecasts (chosen) | 1.565 | 1.356 | 10.6% (-1.4% to 20.3%) |
| direct for the theatre | 1.581 | 1.381 | 9.0% (-3.6% to 18.8%) |

**Does not pass.** The range that should hold 80% of outcomes held 85.8% of 4,800.

| Deaths in 13 weeks | Came true | Better than the theatre's own rate (95%) | AUC |
|---|---|---|---|
| 25 or more | 70.1% | 72.4% (60.2% to 82.9%) | 0.982 |
| 250 or more | 46.1% | 66.7% (51.6% to 78.3%) | 0.963 |
| 2,500 or more | 10.5% | 51.6% (24.4% to 69.6%) | 0.880 |

## After the test: what the forecast is good for

Read after the test to describe it. Nothing in this part was planned with a pass mark, so nothing in it counts as a pass.

**The chance of an escalation, year by year:**

| Year | Better than the theatre's own rate | AUC |
|---|---|---|
| 2023 | 7.1% | 0.771 |
| 2024 | 19.0% | 0.743 |
| 2025 | 14.9% | 0.772 |
| 2026 | 21.2% | 0.769 |

**The size of the fighting, against a reader who only looks at the last known 13 weeks:** the table's rival gives the share of earlier quarters of that size that were followed by this many deaths.

| Deaths in 13 weeks | Better than that reader (95%) | Moved in time inside each theatre, p |
|---|---|---|
| 25 or more | 16.6% (9.7% to 25.6%) | 0.040 |
| 250 or more | 12.4% (-0.1% to 23.9%) | 0.133 |
| 2,500 or more | 11.8% (-4.0% to 25.3%) | 0.309 |

**Is the size chance honest?**

| Deaths in 13 weeks | It said | Theatre-weeks | Said on average | Came true |
|---|---|---|---|---|
| 25 or more | 0% to 5% | 862 | 2% | 4% |
| 25 or more | 5% to 20% | 351 | 11% | 8% |
| 25 or more | 20% to 50% | 311 | 32% | 40% |
| 25 or more | 50% to 80% | 403 | 67% | 81% |
| 25 or more | 80% to 100% | 2,873 | 96% | 99% |
| 250 or more | 0% to 5% | 1,437 | 1% | 1% |
| 250 or more | 5% to 20% | 752 | 11% | 10% |
| 250 or more | 20% to 50% | 440 | 32% | 33% |
| 250 or more | 50% to 80% | 576 | 68% | 78% |
| 250 or more | 80% to 100% | 1,595 | 91% | 96% |
| 2,500 or more | 0% to 5% | 3,432 | 1% | 3% |
| 2,500 or more | 5% to 20% | 727 | 9% | 4% |
| 2,500 or more | 20% to 50% | 194 | 34% | 24% |
| 2,500 or more | 50% to 80% | 389 | 74% | 73% |
| 2,500 or more | 80% to 100% | 58 | 81% | 62% |

The likeliest of the four sizes was the right one 81% of the time. Repeating the last known quarter's size was right 82% of the time. The gain is in the chances, not in the single best guess.

**The same tests on the country chances the site shows today** (113 countries with 25 deaths or more since 1989, 22,600 country-weeks):

| Forecast for a country | Better than its own rate (95%) | AUC | Moved in time inside each country, p |
|---|---|---|---|
| the live country chance | 11.3% (7.9% to 15.1%) | 0.888 | 0.229 |
| this study's forecast, made for the country | 18.0% (12.5% to 23.4%) | 0.902 | 0.114 |

This study's forecast is 7.5% (1.9% to 12.6%) better than the live country chance on those rows.

## Theatre by theatre, and what it would say on 2026-12-21

| Theatre | Weeks an escalation followed, test years | Better than own rate |
|---|---|---|
| ukraine | 69% | 54% |
| europe_east | 0% | n/a: none followed |
| iran | 19% | 7% |
| iraq | 9% | 27% |
| gulf | 0% | n/a: none followed |
| lebanon | 23% | 5% |
| syria | 19% | -7% |
| yemen | 41% | 13% |
| israel | 17% | 6% |
| taiwan | 0% | n/a: none followed |
| scs | 8% | 24% |
| korea | 0% | n/a: none followed |
| southasia | 16% | -4% |
| libya | 0% | n/a: none followed |
| sudan | 40% | 29% |
| drc | 22% | 10% |
| venezuela | 2% | -12% |
| horn | 45% | 6% |
| lake_chad | 17% | 15% |
| sahel | 9% | -0% |
| car | 27% | 2% |
| mozambique | 24% | 2% |
| myanmar | 7% | 17% |
| afpak | 26% | -8% |
| thai_cambodia | 4% | 0% |

| Theatre | Deaths, last 13 known weeks | 25 or more in the next 13 weeks | 250 or more | 2,500 or more | 80% range | Escalation in 4 weeks | Usual |
|---|---|---|---|---|---|---|---|
| ukraine | 17,115 | 99% | 96% | 81% | 1,098 to 24,038 | 50% | 11% |
| europe_east | 0 | 3% | 2% | 1% | 0 to 0 | 0% | 0% |
| iran | 91 | 94% | 54% | 1% | 63 to 693 | 41% | 5% |
| iraq | 17 | 41% | 7% | 1% | 0 to 139 | 18% | 31% |
| gulf | 64 | 62% | 10% | 2% | 2 to 244 | 2% | 3% |
| lebanon | 52 | 94% | 32% | 1% | 43 to 622 | 41% | 6% |
| syria | 253 | 93% | 53% | 1% | 54 to 693 | 12% | 8% |
| yemen | 5,463 | 99% | 95% | 42% | 641 to 5,100 | 62% | 20% |
| israel | 442 | 98% | 87% | 5% | 190 to 1,804 | 9% | 10% |
| taiwan | 0 | 3% | 2% | 1% | 0 to 0 | 0% | 0% |
| scs | 28 | 50% | 6% | 0% | 0 to 160 | 13% | 25% |
| korea | 0 | 3% | 2% | 1% | 0 to 0 | 0% | 0% |
| southasia | 2,010 | 98% | 90% | 8% | 245 to 2,341 | 17% | 20% |
| libya | 3 | 16% | 1% | 0% | 0 to 43 | 2% | 13% |
| sudan | 1,647 | 100% | 96% | 30% | 571 to 4,536 | 14% | 63% |
| drc | 892 | 98% | 86% | 8% | 191 to 1,990 | 32% | 43% |
| venezuela | 17 | 38% | 4% | 0% | 0 to 98 | 8% | 2% |
| horn | 1,429 | 99% | 93% | 6% | 312 to 2,142 | 41% | 31% |
| lake_chad | 2,154 | 100% | 96% | 27% | 514 to 4,275 | 20% | 35% |
| sahel | 1,101 | 99% | 92% | 6% | 317 to 2,142 | 14% | 18% |
| car | 38 | 81% | 12% | 1% | 8 to 293 | 22% | 18% |
| mozambique | 134 | 91% | 23% | 1% | 29 to 417 | 38% | 11% |
| myanmar | 509 | 94% | 41% | 1% | 51 to 583 | 26% | 25% |
| afpak | 2,084 | 100% | 92% | 15% | 300 to 3,100 | 27% | 31% |
| thai_cambodia | 12 | 31% | 4% | 0% | 0 to 99 | 8% | 8% |

Five theatres are standoffs with little or no fighting (europe_east, taiwan, korea, scs, gulf). An escalation of deaths followed 1.6% of their weeks, so a forecast of deaths says almost nothing about them. The old chance does not either: on its own target its AUC there was 0.402 on 840 theatre-weeks, where 0.5 is a coin toss.

## The same forecast on whole wars

Read after the test. Seven Middle East theatres are one linked war and two Sahel ones another; here each is one place, with Somalia added and the other theatres as they are (19 places). The chance of an escalation is then 20.1% (9.4% to 30.9%) better than each place's own rate, AUC 0.804.

| Theatre | Deaths, last 13 known weeks | 25 or more in the next 13 weeks | 250 or more | 2,500 or more | 80% range | Escalation in 4 weeks | Usual |
|---|---|---|---|---|---|---|---|
| Middle East war | 6,382 | 98% | 96% | 79% | 1,068 to 19,676 | 44% | 32% |
| Sahel and Lake Chad | 3,255 | 100% | 96% | 33% | 574 to 4,669 | 3% | 37% |
| Somalia | 734 | 98% | 85% | 8% | 191 to 1,994 | 43% | 38% |
