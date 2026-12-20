#!/usr/bin/env python3
"""Per-country daily signals from the lake's whole-world files (December 2026; docs/PER_COUNTRY.md, phase 1).

Each day the lake stores yesterday's whole-world files: GDELT events by country (English, and translated from 65 other
languages), VIIRS fire detections on a 0.25 degree grid from two satellites, GPSJam aircraft per H3 cell, and OONI measurements
by country and test. Once a month it stores UCDP's candidate release of conflict events with deaths, a month of days in one
file. This module turns each file into one value per country and day and appends them to history/country/<source>/<year>.csv
(day,iso2,values...,stamp), append-only like the theatre series, so every country builds its own record from the day the
lake began. stamp is when the lake stored the file:
the lake can store a day twice (an early, partial file, then the full one), and the later file's rows replace the earlier
ones for that day. history/country/read.csv lists each lake file read (asset,source,day), so a file is read once, and a day
with no row for a country reads as 0 for a count: the file was read and held nothing there. Country pages read the last
DAYS days.

    python3 warwatch/countrysignals.py update     # read the lake files not read yet (run.py does this on each build)
    python3 warwatch/countrysignals.py lights     # the capitals' night lights into the record (nightlights-daily.yml)
"""
import calendar
import csv
import datetime as dt
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import brand  # noqa: E402
import store  # noqa: E402

DAYS = 90            # kept on a country page
SPARK = 30           # drawn as its line, a day at a time
WEEKS = 53           # drawn as the year's line, a week at a time
USUAL_MIN = 14       # days kept before a usual is given
LOOKBACK = 14        # days of lake files each update looks at for ones not read yet
MIN_AIRCRAFT = 20    # GPSJam's own floor for a share of aircraft with bad GPS
MIN_WEB = 50         # web tests before an interference share is given

