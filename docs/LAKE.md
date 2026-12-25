# The lake: dated snapshots of feeds that keep no history

Some public feeds show only the present. GDACS revises an alert level, USGS updates a PAGER level, a
government rewrites its travel advice, and the earlier version is gone. A study that later asks "what was
known on that day" can only answer it if someone kept a copy on the day. `kestrel/lake.py` keeps that copy.

This is phase 0 of the global monitoring plan: collect first, so the history exists by the time the
detection and triage are built. Nothing on the page reads the lake yet.

## What is collected

| Source | What is kept | How often |
|---|---|---|
| `gdacs` | GDACS alerts for every hazard type: all levels for 7 days, Orange and Red for 90 days | every 3 hours |
| `usgs` | USGS quakes of magnitude 4.5 and up in the last day, and the week's significant ones, with PAGER level | every 3 hours |
| `ioda` | IODA internet outage events for countries, regions and networks, last 48 hours | every 3 hours |
| `radar` | Cloudflare Radar outage annotations and traffic anomalies, last 7 days | every 3 hours |
| `who_don` | WHO Disease Outbreak News, the newest 50 notices with their last edit | daily |
| `travel_us` | US State Department travel advisories, every country | daily |
| `travel_uk` | UK FCDO travel advice, every country: alert status, latest change note, and the time of every change (from 19 December 2026; the build's `fcdo_*` series count them by day) | daily |
| `travel_ca` | Canada's travel advice, every country | daily |
| `travel_de` | Germany's Federal Foreign Office travel warnings, every country | daily |
| `hdx_signals` | OCHA's HDX Signals: alerts when food, conflict, displacement or price data turn sharply worse (the signals file; until 18 Dec 2026 the lake stored the package's location list by mistake) | daily |
| `views` | VIEWS conflict fatality forecasts by country and month, the current run | daily, stored when it changes |
| `ucdp_candidate` | The newest monthly UCDP candidate release, as first published | daily, stored when it changes |
| `reliefweb` | ReliefWeb's newest disasters and reports (waits for an approved app name) | daily |
| `firms_n20`, `firms_n21` | Yesterday's VIIRS fire detections on NOAA-20 and NOAA-21, counted on a 0.25° world grid, and each detection that is not low confidence (position to 4 decimals, pass time, FRP, day or night, brightness), which the map's fire layer reads for every day before yesterday (from 22 December 2026) | daily |
| `gdelt` | Yesterday's GDELT events by country, first-level region, CAMEO root code and quad class | daily |
| `gdelt_tr` | Yesterday's GDELT 2.0 translated events (news in 65 languages other than English), counted the same way from the day's 96 files | daily |
| `conflictforecast` | conflictforecast.org's newest month for every country: chances of armed conflict and of any violence starting, and expected deaths, 3 and 12 months ahead | daily, stored when it changes |
| `jwc` | The Joint War Committee's current listed areas: the circular's reference, link, size and hash | daily, stored when it changes |
| `portwatch` | IMF PortWatch's daily port calls by country (its country-by-day layer, a week of every country at a time), the last five weeks | daily, stored when it changes |
| `dtm` | IOM's Displacement Tracking Matrix: internally displaced people in every country it lists, each survey round of the last three years (needs `DTM_API_KEY`) | daily, stored when it changes |
| `gpsjam` | The whole-world GPSJam file: aircraft with good and bad navigation per H3 cell | daily |
| `ooni` | Yesterday's OONI measurements by country and test | daily |
| `acled` | ACLED's conflict events through HDX HAPI, summed by country, month and kind (political violence, events targeting civilians, demonstrations) with their reported deaths, the last 14 months. Sums only: ACLED's rows are never copied | daily, stored when it changes |
| `entsoe` | Yesterday's electricity load in the 40 European countries that report it to ENTSO-E: the day's mean and lowest MW, and the hours reported (needs `ENTSOE_TOKEN`) | daily |

