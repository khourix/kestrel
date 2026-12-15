#!/usr/bin/env python3
"""Per-country signals before the lake began, from each source's own archive (December 2026; docs/PER_COUNTRY.md, phase 2).

The build turns each day's lake files into one value per country (countrysignals.py). The lake began on 11 December 2026,
but each source keeps its own past: GDELT's daily event files from 1 April 2013, its translated files from 19 February 2015,
OONI's aggregate counts from December 2012, GPSJam's daily files from 14 February 2022, NASA FIRMS's archive for NOAA-20 (from
2018) and NOAA-21 (from 2024), and UCDP's conflict events from 1 January 1989. This reads that past a day at a time, newest
first, through the same parsers the lake uses and the same per-country rules (countrysignals.derive), and writes it to
history/country/backfill/<source>/<year>.csv. UCDP comes as a few whole files instead (its yearly release, then the candidate
months since), read in one go. A day the build reads itself always wins over the backfill's, and each day is read once: a
run stops at its time budget and the next run carries on.

The country-backfill workflow runs it: started on its own change, then by the warwatch chain whenever it is not running,
until every source reaches its first day. FIRMS needs FIRMS_MAP_KEY.

    python3 warwatch/countrybackfill.py run [--source gdelt,ooni] [--years 2019-2022] [--minutes 40]
    python3 warwatch/countrybackfill.py status
"""
import argparse
import csv
import datetime as dt
import io
import os
import re
import sys
import time
import urllib.parse
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import countrysignals as CS  # noqa: E402

FIRST = {"gdelt": "2013-04-01", "gdelt_tr": "2015-02-19", "ooni": "2012-12-01", "gpsjam": "2022-02-14", "firms_n20": "2018-04-01",
         "firms_n21": "2024-01-17", "ucdp": "1989-01-01", "portwatch": "2019-01-01"}
LAG = {"gdelt": 1, "gdelt_tr": 1, "ooni": 1, "gpsjam": 2, "firms_n20": 1, "firms_n21": 1,
       "ucdp": 0, "portwatch": 21}   # days back the newest archived day is, as the lake reads it (UCDP: days not published yet stay
#                                      to do; PortWatch posts a week at a time about a week late, and the lake's five weeks cover the rest)
FIRMS_IDS = {"firms_n20": ("VIIRS_NOAA20_NRT", "VIIRS_NOAA20_SP"), "firms_n21": ("VIIRS_NOAA21_NRT", "VIIRS_NOAA21_SP")}
FIRMS_AVAIL = "https://firms.modaps.eosdis.nasa.gov/api/data_availability/csv/{key}/all"
PAUSE = {"gdelt": 0.2, "gdelt_tr": 0.2, "gpsjam": 1.0, "ooni": 1.0, "firms_n20": 5.0, "firms_n21": 5.0, "portwatch": 1.0}   # between requests (gdelt_tr: between days of 96 files), to stay polite
UCDP_DOWNLOADS = "https://ucdp.uu.se/downloads/"
UCDP_YEARLY = re.compile(r"https://ucdp\.uu\.se/downloads/ged/ged(\d{2})1-csv\.zip")     # ged261: 1989 to the end of 2025
UCDP_MONTH = re.compile(r"https://ucdp\.uu\.se/downloads/candidateged/GEDEvent_v(\d{2})_0_(\d{1,2})\.csv")   # v26_0_10: Oct 2026
UCDP_SPAN = re.compile(r"https://ucdp\.uu\.se/downloads/candidateged/GEDEvent_v(\d{2})_(\d{2})_(\d{2})_(\d{2})\.csv")   # Jan-Sep


def days_todo(source, now, done, live, years=None):
    """The days still to read for a source, newest first: from its last archived day back to its first, less the days the
    backfill has done and the days the build read itself. years: (first, last) to limit a run to."""
    last = (now.date() - dt.timedelta(days=LAG[source])).isoformat()
    if live:
        last = min(last, (dt.date.fromisoformat(min(live)) - dt.timedelta(days=1)).isoformat())
    d, first = dt.date.fromisoformat(last), dt.date.fromisoformat(FIRST[source])
    out = []
    while d >= first:
        k = d.isoformat()
        if k not in done and k not in live and (not years or years[0] <= d.year <= years[1]):
            out.append(k)
        d -= dt.timedelta(days=1)
    return out


# ---- one archived day -> the lake's payload shape ---------------------------------------------------------------

def gdelt_day(day, get_bytes):
    import lake
    raw = get_bytes(lake.GDELT.format(day.replace("-", "")))
    return lake.gdelt_payload(raw, day)[0]


