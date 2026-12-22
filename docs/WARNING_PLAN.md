# Plan: a theatre warning that comes before the trouble

Written on 22 December 2026, before the test below was run. Anthony turned down a level set by the size of the fighting, above all
by deaths, and asked for a system that can warn ahead. The results go to `docs/WARNING.md`, written by `tools/warning-study.py`.

## What earlier work found

Thirteen timing candidates, 85 indicator families and the short-fuse index failed to rise before events (`TIMINGSTUDY.md`,
`INDICATORSTUDY.md`, `shortfuse/RESULTS.md`). Each asked one source, already in the build, about a few hundred hand-coded events.
Two things were never tested as a warning: how old the fighting data may be, and what betting markets say about an attack by a date.

## What was looked at before this plan (it decides nothing)

- Attacks counted by week from UCDP, for 250 countries and 25 theatres, scored on 2016 to 2022 by models fitted on the years
  before. With the count known 1 to 2 weeks late, the AUC inside each theatre was 0.68; 6 weeks late, 0.62; 9 weeks late, 0.61.
  Deaths, kinds of violence, regions, new pairs of enemies, neighbours, protests and news counts added nothing to plain counts.
- Polymarket questions about attacks, 2024 to October 2026, all of them read. Against the old model's label the highest question
  of a theatre had an AUC of 0.65 inside each theatre, the old chance 0.43, and moved in time it did as well in 1 draw of 500.
  **So the market half has no untouched years. Its test here is a repeat under fixed rules, and the forward record decides.**

## What a warning is about

A **flare-up** in a theatre, in the 28 days from a Monday, is either of:

- **F1, fighting jumps.** A week with 5 attacks or more and at least 3 times the median week of the year before, after 13 weeks
  without one. Attacks are UCDP's events as the site's record counts them, on the day each began. Deaths play no part.
- **F2, a coded attack.** An `onset`, `strike` or `maritime` event of the codebook that hit one of the theatre's core countries or
  is filed under the theatre. Known to 12 October 2026, for theatres the codebook watched.

## The forecast

    chance = 1 - (1 - A)(1 - M)(1 - R)

| Part | What it is |
|---|---|
| A, attacks | Logistic on counts of attacks only (`warwatch/flareup.py`): totals over 1 to 156 weeks, how far the last 1, 2, 4 and 8 weeks sit above what came before, how near the count is to the bar of F1, weeks since the last jump. Fitted on every country and theatre since 1995, on the years before the one scored. 0 while a jump is already known in the last 13 weeks |
| M, markets | Every open Polymarket question on an attack by a date, one group per question whatever its date. Each price is put on 28 days (a later date by a steady rate, a nearer one as it stands), averaged inside the group with more weight near 28 days, corrected by a curve fitted on earlier years' outcomes, and the theatre takes its highest group. A group that came true in the last 28 days is left out |
| R, usual | The theatre's share of Mondays followed by F2 in the years before |

A **warning** is on when A and M alone, 1 - (1 - A)(1 - M), reach **15%**, and is **high** from **30%**. The 15% line comes from
2016 to 2022, where A alone passed it on 6% of theatre-weeks.

A is run twice: **A2** knows each week 1 to 2 weeks late, as ACLED's weekly table would allow (UCDP stands in for it), and **A6** 6 weeks
late, as UCDP itself comes out.

## Test

Mondays from 2 January 2023 to 14 September 2026, 25 theatres. Attack counts of these years were not read against F1 before.

Tests 1 and 2 leave out the Mondays when a jump is already known in the last 13 weeks. A is 0 there and F1 cannot happen there, so
keeping them would hand the forecast marks for its own definition.

1. **Timing.** The AUC inside each theatre of A2 with M beats the same chances moved in time inside each theatre: p below 0.05 in
   1,000 draws. It is also run on its parts: A2 on F1, and M on F2 from 2024 on every Monday.