# id: (lake sources, label, unit, kind, what it is, credit, link). kind "count" reads a missing row on a read day as 0;
# "share" reads it as no value (too few to give one), and so does "level" (a reading such as a grid's load, not a count).
METRICS = {
    "news_events": (("gdelt",), "News events", "events", "count",
                    f"Events of every kind GDELT coded in the country's news that day: how much news {brand.NAME} can read",
                    "GDELT", "https://www.gdeltproject.org/"),
    "news_conflict": (("gdelt",), "Material conflict in the news", "events", "count",
                      "Events GDELT codes as material conflict (quad class 4): assaults, fighting, mass violence",
                      "GDELT", "https://www.gdeltproject.org/"),
    "news_preforce": (("gdelt",), "Threats and shows of force", "events", "count",
                      "Threats and ultimatums (CAMEO 13) and military posture (CAMEO 15): the pair that comes before force",
                      "GDELT", "https://www.gdeltproject.org/"),
    "tr_events": (("gdelt_tr",), "News events in other languages", "events", "count",
                  "Events GDELT coded that day from the country's news in 65 languages other than English, machine-translated: "
                  "the news the line above misses", "GDELT (translated)", "https://www.gdeltproject.org/"),
    "tr_conflict": (("gdelt_tr",), "Material conflict in other-language news", "events", "count",
                    "Material conflict (quad class 4) in that translated news: assaults, fighting, mass violence",
                    "GDELT (translated)", "https://www.gdeltproject.org/"),
    "deaths": (("ucdp",), "Deaths in organised violence", "deaths", "count",
               "Deaths UCDP counted in fighting between states and armed groups, between armed groups, and in attacks on "
               "civilians (its best estimate), on the day each event began. Published a month at a time, one to two months "
               "behind", "UCDP", "https://ucdp.uu.se/"),
    "fires": (("firms_n20", "firms_n21"), "Fire detections", "detections", "count",
              "VIIRS hot spots on land, the mean of the NOAA-20 and NOAA-21 passes; cloud can hide a fire",
              "NASA FIRMS", "https://firms.modaps.eosdis.nasa.gov/map/"),
    "port_calls": (("portwatch",), "Port calls", "calls", "count",
                   "Merchant ships that called at the country's ports that day, counted by IMF PortWatch from satellite AIS. "
                   "Posted a week at a time, about a week behind", "IMF PortWatch", "https://portwatch.imf.org/"),
    "power_mean": (("entsoe",), "Electricity demand", "MW", "level",
                   "The country's mean electricity load that day, as its grid operator reported it to ENTSO-E. A sudden fall "
                   "can be a blackout or damage to the grid; holidays and warm days lower it too", "ENTSO-E",
                   "https://transparency.entsoe.eu/"),
    "air_aircraft": (("gpsjam",), "Aircraft heard", "aircraft reports", "count",
                     "Aircraft that ADS-B receivers heard over the country, counted once per map cell they crossed",
                     "GPSJam", "https://gpsjam.org/"),
    "air_mil": (("adsb",), "Military aircraft", "aircraft", "count",
                "Different military aircraft that public ADS-B receivers heard over the country that day, each counted once, "
                "from adsb.lol's daily archive, a day behind. Only aircraft with their transponders on, and only where a "
                "receiver hears them", "adsb.lol", "https://adsb.lol/"),
    "air_badgps": (("gpsjam",), "Aircraft with bad GPS", "percent", "share",
                   f"Share of those aircraft reporting degraded navigation, a sign of jamming; given from {MIN_AIRCRAFT} aircraft",
                   "GPSJam", "https://gpsjam.org/"),
    "net_tests": (("ooni",), "Internet tests", "tests", "count",
                  "Network measurements OONI's volunteers ran in the country that day: how well its internet is watched",
                  "OONI", "https://explorer.ooni.org/"),
    "net_blocked": (("ooni",), "Web tests interfered with", "percent", "share",
                    f"Share of OONI's web tests that met interference, a sign of blocking; given from {MIN_WEB} tests",
                    "OONI", "https://explorer.ooni.org/"),
    "net_bgp": (("ioda",), "Networks reachable by routing", "/24 blocks", "level",
                "IPv4 address blocks (/24) that global routing (BGP) could reach, IODA's daily mean. A national blackout or a "
                "cable cut shows as a sharp fall within minutes", "IODA", "https://ioda.inetintel.cc.gatech.edu/"),
    "net_ping": (("ioda",), "Networks answering probes", "/24 blocks", "level",
                 "Address blocks (/24) that answered IODA's active probing, its daily mean: it also sees power cuts and access "
                 "networks failing, which routing misses", "IODA", "https://ioda.inetintel.cc.gatech.edu/"),
    "web_traffic": (("radar",), "Web traffic", "times usual", "level",
                    "Web requests from the country that reached Cloudflare, as a ratio to the median day of the 28 days to "
                    "the latest: 1 is usual, a fall to half or less an outage, a shutdown or people leaving. Read on a "
                    "rotation, every country about once a day", "Cloudflare Radar", "https://radar.cloudflare.com/"),
    "net_flows": (("radar",), "Network traffic", "times usual", "level",
                  "All traffic from the country to Cloudflare's network (NetFlows), as the same ratio to its usual: it "
                  "falls with power cuts and cable damage as well as shutdowns", "Cloudflare Radar",
                  "https://radar.cloudflare.com/"),
    "web_attacks": (("radar_attacks",), "Web attacks", "times usual", "level",
                    "Web requests that Cloudflare blocked as attacks (layer 7), for the country as Radar files them by "
                    "location, as the same ratio to its usual: a surge can come with cyber operations before or with the "
                    "use of force", "Cloudflare Radar", "https://radar.cloudflare.com/"),
    "news_headlines": (("gnews",), "Headlines with words of force", "headlines", "level",
                       "Google News headlines that day naming the country with words of force or crisis (attack, airstrike, "
                       "shelling, clashes, troops, missile, drone, mobilization, evacuation, martial law, coup, state of "
                       "emergency), in its English edition. A search returns at most 100, so the largest countries often "
                       "sit at the cap; a day not searched has no value", "Google News", "https://news.google.com/"),
    "wiki_en": (("wiki",), "Wikipedia views in English", "views", "level",
                "Views by people (not bots) of the country's own article on English Wikipedia that day, on every device: how "
                "much the world is reading about it. It jumps with the news, rarely before it. Read on a rotation, "
                "every country about once a day", "Wikimedia", "https://pageviews.wmcloud.org/"),
    "wiki_local": (("wiki",), "Wikipedia views in its own languages", "views", "level",
                   "Views by people of the same article in the country's main languages other than English (for Ukraine, "
                   "Ukrainian and Russian), added up: attention at home and in the region", "Wikimedia",
                   "https://pageviews.wmcloud.org/"),
    "sea_incidents": (("ukmto",), "Incidents at sea off the coast", "incidents", "count",
                      "Incidents reported to UKMTO, the Royal Navy's maritime trade office, within 200 nautical miles of the "
                      "country's coast: attacks, boardings, approaches and suspicious activity, each on the day it happened "
                      "and on the nearest country. UKMTO covers the Indian Ocean, the Red Sea and the Gulf",
                      "UKMTO", "https://www.ukmto.org/recent-incidents"),
    "lights": (("lights",), "Night lights in the capital", "nW/cm²/sr", "level",
               "Mean light at night in an 11 km box around the capital, from NASA's Black Marble (the VIIRS day/night band, "
               "corrected for moonlight and viewing angle), given when at least a quarter of the box was clear that night. A "
               "blackout or a city emptying shows as a fall; cloud, snow and the summer nights of the far north leave gaps. "
               "A few days behind", "NASA Black Marble", "https://blackmarble.gsfc.nasa.gov/"),
    "no2": (("no2",), "Nitrogen dioxide in the air", "µmol/m²", "level",
            "The mean tropospheric NO2 column over the country that day, measured by Sentinel-5P where the sky was clear "
            "enough (given when a fifth of the country could be seen). NO2 comes from burning fuel in power plants, "
            "refineries, factories and traffic, so strikes on them, a city emptying or a blackout show as a fall; weather "
            "and the seasons move it too", "Copernicus Sentinel-5P", "https://dataspace.copernicus.eu/"),
    "airspace_warn": (("notam",), "Airspace warnings", "notices", "count",
                      "Notices to airmen (NOTAMs) for the country's airports and flight regions that close or restrict "
                      "airspace or warn of firing, missiles, drones or GPS jamming, issued in the last 30 days and still in "
                      "force, from the FAA's international NOTAM feed. Exercises count too, and a flight region can reach "
                      "past the border or over the sea", "FAA", "https://notams.aim.faa.gov/"),
}
SOURCES = ("gdelt", "gdelt_tr", "firms_n20", "firms_n21", "gpsjam", "ooni", "ucdp_candidate", "portwatch", "entsoe")   # the lake's names
STORE = {"ucdp_candidate": "ucdp"}   # stored under another name: the backfill reads UCDP's yearly release into the same record
TRANSLATED = {"news_events": "tr_events", "news_conflict": "tr_conflict", "news_preforce": "tr_preforce"}   # gdelt_tr's own names
FIRES = {"firms_n20": "fires_n20", "firms_n21": "fires_n21"}   # stored per satellite; the page shows their mean
SEEN_ONLY = {"port_calls", "power_mean", "airspace_warn", "net_bgp", "net_ping", "web_traffic", "net_flows", "web_attacks",
             "news_headlines", "wiki_en", "wiki_local", "sea_incidents", "lights", "no2"}   # shown only for a country with a row in the record: no port, no ENTSO-E report, no NOTAM in the
#                                  FAA's feed, no reading from a rotation, or no UKMTO incident off the coast means no line,
#                                  not zeros or an empty one