def gdelt_tr_day(day, get_bytes):
    """One day of GDELT 2.0's translated files (96 of them), as the lake counts them; lake.GdeltDayMissing when the archive
    lacks more than a few of them."""
    import lake
    after = dt.datetime.fromisoformat(day) + dt.timedelta(days=1)
    return lake.fetch_gdelt_tr(None, after, fetch=get_bytes)[0]


def gpsjam_day(day, get):
    import lake
    return lake.gpsjam_payload(get(lake.GPSJAM.format(day), raw=True, retries=2, timeout=120), day)[0]


def firms_day(source, day, key, avail, get):
    """One world day of one satellite, from FIRMS's near-real-time set while it holds the day, else its standard archive."""
    import lake
    ids = [i for i in FIRMS_IDS[source] if i in avail and avail[i][0] <= day <= avail[i][1]]
    if not ids:
        return None
    try:
        text = get(lake.FIRMS_API.format(key=key, source=ids[0], day=day), raw=True, retries=2, timeout=300)
    except Exception as e:   # the key is in the path; never let it reach a log
        raise RuntimeError(lake.scrub(str(e).split(" @ ")[0], [key])) from None
    rows, _ = lake.firms_grid(text, day)
    return {"day": day, "cell_deg": lake.FIRMS_CELL, "fields": lake.FIRMS_FIELDS, "cells": rows}


def firms_avail(key, get):
    """-> {data id: (first day, last day)} from FIRMS's own list."""
    text = get(FIRMS_AVAIL.format(key=key), raw=True, retries=2, timeout=60)
    out = {}
    for line in text.strip().splitlines()[1:]:
        p = line.split(",")
        if len(p) >= 3:
            out[p[0]] = (p[1][:10], p[2][:10])
    return out


def ooni_month(first, until, get):
    """OONI's aggregate counts for [first, until) a day at a time -> {day: payload}, rows shaped as the lake's daily file
    (by country and test), so countrysignals.from_ooni reads both alike: web_connectivity, and every other test as one."""
    import lake
    base = {"since": first, "until": until, "axis_x": "measurement_start_day", "axis_y": "probe_cc"}
    every = (get(lake.OONI + urllib.parse.urlencode(base), retries=2, timeout=180) or {}).get("result") or []
    time.sleep(PAUSE["ooni"])
    web = (get(lake.OONI + urllib.parse.urlencode(dict(base, test_name="web_connectivity")), retries=2, timeout=180)
           or {}).get("result") or []
    tot, w = {}, {}
    for r in every:
        tot[(str(r.get("measurement_start_day"))[:10], r.get("probe_cc"))] = int(r.get("measurement_count") or 0)
    for r in web:
        w[(str(r.get("measurement_start_day"))[:10], r.get("probe_cc"))] = (int(r.get("measurement_count") or 0),
                                                                          int(r.get("anomaly_count") or 0))
    out = {}
    d = dt.date.fromisoformat(first)
    while d < dt.date.fromisoformat(until):
        out[d.isoformat()] = {"day": d.isoformat(), "rows": []}
        d += dt.timedelta(days=1)
    for (day, cc), n in tot.items():
        if day in out and cc:
            m, a = w.get((day, cc), (0, 0))
            rows = out[day]["rows"]
            if m:
                rows.append({"probe_cc": cc, "test_name": "web_connectivity", "measurement_count": m, "anomaly_count": a})
            if n - m > 0:
                rows.append({"probe_cc": cc, "test_name": "other", "measurement_count": n - m, "anomaly_count": 0})
    return out


def ucdp_plan(page):
    """UCDP's downloads page -> {month: file url}: the newest yearly release for every month it covers (1989 to the end of the
    year before its own), then candidate files for the months after it, a single month's file before a file of several."""
    plan = {}
    years = [int(y) for y in UCDP_YEARLY.findall(page)]
    if years:
        y = max(years)
        url = f"https://ucdp.uu.se/downloads/ged/ged{y:02d}1-csv.zip"
        for yr in range(1989, 2000 + y):
            for m in range(1, 13):
                plan[f"{yr}-{m:02d}"] = url
    for m in UCDP_MONTH.finditer(page):
        if 1 <= int(m.group(2)) <= 12:
            plan.setdefault(f"20{m.group(1)}-{int(m.group(2)):02d}", m.group(0))
    for m in UCDP_SPAN.finditer(page):
        a, b = (2000 + int(m.group(1))) * 12 + int(m.group(2)) - 1, (2000 + int(m.group(3))) * 12 + int(m.group(4)) - 1
        for k in range(a, min(b, a + 24) + 1):
            plan.setdefault(f"{k // 12}-{k % 12 + 1:02d}", m.group(0))
    return plan


