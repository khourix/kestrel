# Plan: country levels that work, and theatres built from them

Written on 21 December 2026, before any of the numbers below were computed. Anthony asked, on 21 December 2026, for a
method that rolls countries up into theatres "that works", tested on past events and data, and for theatres that run
without his sign-off. He also chose that a country's level is drawn as an outline, not a fill, until it shows skill. This
plan fixes the variants, the outcomes, the split, the tests and the rule that picks the winner. Nothing here changes after
the first run. A change is a new dated section at the end that gives its reason, and the first run's numbers stay in the
report (`docs/ROLLUP.md`).

## Why

The country gate (`COUNTRY_LINES.md`, check 1) only tested how often calm countries reach Watch. Its check 2 found no skill:
the reading's AUC before escalation weeks was 0.572 against 0.565 for the same country a year earlier. On 21 December the
ten countries at Watch or above included Serbia, Cuba and El Salvador on news alone and Suriname, Senegal and Ghana mostly on
fires (dry-season burning), while Ukraine, Sudan and Yemen read Steady. Theatres do not use their members' levels at all:
the Americas read Steady while Colombia and Cuba read Elevated.

## What it builds

- `tools/rollup-study.py`. It may use numpy; the build never runs it. It scores every country (`countries.csv`, 250) on
  every Monday, Tuesday and Wednesday from 1 April 2024 to 30 November 2026, as the build would have on that day
  (`countryreading.rows(..., asof=day)`, the live calibration `countryreading.calib()`, equal weights), and keeps for each
  country-day the reading, level, each live domain's z, and the same reading with `fires` left out. It writes
  `docs/ROLLUP.md`. A `--cache` file keeps the scores so the report can be rewritten without rescoring.
- Nothing in the build changes in the study PR. The build follows in later PRs, under the rule in "What ships".

## Country variants

Each is computed from the same scored rows. "Level" means the engine's level on the country's own lines.

| Id | Rule |
|---|---|
| C0 | Today's rule: the Wednesday's reading and level. |
| C1 | Breadth: as C0, but Watch or above needs at least two live domains with z of 1 or more. A day that fails keeps its reading and is shown as Steady (its reading is capped just below its Watch line). |
| C2 | Persistence: the mean of the Monday, Tuesday and Wednesday readings, and its level on the same lines. |
| C3 | No fires: as C0, with the `fires` row left out of the reading. |
| C4 | C1 and C3 together. |
| C5 | C1, C2 and C3 together. |

## Theatre roll-ups

A theatre is the 25 groups in `warwatch/data/theatres.json` as committed today, the 8 provisional ones included. Each
roll-up reads only its members' country readings under one country variant.

| Id | Rule |
|---|---|
| R1 | Highest core member: the theatre's reading is the highest core member's reading, and its level that member's level. |
| R2 | R1, and a party or neighbour counts at half its reading (its level one step down). |
| R3 | Population-weighted mean of the core members' readings (`countries.csv` population). |
| R4 | Any of several: 100 x (1 - the product over core members of (1 - reading / 100)). |

R3 and R4 have no lines of their own, so they get theatre lines set on the fit period: the calm theatre-day quantiles at
90%, 95% and 99% become Watch, Elevated and Critical, as the engine's lines are drawn. R1 and R2 use the members' lines.

## Outcomes

Days are Wednesdays only. The UCDP months published (`country_weights.json`, `ucdp_through`, 2026-10-31) decide the last day
whose label is known: a day needs its 56 days after to be inside them, so days run to 2026-09-05.

- **Country positive:** an escalation week (`data/escalation_weeks.csv`) starts for the country 1 to 30 days after the day.
  **Country calm:** as `COUNTRY_LINES_PLAN.md` defines it (no escalation week starting in the 28 days before or the 56 days
  after, and fewer than 25 UCDP deaths in the 28 days up to it). Other days are left out.