def root():
    return os.path.join(store.ROOT, "country")


# ---- one lake file -> one value per country ---------------------------------------------------------------------

def from_gdelt(payload, fips):
    """GDELT's day of events by country, region and CAMEO root -> {metric: {iso2: events}}. fips: GDELT's code -> iso2."""
    f = payload.get("fields") or []
    ix = {k: f.index(k) for k in ("country_fips", "root_code", "quad_class", "events") if k in f}
    out = {"news_events": {}, "news_conflict": {}, "news_preforce": {}}
    for r in payload.get("rows") or []:
        iso = fips.get(r[ix["country_fips"]])
        if not iso:
            continue
        n = float(r[ix["events"]] or 0)
        out["news_events"][iso] = out["news_events"].get(iso, 0) + n
        if str(r[ix["quad_class"]]) == "4":
            out["news_conflict"][iso] = out["news_conflict"].get(iso, 0) + n
        if str(r[ix["root_code"]]) in ("13", "15"):
            out["news_preforce"][iso] = out["news_preforce"].get(iso, 0) + n
    return out


def from_firms(payload, locate, metric):
    """One satellite's day of 0.25 degree cells -> {metric: {iso2: detections}}, each cell on the country under its centre."""
    f = payload.get("fields") or []
    la, lo, pts = f.index("lat"), f.index("lon"), f.index("points")
    out = {}
    for c in payload.get("cells") or []:
        iso = locate(c[lo], c[la])
        if iso:
            out[iso] = out.get(iso, 0) + float(c[pts])
    return {metric: out}


def from_gpsjam(payload, locate, centre):
    """GPSJam's day of H3 cells (good, bad aircraft) -> aircraft heard and the share with bad GPS, by the country under each
    cell's centre."""
    good, bad = {}, {}
    for hx, g, b in payload.get("cells") or []:
        la, lo = centre(hx)
        iso = locate(lo, la)
        if iso:
            good[iso] = good.get(iso, 0) + int(g)
            bad[iso] = bad.get(iso, 0) + int(b)
    total = {i: good[i] + bad.get(i, 0) for i in good}
    return {"air_aircraft": {i: float(n) for i, n in total.items()},
            "air_badgps": {i: round(100.0 * bad.get(i, 0) / n, 2) for i, n in total.items() if n >= MIN_AIRCRAFT}}


def from_ooni(payload):
    """OONI's day of measurements by country and test -> tests run, and the share of web tests that met interference."""
    tests, web, hit = {}, {}, {}
    for r in payload.get("rows") or []:
        cc = r.get("probe_cc")
        if not cc or cc == "ZZ":
            continue
        n = int(r.get("measurement_count") or 0)
        tests[cc] = tests.get(cc, 0) + n
        if r.get("test_name") == "web_connectivity":
            web[cc] = web.get(cc, 0) + n
            hit[cc] = hit.get(cc, 0) + int(r.get("anomaly_count") or 0)
    return {"net_tests": {i: float(n) for i, n in tests.items()},
            "net_blocked": {i: round(100.0 * hit.get(i, 0) / n, 2) for i, n in web.items() if n >= MIN_WEB}}


def ucdp_months(version):
    """A candidate release's month: 26.0.10 is October 2026. -> ["2026-10"], or [] for a version that is not a candidate."""
    m = re.fullmatch(r"(\d{2})\.0\.(\d{1,2})", version or "")
    return [f"20{m.group(1)}-{int(m.group(2)):02d}"] if m and 1 <= int(m.group(2)) <= 12 else []


def month_days(month):
    y, m = int(month[:4]), int(month[5:7])
    return [f"{month}-{d:02d}" for d in range(1, calendar.monthrange(y, m)[1] + 1)]


# Countries UCDP did not list as states on a date (Palestine and Western Sahara never), from the day it does: an event there
# is coded under the state that held the ground, so the map's answer is taken for these. Every other disagreement between
# the map and UCDP's country is a border the 1:50m map draws coarsely (Goma falls in Rwanda) or Crimea, which the map puts in
# Russia: there UCDP's country is taken.
_USSR, _BALTIC = "1991-12-21", "1991-09-06"
UCDP_LATER = {"PS": "9999", "EH": "9999", "NA": "1990-03-21", "SI": "1991-06-25", "HR": "1991-06-25", "MK": "1991-09-08",
              "BA": "1992-04-27", "ER": "1993-05-24", "TL": "2002-05-20", "ME": "2006-06-03", "XK": "2008-02-17",
              "SS": "2011-07-09", "EE": _BALTIC, "LV": _BALTIC, "LT": _BALTIC, **{i: _USSR for i in (
                  "AM", "AZ", "BY", "GE", "KZ", "KG", "MD", "TJ", "TM", "UA", "UZ")}}


def ucdp_place(e, locate, named):
    """The country a UCDP event happened in, on today's map: UCDP's own country, unless the map puts the event in a country
    UCDP did not list on that date (UCDP_LATER), or UCDP's name is not one the table knows; the map alone for neither."""
    try:
        at = locate(float(e["longitude"]), float(e["latitude"]))
    except (KeyError, TypeError, ValueError):
        at = None
    said = named(e.get("country") or "")
    if at and at != said and (not said or str(e.get("date_start") or "")[:10] < UCDP_LATER.get(at, "")):
        return at
    return said or at


def ucdp_namer(rows):
    """UCDP's country name -> iso2: "Myanmar (Burma)" reads as Myanmar, and the one name the table's aliases miss is mapped."""
    import countries as K
    import countrydata as D
    idx, memo = K.names_index(rows), {}

    def iso(named):
        if named not in memo:
            memo[named] = idx.get(K.norm(D.UCDP_NAMES.get(named, re.sub(r"\s*\(.*\)", "", named))))
        return memo[named]
    return iso