def ucdp_rows(raw):
    """A downloaded UCDP file (the yearly zip or a candidate CSV) -> its events, as dicts, read as a stream."""
    if raw[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(raw))
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        yield from csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig", newline=""))
    else:
        yield from csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))


def ucdp_fill(base, todo, get, get_bytes, locate, named, log):
    """The UCDP days in `todo` that UCDP's downloads cover, each file read once. -> days written."""
    plan = ucdp_plan(get(UCDP_DOWNLOADS, raw=True, retries=2, timeout=60))
    want = {}
    for d in todo:
        if d[:7] in plan:
            want.setdefault(plan[d[:7]], set()).add(d[:7])
    left, n = set(todo), 0
    for url, months in sorted(want.items()):
        days = CS.from_ucdp(ucdp_rows(get_bytes(url)), sorted(months), locate, named)
        for d in sorted(days, reverse=True):
            if d in left:
                CS.append_backfill(base, "ucdp", d, days[d])
                left.discard(d)
                n += 1
        log(f"ucdp: {url.rsplit('/', 1)[-1]}, {len(months)} months read")
    if left:
        log(f"ucdp: {len(left)} days not published yet (from {min(left)})")
    return n


def portwatch_fill(base, todo, get, iso3, log, stop):
    """The PortWatch days in `todo`, read a year at a time (every country, a page of rows at a time), newest year first, until
    `stop`. A day in a year read with no row is marked as not in the archive; a year that comes back empty is left to do.
    -> days written."""
    import lake
    import sources as S
    left, n = set(todo), 0
    for year in sorted({d[:4] for d in todo}, reverse=True):
        if time.time() >= stop:
            break
        rows, off = [], 0
        while True:
            q = urllib.parse.urlencode({"where": f"date >= DATE '{year}-01-01' AND date < DATE '{int(year) + 1}-01-01'",
                                        "outFields": "date,ISO3,portcalls", "returnGeometry": "false",
                                        "orderByFields": "date ASC,ISO3 ASC", "resultOffset": off,
                                        "resultRecordCount": lake.PORTWATCH_PAGE, "f": "json"})
            p = S._arcgis(get(lake.PORTWATCH + q, retries=2, timeout=120) or {})
            got = p.get("features") or []
            for f in got:
                a = f.get("attributes") or {}
                d = a.get("date")
                if isinstance(d, (int, float)):
                    d = dt.datetime.fromtimestamp(d / 1000, dt.timezone.utc).date().isoformat()
                rows.append([str(d)[:10], a.get("ISO3"), a.get("portcalls")])
            if not got or not p.get("exceededTransferLimit"):
                break
            off += len(got)
            time.sleep(PAUSE["portwatch"])
        if not rows:   # an empty year is a fault, not a year without ships: left to do
            log(f"portwatch: {year} came back empty, left for the next run")
            continue
        days = CS.from_portwatch({"fields": ["portcalls"], "rows": rows}, iso3)
        for d in sorted((d for d in left if d[:4] == year), reverse=True):
            CS.append_backfill(base, "portwatch", d, days.get(d, {}), missing=d not in days)
            left.discard(d)
            n += 1
        log(f"portwatch: {year}, {len(rows)} rows, {sum(d[:4] == year for d in days)} days")
    return n


# ---- the run ----------------------------------------------------------------------------------------------------

class Missing(Exception):
    """The archive has no file for the day (HTTP 404)."""


def _gone(e):
    return str(e).startswith("HTTP 404") or " 404" in str(e)[:40]