- **Theatre positive:** an escalation week starts for any core member 1 to 30 days after the day, or an event in
  `data/events.csv` labels the theatre (`theatres.py`'s member rule, THEATRES.md) 1 to 30 days after it.
  **Theatre calm:** no core member is in a country positive or a non-calm day, and no labelling event falls in the 28 days
  before or the 56 days after.

## Split

- **Fit:** 1 April 2024 to 31 March 2025. Every choice below is made on these days only.
- **Test:** 1 April 2025 to 5 September 2026. Read once, for the chosen variant and roll-up and for C0 and R1 beside them.

## Tests

For each variant on the fit days, and for the chosen ones on the test days:

1. **Calm share:** the share of calm days at Watch or above (5% to 15% passes) and at Critical (3% or less passes), as check 1.
2. **AUC:** positive days against calm days, with a 95% interval from 1,000 resamples of countries (of theatres, for
   roll-ups), seed 20261221.
3. **Shifted control:** the same AUC with each day's label paired with the same place's reading 365 days earlier. The
   shifted readings come from the same scoring (the study scores the year before the first day too).
4. **Hit and alarm rates:** the share of positive days at Watch or above, and the share of calm days at Watch or above,
   so the trade is readable in plain numbers.

## Choice

- **Country variant:** among C0 to C5 that pass test 1 on the fit days, the one with the highest fit AUC. A tie within 0.005
  goes to the simpler rule (lower id).
- **Roll-up:** among R1 to R4 under the chosen country variant, the one with the highest fit AUC among those that pass
  test 1. Same tie rule.
- **Skill:** a level has skill when, on the test days, its AUC is 0.60 or more and the lower end of its 95% interval is above
  the shifted control's AUC.

## What ships

Whatever the result, the chosen country variant and roll-up replace today's rules in the build, because they are the best
of the rules tried on fit days that never see the test. What the result decides is the colour:

- A country level with skill is drawn as today's fill and chip colour. Without skill, as Anthony chose: an outline on the
  map and a grey chip with its word.
- A theatre level from the roll-up with skill is drawn in colour; without it, the same outline and grey chip.
- The theatre's lead sentence names the member that sets its level, and says when a party or neighbour is at Watch or above
  but does not add to the level.
- Today's theatre reading and model (route B, K9) stay on the theatre page as a context number until a later plan compares
  them with the roll-up on days that both cover. They cover only October 2026 onward, so this study cannot.

## Theatres without sign-off

These follow from Anthony's choice on 21 December 2026 and are rules, not results, so they ship with the build PRs:

- **Confirm:** a provisional theatre becomes a full theatre 30 days after it opened when every core member has a reading and
  sight Fair or better. The day is written to `theatres.json` by the build tool, never by hand.
- **Open:** a country outside every theatre that holds Watch or above under the chosen variant on 7 of the last 10 days, and
  has fighting (ACLED violence above twice its usual, or 25 or more UCDP state-based deaths in 12 months), opens an
  emerging theatre named after it. Its members come from the event data as the next rule says. It closes after 60 days with
  no core member at Watch or above and no fighting.
- **Members:** once a month a tool rewrites core, party and neighbour for every theatre from the last 12 months of ACLED and
  UCDP: a country where force was used is core, a state that used force there from outside is a party, and a neighbour with
  cross-border fighting, fire or closures is a neighbour, by THEATRES.md's rules. The diff is written to the Record. A hand
  entry stays only as an override with a reason and an end date.
- **Now:** a theatre's Now is the most severe rule-based Now among its core members, with that member's line. A country with
  no rule word of its own shows none; it never takes its theatre's sentence. A hand word stays only as an override with an
  end date.

## Limits, said in advance

- Country history starts in April 2024 for most families, so the fit year is short and the test has about 17 months.
- Escalation weeks come from UCDP deaths, so they measure fighting that kills, not strikes at sea or a blockade.
- If no variant has skill, the result says so, and every level stays an outline until a later plan finds one.

## 21 December 2026, round 2: the escalation chance as the country level

Written after round 1's report (`docs/ROLLUP.md`) and before any number below was computed. Round 1 found no rule with skill:
the country reading's test AUC was 0.551 against 0.523 shifted, and the best roll-up's 0.594 against 0.540, both with
intervals reaching below the control. The reading only measures how far a country's signals sit from their own usual. The
phase 5a country model (`COUNTRY_MODEL_PLAN.md`, `docs/COUNTRY_MODEL.md`) adds what the conflict-forecasting literature finds
strongest, the country's own conflict history, and its escalation part passed its own gate (AUC 0.950, beating chances
shifted in time, p 0.023). Round 2 tests that chance, under this plan's labels, split and skill rule, as the base of the
country level and of the roll-up.

- **C6:** the phase 5a escalation chance, out of sample: each Monday's published chance from the model fitted only on the
  years before (with its 30-day embargo), as `validate_country.rolling` and `published` give it. A Wednesday reads the Monday
  two days before. Its lines are the fit period's calm country-day quantiles at 90%, 95% and 99%, as R3's are.
- **Roll-ups on C6:** R5, any member: 1 minus the product over core members of (1 minus their chance). R6, the highest core
  member's chance. R7, the population-weighted mean of the core members' chances. Lines as R3's.
- **Choice and skill:** unchanged. C6 is tested on its own (test 1 on the fit days, then the test days). The roll-up is
  chosen among R5 to R7 on the fit days.
