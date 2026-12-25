#!/usr/bin/env python3
"""Dated snapshots of public feeds that keep no history of their own, stored under GitHub, so a later study can read what was
known on the day and not what the source says now (global monitoring plan, phase 0: collect before the build).

    python3 kestrel/lake.py collect due             # every group whose last slot has passed with no try since (lake.yml)
    python3 kestrel/lake.py collect fast            # disaster alerts, quakes, internet outages (slots every 3 hours, at :37)
    python3 kestrel/lake.py collect slow            # notices, travel advice, forecasts (slot daily at 06:07 UTC)
    python3 kestrel/lake.py collect daily           # yesterday's whole-world grids: fires, news events, jamming, blocking (12:17)
    python3 kestrel/lake.py collect all --dry-run   # fetch every source, report, store nothing (lake.yml on a pull request)
    python3 kestrel/lake.py status                  # one line per source, from lake/health.json
    python3 kestrel/lake.py check                   # fails when a source is down or stale (freshness.yml)

GitHub fires this repo's crons hours late or not at all, so lake.yml does not rely on them: the kestrel.yml chain, which runs
every 30 minutes, starts lake.yml, and `collect due` fetches only the groups whose slot has passed since their last try.

Each snapshot is compact JSON with sorted keys, gzipped, named <source>-<UTC stamp>.json.gz, and uploaded as an asset of the
GitHub release lake-<source>-<YYYY-MM>: a prerelease that is never marked latest. A stored file is never replaced. A snapshot
whose content matches the last one stored is not uploaded again. lake/manifest-<YYYY>.csv lists every stored file with its
release, rows, sizes and sha256, so the asset name and the hash prove which copy a study read.

lake/health.json keeps, per source, the last try, the last success, the last stored snapshot and a state:
ok, empty (answered with fewer rows than the source ever has), down (failed), nokey (its key is not set). A failed or empty
answer is never stored as a snapshot, so a dead feed is never read as a quiet world. Triage downstream runs on its own; this
file is how it knows which inputs it can trust.

Sources (every one free and public):
  gdacs      GDACS alerts, every hazard type: all levels for 7 days and Orange or Red for 90 days, alert levels as issued.
  usgs       USGS quakes of magnitude 4.5 and up in the last day, and the significant ones of the week, with the PAGER level.
  ioda       IODA internet outage events (country, region and network) in the last 48 hours.
  radar      Cloudflare Radar outage annotations and traffic anomalies in the last 7 days (needs CLOUDFLARE_API_TOKEN).
  who_don    WHO Disease Outbreak News, the newest 50, with each notice's last edit.
  travel_us  US State Department travel advisories, every country.
  travel_uk  UK FCDO travel advice, every country: alert status, the latest change note and the time of every change.
  travel_ca  Canada's travel advice, every country.
  travel_de  Germany's Federal Foreign Office travel warnings, every country.
  hdx_signals  OCHA's HDX Signals: automated alerts when food, conflict, displacement or price data turn sharply worse.
  views      VIEWS (Uppsala and PRIO) conflict fatality forecasts by country and month, the current run.
  ucdp_candidate  The newest monthly UCDP candidate release, as first published (needs UCDP_TOKEN).
  reliefweb  ReliefWeb's newest disasters and reports (needs an approved RELIEFWEB_APPNAME).
  firms_n20, firms_n21  Yesterday's VIIRS fire detections on NOAA-20 and NOAA-21, counted on a 0.25 degree world grid, and each
             detection that is not low confidence, for the map's fire layer (needs FIRMS_MAP_KEY). Two satellites, never one:
             each is its own source with its own health.
  gdelt      Yesterday's GDELT 1.0 events counted by country, first-level region, CAMEO root code and quad class.
  gdelt_tr   Yesterday's GDELT 2.0 translated events (news in 65 other languages), counted the same way.
  conflictforecast  conflictforecast.org's newest monthly forecasts for every country: conflict and violence onset, deaths.
  jwc        The Joint War Committee's current listed areas: the circular's reference, link and hash.
  portwatch  IMF PortWatch's daily port calls by country, the last five weeks (it posts a week at a time).
  dtm        IOM's Displacement Tracking Matrix: internally displaced people by country, three years of rounds (needs DTM_API_KEY).
  acled      ACLED's conflict events through HDX HAPI, summed by country, month and kind, the last 14 months (sums only: ACLED's
             rows are never copied).
  gpsjam     The whole-world GPSJam file two days back: aircraft with good and bad navigation per H3 cell.
  ooni       Yesterday's OONI measurements by country and test.
  entsoe     Yesterday's electricity load in every European country that reports it to ENTSO-E (needs ENTSOE_TOKEN).

Feeds that can be fetched later in full are kept here only as whole-world aggregates, so the global screen has the same
history everywhere; their raw rows stay with the source.
"""
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config as C  # noqa: E402
import sources as S  # noqa: E402

ROOT = os.path.join(os.path.dirname(HERE), "lake")
HEAD = ["stored_at", "source", "release", "asset", "rows", "json_bytes", "gz_bytes", "sha256"]
# each group's slot: (minutes after midnight UTC of the first slot, hours between slots); `collect due` fetches a group once its
# latest slot has passed with no try since
SLOTS = {"fast": (37, 3), "slow": (6 * 60 + 7, 24), "daily": (12 * 60 + 17, 24)}
STALE_H = {"fast": 18, "slow": 54, "daily": 54}   # GitHub fires crons late and sometimes not at all, so allow missed runs
SECRET_ENV = ("CLOUDFLARE_API_TOKEN", "FIRMS_MAP_KEY", "UCDP_TOKEN", "RELIEFWEB_APPNAME", "GITHUB_TOKEN", "ENTSOE_TOKEN", "DTM_API_KEY")
DOWN_AFTER = 3                       # consecutive failed tries before `check` fails


LIMIT_S = 300                            # one source's fetch, all its requests together
LIMIT = {"firms_n20": 420, "firms_n21": 420, "gdelt_tr": 600, "conflictforecast": 600, "portwatch": 900,
         "dtm": 600, "entsoe": 900, "acled": 600}


TooLong, bounded = S.TooLong, S.bounded   # a source that hangs is cut off (sources.py)


class NoKey(Exception):
    """The source needs a key that is not set. Reported, never counted as a failure."""


def scrub(text, extra=()):
    """An error message with every key value replaced, so health.json (public) never carries one."""
    text = str(text)
    for v in [os.environ.get(k, "") for k in SECRET_ENV] + list(extra):
        if v and len(v) >= 4:
            text = text.replace(v, "***")
    return text


def _key(name, given=None):
    v = given if given is not None else os.environ.get(name, "")
    if not v:
        raise NoKey(f"{name} is not set")
    return v


def fetch_bytes(url, retries=3, timeout=240, wait=10):
    """A binary download (S.get decodes text). The error names the host only."""
    err = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": C.USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:
            err = str(e)[:160]
        time.sleep(wait * (i + 1))
    raise RuntimeError(f"{err} @ {urllib.parse.urlsplit(url).netloc}")


# ---- fetchers: each takes (get, now) and returns (payload, rows) ----------------------------------------------------------
GDACS = ("https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=EQ;TC;FL;VO;DR;WF"
         "&alertlevel={}&fromDate={}&toDate={}&pagesize=100&pagenumber={}")
GDACS_DROP = ("htmldescription", "icon", "iconoverall")   # the plain description and the alert fields say the same


def _gdacs_pages(get, levels, a, b, pages=10):
    out = []
    for n in range(1, pages + 1):
        try:
            p = get(GDACS.format(levels, a, b, n), retries=2)
        except Exception:
            if n == 1:
                raise
            break   # a page past the end is not always an empty list
        feats = (p or {}).get("features") or []
        for f in feats:
            props = f.get("properties") or {}
            for k in GDACS_DROP:
                props.pop(k, None)
        out += feats
        if len(feats) < 100:
            break
    return out


def fetch_gdacs(get, now):
    d = now.date()
    recent = _gdacs_pages(get, "Green;Orange;Red", d - dt.timedelta(days=7), d)
    major = _gdacs_pages(get, "Orange;Red", d - dt.timedelta(days=90), d)
    ids = {((f.get("properties") or {}).get("eventtype"), (f.get("properties") or {}).get("eventid")) for f in recent + major}
    return {"all_levels_7d": recent, "orange_red_90d": major}, len(ids)


