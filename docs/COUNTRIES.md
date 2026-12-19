# The country table

WarWatch covers 17 theatres today, and each one's lookups are typed by hand in `config.py`: the UK
travel-advice slugs, the US advisory codes, the GDELT codes, the boxes. That cannot reach 200
countries. The global monitoring plan replaces the typing with one table, one row per country, that
every theatre's lookups are generated from. This is the table.

`config.py` now lists each theatre's countries once, in ISO codes: `ADVISE` for the countries whose
travel advice counts (US, UK and Canada) and `EVENTS_IN` for the countries whose GDELT events count.
`FCDO`, `STATE_ISO`, `STATE_NAME` and `GDELT_CC` are generated from those lists and this table, so a
new theatre needs only its two lists. The boxes, flight regions, hubs and cities are still set by hand
per theatre, because each was tuned to a data source. The country pages, described below, are the
table's second reader.

## What a row holds

`warwatch/data/countries.csv` has 250 rows: every ISO 3166-1 country and territory, plus Kosovo.

| Column | What it is | From |
|---|---|---|
| `iso2`, `iso3`, `isonum` | ISO 3166-1 codes (Kosovo uses the user-assigned XK) | GeoNames |
| `fips` | FIPS 10-4 code, which GDELT files events under | GeoNames |
| `name` | Common name in English (GeoNames' "Palestinian Territory" reads Palestine, as the map and the app say) | GeoNames |
| `map_name` | The name the Natural Earth map draws, and the name `THEATRES` lists | `assets/countries-50m.json` |
| `continent`, `capital`, `population`, `neighbours` | As GeoNames gives them; neighbours are ISO codes | GeoNames |
| `cap_lat`, `cap_lon` | The capital's position: the most populous city of that name in that country | GeoNames cities15000 |
| `lat_min` .. `lon_max` | The main box, in the order `BOXES` uses (see below) | the map |
| `us_state` | The code the US State Department's advisory feed files the country under | lake `travel_us` |
| `uk_fcdo` | The UK's travel-advice slug | lake `travel_uk` |
| `ca_slug` | Canada's travel-advice slug | lake `travel_ca` |
| `de_id` | Germany's Federal Foreign Office content ID | lake `travel_de` |
| `aliases` | Other names a feed writes ("Congo, The Democratic Republic of the", "Republic of Côte d'Ivoire"), joined by `; ` | Debian iso-codes |

**The box** is the country's main extent on the map, not every island. It starts from the country's
largest shape and adds every shape within 8 degrees of a shape already kept, until nothing more joins.
Overseas parts far away, such as French Guiana and Hawaii, stay out. Longitudes stay inside
-180..180, so Russia's and Fiji's boxes stop at the antimeridian, and Kiribati's covers only the Line
Islands, its largest part, which leaves Tarawa outside. Fourteen small territories have no shape on
the 50m map and no box.

**The US code** is mostly the FIPS code, but not always. The feed files Switzerland under SR, Guinea-
Bissau under its ISO code GW, and Gaza and the West Bank under Israel's IS. When one code names more
than one row, `state_rows` returns the row whose FIPS code it is first. When the feed files one country
under two codes (Tonga, and the French West Indies advisory), the FIPS code comes first.

Gaps that are correct: no government advises on its own country, Puerto Rico is covered on the USA's
pages, and Canada covers Palestine on its Israel page.

## How it is built

```
python3 warwatch/countries.py build --geonames countryInfo.txt --cities cities15000.txt \
    --us travel_us.json.gz --uk travel_uk.json.gz --ca travel_ca.json.gz --de travel_de.json.gz
```

GeoNames' `countryInfo.txt` and `cities15000.txt` come from download.geonames.org (a JSON copy with
GeoNames' field names also works). The four travel files are the lake's own snapshots, downloaded from
the `lake-travel_*` releases. The build prints any feed entry it could not match to exactly one
country. Three short lists in `countries.py` are typed by hand, and each line says why: UK slugs no
other name spells, two US page codes for places that have no ISO code of their own, and the islands
the French West Indies advisory lists.

The first table was built on 12 December 2026 from the lake's first travel snapshots (stored at 04:25
UTC) and GeoNames' country and city files as the geonamescache 3.0.2 package carries them. Every
advisory entry matched one country.