- **What ships:** if C6 has skill, a country's level is its C6 level, in colour, and the 0 to 100 reading stays beside it in
  grey as the signals' part. If not, round 1's rule stands. A roll-up with skill gives theatres their level in colour; if
  none has skill, R3 (round 1's choice) gives the level, as an outline and a grey chip.
- **Said in advance:** the ridge strength of the phase 5a model was chosen using its test years (`docs/COUNTRY_MODEL.md`), so
  C6's numbers may be a little optimistic. The escalation part of that model and this plan's country positives are both
  made from UCDP escalation weeks; the model learns only from years before each test year, so the test days are out of sample.

## 21 December 2026, round 3: the rule that was live, and what a theatre shows until the next one

Written after the site had switched. The theatre rule that went live on 21 December (the most at-risk core country's chance, on
the countries' lines) was a choice made after round 2 and had not been through this plan's calm test. `tools/rollup-study3.py`
puts it through round 2's test days with nothing fitted. It fails: 74.9% of calm theatre-days read Watch or above against a
limit of 15%, and 21.6% read Critical against a limit of 3% (`docs/ROLLUP.md`, round 3).

Anthony chose on 21 December 2026 that a theatre's colour should mean only its own conflict: the fighting between that
theatre's own sides. That rule gets its own section here, written before its numbers are computed. Until it passes:

- a theatre with one core country takes that country's level;
- a theatre with several core countries has no level, and shows how many of them stand at each level.

## 21 December 2026, round 4: a theatre's own conflict

Written before any number below was computed. Anthony's choice: a theatre's colour counts only the fighting between that
theatre's own sides. This round is only about theatres with two or more core countries; a one-country theatre keeps its
country's level whatever happens here.

**Own fighting.** From UCDP's events (GED 26.1 to 2025, candidate releases to November 2026), a theatre's own fighting is every
event in one of its core or party countries that is one of these:

1. **Between members:** state-based, with the governments of two different members (core or party) on opposite sides.
2. **Across a border:** state-based, where a member's government fights in another member's country, whoever it fights. For
   example Saudi Arabia against the Houthis in Yemen, or Pakistan in Afghanistan.
3. **One group in several countries:** an armed group that UCDP names, fighting in two or more core countries, with 25 or
   more deaths in each in the 12 months before the day. All its fighting in those countries counts.

In cases 1 and 2 at least one side or the place must be a core country. Violence against civilians only (type 3), sides UCDP
could not name (XXX codes), and fighting in a neighbour (spillover) do not count. So Pakistan's war with the TTP colours a
theatre with India only if India or its government is in it.

**What is known on a day.** UCDP's deaths arrive late, so every rule sees events up to 60 days before the day, as the country
model does (`known_lag`).

**Labels.** The label follows the meaning. On the own fighting's weekly deaths, summed over the theatre:

- **Own positive:** an own escalation week (25 or more own deaths, and at least three times the median of the 52 weeks before,
  as `escalation.py` defines it for a country) starts 1 to 30 days after the day, or an event in `events.csv` that labels the
  theatre and has a member acting against or inside another member falls 1 to 30 days after it.
- **Own calm:** no own escalation week and no such event starts from 28 days before to 56 after, and own deaths in the 28 days
  before are under 25.
- Round 1's labels (any escalation in any core member) are kept beside them as a second reading.

**Rules.** `p` is a country's escalation chance (round 2's, out of sample), and `s` the own share of that country's deaths in
the 365 days that are known on the day (0 when it has none).

| Id | Rule |
|---|---|
| O1 | 1 - product over core members of (1 - p x s), on the countries' lines (1.0%, 2.7%, 9.9%) |
| O2 | O1's chance, on lines at the 90%, 95% and 99% quantiles of the fit period's own-calm days |
| O3 | a logistic model of the own positive on the theatre's own fighting only: log(1 + own deaths in the known 365 days) and log(1 + own deaths in the known 91 days), fitted on the theatre-days before 1 April 2025 whose label was known by then, on the countries' lines |

**Tests**, on the same Wednesdays as before (fit 1 April 2024 to 31 March 2025, test 1 April 2025 to the last day whose label
is known):

1. **Calm:** at most 15% of calm days at Watch or above and at most 3% at Critical, on the own labels and also on round 1's.
2. **Not silent:** at least half of the own-positive days at Watch or above. This replaces the plan's lower limit of 5% on calm
   days, which was there for the same reason.
3. AUC with its interval, and the same rule 365 days earlier, are reported and decide nothing, as Anthony asked for the calm test.

**Choice:** among the rules that pass 1 and 2 on the fit days, the highest AUC on the own labels; a tie within 0.005 goes to
the lower id. That one rule is read once on the test days. If it passes 1 and 2 there, theatres with several countries take its
level, in colour. If none passes, they stay without a level, the result is written here, and no other rule is tried on these
test days.

**Said in advance.** The own fighting of a theatre that has been quiet for a year is zero, so O1 to O3 cannot see a first
outbreak coming; a clash such as India and Pakistan's in May 2025 would raise the level after it, not before. Theatres whose
trouble is not deadly (Korea, the South China Sea, Europe's eastern flank, the Caribbean) will read Steady nearly always.

**Result, 21 December 2026.** O2 was chosen on the fit days and does not pass on the test days: 21.2% of own-calm days at Watch
or above against a limit of 15%, and 8.2% at Critical against 3% (`docs/ROLLUP.md`, round 4). Theatres with several countries
stay without a level.

## 22 December 2026: Now, for a theatre that shares its country's page

The Now rule above (Theatres without sign-off) says a country never takes its theatre's sentence. For the thirteen theatres that carry their own country's name,
which share one page with it, the pair says one Now (COUNTRY_NOW_PLAN.md, 22 December 2026). Every other country keeps the rule.
