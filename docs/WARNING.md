# A theatre warning that comes before the trouble

Written by `tools/warning-study.py --report` under [WARNING_PLAN.md](WARNING_PLAN.md), which was fixed before the test was run on
22 December 2026. Mondays from 2 January 2023 to 14 September 2026, 25 theatres. Nothing here is edited by hand.

## In short

- **It warns ahead, and it is the first theatre forecast here to pass the test on timing** (p 0.024), when attack counts are 1 to 2 weeks old, as
  ACLED's are. With UCDP's counts, 3 to 7 weeks late, the two signs together do not pass (p 0.17), though each does alone.
- **It misses most flare-ups.** A warning was on a week or more before 47 of 139, typically 28 days ahead. About 29% of warnings came true.
- **Against the old theatre chance**, with the same number of warnings, it saw 31 of 99 coming and the old one 18. The interval of the
  difference, -1% to 27%, just reaches zero, so this is likely and not proven.
- **Its highest chances claim too much**, so the page says how often warnings came true and adds no second, higher step.

## Test 1: timing

The AUC inside each theatre asks whether the chance was higher before a flare-up than at other times in the same place (0.5 is no skill).

| Forecast | Against | Attack counts | AUC inside each theatre | AUC overall | The same moved in time: p | Passes |
|---|---|---|---|---|---|---|
| both signs | any flare-up | 1 to 2 weeks old | 0.545 | 0.679 | 0.024 | yes |
| attack counts | fighting jumps | 1 to 2 weeks old | 0.622 | 0.820 | 0.002 | yes |
| both signs | any flare-up | 5 to 6 weeks old | 0.520 | 0.680 | 0.174 | **no** |
| attack counts | fighting jumps | 5 to 6 weeks old | 0.582 | 0.803 | 0.009 | yes |
| betting markets, 2024 on | coded attacks | not used | 0.600 | 0.726 | 0.003 | yes |

The market years were read before the plan was written, so their line is a repeat under fixed rules. The attack counts' years were not.

## Test 2: against the old theatre chance

| Attack counts | Theatres, Mondays | Warnings each | Flare-ups | Seen coming: new, old | Difference (95%) | Came true: new, old | AUC inside: new, old |
|---|---|---|---|---|---|---|---|
| 1 to 2 weeks old | 17, 2,823 | 195 | 99 | 31, 18 | 13% (-1% to 27%) | 30%, 17% | 0.532, 0.468 |
| 5 to 6 weeks old | 17, 2,831 | 137 | 99 | 24, 13 | 11% (-2% to 24%) | 34%, 17% | 0.524, 0.479 |

**Does not pass**: the interval has to stay above zero.

## Test 3: is the chance honest?

| It said | Mondays | Said on average | Came true (95%) | Honest |
|---|---|---|---|---|
| 0% to 5% | 2,670 | 1.9% | 2.9% (1.9% to 4.0%) | **no** |
| 5% to 10% | 563 | 7.4% | 10.7% (6.5% to 15.1%) | yes |
| 10% to 20% | 1,059 | 14.2% | 15.1% (11.1% to 19.5%) | yes |
| 20% to 35% | 409 | 26.1% | 24.9% (18.3% to 32.0%) | yes |
| 35% to 100% | 149 | 54.9% | 35.6% (22.6% to 48.3%) | **no** |

**Does not pass.** The top band says too much and the bottom band a little too little: it adds the two signs and the usual rate as if they had
nothing to do with each other.

## Warnings, flare-ups and days of notice

| Attack counts | Line | Flare-ups | Of these | Warned a week or more ahead | Typical notice, days | Mondays with a warning | Of these, came true | Warnings a theatre a year |
|---|---|---|---|---|---|---|---|---|
| 1 to 2 weeks old | 15% | all | 139 | 47 (34%) | 28 | 7.2% | 29% | 1.2 |
| 1 to 2 weeks old | 15% | fighting jumps | 35 | 16 (46%) | 21 | 7.2% | 29% | 1.2 |
| 1 to 2 weeks old | 15% | coded attacks | 105 | 32 (30%) | 32 | 7.2% | 29% | 1.2 |
| 1 to 2 weeks old | 30% | all | 139 | 15 (11%) | 20 | 2.1% | 26% | 0.5 |
| 1 to 2 weeks old | 30% | fighting jumps | 35 | 2 (6%) | 52 | 2.1% | 26% | 0.5 |
| 1 to 2 weeks old | 30% | coded attacks | 105 | 13 (12%) | 19 | 2.1% | 26% | 0.5 |
| 5 to 6 weeks old | 15% | all | 139 | 35 (25%) | 31 | 4.7% | 33% | 0.7 |
| 5 to 6 weeks old | 15% | fighting jumps | 35 | 7 (20%) | 21 | 4.7% | 33% | 0.7 |
| 5 to 6 weeks old | 15% | coded attacks | 105 | 29 (28%) | 32 | 4.7% | 33% | 0.7 |
| 5 to 6 weeks old | 30% | all | 139 | 17 (12%) | 21 | 1.9% | 29% | 0.5 |
| 5 to 6 weeks old | 30% | fighting jumps | 35 | 2 (6%) | 52 | 1.9% | 29% | 0.5 |
| 5 to 6 weeks old | 30% | coded attacks | 105 | 15 (14%) | 20 | 1.9% | 29% | 0.5 |