Feeds whose past can be fetched later in full (FIRMS, GDELT, GPSJam, OONI) are kept only as whole-world
aggregates, so the global screen has the same history everywhere. Their raw rows stay with the source.
ACLED rows are never copied: its licence forbids republishing them, and this lake is public. The `acled` file
holds only sums by country, month and kind, the same kind of figure the theatre series have shown from HDX HAPI
since they began.
The country record keeps the same sums in the repository (`kestrel/history/country/acled/`, from 19 December
2026): the `country-rotate` job copies the months of the newest `acled` file that changed, and reads the months
before them from HAPI the same way, a month of every country at a time, back to January 1997 (`countryacled.py`).

Added on 14 December 2026, for the move to countries (PER_COUNTRY.md, phase 3):

- `gdelt_tr` fills the countries that GDELT 1.0 reads thinly because their news is mostly not in English. On
  13 December it held about 46,600 events. Mali had 37 of them; GDELT 1.0 had 2 for Mali on 11 December. It
  adds little for Myanmar (7 events). It has history from February 2015, which `countrybackfill.py` can read
  later.
- `conflictforecast` is Mueller and Rauh's forecast from news text and conflict history (CC BY 4.0, credit
  conflictforecast.org). Each file holds every month back to 2010, so only the newest month is kept, as first
  published. It sits beside VIEWS as a second outside forecast.
- `jwc` keeps no copy of the circular, only its reference and hash, so a new list shows up as a new snapshot.
  `kestrel/data/jwc_listed.csv` holds what the circular lists: 23 countries and 4 stretches of water, each
  with its shores, from JWLA-035 of 16 September 2026. When the snapshot's reference changes, type the new
  list into that file.

Added on 15 December 2026: `portwatch`, the country-by-day layer the theatre series already read (the
per-port layer has asked for a token since late October 2026). It is asked a week of every country at a
time, six queries for five weeks. ArcGIS answers 429 ("API calls quota exceeded") when IMF's whole ArcGIS
organisation, every user of every PortWatch layer, is over its 6,000 request units a minute, and a query
costs only 0 to 3 of them, so fewer queries are better than smaller ones. Asked one country at a time on
15 December, it met that limit so often that fewer than 50 countries were read in 15 minutes. Each query
now waits out the quota, a minute at a time, up to five times, and the source has 900 seconds. The newest
week is asked first, and after 540 seconds the weeks left are not asked (a dry-run that afternoon met the
quota so often that it ran out of time with nothing). A week that fails or is not asked is left out of the
file and read from the next one. PortWatch posts a week at a time, about a
week behind, so a file holds five weeks and most days repeat from file to file; `countrysignals.py` writes
each day once. Its history from 2019 can be read again, so `countrybackfill.py` reads it there, a week at a
time.

Added later on 15 December 2026, with the two keys set that day; neither was read live before its first
dry-run:

- `entsoe` asks ENTSO-E's Transparency Platform for each country's actual total load (document A65, process
  A16) for yesterday in UTC, one country at a time, by the country's own area code as the entsoe-py library
  lists it. The file keeps the day's mean load weighed by each slot's length, the lowest load and the hours
  reported. ENTSO-E answers a country that reported nothing with HTTP 400 and an acknowledgement, so a 400
  is listed under `missing`, not counted as a fault. The API takes about 20 seconds an answer: asked one
  after another, the 40 countries took 787 seconds on 15 December (35 with load). So four are asked at a
  time, well inside its 400 requests a minute. It has 900 seconds, stops asking after 780 and lists the
  countries left as not asked (a file is one day, so the countries it has are kept), and logs its slowest
  answers and the countries without load. The page's daily signal takes a country's day only when 20 or more hours were
  reported. Its past can be asked again, but `countrybackfill.py` does not read it yet.
