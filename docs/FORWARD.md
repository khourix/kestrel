# Forward record

Every day the live build appends its probabilities for every theatre it covers to `forward/log.csv` before any outcome is known. Each row carries the hash of the row before it, so a later edit anywhere breaks the chain from that row on; `python3 kestrel/forward_score.py` checks it. This report scores the forecasts that have matured: made at least 30 days before `kestrel/data/events_through.txt` (2026-11-30), outside the 30 days after an event.

Chain: **intact**, 1,490 rows, 2026-10-07 to 2027-01-02.

Matured forecasts: 319 theatre-days, 68 followed by an event within 30 days (21.3%).

| Measure | Value |
|---|---|
| Brier score of the published probability | 0.1641 |
| Brier score of each theatre's base rate | 0.1617 |
| Brier skill against the base rate | -0.015 |
| AUC | 0.855 |

| Level | Forecasts | Mean probability | Event rate that followed |
|---|---|---|---|
| Normal | 54 | 3.2% | 0.0% |
| Watch | 190 | 7.7% | 13.2% |
| Elevated | 75 | 14.7% | 57.3% |
| Critical | 0 | n/a | n/a |

Chance of an event in any theatre within 30 days: mean forecast 72%, followed by one 100% of days (an upper bound is expected, as theatres move together).

Descriptions (not gates):

| Forecast | Days | Events | Brier | Log score | Brier skill vs base |
|---|---|---|---|---|---|
| Published probability, all days | 319 | 68 | 0.1641 | 0.5005 | -0.015 |
| Base rate, all days | 319 | 68 | 0.1617 | 0.4906 | +0.000 |
| Published probability, days with a market | 157 | 35 | 0.1565 | 0.4560 | -0.011 |
| Market, calibrated | 157 | 35 | 0.2145 | 0.9049 | -0.385 |
| Blend (30% market in log-odds) | 157 | 35 | 0.1846 | 0.5749 | -0.192 |

Compare with the validation report (`docs/MODEL.md`): the backtest can be tuned, this cannot.

## Forward gates

Read once, when 365 days have matured: Brier skill against the base rate above 0, the lower end of the AUC interval (resampling theatre-months) above 0.5, and the AUC beating a shuffled-timing control (each theatre's probabilities shifted in time against its outcomes, 1,000 shifts) at p < 0.05 / 5 = 0.0100, one share for each forecast read (any event in 30 days, armed force in 30 days, a strike wave in 7 days, any event in 30 days without the conflict-history terms, and the LLM forecaster's any event in 30 days). The first two alone pass as often for a forecast with its timing scrambled as for the real one, so the third is what tests timing. From 90 matured days the same numbers are shown as an interim description; only the read at 365 days can promote a target.

Not read yet: 23 of 90 matured days for the first interim report, 365 for the read.