2. **Against the old theatre chance**, on the 17 theatres and days it scores, with the old chance's line set so that both warn on
   the same number of Mondays: more flare-ups warned of a week or more ahead, with the 95% interval of the difference above zero
   (theatre-quarters resampled).
3. **Honest.** In bands of 0 to 5, 5 to 10, 10 to 20, 20 to 35 and 35 to 100%, what came true holds what was said inside its 95% interval.

Reported with them, passing or not: the share of flare-ups warned of a week or more ahead, days of notice, the share of warnings
that came true, warnings per theatre and year, the same for A6, for theatres with and without markets, and theatre by theatre.

A warning counts for a flare-up when it was on at a Monday 7 to 28 days before the flare-up's day. For F1 that day is the Monday of
the week that jumped. Notice is counted back to the first Monday of the unbroken warning, 12 weeks at most.

## What goes on the page

- Passing 1: the warning is shown on the theatre's page and the board, with what it rests on and its record on past years.
- Failing 1: it goes to the forward record only, and the page keeps what it has.
- Either way it is logged daily, hash-chained, and read again after a year against the same tests.

## ACLED's own counts, a rule written before they were seen

Added on 22 December 2026, before any of ACLED's data had been read. The test above stood in for ACLED by taking UCDP's counts as if they
arrived in a week or two. ACLED counts more kinds of attack and starts in a different year in each country, so its counts are tested on their
own before anything on the page uses them.

- **Counts**: ACLED's battles, explosions and remote violence, and violence against civilians, by country and week. No deaths. A country's
  first year only sets its usual, and it gets no forecast until two years are in.
- **Weights**: fitted again on ACLED's own weeks and jumps, with nothing else changed. Same features, same ridge, same lines, refitted each year on the
  years before.
- **The test**: the same Mondays, the same flare-ups as in test 1 (a UCDP jump or a coded attack, so the answer does not come from ACLED), and the
  state as built: the stronger sign alone. One whole week of counts is taken as missing.
- **Passes** at p under 0.05 on the time-shift test. Passing, ACLED's counts set the warning. Failing, they do not, and the result is reported.
- Reported beside it: the same against ACLED's own jumps, and how often warnings came true.
- **What it cannot see**: ACLED adds events to recent weeks later. The test reads the counts as they stand today, so live counts will be a little
  thinner than the ones tested.

### What came of it, and a second rule written before its run

Run on 22 December 2026 on ACLED's counts to 13 December: **does not pass**. Both signs against any flare-up: AUC inside each theatre 0.523,
p 0.195. So by the rule above ACLED's counts do not set the warning. Beside it: against UCDP's jumps p 0.42, against ACLED's own jumps
p 0.020. UCDP and ACLED count different things, so ACLED's weeks say little about when UCDP's jump.

That leaves one question open: can ACLED's counts warn of a jump in ACLED's own count? The 0.020 above has been seen, so it cannot answer that.

- **The test**: ACLED's counts against ACLED's own jumps, on the Mondays of 2018 to 2022, which no ACLED count has been scored on. Same features,
  ridge, lines and time-shift test, weights refitted each year on the years before, one whole week missing. One run.
- **Not wholly new**: the features were chosen on UCDP's counts of 2016 to 2022. The counts are new, the wars are not.
- **Passes** at p under 0.05. Then ACLED's counts may carry the attack sign, and the page says what each sign was shown to do: the markets for
  attacks they ask about, the counts for a jump in attacks as ACLED counts them. The failed test above stands and is said too, and the owner
  decides whether that goes live. Failing, ACLED's counts are used for nothing but to say that attacks have already jumped.
- Reported beside it, for 2018 to 2022 and 2023 to 2026: how many of ACLED's jumps came after a Watch or a Warning from the counts alone, and
  how often each came true.

Run once on 22 December 2026: **passes**, AUC inside each theatre 0.698, p 0.001. 40 of 47 jumps came a week or more after a Watch or a Warning.
Beside it, 2023 to 2026: 0.596, p 0.020, and 14 of 30.
