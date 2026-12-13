#!/usr/bin/env python3
"""Per-country daily signals from the lake's whole-world files (December 2026; docs/PER_COUNTRY.md, phase 1).

Each day the lake stores yesterday's whole-world files: GDELT events by country, VIIRS fire detections on a 0.25 degree grid
from two satellites, GPSJam aircraft per H3 cell, and OONI measurements by country and test. This module turns each file into
one value per country and day and appends them to history/country/<metric>.csv (day,iso2,value,stamp), append-only like the
theatre series, so every country builds its own record from the day the lake began. stamp is when the lake stored the file:
the lake can store a day twice (an early, partial file, then the full one), and the later file's rows replace the earlier
ones for that day. history/country/read.csv lists each lake file read (asset,source,day), so a file is read once, and a day
with no row for a country reads as 0 for a count: the file was read and held nothing there. Country pages read the last
DAYS days.

    python3 warwatch/countrysignals.py update     # read the lake files not read yet (run.py does this on each build)
"""
import csv
import datetime as dt
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import store  # noqa: E402

DAYS = 90            # kept on a country page
SPARK = 30           # drawn as its line
USUAL_MIN = 14       # days kept before a usual is given
LOOKBACK = 14        # days of lake files each update looks at for ones not read yet
MIN_AIRCRAFT = 20    # GPSJam's own floor for a share of aircraft with bad GPS
MIN_WEB = 50         # web tests before an interference share is given

# id: (lake sources, label, unit, kind, what it is, credit, link). kind "count" reads a missing row on a read day as 0;
# "share" reads it as no value (too few to give one).
METRICS = {
    "news_events": (("gdelt",), "News events", "events", "count",
                    "Events of every kind GDELT coded in the country's news that day: how much news WarWatch can read",
                    "GDELT", "https://www.gdeltproject.org/"),
    "news_conflict": (("gdelt",), "Material conflict in the news", "events", "count",
                      "Events GDELT codes as material conflict (quad class 4): assaults, fighting, mass violence",
                      "GDELT", "https://www.gdeltproject.org/"),
    "news_preforce": (("gdelt",), "Threats and shows of force", "events", "count",
                      "Threats and ultimatums (CAMEO 13) and military posture (CAMEO 15): the pair that comes before force",
                      "GDELT", "https://www.gdeltproject.org/"),
    "fires": (("firms_n20", "firms_n21"), "Fire detections", "detections", "count",
              "VIIRS hot spots on land, the mean of the NOAA-20 and NOAA-21 passes; cloud can hide a fire",
              "NASA FIRMS", "https://firms.modaps.eosdis.nasa.gov/map/"),
    "air_aircraft": (("gpsjam",), "Aircraft heard", "aircraft reports", "count",
                     "Aircraft that ADS-B receivers heard over the country, counted once per map cell they crossed",
                     "GPSJam", "https://gpsjam.org/"),
    "air_badgps": (("gpsjam",), "Aircraft with bad GPS", "percent", "share",
                   f"Share of those aircraft reporting degraded navigation, a sign of jamming; given from {MIN_AIRCRAFT} aircraft",
                   "GPSJam", "https://gpsjam.org/"),
    "net_tests": (("ooni",), "Internet tests", "tests", "count",
                  "Network measurements OONI's volunteers ran in the country that day: how well its internet is watched",
                  "OONI", "https://explorer.ooni.org/"),
    "net_blocked": (("ooni",), "Web tests interfered with", "percent", "share",
                    f"Share of OONI's web tests that met interference, a sign of blocking; given from {MIN_WEB} tests",
                    "OONI", "https://explorer.ooni.org/"),
}
SOURCES = ("gdelt", "firms_n20", "firms_n21", "gpsjam", "ooni")
FIRES = {"firms_n20": "fires_n20", "firms_n21": "fires_n21"}   # stored per satellite; the page shows their mean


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


def derive(source, payload, fips, locate, centre=None):
    """-> (day, {metric: {iso2: value}}) for one lake file."""
    day = payload.get("day")
    if source == "gdelt":
        return day, from_gdelt(payload, fips)
    if source in FIRES:
        return day, from_firms(payload, locate, FIRES[source])
    if source == "gpsjam":
        return day, from_gpsjam(payload, locate, centre)
    if source == "ooni":
        return day, from_ooni(payload)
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


# ---- the files -------------------------------------------------------------------------------------------------

def _read_log(base):
    p = os.path.join(base, "read.csv")
    if not os.path.exists(p):
        return {}
    with open(p, newline="") as f:
        return {r[0]: (r[1], r[2]) for r in csv.reader(f) if len(r) == 3}


