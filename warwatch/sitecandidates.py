#!/usr/bin/env python3
"""Candidate sites for the watch list: military, energy, transport and nuclear sites in every country, from open lists
(docs/SITES.md; docs/PER_COUNTRY.md phase 4). Standard library only.

    python3 warwatch/sitecandidates.py build     -> warwatch/data/site_candidates.csv

Every candidate starts in tier 3, "listed": no imagery, watched only through the whole-world files (fire, NO2, news,
NOTAMs, jamming). Tiers 1 and 2 grow from this list in steps in phase 5. The sites of data/bases.json are tier 1 already,
so a military candidate within BASE_KM of one is left out.

Sources, each read on its own (one that fails keeps its rows from the last list, so a dead service costs nothing):
  wikidata  air bases, naval bases and other military bases; nuclear power plants; dams DAM_M metres or higher (CC0).
            Asked through QLever's Wikidata endpoint, with Wikidata's own query service as the fallback when QLever
            fails or answers no rows. The three questions are sources of their own.
  wri       power plants of WRI_MW or more, and every nuclear plant, from WRI's Global Power Plant Database (CC BY 4.0).
  wpi       large and medium harbours in NGA's World Port Index (public domain).
  osm, gem  named refineries, oil and gas works and ports already in data/fire_sites.csv, which fireref.yml builds from
            OpenStreetMap (ODbL) and Global Energy Monitor (CC BY 4.0) for the seven fire boxes.

SITES.md named OpenStreetMap for military sites. A whole-world OpenStreetMap read means every Geofabrik extract, and
fireref.yml's seven boxes alone ran past the runner's 300-minute limit, so Wikidata's bases come first; OpenStreetMap's
stay in fire_sites.csv for the boxes.

Each site gets the country it stands in from the map (countrydata.country_at; for a point the map puts at sea, the
nearest country within SHORE_KM), with SITES.md's rule for Crimea (Ukraine, operated by Russia), and the source's own
country when the map gives none. `operator` is the countries that use the site: the site's country, or for a Wikidata
base the countries of its operators when Wikidata names them. Two candidates of one category within NEAR_KM are one
site, kept from the source listed first above. `added` is the day a site first came into the list and stays as it was.
"""
import argparse
import csv
import datetime as dt
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DATA = os.path.join(HERE, "data")
OUT = os.path.join(DATA, "site_candidates.csv")
BASES = os.path.join(DATA, "bases.json")
FIRE_SITES = os.path.join(DATA, "fire_sites.csv")
COLS = ["id", "name", "lat", "lon", "iso3", "operator", "category", "kind", "tier", "src", "added"]
HEADER = ("# Contains data from Wikidata (CC0), WRI's Global Power Plant Database and Global Energy Monitor (CC BY 4.0), "
          "NGA's World Port Index (public domain) and OpenStreetMap contributors (ODbL)\n")
UA = "warwatch/1.0 (https://github.com/khourix/warwatch)"
ENDPOINTS = ("https://qlever.dev/api/wikidata", "https://query.wikidata.org/sparql")
WRI = "https://raw.githubusercontent.com/wri/global-power-plant-database/master/output_database/global_power_plant_database.csv"
WPI = "https://msi.nga.mil/api/publications/download?type=view&key=16920959/SFH00000/UpdatedPub150.csv"
SOURCES = ("wikidata", "wri", "wpi", "osm", "gem")   # the first of two near sites is kept
TIER = 3
WRI_MW = 1000         # a power plant this large or larger is a candidate (every nuclear plant is)
DAM_M = 100           # a dam this high or higher, in metres
NEAR_KM = 1.5         # two candidates of one category closer than this are one site
BASE_KM = 3.0         # a military candidate this near a site of bases.json is that site
SHORE_KM = 25         # a point the map puts at sea counts for the nearest country within this
CRIMEA = (44.3, 46.3, 32.4, 36.62)   # lat, lat, lon, lon: the map draws Crimea inside Russia (SITES.md: Ukraine, operated by Russia)

