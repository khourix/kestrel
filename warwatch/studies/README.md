# Studies

One-off studies, each run by hand to answer one question and write its report to `docs/`.
The live build never imports them. Each adds `warwatch/` to its path, so it reads the same modules the build uses:

    python3 warwatch/studies/timingstudy.py

| Script | Report |
| --- | --- |
| `basesites.py` | builds the base registry (`data/bases.json`) |
| `basespike.py` | base watch feasibility test; chips in `docs/basespike/` (report not kept) |
| `featurelab.py` | better transformations of the held data against the labelled events (report not kept) |
| `featurestudy.py` | features and method changes against the published model (report not kept) |
| `indicatorstudy.py` | which tracked indicators rose before past events (`backtest/indicatorstudy.csv`) |
| `nullfit.py` | a null-model check for the indicator studies |
| `outsidestudy.py` | outside forecasts against past events (report not kept) |
| `predstudy.py` | GPR indices against events (`backtest/predstudy/`) |
| `sourcestudy.py` | shared reading of the sources for the studies |
| `timingstudy.py` | timing study on the held data (`backtest/timingstudy.csv`) |
| `tradelab.py` | the Toyota indicator test (report not kept) |
| `wikistudy.py` | Wikipedia page views against past events (report not kept) |

Studies the live build imports (`basestudy.py`, `leadstudy.py`) and the ones the monthly refit runs (`eventstudy.py`, `calibrate.py`,
`improve.py`) stay in `warwatch/`.