`python3 warwatch/countries.py show IR` prints one row.

The aliases come from Debian's `iso-codes` package (`--iso /usr/share/iso-codes/json/iso_3166-1.json`):
each country's name, official name and common name, and "X, Y of" turned round to "Y of X". Names that
call Taiwan a province are left out. `names_index` looks names up after `norm`, which drops accents,
apostrophes, brackets and a leading "the", and reads "&" as "and"; a name two rows share finds neither.

## The country pages

`warwatch/countrydata.py` writes `data/v1/countries.json` (the list) and `data/v1/country/<iso3>.json`
(one page each) on every run, after the theatre files and inside a try, so it cannot stop the build.
The app shows them at `/country/` and `/country/<iso3 in lower case>/`, and the search finds them by
name.

For each of nine lake sources it takes the newest row of `lake/manifest-<year>.csv`, downloads that
file from its release and checks its SHA-256 against the manifest. A source that fails is named on
every page ("not read this run") and its part never reads as an all clear.

**Travel advice** is each government's own words, date and link. The one number WarWatch adds is a
level on the US scale of 1 to 4, used to sort the list and draw the squares:

| Government | Level 4 | Level 3 | Level 2 | Level 1 |
|---|---|---|---|---|
| US State Department | Level 4 | Level 3 | Level 2 | Level 1 |
| UK FCDO | against all travel | against all but essential travel; against all travel to parts | against all but essential travel to parts | none |
| Global Affairs Canada | advisory state 3 | 2 | 1 | 0 |
| Germany's Federal Foreign Office | Reisewarnung | Teilreisewarnung; von Reisen wird abgeraten | teilweise abgeraten | none |

**Official alerts** are GDACS Orange and Red events that are current or ended in the last 7 days, WHO
outbreak notices of the last 90 days, IODA outages that started in the last 7 days (one line per
country and method; see below), and USGS quakes of magnitude 4.5 and up in a day or significant in the week,
placed on the country whose shape holds the epicentre. A quake at sea is on no page. A GDACS event on
more than three countries is titled by how many it covers.

**IODA outages** count only when routing (BGP) or active probing saw them, for an hour or more. The
network telescope alone is too noisy. When one feed drops in eight or more countries within half an
hour, that is the feed, not the countries: IODA's routing feed did so in 59 countries at once on 10
December 2026. Such a drop is left out unless the other feed saw the same country drop at the same time.

**On the World map** the same alerts are one layer, "Official alerts", from `data/v1/alerts.json`:
each alert once, drawn as its hazard's glyph in neutral ink, never a level colour. GDACS and USGS
alerts sit at the event's own point; a WHO notice or an IODA outage names a country, not a place, so
it sits on that country's capital, one mark per country. A mark's card gives the agency's words, level
and dates, a link to its report and a door to each country's page. Each theatre page lists its
countries the same way.

**In What changed and the bell** each open alert is one row on the day it was issued: GDACS's first
day, the quake's time, WHO's publication, or the latest outage IODA saw. The row names the place (one
country, up to three, or "16 countries"), draws the hazard's glyph with its word, credits the
authority, and opens the country's page. A WHO notice on several countries is one row naming them all.
When one of its countries is in a theatre, the row is in that theatre's feed too. Only an authority's
own top level is a key change that rings the bell and posts to the Telegram channel: a GDACS Red
alert, or a USGS PAGER red or orange estimate. Those come a few times a year. Orange GDACS events,
smaller quakes, WHO notices and outages are routine rows under All. An alert that has closed drops out
of the lake's newest files, so it drops out of the feed too: an outage after 7 days, a WHO notice after
90, a GDACS event 7 days after its last day.