PREFIX = """PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX p: <http://www.wikidata.org/prop/>
PREFIX psv: <http://www.wikidata.org/prop/statement/value/>
PREFIX ps: <http://www.wikidata.org/prop/statement/>
PREFIX pq: <http://www.wikidata.org/prop/qualifier/>
PREFIX wikibase: <http://wikiba.se/ontology#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX schema: <http://schema.org/>
"""
# Not closed: no date it was dissolved, closed or retired. The state of use (P5817) and, for bases, an end date on the
# class statement come back as columns and are judged in from_wikidata: filtering them inside the query made it run past
# the job's time on 18 Dec 2026. Loring Air Force Base, closed in 1994, has none of the three dates, only a state of use.
# A name in English, else in Wikidata's all-languages label ("mul"), else in one of these, the first found: about 300
# bases (83 in Taiwan, 35 in South Korea) had no English label on 18 Dec 2026. One variable per language keeps one row.
NAME_LANGS = ("mul", "zh", "ko", "ja", "fr", "pl", "cs", "nb", "pt", "es", "de", "ru", "uk", "tr", "ar", "fa", "he")
NAMES = "".join(f'  OPTIONAL {{ ?item rdfs:label ?name_{x} FILTER(LANG(?name_{x}) = "{x}") }}\n' for x in NAME_LANGS)
NAME_VARS = " ".join(f"?name_{x}" for x in NAME_LANGS)
OPEN = """  FILTER NOT EXISTS { ?item wdt:P576 ?gone }
  FILTER NOT EXISTS { ?item wdt:P3999 ?closed }
  FILTER NOT EXISTS { ?item wdt:P730 ?retired }
  OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") }
""" + NAMES + """  OPTIONAL { ?item wdt:P17 ?country . ?country wdt:P298 ?iso3 }
  OPTIONAL { ?item wdt:P5817 ?use . ?use rdfs:label ?useLabel FILTER(LANG(?useLabel) = "en") }
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
"""
# Bases: items whose class is airbase (Q695850), naval air station (Q6981985) or military base (Q245016), or a subclass of
# one whose English name says air base, naval base, missile base and the like (not forts, barracks or ranges), by a
# statement with no end date (Clark Air Base is an air base until 1991) that is not deprecated.
MILITARY_Q = PREFIX + """SELECT ?item ?label ?coord ?iso3 ?opIso3 ?clsLabel ?useLabel ?desc ?until ?rank """ + NAME_VARS + """ WHERE {
  VALUES ?root { wd:Q695850 wd:Q6981985 wd:Q245016 }
  ?cls wdt:P279* ?root .
  ?cls rdfs:label ?clsLabel FILTER(LANG(?clsLabel) = "en")
  FILTER(REGEX(?clsLabel, "air ?base|air station|airfield|naval base|navy base|naval station|military base|missile", "i"))
  FILTER(!REGEX(?clsLabel, "former|historic|abandoned|disused|closed", "i"))
  ?item p:P31 ?st ; wdt:P625 ?coord .
  ?st ps:P31 ?cls .
  OPTIONAL { ?st pq:P582 ?until }
  OPTIONAL { ?st wikibase:rank ?rank }
""" + OPEN + """  OPTIONAL { ?item wdt:P137 ?op . ?op wdt:P17 ?opc . ?opc wdt:P298 ?opIso3 }
}"""
NUCLEAR_Q = PREFIX + """SELECT ?item ?label ?coord ?iso3 ?useLabel ?desc """ + NAME_VARS + """ WHERE {
  ?item wdt:P31/wdt:P279* wd:Q134447 ; wdt:P625 ?coord .
""" + OPEN + "}"
DAMS_Q = PREFIX + """SELECT ?item ?label ?coord ?iso3 ?useLabel ?desc """ + NAME_VARS + """ WHERE {
  ?item wdt:P31/wdt:P279* wd:Q12323 ; wdt:P625 ?coord ; p:P2048/psv:P2048 ?hv .
  ?hv wikibase:quantityAmount ?h ; wikibase:quantityUnit wd:Q11573 .
  FILTER(?h >= """ + str(DAM_M) + """)
""" + OPEN + "}"

log = print


def _get(url, data=None, headers=None, timeout=300, tries=3):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404):   # refused or wrong, not busy: asking again will not help
                break
        except Exception as e:   # timeouts, cut connections
            last = e
        time.sleep(10 * (k + 1))
    raise RuntimeError(f"{str(last)[:160]} @ {url[:80]}")


def sparql(query, get=_get, endpoints=ENDPOINTS):
    """SELECT results as [{var: value}], from the first endpoint that answers with rows. An empty answer goes on to the next
    endpoint too: on 18 Dec 2026 QLever answered the bases query with no rows."""
    errors = []
    for url in endpoints:
        host = urllib.parse.urlparse(url).hostname
        try:
            body = get(url, data=urllib.parse.urlencode({"query": query}).encode(),
                       headers={"Accept": "application/sparql-results+json", "Content-Type": "application/x-www-form-urlencoded"})
            rows = [{v: b[v]["value"] for v in b} for b in json.loads(body)["results"]["bindings"]]
        except Exception as e:
            errors.append(f"{host}: {str(e)[:120]}")
            continue
        if rows:
            log(f"  {host}: {len(rows)} rows")
            return rows
        errors.append(f"{host}: no rows")
    raise RuntimeError("; ".join(errors))