def from_ucdp(events, months, locate, named):
    """UCDP events -> {day: {metric: {iso2: value}}} for every day of `months`, a day with no event included, so that it is
    marked read: deaths (UCDP's best estimate, all three kinds of organised violence), deaths in state-based conflict (type 1,
    the kind VIEWS forecasts) and events. Each event counts on the day it began, in the country ucdp_place gives. Events
    outside `months` are left out: a candidate release carries a few late ones from earlier months, whose own release has
    been read."""
    keep = set(months)
    out = {d: {m: {} for m in FIELDS["ucdp"]} for mo in sorted(keep) for d in month_days(mo)}
    for e in events:
        v = out.get(str(e.get("date_start") or "")[:10])
        if v is None:
            continue
        iso = ucdp_place(e, locate, named)
        if not iso:
            continue
        n = float(e.get("best") or 0)
        v["deaths"][iso] = v["deaths"].get(iso, 0) + n
        if str(e.get("type_of_violence")) == "1":
            v["deaths_state"][iso] = v["deaths_state"].get(iso, 0) + n
        v["conflict_events"][iso] = v["conflict_events"].get(iso, 0) + 1
    return out


def from_portwatch(payload, iso3, skip=()):
    """A PortWatch file (five weeks of country-by-day rows) -> {day: {"port_calls": {iso2: calls}}} for each day it holds, less
    the days in `skip` (already read: PortWatch posts each week once, so a day is written once, not once a file)."""
    fields = payload.get("fields") or []
    if "portcalls" not in fields:
        raise ValueError("PortWatch file has no portcalls field")
    k = fields.index("portcalls") + 2
    out = {}
    for r in payload.get("rows") or []:
        day, iso = r[0], iso3.get(r[1])
        if day in skip:
            continue
        v = out.setdefault(day, {"port_calls": {}})["port_calls"]
        if iso and r[k] is not None:
            v[iso] = v.get(iso, 0) + float(r[k])
    return out


def from_entsoe(payload):
    """An ENTSO-E file (one day, every reporting country) -> the day's mean and lowest load, MW. A country that reported
    less than 20 of the day's hours is left out: a part day's mean is not the day's."""
    fields = payload.get("fields") or []
    out = {"power_mean": {}, "power_min": {}}
    for iso, v in (payload.get("areas") or {}).items():
        r = dict(zip(fields, v))
        if (r.get("hours") or 0) >= 20:
            out["power_mean"][iso], out["power_min"][iso] = r["mean_mw"], r["min_mw"]
    return out


def derive(source, payload, fips, locate, centre=None):
    """-> (day, {metric: {iso2: value}}) for one lake file."""
    day = payload.get("day")
    if source == "gdelt":
        return day, from_gdelt(payload, fips)
    if source == "gdelt_tr":     # the same rows, from the translated feed; kept apart because its record starts in 2015
        return day, {TRANSLATED[m]: v for m, v in from_gdelt(payload, fips).items()}
    if source in FIRES:
        return day, from_firms(payload, locate, FIRES[source])
    if source == "gpsjam":
        return day, from_gpsjam(payload, locate, centre)
    if source == "ooni":
        return day, from_ooni(payload)
    if source == "entsoe":
        return day, from_entsoe(payload)
    raise ValueError(source)


def locator(rows, rings):
    """(lon, lat) -> iso2 or None, cached on a 0.05 degree grid (a lake file repeats cells from day to day)."""
    import countrydata as D
    memo = {}

    def at(lon, lat):
        k = (round(lon * 20), round(lat * 20))
        if k not in memo:
            memo[k] = D.country_at(lon, lat, rows, rings)
        return memo[k]
    return at


def shore_locator(rows, rings, km=None):
    """(lon, lat) -> the country a point at sea is off (countrydata.nearest_shore), within SHORE_KM."""
    import countrydata as D
    memo = {}

    def at(lon, lat):
        k = (round(lon * 20), round(lat * 20))
        if k not in memo:
            memo[k] = D.nearest_shore(lon, lat, rows, rings, km or SHORE_KM)
        return memo[k]
    return at


# ---- the files -------------------------------------------------------------------------------------------------
# root()/<source>/<year>.csv           the build's rows: day,iso2,<FIELDS[source]...>,stamp (one row per country with a value)
# root()/read.csv                      each lake file the build read: asset,source,day (a line per day for a file of many days)
# root()/backfill/<source>/<year>.csv  countrybackfill.py's rows from each source's own archive: day,iso2,<FIELDS[source]...>;
#                                      a row day,* marks the day read (after its rows), day,- a day the archive does not have
# A day the build read wins over the backfill's. Each backfill file has one writer, so parallel jobs never touch one file.

FIELDS = {"gdelt": ("news_events", "news_conflict", "news_preforce"), "gdelt_tr": ("tr_events", "tr_conflict", "tr_preforce"),
          "firms_n20": ("fires_n20",), "firms_n21": ("fires_n21",),
          "gpsjam": ("air_aircraft", "air_badgps"), "ooni": ("net_tests", "net_blocked"),
          "notam": ("airspace_warn", "notams"),   # written by the news job's daily FAA pull only (sources.nms_country_day)
          "ucdp": ("deaths", "deaths_state", "conflict_events"), "portwatch": ("port_calls",),
          "entsoe": ("power_mean", "power_min"),
          "adsb": ("air_mil", "air_lift", "air_tanker", "air_isr", "air_fighter"),   # written by the adsb-daily job only
          "ioda": ("net_bgp", "net_ping"),   # these three are written by the country-rotate job only (countryrotate.py)
          "radar": ("web_traffic", "net_flows"), "radar_attacks": ("web_attacks",), "gnews": ("news_headlines",),
          "wiki": ("wiki_en", "wiki_local"),
          "ukmto": ("sea_incidents",),   # ukmto is rewritten whole by each build from UKMTO's incident list (ukmto_record)
          "lights": ("lights", "lights_clear"),   # rewritten whole by nightlights-daily.yml from its capitals' rows (lights_record)
          "no2": ("no2", "no2_cover")}   # written by the country-rotate job only (countryno2.py)