def run(sources, minutes, base=None, now=None, get=None, get_bytes=None, key=None, years=None, rows=None, rings=None, log=print):
    """Read archived days, newest first, until each source is done or its share of `minutes` is spent. -> {source: days}."""
    import countries as K
    import countrydata as D
    import lake
    import sources as S
    base = base or CS.root()
    now = now or dt.datetime.now(dt.timezone.utc)
    get = get or S.get
    get_bytes = get_bytes or (lambda u: lake.fetch_bytes(u, retries=2, timeout=180))
    key = key if key is not None else os.environ.get("FIRMS_MAP_KEY", "")
    if rows is None:
        import geo
        rows = K.load()
        rings = D.shapes(geo.load(), rows)
    fips = {r["fips"]: r["iso2"] for r in rows if r.get("fips")}
    locate = CS.locator(rows, rings or {})
    live = CS._live_days(base)
    named = CS.ucdp_namer(rows)
    end = time.time() + minutes * 60
    done_n, avail, centre = {}, None, None
    for i, src in enumerate(sources):
        share = (end - time.time()) / (len(sources) - i)   # a source that finishes early leaves its time to the rest
        stop = time.time() + share
        todo = days_todo(src, now, CS.backfilled(base, src), live.get(src, set()), years)
        log(f"{src}: {len(todo)} days to read" + (f", from {todo[0]} back to {todo[-1]}" if todo else ""))
        if not todo:
            continue
        if src.startswith("firms"):
            if not key:
                log(f"{src}: FIRMS_MAP_KEY is not set, skipped")
                continue
            try:
                avail = avail or firms_avail(key, get)
            except Exception as e:
                log(f"{src}: FIRMS's list of dates could not be read: {lake.scrub(str(e).split(' @ ')[0], [key])[:120]}")
                continue
        if src == "gpsjam" and centre is None:
            try:
                import h3
                centre = getattr(h3, "cell_to_latlng", None) or h3.h3_to_geo
            except ImportError:
                log("gpsjam: the h3 package is not installed, skipped")
                continue
        if src == "ucdp":   # a few whole files, not a day at a time
            try:
                done_n[src] = ucdp_fill(base, todo, get, get_bytes, locate, named, log)
            except Exception as e:   # tried again on the next run
                log(f"ucdp: {str(e)[:120]}")
            continue
        if src == "portwatch":   # a year of every country at a time
            try:
                done_n[src] = portwatch_fill(base, todo, get, {r["iso3"]: r["iso2"] for r in rows}, log, stop)
            except Exception as e:   # tried again on the next run
                log(f"portwatch: {str(e)[:120]}")
            continue
        n, errors = 0, 0
        while todo and time.time() < stop:
            if src == "ooni":   # a month at a time, newest month first
                day = todo[0]
                first = max(day[:8] + "01", FIRST["ooni"])
                until = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
                try:
                    got = ooni_month(first, until, get)
                except Exception as e:
                    log(f"ooni {first}..{day}: {str(e)[:120]}")
                    break
                for d in sorted(got, reverse=True):
                    if d in todo:
                        CS.append_backfill(base, src, d, CS.derive("ooni", got[d], fips, locate)[1])
                        todo.remove(d)
                        n += 1
                time.sleep(PAUSE[src])
                continue
            day = todo.pop(0)
            try:
                if src == "gdelt":
                    payload = gdelt_day(day, get_bytes)
                elif src == "gdelt_tr":
                    try:
                        payload = gdelt_tr_day(day, get_bytes)
                    except lake.GdeltDayMissing:
                        raise Missing(day) from None
                elif src == "gpsjam":
                    payload = gpsjam_day(day, get)
                else:
                    payload = firms_day(src, day, key, avail, get)
                    if payload is None:
                        raise Missing(day)
                CS.append_backfill(base, src, day, CS.derive(src, payload, fips, locate, centre)[1])
                n += 1
            except Missing:
                CS.append_backfill(base, src, day, {}, missing=True)
            except Exception as e:
                if _gone(e):
                    CS.append_backfill(base, src, day, {}, missing=True)
                else:   # tried again on the next run
                    errors += 1
                    log(f"{src} {day}: {lake.scrub(str(e), [key] if key else [])[:120]}")
                    if errors >= 5:
                        log(f"{src}: five errors this run, stopped until the next one")
                        break
            time.sleep(PAUSE[src])
        done_n[src] = n
        log(f"{src}: {n} days read this run, {len(todo)} left")
    return done_n


def status(base=None, now=None):
    base = base or CS.root()
    now = now or dt.datetime.now(dt.timezone.utc)
    live = CS._live_days(base)
    for src in FIRST:
        done = CS.backfilled(base, src)
        todo = days_todo(src, now, done, live.get(src, set()))
        print(f"{src:10s} {sum(v == '*' for v in done.values()):5d} read, {sum(v == '-' for v in done.values()):4d} not in the "
              f"archive, {len(todo):5d} to go" + (f" (oldest read {min(done)})" if done else ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "status"])
    ap.add_argument("--source", default="", help="a comma list of sources, or blank for all: " + ", ".join(FIRST))
    ap.add_argument("--years", default="", help="e.g. 2019-2022; blank for every year")
    ap.add_argument("--minutes", type=float, default=40)
    a = ap.parse_args()
    if a.cmd == "status":
        status()
    else:
        ys = tuple(int(x) for x in a.years.split("-")) if a.years else None
        every = ["ooni", "gpsjam", "gdelt", "gdelt_tr", "firms_n20", "firms_n21", "ucdp"]
        run(a.source.split(",") if a.source else every, a.minutes, years=(ys[0], ys[-1]) if ys else None)