**Outside forecast** is seven other institutions' figures, side by side and credited. VIEWS (Uppsala
University and PRIO) gives the expected deaths in state-based armed conflict this month and over the next
twelve, its own `main_mean`, from the newest run the lake holds. conflictforecast.org (Mueller and Rauh,
CC BY 4.0) gives the chance, from its BEST model (news text and conflict history, the `_all` column), of
an outbreak of armed conflict (from no deaths to more than 0.5 per million people) and of any deadly
violence within 3 and within 12 months after the month its data runs to. It is built for outbreaks in
countries at peace, so where fighting goes on both read near certain. UCDP's monthly candidate release
gives the deaths it recorded in state-based conflict (type 1, its "best" estimate) in that release's
month, in UCDP's own country, or the map's where UCDP did not list that country on the day (Gaza, which
UCDP codes as Israel; South Sudan before July 2011). Candidate data is revised in UCDP's yearly release.
ACLED, through HDX HAPI (the lake's `acled` file, sums by country and month only), gives the political violence
events it recorded in the newest complete month with their reported deaths, the events targeting civilians and the
demonstrations, each beside its median over the twelve months before. ACLED's kinds can overlap, so they are never added
together, and its newest months are revised as reports come in. A country HAPI does not carry has no ACLED line.
The Joint War Committee's listing (`data/jwc_listed.csv`, from its circular, LAKE.md) says whether marine
insurers must be told of a voyage to the country, or to listed waters off or in it, and may charge for war
risk. Crisis Group's monthly CrisisWatch says whether the country is on its lists of conflict risk alerts,
deteriorated and improved situations or resolution opportunities, in the newest issue and the one before.
An issue is filed under the month its alerts look ahead to, so its deteriorated and improved situations
are the month before. The lists come from Crisis Group's RSS feed, which the build already reads
(`history/cache/crisiswatch.csv`), matched to countries by name, with the entries that name a region or a
pair placed on each country they cover (`countrydata.CW_PLACES`: the Korean Peninsula on both Koreas, the
South China Sea on each claimant). The feed keeps its last ten posts only, so the kept lists have gaps,
and only those two issues are shown. IOM's Displacement Tracking Matrix gives the internally displaced
people its newest survey round counted, against the round before, for each DTM operation in the country
(the lake's `dtm` file). Each operation surveys its own areas, so up to three are shown one under another
and never added together. None of it is WarWatch's judgement, so all of it is drawn in neutral
ink, and the country list's overview names the twelve countries where VIEWS expects the most.

**Daily signals** (`warwatch/countrysignals.py`, December 2026; PER_COUNTRY.md) are the same counts for
every country, from the lake's whole-world files: GDELT's news events, material conflict, and threats and
shows of force; the same from GDELT's feed translated from 65 other languages (news events and material
conflict are shown); UCDP's deaths in organised violence, all three kinds, on the day each event began
(published a month at a time, one to two months behind, so its newest day is older than the rest); NASA
FIRMS fire detections (the mean of the two satellites); IMF PortWatch's port calls, the merchant ships that
called at the country's ports, posted a week at a time about a week behind (shown only for a country with
port rows, so a country without a coast has no line of zeros); the mean electricity load the country's
grid operator reported to ENTSO-E, for the 40 European countries that report it (a day is kept only with 20
or more hours reported, and a country outside ENTSO-E has no line); the aircraft GPSJam heard and the share with
bad GPS; the different military aircraft that public ADS-B receivers heard over the country, from adsb.lol's
daily archive a day behind (each aircraft once a day, in every country it crossed; only aircraft with their
transponders on and only where a receiver hears them, so none heard is not none there); OONI's internet tests
and the share of web tests interfered with. Before the lake began they come
from each source's own archive (`warwatch/countrybackfill.py`): UCDP from 1989, GDELT from 2013, its
translated feed from 2015, OONI from 2012, GPSJam from 2022, FIRMS from 2018, PortWatch from 2019. The
military aircraft are read from adsb.lol's archive by the `adsb-daily` job alone, from 20 March 2024. Each
shows its newest day and one line, switched for the whole part: the last 30 days, the last year a week at a
time, or the whole record a month at a time (a week or a month as its mean per day). From 14 days kept it
gives its usual, the median of the 90 days before the latest. They are counts and readings of what the
feeds hold, not a level, so they are drawn in neutral ink.