def point(wkt):
    """'Point(lon lat)' -> (lat, lon), any case (QLever writes POINT); None for another globe ('<...Q405> Point(...)' is the
    Moon; Earth is Q2) or a bad value."""
    wkt = (wkt or "").strip()
    globe = re.match(r"<[^>]*?(Q\d+)>", wkt)
    if globe and globe.group(1) != "Q2":
        return None
    m = re.search(r"(?i)point\s*\(\s*(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s*\)", wkt)
    if not m:
        return None
    lon, lat = float(m.group(1)), float(m.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None
    return lat, lon


def military_kind(text):
    t = (text or "").lower()
    if re.search(r"air ?base|air station|airfield|air force", t):
        return "air"
    if re.search(r"naval|navy", t):
        return "naval"
    if "missile" in t:
        return "missile"
    return "base"


CLOSED_USE = re.compile(r"clos|abandon|disused|demolish|decommission|destroy|ruin|former|inactive|mothball|planned|proposed|cancel", re.I)
# Many closed bases carry none of Wikidata's closing marks, only a description that starts "former ..." (Loring Air Force
# Base). Only the first word counts: "air base of Ukraine's air force, a former Soviet base" is open.
CLOSED_DESC = re.compile(r"\s*(former|closed|abandoned|decommissioned|disused|defunct|demolished|historic|historical|cancelled|proposed|planned)\b", re.I)


def from_wikidata(rows, category, kind):
    """Query rows (one per item, class statement, country, operator and state of use) -> one site per item. `kind` is a
    string or a function of the class label. An item whose state of use says closed, disused, planned and the like, or
    whose English description starts with such a word, is left out; a row whose class statement has an end date (Clark Air Base was an air base until 1991) or is deprecated
    does not count, so an item comes in only through a class it still has."""
    closed = {r["item"] for r in rows if CLOSED_USE.search(r.get("useLabel") or "") or CLOSED_DESC.match(r.get("desc") or "")}
    by = {}
    for r in rows:
        if r.get("item") in closed or r.get("until") or (r.get("rank") or "").endswith("DeprecatedRank"):
            continue
        qid = (r.get("item") or "").strip("<> ").rsplit("/", 1)[-1]
        if not re.fullmatch(r"Q\d+", qid):
            continue
        s = by.get(qid)
        if s is None:
            at = point(r.get("coord"))
            if at is None:
                continue
            name = r.get("label") or next((r[f"name_{x}"] for x in NAME_LANGS if r.get(f"name_{x}")), "")
            s = by[qid] = {"id": "wd:" + qid, "name": name[:80], "lat": at[0], "lon": at[1],
                           "category": category, "kind": kind(r.get("clsLabel")) if callable(kind) else kind,
                           "src": "wikidata", "countries": set(), "operators": set()}
        if r.get("iso3"):
            s["countries"].add(r["iso3"])
        if r.get("opIso3"):
            s["operators"].add(r["opIso3"])
        if callable(kind) and s["kind"] == "base":   # an item in several classes takes the most telling one
            s["kind"] = kind(r.get("clsLabel"))
    if callable(kind):   # still a plain base: its name may say more ("Naval Base San Diego")
        for s in by.values():
            if s["kind"] == "base":
                s["kind"] = kind(s["name"])
    return list(by.values())


WIKIDATA = {"military": (MILITARY_Q, military_kind), "nuclear": (NUCLEAR_Q, "nuclear"), "dam": (DAMS_Q, "dam")}


def wikidata_sites(what, get=_get):
    """One of WIKIDATA's three questions; each is a source of its own, so one that fails keeps only its own rows."""
    q, kind = WIKIDATA[what]
    rows = sparql(q, get)
    got = from_wikidata(rows, "other" if what == "dam" else what, kind)
    if rows and not got:   # an answer this reader cannot read: show its first row (public data) so the fix is plain
        log(f"  wikidata {what}: {len(rows)} rows but no site read; first row: {json.dumps(rows[0])[:300]}")
    return got


def from_wri(text, mw=WRI_MW):
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        try:
            lat, lon, cap = float(r["latitude"]), float(r["longitude"]), float(r.get("capacity_mw") or 0)
        except (ValueError, KeyError):
            continue
        nuclear = r.get("primary_fuel") == "Nuclear"
        if cap < mw and not nuclear:
            continue
        out.append({"id": f"wri:{r['gppd_idnr']}", "name": r.get("name", "")[:80], "lat": lat, "lon": lon,
                    "category": "nuclear" if nuclear else "energy", "kind": "nuclear" if nuclear else "power", "src": "wri",
                    "countries": {r["country"]} if r.get("country") else set(), "operators": set()})
    return out


def wri_sites(get=_get):
    return from_wri(get(WRI).decode("utf-8", "replace"))


def _col(head, *names):
    """Index of the first column whose name holds every word of one of `names`, case and punctuation aside."""
    norm = [re.sub(r"[^a-z0-9]+", " ", h.lower()).strip() for h in head]
    for name in names:
        words = name.split()
        for i, h in enumerate(norm):
            if all(w in h.split() for w in words):
                return i
    return None


def from_wpi(text):
    """Large and medium harbours. The columns are found by name, so a reordered file still reads; a file with none of them
    raises, so the last list's ports are kept."""
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    if not rows:
        raise RuntimeError("empty World Port Index file")
    head = rows[0]
    num, name = _col(head, "world port index number", "index number"), _col(head, "main port name", "port name")
    lat, lon, size = _col(head, "latitude"), _col(head, "longitude"), _col(head, "harbor size", "harbour size")
    if None in (lat, lon, size, name):
        raise RuntimeError(f"World Port Index columns not found in {head[:12]}")
    out = []
    for k, r in enumerate(rows[1:]):
        cell = lambda c: r[c].strip() if c is not None and c < len(r) else ""
        if cell(size)[:1].upper() not in ("L", "M"):   # Large, Medium (or L, M); Small and Very Small are left out
            continue
        try:
            la, lo = float(cell(lat)), float(cell(lon))
        except ValueError:
            continue
        out.append({"id": f"wpi:{cell(num) or k}", "name": cell(name)[:80].title(), "lat": la, "lon": lo,
                    "category": "transport", "kind": "port", "src": "wpi", "countries": set(), "operators": set()})
    if not out:
        raise RuntimeError("no large or medium harbours read from the World Port Index")
    return out


def wpi_sites(get=_get):
    return from_wpi(get(WPI).decode("utf-8", "replace"))


FIRE_KINDS = {"oilgas": ("energy", "oilgas"), "port": ("transport", "port")}


def fire_list_sites(path=FIRE_SITES):
    """Named refineries, oil and gas works and ports in fire_sites.csv, by their source there (osm or gem)."""
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(l for l in f if not l.startswith("#")):
            if r["kind"] not in FIRE_KINDS or not r["name"].strip() or r["src"] not in ("osm", "gem"):
                continue
            category, kind = FIRE_KINDS[r["kind"]]
            out.append({"id": r["id"], "name": r["name"][:80], "lat": float(r["lat"]), "lon": float(r["lon"]),
                        "category": category, "kind": kind, "src": r["src"], "countries": set(), "operators": set()})
    return out


def km(a_lat, a_lon, b_lat, b_lon):
    c = math.cos(math.radians((a_lat + b_lat) / 2))
    return math.hypot((a_lon - b_lon) * c * 111.2, (a_lat - b_lat) * 111.2)


def merge(sites, bases=(), near_km=NEAR_KM, base_km=BASE_KM):
    """Sites in source order; one within near_km of a site already kept in its category is that site, and a military one
    within base_km of a base is that base. A grid of cells about 5 km across keeps the search to neighbours."""
    cell = 0.05
    key = lambda lat, lon: (int(math.floor(lat / cell)), int(math.floor(lon / cell)))
    kept, grid = [], {}

    def near(cat, lat, lon, r):
        n = int(math.ceil(r / (111.2 * cell * max(0.1, math.cos(math.radians(lat))))))
        i, j = key(lat, lon)
        for di in range(-n, n + 1):
            for dj in range(-n, n + 1):
                for s in grid.get((cat, i + di, j + dj), ()):
                    if km(lat, lon, s["lat"], s["lon"]) < r:
                        return True
        return False

    for b in bases:
        grid.setdefault(("base",) + key(b["lat"], b["lon"]), []).append(b)
    order = {s: k for k, s in enumerate(SOURCES)}
    for s in sorted(sites, key=lambda s: order.get(s["src"], len(SOURCES))):   # stable: each source's own order is kept
        if near(s["category"], s["lat"], s["lon"], near_km) or (s["category"] == "military" and near("base", s["lat"], s["lon"], base_km)):
            continue
        grid.setdefault((s["category"],) + key(s["lat"], s["lon"]), []).append(s)
        kept.append(s)
    return kept


def in_crimea(lat, lon):
    return CRIMEA[0] <= lat <= CRIMEA[1] and CRIMEA[2] <= lon <= CRIMEA[3]


def place(sites, rows, rings, shore_km=SHORE_KM):
    """Sets iso3 and operator on each site (see the module's docstring)."""
    import countrydata as D
    iso3 = {r["iso2"]: r["iso3"] for r in rows}
    for s in sites:
        lat, lon = s["lat"], s["lon"]
        two = D.country_at(lon, lat, rows, rings) or D.nearest_shore(lon, lat, rows, rings, shore_km)
        code = iso3.get(two, "") if two else ""
        ops = set(s.get("operators") or ())
        if code == "RUS" and in_crimea(lat, lon):
            code = "UKR"
            ops = {"RUS"}
        if not code and len(s.get("countries") or ()) == 1:
            code = next(iter(s["countries"]))
        s["iso3"] = code
        s["operator"] = " ".join(sorted(ops or ({code} if code else set())))
    return sites


def read(path=OUT):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(l for l in f if not l.startswith("#")))


