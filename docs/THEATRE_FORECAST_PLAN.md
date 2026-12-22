# Plan: a forecast made for the theatre itself

Written on 22 December 2026, before any number from 2019 or later was computed for it. Anthony asked for the best way to turn
country data into theatres, for how theatres are identified, and for theatre forecasts and risks like the ones the site had,
with better predictive power. The results go to `docs/THEATRE_FORECAST.md`, written by `tools/theatre-forecast-study.py`.

## Why a new study

- The four rounds of `ROLLUP_PLAN.md` asked which rule for combining country levels keeps calm days quiet. That is a test for a
  list of 250 mostly peaceful countries. A theatre is on the list because it is dangerous, so a good forecast is high there
  even on many calm days. What a forecast must do is be right about how often things happen, and know better than the
  theatre's own average. This plan tests that.
- The old theatre chance (`MODEL.md`) forecasts a hand-coded event. Its Brier skill is +0.005 and its AUC 0.633, and the same
  chances moved in time do as well (p 0.18).

## Development, already seen (2005 to 2018)

Tried on theatre-weeks of 2005 to 2018 only, each year scored by a model fitted on the years before it:

- Whether a theatre's own total deaths escalate within four weeks: a model fitted on the theatre's summed fighting beats
  its base rate by 12%, the highest member country's chance by 10%, and "any member" by 5%.
- With deaths known one week late instead of nine, the 12% becomes 17%. ACLED's monthly sums, two weeks late, close about a
  tenth to half of that gap. Counts of conflict news close none of it.
- Deaths in the next 13 weeks: the sum of country forecasts and a direct forecast do equally well, 11% better than "no change".
- Knowing the fighting of linked partners (a shared war or armed group) adds nothing to a country's own forecast. Links say
  what belongs together. They do not improve the forecast.

## Places

The 25 theatres in `theatres.json` as written by hand on this day. A theatre's deaths are the sum over its core countries of
UCDP's deaths in organised violence, weekly from January 1989 (GED 26.1 to 2025, candidate releases to November 2026).

## Targets

| Id | What it says | Known for |
|---|---|---|
| T1 | A week starting within the next four weeks is an escalation week for the theatre's total: 25 deaths or more and at least three times the median week of the year before (`escalation.py`'s rule on the sum) | every theatre |
| T2 | A codebook event files under the theatre within 30 days: the old model's label, on the days it scores | 17 theatres |
| T3 | Deaths in the next 13 weeks, as log(1 + deaths) | every theatre |
| T4 | Deaths in the next 13 weeks reach 25, 250 and 2,500 | every theatre |

## Forecasts

All are weekly, on Mondays, fitted on earlier years only with a gap longer than the target.

| Id | For | What it is |
|---|---|---|
| base | T1, T4 | the theatre's own rate so far, with one year of the all-theatre rate mixed in |
| R5, R6 | T1 | any member, and the highest member, of the live country chances (out of sample, `rollup-study2.py`) |
| old | T1, T2 | the old theatre chance, out of sample (`validate.py`), on the 17 theatres it covers |
| D1 | T1 | logistic on the theatre's own fighting, 60 days late: deaths in 52, 13 and 4 weeks, escalation weeks in one and three years, weeks since the last, and two trends. Fitted on every country and theatre since 1990 |
| D2 | T1 | D1 with UCDP read when it is published: a month is known from the 21st of the month after it |
| D3 | T1 | D2 joined in log-odds with R6, weights fitted on earlier test years |
| none | T3 | no change: the last 13 known weeks again |
| sum | T3, T4 | the sum of a direct forecast for each core country |
| direct | T3, T4 | a ridge regression on the theatre's own fighting, D2's inputs; T4 from its past errors |

ACLED is left out of every candidate. Its terms bar products that compete with its own forecasts, so using it needs its answer
first.

## Choice and test

- **Choose** on Mondays of 2021 and 2022: the lowest Brier score on T1 among R5, R6, D1, D2 and D3, and the lowest squared
  error on T3 between sum and direct. A tie within 1% goes to the simpler one (the order above).
- **Test** on Mondays from January 2023 to the last one whose target is known. Read once.

The chosen T1 forecast passes when, on the test days:

1. its Brier score beats the theatre's own base rate, with a 95% interval above zero (theatre-years drawn again 1,000 times);
2. its Brier score beats the old chance's on the 17 theatres, the old chance first refitted to T1's rate so that it is not
   punished for aiming at another target;
3. it beats itself moved in time inside each theatre (300 random circular shifts), p below 0.05 on the Brier score;
4. it is honest: in each of its bands the rate that followed lies within the 95% interval of what it said, or within 5 points.

The chosen T3 forecast passes when its squared error is below no change's with a 95% interval above zero.

T2 is reported for the chosen T1 forecast and the old chance side by side, and decides nothing: no forecast here is fitted to it.

## Said in advance

- 2024 to 2026 have been read before, by the four roll-up rounds, for other rules and labels. No forecast here was tried on them.
- UCDP's 2026 figures and its history are today's versions, not what was published on each day. Early counts are usually lower.
- Theatres with no fighting (the Taiwan Strait, Korea, the eastern flank) have nothing to learn from deaths. T1 will say close
  to zero for them, which is true and of no use. They need another number, and the report says which one the data supports.