- `dtm` reads IOM's DTM API (version 3): the list of countries it covers, then each country's national
  rounds since three years back, with the key in the `Ocp-Apim-Subscription-Key` header. A country can have
  more than one operation, each surveying its own areas, so the country page shows each operation's newest
  round on its own and never adds them together. The field names are those of IOM's `dtmapi` package; if
  the rows lack `numPresentIdpInd`, the collector prints the fields it got. The first dry-run read 54
  listed countries, 34 with rounds (5,101 rows), in 93 seconds, with the fields as expected. From
  21 December 2026 version 3's national table came back empty for every country, also in IOM's own client. So a
  country without rows there is asked for in version 2, which has one row for each round. On 25 December
  its totals equalled the last good copy's for every round that copy had, in all 34 countries.

Checked and left out on 18 December 2026: the US Maritime Administration's MSCI advisories. Its page
(maritime.dot.gov/msci-advisories) answers GitHub's runners with "Access Denied" from its content network, a block on
data-centre addresses, so a collector could only read it by getting around that. UKMTO's incident list (which the build
keeps, and which country pages now count by coast) and the Joint War Committee's listing cover much of the same waters.

Checked and left out on 14 December 2026: POLECAT's weekly release on Harvard Dataverse stopped in August
2024, so it is history only. EASA's conflict-zone bulletins sit behind a bot check on easa.europa.eu, and
its publications tool redirects there, so a collector cannot read them without getting around the check.

Not collected yet, and why:

- Australia's Smartraveller levels: its export timed out at 180 seconds from GitHub's runners on 11 December.
  It may need the home runner in `kestrel-collect`.
- IPC food-security phases: the API needs a key. GloFAS flood forecasts: they need a Copernicus account.
  IDMC displacement: the API needs a client id.
- FAA NOTAMs worldwide: the build already makes the one bulk call a day the FAA allows; the snapshot will
  come from that call, not a second one.
- adsb.lol, OpenSky, Global Fishing Watch, Black Marble and AIS at world scale: each is gigabytes a day to
  process. They are kept for the build phase, when the world grid exists.
- WFP food prices, CrisisWatch, ECDC's weekly report and INFORM keep their history online, and
  election calendars look forward, so these are read when the screen needs them.

## When it runs

GitHub fires this repo's crons hours late or not at all: the daily jobs ran 13 to 17 hours late on 11 December,
and no lake cron fired in its first five slots. So the lake does not depend on them. The `kestrel.yml` chain,
which runs every 30 minutes, starts `lake.yml` at most every 25 minutes, and `lake.py collect due` fetches only
the groups whose slot has passed with no try since: fast every 3 hours from 00:37 UTC, slow daily from 06:07,
daily from 12:17. The crons stay as a fallback if the chain stops, and they collect only what is due too.
A source in the slow or daily group whose try failed or came back short is tried again an hour later, up to three
tries in its slot, all on the same UTC day so that a source reading "yesterday" asks for the same day
(`lake.py retry_due`). On 21 December FIRMS answered NOAA-20's world query for the 20th with no rows, and with one try a
slot that day was lost to the country record and to the build's theatre fire series, which read the same file.

## Where it is stored

- Each snapshot is gzipped JSON, named `<source>-<UTC stamp>.json.gz`, and stored as an asset of the
  GitHub release `lake-<source>-<YYYY-MM>`. These releases are prereleases and never marked latest.
- A stored file is never replaced. A snapshot that matches the last stored one is not stored again.
- `lake/manifest-<YYYY>.csv` lists every stored file with its release, rows, sizes and sha256.
- `lake/health.json` holds each source's last try, last success, last stored file and state:
  `ok`, `empty`, `down` or `nokey`. A failed or empty answer is never stored, so a dead feed is
  never read as a quiet world. The `lake` job in `freshness.yml` fails when a source has failed
  three tries in a row or has had no success for several missed runs.

## Reading it

    gh release list --repo khourix/kestrel | grep lake-
    gh release download lake-usgs-2026-12 --repo khourix/kestrel --pattern 'usgs-202612*'
    python3 kestrel/lake.py status

Check a file's sha256 against the manifest before a study reads it.