def write(sites, path=OUT):
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        f.write(HEADER)
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLS)
        for s in sorted(sites, key=lambda s: (s["iso3"] or "~", s["category"], s["kind"], s["name"], s["id"])):
            w.writerow([s["id"], s["name"].replace("\n", " "), f"{float(s['lat']):.5f}", f"{float(s['lon']):.5f}", s["iso3"],
                        s["operator"], s["category"], s["kind"], s["tier"], s["src"], s["added"]])
    os.replace(tmp, path)


def build(rows, rings, fetchers=None, today=None, path=OUT, bases_path=BASES):
    """Reads every source, merges, places and writes the list. A source that fails or gives nothing keeps its rows from
    the last list. -> (sites written, {source: count or 'kept N'})."""
    today = (today or dt.date.today()).isoformat()
    fetchers = fetchers or dict({f"wikidata {w}": (lambda w=w: wikidata_sites(w)) for w in WIKIDATA},
                                wri=wri_sites, wpi=wpi_sites,
                                osm=lambda: [s for s in fire_list_sites() if s["src"] == "osm"],
                                gem=lambda: [s for s in fire_list_sites() if s["src"] == "gem"])
    old = read(path)
    added = {r["id"]: r["added"] for r in old}
    with open(bases_path, encoding="utf-8") as f:
        bases = [{"lat": float(b["lat"]), "lon": float(b["lon"])} for b in json.load(f)]
    fresh, keep, report = [], [], {}
    for name, fetch in fetchers.items():   # "wikidata nuclear" is source wikidata, its rows of kind nuclear
        src, _, kind = name.partition(" ")
        try:
            got = fetch()
            if not got:
                raise RuntimeError("nothing read")
            fresh += got
            report[name] = len(got)
        except Exception as e:
            was = [r for r in old if r["src"] == src and (not kind or r["kind"] == kind or (kind == "military" and r["category"] == "military"))]
            keep += was
            report[name] = f"failed, kept {len(was)}: {str(e)[:200]}"
    sites = place(merge(fresh, bases), rows, rings)
    for s in sites:
        s["tier"], s["added"] = TIER, added.get(s["id"], today)
    ids = {s["id"] for s in sites}
    sites += [dict(r, lat=float(r["lat"]), lon=float(r["lon"])) for r in keep if r["id"] not in ids]
    write(sites, path)
    return sites, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=["build"])
    ap.parse_args(argv)
    import countries as K
    import countrydata as D
    import geo
    rows = K.load()
    sites, report = build(rows, D.shapes(geo.load(), rows))
    for src, n in report.items():
        log(f"{src}: {n}")
    by = {}
    for s in sites:
        by[(s["category"], s["kind"])] = by.get((s["category"], s["kind"]), 0) + 1
    log("written:", len(sites), "sites;", ", ".join(f"{c}/{k} {n}" for (c, k), n in sorted(by.items())))
    countries = {}
    for s in sites:
        countries[s["iso3"]] = countries.get(s["iso3"], 0) + 1
    log("countries:", len([c for c in countries if c]), "; no country:", countries.get("", 0),
        "; most:", ", ".join(f"{c} {n}" for c, n in sorted(countries.items(), key=lambda x: -x[1])[:12] if c))
    if all(isinstance(n, str) for n in report.values()):
        sys.exit("every source failed; the last list was kept")


if __name__ == "__main__":
    main()