STORED = [m for f in FIELDS.values() for m in f]


def _read_rows(base):
    p = os.path.join(base, "read.csv")
    if not os.path.exists(p):
        return []
    with open(p, newline="") as f:
        return [r for r in csv.reader(f) if len(r) == 3]


def _read_log(base):
    return {r[0]: (r[1], r[2]) for r in _read_rows(base)}


def wide(source, values):
    """{metric: {iso2: value}} -> rows [iso2, value or "" per field], for one source's file."""
    fields = FIELDS[source]
    isos = sorted({i for m in fields for i in values.get(m, {})})
    return [[iso] + [f"{values[m][iso]:g}" if iso in values.get(m, {}) else "" for m in fields] for iso in isos]


class MilCountries:
    """One day of military aircraft by the country under them, from adsb.lol's daily archive (backfill/sources_adsb.py):
    each aircraft counted once in every country it was heard over, in "mil" and in each class it belongs to (airlift,
    tanker, isr, fighter). locate: locator()'s (lon, lat) -> iso2. Consecutive points in the same 0.1 degree cell are looked
    up once, so a long trace costs about one lookup per cell it crosses."""

    def __init__(self, locate):
        self.locate, self.seen = locate, {}

    def add(self, hexid, classes, points):
        isos, last = set(), None
        for p in points:
            la, lo = p[1], p[2]
            if la is None or lo is None:
                continue
            cell = (round(lo * 10), round(la * 10))
            if cell == last:
                continue
            last = cell
            iso = self.locate(lo, la)
            if iso:
                isos.add(iso)
        for iso in isos:
            for c in classes:
                self.seen.setdefault(c, {}).setdefault(iso, set()).add(hexid)

    def values(self):
        """-> {metric: {iso2: aircraft}}, the shape append_backfill() takes."""
        return {"air_" + c: {iso: float(len(h)) for iso, h in by.items()} for c, by in self.seen.items()}


def append(base, asset, source, day, values, stamp):
    """Write one lake file's values, stamped with when the lake stored it, then log the file as read. Two builds that race
    write the same rows twice, which load() reads once."""
    append_days(base, asset, source, {day: values}, stamp)


def append_days(base, asset, source, days, stamp):
    """append() for a file of many days ({day: values}, UCDP's month): every day's rows, then a line in read.csv per day."""
    d = os.path.join(base, source)
    os.makedirs(d, exist_ok=True)
    for day in sorted(days):
        with open(os.path.join(d, day[:4] + ".csv"), "a", newline="") as f:
            w = csv.writer(f)
            for row in wide(source, days[day]):
                w.writerow([day] + row + [stamp])
    with open(os.path.join(base, "read.csv"), "a", newline="") as f:
        w = csv.writer(f)
        for day in sorted(days):
            w.writerow([asset, source, day])


def append_backfill(base, source, day, values, missing=False):
    """One archived day's values, then its mark: * read (a country with no row had none), - the archive has no file."""
    d = os.path.join(base, "backfill", source)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, day[:4] + ".csv"), "a", newline="") as f:
        w = csv.writer(f)
        for row in [] if missing else wide(source, values):
            w.writerow([day] + row)
        w.writerow([day, "-" if missing else "*"])


def backfilled(base, source):
    """-> {day: "*" or "-"} for the days the backfill has done."""
    out = {}
    d = os.path.join(base, "backfill", source)
    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        with open(os.path.join(d, fn), newline="") as f:
            for r in csv.reader(f):
                if len(r) == 2:
                    out[r[0]] = r[1]
    return out


def years(base, source):
    """The years either kind of file holds for a source."""
    ys = set()
    for d in (os.path.join(base, source), os.path.join(base, "backfill", source)):
        ys |= {fn[:4] for fn in os.listdir(d) if fn.endswith(".csv")} if os.path.isdir(d) else set()
    return sorted(ys)


def read_year(base, source, year, live_days):
    """One source's year: -> (days read, {day: {iso2: [values...]}}). The build's rows for a day it read (the newest lake
    file of that day only) win over the backfill's; live_days: the days read.csv lists for this source."""
    n = len(FIELDS[source])
    rows, last = {}, {}
    p = os.path.join(base, source, year + ".csv")
    if os.path.exists(p):
        got = []
        with open(p, newline="") as f:
            for r in csv.reader(f):
                if len(r) == n + 3:
                    got.append(r)
                    last[r[0]] = max(last.get(r[0], ""), r[-1])
        for r in got:
            if r[-1] == last[r[0]]:
                rows.setdefault(r[0], {})[r[1]] = r[2:-1]
    read = {d for d in live_days if d[:4] == year}
    p = os.path.join(base, "backfill", source, year + ".csv")
    if os.path.exists(p):
        with open(p, newline="") as f:
            for r in csv.reader(f):
                if len(r) == 2:
                    if r[1] == "*":
                        read.add(r[0])
                elif len(r) == n + 2 and r[0] not in last and r[0] not in live_days:
                    rows.setdefault(r[0], {})[r[1]] = r[2:]
    return read, rows


def _live_days(base):
    out = {}
    for _, src, day in _read_rows(base):
        out.setdefault(src, set()).add(day)
    return out