## What the site shows, and what changed after the test

Seen in the test and changed after it, so the forward record (`forward/theatre/warning.csv`) decides on these:

- The state comes from the **stronger sign alone**, not the two multiplied: as good on these years, and a reader can see which sign it is.
- There is **no higher step** at 30%: those warnings came true no more often than those from 15%.
- **Watch** starts at 5%. **Flaring up** marks a theatre whose attacks jumped in the last four weeks on record.
- No chance is printed for the theatre as a whole. Each sign has its own.

| State | Mondays | Followed by a flare-up within 28 days | The same with attack counts 1 to 2 weeks old |
|---|---|---|---|
| Steady | 3,542 | 6% | 3,555 Mondays, 6% |
| Watch | 792 | 17% | 651 Mondays, 17% |
| Warning | 154 | 36% | 279 Mondays, 30% |
| Flaring up | 362 | 12% | 365 Mondays, 12% |

With UCDP's counts, as the site runs until ACLED's are in: of 139 flare-ups, 27 had a warning a week or more ahead (26 days typically), 13 came in a theatre already flaring up, 39 had only a Watch and 60 came out of a steady theatre.

With counts 1 to 2 weeks old: of 139 flare-ups, 43 had a warning a week or more ahead (23 days typically), 13 came in a theatre already flaring up, 29 had only a Watch and 54 came out of a steady theatre.

## Theatre by theatre, with attack counts 1 to 2 weeks old

| Theatre | Weeks with a market open, 2024 on | Flare-ups | Warned | Typical notice, days | Mondays with a warning | Of these, came true | Warned with counts 5 to 6 weeks old |
|---|---|---|---|---|---|---|---|
| Ukraine | 10% | 6 | 0 | – | 4% | 0% | 0 |
| Eastern flank | 46% | 1 | 0 | – | 0% | – | 0 |
| Iran | 70% | 20 | 11 | 47 | 35% | 34% | 11 |
| Iraq | 13% | 5 | 0 | – | 4% | 12% | 0 |
| GCC | 18% | 10 | 3 | 23 | 3% | 67% | 3 |
| Lebanon | 53% | 7 | 3 | 34 | 16% | 23% | 3 |
| Syria | 44% | 8 | 1 | 21 | 7% | 8% | 1 |
| Yemen | 49% | 18 | 5 | 33 | 19% | 43% | 6 |
| Israel | 61% | 20 | 11 | 33 | 22% | 40% | 9 |
| Taiwan Strait | 80% | 0 | 0 | – | 0% | – | 0 |
| South China Sea | 39% | 11 | 5 | 19 | 22% | 33% | 0 |
| Korea | 63% | 1 | 0 | – | 0% | – | 0 |
| South Asia (India-Pakistan) | 55% | 3 | 0 | – | 1% | 0% | 0 |
| Libya | 0% | 0 | 0 | – | 0% | – | 0 |
| Sudan | 0% | 6 | 1 | 35 | 3% | 0% | 0 |
| DR Congo | 0% | 3 | 0 | – | 0% | – | 0 |
| Americas (Venezuela and Caribbean) | 39% | 3 | 1 | 23 | 5% | 30% | 1 |
| Horn of Africa | 0% | 2 | 0 | – | 1% | 0% | 0 |
| Lake Chad | 0% | 0 | 0 | – | 0% | – | 0 |
| Central Sahel | 0% | 0 | 0 | – | 0% | – | 0 |
| Central African Republic | 0% | 4 | 2 | 24.5 | 19% | 16% | 0 |
| Mozambique | 0% | 6 | 4 | 10.5 | 15% | 34% | 1 |
| Myanmar | 0% | 0 | 0 | – | 0% | – | 0 |
| Afghanistan and Pakistan | 46% | 3 | 0 | – | 1% | 0% | 0 |
| Thailand and Cambodia | 0% | 2 | 0 | – | 4% | 0% | 0 |

## What it cannot see

- Surprise attacks: 7 October 2023, the pager attacks and the strike on Damascus's consulate came with no sign.
- Attacks between states where no market is open, which on these years was every theatre in Africa.
- A slow war getting slowly worse. A jump is measured against the year before, so a steady war reads Steady: the theatre's Now says it is a war.

UCDP's record was read to 29 November 2026, Polymarket's prices to 5 November 2026. The market correction by test year (log-odds, a + b x): 2023: -0.76, 0.90; 2024: -0.76, 0.90; 2025: -0.09, 1.11; 2026: -0.69, 0.87.

## After the test

One fix to the reader came after the test, on 22 December 2026: it had been dropping questions worded "by end of 2026", because "end" also marks
questions about a war ending. The numbers above are the first run's and stay as they were. A rerun with the fix gives the same verdicts on every
test: both signs with fresh counts p 0.016 (was 0.024), with late counts p 0.12 (was 0.17), a warning before 48 of 139 flare-ups (was 47). The
correction curve is the first run's.