USGS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/{}.geojson"


def fetch_usgs(get, now):
    out = {}
    for k in ("4.5_day", "significant_week"):
        p = get(USGS.format(k), retries=2)
        meta = dict(p.get("metadata") or {})
        meta.pop("generated", None)   # changes every minute; leaving it in would store every copy
        out[k] = {"metadata": meta, "features": p.get("features") or []}
    return out, len({f.get("id") for v in out.values() for f in v["features"]})


IODA = "https://api.ioda.inetintel.cc.gatech.edu/v2/outages/events?"
IODA_LIMIT = 5000


def fetch_ioda(get, now):
    t = int(now.timestamp())
    a = t - 2 * 86400
    p = get(IODA + urllib.parse.urlencode({"from": a, "until": t, "limit": IODA_LIMIT}), retries=2)
    if p.get("error"):
        raise RuntimeError(f"IODA error: {str(p['error'])[:120]}")
    events = p.get("data") or []
    return {"from": a, "until": t, "limit": IODA_LIMIT, "truncated": len(events) >= IODA_LIMIT, "events": events}, len(events)


RADAR = "https://api.cloudflare.com/client/v4/radar/"


def fetch_radar(get, now, token=None):
    token = token if token is not None else os.environ.get("CLOUDFLARE_API_TOKEN", "")
    if not token:
        raise NoKey("CLOUDFLARE_API_TOKEN is not set")
    hdr = {"Authorization": "Bearer " + token}
    q = urllib.parse.urlencode({"dateRange": "7d", "limit": 500, "format": "json"})
    out, rows = {}, 0
    for key, path in (("outages", "annotations/outages"), ("anomalies", "traffic_anomalies")):
        p = get(f"{RADAR}{path}?{q}", headers=hdr, retries=2)
        if p.get("success") is False:
            raise RuntimeError(f"Radar {path}: {str(p.get('errors'))[:120]}")
        res = p.get("result") or {}
        out[key] = res
        rows += sum(len(v) for v in res.values() if isinstance(v, list))
    return out, rows


WHO = ("https://www.who.int/api/news/diseaseoutbreaknews?$top=50&$orderby=PublicationDateAndTime%20desc"
       "&$select=Id,DonId,UrlName,Title,PublicationDateAndTime,LastModified,Summary")


def fetch_who(get, now):
    items = (get(WHO, retries=2) or {}).get("value") or []
    return {"notices": items}, len(items)


STATE = "https://cadataapi.state.gov/api/TravelAdvisories"


def fetch_travel_us(get, now):
    items = get(STATE, retries=2)
    if not isinstance(items, list):
        raise RuntimeError("State Department feed is not a list")
    return {"advisories": items}, len(items)


FCDO = "https://www.gov.uk/api/content/foreign-travel-advice"


def fetch_travel_uk(get, now, sleep=time.sleep):
    """The index lists every country without its alert status, so each country page is read (about 230, once a day). Each
    page's change history goes in as the times of its changes, which the build's fcdo_* series count by day."""
    kids = ((get(FCDO, retries=2) or {}).get("links") or {}).get("children") or []
    out, failed = [], []
    for k in kids:
        bp = k.get("base_path") or ""
        if not bp.startswith("/foreign-travel-advice/"):
            continue
        try:
            p = get("https://www.gov.uk/api/content" + bp, retries=2, wait=3)
        except Exception:
            failed.append(bp)
            continue
        d = p.get("details") or {}
        out.append({"base_path": bp, "title": p.get("title"), "country": (k.get("details") or {}).get("country") or d.get("country"),
                    "alert_status": d.get("alert_status") or [], "change_description": d.get("change_description"),
                    "reviewed_at": d.get("reviewed_at"), "public_updated_at": p.get("public_updated_at"),
                    "updated_at": p.get("updated_at"),
                    # every published change's time, so the build counts updates a day from this file (catalog._fcdo)
                    "changes": [h.get("public_timestamp") for h in d.get("change_history") or [] if h.get("public_timestamp")]})
        sleep(0.1)
    if kids and len(failed) * 10 > len(kids):
        raise RuntimeError(f"{len(failed)} of {len(kids)} FCDO country pages failed")
    return {"countries": out, "failed": failed}, len(out)


CANADA = "https://data.international.gc.ca/travel-voyage/index-alpha-eng.json"


def fetch_travel_ca(get, now):
    p = get(CANADA, retries=2) or {}
    meta = dict(p.get("metadata") or {})
    meta.pop("generated", None)
    data = p.get("data") or {}
    return {"metadata": meta, "data": data}, len(data)


GERMANY = "https://www.auswaertiges-amt.de/opendata/travelwarning"


def fetch_travel_de(get, now):
    resp = (get(GERMANY, retries=2) or {}).get("response") or {}
    rows = sum(1 for v in resp.values() if isinstance(v, dict) and v.get("countryCode"))
    return {"response": resp}, rows



# ---- second wave (11 December 2026): grids and forecasts kept whole-world, and feeds that need a key -------------------
FIRMS_API = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{source}/world/1/{day}"
FIRMS_CELL = 0.25
FIRMS_FIELDS = ["lat", "lon", "points", "high_confidence", "night", "frp_sum", "frp_max"]
FIRMS_POINT_FIELDS = ["lat", "lon", "hhmm", "frp", "daynight", "bright_ti4"]


