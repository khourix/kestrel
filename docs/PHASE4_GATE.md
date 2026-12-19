# The phase 4 gate, 2026-12-19

Written by `tools/phase4-gate.py`; the test is in its docstring, written down before the first run. Two parts: no call per place left in the build, and seven whole days inside every budget.

**Verdict: does not pass yet.** Part 1 fails; part 2 is waiting for days (0 of 7 days inside every budget, no ledger yet).

## 1. Calls per place in the build

| Calls | Series |
|---|---|
| fetch_hapi_events | 29: acled_demo_ukraine, acled_viol_ukraine, acled_demo_europe_east... |

ACLED's series switch to the country record once it runs whole from 1997-01: it is empty.

Outside the build, the news job still searches once per theatre for 23 series (news_ukraine, news_europe_east, news_iran, news_iraq...): they move with the theatre sums, phase 5c.

## 2. Budgets, day by day

| Day | Build ledger | Runs at their time limit | Lake sources past their limit | Other failures |
|---|---|---|---|---|
| 2026-12-12 | no ledger yet | none | none | [warwatch.yml failure](https://github.com/khourix/warwatch/actions/runs/49011893549) |
| 2026-12-13 | no ledger yet | [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49177740677); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49171880776); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49165968827); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49159995745); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49154097074); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49148155925); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49142252540); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49136346061); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49091700591); [lake.yml 33 min](https://github.com/khourix/warwatch/actions/runs/49087220607); [lake.yml 33 min](https://github.com/khourix/warwatch/actions/runs/49082352319); [lake.yml 33 min](https://github.com/khourix/warwatch/actions/runs/49079179568); [lake.yml 35 min](https://github.com/khourix/warwatch/actions/runs/49075773058) | ucdp_candidate | none |
| 2026-12-14 | no ledger yet | [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49386560295); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49365017924); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49363783621); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49341870104); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49340477125); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49328360573); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49316239745); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49300011588); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49292428376); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49283830425); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49269791588); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49264450143); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49254197385); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49245120411); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49236725612); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49227329813); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49221879242); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49215069346); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49208577824); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49202135640); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49195818980); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49189633779); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49183465941) | ucdp_candidate | none |
| 2026-12-15 | no ledger yet | none | none | [lake.yml failure](https://github.com/khourix/warwatch/actions/runs/49514624023) |
| 2026-12-16 | no ledger yet | [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49887238409); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49862942842) | none | none |
| 2026-12-17 | no ledger yet | [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/50013739434); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/49987733630) | none | [nightlights-daily.yml failure](https://github.com/khourix/warwatch/actions/runs/50074937825) |
| 2026-12-18 | no ledger yet | [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/50389206780); [warwatch.yml 55 min](https://github.com/khourix/warwatch/actions/runs/50242633684) | none | [lake.yml failure](https://github.com/khourix/warwatch/actions/runs/50378375241); [nightlights-daily.yml failure](https://github.com/khourix/warwatch/actions/runs/50339231707) |

Runs a day, pull requests' trial runs left out: warwatch.yml 45.7, country-rotate.yml 0.1, lake.yml 34.7, imagery.yml 5.0, nightlights-daily.yml 1.9, adsb-daily.yml 1.6, news.yml 5.0, slow.yml 1.0 (time limits: warwatch.yml 55 min, country-rotate.yml 150 min, lake.yml 30 min, imagery.yml 120 min, nightlights-daily.yml 180 min, adsb-daily.yml 120 min, news.yml 50 min, slow.yml 60 min).