Polymarket's live list was first read on 22 December 2026, after the test, and showed two faults of the state, not of the chances:

- **Steady right after an attack.** An attack that has come is left out of the markets' chance for 28 days, since it is no longer ahead. So
  Afghanistan and Pakistan read Steady two weeks after Pakistan struck Afghanistan. On 2023 to 2026, in theatres with no jump on record in the
  13 weeks before, 16% of such steady Mondays were followed by a flare-up within 28 days (17 of 105, late counts), against 5% of the other
  steady ones: that is Watch's rate. A theatre where an attack the markets asked about has just landed now reads Watch for 28 days, and says why.
- **Kataib Hezbollah**, an Iraqi militia, was read as Lebanon's Hezbollah and put a warning on Lebanon. No question in the test named it.

The record the site quotes is recounted with these changes and the "end of" fix. It was fitted on the same years, so the forward record decides:

| State | Mondays | Followed by a flare-up within 28 days | The same with attack counts 1 to 2 weeks old |
|---|---|---|---|
| Steady | 3,429 | 6% | 3,446 Mondays, 6% |
| Watch | 903 | 17% | 759 Mondays, 17% |
| Warning | 156 | 37% | 280 Mondays, 30% |
| Flaring up | 362 | 12% | 365 Mondays, 12% |

Of 139 flare-ups, 28 had a warning a week or more ahead with late counts (43 with fresh ones), 13 (13) came in a theatre already flaring up, 45
(34) had only a Watch and 53 (49) came out of a steady theatre. The timing test does not change, since it reads the chances and not the states.

On the go-live day a third fault showed: the eastern flank read Flaring up on six attacks in four weeks across six countries at peace. A jump to
fewer than ten attacks in the last four weeks now reads Watch and says so; ten is the line the site already uses for Strikes
(`countrynow.ACLED_MIN`). It moves 28 of 362 Flaring up Mondays, and one more to a Warning. With it, late counts: Watch 930 Mondays, 16%; Flaring up
334, 12%; the rest as above.

**A bet counts for the country attacked**, from 23 December 2026 on. Until then a bet also counted for the attacker's own theatre, so the
pages of Afghanistan and Pakistan, and of South Asia, gave a bet that Pakistan would attack Yemen as their reason for Watch. Both read Watch
without it too. The attacker's page still lists the bet and says that it is not counted there. A clash between two sides counts for both, NATO
against Russia for the eastern flank, and an attack on ships for the attacker's theatre, as before. The lines at 5% and 15% and the correction
curve did not change. The rule was picked after seeing the live page and checked on the same Mondays, so the forward record decides; its rows name
the rule from that day (`-bets2` in `model`).

| Attack counts | Warning Mondays, before and after | Of these, came true | Flare-ups warned | With no sign | Timing p, both signs |
|---|---|---|---|---|---|
| 1 to 2 weeks old | 280, 246 | 30%, 31% | 43, 41 | 49, 49 | 0.017, 0.012 |
| 5 to 6 weeks old | 157, 122 | 37%, 43% | 28, 26 | 53, 54 | 0.13, 0.11 |

With fresh counts 34 warnings go, and 7 of them had been followed by a flare-up. The record the site quotes with UCDP's counts is recounted with
this rule. The one it quotes with ACLED's counts, below, comes from the private runner and stands under the old rule until its next run there.

## ACLED's own counts

Read for the first time on 22 December 2026, to 13 December, on the private runner; only totals leave it. The rules were in `docs/WARNING_PLAN.md`
before each run, on the same time-shift test as above.

| Test | Written | AUC inside each theatre | p | |
|---|---|---|---|---|
| Both signs against any flare-up, 2023 to 2026 | before any ACLED count was read | 0.523 | 0.195 | does not pass |
| ACLED's counts against ACLED's own jumps, 2018 to 2022 | after the first failed, before its run | 0.698 | 0.001 | passes |

Beside them: ACLED's counts against UCDP's jumps, p 0.42; against their own on 2023 to 2026, p 0.020.

The two records count different things, so ACLED's weeks do not say when UCDP's will jump. They do say when ACLED's own will: on 2018 to 2022, 40
of 47 jumps came a week or more after a Watch or a Warning from the counts alone, and 21% of Warning Mondays were followed by a jump, against 1%
of Steady ones. On 2023 to 2026 it was 14 of 30 jumps, and 19% against 2%.

**Looked at after both tests**, so it proves nothing by itself: what a page on ACLED's counts would promise is an attack the markets ask about,
or a jump in the counts it shows. Against that, on 2023 to 2026, both signs together give 0.549, p 0.033, and the markets alone 0.543, p 0.012.

| State | Followed by such a flare-up within 28 days |
|---|---|
| Steady | 7% |
| Watch | 12% |
| Warning | 28% |
| Flaring up | 7% |

Of 132 such flare-ups, 38 had a warning a week or more ahead (33.5 days typically), 8 came in a theatre already flaring up, 23 had only a Watch and
63 came with no sign.
