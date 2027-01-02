# Theatres as groups of countries

December 2026. Phase 5 of PER_COUNTRY.md makes each theatre a group of countries and sea lanes instead of a
box and a list of codes. This change writes the groups down and gives every event the countries it touched.
Nothing in the live model reads these files yet. The model switches to them only after a parallel run that
compares the two ways side by side.

## The files

`kestrel/data/theatres.json` lists the 17 theatres, and since 19 December 2026 eight provisional ones (below). Each one lists
its countries by role, using ISO3 codes:

| Role | Meaning | Weight in sums (`sum_weights`) | Weight in chances (`chance_weights`) |
|---|---|---:|---:|
| `core` | The fighting would happen there. | 1 | 1, its chance of being hit |
| `party` | A state that would fight, mostly from its own ground. | 0 | 1, its chance of acting |
| `spillover` | A neighbour that takes fire, refugees or closures. | 0 | 0.5, its chance of being hit |

A theatre's series add up its core members only. Parties and neighbours count through their own country's
chance when the members' chances are combined, and they still decide which events a theatre counts (below).
Until 16 December 2026 the sums used core and party 1, spillover 0.5. The phase 3 gate (PER_COUNTRY.md)
showed a party's whole country swamping the sums, the United States in Iran's or China in the South China
Sea's, and Anthony chose core members only. Nothing live reads the weights yet. A theatre can also list sea `lanes`. Each lane has
its shores, and lanes with a PortWatch chokepoint carry the same box as `config.CHOKE_BOX`. The 17 theatres
hold 48 countries; a country can belong to more than one theatre, for example Iran is core of `iran` and a
party to `gulf`, `iraq` and `israel`.

`kestrel/data/event_scope.csv` has one row for every row of `events.csv`, in the same order:

- `where`: the countries where force was used, the main one first. The column matches `event_countries.csv`,
  which the SAR study reads, converted to ISO3; a test keeps the two files in step.
- `acting`: the countries that used force. It was filled in from each event's description and source. Five
  rows are blank: the Baltic cable and pipeline damage, where no state has been named.
- `areas`: the lanes the event touched, such as `hormuz` for a tanker seizure in the strait.

`kestrel/theatres.py` reads both files. `scope()` refuses a scope file that is out of step with
`events.csv` and never guesses. `problems()` reports unknown codes, unknown lanes, a country listed in two
roles of one theatre, and a theatre with no core.

## Kinds of event

Each event gets a kind from its three lists. Of the 176 events:

| Kind | Rule | Events |
|---|---|---:|
| `wave` | Force hit three or more countries. | 5 |
| `sea_air` | The event touched a lane, and hit fewer than three countries. | 42 |
| `cross_border` | More than one country used force or was hit. | 102 |
| `inside` | One country, its own ground. | 27 |

## Which theatres an event labels

An event labels a theatre when any of these hold:

1. Force was used in a core member, or by a core member anywhere.
2. A member of the theatre (core or party) used force in a spillover member.
3. It touched one of the theatre's lanes.
4. A party held a named exercise wholly on the ground of the theatre's members. Zapad, held in Belarus and
   Russia, labels `ukraine` and `europe_east`. China's drills around Taiwan do not label `scs`.

A party's force used elsewhere does not count. The United States striking the Houthis labels `yemen`, not
`venezuela`. Japan's own events do not label `taiwan` unless a Taiwan member caused them.

## How this compares with the codebook's filing

Until now, the model's labels came from the codebook's filing: `theatre` plus `site_theatre`. The rule above
keeps every one of those labels except seven. Each of the seven is a use of force in Syria by a state that is not
a member of the theatre it was filed under:

- Six Syria events filed under `israel`: Turkey's Olive Branch (20 Jan 2018) and Peace Spring
  (9 Oct 2019), the US, UK and French strikes on chemical sites (14 Apr 2018), the Balyun strike on Turkish
  troops (27 Feb 2020), the HTS offensive and fall of Assad (27 Nov 2024), and Jordan's strikes after the Karak
  church attack (26 Oct 2026). All six still label `syria`.
- The US strikes on Iran-backed militias in eastern Syria (25 Feb 2021), filed under `iran`. It still labels
  `syria`.

They stay dropped: none had an Israeli actor, and none touched Iranian ground. The test `test_the_member_rule_keeps_every_filed_label_but_the_listed_ones`
lists the seven, so any change to the rule or the files that drops another label fails CI.

The rule adds 42 labels the filing did not have:

| Theatre | Filed | By the rule | Mostly |
|---|---:|---:|---|
| `israel` | 29 | 38 | Iran and Israel's exchanges, and Israel's strikes in Iran and Yemen |
| `gulf` | 10 | 24 | Tanker attacks and seizures in Hormuz and the Gulf of Oman (through the lanes), and Gulf states' own strikes |
| `ukraine` | 14 | 20 | Zapad 2021 and 2025, Allied Resolve in Belarus, events on the eastern flank, and Ukraine's strike in Benghazi |
| `iran` | 37 | 38 | |
| `iraq` | 10 | 12 | |
| `yemen` | 26 | 27 | |
| `syria` | 17 | 18 | |
| `southasia` | 4 | 5 | |

The other nine theatres are unchanged. The parallel run in phase 5 tests whether these labels score better
than the filing. Until then, the live model keeps the filing.

## Adding an event

Add the row to `events.csv` as the codebook says. Then add a row to `event_scope.csv` in the same place,
with `where`, `acting` and `areas`. Use ISO3 codes, separated by `;`, and lane ids from `theatres.json`.
Also add the row to `event_countries.csv` until the SAR study reads the scope file. The tests fail until all
three files agree.

## Adding a theatre

Add it to `theatres.json` with at least one core member, and to `config.THEATRES`. A test checks that the
two lists hold the same theatres. Every country the live feeds read for a theatre (`config.ADVISE` and
`config.EVENTS_IN`) must be one of its members.

A new theatre can open as provisional first, as the spec's eight candidates did in phase 5b
(THEATRE_ROUTES_PLAN.md): it carries `"status": "provisional"`, its `"opened"` date and a `"name"`, and it stays out of
`config.THEATRES` until phase 5c switches the site to the file. The codebook has watched it only since it opened, so its labels
are unknown before that day, and its members do not join the 48 countries that the country model reads codebook labels for.
It is confirmed by rule since 21 December 2026 (below); Anthony can still confirm or change it by hand.

## Theatres that run themselves (21 December 2026)

Anthony asked on 21 December 2026 that theatres need no sign-off. `theatrelife.py` checks four rules each day, written in
`docs/ROLLUP_PLAN.md` before they ran, and appends what changed to `forward/theatre/life.csv` (hash-chained, never edited by
hand). `theatres.load()` applies that record on top of this file; `theatres.load(raw=True)` gives the file as written.

- **Confirmed**: a provisional or emerging theatre, 30 days after it opened, once every core member is seen at least fairly.
  Its status becomes `confirmed`: the page drops "Provisional", and the codebook still has no labels before its opening day.
- **Opened**: a country outside every theatre (as core or party) at Watch or above on 7 of the last 10 days, with fighting
  (25 or more UCDP state-based deaths in 12 months, or ACLED political violence above twice its usual with 10 or more events)
  that crosses a border: another state's government fights there, or the same named armed group also fights in a land
  neighbour, with 25 or more deaths in 12 months in UCDP's events (`theatrelife.country_links`). The theatre opens with that
  country and those neighbours as its core, and the states that fought there as parties. A war inside one country stays on
  that country's page, and an armed group that already belongs to an open theatre opens no second one. The links are read once
  a month and kept in `history/theatre_links.json`. Before 21 December 2026 any country with fighting could open a theatre,
  and eight one-country theatres would have opened on 25 December.
- **Closed**: a theatre the rule opened, after 60 days in a row with no core member at Watch or above.
- **Members**: once a month, an emerging, provisional or confirmed theatre adds as parties the states whose governments fought
  in a core member in UCDP's candidate events of the last 12 months (25 or more deaths). Core members are never removed.

The 17 theatres watched since 2018 are never changed by a rule. Anthony's edits here are overrides: add `"hand": true` to a
theatre and no rule touches it; a hand entry with `"status": "closed"` keeps that id closed or never opened.

Since 22 December 2026 a theatre's level is its early warning (`kestrel/warning.py`; the plan is `docs/WARNING_PLAN.md`, the
test `docs/WARNING.md`): Steady, Watch, Warning or Flaring up, for all 25 theatres, the provisional ones too. It asks whether the
theatre could flare up in the next four weeks, from two signs kept apart: betting markets that ask about an attack by a date
(`marketwarn.py`) and the pattern of weekly attack counts (`flareup.py`). Deaths play no part, and the stronger sign alone sets
the level. Every day's warnings go to the hash-chained `forward/theatre/warning.csv`. `THEATRE_WARNING = False` in config.py
puts back what came before: from 21 December the level came from the theatre's countries (`theatrelife.roll_theatres`,
`docs/ROLLUP.md` rounds 3 and 4), its one core country's level, or none for a theatre with several. The countries keep their own
levels on the theatre's page, the theatre's own reading stays beside it as "Today's signals", and its Now comes from its most
severe core member.