def firms_grid(text, day, cell=FIRMS_CELL):
    """FIRMS CSV -> (rows of FIRMS_FIELDS per grid cell with any detection on `day`, points counted).
    The cell is named by its south-west corner. Confidence 'h' or 'high' counts as high."""
    rd = csv.DictReader(io.StringIO(text))
    if not rd.fieldnames or "latitude" not in rd.fieldnames:
        raise RuntimeError(f"FIRMS answer is not CSV: {text[:80]!r}")
    by, n = {}, 0
    for r in rd:
        if r.get("acq_date") != day:
            continue
        try:
            lat, lon, frp = float(r["latitude"]), float(r["longitude"]), float(r.get("frp") or 0)
        except (TypeError, ValueError):
            continue
        k = (round((lat // cell) * cell, 2), round((lon // cell) * cell, 2))
        a = by.setdefault(k, [0, 0, 0, 0.0, 0.0])
        a[0] += 1
        a[1] += str(r.get("confidence", "")).lower() in ("h", "high")
        a[2] += r.get("daynight") == "N"
        a[3] += frp
        a[4] = max(a[4], frp)
        n += 1
    return [[k[0], k[1], a[0], a[1], a[2], round(a[3], 1), round(a[4], 1)] for k, a in sorted(by.items())], n


def firms_points(text, day):
    """FIRMS CSV -> each detection on `day` that is not low confidence, as FIRMS_POINT_FIELDS rows: latitude and longitude to 4
    decimals (about 10 m), the pass time as HHMM UTC, FRP and brightness to one decimal. The map's fire layer reads them for
    every day before yesterday (osint.lake_fire_points), so the build no longer asks FIRMS for them one theatre box at a time."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("acq_date") != day or str(r.get("confidence", "")).lower() in ("l", "low"):
            continue
        try:
            out.append([round(float(r["latitude"]), 4), round(float(r["longitude"]), 4), str(r.get("acq_time") or "").strip().zfill(4),
                        round(float(r.get("frp") or 0), 1), str(r.get("daynight") or "").strip(), round(float(r.get("bright_ti4") or 0), 1)])
        except (TypeError, ValueError):
            continue
    return out


def _firms(source):
    def fetch(get, now, key=None):
        key = _key("FIRMS_MAP_KEY", key)
        day = (now.date() - dt.timedelta(days=1)).isoformat()
        try:
            text = get(FIRMS_API.format(key=key, source=source, day=day), raw=True, retries=2, timeout=300)
        except Exception as e:   # S.get's message ends with the URL, and the key is in the path
            raise RuntimeError(f"FIRMS {source} {day}: {scrub(str(e).split(' @ ')[0], [key])}") from None
        rows, n = firms_grid(text, day)
        return {"day": day, "source": source, "cell_deg": FIRMS_CELL, "fields": FIRMS_FIELDS, "cells": rows,
                "point_fields": FIRMS_POINT_FIELDS, "points": firms_points(text, day)}, n
    fetch.__name__ = f"fetch_firms_{source.lower()}"
    return fetch


GDELT = "http://data.gdeltproject.org/events/{}.export.CSV.zip"
GDELT_FIELDS = ["sqldate", "country_fips", "adm1", "root_code", "quad_class", "events", "articles", "goldstein_mean", "tone_mean"]


GDELT_GEO = {58: (51, 52), 61: (53, 54)}   # columns of ActionGeo's country and first-level region: GDELT 1.0, GDELT 2.0


def gdelt_add(by, text, width=58):
    """Adds one GDELT events file (58 tab-separated columns in 1.0, 61 in 2.0, which adds a second-level region to each
    place) to `by`, keyed by event date, ActionGeo country and first-level region, CAMEO root code and quad class.
    -> (events counted, malformed lines)."""
    cc, adm1 = GDELT_GEO[width]
    n, bad = 0, 0
    for line in text.splitlines():
        f = line.split("\t")
        if len(f) != width:
            bad += 1
            continue
        try:
            arts, gs, tone = int(f[33] or 0), float(f[30] or 0), float(f[34] or 0)
        except ValueError:
            bad += 1
            continue
        a = by.setdefault((f[1], f[cc], f[adm1], f[28], f[29]), [0, 0, 0.0, 0.0])
        a[0] += 1
        a[1] += arts
        a[2] += gs
        a[3] += tone
        n += 1
    return n, bad


def gdelt_rows(by):
    return [[*k, a[0], a[1], round(a[2] / a[0], 2), round(a[3] / a[0], 2)] for k, a in sorted(by.items())]


def gdelt_counts(text):
    """GDELT 1.0 daily events (58 tab-separated columns) -> rows of GDELT_FIELDS by event date, ActionGeo country and
    first-level region, CAMEO root code and quad class; and the events counted."""
    by = {}
    n, bad = gdelt_add(by, text)
    if bad > n:
        raise RuntimeError(f"GDELT file has {bad} malformed lines and {n} good ones")
    return gdelt_rows(by), n


def fetch_gdelt(get, now, fetch=None):
    """Yesterday's daily events file. GDELT posts it in the morning UTC, so before then (a pull request's dry run at night)
    yesterday's file is a 404 and the day before is read instead; the payload names the day it holds."""
    fetch = fetch or fetch_bytes
    day = now.date() - dt.timedelta(days=1)
    try:
        raw = fetch(GDELT.format(day.strftime("%Y%m%d")))
    except RuntimeError as e:
        if not str(e).startswith("HTTP 404"):
            raise
        day -= dt.timedelta(days=1)
        raw = fetch(GDELT.format(day.strftime("%Y%m%d")))
    return gdelt_payload(raw, day.isoformat())


def gdelt_payload(raw, day):
    """A zipped daily events file -> (payload, events counted); countrybackfill.py reads the archive's files with it too."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        name = z.namelist()[0]
        text = z.read(name).decode("utf-8", "replace")
    rows, n = gdelt_counts(text)
    return {"day": day, "file": name, "fields": GDELT_FIELDS, "rows": rows}, n


GPSJAM = "https://gpsjam.org/data/{}-h3_4.csv"


def fetch_gpsjam(get, now):
    """The whole-world daily file (H3 cells of resolution 4: aircraft with good and with bad navigation). Two days back,
    as the build reads it, because yesterday's file is not always out."""
    day = (now.date() - dt.timedelta(days=2)).isoformat()
    return gpsjam_payload(get(GPSJAM.format(day), raw=True, retries=2, timeout=120), day)


def gpsjam_payload(raw, day):
    """A GPSJam daily file -> (payload, cells); countrybackfill.py reads the archive's files with it too."""
    lines = raw.strip().splitlines()
    if not lines or not lines[0].startswith("hex"):
        raise RuntimeError(f"GPSJam file has no header: {raw[:60]!r}")
    rows = []
    for line in lines[1:]:
        p = line.split(",")
        if len(p) >= 3:
            rows.append([p[0], int(p[1]), int(p[2])])
    return {"day": day, "fields": ["h3", "good", "bad"], "cells": rows}, len(rows)


OONI = "https://api.ooni.io/api/v1/aggregation?"


def fetch_ooni(get, now):
    """Yesterday's measurements by country and test: counts of ok, anomaly, confirmed blocking and failure."""
    a = now.date() - dt.timedelta(days=1)
    q = urllib.parse.urlencode({"since": a.isoformat(), "until": now.date().isoformat(), "axis_x": "probe_cc", "axis_y": "test_name"})
    rows = (get(OONI + q, retries=2, timeout=120) or {}).get("result") or []
    return {"day": a.isoformat(), "rows": rows}, len(rows)


HDX_SIGNALS = "https://data.humdata.org/api/3/action/package_show?id=hdx-signals"


def fetch_hdx_signals(get, now):
    """OCHA's automated alerts when food security, conflict, displacement or food-price data turn sharply worse.

    The package holds two CSVs: the signals and a list of locations (hdx_signals_location_metadata.csv). Until 18 Dec 2026
    this took the first CSV, which was the location list. The signals file is the CSV whose name and address say neither
    location nor metadata, and its rows must carry a country code, or nothing is stored."""
    pkg = (get(HDX_SIGNALS, retries=2) or {}).get("result") or {}
    res = [r for r in pkg.get("resources") or [] if str(r.get("format", "")).lower() == "csv"]
    sig = [r for r in res if not re.search(r"location|metadata", f"{r.get('name', '')} {r.get('url', '')}", re.I)]
    if not sig:
        raise RuntimeError(f"HDX Signals has no signals CSV among {[r.get('name') for r in res]}")
    text = get(sig[0]["url"], raw=True, retries=2, timeout=120)
    rd = csv.DictReader(io.StringIO(text))
    rows = list(rd)
    if "iso3" not in (rd.fieldnames or []):
        raise RuntimeError(f"HDX Signals file {sig[0].get('name')} has no iso3 column: {(rd.fieldnames or [])[:8]}")
    return {"resource": sig[0].get("name"), "last_modified": sig[0].get("last_modified"), "rows": rows}, len(rows)


VIEWS_API = "https://api.viewsforecasting.org/"
VIEWS_RUN = re.compile(r"\b([a-z]+\d*)_(\d{4})_(\d{2})_t(\d+)\b")


def views_latest(text):
    """The newest fatalities run named anywhere in `text` (fatalities002_2026_11_t01 style), or None."""
    runs = [m for m in VIEWS_RUN.finditer(text or "") if m.group(1).startswith("fatalities")]
    if not runs:
        return None
    return max(runs, key=lambda m: (int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(1))).group(0)


def _text_or_error(url, timeout=60):
    """The body of a response, or of the HTTP error that answers it (the API lists its runs in a 422 body)."""
    req = urllib.request.Request(url, headers={"User-Agent": C.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.read().decode("utf-8", "replace")


def fetch_views(get, now, body=None):
    """VIEWS (Uppsala and PRIO) state-based conflict fatality forecasts by country and month, from the newest run. There is
    no 'current' alias: the run is read from the API's index, or from the list of valid runs it gives for a wrong one."""
    body = body or _text_or_error
    run = views_latest(body(VIEWS_API)) or views_latest(body(VIEWS_API + "current/cm/sb"))
    if not run:
        raise RuntimeError("VIEWS lists no fatalities run")
    url, rows, meta = f"{VIEWS_API}{run}/cm/sb?pagesize=1000", [], {"run": run}
    for _ in range(60):
        p = get(url, retries=2, timeout=120) or {}
        rows += p.get("data") or []
        for k in ("start_date", "end_date", "row_count"):
            if k in p and k not in meta:
                meta[k] = p[k]
        url = p.get("next_page") or ""
        if not url:
            break
    return {"meta": meta, "rows": rows}, len(rows)


def fetch_ucdp_candidate(get, now, token=None):
    """The newest monthly candidate release of UCDP GED (organised violence with deaths, geocoded). Each candidate release
    carries its own slice of months and is revised in the next yearly release, so the first-published version is kept."""
    token = _key("UCDP_TOKEN", token)
    hdr = {"x-ucdp-access-token": token}
    yy = now.year % 100
    version = None
    for y in (yy, yy - 1):   # in January the new year's first candidate may not be out yet
        for n in range(14, 0, -1):
            try:
                p = get(f"{S.UCDP_API}{y}.0.{n}?pagesize=1&page=0", headers=hdr, retries=1, timeout=60)
            except Exception:
                continue
            if p.get("Result"):
                version = f"{y}.0.{n}"
                break
        if version:
            break
    if not version:
        raise RuntimeError("no UCDP candidate release answered")
    events, page = [], 0
    while page < 100:
        p = get(f"{S.UCDP_API}{version}?pagesize=1000&page={page}", headers=hdr, retries=2, timeout=90)
        events += p.get("Result") or []
        if not p.get("NextPageUrl"):
            break
        page += 1
    return {"version": version, "events": events}, len(events)


GDELT_TR = "http://data.gdeltproject.org/gdeltv2/{}.translation.export.CSV.zip"
GDELT_TR_MISSING = 12     # of the day's 96 files; GDELT skips a slot now and then, more means the day is not out yet


class GdeltDayMissing(RuntimeError):
    """More of a day's translated files are missing than GDELT_TR_MISSING: the day is not out yet, or the archive lacks it."""


def fetch_gdelt_tr(get, now, fetch=None):
    """Yesterday's GDELT 2.0 translated events: news in 65 languages other than English, machine-translated and coded like
    GDELT 1.0, which reads English only. Posted as 96 files a day (one per 15 minutes, by when GDELT added the events), counted
    together into the same rows as `gdelt`."""
    fetch = fetch or (lambda url: fetch_bytes(url, retries=2, timeout=60, wait=5))
    day = now.date() - dt.timedelta(days=1)
    t0 = dt.datetime(day.year, day.month, day.day)
    by, n, bad, missing = {}, 0, 0, []
    for k in range(96):
        slot = (t0 + dt.timedelta(minutes=15 * k)).strftime("%Y%m%d%H%M%S")
        try:
            raw = fetch(GDELT_TR.format(slot))
        except RuntimeError as e:
            if not str(e).startswith("HTTP 404"):
                raise
            missing.append(slot)
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            got = gdelt_add(by, z.read(z.namelist()[0]).decode("utf-8", "replace"), width=61)
        n, bad = n + got[0], bad + got[1]
    if len(missing) > GDELT_TR_MISSING:
        raise GdeltDayMissing(f"GDELT 2.0 translated: {len(missing)} of 96 files missing for {day.isoformat()}")
    if bad > n:
        raise RuntimeError(f"GDELT 2.0 translated files have {bad} malformed lines and {n} good ones")
    return {"day": day.isoformat(), "files": 96 - len(missing), "missing": missing, "fields": GDELT_FIELDS, "rows": gdelt_rows(by)}, n


CF_LIST = ("https://api.backendless.com/C177D0DC-B3D5-818C-FF1E-1CC11BC69600/C5F2917E-C2F6-4F7D-9063-69555274134E"
           "/services/fileService/get-latest-file-listing")
CF_KEEP = ("_target", "_text", "_hist", "_all", "_naive")   # the outcome and the four forecasts in each file


def cf_latest(text):
    """One conflictforecast.org country file -> (newest period, the columns kept, that period's rows). Each file holds every
    country's monthly forecasts back to 2010; only the newest month is kept, as first published."""
    rd = csv.DictReader(io.StringIO(text))
    if not rd.fieldnames or "isocode" not in rd.fieldnames or "period" not in rd.fieldnames:
        raise RuntimeError(f"conflictforecast file has no isocode and period: {text[:80]!r}")
    keep = [c for c in rd.fieldnames if c in ("isocode", "period", "fatalities_UCDP") or c.endswith(CF_KEEP)]
    rows = [r for r in rd if r.get("period")]
    if not rows:
        return "", keep, []
    last = max(r["period"] for r in rows)
    return last, keep, [[r[c] for c in keep] for r in rows if r["period"] == last]


def fetch_conflictforecast(get, now):
    """conflictforecast.org (Mueller and Rauh; CC BY 4.0): monthly chances of armed conflict and of any violence starting, and
    expected deaths, 3 and 12 months ahead, for every country, from news text and conflict history. The site's public API lists
    the newest files; the grid file is left out."""
    files = [f for f in get(CF_LIST, retries=2, timeout=60) or []
             if str(f.get("name", "")).startswith("conflictforecast_") and f["name"].endswith(".csv") and "grid" not in f["name"]]
    if not files:
        raise RuntimeError("conflictforecast.org lists no country files")
    out, n = {}, 0
    for f in sorted(files, key=lambda f: f["name"]):
        period, keep, rows = cf_latest(get(f["publicUrl"], raw=True, retries=2, timeout=240))
        out[f["name"]] = {"updated_ms": f.get("updatedOn"), "period": period, "fields": keep, "rows": rows}
        n += len(rows)
    return {"files": out}, n


JWC_PAGE = "https://lmalloyds.com/specialist-areas/underwriting/listed-areas/"
JWC_PDF = re.compile(r'href="(https://lmalloyds\.com/[^"]*?/(JWLA-(\d+)[^"/]*\.pdf))"', re.I)


def fetch_jwc(get, now, fetch=None):
    """The Joint War Committee's current listed areas (Lloyd's Market Association): the countries and waters where hull war
    cover must be notified to insurers. The list is a PDF circular, replaced when the committee reviews it. Its reference, link,
    size and hash are kept, so a new list shows as a new snapshot; data/jwc_listed.csv holds its contents (docs/LAKE.md)."""
    fetch = fetch or (lambda url: fetch_bytes(url, retries=2, timeout=120))
    page = get(JWC_PAGE, raw=True, retries=2, timeout=60)
    found = JWC_PDF.findall(page)
    if not found:
        raise RuntimeError("the JWC page links no JWLA circular")
    url, _, num = max(found, key=lambda x: int(x[2]))
    pdf = fetch(url)
    if not pdf.startswith(b"%PDF"):
        raise RuntimeError("the JWC circular is not a PDF")
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))
    m = re.search(r"last reviewed the areas in ([A-Z][a-z]+ \d{4})", text)
    return {"ref": f"JWLA-{int(num):03d}", "url": url, "bytes": len(pdf), "sha256": hashlib.sha256(pdf).hexdigest(),
            "reviewed": m.group(1) if m else ""}, 1


PORTWATCH = S.PW + "Daily_Trade_Data_REG/FeatureServer/0/query?"
PORTWATCH_DAYS = 35       # PortWatch posts a week at a time, about a week behind; five weeks rides over a missed post
PORTWATCH_SPAN = 7        # days a query, every country at once: about 1,300 rows, one page
PORTWATCH_PAGE = 2000     # the layer's most rows per answer
PORTWATCH_PAUSE = 1.0     # between queries
PORTWATCH_WAITS = 5       # one-minute waits a page may take. ArcGIS answers 429 ("API calls quota exceeded ... per Minute")
#                           when IMF's whole ArcGIS organisation, every user of every PortWatch layer, is over its request
#                           units for the minute; one query costs 0 to 3 of them. So the layer is asked a few times, a week
#                           of every country at once, and each query waits the quota out (15 December 2026)


def portwatch_window(get, since, until, wait=60, waits=None):
    """Every country's port calls from `since` to before `until` (ISO dates) -> [(day, ISO3, calls)], a page at a time. A
    429 waits a minute and asks again, up to PORTWATCH_WAITS times; each wait is noted in `waits` (a list) when given."""
    where = f"date >= DATE '{since}' AND date < DATE '{until}'"
    out, off = [], 0
    while True:
        q = urllib.parse.urlencode({"where": where, "outFields": "date,ISO3,portcalls", "returnGeometry": "false",
                                    "orderByFields": "date ASC,ISO3 ASC", "resultOffset": off,
                                    "resultRecordCount": PORTWATCH_PAGE, "f": "json"})
        for attempt in range(PORTWATCH_WAITS + 1):
            try:
                p = S._arcgis(get(PORTWATCH + q, retries=2, timeout=120) or {})
                break
            except RuntimeError as e:
                if attempt == PORTWATCH_WAITS or "error 429" not in str(e):
                    raise
                if waits is not None:
                    waits.append(since)
                time.sleep(wait)
        got = p.get("features") or []
        for f in got:
            a = f.get("attributes") or {}
            d = a.get("date")
            if isinstance(d, (int, float)):
                d = dt.datetime.fromtimestamp(d / 1000, dt.timezone.utc).date().isoformat()
            if d and a.get("ISO3") and a.get("portcalls") is not None:
                out.append((str(d)[:10], a["ISO3"], a["portcalls"]))
        if not got or not p.get("exceededTransferLimit"):
            return out
        off += len(got)


PORTWATCH_SPEND = 540     # seconds of asking before the weeks left are listed as not asked: a week that meets the quota can
#                           take five minutes more, inside the source's 900 (LIMIT). A dry-run on 15 December 2026 met it so
#                           often that the source ran out of time with nothing to show


def fetch_portwatch(get, now, days=PORTWATCH_DAYS, pause=PORTWATCH_PAUSE, wait=60, spend=PORTWATCH_SPEND):
    """IMF PortWatch (keyless): daily port calls by country, counted from satellite AIS, from its country-by-day layer (the
    per-port one has asked for a token since late October 2026), the last five weeks, a week of every country at a time,
    newest first. A country with no ports has no rows. A week that fails, or is not asked because `spend` seconds have
    gone, is left out and listed under faults: its days are not in the file, so they are read from the next one.
    -> {"fields": ["portcalls"], "rows": [[day, ISO3, calls]], "faults"}"""
    end, day = now.date() + dt.timedelta(days=1), now.date() - dt.timedelta(days=days)
    weeks = []
    while day < end:
        weeks.append((day.isoformat(), min(day + dt.timedelta(days=PORTWATCH_SPAN), end).isoformat()))
        day = dt.date.fromisoformat(weeks[-1][1])
    rows, faults, waits, t0, n = [], {}, [], time.monotonic(), 0
    for a, b in reversed(weeks):   # the newest weeks first: the older ones are in earlier files too
        if time.monotonic() - t0 > spend:
            faults[a] = "not asked: out of time"
            continue
        try:
            rows += [list(r) for r in portwatch_window(get, a, b, wait=wait, waits=waits)]
        except Exception as e:
            faults[a] = str(e)[:120]
        finally:
            time.sleep(pause)
        n += 1
    print(f"portwatch: {n} of {len(weeks)} weeks asked in {time.monotonic() - t0:.0f} s, {len(waits)} quota waits, "
          f"{len(faults)} left out", flush=True)
    if faults and not rows:
        raise RuntimeError("PortWatch: every week failed: " + next(iter(faults.values())))
    rows.sort(key=lambda r: (r[0], r[1]))
    return {"fields": ["portcalls"], "rows": rows, "faults": faults}, len(rows)


ENTSOE = "https://web-api.tp.entsoe.eu/api?"
ENTSOE_AREAS = {   # iso2 -> the country's own area code for actual total load (ENTSO-E's area list, as entsoe-py keeps it)
    "AL": "10YAL-KESH-----5", "AT": "10YAT-APG------L", "BA": "10YBA-JPCC-----D", "BE": "10YBE----------2",
    "BG": "10YCA-BULGARIA-R", "CH": "10YCH-SWISSGRIDZ", "CY": "10YCY-1001A0003J", "CZ": "10YCZ-CEPS-----N",
    "DE": "10Y1001A1001A83F", "DK": "10Y1001A1001A65H", "EE": "10Y1001A1001A39I", "ES": "10YES-REE------0",
    "FI": "10YFI-1--------U", "FR": "10YFR-RTE------C", "GB": "10YGB----------A", "GE": "10Y1001A1001B012",
    "GR": "10YGR-HTSO-----Y", "HR": "10YHR-HEP------M", "HU": "10YHU-MAVIR----U", "IE": "10YIE-1001A00010",
    "IT": "10YIT-GRTN-----B", "LT": "10YLT-1001A0008Q", "LU": "10YLU-CEGEDEL-NQ", "LV": "10YLV-1001A00074",
    "MD": "10Y1001A1001A990", "ME": "10YCS-CG-TSO---S", "MK": "10YMK-MEPSO----8", "MT": "10Y1001A1001A93C",
    "NL": "10YNL----------L", "NO": "10YNO-0--------C", "PL": "10YPL-AREA-----S", "PT": "10YPT-REN------W",
    "RO": "10YRO-TEL------P", "RS": "10YCS-SERBIATSOV", "SE": "10YSE-1--------K", "SI": "10YSI-ELES-----O",
    "SK": "10YSK-SEPS-----K", "TR": "10YTR-TEIAS----W", "UA": "10Y1001C--00003F", "XK": "10Y1001C--00100H",
}
ENTSOE_STEP = {"PT15M": 15, "PT30M": 30, "PT60M": 60}
ENTSOE_NONE = "No matching data found"   # the API's answer (HTTP 400) for an area that reported nothing for the period


class EntsoeNothing(Exception):
    """An area that reported nothing for the period (ENTSO-E answers HTTP 400 with an acknowledgement, not a fault)."""


def entsoe_load(xml, first, last):
    """An actual-total-load document -> {day: (mean MW, lowest MW, hours covered)} for the UTC days first..last (strings).
    Each period's points are spread over its slots, a missing position repeating the one before (ENTSO-E's curve type A03),
    and the mean weighs each slot by its length, so a day reported partly hourly and partly by quarter hours reads true."""
    vals = {}
    for per in re.findall(r"<Period>(.*?)</Period>", xml, re.S):
        a = re.search(r"<start>([^<]+)</start>", per)
        res = re.search(r"<resolution>([^<]+)</resolution>", per)
        b = re.search(r"<end>([^<]+)</end>", per)
        if not (a and b and res) or res.group(1) not in ENTSOE_STEP:
            continue
        step = dt.timedelta(minutes=ENTSOE_STEP[res.group(1)])
        t0 = dt.datetime.strptime(a.group(1)[:16], "%Y-%m-%dT%H:%M")
        n = int((dt.datetime.strptime(b.group(1)[:16], "%Y-%m-%dT%H:%M") - t0) / step)
        pts = {int(p): float(q) for p, q in re.findall(r"<position>(\d+)</position>\s*<quantity>([\d.]+)</quantity>", per)}
        q = None
        for i in range(1, n + 1):
            q = pts.get(i, q)
            if q is not None:
                vals[t0 + step * (i - 1)] = (q, ENTSOE_STEP[res.group(1)])
    by = {}
    for t, (q, m) in vals.items():
        d = t.date().isoformat()
        if first <= d <= last:
            by.setdefault(d, []).append((q, m))
    return {d: (round(sum(q * m for q, m in v) / sum(m for _, m in v), 1), round(min(q for q, _ in v), 1),
                round(sum(m for _, m in v) / 60, 2)) for d, v in sorted(by.items())}


def entsoe_get(get, token, eic, start, end):
    """One area's actual total load from start to end (dates) -> the XML text. Raises EntsoeNothing when the area reported
    nothing: ENTSO-E answers that with HTTP 400 and an acknowledgement whose reason S.get cuts off, so any 400 counts."""
    q = urllib.parse.urlencode({"documentType": "A65", "processType": "A16", "outBiddingZone_Domain": eic,
                                "periodStart": start.strftime("%Y%m%d0000"), "periodEnd": end.strftime("%Y%m%d0000"),
                                "securityToken": token})
    try:
        return get(ENTSOE + q, raw=True, retries=2, timeout=60)
    except Exception as e:   # S.get's message leaves the query, and so the token, out; scrub it anyway
        msg = scrub(str(e), [token]).split(" @ ")[0][:160]
        if ENTSOE_NONE in msg or "Error 400" in msg:
            raise EntsoeNothing(msg[:60]) from None
        raise RuntimeError(msg) from None


ENTSOE_SPEND = 780        # seconds of asking before the countries left are listed as not asked, inside its 900 (LIMIT)
ENTSOE_AT_ONCE = 4        # countries asked side by side: an answer took about 20 s on 15 December 2026 (40 countries,
#                           one after another, 787 s), and the API allows 400 requests a minute


def fetch_entsoe(get, now, token=None, pause=0.3, spend=ENTSOE_SPEND, at_once=ENTSOE_AT_ONCE):
    """ENTSO-E's actual total load for yesterday (UTC), every European country that reports it: the day's mean and lowest
    load in MW, ENTSOE_AT_ONCE countries at a time. A country that reported nothing is listed under missing, and so is one
    not asked because `spend` seconds had gone (each file is one day, so the countries it has are kept); a fault on every
    country fails the source. Its slowest answers and the countries without load go to the log. Needs ENTSOE_TOKEN."""
    from concurrent.futures import ThreadPoolExecutor
    token = _key("ENTSOE_TOKEN", token)
    day = now.date() - dt.timedelta(days=1)
    t0 = time.monotonic()

    def one(item):
        iso, eic = item
        if time.monotonic() - t0 > spend:
            return iso, "missing", "not asked: out of time", 0.0
        t1 = time.monotonic()
        try:
            xml = entsoe_get(get, token, eic, day, day + dt.timedelta(days=1))
        except EntsoeNothing as e:
            return iso, "missing", "nothing reported (" + str(e) + ")", time.monotonic() - t1
        except Exception as e:
            return iso, "fault", str(e)[:120], time.monotonic() - t1
        finally:
            time.sleep(pause)
        got = entsoe_load(xml, day.isoformat(), day.isoformat()).get(day.isoformat())
        return (iso, "area", list(got), time.monotonic() - t1) if got else (iso, "missing", "nothing reported", time.monotonic() - t1)
    areas, missing, faults, took = {}, {}, {}, {}
    with ThreadPoolExecutor(max_workers=at_once) as ex:
        for iso, kind, v, secs in ex.map(one, ENTSOE_AREAS.items()):
            {"area": areas, "missing": missing, "fault": faults}[kind][iso] = v
            took[iso] = secs
    slow = ", ".join(f"{k} {v:.0f} s" for k, v in sorted(took.items(), key=lambda kv: -kv[1])[:3])
    print(f"entsoe: {len(areas)} countries with load in {time.monotonic() - t0:.0f} s, slowest {slow}; without: "
          + (", ".join(f"{k} ({v[:40]})" for k, v in dict(missing, **faults).items()) or "none"), flush=True)
    if faults and not areas:
        raise RuntimeError("ENTSO-E: every area failed: " + next(iter(faults.values())))
    return {"day": day.isoformat(), "fields": ["mean_mw", "min_mw", "hours"], "areas": areas,
            "missing": dict(missing, **faults)}, len(areas)


DTM = "https://dtmapi.iom.int/v3/displacement/"
DTM_V2 = "https://dtmapi.iom.int/v2/IdpAdmin0Data"   # the same national rounds, one row each instead of one per origin and reason
DTM_YEARS = 3             # the rounds of the last three years: a country's newest figure and how it got there


def _dtm(get, key, url):
    p = get(url, retries=2, timeout=120, headers={"Ocp-Apim-Subscription-Key": key}) or {}
    if not p.get("isSuccess"):
        raise RuntimeError("DTM: " + str((p.get("errorMessages") or ["no isSuccess in the answer"])[0])[:120])
    return p.get("result") or []


def _field(row, *names):
    """A row's value under the first of `names` it has, the case of the key ignored."""
    low = {k.lower(): v for k, v in row.items()}
    for n in names:
        if n.lower() in low:
            return low[n.lower()]
    return None


def fetch_dtm(get, now, key=None, pause=0.3):
    """IOM's Displacement Tracking Matrix (API v3): internally displaced people by country, each survey round of the last
    three years as IOM published it, for every country it lists. A country without rows there is asked for in version 2: from
    21 December 2026 version 3's national table was empty for every country, and on 25 December version 2 gave the same total
    for each of the rounds in the last good copy. `v2` lists those countries. Needs DTM_API_KEY (a free personal key)."""
    key = _key("DTM_API_KEY", key)
    since = (now.date() - dt.timedelta(days=365 * DTM_YEARS)).isoformat()
    t0 = time.monotonic()
    listed = _dtm(get, key, DTM + "country-list")
    out, faults, v2 = {}, {}, []
    for c in listed:
        code = _field(c, "admin0Pcode", "iso3", "countryCode")
        name = _field(c, "admin0Name", "countryName", "name")
        if not (code or name):
            continue
        q = {"Admin0Pcode": code} if code else {"CountryName": name}
        q["FromReportingDate"] = since
        try:
            rows = _dtm(get, key, DTM + "admin0?" + urllib.parse.urlencode(q))
            if not rows:
                rows = _dtm(get, key, DTM_V2 + "?" + urllib.parse.urlencode(q))
                if rows:
                    v2.append(code or name)
        except Exception as e:
            faults[code or name] = scrub(str(e), [key])[:120]
            continue
        finally:
            time.sleep(pause)
        if rows:
            out[code or name] = rows
    if listed and not out and faults:
        raise RuntimeError("DTM: every country failed: " + next(iter(faults.values())))
    first = next(iter(out.values()), [{}])[0]
    if len(listed) >= 10:   # in the log: how long a run takes, against its limit
        print(f"dtm: {len(listed)} countries listed, {len(out)} with rounds ({len(v2)} from version 2), in "
              f"{time.monotonic() - t0:.0f} s", flush=True)
    if out and _field(first, "numPresentIdpInd") is None:
        print("dtm: rows lack numPresentIdpInd; their fields are", ", ".join(sorted(first))[:300], flush=True)
    return {"since": since, "countries": out, "v2": v2, "faults": faults}, sum(len(v) for v in out.values())


HAPI = "https://hapi.humdata.org/api/v2/"
ACLED_MONTHS = 14        # the month under way and the 13 before: the newest complete month and a year before it
ACLED_PAGE = 10000       # HAPI's largest page
ACLED_PAGES = 40         # pages a month may take before the answer is taken for a broken date filter


def acled_ident(get):
    """HAPI's app identifier (no account: made from a name and an address)."""
    return get(HAPI + "encode_app_identifier?" + urllib.parse.urlencode(
        {"application": "kestrel", "email": "kestrel@users.noreply.github.com"}), retries=2)["encoded_app_identifier"]


def acled_month(get, ident, mo, levels=None, pause=0.2):
    """One month ("YYYY-MM") of every country HAPI carries, a page at a time -> {(iso3, kind): [events, fatalities]}.
    `levels` counts the rows by admin level. Raises when HAPI ignores the date filter or a month takes over ACLED_PAGES
    pages, so a broken answer is never stored."""
    start = dt.date(int(mo[:4]), int(mo[5:7]), 1)
    end = (start + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
    sums = {}
    off = 0
    for _ in range(ACLED_PAGES):
        p = get(HAPI + "coordination-context/conflict-events?" + urllib.parse.urlencode(
            {"app_identifier": ident, "start_date": start.isoformat(), "end_date": end.isoformat(), "output_format": "json",
             "limit": ACLED_PAGE, "offset": off}), retries=2, timeout=120)
        rows = (p or {}).get("data") or []
        for r in rows:
            if str(r.get("reference_period_start"))[:7] != mo:
                raise RuntimeError(f"HAPI answered {str(r.get('reference_period_start'))[:7]} when asked for {mo}: "
                                   "its date filter was not applied")
            code, kind = r.get("location_code"), r.get("event_type")
            if not code or not kind:
                continue
            if levels is not None:
                lv = str(r.get("admin_level"))
                levels[lv] = levels.get(lv, 0) + 1
            c = sums.setdefault((code, kind), [0.0, 0.0])
            c[0] += float(r.get("events") or 0)
            c[1] += float(r.get("fatalities") or 0)
        if len(rows) < ACLED_PAGE:
            return sums
        off += ACLED_PAGE
        time.sleep(pause)
    raise RuntimeError(f"HAPI: more than {ACLED_PAGES} pages for {mo}")


def fetch_acled(get, now, months=ACLED_MONTHS, pause=0.2):
    """ACLED's conflict events through HDX HAPI, summed by country, month and kind (political violence, events targeting
    civilians, demonstrations) with their reported deaths, for every country HAPI carries, a month at a time. Only these
    sums are stored: ACLED's rows (each event or admin area) are never copied, since its licence forbids republishing them
    and this lake is public. HAPI's counts reach the month under way, which is partial; the pages read the month before.
    The country record keeps these sums and reads the older months the same way (countryacled.py)."""
    ident = acled_ident(get)
    first = now.date().replace(day=1)
    asked, out, levels = [], [], {}
    t0 = time.monotonic()
    for k in range(months):
        y, m = divmod(first.year * 12 + first.month - 1 - k, 12)
        mo = f"{y}-{m + 1:02d}"
        asked.append(mo)
        for (code, kind), v in acled_month(get, ident, mo, levels, pause).items():
            out.append([mo, code, kind, round(v[0]), round(v[1])])
    out.sort()
    print(f"acled: {len({r[1] for r in out})} countries, {len(asked)} months, rows by admin level {levels}, "
          f"in {time.monotonic() - t0:.0f} s", flush=True)
    return {"asked": now.date().isoformat(), "months": sorted(asked), "fields": ["month", "iso3", "event_type", "events", "fatalities"],
            "rows": out}, len(out)


RELIEFWEB = "https://api.reliefweb.int/v2/{}?appname={}&preset=latest&profile=list&limit={}"


def fetch_reliefweb(get, now, appname=None):
    """ReliefWeb's newest disasters and reports. UNVERIFIED live: needs an approved app name (RELIEFWEB_APPNAME)."""
    appname = _key("RELIEFWEB_APPNAME", appname)
    out = {}
    for kind, limit in (("disasters", 200), ("reports", 500)):
        out[kind] = (get(RELIEFWEB.format(kind, urllib.parse.quote(appname), limit), retries=2) or {}).get("data") or []
    return out, sum(len(v) for v in out.values())


# name: (group, fetcher, fewest rows a working answer has)
SOURCES = {
    "gdacs": ("fast", fetch_gdacs, 1),
    "usgs": ("fast", fetch_usgs, 1),
    "ioda": ("fast", fetch_ioda, 1),
    "radar": ("fast", fetch_radar, 1),
    "who_don": ("slow", fetch_who, 10),
    "travel_us": ("slow", fetch_travel_us, 100),
    "travel_uk": ("slow", fetch_travel_uk, 150),
    "travel_ca": ("slow", fetch_travel_ca, 150),
    "travel_de": ("slow", fetch_travel_de, 150),
    "hdx_signals": ("slow", fetch_hdx_signals, 1),
    "views": ("slow", fetch_views, 1000),
    "ucdp_candidate": ("slow", fetch_ucdp_candidate, 100),
    "reliefweb": ("slow", fetch_reliefweb, 10),
    "conflictforecast": ("slow", fetch_conflictforecast, 500),
    "jwc": ("slow", fetch_jwc, 1),
    "portwatch": ("slow", fetch_portwatch, 1000),
    "dtm": ("slow", fetch_dtm, 100),
    "acled": ("slow", fetch_acled, 500),
    "firms_n20": ("daily", _firms("VIIRS_NOAA20_NRT"), 5000),
    "firms_n21": ("daily", _firms("VIIRS_NOAA21_NRT"), 5000),
    "gdelt": ("daily", fetch_gdelt, 20000),
    "gdelt_tr": ("daily", fetch_gdelt_tr, 10000),
    "gpsjam": ("daily", fetch_gpsjam, 1000),
    "ooni": ("daily", fetch_ooni, 100),
    "entsoe": ("daily", fetch_entsoe, 15),
}


def select(which):
    """'fast', 'slow', 'daily', 'all' or a comma list of source names -> names, in SOURCES order."""
    if which == "all":
        return list(SOURCES)
    if which in ("fast", "slow", "daily"):
        return [k for k, v in SOURCES.items() if v[0] == which]
    names = [w.strip() for w in which.split(",") if w.strip()]
    bad = [n for n in names if n not in SOURCES]
    if bad or not names:
        raise SystemExit(f"unknown source {', '.join(bad) or which!r}; known: {', '.join(SOURCES)}")
    return names


# ---- snapshot, manifest, health --------------------------------------------------------------------------------------------
def snapshot(payload):
    """-> (json bytes, sha256 of them, gzip bytes). Same payload, same bytes: sorted keys, fixed separators, no gzip time."""
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return body, hashlib.sha256(body).hexdigest(), gzip.compress(body, 9, mtime=0)


def stamp(now):
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def release_tag(name, now):
    return f"lake-{name}-{now:%Y-%m}"


def asset_name(name, now):
    return f"{name}-{now:%Y%m%dT%H%M%SZ}.json.gz"


def _manifests():
    if not os.path.isdir(ROOT):
        return []
    return sorted(os.path.join(ROOT, f) for f in os.listdir(ROOT) if f.startswith("manifest-") and f.endswith(".csv"))


def last_sha(name):
    """sha256 of the newest stored snapshot of a source, or None."""
    for path in reversed(_manifests()):
        with open(path, newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["source"] == name]
        if rows:
            return rows[-1]["sha256"]
    return None


def manifest_add(row, now):
    os.makedirs(ROOT, exist_ok=True)
    path = os.path.join(ROOT, f"manifest-{now:%Y}.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(HEAD)
        w.writerow([row[k] for k in HEAD])


def health_load():
    try:
        with open(os.path.join(ROOT, "health.json")) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def health_save(h):
    os.makedirs(ROOT, exist_ok=True)
    tmp = os.path.join(ROOT, "health.json.tmp")
    with open(tmp, "w") as f:
        json.dump(h, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, os.path.join(ROOT, "health.json"))


# ---- storage: GitHub release assets ----------------------------------------------------------------------------------------
class GitHubStore:
    """Uploads an asset to a release of this repo, making the release (a prerelease, never latest) on first use."""
    API = "https://api.github.com"
    UPLOADS = "https://uploads.github.com"

    def __init__(self, token, repo, opener=None):
        if not token:
            raise SystemExit("GITHUB_TOKEN is not set; use --dry-run to fetch without storing")
        self.token, self.repo = token, repo
        self.opener = opener or urllib.request.urlopen
        self.ids = {}

    def _call(self, method, url, body=None, ctype="application/json"):
        req = urllib.request.Request(url, data=body, method=method, headers={
            "Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": C.USER_AGENT, "Content-Type": ctype})
        try:
            with self.opener(req, timeout=120) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise RuntimeError(f"GitHub {method} {url.split('?')[0].split('/repos/')[-1][:80]}: HTTP {e.code}") from None
        return json.loads(raw) if raw else {}

    def release_id(self, tag, source):
        if tag not in self.ids:
            rel = self._call("GET", f"{self.API}/repos/{self.repo}/releases/tags/{tag}")
            if rel is None:
                body = (f"Dated snapshots of the public feed `{source}`, stored by kestrel/lake.py. Each asset is gzipped JSON; "
                        f"lake/manifest-<year>.csv lists them with their sha256. The data stays under its source's own terms.")
                rel = self._call("POST", f"{self.API}/repos/{self.repo}/releases", json.dumps({
                    "tag_name": tag, "name": tag, "body": body, "prerelease": True, "make_latest": "false"}).encode())
            self.ids[tag] = rel["id"]
        return self.ids[tag]

    def put(self, tag, source, name, gz):
        rid = self.release_id(tag, source)
        q = urllib.parse.urlencode({"name": name})
        got = self._call("POST", f"{self.UPLOADS}/repos/{self.repo}/releases/{rid}/assets?{q}", gz, "application/gzip")
        if not got or got.get("size") != len(gz):
            raise RuntimeError(f"upload of {name} not confirmed")
        return got


# ---- collect ---------------------------------------------------------------------------------------------------------------
def collect(names, store=None, now=None, get=None, dry=False, log=print):
    """Fetches each source once; stores a new snapshot when its content changed. -> (health of the sources tried, exit code).
    Exit code 1 when every source tried failed, when a store failed, or, in a dry run, when any source failed or came back
    short. A source without its key is reported and skipped."""
    get = get or S.get
    health = {} if dry else health_load()
    tried, bad, store_bad = {}, 0, 0
    for name in names:
        group, fetch, min_rows = SOURCES[name]
        t = now or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        h = dict(health.get(name) or {})
        slot = stamp(last_slot(group, t))
        h.update(group=group, last_try=stamp(t), slot=slot, slot_tries=slot_tries(h, slot) + 1)
        try:
            payload, rows = bounded(lambda: fetch(get, t), LIMIT.get(name, LIMIT_S))
        except TooLong as e:
            h.update(state="down", error=str(e), fails=int(h.get("fails") or 0) + 1)
            log(f"{name}: DOWN {e}")
            bad += 1
            tried[name] = health[name] = h
            continue
        except NoKey as e:
            h.update(state="nokey", error=str(e))
            log(f"{name}: no key ({e})")
            tried[name] = health[name] = h
            continue
        except Exception as e:
            msg = scrub(e)
            h.update(state="down", error=msg[:240], fails=int(h.get("fails") or 0) + 1)
            log(f"{name}: DOWN {msg[:200]}")
            bad += 1
            tried[name] = health[name] = h
            continue
        if rows < min_rows:
            h.update(state="empty", rows=rows, error=f"{rows} rows, a working answer has at least {min_rows}",
                     fails=int(h.get("fails") or 0) + 1)
            log(f"{name}: EMPTY {rows} rows (fewest expected {min_rows})")
            bad += 1
            tried[name] = health[name] = h
            continue
        body, sha, gz = snapshot(payload)
        h.update(state="ok", error="", fails=0, rows=rows, last_ok=stamp(t), json_bytes=len(body), gz_bytes=len(gz))
        if dry:
            log(f"{name}: ok {rows} rows, {len(body)} bytes, {len(gz)} gzipped (dry run, not stored)")
        elif sha == last_sha(name):
            h["stored"] = "unchanged"
            log(f"{name}: ok {rows} rows, unchanged since {h.get('last_stored', 'the last copy')}")
        else:
            tag, asset = release_tag(name, t), asset_name(name, t)
            try:
                store.put(tag, name, asset, gz)
            except Exception as e:
                msg = scrub(e)
                h.update(state="down", error=f"store: {msg[:200]}", fails=int(h.get("fails") or 0) + 1)
                log(f"{name}: STORE FAILED {msg[:200]}")
                store_bad += 1
                tried[name] = health[name] = h
                continue
            manifest_add({"stored_at": stamp(t), "source": name, "release": tag, "asset": asset, "rows": rows,
                          "json_bytes": len(body), "gz_bytes": len(gz), "sha256": sha}, t)
            h.update(stored=asset, last_stored=stamp(t))
            log(f"{name}: ok {rows} rows, stored {tag}/{asset} ({len(gz)} bytes)")
        tried[name] = health[name] = h
    if not dry:
        health_save(health)
    live = [k for k, v in tried.items() if v["state"] != "nokey"]
    code = 1 if store_bad or (dry and bad) or (live and bad == len(live)) else 0
    return tried, code


# ---- status and check ------------------------------------------------------------------------------------------------------
def last_slot(group, now):
    """-> the latest slot of the group at or before now (fast: 00:37, 03:37 ... UTC; slow: 06:07; daily: 12:17)."""
    first, every = SLOTS[group]
    step = every * 60
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    mins = int((now - midnight).total_seconds() // 60)
    if mins >= first:
        return midnight + dt.timedelta(minutes=first + (mins - first) // step * step)
    return midnight - dt.timedelta(days=1) + dt.timedelta(minutes=first + (24 * 60 - 1 - first) // step * step)


RETRY_AFTER_MIN = 60     # a once-a-day source that failed or came back short is tried again this long after,
SLOT_TRIES = 3           # up to this many tries in its slot, all on the UTC day of its first (FIRMS reads that day's yesterday)


def slot_tries(h, slot):
    """Tries of a source in the slot that began at `slot` (a stamp), from its health row. A row written before tries were
    counted (before 21 December 2026) has a try in the slot when its last try is in it."""
    if h.get("slot") == slot:
        return int(h.get("slot_tries") or 0)
    return 1 if not h.get("slot") and (h.get("last_try") or "") >= slot else 0


def retry_due(health, now):
    """-> the sources of the once-a-day groups whose try in this slot failed or came back short, to try again. On 21 December
    2026 FIRMS answered NOAA-20's world query for the 20th with no rows at 12:20 UTC while the map layer was reading the
    same satellite's detections box by box; the day was lost to the country record and the theatre fire series, because a
    group is due once a slot. A try again an hour later, on the same UTC day, asks for the same day."""
    out = []
    for name, (group, _, _) in SOURCES.items():
        if SLOTS[group][1] != 24:
            continue
        h = health.get(name) or {}
        if h.get("state") not in ("down", "empty") or not h.get("last_try"):
            continue
        last = dt.datetime.strptime(h["last_try"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        if (last < last_slot(group, now) or last.date() != now.date() or now - last < dt.timedelta(minutes=RETRY_AFTER_MIN)
                or slot_tries(h, stamp(last_slot(group, now))) >= SLOT_TRIES):
            continue
        out.append(name)
    return out


def due_groups(health, now):
    """-> the groups whose latest slot has passed with no try of any of their sources since, in SLOTS order. A group never
    tried is due."""
    out = []
    for group in SLOTS:
        tries = [h.get("last_try") for k, h in health.items() if (h.get("group") or SOURCES.get(k, ("",))[0]) == group]
        tries = [dt.datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc) for t in tries if t]
        if not tries or max(tries) < last_slot(group, now):
            out.append(group)
    return out


def _age_h(ts, now):
    if not ts:
        return None
    t = dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return (now - t).total_seconds() / 3600


def problems(health, now):
    """-> list of (source, reason) for sources down DOWN_AFTER tries in a row or with no success inside their stale limit.
    A source without its key is not a problem; one never tried yet is not either."""
    out = []
    for name, h in sorted(health.items()):
        if h.get("state") == "nokey":
            continue
        if int(h.get("fails") or 0) >= DOWN_AFTER:
            out.append((name, f"{h.get('state')} {h['fails']} tries in a row: {h.get('error', '')[:120]}"))
            continue
        age = _age_h(h.get("last_ok"), now)
        limit = STALE_H.get(h.get("group"), STALE_H["slow"])
        if age is None:
            if (_age_h(h.get("last_try"), now) or 0) > limit:
                out.append((name, f"never succeeded since {h.get('last_try')}"))
        elif age > limit:
            out.append((name, f"last success {h['last_ok']}, {age:.0f} h ago (limit {limit} h)"))
    return out


def status_lines(health, now):
    lines = []
    for name in SOURCES:
        h = health.get(name)
        if not h:
            lines.append(f"{name:14} not collected yet")
            continue
        age = _age_h(h.get("last_ok"), now)
        when = f"{age:.0f} h ago" if age is not None else "never"
        lines.append(f"{name:14} {h.get('state', '?'):6} rows {h.get('rows', '-')!s:>6}  last ok {when:>9}  "
                     f"stored {h.get('stored', '-')}{'  ' + h['error'][:80] if h.get('error') else ''}")
    return lines


def main(argv):
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    if len(argv) >= 2 and argv[0] == "collect":
        dry = "--dry-run" in argv[2:]
        if argv[1] == "due":
            health = health_load()
            groups = due_groups(health, now)
            again = [k for k in retry_due(health, now) if SOURCES[k][0] not in groups]
            if not groups and not again:
                print("lake: no group is due")
                return 0
            if groups:
                print(f"lake: due now: {', '.join(groups)}")
            if again:
                print(f"lake: trying again: {', '.join(again)}")
            names = [k for k, v in SOURCES.items() if v[0] in groups] + again
        else:
            names = select(argv[1])
        store = None if dry else GitHubStore(os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "khourix/kestrel"))
        tried, code = collect(names, store=store, dry=dry)
        summ = os.environ.get("GITHUB_STEP_SUMMARY")
        if summ:
            with open(summ, "a") as f:
                f.write("\n".join(["```"] + status_lines(tried, now) + ["```", ""]))
        return code
    if argv == ["status"]:
        print("\n".join(status_lines(health_load(), now)))
        return 0
    if argv == ["check"]:
        health = health_load()
        if not health:
            print("lake: no health file yet, nothing to check")
            return 0
        bad = problems(health, now)
        for name, why in bad:
            print(f"::error::lake source {name}: {why}")
        ok = len([k for k, v in health.items() if v.get("state") == "ok"])
        print(f"lake: {ok} of {len(health)} sources ok, {len(bad)} down or stale")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