**Airspace warnings** are the FAA's international NOTAMs for the country's airports and flight regions that close or
restrict airspace or warn of firing, missiles, drones or GPS jamming, issued in the last 30 days and still in force:
the same count as each theatre's NOTAM series, from the same daily pull. A NOTAM belongs to the country of its ICAO
location code, or of its flight region (`warwatch/icao.py`). A flight region can reach past the border or over the
sea (New York Oceanic is the United States'), and exercises count as
much as real closures. A country with no NOTAM in the FAA's feed has no line. The record starts in December 2026.

**Networks reachable by routing** and **Networks answering probes** are IODA's daily means for the country: the IPv4 /24
address blocks global routing (BGP) could reach, and the ones that answered IODA's active probing. A national blackout
or a cable cut shows in routing within minutes; probing also sees power cuts and access networks failing. They are
readings, not counts, so a day with no reading has no value. The `country-rotate` job reads every country twice a day
(`warwatch/countryrotate.py`), one call per country for up to 60 days, from 1 January 2024. A country IODA does not
cover has no line.

**Web traffic** and **Network traffic** come from Cloudflare Radar: the web requests, and all traffic, from the country
that reached Cloudflare. Radar scales each answer to its own largest day, so each day is shown as its ratio to the median
day of the 28 days to the latest: 1 is usual, half or less an outage, a shutdown or people leaving. **Web attacks** are the
web requests Cloudflare blocked as attacks (layer 7), for the country as Radar files them by location, as the same ratio;
a surge can come with cyber operations. **Headlines with words
of force** counts Google News headlines that day naming the country with words such as attack, airstrike, clashes,
troops, mobilization, coup or state of emergency, in its English edition; a search returns at most 100, so the largest
countries often sit at the cap, and a country's name can catch other news (Georgia, Jordan, Chad). The same job reads both
on a rotation: Radar for the 15 countries the build's network series read and then the countries read longest ago (about
300 calls a run for traffic and 150 for attacks bring every country up to yesterday about once a day), then back to
1 January 2024 with what is left of 600 and 300 calls; and Google News one search per country and day, yesterday first, then
the days of the past week not yet read. A day not read has no value, not a zero.

