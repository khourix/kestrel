# Copernicus per country: result

Written by `warwatch/studies/sarcountry.py` on 2026-12-14 to the plan fixed before the data was read ([COPERNICUS_COUNTRY_PLAN.md](COPERNICUS_COUNTRY_PLAN.md)).

## Radar vessel presence in each country's own waters

**Verdict: FAIL.** Within-country AUC 0.503 (95% interval 0.503 to 0.546) over 35 countries; the vessel count had dropped to z -2 or lower in the 30 days before 32 of 180 events (18%) against 18% of calm days, NSR 1.02. The rule needs the interval above 0.5 and NSR below 1. At theatre level: AUC 0.526 (0.510 to 0.592), NSR 0.58 (docs/BACKTEST_FASTFEEDS.md).

Countries with events but no zone series (no coast, or no ISO3 in GFW's zone list): BY, TW, UA.

Check, not part of the rule: 2024 on, within-country AUC 0.512 over 31 countries.

| Country | Events | Positive days | Calm days | AUC |
|---|---:|---:|---:|---:|
| YE | 16 | 432 | 2279 | 0.475 |
| IL | 15 | 427 | 2366 | 0.463 |
| SY | 13 | 362 | 2457 | 0.478 |
| IR | 11 | 330 | 2491 | 0.484 |
| PH | 9 | 258 | 2744 | 0.513 |
| CN | 8 | 240 | 2792 | 0.512 |
| IQ | 8 | 240 | 2782 | 0.560 |
| LY | 8 | 240 | 2792 | 0.544 |
| PS | 8 | 240 | 2792 | 0.532 |
| SA | 7 | 210 | 2852 | 0.489 |
| KP | 6 | 165 | 2898 | 0.568 |
| OM | 6 | 156 | 2936 | 0.504 |
| EE | 5 | 150 | 2972 | 0.577 |
| RU | 5 | 150 | 2972 | 0.463 |
| SD | 5 | 150 | 2972 | 0.471 |
| CD | 5 | 139 | 2983 | 0.486 |
| KR | 5 | 129 | 2993 | 0.506 |
| AE | 4 | 120 | 3032 | 0.483 |
| LB | 4 | 120 | 2977 | 0.504 |
| PL | 4 | 120 | 3032 | 0.462 |
| VE | 4 | 120 | 3008 | 0.568 |
| FI | 4 | 98 | 3054 | 0.445 |
| PK | 3 | 90 | 3088 | 0.413 |
| QA | 3 | 90 | 3076 | 0.469 |
| IN | 2 | 60 | 3149 | 0.370 |
| LT | 2 | 60 | 3152 | 0.562 |
| SE | 2 | 60 | 3152 | 0.485 |
| BH | 1 | 30 | 3212 | 0.547 |
| DE | 1 | 30 | 3212 | 0.448 |
| DK | 1 | 30 | 3212 | 0.603 |
| GR | 1 | 30 | 3212 | 0.846 |
| JO | 1 | 30 | 3212 | 0.641 |
| JP | 1 | 30 | 3212 | 0.559 |
| KW | 1 | 30 | 3212 | 0.444 |
| LV | 1 | 30 | 3212 | 0.735 |

## Base watch with a publication lag (recorded, read before the plan)

Each Sentinel-1 pass counted from N days after it was taken; rule and windows as BASEWATCH_STUDY_PLAN.md.

| Part | Lag (days) | Events fired | Calm fired | Calm rate | p | Passes |
|---|---:|---:|---:|---:|---:|---|
| aircraft and ships | 0 | 19 / 111 | 171 / 1534 | 0.111 | 0.0455 | yes |
| aircraft and ships | 1 | 17 / 111 | 182 / 1534 | 0.119 | 0.1757 | no |
| aircraft and ships | 2 | 18 / 111 | 181 / 1549 | 0.117 | 0.1052 | no |
| aircraft and ships | 3 | 15 / 111 | 176 / 1549 | 0.114 | 0.2889 | no |
| aircraft and ships | 4 | 13 / 111 | 178 / 1549 | 0.115 | 0.5196 | no |
| ground | 0 | 47 / 111 | 553 / 1534 | 0.36 | 0.1104 | no |
| ground | 1 | 49 / 111 | 546 / 1534 | 0.356 | 0.045 | no |
| ground | 2 | 47 / 111 | 562 / 1549 | 0.363 | 0.1199 | no |
| ground | 3 | 47 / 111 | 561 / 1549 | 0.362 | 0.1172 | no |
| ground | 4 | 47 / 111 | 565 / 1549 | 0.365 | 0.1284 | no |

Contains modified Copernicus Sentinel data (Sentinel-1, via Global Fishing Watch and Microsoft Planetary Computer).