def update(manifests, repo, rows, rings, get=None, now=None, base=None):
    """Read the lake files of SOURCES from the last LOOKBACK days that read.csv does not list. -> files read."""
    import countrydata as D
    base = base or root()
    now = now or dt.datetime.now(dt.timezone.utc)
    cut = (now - dt.timedelta(days=LOOKBACK)).strftime("%Y-%m-%dT%H:%M:%SZ")
    done = _read_log(base)
    todo = []
    for p in manifests:
        with open(p, newline="", encoding="utf-8") as f:
            todo += [r for r in csv.DictReader(f) if r["source"] in SOURCES and r["stored_at"] >= cut and r["asset"] not in done]
    if not todo:
        return 0
    fips = {r["fips"]: r["iso2"] for r in rows if r.get("fips")}
    locate = locator(rows, rings)
    named = ucdp_namer(rows)
    iso3 = {r["iso3"]: r["iso2"] for r in rows}
    live = _live_days(base)
    centre = None
    if any(r["source"] == "gpsjam" for r in todo):
        try:
            import h3
            centre = getattr(h3, "cell_to_latlng", None) or h3.h3_to_geo
        except ImportError:   # the build installs h3; without it GPSJam waits for a run that has it
            todo = [r for r in todo if r["source"] != "gpsjam"]
    n = 0
    for r in sorted(todo, key=lambda r: r["stored_at"]):
        src = r["source"]
        try:
            payload = D.fetch(r, repo, get or D._get)
            if src == "ucdp_candidate":   # a month of days in one file
                days = from_ucdp(payload.get("events") or [], ucdp_months(payload.get("version")), locate, named)
            elif src == "portwatch":      # five weeks in one file; only the days not read yet
                days = from_portwatch(payload, iso3, live.get("portwatch", set()))
                live.setdefault("portwatch", set()).update(days)
            else:
                day, values = derive(src, payload, fips, locate, centre)
                days = {day: values} if day else {}
            if src == "firms_n20":    # the same day cut by the theatre boxes, for the build's firms_<theatre> series
                try:
                    import osint
                    osint.firms_from_lake(payload)
                except Exception as e:
                    print("country signals:", r["asset"], "theatre boxes skipped:", str(e)[:120])
        except Exception as e:   # one bad file must not stop the rest; it is tried again next build
            print("country signals:", r["asset"], "skipped:", str(e)[:120])
            continue
        if days:
            append_days(base, r["asset"], STORE.get(src, src), days, r["stored_at"])
            n += 1
        elif src == "portwatch" and (payload.get("rows") or []):   # nothing new: log the file once, so it is not fetched again
            with open(os.path.join(base, "read.csv"), "a", newline="") as f:
                csv.writer(f).writerow([r["asset"], src, payload["rows"][-1][0]])
            n += 1
    return n


SHORE_KM = 370       # 200 nautical miles: an incident at sea counts on the nearest country within this distance


def from_ukmto(incidents, shore):
    """UKMTO's incidents [(day, lat, lon)] -> {day: {"sea_incidents": {iso2: incidents}}}. shore: (lon, lat) -> the nearest
    country within SHORE_KM, or None for an incident in open water."""
    out = {}
    for d, la, lo in incidents:
        iso = shore(lo, la)
        if iso:
            by = out.setdefault(d, {}).setdefault("sea_incidents", {})
            by[iso] = by.get(iso, 0.0) + 1
    return out


def ukmto_record(incidents, shore, today, base=None):
    """Rewrite root()/backfill/ukmto/ whole from UKMTO's incident list (history/cache/ukmto_inc.csv, which the build keeps
    and which keeps what the feed later drops): every day from the first incident to yesterday is marked read, so a day with
    no incident off a country reads 0. The list holds every incident UKMTO has published, so the file is derived, not
    appended: a day the feed was down is filled once the feed answers again. -> days written."""
    base = base or root()
    incidents = [(d, la, lo) for d, la, lo in incidents if d < today.isoformat()]
    if not incidents:
        return 0
    days = from_ukmto(incidents, shore)
    d0, n = dt.date.fromisoformat(min(d for d, _, _ in incidents)), 0
    folder = os.path.join(base, "backfill", "ukmto")
    os.makedirs(folder, exist_ok=True)
    files = {}
    while d0 < today:
        day = d0.isoformat()
        f = files.get(day[:4])
        if f is None:
            f = files[day[:4]] = open(os.path.join(folder, day[:4] + ".tmp"), "w", newline="")
        w = csv.writer(f)
        for row in wide("ukmto", days.get(day, {})):
            w.writerow([day] + row)
        w.writerow([day, "*"])
        d0 += dt.timedelta(days=1)
        n += 1
    for y, f in files.items():
        f.close()
        os.replace(os.path.join(folder, y + ".tmp"), os.path.join(folder, y + ".csv"))
    return n


LIGHTS_DIR = os.path.join(os.path.dirname(HERE), "backfill", "data", "nightlights")
LIGHTS_CLEAR = 0.25  # the share of the capital's box that must be clear for a night's light to be given