**Wikipedia views in English** and **in its own languages** count views by people, not bots, of the country's own article
(for Ukraine, the article "Ukraine"): on English Wikipedia, and on the Wikipedias of its main languages other than English
(`countryrotate.WIKI_LANGS`, at most two; for Ukraine, Ukrainian and Russian), added up. A country whose main language is
English has only the first line. The articles are found through Wikidata's links between languages, starting from the
English title (`countryrotate.WIKI_TITLES` where the country table's name is not that title), and looked up again each
week, so a moved article is followed. The same job reads them: each country from the day after its last row, back to
1 July 2015 on its first read, about 450 calls a run. A country is written only when all its articles answered, since a sum
with one missing would read as a fall. Views follow the title, so the views an article had under an older title before it
was moved are not counted.

**Incidents at sea off the coast** counts the incidents UKMTO, the Royal Navy's maritime trade office, reported within 200
nautical miles (370 km) of the country's coast as the map draws it, each on the day it happened and on the nearest country
(`countrydata.nearest_shore`). A position the map puts deeper than 75 km inland is a mistyped one and counts nowhere; an
incident listed twice under two numbers, same day and place, counts once. Each build rewrites the record from the list it
keeps (`history/cache/ukmto_inc.csv`), every day from the first incident marked read, so a day the feed was down is
filled when it answers again. UKMTO covers the Red Sea, the Gulf, the Arabian Sea and the western Indian Ocean, and its
list starts on 3 February 2026; a country never off one of its incidents has no line.

**Night lights in the capital** is the mean light at night in a 0.1-degree box (about 11 km) around the capital, from
NASA's Black Marble (VJ146A2 from NOAA-20: the VIIRS day/night band, corrected for moonlight and viewing angle), in
nW/cm²/sr. The `nightlights-daily` job reads it for the map's reference places and, from 18 December 2026, every capital
in the country table (about 125 tiles a day in all), then rewrites the country record from the capitals' rows
(`countrysignals.lights_record`). A night's light is given when at least a quarter of the box was clear; cloud, snow
and the bright summer nights of the far north leave gaps. Black Marble posts a night a few days late, and each file is
a 10-degree tile of several megabytes, so the record starts with the job's two-week look back, not years.

**Nitrogen dioxide in the air** is the mean tropospheric NO2 column over the country, in µmol/m², from Sentinel-5P
(TROPOMI) through the Copernicus Data Space Ecosystem's Sentinel Hub, with the client the imagery job already uses. One
request a day returns the world from 60 S to 75 N on a 0.25-degree grid, each cell the day's most recent pixel of good
quality (75 or more), about 2 of the free tier's 10,000 processing units a month. Each cell goes to the country its centre
lies in, by the same rule as every other signal (`countryno2.cells`), and a country's day is given when a fifth of its
cells could be seen. Countries too small to hold a cell centre (Bahrain and most small island states; 196 countries have one) have no line. The
`country-rotate` job reads yesterday first, then goes back to 1 January 2024, 12 requests a run.

**How well WarWatch sees here** grades each family from counts, not judgement: travel advice (all
four governments good, two or three fair, fewer poor), GDELT news events on the latest day (500 or more
good, 50 or more fair), aircraft GPSJam heard over the country (1,000 or more good, 100 or more fair),
internet tests OONI ran there (1,000 or more good, 100 or more fair), satellite heat (good whenever FIRMS
was read: the satellites pass over every country each day, though cloud can hide a fire) and whether a
theatre covers the country. A family whose file was not read is unknown.

**One word for it** (`countrydata.overall`, in `countries.json` as `sees`) looks at the three families
that would carry trouble from one day to the next: the news, the aircraft overhead and the internet
tests. Of those that were read, all poor is poor: the places where only the satellites and the
governments speak. The news not poor and at least two good is good; the rest is fair. A country in a
theatre is good, or fair when all three are poor there. With none of the three read the word is unknown,
never poor. On 13 December 2026 that made 80 countries poor, 82 fair and 88 good, against 118, 75 and
57 when the news alone decided. On the World map the layer "Sees poorly" hatches each poor country in
faint ink, so quiet there does not read as calm, and the country list names the poor countries where a
government still advises reconsidering travel or more. The grade follows one day's counts, so a
country near a line can move between grades from day to day. A click on any country outside the
theatres opens its page.

## What the tests prove

`warwatch/tests/test_countries.py`, run with the rest of the suite:

- ISO codes, FIPS codes and map names are unique.
- Every country `THEATRES` lists is on the map under that name.
- Every ISO code in `ADVISE`, `EVENTS_IN` and `PARTNERS` is a row.
- The generated `FCDO`, `STATE_ISO`, `STATE_NAME` and `GDELT_CC` equal, value for value and in order,
  the lists `config.py` typed by hand until 12 December 2026. A rebuild of the table that changes a
  theatre's codes fails here, so the change has to be made on purpose.
- Every country of a million people or more has every column filled, apart from the gaps above.
- Each such country's capital lies inside its box.
- The build reads GeoNames' text and JSON formats alike, matches every feed the way described here,
  and reports what it cannot match.
- Each lake file becomes one value per country (GDELT by FIPS code, fires and aircraft by the country
  under each cell), the later of two files for a day wins, a read day without a row is 0, a share needs
  its floor, and a file is read once unless it failed. The coverage word follows the rule above.

## Credits

Codes, names, capitals, population and neighbours: [GeoNames](https://www.geonames.org), CC BY 4.0.
Boxes and map names: [Natural Earth](https://www.naturalearthdata.com), public domain. Advisory codes:
the US State Department (US government work), the UK FCDO (Open Government Licence), Global Affairs
Canada (Open Government Licence - Canada) and Germany's Federal Foreign Office open-data service.