def append(base, asset, source, day, values, stamp):
    """Write one lake file's values, stamped with when the lake stored it, then log the file as read. Two builds that race
    write the same rows twice, which load() reads once."""
    os.makedirs(base, exist_ok=True)
    for metric, by in values.items():
        with open(os.path.join(base, metric + ".csv"), "a", newline="") as f:
            w = csv.writer(f)
            for iso in sorted(by):
                w.writerow([day, iso, f"{by[iso]:g}", stamp])
    with open(os.path.join(base, "read.csv"), "a", newline="") as f:
        csv.writer(f).writerow([asset, source, day])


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
    centre = None
    if any(r["source"] == "gpsjam" for r in todo):
        try:
            import h3
            centre = getattr(h3, "cell_to_latlng", None) or h3.h3_to_geo
        except ImportError:   # the build installs h3; without it GPSJam waits for a run that has it
            todo = [r for r in todo if r["source"] != "gpsjam"]
    n = 0
    for r in sorted(todo, key=lambda r: r["stored_at"]):
        try:
            day, values = derive(r["source"], D.fetch(r, repo, get or D._get), fips, locate, centre)
        except Exception as e:   # one bad file must not stop the rest; it is tried again next build
            print("country signals:", r["asset"], "skipped:", str(e)[:120])
            continue
        if day:
            append(base, r["asset"], r["source"], day, values, r["stored_at"])
            n += 1
    return n


def load(base=None, now=None, days=DAYS):
    """-> ({metric: {iso2: {day: value}}}, {source: sorted days read}) for the last `days` days."""
    base = base or root()
    now = now or dt.datetime.now(dt.timezone.utc)
    cut = (now - dt.timedelta(days=days)).strftime("%Y-%m-%d")
    read = {}
    for _, (src, day) in _read_log(base).items():
        if day >= cut:
            read.setdefault(src, set()).add(day)
    vals = {}
    names = set(METRICS) - {"fires"} | set(FIRES.values())
    for m in names:
        p = os.path.join(base, m + ".csv")
        if not os.path.exists(p):
            continue
        rows, last = [], {}
        with open(p, newline="") as f:
            for r in csv.reader(f):
                if len(r) == 4 and r[0] >= cut:
                    rows.append(r)
                    last[r[0]] = max(last.get(r[0], ""), r[3])
        by = vals.setdefault(m, {})
        for d, iso, v, stamp in rows:   # a day's newest file only
            if stamp == last[d]:
                by.setdefault(iso, {})[d] = float(v)
    return vals, {s: sorted(d) for s, d in read.items()}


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


def block(vals, read, iso):
    """The country page's signals: each metric's latest value and day, its last SPARK days, and its usual (the median of the
    days kept before the latest) once USUAL_MIN days are kept."""
    out = []
    for m, (srcs, label, unit, kind, says, credit, url) in METRICS.items():
        pts = series(vals, read, m, iso)
        latest = pts[-1] if pts else None
        before = [v for _, v in pts[:-1]]
        out.append({"id": m, "label": label, "unit": unit, "says": says, "source": credit, "url": url,
                    "points": [[d, v] for d, v in pts[-SPARK:]], "day": latest[0] if latest else None,
                    "latest": latest[1] if latest else None, "kept": len(pts),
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
    vals = {m: {} for m in set(METRICS) - {"fires"} | set(FIRES.values())}
    for iso, k in (("CD", 1.0), ("IR", 3.0)):
        for i, d in enumerate(days):
            for m, v in (("news_events", 400 * k + 10 * i), ("news_conflict", 20 * k + i), ("news_preforce", 5 * k + (i % 4)),
                         ("fires_n20", 300 / k + 5 * i), ("fires_n21", 280 / k + 5 * i), ("air_aircraft", 900 * k),
                         ("air_badgps", 2.0 * k), ("net_tests", 600 * k), ("net_blocked", 4.0 * k)):
                vals[m].setdefault(iso, {})[d] = v
    return vals, {s: days for s in SOURCES}


if __name__ == "__main__":
    if sys.argv[1:] == ["update"]:
        import countries as K
        import countrydata as D
        import geo
        import lake
        rows = K.load()
        print("country signals:", update(lake._manifests(), os.environ.get("GITHUB_REPOSITORY", "khourix/warwatch"), rows,
                                         D.shapes(geo.load(), rows)), "lake files read")
    else:
        print(__doc__)