def lights_record(src=None, base=None):
    """Rewrite root()/backfill/lights/ whole from the night lights collector's capital rows (backfill/data/nightlights/
    <year>.csv, theatre "capital", place the ISO2 code): each night's radiance where at least LIGHTS_CLEAR of the box was
    clear, and the clear share. A day with any capital read is marked read; a capital not read that day has no value, since
    a light is a reading, not a count. -> days written."""
    src, base = src or LIGHTS_DIR, base or root()
    days = {}
    for fn in sorted(os.listdir(src)) if os.path.isdir(src) else []:
        if not fn.endswith(".csv"):
            continue
        with open(os.path.join(src, fn), newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("theatre") != "capital" or not r.get("good"):
                    continue
                by = days.setdefault(r["day"], {"lights": {}, "lights_clear": {}})
                clear = float(r["good"])
                by["lights_clear"][r["place"]] = clear
                if r.get("rad") not in (None, "") and clear >= LIGHTS_CLEAR:
                    by["lights"][r["place"]] = float(r["rad"])
    if not days:
        return 0
    folder = os.path.join(base, "backfill", "lights")
    os.makedirs(folder, exist_ok=True)
    years = {}
    for d in sorted(days):
        years.setdefault(d[:4], []).append(d)
    for y, ds in years.items():
        with open(os.path.join(folder, y + ".tmp"), "w", newline="") as f:
            w = csv.writer(f)
            for d in ds:
                for row in wide("lights", days[d]):
                    w.writerow([d] + row)
                w.writerow([d, "*"])
        os.replace(os.path.join(folder, y + ".tmp"), os.path.join(folder, y + ".csv"))
    return len(days)


def ukmto_incidents(rows=None):
    """[(day, lat, lon)] from the build's UKMTO list, history/cache/ukmto_inc.csv (incident, date, lat, lon)."""
    out = set()   # an incident the feed lists twice under two numbers (same day and place) counts once
    for r in store.cache_rows("ukmto_inc") if rows is None else rows:
        try:
            out.add((dt.date.fromisoformat(r[1]).isoformat(), round(float(r[2]), 3), round(float(r[3]), 3)))
        except (IndexError, ValueError):
            continue
    return sorted(out)


def load(base=None, now=None, days=WEEKS * 7 + 1):
    """-> ({metric: {iso2: {day: value}}}, {source: sorted days read}) for the last `days` days (a year and a week: the
    page's weekly line)."""
    base = base or root()
    now = now or dt.datetime.now(dt.timezone.utc)
    cut = (now - dt.timedelta(days=days)).strftime("%Y-%m-%d")
    live = _live_days(base)
    vals, read = {m: {} for m in STORED}, {}
    for src, fields in FIELDS.items():
        days_read = set()
        for y in years(base, src):
            if y < cut[:4]:
                continue
            r, rows = read_year(base, src, y, live.get(src, set()))
            days_read |= {d for d in r if d >= cut}
            for d, by in rows.items():
                if d < cut:
                    continue
                for iso, vs in by.items():
                    for m, v in zip(fields, vs):
                        if v != "":
                            vals[m].setdefault(iso, {})[d] = float(v)
        if days_read:
            read[src] = sorted(days_read)
    return vals, read


def series(vals, read, metric, iso):
    """One country's daily values for a metric, oldest first: a count reads a read day with no row as 0; fires are the mean
    of the satellites read that day."""
    srcs, kind = METRICS[metric][0], METRICS[metric][3]
    if metric == "fires":
        days = sorted(set(read.get("firms_n20", [])) | set(read.get("firms_n21", [])))
        out = []
        for d in days:
            got = [vals.get(FIRES[s], {}).get(iso, {}).get(d, 0.0) for s in FIRES if d in read.get(s, [])]
            out.append((d, round(sum(got) / len(got), 1)))
        return out
    mine = vals.get(metric, {}).get(iso, {})
    days = sorted(set(read.get(srcs[0], [])))
    if kind == "count":
        return [(d, mine.get(d, 0.0)) for d in days]
    return [(d, mine[d]) for d in days if d in mine]


def monthly(base=None):
    """The whole record, a month at a time: -> ({metric: {iso2: [[YYYY-MM, mean per day read], ...]}}, {source: (first day
    read, days read)}). A count's mean is its sum over the month's read days divided by their number (a day with no row is 0);
    a share's is the mean of the days it was given; fires take, each day, the mean of the satellites read. Read a year at a
    time, so the whole record never sits in memory at once."""
    base = base or root()
    live = _live_days(base)
    sums = {m: {} for m in {**METRICS, **dict.fromkeys(STORED)}}   # metric -> iso -> month -> [sum, n] (n: shares); stored-only too
    nread = {}                         # source -> month -> days read
    span = {}
    for src, fields in FIELDS.items():
        if src in FIRES:
            continue
        for y in years(base, src):
            r, rows = read_year(base, src, y, live.get(src, set()))
            for d in r:
                nread.setdefault(src, {}).setdefault(d[:7], 0)
                nread[src][d[:7]] += 1
            if r:
                a, n = span.get(src, (None, 0))
                span[src] = (min(a or "9", min(r)), n + len(r))
            for d, by in rows.items():
                if d not in r:
                    continue
                for iso, vs in by.items():
                    for m, v in zip(fields, vs):
                        if v != "":
                            c = sums[m].setdefault(iso, {}).setdefault(d[:7], [0.0, 0])
                            c[0] += float(v)
                            c[1] += 1
    fire_days = {}
    for y in sorted(set(years(base, "firms_n20")) | set(years(base, "firms_n21"))):
        got = {s: read_year(base, s, y, live.get(s, set())) for s in FIRES}
        days = set(got["firms_n20"][0]) | set(got["firms_n21"][0])
        for d in days:
            k = sum(d in got[s][0] for s in FIRES)
            fire_days.setdefault(d[:7], 0)
            fire_days[d[:7]] += 1
            for s in FIRES:
                if d in got[s][0]:
                    for iso, vs in got[s][1].get(d, {}).items():
                        if vs[0] != "":
                            c = sums["fires"].setdefault(iso, {}).setdefault(d[:7], [0.0, 0])
                            c[0] += float(vs[0]) / k
        for s in FIRES:
            r = got[s][0]
            if r:
                a, n = span.get(s, (None, 0))
                span[s] = (min(a or "9", min(r)), n + len(r))
    out = {}
    for m, (srcs, *_rest) in METRICS.items():
        kind = METRICS[m][3]
        months = fire_days if m == "fires" else nread.get(srcs[0], {})
        by = {}
        for iso, per in sums[m].items():
            if kind == "count":
                pts = [[mo, round(per.get(mo, [0.0])[0] / n, 1)] for mo, n in sorted(months.items()) if n]
            else:
                pts = [[mo, round(c[0] / c[1], 2)] for mo, c in sorted(per.items()) if c[1]]
            by[iso] = pts
        out[m] = {"months": sorted(mo for mo, n in months.items() if n), "by": by}
    return out, span


def weekly(pts):
    """Daily [(day, value)] -> [[Monday, mean of the days read that week], ...]."""
    acc = {}
    for d, v in pts:
        x = dt.date.fromisoformat(d)
        k = (x - dt.timedelta(days=x.weekday())).isoformat()
        acc.setdefault(k, []).append(v)
    return [[k, round(sum(v) / len(v), 2)] for k, v in sorted(acc.items())]


def block(vals, read, iso, long=None):
    """The country page's signals: each metric's latest value and day, its last SPARK days, weekly means over the last year
    (WEEKS), monthly means over the whole record, and its usual (the median of the DAYS days before the latest) once USUAL_MIN
    days are kept. long: monthly()'s answer, or None for no monthly line."""
    out = []
    months, span = long or ({}, {})
    for m, (srcs, label, unit, kind, says, credit, url) in METRICS.items():
        if m in SEEN_ONLY and not (vals or {}).get(m, {}).get(iso) and not (months.get(m) or {}).get("by", {}).get(iso):
            continue
        pts = series(vals, read, m, iso)
        latest = pts[-1] if pts else None
        cut = (dt.date.fromisoformat(latest[0]) - dt.timedelta(days=DAYS)).isoformat() if latest else ""
        before = [v for d, v in pts[:-1] if d >= cut]
        mo = months.get(m) or {}
        if kind == "count" and mo:   # a month read with no row for the country is 0
            have = dict((k, v) for k, v in mo["by"].get(iso, []))
            mpts = [[k, have.get(k, 0.0)] for k in mo["months"]]
        else:
            mpts = mo.get("by", {}).get(iso, [])
        firsts = [span[s] for s in srcs if s in span]
        out.append({"id": m, "label": label, "unit": unit, "says": says, "source": credit, "url": url,
                    "points": [[d, v] for d, v in pts[-SPARK:]], "weeks": weekly(pts)[-WEEKS:], "months": mpts,
                    "day": latest[0] if latest else None, "latest": latest[1] if latest else None,
                    "since": min(f[0] for f in firsts) if firsts else (pts[0][0] if pts else None),
                    "kept": max((f[1] for f in firsts), default=len(pts)),
                    "usual": round(statistics.median(before), 2) if len(before) >= USUAL_MIN else None})
    return out


def latest(vals, read, metric):
    """-> (day, {iso2: value}) for a metric's newest day read, as the coverage grades read it."""
    srcs = METRICS[metric][0]
    days = read.get(srcs[0]) or []
    if not days:
        return None, {}
    d = days[-1]
    by = {iso: v[d] for iso, v in vals.get(metric, {}).items() if d in v}
    return d, by


def demo():
    """Synthetic per-country values for run.py --demo, which reads nothing from the network. Clearly not real: two countries,
    twenty days, round numbers."""
    days = [(dt.date(2026, 11, 22) + dt.timedelta(days=i)).isoformat() for i in range(20)]
    vals = {m: {} for m in STORED}
    for iso, k in (("CD", 1.0), ("IR", 3.0)):
        for i, d in enumerate(days):
            for m, v in (("news_events", 400 * k + 10 * i), ("news_conflict", 20 * k + i), ("news_preforce", 5 * k + (i % 4)),
                         ("fires_n20", 300 / k + 5 * i), ("fires_n21", 280 / k + 5 * i), ("air_aircraft", 900 * k),
                         ("air_badgps", 2.0 * k), ("net_tests", 600 * k), ("net_blocked", 4.0 * k),
                         ("airspace_warn", 6 * k + (i % 3)), ("notams", 80 * k),
                         ("deaths", 12 / k + (i % 3)), ("deaths_state", 8 / k), ("conflict_events", 4 / k),
                         ("port_calls", 30 * k + (i % 7)), ("power_mean", 9000 * k - 40 * (i % 7)),
                         ("power_min", 7000 * k), ("air_mil", 12 * k + (i % 5)), ("air_tanker", k),
                         ("net_bgp", 3000 * k - 10 * (i % 4)), ("net_ping", 1200 * k - 5 * (i % 3)),
                         ("web_traffic", 1.0 - 0.02 * (i % 5)), ("net_flows", 1.0 + 0.01 * (i % 4)),
                         ("news_headlines", 10 * k + (i % 6)), ("wiki_en", 20000 * k + 300 * (i % 5)),
                         ("wiki_local", 6000 * k + 100 * (i % 3)), ("sea_incidents", float(i % 9 == 0) * k),
                         ("lights", 30 * k - (i % 4)), ("lights_clear", 0.9), ("no2", 40 * k + 3 * (i % 5)),
                         ("no2_cover", 0.6)):
                vals[m].setdefault(iso, {})[d] = v
    return vals, {s: days for s in FIELDS}


def demo_long():
    """Synthetic monthly means for the demo, in monthly()'s shape: three years for the same two countries."""
    months = [f"{2023 + i // 12}-{i % 12 + 1:02d}" for i in range(36)]
    out = {}
    for m in METRICS:
        by = {iso: [[mo, round(k * (100 + 40 * ((i % 12) in (6, 7, 8)) + i), 1)] for i, mo in enumerate(months)]
              for iso, k in (("CD", 1.0), ("IR", 3.0))}
        out[m] = {"months": months, "by": by}
    return out, {s: ("2023-01-01", 1065) for s in FIELDS}


if __name__ == "__main__":
    if sys.argv[1:] == ["lights"]:
        print("country signals: night lights,", lights_record(), "days")
    elif sys.argv[1:] == ["update"]:
        import countries as K
        import countrydata as D
        import geo
        import lake
        rows = K.load()
        print("country signals:", update(lake._manifests(), os.environ.get("GITHUB_REPOSITORY", "khourix/warwatch"), rows,
                                         D.shapes(geo.load(), rows)), "lake files read")
    else:
        print(__doc__)
