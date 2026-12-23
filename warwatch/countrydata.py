"""Country pages: one file per country, built from the lake's newest snapshots. Standard library only.

    data/v1/countries.json         every country, for the list and the search: id, name, continent, the theatres that cover it,
                                   the highest travel-advice level of four governments, and how many official alerts are open
    data/v1/alerts.json            every open official alert once, with a point for the World map: the event's own point
                                   (GDACS, USGS), or the capital of the country it names (WHO, IODA)
    data/v1/country/<id>.json      one country: who it is, the theatres that cover it, four governments' travel advice in their
                                   own words, the official alerts open there (GDACS, WHO, IODA, USGS) and how well Kestrel sees it

run.py writes these after the theatre files, inside a try, so nothing here can stop the build. For each source it takes the
newest row of lake/manifest-<year>.csv and fetches that file from its GitHub release; a file whose hash differs from the
manifest's is not used. A source that cannot be read leaves its part of each page saying so, never an empty "all clear".
Ids are ISO3 codes in lower case (/country/cod/), which no theatre uses. docs/COUNTRIES.md ("The country pages") has the rules.

Nothing here is Kestrel's own judgement. Advice and alerts are the authorities' words, with their dates and links; the one
number Kestrel adds is the level each government's advice maps to on the US 1-to-4 scale, used only to sort and to mark the
list, and the "how well it sees" grades, which count what the feeds hold.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import brand  # noqa: E402
import config as C  # noqa: E402
import contract  # noqa: E402
import countries as K  # noqa: E402
import countryacled  # noqa: E402
import countrysignals as CS  # noqa: E402

SOURCES = ("travel_us", "travel_uk", "travel_ca", "travel_de", "gdacs", "who_don", "ioda", "usgs", "gdelt", "views", "ucdp_candidate",
           "conflictforecast", "jwc", "dtm", "acled")
NAMES = {"travel_us": "US State Department", "travel_uk": "UK FCDO", "travel_ca": "Global Affairs Canada",
         "travel_de": "German Federal Foreign Office", "gdacs": "GDACS", "who_don": "WHO", "ioda": "IODA", "usgs": "USGS",
         "gdelt": "GDELT", "views": "VIEWS", "ucdp_candidate": "UCDP", "conflictforecast": "conflictforecast.org",
         "jwc": "Joint War Committee", "dtm": "IOM DTM", "acled": "ACLED"}
ASSET = "https://github.com/{repo}/releases/download/{release}/{asset}"
WHO_DAYS = 90        # a WHO notice stays on the page this long after it was published
OUTAGE_DAYS = 7      # an IODA outage, after it started
GDACS_DAYS = 7       # a GDACS event that is no longer current, after its last day
NEWS_GOOD, NEWS_FAIR = 500, 50    # GDELT events in a day: at least this many is good, then fair; fewer is poor
AIR_GOOD, AIR_FAIR = 1000, 100    # aircraft reports GPSJam heard over a country in a day (countrysignals.air_aircraft)
NET_GOOD, NET_FAIR = 1000, 100    # internet tests OONI ran in a country in a day (countrysignals.net_tests)
WATCH = ("News events", "Air traffic", "Internet tests")   # the families that would carry trouble from one day to the next


# ---- reading the lake -------------------------------------------------------------------------------------------

def latest(paths):
    """Manifest CSV paths -> {source: newest row}."""
    import csv
    out = {}
    for p in paths:
        with open(p, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["source"] in SOURCES and row["stored_at"] > out.get(row["source"], {}).get("stored_at", ""):
                    out[row["source"]] = row
    return out


def _get(url, timeout=60, tries=3):
    req = urllib.request.Request(url, headers={"User-Agent": C.USER_AGENT})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def fetch(row, repo, get=_get):
    """A manifest row -> its payload. Raises when the file's hash is not the manifest's."""
    body = gzip.decompress(get(ASSET.format(repo=repo, release=row["release"], asset=row["asset"])))
    if hashlib.sha256(body).hexdigest() != row["sha256"]:
        raise ValueError("hash differs from the manifest")
    return json.loads(body)


def read_lake(rows, repo, get=_get):
    """{source: manifest row} -> (snapshots, sources): sources says, per source, when it was stored and why it is missing."""
    snaps, info = {}, {}
    for s in SOURCES:
        row = rows.get(s)
        if not row:
            info[s] = {"stored": None, "ok": False, "why": "not stored yet"}
            continue
        try:
            snaps[s] = fetch(row, repo, get)
            info[s] = {"stored": row["stored_at"], "ok": True, "why": None}
        except Exception as e:
            info[s] = {"stored": row["stored_at"], "ok": False, "why": ("could not be read: " + str(e))[:120]}
    return snaps, info


# ---- travel advice ----------------------------------------------------------------------------------------------

def _day(text):
    return text[:10] if isinstance(text, str) and re.match(r"\d{4}-\d\d-\d\d", text) else None


def us_advice(payload, rows):
    """State's feed -> {iso2: advice}. Pages are named by ISO3 code, a few older ones only by title. Gaza and the West Bank
    are two advisories for one row: the higher level leads and both are listed."""
    by3 = {r["iso3"].lower(): r["iso2"] for r in rows}
    names = K.names_index(rows)
    found = {}
    for a in (payload or {}).get("advisories") or []:
        m = re.search(r"destination\.([a-z0-9]+)\.html", a.get("Link") or "")
        page = m.group(1) if m else ""
        title = (a.get("Title") or "").strip()
        place = title.split(" - ")[0].strip()
        iso = K.US_LINK.get(page) or by3.get(page)
        isos = [iso] if iso else K.US_TITLE.get(place) or ([names[K.norm(place)]] if K.norm(place) in names else [])
        lv = re.search(r"Level (\d):\s*(.+)$", title)
        if not lv:
            continue
        item = {"level": int(lv.group(1)), "says": lv.group(2).strip(), "place": place,
                "date": _day(a.get("Updated") or a.get("Published")), "url": a.get("Link") or None}
        for i in isos:
            found.setdefault(i, []).append(item)
    out = {}
    for iso, items in found.items():
        items.sort(key=lambda x: (-x["level"], x["place"]))
        top = items[0]
        uniq = list({(x["place"], x["level"]): x for x in items}.values())
        out[iso] = {"gov": "us", "who": NAMES["travel_us"], "level": top["level"], "says": f"Level {top['level']}: {top['says']}",
                    "date": max((x["date"] for x in items if x["date"]), default=None), "url": top["url"],
                    "parts": [f"{x['place']}: Level {x['level']}" for x in uniq] if len(uniq) > 1 else []}
    return out


UK_SAYS = (   # the FCDO's alert codes, strongest first: (code, level on the US scale, its words)
    ("avoid_all_travel_to_whole_country", 4, "Advises against all travel"),
    ("avoid_all_but_essential_travel_to_whole_country", 3, "Advises against all but essential travel"),
    ("avoid_all_travel_to_parts", 3, "Advises against all travel to parts"),
    ("avoid_all_but_essential_travel_to_parts", 2, "Advises against all but essential travel to parts"),
)


def uk_advice(payload, rows):
    by_slug = {}
    for r in rows:
        if r["uk_fcdo"]:
            by_slug.setdefault(r["uk_fcdo"], []).append(r["iso2"])
    out = {}
    for c in (payload or {}).get("countries") or []:
        slug = (c.get("country") or {}).get("slug", "")
        codes = set(c.get("alert_status") or [])
        hits = [(lv, says) for code, lv, says in UK_SAYS if code in codes]
        lv, says = hits[0] if hits else (1, "No advice against travel")
        if {"avoid_all_travel_to_parts", "avoid_all_but_essential_travel_to_parts"} <= codes:
            says = "Advises against all travel to parts and all but essential travel to other parts"
        for iso in by_slug.get(slug, []):
            out[iso] = {"gov": "uk", "who": NAMES["travel_uk"], "level": lv, "says": says,
                        "date": _day(c.get("public_updated_at")), "url": "https://www.gov.uk" + (c.get("base_path") or ""),
                        "parts": [c["change_description"].strip()[:240]] if (c.get("change_description") or "").strip() else []}
    return out


def ca_advice(payload, rows):
    iso = {r["iso2"] for r in rows}
    out = {}
    for code, c in ((payload or {}).get("data") or {}).items():
        v, eng = c.get("advisory-state"), c.get("eng") or {}
        if code in iso and isinstance(v, int) and 0 <= v <= 3:
            out[code] = {"gov": "ca", "who": NAMES["travel_ca"], "level": v + 1, "says": (eng.get("advisory-text") or "").strip(),
                         "date": _day((c.get("date-published") or {}).get("date")),
                         "url": "https://travel.gc.ca/destinations/" + eng["url-slug"] if eng.get("url-slug") else None,
                         "parts": [eng["recent-updates"].strip()[:240]] if (eng.get("recent-updates") or "").strip() else []}
    return out


DE_SAYS = (   # the Federal Foreign Office's flags, strongest first, in its words with an English gloss
    ("warning", 4, "Reisewarnung (travel warning)"),
    ("partialWarning", 3, "Teilreisewarnung (travel warning for parts)"),
    ("situationWarning", 3, "Von Reisen wird abgeraten (travel advised against)"),
    ("situationPartWarning", 2, "Teilweise wird abgeraten (travel to parts advised against)"),
)


def de_advice(payload, rows):
    by_id = {r["de_id"]: r["iso2"] for r in rows if r["de_id"]}
    out = {}
    for cid, c in ((payload or {}).get("response") or {}).items():
        if not isinstance(c, dict) or cid not in by_id:
            continue
        hit = next(((lv, says) for flag, lv, says in DE_SAYS if c.get(flag)), (1, "Keine Warnung (no warning)"))
        when = c.get("lastModified") or c.get("effective")
        out[by_id[cid]] = {"gov": "de", "who": NAMES["travel_de"], "level": hit[0], "says": hit[1],
                           "date": dt.datetime.fromtimestamp(int(when), dt.timezone.utc).strftime("%Y-%m-%d") if when else None,
                           "url": f"https://www.auswaertiges-amt.de/opendata/travelwarning/{cid}", "parts": []}
    return out


# ---- official alerts --------------------------------------------------------------------------------------------

GDACS_KIND = {"EQ": "earthquake", "TC": "tropical cyclone", "FL": "flood", "VO": "volcano", "DR": "drought", "WF": "wildfire"}


def gdacs_alerts(payload, rows, now):
    """Orange and Red GDACS events that are current, or ended within GDACS_DAYS, on every country they touch."""
    by3 = {r["iso3"]: r["iso2"] for r in rows}
    iso = {r["iso2"] for r in rows}
    cut = (now - dt.timedelta(days=GDACS_DAYS)).strftime("%Y-%m-%d")
    seen, out = set(), {}
    feats = ((payload or {}).get("orange_red_90d") or []) + ((payload or {}).get("all_levels_7d") or [])
    for f in feats:
        p = f.get("properties") or {}
        key = (p.get("eventtype"), p.get("eventid"))
        if key in seen or p.get("alertlevel") not in ("Orange", "Red"):
            continue
        seen.add(key)
        if str(p.get("iscurrent")).lower() != "true" and (_day(p.get("todate")) or "") < cut:
            continue
        where = list(dict.fromkeys([c.get("iso2") for c in p.get("affectedcountries") or [] if c.get("iso2") in iso] or
                                   ([by3[p["iso3"]]] if p.get("iso3") in by3 else [])))
        kind = GDACS_KIND.get(p.get("eventtype"), "disaster")
        # GDACS names a drought by every country it covers; past three, the page says how many instead
        title = re.sub(r"\s+", " ", (p.get("name") or "").replace(", ,", ",")).strip()
        if len(where) > 3:
            title = f"{kind[0].upper() + kind[1:]} across {len(where)} countries"
        g = (f.get("geometry") or {}).get("coordinates") or []
        item = {"source": "GDACS", "kind": kind, "level": p["alertlevel"], "title": title, "date": _day(p.get("fromdate")),
                "until": _day(p.get("todate")), "url": ((p.get("url") or {}).get("report")) or "https://www.gdacs.org",
                "ll": [round(float(g[0]), 3), round(float(g[1]), 3)] if (f.get("geometry") or {}).get("type") == "Point" and len(g) >= 2 else None}
        for i in where:
            out.setdefault(i, []).append(item)
    return out


_DASH = re.compile(r"\s[-–—]\s?|\s?[-–—]\s")


def who_alerts(payload, rows, now):
    """WHO Disease Outbreak News of the last WHO_DAYS, on each country its title names ("Disease - Country, Country and
    Country"). A title that names a region ("Global") attaches to no country."""
    names = K.names_index(rows)
    cut = (now - dt.timedelta(days=WHO_DAYS)).strftime("%Y-%m-%d")
    out = {}
    for n in (payload or {}).get("notices") or []:
        day = _day(n.get("PublicationDateAndTime"))
        title = (n.get("Title") or "").strip()
        cuts = list(_DASH.finditer(title))
        if not day or day < cut or not cuts:
            continue
        what, places = title[:cuts[-1].start()].strip(), title[cuts[-1].end():].strip()
        hits = [names.get(K.norm(x)) for x in re.split(r",\s*|\s+and\s+", places)]
        item = {"source": "WHO", "kind": "outbreak", "level": None, "title": what, "date": day, "until": None,
                "url": "https://www.who.int/emergencies/disease-outbreak-news/item/" + n["UrlName"] if n.get("UrlName") else
                "https://www.who.int/emergencies/disease-outbreak-news"}
        for i in dict.fromkeys(h for h in hits if h):
            out.setdefault(i, []).append(item)
    return out


IODA_SEEN = {"bgp": "routing (BGP)", "ping-slash24": "active probing", "merit-nt": "a network telescope",
             "gtr": "Google traffic", "gtr-norm": "Google traffic"}


IODA_TRUST = ("bgp", "ping-slash24")   # routing and active probing; the network telescope alone is too noisy to call an outage
IODA_HOURS = 1       # shorter events are blips, not outages
IODA_BURST = 8       # this many countries dropping on one feed within half an hour is the feed, not the countries


def ioda_outages(events, iso, cut):
    """The IODA events that read as a country's outage: country-level, started after cut, seen by routing or active probing,
    an hour or longer, and not part of a burst (one feed dropping in IODA_BURST countries within half an hour, as its routing
    feed did in 59 countries at once on 10 December 2026) unless the other feed saw the same country drop at the same time."""
    ev = [e for e in events or [] if (e.get("location") or "").startswith("country/") and e["location"][8:] in iso
          and e.get("datasource") in IODA_TRUST and (e.get("start") or 0) >= cut and (e.get("duration") or 0) >= IODA_HOURS * 3600]

    def burst(e):
        return len({x["location"] for x in ev if x["datasource"] == e["datasource"] and abs(x["start"] - e["start"]) <= 1800}) >= IODA_BURST

    def seconded(e):
        return any(x["location"] == e["location"] and x["datasource"] != e["datasource"]
                   and x["start"] < e["start"] + e["duration"] and e["start"] < x["start"] + x["duration"] for x in ev)

    return [e for e in ev if not burst(e) or seconded(e)]


def ioda_alerts(payload, rows, now):
    """Country-level IODA outages (ioda_outages) that started in the last OUTAGE_DAYS: one entry per country and per way of
    seeing (routing, probing), since one outage can raise many short events."""
    iso = {r["iso2"] for r in rows}
    cut = (now - dt.timedelta(days=OUTAGE_DAYS)).timestamp()
    groups = {}
    for e in ioda_outages((payload or {}).get("events"), iso, cut):
        groups.setdefault((e["location"][8:], e["datasource"]), []).append(e)
    out = {}
    for (code, src), evs in sorted(groups.items()):
        last = max(e["start"] for e in evs)
        hours = max(e.get("duration") or 0 for e in evs) / 3600
        long = f"{round(hours)} hours" if hours >= 1.5 else "about an hour" if hours >= 0.5 else "under an hour"
        many = f"{len(evs)} outage events since {dt.datetime.fromtimestamp(min(e['start'] for e in evs), dt.timezone.utc):%d %b}, the longest {long}" \
            if len(evs) > 1 else f"An outage lasting {long}"
        out.setdefault(code, []).append({
            "source": "IODA", "kind": "internet outage", "level": None,
            "title": f"{many}, seen by {IODA_SEEN.get(src, src or 'IODA')}",
            "date": dt.datetime.fromtimestamp(last, dt.timezone.utc).strftime("%Y-%m-%d"), "until": None,
            "url": "https://ioda.inetintel.cc.gatech.edu/country/" + code})
    return out


def _inside(lon, lat, ring):
    hit = False
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if (y0 > lat) != (y1 > lat) and lon < x0 + (lat - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def shapes(topo, rows):
    """{iso2: rings} from the map, by the name the table gives each row."""
    if not topo:
        return {}
    import geo
    by_name = {r["map_name"]: r["iso2"] for r in rows if r["map_name"]}
    out = {}
    for _, name, rings in geo.countries(topo):
        if name in by_name and by_name[name] not in out:
            out[by_name[name]] = rings
    return out


def country_at(lon, lat, rows, rings):
    for r in rows:
        if r["iso2"] in rings and r["lat_min"]:
            b = K.box(r)
            if b[0] - 0.5 <= lat <= b[1] + 0.5 and b[2] - 0.5 <= lon <= b[3] + 0.5:
                inside = sum(_inside(lon, lat, ring) for ring in rings[r["iso2"]])
                if inside % 2:
                    return r["iso2"]
    return None


def nearest_shore(lon, lat, rows, rings, km, inland=75):
    """The country a point at sea is off: the one whose outline on the map comes nearest, within km;
    None in open water. A point the map puts on land counts for that country when it lies within `inland` km of the
    outline (a port, or a coast the map draws coarsely), and for none deeper inside, which is a mistyped position. Boxes
    padded by km keep the search to the countries around the point."""
    home = country_at(lon, lat, rows, rings)
    c = max(0.2, math.cos(math.radians(lat)))
    pad_la, pad_lo = km / 111.2, km / (111.2 * c)
    best, bd, near = None, km * km, {}
    for r in rows:
        if r["iso2"] not in rings or not r["lat_min"]:
            continue
        b = K.box(r)
        if r["iso2"] != home and not (b[0] - pad_la <= lat <= b[1] + pad_la and b[2] - pad_lo <= lon <= b[3] + pad_lo):
            continue
        for ring in rings[r["iso2"]]:
            pts = [((x - lon) * c * 111.2, (y - lat) * 111.2) for x, y in ring]    # km east and north of the point
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                dx, dy = bx - ax, by - ay
                t = max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
                d = (ax + t * dx) ** 2 + (ay + t * dy) ** 2
                near[r["iso2"]] = min(near.get(r["iso2"], d), d)
                if d < bd:
                    best, bd = r["iso2"], d
    if home:
        return home if near.get(home, inland * inland + 1) <= inland * inland else None
    return best


def usgs_alerts(payload, rows, rings):
    """USGS quakes the lake holds (magnitude 4.5 and up in a day, and the week's significant ones) on the country they hit.
    A quake at sea is on no country's page."""
    seen, out = set(), {}
    for part in ("significant_week", "4.5_day"):
        for f in ((payload or {}).get(part) or {}).get("features") or []:
            p, g = f.get("properties") or {}, (f.get("geometry") or {}).get("coordinates") or []
            if f.get("id") in seen or len(g) < 2:
                continue
            seen.add(f.get("id"))
            iso = country_at(g[0], g[1], rows, rings)
            if not iso:
                continue
            when = dt.datetime.fromtimestamp((p.get("time") or 0) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
            out.setdefault(iso, []).append({"source": "USGS", "kind": "earthquake",
                                            "level": f"PAGER {p['alert']}" if p.get("alert") else None,
                                            "title": p.get("title") or f"M {p.get('mag')}", "date": when, "until": None,
                                            "url": p.get("url") or "https://earthquake.usgs.gov",
                                            "ll": [round(float(g[0]), 3), round(float(g[1]), 3)]})
    return out


# ---- the outside forecast -----------------------------------------------------------------------------------------

VIEWS_URL = "https://viewsforecasting.org"
UCDP_URL = "https://ucdp.uu.se"
_RUN = re.compile(r"_(\d{4})_(\d{2})_t\d+$")
UCDP_NAMES = {"DR Congo (Zaire)": "Democratic Republic of the Congo"}   # the one UCDP name the table's aliases miss


def _month(m):
    return f"{(m - 1) // 12:04d}-{(m - 1) % 12 + 1:02d}"


def views_outlook(payload, rows, now):
    """VIEWS (Uppsala University and PRIO) forecasts of deaths in state-based armed conflict by country and month. From the
    run the lake holds: the expected deaths this month and in each of the next twelve, VIEWS's own figure (main_mean, the
    mean of its predicted distribution). An outside forecast, shown as VIEWS gives it, not Kestrel's. -> {iso2: {...}}"""
    iso3 = {r["iso3"]: r["iso2"] for r in rows}
    run = ((payload or {}).get("meta") or {}).get("run") or ""
    m = _RUN.search(run)
    this, by = now.year * 12 + now.month, {}
    for x in (payload or {}).get("rows") or []:
        i, mm = iso3.get(x.get("isoab")), (x.get("year") or 0) * 12 + (x.get("month") or 0)
        if i and mm >= this and isinstance(x.get("main_mean"), (int, float)):
            by.setdefault(i, []).append((mm, float(x["main_mean"])))
    out = {}
    for i, ms in by.items():
        ms = sorted(ms)[:12]
        out[i] = {"month": _month(ms[0][0]), "expected": round(ms[0][1], 1), "year": round(sum(v for _, v in ms), 1),
                  "months": [round(v, 1) for _, v in ms], "run": run or None,
                  "data": f"{m.group(1)}-{m.group(2)}" if m else None, "url": VIEWS_URL}
    return out


CF_URL = "https://conflictforecast.org/"
CF_FILES = {"armed3": "ons_armedconf_03", "armed12": "ons_armedconf_12", "any3": "ons_anyviolence_03", "any12": "ons_anyviolence_12"}


def cf_outlook(payload, rows):
    """conflictforecast.org (Mueller and Rauh, CC BY 4.0) by country, from the files the lake holds: the chance its BEST model
    (news text and conflict history together, the _all column) gives that a country sees an outbreak of armed conflict (from no
    deaths to more than 0.5 per million people) or of any violence (from none to any) within 3 and within 12 months after the
    month its data runs to. Built for outbreaks in countries at peace; where fighting goes on, both read near certain. An
    outside forecast, shown as conflictforecast.org gives it. -> {iso2: {"data", "armed3", "armed12", "any3", "any12", "url"}}"""
    iso3 = {r["iso3"]: r["iso2"] for r in rows}
    out = {}
    for name, f in ((payload or {}).get("files") or {}).items():
        key = next((k for k, v in CF_FILES.items() if name == f"conflictforecast_{v}.csv"), None)
        fields = f.get("fields") or []
        col = f"{CF_FILES[key]}_all" if key else None
        if not key or "isocode" not in fields or col not in fields:
            continue
        ii, ci, p = fields.index("isocode"), fields.index(col), str(f.get("period") or "")
        for r in f.get("rows") or []:
            iso = iso3.get(r[ii])
            if not iso:
                continue
            x = out.setdefault(iso, {"data": None, **{k: None for k in CF_FILES}, "url": CF_URL})
            if len(p) == 6:
                x["data"] = max(x["data"] or "", f"{p[:4]}-{p[4:]}")
            try:
                x[key] = round(min(max(float(r[ci]), 0.0), 1.0), 3)
            except (TypeError, ValueError):
                pass
    return out


JWC_URL = "https://lmalloyds.com/specialist-areas/underwriting/listed-areas/"


def jwc_listing(rows, snap=None, path=None):
    """The Joint War Committee's listed areas (data/jwc_listed.csv, from its circular): where marine insurers must be told of a
    voyage and may charge for war risk. A country is listed itself (with the circular's words where it limits the listing), or
    borders a listed stretch of water, or both. snap: the lake's jwc file, whose link is used when it is the same circular.
    -> {iso2: {"ref", "issued", "country", "scope", "waters", "url"}}"""
    import csv
    iso3 = {r["iso3"]: r["iso2"] for r in rows}
    out = {}
    with open(path or os.path.join(HERE, "data", "jwc_listed.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            url = (snap or {}).get("url") if (snap or {}).get("ref") == r["ref"] else JWC_URL
            for code in ([r["code"]] if r["kind"] == "country" else r["shores"].split(";")):
                iso = iso3.get(code.strip())
                if not iso:
                    continue
                x = out.setdefault(iso, {"ref": r["ref"], "issued": r["issued"] or None, "country": False, "scope": None,
                                         "waters": [], "url": url or JWC_URL})
                if r["kind"] == "country":
                    x["country"], x["scope"] = True, r["scope"] or None
                else:
                    x["waters"].append(r["name"])
    return out


DTM_URL = "https://dtm.iom.int/"
DTM_SHOWN = 3   # operations named on a page, newest round first


def dtm_outlook(payload, rows):
    """IOM's Displacement Tracking Matrix (the lake's dtm file): for each country, each DTM operation's newest survey round,
    with its internally displaced people (the rows of that operation, round and date added up) and the round before. A
    country's operations can cover different areas or overlap, so each is shown on its own and never added together.
    -> {iso2: {"rounds": [{"operation", "idps", "date", "round", "prev": {"idps", "date"} or None}], "url"}}"""
    import lake as L
    iso3 = {r["iso3"]: r["iso2"] for r in rows}
    named = {r["name"].lower(): r["iso2"] for r in rows}
    out = {}
    for code, items in ((payload or {}).get("countries") or {}).items():
        iso = iso3.get(code) or named.get(str(code).lower())
        if not iso:
            continue
        ops = {}
        for x in items:
            d = str(L._field(x, "reportingDate") or "")[:10]
            try:
                n = int(float(L._field(x, "numPresentIdpInd")))
            except (TypeError, ValueError):
                continue
            if not d:
                continue
            try:
                rnd = int(float(L._field(x, "roundNumber")))
            except (TypeError, ValueError):
                rnd = None
            op = str(L._field(x, "operation") or "")
            ops.setdefault(op, {}).setdefault((d, rnd), 0)
            ops[op][(d, rnd)] += n
        got = []
        for op, by in ops.items():
            seq = sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0))
            (d, rnd), n = seq[-1]
            prev = {"idps": seq[-2][1], "date": seq[-2][0][0]} if len(seq) > 1 else None
            got.append({"operation": op or None, "idps": n, "date": d, "round": rnd, "prev": prev})
        got.sort(key=lambda g: g["date"], reverse=True)
        if got:
            out[iso] = {"rounds": got[:DTM_SHOWN], "url": DTM_URL}
    return out


ACLED_URL = "https://acleddata.com/"
ACLED_KINDS = {"political_violence": "violence", "civilian_targeting": "civilians", "demonstration": "demonstrations"}


def acled_outlook(payload, rows):
    """ACLED's events through HDX HAPI (the lake's acled file: sums by country, month and kind): for each country HAPI
    carries, the newest complete month (the one before the month the file was asked in), its political violence events and
    their reported deaths, events targeting civilians and demonstrations, and the median of each over the months before it in
    the file. A month with no row for a carried country is 0. Kinds can overlap, so they are never added together.
    -> {iso2: {"month", "violence", "deaths", "civilians", "demonstrations", "usual": {...} or None, "url"}}"""
    p = payload or {}
    f = p.get("fields") or []
    if not f:
        return {}
    ix = {k: f.index(k) for k in ("month", "iso3", "event_type", "events", "fatalities")}
    done = [m for m in p.get("months") or [] if m < str(p.get("asked") or "")[:7]]
    if not done:
        return {}
    month, before = done[-1], done[:-1]
    iso3 = {r["iso3"]: r["iso2"] for r in rows}
    by = {}
    for r in p.get("rows") or []:
        iso = iso3.get(r[ix["iso3"]])
        kind = ACLED_KINDS.get(r[ix["event_type"]])
        if not iso or not kind:
            continue
        mo = by.setdefault(iso, {}).setdefault(r[ix["month"]], {})
        mo[kind] = mo.get(kind, 0) + int(r[ix["events"]] or 0)
        if kind == "violence":
            mo["deaths"] = mo.get("deaths", 0) + int(r[ix["fatalities"]] or 0)
    keys = ("violence", "deaths", "civilians", "demonstrations")
    out = {}
    for iso, months in by.items():
        now = months.get(month, {})
        usual = {k: round(statistics.median([months.get(m, {}).get(k, 0) for m in before]), 1) for k in keys} if len(before) >= 6 else None
        out[iso] = {"month": month, **{k: now.get(k, 0) for k in keys}, "usual": usual, "url": ACLED_URL}
    return out


CW_URL = "https://www.crisisgroup.org/crisiswatch"
CW_PLACES = {   # CrisisWatch entries that are not one country's name (countries.csv's name, as a slug) -> (entry, countries);
                # a blank entry is the country itself under another name
    "comoros-islands": ("", "KM"), "democratic-republic-of-congo": ("", "CD"),
    "eastern-mediterranean": ("Eastern Mediterranean", "CY GR TR"), "india-non-kashmir": ("India (non-Kashmir)", "IN"),
    "israel-palestine": ("Israel/Palestine", "IL PS"), "kashmir": ("Kashmir", "IN PK"), "korean-peninsula": ("Korean Peninsula", "KP KR"),
    "nagorno-karabakh-azerbaijan": ("Nagorno-Karabakh", "AM AZ"), "nagorno-karabakh-conflict": ("Nagorno-Karabakh", "AM AZ"),
    "nile-waters": ("Nile Waters", "EG ET SD"), "northern-ireland-uk": ("Northern Ireland", "GB"),
    "russia-north-caucasus": ("North Caucasus", "RU"), "russia-us": ("Russia-US", "RU US"), "us-russia": ("Russia-US", "RU US"),
    "somaliland": ("Somaliland", "SO"), "south-china-sea": ("South China Sea", "BN CN MY PH TW VN"),
    "taiwan-strait": ("Taiwan Strait", "CN TW"),
}
CW_LISTED = ("alert", "deteriorated", "improved", "resolution")


def crisiswatch_outlook(rows, path=None):
    """Crisis Group's monthly CrisisWatch, from the lists the build keeps (history/cache/crisiswatch.csv: issue month, list,
    entry; osint.py reads them from Crisis Group's RSS feed). An issue is filed under the month its alerts look ahead to, so
    its deteriorated and improved situations are the month before. Entries are matched to countries by name, and CW_PLACES
    places the rest; anything else (an article linked from a list) is left out. A country CrisisWatch never listed gets None.
    The feed carries only its last ten posts, so the kept lists have gaps (none from August 2024 to September 2026); only the
    newest issue and the one before it are shown. -> {iso2: {"issue", "entries": [{"entry", "lists"}], "prev": {"issue",
    "entries"} or None, "url"}}"""
    import csv
    slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    named = {slug(r["name"]): (r["name"], r["iso2"]) for r in rows}
    own = {r["iso2"]: r["name"] for r in rows}
    try:
        with open(path or os.path.join(HERE, "history", "cache", "crisiswatch.csv"), newline="", encoding="utf-8") as f:
            got = [r for r in csv.reader(f) if len(r) == 3 and r[1] in CW_LISTED]
    except FileNotFoundError:
        return {}
    if not got:
        return {}
    issues = sorted({r[0][:7] for r in got})
    by = {}   # iso2 -> issue -> entry -> lists
    for month, kind, entry in got:
        if entry in CW_PLACES:
            name, isos = CW_PLACES[entry][0], CW_PLACES[entry][1].split()
        elif entry in named:
            name, isos = named[entry][0], [named[entry][1]]
        else:
            continue
        for iso in isos:
            by.setdefault(iso, {}).setdefault(month[:7], {}).setdefault(name or own.get(iso, ""), set()).add(kind)
    order = {k: i for i, k in enumerate(CW_LISTED)}
    listed = lambda per, m: [{"entry": e, "lists": sorted(s, key=order.get)} for e, s in sorted(per.get(m, {}).items())]
    prev = issues[-2] if len(issues) > 1 else None
    return {iso: {"issue": issues[-1], "entries": listed(per, issues[-1]), "url": CW_URL,
                  "prev": {"issue": prev, "entries": listed(per, prev)} if prev and per.get(prev) else None}
            for iso, per in by.items()}


def ucdp_counts(payload, rows, rings):
    """Deaths in state-based armed conflict (UCDP's type 1, its 'best' estimate) by country in the monthly candidate release
    the lake holds, for that release's month (26.0.10 is October 2026). Each event goes to the country
    countrysignals.ucdp_place gives: UCDP's own, or the map's where UCDP did not list that country then (Gaza, which UCDP
    codes as Israel). Candidate data: UCDP revises it in its yearly release. -> ({iso2: deaths}, month, version)"""
    version = (payload or {}).get("version") or ""
    ev = [e for e in (payload or {}).get("events") or [] if e.get("type_of_violence") == 1]
    v = re.fullmatch(r"(\d{2})\.0\.(\d{1,2})", version)
    month = f"20{v.group(1)}-{int(v.group(2)):02d}" if v else max((e.get("date_start") or "")[:7] for e in ev) if ev else None
    named, out = CS.ucdp_namer(rows), {}
    locate = (lambda lon, lat: country_at(lon, lat, rows, rings)) if rings else (lambda lon, lat: None)
    for e in ev:
        if (e.get("date_start") or "")[:7] != month:
            continue
        iso = CS.ucdp_place(e, locate, named)
        if iso:
            out[iso] = out.get(iso, 0) + int(e.get("best") or 0)
    return out, month, version or None


def news_counts(payload, rows):
    """GDELT's events of the stored day per country (by FIPS code) -> {iso2: events}."""
    by_fips = {r["fips"]: r["iso2"] for r in rows if r["fips"]}
    fields = (payload or {}).get("fields") or []
    if "country_fips" not in fields or "events" not in fields:
        return {}
    fi, ei = fields.index("country_fips"), fields.index("events")
    out = {}
    for row in (payload or {}).get("rows") or []:
        iso = by_fips.get(row[fi])
        if iso:
            out[iso] = out.get(iso, 0) + (row[ei] or 0)
    return out


# ---- the pages --------------------------------------------------------------------------------------------------

def theatres_of(row):
    out = []
    for t, th in C.THEATRES.items():
        if t != "global" and (row["iso2"] in C.ADVISE.get(t, []) or row["iso2"] in C.EVENTS_IN.get(t, [])
                              or row["map_name"] in th["countries"]):
            out.append({"id": t, "name": th["name"]})
    return out


def _human(day):
    """2026-12-10 -> 10 Dec"""
    try:
        d = dt.date.fromisoformat(day)
        return f"{d.day} {d:%b}"
    except (TypeError, ValueError):
        return day


def _count(family, n, good, fair, says):
    return {"family": family, "grade": "good" if n >= good else "fair" if n >= fair else "poor", "says": says}


def sees(row, advice, news, info, theatres, day, sig=None):
    """How well Kestrel sees the country: what each family of feeds holds for it, graded from counts. sig: the newest day
    of the per-country signals (countrysignals.latest) for air traffic, internet tests and fires; None when not read."""
    out = []
    sig = sig or {}
    n = len(advice)
    out.append({"family": "Travel advice", "grade": "good" if n == 4 else "fair" if n >= 2 else "poor",
                "says": f"{n} of the 4 governments {brand.NAME} reads publish advice for {row['name']}" if n < 4 else
                        f"All 4 governments {brand.NAME} reads publish advice for {row['name']}"})
    if info["gdelt"]["ok"]:
        e = news.get(row["iso2"], 0)
        out.append({"family": "News events", "grade": "good" if e >= NEWS_GOOD else "fair" if e >= NEWS_FAIR else "poor",
                    "says": f"GDELT coded {e:,} events here on {_human(day)}" if day else f"GDELT coded {e:,} events here in its last day"})
    else:
        out.append({"family": "News events", "grade": "unknown", "says": "GDELT's file " + info["gdelt"]["why"]})
    name, iso = row["name"], row["iso2"]
    d, by = sig.get("air_aircraft") or (None, {})
    if d:
        n = int(by.get(iso, 0))
        out.append(_count("Air traffic", n, AIR_GOOD, AIR_FAIR,
                          f"GPSJam heard {n:,} aircraft reports over {name} on {_human(d)}" if n else
                          f"GPSJam heard no aircraft over {name} on {_human(d)}: no ADS-B receiver hears its sky"))
    else:
        out.append({"family": "Air traffic", "grade": "unknown", "says": "GPSJam's file has not been read yet"})
    d, by = sig.get("net_tests") or (None, {})
    if d:
        n = int(by.get(iso, 0))
        out.append(_count("Internet tests", n, NET_GOOD, NET_FAIR,
                          f"OONI's volunteers ran {n:,} internet tests in {name} on {_human(d)}" if n else
                          f"OONI's volunteers ran no internet tests in {name} on {_human(d)}"))
    else:
        out.append({"family": "Internet tests", "grade": "unknown", "says": "OONI's file has not been read yet"})
    d, _ = sig.get("fires") or (None, {})
    out.append({"family": "Satellite heat", "grade": "good" if d else "unknown",
                "says": "NASA's VIIRS satellites pass over every country each day; cloud can hide a fire" if d else
                        "NASA FIRMS's files have not been read yet"})
    out.append({"family": "Theatre signals", "grade": "good" if theatres else "poor",
                "says": ("In the " + " and ".join(t["name"] for t in theatres) + (" theatres" if len(theatres) > 1 else " theatre")
                         + f", whose own signals {brand.NAME} reads every 30 minutes")
                if theatres else "Not in a theatre: only the global feeds on this page cover it"})
    return out


def overall(graded):
    """One word for how well Kestrel sees a country, from the families sees() graded, for the map's "Sees poorly" layer and the
    country list. Three families would carry trouble from one day to the next (WATCH): the news, the aircraft overhead and
    the internet tests. Of those that were read: all poor is poor, the places where only satellites and governments speak;
    news not poor and at least two good is good; the rest is fair. A theatre's own signals lift it to good, or fair when every
    WATCH family there is poor. With none of the three read it says unknown, never poor."""
    g = {s["family"]: s["grade"] for s in graded}
    known = [g[f] for f in WATCH if g.get(f) in ("good", "fair", "poor")]
    thin = bool(known) and all(x == "poor" for x in known)
    if g.get("Theatre signals") == "good":
        return "fair" if thin else "good"
    if not known:
        return "unknown"
    if thin:
        return "poor"
    return "good" if g.get("News events") != "poor" and known.count("good") >= 2 else "fair"


def build(rows, snaps, info, now, topo=None, signals=None):
    """-> (index list, {id: page body}). signals: countrysignals.load()'s (values, days read), and optionally
    countrysignals.monthly()'s whole record third; or None."""
    adv = {g: f(snaps.get(s), rows) if s in snaps else {} for g, s, f in
           (("us", "travel_us", us_advice), ("uk", "travel_uk", uk_advice), ("ca", "travel_ca", ca_advice), ("de", "travel_de", de_advice))}
    rings = shapes(topo, rows) if ("usgs" in snaps or "ucdp_candidate" in snaps) else {}
    alerts = {}
    for s, got in (("gdacs", lambda: gdacs_alerts(snaps["gdacs"], rows, now)), ("who_don", lambda: who_alerts(snaps["who_don"], rows, now)),
                   ("ioda", lambda: ioda_alerts(snaps["ioda"], rows, now)), ("usgs", lambda: usgs_alerts(snaps["usgs"], rows, rings))):
        if s in snaps:
            for iso, items in got().items():
                alerts.setdefault(iso, []).extend(items)
    views = views_outlook(snaps["views"], rows, now) if "views" in snaps else None
    cf = cf_outlook(snaps["conflictforecast"], rows) if "conflictforecast" in snaps else None
    jwc = jwc_listing(rows, snaps.get("jwc"))
    cw = crisiswatch_outlook(rows)
    dtm = dtm_outlook(snaps["dtm"], rows) if "dtm" in snaps else None
    acled = acled_outlook(snaps["acled"], rows) if "acled" in snaps else None
    ucdp = ucdp_counts(snaps["ucdp_candidate"], rows, rings) if "ucdp_candidate" in snaps else None
    news = news_counts(snaps.get("gdelt"), rows)
    day = (snaps.get("gdelt") or {}).get("day")
    by2 = K.index(rows, "iso2")
    sv, sr, long = (tuple(signals) + (None,))[:3] if signals else (None, None, None)
    sig = {m: CS.latest(sv, sr, m) for m in ("air_aircraft", "net_tests", "fires")} if signals else None
    index, pages = [], {}
    for r in rows:
        cid = r["iso3"].lower()
        advice = [adv[g][r["iso2"]] for g in ("us", "uk", "ca", "de") if r["iso2"] in adv[g]]
        al = sorted(alerts.get(r["iso2"], []), key=lambda a: (a["date"] or "", a["source"]), reverse=True)
        th = theatres_of(r)
        top = max((a["level"] for a in advice if a["level"]), default=None)
        fc = views.get(r["iso2"]) if views is not None else None
        seen = sees(r, advice, news, info, th, day, sig)
        index.append({"id": cid, "iso2": r["iso2"], "name": r["name"], "continent": r["continent"], "theatres": [t["id"] for t in th],
                      "advice": top, "alerts": len(al), "expected": fc["expected"] if fc else None,
                      "sees": overall(seen), "map": r["map_name"] or None})
        outlook = {"views": fc,
                   "ucdp": {"month": ucdp[1], "deaths": ucdp[0].get(r["iso2"], 0), "version": ucdp[2], "url": UCDP_URL}
                   if ucdp is not None and ucdp[1] else None,
                   "cf": cf.get(r["iso2"]) if cf is not None else None,
                   "jwc": jwc.get(r["iso2"]),
                   "cw": cw.get(r["iso2"]),
                   "dtm": dtm.get(r["iso2"]) if dtm is not None else None,
                   "acled": acled.get(r["iso2"]) if acled is not None else None}
        ll = [float(r["cap_lon"]), float(r["cap_lat"])] if r["cap_lat"] != "" else None
        box = [float(r["lon_min"]), float(r["lat_min"]), float(r["lon_max"]), float(r["lat_max"])] if r["lat_min"] != "" else None
        pages[cid] = {"id": cid, "iso2": r["iso2"], "iso3": r["iso3"], "name": r["name"], "continent": r["continent"],
                      "capital": r["capital"] or None, "ll": ll, "box": box, "population": int(r["population"] or 0),
                      "neighbours": [{"id": by2[n]["iso3"].lower(), "name": by2[n]["name"]} for n in r["neighbours"].split() if n in by2],
                      "theatres": th, "advice": advice, "alerts": al, "outlook": outlook, "sees": seen,
                      "signals": CS.block(sv, sr, r["iso2"], long) if signals else []}
    return index, pages


def world_alerts(pages):
    """Every open official alert once, with a place on the map: GDACS and USGS at the event's own point (or, lacking one, the
    first country's capital), WHO and IODA (which name a country, not a place) at the country's capital, one mark per
    country. A country's IODA lines (routing, probing) join into one mark. -> list, newest first."""
    marks, at = [], {}
    for cid, pg in pages.items():
        here = {"id": cid, "name": pg["name"]}
        for a in pg["alerts"]:
            own = a.get("ll")
            key = ((a["source"], a["url"], a["title"]) if a["source"] in ("GDACS", "USGS") else
                   (a["source"], cid) if a["source"] == "IODA" else (a["source"], a["url"], cid))
            m = at.get(key)
            if m:
                if here not in m["countries"]:
                    m["countries"].append(here)
                if a["source"] == "IODA":
                    m["lines"].append(a["title"])
                    m["date"] = max(m["date"] or "", a["date"] or "") or None
                continue
            ll = own or pg["ll"] or (pg["box"] and [round((pg["box"][0] + pg["box"][2]) / 2, 3), round((pg["box"][1] + pg["box"][3]) / 2, 3)])
            if not ll:
                continue
            m = {"source": a["source"], "kind": a["kind"], "level": a["level"], "title": a["title"], "date": a["date"],
                 "until": a.get("until"), "url": a["url"], "ll": ll, "at": "event" if own else "country", "countries": [here], "lines": []}
            if a["source"] == "IODA":
                m["title"], m["lines"] = f"Internet outage in {pg['name']}", [a["title"]]
            at[key] = m
            marks.append(m)
    for m in marks:
        m["countries"].sort(key=lambda c: c["name"])
        m["id"] = alert_id(m)
    return sorted(marks, key=lambda m: (m["date"] or "", m["source"]), reverse=True)


def alert_id(m):
    """An alert's own number at its source, which no edit to its title or its size changes: "usgs-us7000u7x6", "gdacs-1583419",
    "who-2026-don638"; IODA numbers none, so its is the country and the day the outage began."""
    url = m.get("url") or ""
    own = {"USGS": r"eventpage/([\w-]+)", "GDACS": r"eventid=(\d+)", "WHO": r"item/([\w-]+)"}.get(m["source"])
    hit = own and re.search(own, url)
    return f"{m['source']}-{hit[1] if hit else m['countries'][0]['id'] + '-' + (m['date'] or '')[:10]}".lower()


def _places(names):
    """['Kenya'] -> 'Kenya'; two or three -> 'Kenya, Nigeria and Uganda'; more -> '5 countries'"""
    if len(names) > 3:
        return f"{len(names)} countries"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def alert_feed(marks, pages):
    """The open official alerts (world_alerts) as rows for What changed (contract.feed): one row per alert on the day it was
    issued (GDACS's first day, the quake's time, WHO's publication, IODA's latest outage start), linked to the first
    country's page, and in a theatre's feed when one of its countries is in that theatre. A WHO notice on several countries,
    which the map shows on each capital, is one row naming them all. Rows carry the hazard (for the glyph), the place, and
    the authority's level; contract.tier makes only contract.ALERT_KEY levels key. An alert that has closed is not in the lake's newest
    files, so it leaves the feed too: IODA keeps OUTAGE_DAYS, WHO WHO_DAYS, GDACS GDACS_DAYS after an event ends."""
    rows, at = [], {}
    for m in marks:
        if not m.get("date"):
            continue
        key = (m["source"], m["url"], m["title"], m["date"]) if m["source"] == "WHO" else id(m)
        r = at.get(key)
        if r:
            r["countries"] += [c for c in m["countries"] if c not in r["countries"]]
            continue
        at[key] = r = {"m": m, "countries": list(m["countries"])}
        rows.append(r)
    out = []
    for r in rows:
        m, cs = r["m"], sorted(r["countries"], key=lambda c: c["name"])
        theatre = next((t["id"] for c in cs for t in (pages.get(c["id"]) or {}).get("theatres") or []), "")
        title, detail = m["title"], {"GDACS": f"GDACS {m['level']} alert",
                                     "USGS": "USGS" + (f", {m['level']}" if m["level"] else ""),
                                     "WHO": "WHO Disease Outbreak News"}.get(m["source"], m["source"])
        if m["source"] == "IODA":   # the map's title names the country, which the row already shows before it
            title, detail = "Internet outage", ". ".join(x[0].upper() + x[1:] for x in m["lines"]) + ". IODA"
        out.append({"date": m["date"], "kind": "alert", "theatre": theatre, "title": title, "detail": detail,
                    "to": {"view": "country", "id": cs[0]["id"]}, "hazard": m["kind"], "where": _places([c["name"] for c in cs]),
                    "level": m["level"], "_id": alert_id(m)})
    return out


def demo_snapshots():
    """A few feed entries in the lake's shapes, for run.py --demo, which reads nothing from the network. Clearly not real."""
    return {
        "travel_us": {"advisories": [{"Category": ["CG"], "Link": "https://travel.state.gov/demo/destination.cod.html",
                                      "Title": "Democratic Republic of the Congo - Level 3: Reconsider Travel", "Updated": "2026-11-20"}]},
        "travel_uk": {"countries": [{"country": {"slug": "democratic-republic-of-the-congo"}, "alert_status": ["avoid_all_travel_to_parts"],
                                     "public_updated_at": "2026-11-28T10:00:00Z", "base_path": "/foreign-travel-advice/democratic-republic-of-the-congo",
                                     "change_description": "Demo: a change note in the FCDO's words."}]},
        "travel_ca": {"data": {"CD": {"advisory-state": 2, "date-published": {"date": "2026-11-30 09:00:00"},
                                      "eng": {"advisory-text": "Avoid non-essential travel", "url-slug": "democratic-republic-of-congo"}}}},
        "travel_de": {"response": {"203202": {"countryCode": "CD", "partialWarning": True, "lastModified": 1796000000}}},
        "who_don": {"notices": [{"Title": "Demo outbreak notice - Democratic Republic of the Congo", "PublicationDateAndTime": "2026-12-04T20:00:00Z",
                                 "UrlName": "demo"}]},
        "gdelt": {"day": "2026-12-11", "fields": ["sqldate", "country_fips", "events"], "rows": [["20261211", "CG", 640], ["20261211", "IR", 2100]]},
        "views": {"meta": {"run": "fatalities003_2026_10_t01"},
                  "rows": [{"isoab": "COD", "year": 2026 + (m > 12), "month": (m - 1) % 12 + 1, "main_mean": 100.0 + m} for m in range(12, 24)]},
        "ucdp_candidate": {"version": "26.0.10", "events": [{"type_of_violence": 1, "best": 90, "date_start": "2026-10-05",
                                                              "longitude": 29.2, "latitude": -1.7, "country": "DR Congo (Zaire)"}]},
        "conflictforecast": {"files": {f"conflictforecast_{v}.csv": {
            "period": "202610", "fields": ["isocode", "period", f"{v}_all"],
            "rows": [["COD", "202610", str(x)]]} for v, x in (("ons_armedconf_03", 0.4), ("ons_armedconf_12", 0.7),
                                                              ("ons_anyviolence_03", 0.9), ("ons_anyviolence_12", 0.95))}},
        "jwc": {"ref": "JWLA-035", "url": JWC_URL, "bytes": 0, "sha256": "", "reviewed": ""},
        "dtm": {"since": "2023-12-15", "faults": {}, "countries": {"COD": [
            {"operation": "Demo operation", "reportingDate": d, "roundNumber": r, "numPresentIdpInd": n}
            for d, r, n in (("2026-06-30T00:00:00", 7, 1000), ("2026-09-30T00:00:00", 8, 1200))]}},
        "acled": {"asked": "2026-12-12", "months": [f"{2025 + (m > 12)}-{(m - 1) % 12 + 1:02d}" for m in range(11, 25)],
                  "fields": ["month", "iso3", "event_type", "events", "fatalities"],
                  "rows": [[f"{2025 + (m > 12)}-{(m - 1) % 12 + 1:02d}", "COD", k, n + m, d] for m in range(11, 25)
                           for k, n, d in (("political_violence", 300, 500), ("civilian_targeting", 120, 200), ("demonstration", 20, 0))]},
    }


def _ucdp_iso3(rows):
    """UCDP's country name -> iso3 (countrysignals.ucdp_namer gives iso2)."""
    import countrysignals as CS2
    to3, named = {r["iso2"]: r["iso3"] for r in rows}, CS2.ucdp_namer(rows)
    return lambda n: to3.get(named(n))


def write(out_dir, demo=False, topo=None, repo=None, get=_get, now=None, manifests=None, into=None, signals=None, readings=None,
          acled_rec=None, tripwires=None, chances=None):
    """Writes data/v1/countries.json, data/v1/alerts.json and data/v1/country/<id>.json under out_dir. -> files written.
    into: a dict (run.py's data) that gets "alert_feed", the alerts as rows for What changed (alert_feed), before the brief.
    signals: countrysignals.load()'s per-country daily values; the demo uses countrysignals.demo().
    readings: countryreading.read_all()'s {iso3: {"reading", "signals"}}, or None when it could not be built.
    acled_rec: countryacled.read()'s monthly sums, for each country's Now (countrynow.py); None in the demo.
    tripwires: tells.evaluate_places()'s {(kind, id): rows}, for each country's own tripwires; None when it did not run.
    chances: countrymodel.shadow()'s {iso3: {..., "p_esc"}}; with "level_source": "chance" in country_weights.json, each
    country's level is its escalation chance's (docs/ROLLUP.md, round 2; Anthony, 21 December 2026), the reading kept beside it."""
    now = now or dt.datetime.now(dt.timezone.utc)
    rows = K.load()
    if demo:
        snaps = demo_snapshots()
        signals = signals or CS.demo() + (CS.demo_long(),)
        info = {s: ({"stored": "2026-12-12T04:25:00Z", "ok": True, "why": None} if s in snaps else
                    {"stored": None, "ok": False, "why": "not read in the demo"}) for s in SOURCES}
    else:
        if manifests is None:
            import lake
            manifests = lake._manifests()
        snaps, info = read_lake(latest(manifests), repo or os.environ.get("GITHUB_REPOSITORY", "khourix/warwatch"), get)
    index, pages = build(rows, snaps, info, now, topo, signals)
    if not demo:
        try:   # the leave tripwire's place series (placeseries.advice): the US level and UK updates per country, once a day
            import placeseries
            print("country pages: advisory series appended", placeseries.advice(pages, now), "rows")
        except Exception as e:      # noqa: BLE001
            print("country pages: advisory series skipped:", str(e)[:200])
    generated = now.strftime("%Y-%m-%d %H:%M UTC")
    marks = world_alerts(pages)
    files = {"countries.json": contract._head("countries", generated, countries=index, sources=info),
             "alerts.json": contract._head("alerts", generated, alerts=marks, sources=info)}
    tm = contract._theatre_map()
    rings = shapes(topo, rows)
    in_country, at = {}, {}
    try:   # each site on the country the map puts it in (KESTREL_SPEC.md, section 5.7); never break the build
        bases = contract._bases()
        at = contract.site_countries(rows, rings, bases) if rings else {}
        for b in bases:
            if b["id"] in at:
                in_country.setdefault(at[b["id"]], []).append({"kind": "site", "id": b["id"], "name": b["name"]})
    except Exception as e:      # noqa: BLE001
        print("country pages: sites skipped:", str(e)[:200])
    sees_of = {c["id"]: c["sees"] for c in index}
    for c in index:   # a country's level and reading join its row only once the reading is switched on (KESTREL_SPEC.md 5.3)
        rd = ((readings or {}).get(c["id"].upper()) or {}).get("reading")
        if rd and rd["shown"]:
            c["level"], c["score"] = rd["level"], None if rd["score"] is None else round(rd["score"], 1)
    import theatrelife as TL
    esc = {i: v["p_esc"] for i, v in (chances or {}).items() if v.get("p_esc") is not None} if TL.level_source() == "chance" else {}
    readings = dict(readings or {})
    for c in index:   # the level from the escalation chance, for every country the model reads
        p = esc.get(c["id"].upper())
        if p is None:
            continue
        c["level"] = TL.chance_level(p)
        if "score" not in c:
            c["score"] = None
        r = readings.get(c["id"].upper())
        if r:
            readings[c["id"].upper()] = {**r, "reading": {**r["reading"], "shown": True, "level": c["level"], "chance": round(p, 5),
                                                          "levelFrom": "chance", "own_level": r["reading"]["level"]}}
    if into is not None:
        into["country_chance"] = esc
    today = now.date().isoformat()
    if demo:   # the demo's signals end on a fixed day: read freshness and lateness from that day, not the clock
        today = max((sg.get("day") or "" for pg in pages.values() for sg in pg.get("signals") or []), default="") or today
    nows = {}
    try:   # what is already happening (countrynow.py): the hand word for core members, the rule's word once K3b turns it on
        import countrynow as CN
        tnow = {}
        nows = CN.all_countries(rows, signals or ({}, {}), acled_rec or {}, tm, today, theatre_out=tnow)
        if into is not None:
            into["theatre_now"] = tnow    # each theatre's Now from its members (countrynow.theatre_now), for the contract
    except Exception as e:      # noqa: BLE001
        print("country pages: Now skipped:", str(e)[:200])
    try:   # theatres that run themselves (theatrelife.py): confirmed, opened, closed and given parties by written rules
        import theatrelife as TL
        repo_name = repo or os.environ.get("GITHUB_REPOSITORY", "khourix/warwatch")
        def parties_links():
            ev, named, to3 = TL.ucdp_events(manifests, repo_name, get), _ucdp_iso3(rows), {r["iso2"]: r["iso3"] for r in rows}
            near = {r["iso3"]: {to3[n] for n in r["neighbours"].split() if n in to3} for r in rows}
            return TL.party_states(ev, named, today), TL.country_links(ev, named, near, today)
        parties = None if demo or manifests is None else parties_links
        ch = TL.update(today, {c["id"].upper(): c.get("sees") for c in index}, {i: n.get("counts") for i, n in nows.items()},
                       rows, parties_fn=parties, demo=demo)
        print("theatres by rule:", "; ".join(f"{c['theatre']} {c['change']}" for c in ch) or "no change")
        if ch and not demo:
            tm = contract._theatre_map()
    except Exception as e:      # noqa: BLE001
        print("theatres by rule skipped:", str(e)[:200])
    for c in index:
        if c["id"].upper() in nows:
            c["now"] = nows[c["id"].upper()]["tier"]
        if tripwires and any(r.get("on") is not None for r in tripwires.get(("country", c["id"])) or []):
            # tripwires on (KESTREL_SPEC.md 5.3); absent where the country watches none of them
            c["tw"] = sum(1 for r in tripwires[("country", c["id"])] if r.get("on"))
    for cid, body in pages.items():
        cn = nows.get(body["iso3"])
        extras = contract.country_extras(body, sees_of.get(cid), today, generated, tm, sorted(in_country.get(body["iso2"], []), key=lambda x: x["name"]),
                                         (readings or {}).get(body["iso3"]), CN.public(cn) if cn else None,
                                         None if tripwires is None else tripwires.get(("country", cid), []))
        extras.update(countryacled.last_months((into or {}).get("attack_months"), [body["iso3"]], contract.PLACE_MONTHS))
        files[f"country/{cid}.json"] = contract.country_file(generated, body, info, extras)
    if readings and any(r.get("days") for r in readings.values()):   # Signals by country: the grid, the build-up and the list
        files["signals/countries.json"] = contract.country_signals(generated, list(pages.values()), readings)
    root = os.path.join(out_dir, "data", "v1")
    for rel, obj in files.items():
        bad = contract.validate(obj)
        if bad:
            raise ValueError(f"{rel}: {bad[:3]}")
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)
    if into is not None:
        into["alert_feed"] = alert_feed(marks, pages)
        into["country_index"] = index      # for places.json (contract.places), written after this
        # for the site files and the theatres' members (contract.site, contract.theatre_places): each site's country, and the
        # place replay's rows (None when it did not run)
        by2 = {r["iso2"]: r for r in rows}
        into["site_country"] = {sid: {"kind": "country", "id": by2[i2]["iso3"].lower(), "name": by2[i2]["name"]}
                                for sid, i2 in at.items() if i2 in by2}
        into["tells_rows"] = tripwires
    return len(files)
