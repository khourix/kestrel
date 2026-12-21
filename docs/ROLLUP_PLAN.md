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
