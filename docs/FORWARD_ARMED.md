# Forward record, armed-force shadow model (hidden from the page)

Every day the live build appends its probabilities for every theatre it covers to `forward/log_armed.csv` before any outcome is known. Each row carries the hash of the row before it, so a later edit anywhere breaks the chain from that row on; `python3 kestrel/forward_score.py` checks it. This report scores the forecasts that have matured: made at least 30 days before `kestrel/data/events_through.txt` (2026-11-30), outside the 30 days after an event.

Chain: **intact**, 1,476 rows, 2026-10-08 to 2027-01-02.

Matured forecasts: 307 theatre-days, 67 followed by an event within 30 days (21.8%).

| Measure | Value |
|---|---|
| Brier score of the published probability | 0.1714 |
| Brier score of each theatre's base rate | 0.1706 |
| Brier skill against the base rate | -0.005 |
| AUC | 0.770 |

| Level | Forecasts | Mean probability | Event rate that followed |
|---|---|---|---|
| Normal | 171 | 3.0% | 12.3% |
| Watch | 58 | 7.6% | 5.2% |
| Elevated | 64 | 13.3% | 50.0% |
| Critical | 14 | 26.4% | 78.6% |

Chance of an event in any theatre within 30 days: mean forecast 70%, followed by one 100% of days (an upper bound is expected, as theatres move together).

Descriptions (not gates):

| Forecast | Days | Events | Brier | Log score | Brier skill vs base |
|---|---|---|---|---|---|
| Published probability, all days | 307 | 67 | 0.1714 | 0.5544 | -0.005 |
| Base rate, all days | 307 | 67 | 0.1706 | 0.5378 | +0.000 |

Compare with the validation report (`docs/MODEL_ARMED.md`): the backtest can be tuned, this cannot.

## Forward gates

Read once, when 365 days have matured: Brier skill against the base rate above 0, the lower end of the AUC interval (resampling theatre-months) above 0.5, and the AUC beating a shuffled-timing control (each theatre's probabilities shifted in time against its outcomes, 1,000 shifts) at p < 0.05 / 5 = 0.0100, one share for each forecast read (any event in 30 days, armed force in 30 days, a strike wave in 7 days, any event in 30 days without the conflict-history terms, and the LLM forecaster's any event in 30 days). The first two alone pass as often for a forecast with its timing scrambled as for the real one, so the third is what tests timing. From 90 matured days the same numbers are shown as an interim description; only the read at 365 days can promote a target.

Not read yet: 22 of 90 matured days for the first interim report, 365 for the read.
