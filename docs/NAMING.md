# Naming: one name for each thing (version 2)

Use these words everywhere a reader sees them: the app, the share cards, link previews, the feed,
page titles and addresses. When a new place needs a name, add it here first.

| Thing | Say | Not |
|---|---|---|
| The app | Kestrel | WarWatch, Kestrel Watch |
| The home page | World | Overview, Watch, Home |
| World's right panel with nothing open | Today | What changed (that is one part of it), the feed |
| The parts of a theatre's page | Now, Signals, Sites, At sea, Events, History, Who | Overview, Ground, Context, tab |
| The cards of a theatre's page | Next four weeks, Attacks each month, What bettors expect, Tripwires, Signals, Sites seen from space, Military aircraft, Numbers to know, Sea lanes, What changed here, Reported on the ground, Since 2018, The test model, Who is involved | |
| The parts of a country's page | Now, Signals, Advice, Attacks, Places, Alerts, History | Overview, Ground, Context, tab |
| The cards of a country's, a site's and a sea lane's page | Furthest from its usual, What governments tell their travellers, Attacks each month, Neighbours, Official alerts, Outside forecasts and counts, How well Kestrel sees here, What changed, Radar on each pass, Where it is, Ships through, Attacks and threats, Its shores | |
| A mark of the globe, on its page | ship report, military aircraft, navy or coast guard ship, unusual heat, official alert, airport, sea warning, airline flight, ships gone dark, ship waiting at sea | peek, pop-up, incident, vessel |
| World's five lists | Reports from ships, Sites that look different, Tripwires, Signals far from usual, Data health | |
| The 30 days along the globe's foot | the timeline; its rows: Ships attacked, Sites changed, Tripwires, Unusual heat, Official alerts | day strip, replay bar |
| A tripwire that went off this week | on ("3 of 12 on"), fired (on its day) | lit, tripped |
| The page of every signal | Signals | Series, public series, indicators |
| One public data series Kestrel reads | signal | series, indicator |
| The satellite page (its address stays `/ground/`) | Satellite | Ground, Bases, Imagery |
| The record of past calls | Record | Track record |
| How to read Kestrel | Guide | Glossary |
| The list of what moved | What changed | Changes, Notifications, This week |
| A fixed yes or no rule | tripwire | tell, trigger |
| The 0 to 100 number | Signals, or the signals number | reading, index |
| A theatre's outlook for the next four weeks | early warning: Steady, Watch, Warning, Flaring up | level, risk |
| A country's chance of a serious escalation within 30 days | standing danger: Steady, Watch, Elevated, Critical | level, warning, risk |
| One value a sensor or a source gave | reading (a radar reading) | |
| Any country, theatre, sea lane or site | place | area, location |
| The index of every place | Places | Countries, Directory |
| A country a theatre is about | core member | primary |
| A country with forces in a theatre's fight | party | actor, belligerent |
| A country next door that feels a theatre's fight | neighbour | spillover (the data keeps `spillover`) |
| A strait, canal or sea that ships cross | sea lane | lane alone in headings, chokepoint |
| A base, port, plant or dam the satellites watch | site | base (except a military base by name) |
| One time a satellite crossed a site | pass ("on 3 of 9 passes") | scene, acquisition |
| A signal's page | What it says, Over time, Where it comes from | Details, Series |
| How well the app sees a place | sight ("How well Kestrel sees here") | coverage, data quality |
| A signal whose test has not run | not yet tested | untested, experimental |
| What the map's land is coloured by | Early warning, Against usual, Standing danger | Levels, Danger |
| A ship report on the map | ship attack (in the key), Ships attacked (the layer) | incident, sea incident |
| A site whose newest pictures differ | site that looks different, site change (in the key) | changed base, alert |
| The buttons on World's panels | Hide the list, Show the list, Hide details, Show details, Only the map | Collapse, expand, full screen |
| A place's page over the whole window | full briefing (Open the full briefing, Close the full briefing) | full screen, expanded view |
| What lies over the globe on a phone | the sheet | drawer, panel, card |

The place rows above came with the country dossier (K6, `docs/KESTREL_SPEC.md` section 3). Code may keep `base`, `tell`,
`spillover` and `score`; the rule is about what a reader sees.

"Public signals" is every series on the Signals page. "Scored" is those with a reading this run. A
count comes from `share.signals_phrase` and its app twin `signalsPhrase`. Never write one by hand:
`hardcoded-counts` in `tools/check-agent-text.py` fails on a literal.

Version 2 (21 December 2026, K10) renamed the app Kestrel. The old name is said once, in the Guide ("Kestrel was called
WarWatch until December 2026"), and nowhere else a reader sees: `brand-literal` in `tools/check-agent-text.py` fails on it in
the app and the engine. The repos, the Python package, the schema id `kestrel/v1`, the `warwatch-bot` account, workflow names,
the lake's names and the `ww-` localStorage keys keep the old name (KESTREL_SPEC.md 11.6).

Browser notifications (the follow switch in settings) are the browser's own feature and keep that
name.
