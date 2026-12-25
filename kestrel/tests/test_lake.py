"""Dated snapshots of public feeds (lake.py). Run with test_kestrel.py.
Fixtures copy the shape of real responses read on 11 December 2026 (GDACS, USGS, WHO, FCDO, Germany, IODA) and the Radar docs."""
import csv
import datetime as dt
import gzip
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lake as L  # noqa: E402

NOW = dt.datetime(2026, 12, 11, 21, 0, 5, tzinfo=dt.timezone.utc)


def _gdacs_feature(i, level="Green", kind="EQ"):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [157.5, 50.9]},
            "properties": {"eventtype": kind, "eventid": i, "episodeid": i * 10, "alertlevel": level, "country": "Russia",
                           "fromdate": "2026-12-05T13:56:08", "htmldescription": "<b>long</b>", "icon": "x.png", "iconoverall": "y.png",
                           "severitydata": {"severity": 4.9, "severityunit": "M"}}}


class _TmpLake:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = L.ROOT
        L.ROOT = self.tmp.name

    def tearDown(self):
        L.ROOT = self.old
        self.tmp.cleanup()


class FakeStore:
    def __init__(self, fail=False):
        self.puts, self.fail = [], fail

    def put(self, tag, source, name, gz):
        if self.fail:
            raise RuntimeError("HTTP 502")
        self.puts.append((tag, source, name, gz))


class LakeFetchers(unittest.TestCase):
    def test_gdacs_pages_until_a_short_page_and_trims(self):
        calls = []

        def get(url, **k):
            calls.append(url)
            page = int(url.rsplit("=", 1)[1])
            if "alertlevel=Green;Orange;Red" in url:
                return {"features": [_gdacs_feature(page * 1000 + i) for i in range(100 if page < 3 else 7)]}
            return {"features": [_gdacs_feature(1000, "Orange", "DR")]}
        payload, rows = L.fetch_gdacs(get, NOW)
        self.assertEqual(len(payload["all_levels_7d"]), 207)
        self.assertEqual(len(payload["orange_red_90d"]), 1)
        self.assertEqual(rows, 208)   # the drought is its own event (type DR)
        self.assertIn("fromDate=2026-12-04&toDate=2026-12-11", calls[0])
        self.assertIn("fromDate=2026-09-12", calls[-1])
        p = payload["all_levels_7d"][0]["properties"]
        self.assertNotIn("htmldescription", p)
        self.assertNotIn("icon", p)
        self.assertEqual(p["alertlevel"], "Green")

    def test_gdacs_error_on_first_page_raises_but_not_past_the_end(self):
        def dead(url, **k):
            raise RuntimeError("HTTP Error 503")
        with self.assertRaises(RuntimeError):
            L.fetch_gdacs(dead, NOW)

        def full_then_error(url, **k):
            if url.endswith("pagenumber=1"):
                return {"features": [_gdacs_feature(i) for i in range(100)]}
            raise RuntimeError("no such page")
        payload, rows = L.fetch_gdacs(full_then_error, NOW)
        self.assertEqual(len(payload["all_levels_7d"]), 100)

    def test_usgs_drops_the_generated_time_so_copies_compare(self):
        def get(url, gen=[0], **k):
            gen[0] += 1
            return {"metadata": {"generated": 1797022500000 + gen[0], "count": 2, "title": "USGS"},
                    "features": [{"id": "us7000a", "properties": {"mag": 5.1, "alert": "green"}},
                                 {"id": "us7000b", "properties": {"mag": 6.4, "alert": "yellow"}}]}
        a, rows = L.fetch_usgs(get, NOW)
        b, _ = L.fetch_usgs(get, NOW)
        self.assertEqual(rows, 2)   # the same quakes in both lists count once
        self.assertNotIn("generated", a["4.5_day"]["metadata"])
        self.assertEqual(L.snapshot(a)[1], L.snapshot(b)[1])

    def test_ioda_window_and_error(self):
        seen = []

        def get(url, **k):
            seen.append(url)
            return {"data": [{"location": "asn/131", "start": 1797000000, "duration": 3600, "datasource": "bgp", "score": 12}],
                    "error": None}
        payload, rows = L.fetch_ioda(get, NOW)
        self.assertEqual(rows, 1)
        self.assertEqual(payload["until"] - payload["from"], 2 * 86400)
        self.assertFalse(payload["truncated"])
        self.assertIn("limit=5000", seen[0])
        with self.assertRaisesRegex(RuntimeError, "IODA error"):
            L.fetch_ioda(lambda url, **k: {"data": [], "error": "bad range"}, NOW)

    def test_radar_needs_its_key_and_counts_both_lists(self):
        with self.assertRaises(L.NoKey):
            L.fetch_radar(lambda *a, **k: {}, NOW, token="")
        hdrs = []

        def get(url, headers=None, **k):
            hdrs.append(headers)
            if "annotations/outages" in url:
                return {"success": True, "result": {"annotations": [{"locations": ["UA"], "eventType": "OUTAGE"}] * 3}}
            return {"success": True, "result": {"trafficAnomalies": [{"status": "VERIFIED"}] * 2, "meta": {}}}
        payload, rows = L.fetch_radar(get, NOW, token="t0k")
        self.assertEqual(rows, 5)
        self.assertEqual(set(payload), {"outages", "anomalies"})
        self.assertTrue(all(h["Authorization"].startswith("Bearer ") for h in hdrs))
        with self.assertRaisesRegex(RuntimeError, "Radar"):
            L.fetch_radar(lambda *a, **k: {"success": False, "errors": [{"code": 10000}]}, NOW, token="t0k")

    def test_who_asks_for_the_light_fields_only(self):
        seen = []

        def get(url, **k):
            seen.append(url)
            return {"value": [{"DonId": "2026-DON632", "LastModified": "2026-12-04T20:29:23Z", "Title": "Ebola"}]}
        payload, rows = L.fetch_who(get, NOW)
        self.assertEqual(rows, 1)
        self.assertIn("$select=Id,DonId,UrlName,Title,PublicationDateAndTime,LastModified,Summary", seen[0])
        self.assertIn("$orderby=PublicationDateAndTime%20desc", seen[0])

    def test_fcdo_reads_each_country_and_tolerates_a_few_failures(self):
        kids = [{"base_path": f"/foreign-travel-advice/c{i}", "details": {"country": {"name": f"C{i}", "slug": f"c{i}"}}}
                for i in range(20)]

        def get(url, **k):
            if url == L.FCDO:
                return {"links": {"children": kids + [{"base_path": "/elsewhere"}]}}
            if url.endswith("/c3"):
                raise RuntimeError("HTTP 500")
            return {"title": "X", "public_updated_at": "2026-12-10T09:00:00Z", "updated_at": "2026-12-10T09:00:01Z",
                    "details": {"alert_status": ["avoid_all_travel_to_parts"], "change_description": "Latest update: ...",
                                "parts": [{"body": "x" * 1000}]}}
        payload, rows = L.fetch_travel_uk(get, NOW, sleep=lambda s: None)
        self.assertEqual(rows, 19)
        self.assertEqual(payload["failed"], ["/foreign-travel-advice/c3"])
        c = payload["countries"][0]
        self.assertEqual(c["alert_status"], ["avoid_all_travel_to_parts"])
        self.assertEqual(c["country"]["slug"], "c0")
        self.assertNotIn("parts", c)

        def mostly_down(url, **k):
            if url == L.FCDO:
                return {"links": {"children": kids}}
            raise RuntimeError("HTTP 503")
        with self.assertRaisesRegex(RuntimeError, "20 of 20"):
            L.fetch_travel_uk(mostly_down, NOW, sleep=lambda s: None)

    def test_the_build_counts_uk_advice_updates_from_the_lake_as_it_did_from_each_page(self):
        import catalog
        import sources as S
        today = dt.date.today()
        hist = {"israel": [f"{today - dt.timedelta(days=2)}T09:00:00Z", f"{today - dt.timedelta(days=2)}T15:30:00Z",
                           f"{today - dt.timedelta(days=40)}T08:00:00Z"],
                "lebanon": [f"{today - dt.timedelta(days=2)}T11:00:00Z"], "jordan": [], "egypt": [f"{today - dt.timedelta(days=1)}T10:00:00Z"]}
        kids = [{"base_path": f"/foreign-travel-advice/{c}"} for c in hist]

        def get(url, **k):
            if url == L.FCDO:
                return {"links": {"children": kids}}
            c = url.rsplit("/", 1)[-1]
            return {"title": c, "details": {"alert_status": [], "change_history": [{"public_timestamp": t, "note": "x"}
                                                                                   for t in hist[c]]}}
        payload, _ = L.fetch_travel_uk(get, NOW, sleep=lambda s: None)
        self.assertEqual(payload["countries"][0]["changes"], hist["israel"])
        saved_get, saved = S.get, dict(catalog._LAKE_UK)
        S.get = get
        catalog._LAKE_UK.clear()
        try:
            catalog.lake_uk(load=lambda: payload)
            fcdo = next(x for x in catalog.SERIES if x["id"] == "fcdo_israel")
            self.assertEqual(fcdo["fetch"](), S.fetch_fcdo(["israel", "lebanon", "jordan", "egypt"]))   # the same counts
            self.assertEqual(dict(fcdo["fetch"]())[(today - dt.timedelta(days=2)).isoformat()], 3.0)
            gulf = next(x for x in catalog.SERIES if x["id"] == "fcdo_gulf")
            with self.assertRaisesRegex(RuntimeError, "saudi-arabia"):
                gulf["fetch"]()                                  # a country the file has no history for: the fetch fails
            catalog._LAKE_UK.clear()
            catalog.lake_uk(load=lambda: {"countries": [{k: v for k, v in c.items() if k != "changes"} for c in payload["countries"]]})
            with self.assertRaises(RuntimeError):
                fcdo["fetch"]()                                  # a file stored before the change times were kept
            catalog._LAKE_UK.clear()
            tried = []
            with self.assertRaises(RuntimeError):
                catalog.lake_uk(load=lambda: tried.append(1) or {}["no file"])
            with self.assertRaises(RuntimeError):
                fcdo["fetch"]()                                  # the read failed this run: no second download
            self.assertEqual(tried, [1])
        finally:
            S.get = saved_get
            catalog._LAKE_UK.clear()
            catalog._LAKE_UK.update(saved)

    def test_travel_us_ca_de(self):
        p, rows = L.fetch_travel_us(lambda url, **k: [{"Title": "Ukraine - Level 4: Do Not Travel"}] * 3, NOW)
        self.assertEqual(rows, 3)
        with self.assertRaises(RuntimeError):
            L.fetch_travel_us(lambda url, **k: {"error": "x"}, NOW)
        p, rows = L.fetch_travel_ca(lambda url, **k: {"metadata": {"generated": {"timestamp": 1}, "x": 1},
                                                      "data": {"UA": {"advisory-state": 3}, "FR": {"advisory-state": 0}}}, NOW)
        self.assertEqual(rows, 2)
        self.assertNotIn("generated", p["metadata"])
        p, rows = L.fetch_travel_de(lambda url, **k: {"response": {
            "lastModified": 1797000000, "contentList": ["1", "2"],
            "1": {"countryCode": "UA", "warning": True}, "2": {"countryCode": "FR", "warning": False}}}, NOW)
        self.assertEqual(rows, 2)

    def test_select(self):
        self.assertEqual(L.select("fast"), ["gdacs", "usgs", "ioda", "radar"])
        self.assertIn("travel_uk", L.select("slow"))
        self.assertEqual(L.select("all"), list(L.SOURCES))
        self.assertEqual(L.select("usgs, who_don"), ["usgs", "who_don"])
        with self.assertRaises(SystemExit):
            L.select("nope")


def _gdelt_line(sqldate, cc, adm1, root, quad, arts=3, gs=-5.0, tone=-2.5):
    f = [""] * 58
    f[0], f[1], f[26], f[28], f[29], f[30], f[33], f[34], f[51], f[52] = "1", sqldate, root + "0", root, quad, str(gs), str(arts), str(tone), cc, adm1
    return "\t".join(f)


class LakeSecondWave(unittest.TestCase):
    FIRMS_CSV = ("latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight\n"
                 "48.51,37.99,330.1,0.4,0.4,2026-12-10,0042,N20,VIIRS,h,2.0NRT,290.1,12.5,N\n"
                 "48.62,37.80,320.0,0.4,0.4,2026-12-10,1102,N20,VIIRS,n,2.0NRT,288.0,3.5,D\n"
                 "-12.30,-60.10,310.0,0.4,0.4,2026-12-10,1720,N20,VIIRS,l,2.0NRT,285.0,1.0,D\n"
                 "10.00,10.00,310.0,0.4,0.4,2026-12-09,2350,N20,VIIRS,h,2.0NRT,285.0,9.0,N\n")

    def test_firms_grid_counts_yesterday_per_cell(self):
        rows, n = L.firms_grid(self.FIRMS_CSV, "2026-12-10")
        self.assertEqual(n, 3)                         # the 9 December point is left out
        self.assertEqual(rows[0][:2], [-12.5, -60.25])
        self.assertEqual(rows[1], [48.5, 37.75, 2, 1, 1, 16.0, 12.5])
        with self.assertRaisesRegex(RuntimeError, "not CSV"):
            L.firms_grid("Invalid MAP_KEY.", "2026-12-10")

    def test_firms_needs_its_key_and_never_leaks_it(self):
        f = L.SOURCES["firms_n20"][1]
        with self.assertRaises(L.NoKey):
            f(lambda *a, **k: "", NOW, key="")
        seen = []

        def get(url, **k):
            seen.append(url)
            return self.FIRMS_CSV
        payload, n = f(get, NOW, key="SECRETKEY123")
        self.assertEqual(n, 3)
        self.assertIn("/VIIRS_NOAA20_NRT/world/1/2026-12-10", seen[0])
        self.assertEqual(payload["fields"][0], "lat")
        # each detection too, for the map's fire layer: not the low-confidence one, not the 9 December one
        self.assertEqual(payload["point_fields"], ["lat", "lon", "hhmm", "frp", "daynight", "bright_ti4"])
        self.assertEqual(payload["points"], [[48.51, 37.99, "0042", 12.5, "N", 330.1], [48.62, 37.8, "1102", 3.5, "D", 320.0]])

        def boom(url, **k):
            raise RuntimeError("HTTP Error 500 body @ https://firms.modaps.eosdis.nasa.gov/api/area/csv/SECRETKEY123/V")
        with self.assertRaises(RuntimeError) as cm:
            f(boom, NOW, key="SECRETKEY123")
        self.assertNotIn("SECRETKEY", str(cm.exception))
        self.assertIn("500", str(cm.exception))

    def test_scrub_removes_env_keys(self):
        old = os.environ.get("UCDP_TOKEN")
        os.environ["UCDP_TOKEN"] = "tok-abcdef"
        try:
            self.assertEqual(L.scrub("refused tok-abcdef here"), "refused *** here")
        finally:
            if old is None:
                del os.environ["UCDP_TOKEN"]
            else:
                os.environ["UCDP_TOKEN"] = old

    def test_gdelt_counts_by_region_and_root_code(self):
        text = "\n".join([_gdelt_line("20261210", "UP", "UP14", "19", "4"), _gdelt_line("20261210", "UP", "UP14", "19", "4", arts=5, gs=-9.0),
                          _gdelt_line("20261209", "SU", "SU01", "14", "3"), "short\tline"])
        rows, n = L.gdelt_counts(text)
        self.assertEqual(n, 3)
        self.assertEqual(rows[-1], ["20261210", "UP", "UP14", "19", "4", 2, 8, -7.0, -2.5])
        with self.assertRaisesRegex(RuntimeError, "malformed"):
            L.gdelt_counts("a\tb\nc\td")

    def test_gdelt_reads_the_zip_for_yesterday(self):
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("20261210.export.CSV", _gdelt_line("20261210", "UP", "UP14", "19", "4") + "\n")
        urls = []
        payload, n = L.fetch_gdelt(None, NOW, fetch=lambda url: urls.append(url) or buf.getvalue())
        self.assertEqual(urls, ["http://data.gdeltproject.org/events/20261210.export.CSV.zip"])
        self.assertEqual((n, payload["day"], payload["file"]), (1, "2026-12-10", "20261210.export.CSV"))

    def test_gdelt_reads_the_day_before_when_yesterday_is_not_out(self):
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("20261209.export.CSV", _gdelt_line("20261209", "UP", "UP14", "19", "4") + "\n")
        urls = []

        def fetch(url):
            urls.append(url)
            if "20261210" in url:
                raise RuntimeError("HTTP 404 @ data.gdeltproject.org")
            return buf.getvalue()
        payload, n = L.fetch_gdelt(None, NOW, fetch=fetch)
        self.assertEqual([u.rsplit("/", 1)[1] for u in urls], ["20261210.export.CSV.zip", "20261209.export.CSV.zip"])
        self.assertEqual((n, payload["day"]), (1, "2026-12-09"))
        with self.assertRaisesRegex(RuntimeError, "HTTP 500"):
            L.fetch_gdelt(None, NOW, fetch=lambda url: (_ for _ in ()).throw(RuntimeError("HTTP 500 @ data.gdeltproject.org")))

    def test_gpsjam_ooni_hdx(self):
        seen = []
        p, n = L.fetch_gpsjam(lambda url, **k: seen.append(url) or "hex,count_good_aircraft,count_bad_aircraft\n841f053ffffffff,30,12\n", NOW)
        self.assertEqual((n, p["cells"][0], p["day"]), (1, ["841f053ffffffff", 30, 12], "2026-12-09"))
        with self.assertRaises(RuntimeError):
            L.fetch_gpsjam(lambda url, **k: "<html>", NOW)
        p, n = L.fetch_ooni(lambda url, **k: seen.append(url) or {"result": [{"probe_cc": "IR", "test_name": "web_connectivity",
                                                                               "anomaly_count": 9, "measurement_count": 50}]}, NOW)
        self.assertEqual(n, 1)
        self.assertIn("axis_x=probe_cc&axis_y=test_name", seen[-1])

        def hdx(url, **k):
            if "package_show" in url:
                return {"result": {"resources": [{"format": "JSON", "url": "u0"}, {"format": "CSV", "url": "https://x/signals.csv", "name": "signals"}]}}
            return "iso3,indicator_id,date\nSDN,ipc,2026-12-01\nHTI,acled,2026-12-03\n"
        p, n = L.fetch_hdx_signals(hdx, NOW)
        self.assertEqual((n, p["rows"][0]["iso3"], p["resource"]), (2, "SDN", "signals"))

        def hdx2(url, **k):   # the location list comes first in the package, as on 18 Dec 2026
            if "package_show" in url:
                return {"result": {"resources": [
                    {"format": "CSV", "url": "https://x/hdx_signals_location_metadata.csv", "name": "hdx_signals_location_metadata.csv"},
                    {"format": "CSV", "url": "https://x/hdx_signals.csv", "name": "hdx_signals.csv"}]}}
            seen.append(url)
            return "iso3,indicator_id,date,alert_level\nSDN,ipc,2026-12-01,High concern\n"
        p, n = L.fetch_hdx_signals(hdx2, NOW)
        self.assertEqual((n, p["resource"], seen[-1]), (1, "hdx_signals.csv", "https://x/hdx_signals.csv"))
        with self.assertRaises(RuntimeError):     # a file without country codes is not stored
            L.fetch_hdx_signals(lambda url, **k: hdx2(url) if "package_show" in url else "location,lat\nSudan,15\n", NOW)

    def test_views_finds_the_newest_run_and_follows_pages(self):
        err = ('{"detail":[{"loc":["path","run"],"msg":"value is not a valid enumeration member; permitted: '
               "'d_2021_02_01', 'fatalities001_2022_06_t01', 'fatalities002_2026_10_t01', 'fatalities002_2026_11_t01'\"}]}")
        self.assertEqual(L.views_latest(err), "fatalities002_2026_11_t01")
        self.assertIsNone(L.views_latest("<html>no runs</html>"))
        bodies = {L.VIEWS_API: "<html>index</html>", L.VIEWS_API + "current/cm/sb": err}
        first = L.VIEWS_API + "fatalities002_2026_11_t01/cm/sb?pagesize=1000"
        pages = {first: {"data": [{"isoab": "UKR"}] * 2, "next_page": "p2", "start_date": 557},
                 "p2": {"data": [{"isoab": "SDN"}], "next_page": ""}}
        p, n = L.fetch_views(lambda url, **k: pages[url], NOW, body=lambda url: bodies[url])
        self.assertEqual((n, p["meta"]["start_date"], p["meta"]["run"]), (3, 557, "fatalities002_2026_11_t01"))
        with self.assertRaisesRegex(RuntimeError, "no fatalities run"):
            L.fetch_views(lambda url, **k: {}, NOW, body=lambda url: "nothing")

    def test_ucdp_candidate_finds_the_newest_release(self):
        calls = []

        def get(url, headers=None, **k):
            calls.append(url)
            v = url.split("/gedevents/")[1].split("?")[0]
            if v not in ("26.0.10", "26.0.11"):
                raise RuntimeError("HTTP Error 404")
            if "pagesize=1&" in url:
                return {"Result": [{"id": 1}]}
            page = int(url.rsplit("page=", 1)[1])
            return {"Result": [{"id": page}] * 3, "NextPageUrl": "next" if page == 0 else ""}
        with self.assertRaises(L.NoKey):
            L.fetch_ucdp_candidate(get, NOW, token="")
        p, n = L.fetch_ucdp_candidate(get, NOW, token="t")
        self.assertEqual((p["version"], n), ("26.0.11", 6))
        self.assertTrue(calls[0].endswith("26.0.14?pagesize=1&page=0"))

    def test_reliefweb_needs_an_app_name(self):
        with self.assertRaises(L.NoKey):
            L.fetch_reliefweb(lambda *a, **k: {}, NOW, appname="")
        p, n = L.fetch_reliefweb(lambda url, **k: {"data": [{"id": 1}]}, NOW, appname="kestrel-x")
        self.assertEqual((n, set(p)), (2, {"disasters", "reports"}))

    def test_daily_group(self):
        self.assertEqual(L.select("daily"), ["firms_n20", "firms_n21", "gdelt", "gdelt_tr", "gpsjam", "ooni", "entsoe"])


def _gdelt2_line(sqldate, cc, adm1, root, quad, arts=3, gs=-5.0, tone=-2.5):
    """A GDELT 2.0 events line: 61 columns, ActionGeo's country and region at 53 and 54 (52 is its full name)."""
    f = [""] * 61
    f[0], f[1], f[26], f[28], f[29], f[30], f[33], f[34], f[52], f[53], f[54] = (
        "1", sqldate, root + "0", root, quad, str(gs), str(arts), str(tone), "Bamako, Mali", cc, adm1)
    return "\t".join(f)


def _zip(name, text):
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, text)
    return buf.getvalue()


class LakeThirdWave(unittest.TestCase):
    """Translated GDELT, conflictforecast.org and the JWC listed areas (December 2026; docs/LAKE.md). Shapes as read on
    14 December 2026."""

    def test_gdelt_tr_reads_the_96_files_of_yesterday_with_the_2_0_columns(self):
        urls = []

        def fetch(url):
            urls.append(url)
            slot = url.rsplit("/", 1)[1].split(".")[0]
            return _zip(slot + ".translation.export.CSV", _gdelt2_line("20261210", "ML", "ML08", "19", "4") + "\n")
        payload, n = L.fetch_gdelt_tr(None, NOW, fetch=fetch)
        self.assertEqual(len(urls), 96)
        self.assertEqual(urls[0], "http://data.gdeltproject.org/gdeltv2/20261210000000.translation.export.CSV.zip")
        self.assertTrue(urls[-1].endswith("/20261210234500.translation.export.CSV.zip"))
        self.assertEqual((n, payload["day"], payload["files"], payload["missing"]), (96, "2026-12-10", 96, []))
        self.assertEqual(payload["rows"], [["20261210", "ML", "ML08", "19", "4", 96, 288, -5.0, -2.5]])
        self.assertEqual(payload["fields"], L.GDELT_FIELDS)

    def test_gdelt_tr_skips_a_few_missing_slots_but_not_a_missing_day(self):
        def some(url):
            if url.split("/")[-1].startswith(("2026121000", "2026121001")):     # 8 slots in the first two hours
                raise RuntimeError("HTTP 404 @ data.gdeltproject.org")
            return _zip("x.CSV", _gdelt2_line("20261210", "ML", "ML08", "19", "4") + "\n")
        payload, n = L.fetch_gdelt_tr(None, NOW, fetch=some)
        self.assertEqual((n, payload["files"], len(payload["missing"])), (88, 88, 8))

        def morning(url):
            if url.split("/")[-1][8:10] >= "12":
                raise RuntimeError("HTTP 404 @ data.gdeltproject.org")
            return _zip("x.CSV", _gdelt2_line("20261210", "ML", "ML08", "19", "4") + "\n")
        with self.assertRaisesRegex(RuntimeError, "48 of 96 files missing"):
            L.fetch_gdelt_tr(None, NOW, fetch=morning)
        with self.assertRaisesRegex(RuntimeError, "HTTP 500"):
            L.fetch_gdelt_tr(None, NOW, fetch=lambda url: (_ for _ in ()).throw(RuntimeError("HTTP 500 @ data.gdeltproject.org")))

    def test_gdelt_1_0_lines_do_not_count_as_2_0(self):
        with self.assertRaisesRegex(RuntimeError, "malformed"):
            L.fetch_gdelt_tr(None, NOW, fetch=lambda url: _zip("x.CSV", _gdelt_line("20261210", "ML", "ML08", "19", "4") + "\n"))

    CF_CSV = ("isocode,period,ons_armedconf_12_target,ons_armedconf_12_text,ons_armedconf_12_hist,ons_armedconf_12_all,"
              "ons_armedconf_12_naive,fatalities_UCDP,armedconf,stock_topic_0\n"
              "MLI,202609,,0.61,0.70,0.72,1.0,40.0,1,0.1\n"
              "MLI,202610,,0.63,0.71,0.74,1.0,52.0,1,0.1\n"
              "NOR,202610,,0.001,0.002,0.001,0.0,0.0,0,0.2\n")

    def test_conflictforecast_keeps_each_files_newest_month_and_its_forecasts(self):
        listing = [{"name": "conflictforecast_ons_armedconf_12.csv", "publicUrl": "https://files.example/a.csv", "updatedOn": 1795684844912},
                   {"name": "conflictforecast_grid_risk.csv", "publicUrl": "https://files.example/grid.csv", "updatedOn": 1}]
        asked = []

        def get(url, raw=False, **k):
            asked.append(url)
            return self.CF_CSV if raw else listing
        payload, n = L.fetch_conflictforecast(get, NOW)
        self.assertNotIn("https://files.example/grid.csv", asked)
        f = payload["files"]["conflictforecast_ons_armedconf_12.csv"]
        self.assertEqual((n, f["period"], f["updated_ms"]), (2, "202610", 1795684844912))
        self.assertEqual(f["fields"], ["isocode", "period", "ons_armedconf_12_target", "ons_armedconf_12_text", "ons_armedconf_12_hist",
                                       "ons_armedconf_12_all", "ons_armedconf_12_naive", "fatalities_UCDP"])
        self.assertEqual(f["rows"][0], ["MLI", "202610", "", "0.63", "0.71", "0.74", "1.0", "52.0"])

    def test_conflictforecast_refuses_an_empty_listing_or_a_file_that_is_not_its_csv(self):
        with self.assertRaisesRegex(RuntimeError, "lists no country files"):
            L.fetch_conflictforecast(lambda url, **k: [], NOW)
        with self.assertRaisesRegex(RuntimeError, "no isocode"):
            L.cf_latest("<html>maintenance</html>")

    JWC_HTML = ('<p>The committee last reviewed the areas in <strong>September 2026</strong>.</p>'
                '<a href="https://lmalloyds.com/wp-content/uploads/2026/03/JWLA-033-Gulf.pdf">old</a>'
                '<a href="https://lmalloyds.com/wp-content/uploads/2026/09/JWLA-035-Black-Sea.pdf">JWLA-035</a>')

    def test_jwc_keeps_the_newest_circulars_reference_and_hash(self):
        got = []
        payload, n = L.fetch_jwc(lambda url, **k: self.JWC_HTML, NOW, fetch=lambda url: got.append(url) or b"%PDF-1.7 listed")
        self.assertEqual(got, ["https://lmalloyds.com/wp-content/uploads/2026/09/JWLA-035-Black-Sea.pdf"])
        self.assertEqual((n, payload["ref"], payload["reviewed"], payload["bytes"]), (1, "JWLA-035", "September 2026", 15))
        self.assertEqual(len(payload["sha256"]), 64)
        self.assertEqual(set(payload), {"ref", "url", "bytes", "sha256", "reviewed"})    # the circular itself is not copied

    def test_jwc_refuses_a_page_with_no_circular_or_a_link_that_is_not_a_pdf(self):
        with self.assertRaisesRegex(RuntimeError, "links no JWLA"):
            L.fetch_jwc(lambda url, **k: "<p>moved</p>", NOW, fetch=lambda url: b"")
        with self.assertRaisesRegex(RuntimeError, "not a PDF"):
            L.fetch_jwc(lambda url, **k: self.JWC_HTML, NOW, fetch=lambda url: b"<html>login</html>")

    def test_portwatch_asks_a_week_of_every_country_at_a_time_and_waits_out_the_quota(self):
        asked, wheres, quota = [], [], {"left": L.PORTWATCH_WAITS}
        e0 = int(dt.datetime(2026, 11, 20, tzinfo=dt.timezone.utc).timestamp() * 1000)

        def get(url, **k):
            q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
            since, off = q["where"][14:24], int(q["resultOffset"])
            asked.append((since, off))
            wheres.append(q["where"])
            if since == "2026-11-13" and quota["left"]:
                quota["left"] -= 1
                return {"error": {"code": 429, "message": "Unable to perform query. Too many requests."}}
            if since != "2026-11-20":
                return {"features": []}
            feats = [{"attributes": {"date": e0 + 86400000 * (i // 2), "ISO3": ("COD", "IRN")[i % 2], "portcalls": i}}
                     for i in range(6)]
            return {"features": feats[off:off + 4], "exceededTransferLimit": off + 4 < len(feats)}
        payload, n = L.fetch_portwatch(get, NOW, pause=0, wait=0)
        self.assertEqual(asked[0][0], "2026-12-11")        # the newest week first, cut at tomorrow
        self.assertEqual(wheres[0], "date >= DATE '2026-12-11' AND date < DATE '2026-12-12'")
        self.assertEqual(asked[-1], ("2026-11-06", 0))     # back to five weeks before today
        self.assertEqual([x for x in asked if x[0] == "2026-11-13"], [("2026-11-13", 0)] * (L.PORTWATCH_WAITS + 1))
        self.assertEqual([x for x in asked if x[0] == "2026-11-20"], [("2026-11-20", 0), ("2026-11-20", 4)])   # a page at a time
        self.assertEqual((n, payload["fields"], payload["faults"]), (6, ["portcalls"], {}))
        self.assertEqual(payload["rows"][:3], [["2026-11-20", "COD", 0], ["2026-11-20", "IRN", 1], ["2026-11-21", "COD", 2]])
        quota["left"] = L.PORTWATCH_WAITS + 1     # still spent after the last wait: that week is a fault, the rest go on
        payload, n = L.fetch_portwatch(get, NOW, pause=0, wait=0)
        self.assertEqual((n, list(payload["faults"])), (6, ["2026-11-13"]))
        with self.assertRaisesRegex(RuntimeError, "not asked: out of time"):   # out of time before any week was read
            L.fetch_portwatch(get, NOW, pause=0, wait=0, spend=-1)
        with self.assertRaisesRegex(RuntimeError, "every week failed"):
            L.fetch_portwatch(lambda url, **k: {"error": {"code": 500, "message": "down"}}, NOW, pause=0, wait=0)


class LakeFourthWave(unittest.TestCase):
    """ENTSO-E's actual total load and IOM's DTM displacement rounds (December 2026; docs/LAKE.md). Shapes from ENTSO-E's
    Transparency Platform guide and IOM's dtmapi package, read on 15 December 2026; not yet read live."""

    LOAD = ("<GL_MarketDocument><TimeSeries><Period><timeInterval><start>2026-12-10T00:00Z</start><end>2026-12-11T00:00Z</end>"
            "</timeInterval><resolution>PT60M</resolution>"
            + "".join(f"<Point><position>{i}</position><quantity>{q}</quantity></Point>" for i, q in ((1, 500), (13, 1000)))
            + "</Period></TimeSeries></GL_MarketDocument>")

    def test_entsoe_load_repeats_a_missing_point_and_weighs_each_slot_by_its_length(self):
        self.assertEqual(L.entsoe_load(self.LOAD, "2026-12-10", "2026-12-10"), {"2026-12-10": (750.0, 500.0, 24.0)})
        quarter = ("<Period><timeInterval><start>2026-12-10T22:00Z</start><end>2026-12-11T00:00Z</end></timeInterval>"
                   "<resolution>PT15M</resolution><Point><position>1</position><quantity>2000</quantity></Point></Period>")
        got = L.entsoe_load(self.LOAD.replace("</TimeSeries>", "</TimeSeries><TimeSeries>" + quarter + "</TimeSeries>"),
                            "2026-12-10", "2026-12-10")
        self.assertEqual(got["2026-12-10"], (round((500 * 12 + 1000 * 10 + 2000 * 2) / 24, 1), 500.0, 24.0))   # the later report wins its slots
        self.assertEqual(L.entsoe_load(self.LOAD, "2026-12-11", "2026-12-11"), {})
        self.assertEqual(L.entsoe_load("<Acknowledgement_MarketDocument/>", "2026-12-10", "2026-12-10"), {})

    def test_entsoe_lists_an_area_that_reported_nothing_and_never_keeps_the_token(self):
        asked = []

        def get(url, raw=False, **k):
            q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
            asked.append(q)
            if q["outBiddingZone_Domain"] == L.ENTSOE_AREAS["MT"]:
                raise RuntimeError("HTTP Error 400: Bad Request <?xml version=\"1.0\"?><Acknowledgement_MarketDocument @ https://web-api")
            if q["outBiddingZone_Domain"] == L.ENTSOE_AREAS["XK"]:
                raise RuntimeError("HTTP Error 503: Service Unavailable token-1234-abcd @ https://web-api")
            return self.LOAD
        payload, n = L.fetch_entsoe(get, NOW, token="token-1234-abcd", pause=0)
        self.assertEqual(len(asked), len(L.ENTSOE_AREAS))
        self.assertEqual((asked[0]["documentType"], asked[0]["processType"]), ("A65", "A16"))
        self.assertEqual((asked[0]["periodStart"], asked[0]["periodEnd"]), ("202612100000", "202612110000"))   # yesterday, UTC
        self.assertEqual((n, payload["day"], payload["areas"]["DE"]), (len(L.ENTSOE_AREAS) - 2, "2026-12-10", [750.0, 500.0, 24.0]))
        self.assertTrue(payload["missing"]["MT"].startswith("nothing reported"))
        self.assertIn("503", payload["missing"]["XK"])
        self.assertNotIn("token-1234-abcd", json.dumps(payload))
        self.assertEqual(L.fetch_entsoe(get, NOW, token="token-1234-abcd", pause=0, at_once=1), (payload, n))   # side by side, same file
        self.assertEqual(list(payload["areas"])[:3], ["AL", "AT", "BA"])                                           # in the list's order
        with self.assertRaisesRegex(RuntimeError, "every area failed") as e:
            L.fetch_entsoe(lambda url, **k: (_ for _ in ()).throw(RuntimeError("HTTP Error 401: token-1234-abcd")), NOW,
                           token="token-1234-abcd", pause=0)
        self.assertNotIn("token-1234-abcd", str(e.exception))
        with self.assertRaises(L.NoKey):
            L.fetch_entsoe(get, NOW, token="")
        payload, n = L.fetch_entsoe(get, NOW, token="token-1234-abcd", pause=0, spend=-1)   # out of time: listed, not asked
        self.assertEqual((n, set(payload["missing"].values())), (0, {"not asked: out of time"}))
        self.assertEqual(len(payload["missing"]), len(L.ENTSOE_AREAS))

    def test_dtm_reads_each_listed_country_since_three_years_back_with_the_key_in_a_header(self):
        asked = []

        def get(url, headers=None, **k):
            asked.append((url, headers))
            if url.endswith("country-list"):
                return {"isSuccess": True, "result": [{"admin0Name": "Haiti", "admin0Pcode": "HTI"}, {"admin0Name": "Sudan"}, {}]}
            q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
            if q.get("CountryName") == "Sudan":
                return {"isSuccess": False, "errorMessages": ["Temporary failure dtm-key-5678"]}
            return {"isSuccess": True, "result": [{"operation": "Haiti", "numPresentIdpInd": 1041000, "reportingDate": "2026-11-15"}]}
        payload, n = L.fetch_dtm(get, NOW, key="dtm-key-5678", pause=0)
        self.assertEqual(asked[0], (L.DTM + "country-list", {"Ocp-Apim-Subscription-Key": "dtm-key-5678"}))
        self.assertEqual(dict(urllib.parse.parse_qsl(asked[1][0].split("?", 1)[1])),
                         {"Admin0Pcode": "HTI", "FromReportingDate": "2023-12-12"})
        self.assertEqual(len(asked), 3)                    # a listed row with neither code nor name is not asked for
        self.assertEqual((n, list(payload["countries"]), payload["since"]), (1, ["HTI"], "2023-12-12"))
        self.assertIn("Temporary failure", payload["faults"]["Sudan"])
        self.assertNotIn("dtm-key-5678", json.dumps(payload))
        with self.assertRaisesRegex(RuntimeError, "Access denied"):
            L.fetch_dtm(lambda url, **k: {"isSuccess": False, "errorMessages": ["Access denied"]}, NOW, key="k" * 8, pause=0)
        with self.assertRaises(L.NoKey):
            L.fetch_dtm(get, NOW, key="")

    def test_dtm_asks_version_2_for_a_country_that_version_3_has_no_rows_for(self):
        """From 21 December 2026 version 3 answered "No matching data found" for every country, and version 2 had the rounds."""
        asked = []
        none = {"isSuccess": True, "statusCode": 204, "errorMessages": ["No matching data found."], "result": []}

        def get(url, **k):
            asked.append(url)
            if url.endswith("country-list"):
                return {"isSuccess": True, "result": [{"admin0Pcode": c} for c in ("HTI", "SDN", "ATG")]}
            code = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))["Admin0Pcode"]
            if (code == "HTI") == url.startswith(L.DTM) and code != "ATG":
                return {"isSuccess": True, "result": [{"operation": code, "numPresentIdpInd": 7, "reportingDate": "2026-10-31"}]}
            return none
        payload, n = L.fetch_dtm(get, NOW, key="dtm-key-5678", pause=0)
        self.assertEqual((n, sorted(payload["countries"]), payload["v2"], payload["faults"]), (2, ["HTI", "SDN"], ["SDN"], {}))
        q = "?Admin0Pcode=%s&FromReportingDate=2023-12-12"
        self.assertEqual(asked[1:], [L.DTM + "admin0" + q % "HTI", L.DTM + "admin0" + q % "SDN", L.DTM_V2 + q % "SDN",
                                     L.DTM + "admin0" + q % "ATG", L.DTM_V2 + q % "ATG"])

    def test_acled_asks_a_month_of_every_country_at_a_time_and_keeps_only_sums(self):
        asked = []

        def get(url, **k):
            if "encode_app_identifier" in url:
                return {"encoded_app_identifier": "abc"}
            q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
            asked.append((q["start_date"], q["end_date"], int(q["offset"])))
            mo = q["start_date"][:7]
            rows = [{"location_code": c, "admin1_code": c + "01", "admin2_code": c + "0101", "admin_level": 2, "event_type": t,
                     "events": n, "fatalities": f, "reference_period_start": q["start_date"] + "T00:00:00"}
                    for c, t, n, f in (("UKR", "political_violence", 10, 4), ("UKR", "political_violence", 5, 1),
                                       ("UKR", "demonstration", 2, 0), ("FRA", "demonstration", 30, 0), ("", "demonstration", 9, 0))]
            if mo != "2026-12":
                rows = rows[:1]
            page = rows[int(q["offset"]):int(q["offset"]) + int(q["limit"])]
            return {"data": page}
        orig = L.ACLED_PAGE
        L.ACLED_PAGE = 3
        try:
            payload, n = L.fetch_acled(get, NOW, months=3, pause=0)
        finally:
            L.ACLED_PAGE = orig
        self.assertEqual(asked[:2], [("2026-12-01", "2026-12-31", 0), ("2026-12-01", "2026-12-31", 3)])   # a page at a time
        self.assertEqual([a for a in asked if a[2] == 0], [("2026-12-01", "2026-12-31", 0), ("2026-11-01", "2026-11-30", 0),
                                                           ("2026-10-01", "2026-10-31", 0)])
        self.assertEqual((payload["asked"], payload["months"]), ("2026-12-11", ["2026-10", "2026-11", "2026-12"]))
        self.assertEqual(payload["rows"], [["2026-10", "UKR", "political_violence", 10, 4], ["2026-11", "UKR", "political_violence", 10, 4],
                                           ["2026-12", "FRA", "demonstration", 30, 0], ["2026-12", "UKR", "demonstration", 2, 0],
                                           ["2026-12", "UKR", "political_violence", 15, 5]])
        self.assertEqual(n, 5)
        self.assertNotIn("0101", json.dumps(payload))     # no admin area, no row of ACLED's: sums by country only

        def stray(url, **k):
            if "encode_app_identifier" in url:
                return {"encoded_app_identifier": "abc"}
            return {"data": [{"location_code": "UKR", "event_type": "demonstration", "events": 1, "reference_period_start": "1997-01-01"}]}
        with self.assertRaisesRegex(RuntimeError, "date filter was not applied"):
            L.fetch_acled(stray, NOW, months=1, pause=0)


class JwcListed(unittest.TestCase):
    """data/jwc_listed.csv: the listed areas typed from the current circular."""

    def test_codes_are_known_and_the_file_names_one_circular(self):
        import countries as K
        known = {r["iso3"] for r in K.load()}
        with open(os.path.join(L.HERE, "data", "jwc_listed.csv"), newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len({(r["ref"], r["issued"]) for r in rows}), 1)
        for r in rows:
            self.assertIn(r["kind"], ("country", "waters"))
            codes = [r["code"]] if r["kind"] == "country" else []
            self.assertEqual([c for c in codes + r["shores"].split(";") if c and c not in known], [], r["name"])
        countries = {r["code"] for r in rows if r["kind"] == "country"}
        self.assertTrue({"IRN", "ISR", "RUS", "YEM", "VEN", "SDN"} <= countries)


class LakeCollect(_TmpLake, unittest.TestCase):
    def _with(self, fetch, min_rows=1):
        old = dict(L.SOURCES)
        L.SOURCES.clear()
        L.SOURCES["demo"] = ("fast", fetch, min_rows)
        self.addCleanup(lambda: (L.SOURCES.clear(), L.SOURCES.update(old)))

    def test_snapshot_is_deterministic(self):
        a = L.snapshot({"b": [1, 2], "a": "é"})
        b = L.snapshot({"a": "é", "b": [1, 2]})
        self.assertEqual(a, b)
        self.assertEqual(json.loads(gzip.decompress(a[2])), {"a": "é", "b": [1, 2]})

    def test_store_then_skip_unchanged_then_store_change(self):
        state = {"rows": [1, 2, 3]}
        self._with(lambda get, now: ({"rows": list(state["rows"])}, len(state["rows"])))
        st = FakeStore()
        tried, code = L.collect(["demo"], store=st, now=NOW, log=lambda *a: None)
        self.assertEqual(code, 0)
        self.assertEqual(len(st.puts), 1)
        tag, source, name, gz = st.puts[0]
        self.assertEqual(tag, "lake-demo-2026-12")
        self.assertEqual(name, "demo-20261211T210005Z.json.gz")
        self.assertEqual(json.loads(gzip.decompress(gz)), {"rows": [1, 2, 3]})
        with open(os.path.join(L.ROOT, "manifest-2026.csv"), newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(rows[0]["asset"], name)
        self.assertEqual(rows[0]["rows"], "3")
        self.assertEqual(rows[0]["sha256"], L.snapshot({"rows": [1, 2, 3]})[1])

        later = NOW + dt.timedelta(hours=3)
        tried, code = L.collect(["demo"], store=st, now=later, log=lambda *a: None)
        self.assertEqual(len(st.puts), 1)            # same content, nothing uploaded
        self.assertEqual(tried["demo"]["stored"], "unchanged")
        self.assertEqual(tried["demo"]["last_ok"], "2026-12-12T00:00:05Z")

        state["rows"] = [1, 2, 3, 4]
        L.collect(["demo"], store=st, now=later + dt.timedelta(hours=3), log=lambda *a: None)
        self.assertEqual(len(st.puts), 2)
        h = L.health_load()["demo"]
        self.assertEqual(h["state"], "ok")
        self.assertEqual(h["rows"], 4)
        self.assertEqual(h["last_stored"], "2026-12-12T03:00:05Z")

    def test_down_and_empty_are_never_stored_and_keep_the_last_success(self):
        mode = {"m": "ok"}

        def fetch(get, now):
            if mode["m"] == "down":
                raise RuntimeError("HTTP Error 504: Gateway Time-out")
            return ({"rows": []}, 0) if mode["m"] == "empty" else ({"rows": [1]}, 1)
        self._with(fetch)
        st = FakeStore()
        L.collect(["demo"], store=st, now=NOW, log=lambda *a: None)
        mode["m"] = "down"
        tried, code = L.collect(["demo"], store=st, now=NOW + dt.timedelta(hours=3), log=lambda *a: None)
        self.assertEqual(code, 1)                    # every source tried failed
        h = tried["demo"]
        self.assertEqual((h["state"], h["fails"], h["last_ok"]), ("down", 1, "2026-12-11T21:00:05Z"))
        self.assertIn("504", h["error"])
        mode["m"] = "empty"
        tried, _ = L.collect(["demo"], store=st, now=NOW + dt.timedelta(hours=6), log=lambda *a: None)
        self.assertEqual((tried["demo"]["state"], tried["demo"]["fails"]), ("empty", 2))
        self.assertEqual(len(st.puts), 1)
        with open(os.path.join(L.ROOT, "manifest-2026.csv")) as f:
            self.assertEqual(len(f.read().strip().splitlines()), 2)   # header and the one good copy
        mode["m"] = "ok"
        tried, _ = L.collect(["demo"], store=st, now=NOW + dt.timedelta(hours=9), log=lambda *a: None)
        self.assertEqual((tried["demo"]["state"], tried["demo"]["fails"]), ("ok", 0))

    def test_a_source_that_hangs_is_cut_off_and_the_rest_still_run(self):
        """One stuck source hung every lake run from 06:16 UTC on 13 December 2026 until the job's 30 minutes ran out."""
        import time

        def hang(get, now):
            while True:   # a retry loop that catches Exception must not swallow the limit
                try:
                    time.sleep(5)
                except Exception:
                    pass
        old, limit = dict(L.SOURCES), dict(L.LIMIT)
        L.SOURCES.clear()
        L.SOURCES.update(stuck=("fast", hang, 1), fine=("fast", lambda get, now: ({"rows": [1]}, 1), 1))
        L.LIMIT["stuck"] = 1
        self.addCleanup(lambda: (L.SOURCES.clear(), L.SOURCES.update(old), L.LIMIT.clear(), L.LIMIT.update(limit)))
        t = time.time()
        tried, code = L.collect(["stuck", "fine"], store=FakeStore(), now=NOW, log=lambda *a: None)
        self.assertLess(time.time() - t, 4)
        self.assertEqual((tried["stuck"]["state"], tried["stuck"]["error"]), ("down", "took longer than 1 s"))
        self.assertEqual((tried["fine"]["state"], code), ("ok", 0))

    def test_a_failed_upload_is_red_and_leaves_no_manifest_row(self):
        self._with(lambda get, now: ({"rows": [1]}, 1))
        tried, code = L.collect(["demo"], store=FakeStore(fail=True), now=NOW, log=lambda *a: None)
        self.assertEqual(code, 1)
        self.assertTrue(tried["demo"]["error"].startswith("store:"))
        self.assertFalse(os.path.exists(os.path.join(L.ROOT, "manifest-2026.csv")))

    def test_dry_run_writes_nothing_and_is_red_on_any_failure(self):
        self._with(lambda get, now: ({"rows": [1]}, 1))
        tried, code = L.collect(["demo"], dry=True, now=NOW, log=lambda *a: None)
        self.assertEqual((code, tried["demo"]["state"]), (0, "ok"))
        self.assertEqual(os.listdir(L.ROOT), [])
        self._with(lambda get, now: ({"rows": []}, 0))
        tried, code = L.collect(["demo"], dry=True, now=NOW, log=lambda *a: None)
        self.assertEqual(code, 1)

    def test_no_key_is_reported_not_failed(self):
        def nokey(get, now):
            raise L.NoKey("CLOUDFLARE_API_TOKEN is not set")
        self._with(nokey)
        tried, code = L.collect(["demo"], store=FakeStore(), now=NOW, log=lambda *a: None)
        self.assertEqual((code, tried["demo"]["state"]), (0, "nokey"))
        self.assertEqual(L.problems(L.health_load(), NOW + dt.timedelta(days=9)), [])

    def test_check_flags_down_and_stale_sources(self):
        h = {"a": {"group": "fast", "state": "ok", "last_ok": "2026-12-11T20:00:00Z", "fails": 0},
             "b": {"group": "fast", "state": "ok", "last_ok": "2026-12-10T20:00:00Z", "fails": 0},
             "c": {"group": "slow", "state": "down", "last_ok": "2026-12-11T05:00:00Z", "fails": 3, "error": "HTTP 503"},
             "d": {"group": "slow", "state": "down", "last_try": "2026-12-11T20:00:00Z", "fails": 1},
             "e": {"group": "slow", "state": "nokey"}}
        bad = dict(L.problems(h, NOW))
        self.assertEqual(sorted(bad), ["b", "c"])
        self.assertIn("25 h ago", bad["b"])
        self.assertIn("3 tries", bad["c"])
        self.assertEqual(len(L.status_lines(h, NOW)), len(L.SOURCES))


class LakeDue(_TmpLake, unittest.TestCase):
    """GitHub fires crons hours late or not at all, so the 30-minute chain starts lake.yml and `collect due` picks the groups."""

    def at(self, s):
        return dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc)

    def test_last_slot_follows_the_old_crons(self):
        self.assertEqual(L.last_slot("fast", self.at("2026-12-12T01:42:00")), self.at("2026-12-12T00:37:00"))
        self.assertEqual(L.last_slot("fast", self.at("2026-12-12T00:37:00")), self.at("2026-12-12T00:37:00"))
        self.assertEqual(L.last_slot("fast", self.at("2026-12-12T00:36:59")), self.at("2026-12-11T21:37:00"))
        self.assertEqual(L.last_slot("slow", self.at("2026-12-12T05:00:00")), self.at("2026-12-11T06:07:00"))
        self.assertEqual(L.last_slot("slow", self.at("2026-12-12T06:07:00")), self.at("2026-12-12T06:07:00"))
        self.assertEqual(L.last_slot("daily", self.at("2026-12-12T23:59:00")), self.at("2026-12-12T12:17:00"))

    def test_nothing_tried_means_every_group_is_due(self):
        self.assertEqual(L.due_groups({}, self.at("2026-12-12T01:42:00")), ["fast", "slow", "daily"])

    def test_a_group_is_due_once_per_slot(self):
        h = {"gdacs": {"group": "fast", "last_try": "2026-12-12T00:50:02Z"},
             "usgs": {"group": "fast", "last_try": "2026-12-12T00:50:09Z"},
             "who_don": {"group": "slow", "last_try": "2026-12-11T19:01:00Z"},
             "gdelt": {"group": "daily", "last_try": "2026-12-11T12:40:00Z"}}
        self.assertEqual(L.due_groups(h, self.at("2026-12-12T03:00:00")), [])
        self.assertEqual(L.due_groups(h, self.at("2026-12-12T03:40:00")), ["fast"])
        self.assertEqual(L.due_groups(h, self.at("2026-12-12T06:30:00")), ["fast", "slow"])
        self.assertEqual(L.due_groups(h, self.at("2026-12-12T12:20:00")), ["fast", "slow", "daily"])

    def test_a_daily_source_that_failed_is_tried_again_the_same_day_twice_at_most(self):
        """21 Dec 2026: FIRMS answered NOAA-20's world query with no rows at 12:20 UTC, and the day was lost because a group is
        due once a slot. Now it is tried again an hour later, up to three tries in the slot, on the same UTC day."""
        slot = "2026-12-21T12:17:00Z"
        h = {"firms_n20": {"group": "daily", "state": "empty", "last_try": "2026-12-21T12:20:59Z", "slot": slot, "slot_tries": 1},
             "firms_n21": {"group": "daily", "state": "ok", "last_try": "2026-12-21T12:20:59Z", "slot": slot, "slot_tries": 1},
             "who_don": {"group": "slow", "state": "down", "last_try": "2026-12-21T06:30:00Z", "slot": "2026-12-21T06:07:00Z", "slot_tries": 3},
             "gdacs": {"group": "fast", "state": "down", "last_try": "2026-12-21T12:40:00Z", "slot": "2026-12-21T12:37:00Z", "slot_tries": 1}}
        self.assertEqual(L.retry_due(h, self.at("2026-12-21T13:00:00")), [])              # not an hour yet
        self.assertEqual(L.retry_due(h, self.at("2026-12-21T13:25:00")), ["firms_n20"])   # the fast group retries every 3 hours anyway
        self.assertEqual(L.retry_due(dict(h, firms_n20=dict(h["firms_n20"], slot_tries=3)), self.at("2026-12-21T15:00:00")), [])
        self.assertEqual(L.retry_due(h, self.at("2026-12-22T00:30:00")), [])              # after midnight it would ask for the next day
        self.assertEqual(L.retry_due(h, self.at("2026-12-22T12:30:00")), [])              # the next slot: due_groups fetches it
        before = {k: v for k, v in h["firms_n20"].items() if k not in ("slot", "slot_tries")}   # the real row, written before
        self.assertEqual(L.retry_due(dict(h, firms_n20=before), self.at("2026-12-21T13:25:00")), ["firms_n20"])   # tries were counted
        self.assertEqual((L.slot_tries(before, slot), L.slot_tries(before, "2026-12-22T12:17:00Z")), (1, 0))

    def test_collect_counts_the_tries_in_a_slot(self):
        def empty(get, now):
            return {"rows": []}, 0
        old = dict(L.SOURCES)
        L.SOURCES["firms_n20"] = ("daily", empty, 5000)
        try:
            for when, tries in (("2026-12-21T12:20:59", 1), ("2026-12-21T13:25:00", 2), ("2026-12-22T12:20:00", 1)):
                tried, _ = L.collect(["firms_n20"], now=self.at(when), log=lambda *a: None)
                self.assertEqual((tried["firms_n20"]["slot_tries"], tried["firms_n20"]["state"]), (tries, "empty"))
        finally:
            L.SOURCES.clear()
            L.SOURCES.update(old)

    def test_a_late_try_still_counts_for_its_slot(self):
        # the 06:07 slot collected at 19:01 (GitHub ran it 13 hours late): not due again until the next 06:07
        h = {"who_don": {"group": "slow", "last_try": "2026-12-11T19:01:00Z"}}
        self.assertNotIn("slow", L.due_groups(h, self.at("2026-12-12T06:06:00")))
        self.assertIn("slow", L.due_groups(h, self.at("2026-12-12T06:07:00")))

    def test_collect_due_with_nothing_due_fetches_nothing(self):
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        L.health_save({k: {"group": v[0], "last_try": L.stamp(now)} for k, v in L.SOURCES.items()})
        called = []
        old = L.collect
        L.collect = lambda *a, **k: called.append(a) or ({}, 0)
        try:
            out = io.StringIO()
            old_out, sys.stdout = sys.stdout, out
            try:
                code = L.main(["collect", "due"])
            finally:
                sys.stdout = old_out
        finally:
            L.collect = old
        self.assertEqual(code, 0)
        self.assertEqual(called, [])
        self.assertIn("no group is due", out.getvalue())


class LakeGitHubStore(unittest.TestCase):
    def test_makes_a_prerelease_once_then_uploads(self):
        calls = []

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(req, timeout=None):
            calls.append((req.get_method(), req.full_url, req.data, dict(req.header_items())))
            if req.get_method() == "GET":
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b"{}"))
            if "/releases?" in req.full_url or req.full_url.endswith("/releases"):
                return Resp(json.dumps({"id": 77}).encode())
            return Resp(json.dumps({"id": 1, "size": len(req.data)}).encode())
        st = L.GitHubStore("tok", "khourix/kestrel", opener=opener)
        st.put("lake-usgs-2026-12", "usgs", "usgs-20261211T210005Z.json.gz", b"\x1f\x8bdata")
        st.put("lake-usgs-2026-12", "usgs", "usgs-20261212T000005Z.json.gz", b"\x1f\x8bmore")
        methods = [c[0] for c in calls]
        self.assertEqual(methods, ["GET", "POST", "POST", "POST"])   # the release is looked up and made once
        made = json.loads(calls[1][2])
        self.assertEqual((made["tag_name"], made["prerelease"], made["make_latest"]), ("lake-usgs-2026-12", True, "false"))
        self.assertTrue(calls[2][1].startswith("https://uploads.github.com/repos/khourix/kestrel/releases/77/assets?name=usgs-"))
        self.assertEqual(calls[2][3].get("Content-type"), "application/gzip")

    def test_unconfirmed_upload_raises(self):
        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        st = L.GitHubStore("tok", "khourix/kestrel", opener=lambda req, timeout=None: Resp(json.dumps({"id": 5, "size": 1}).encode()))
        with self.assertRaisesRegex(RuntimeError, "not confirmed"):
            st.put("lake-x-2026-12", "x", "x.json.gz", b"12345")

    def test_needs_a_token(self):
        with self.assertRaises(SystemExit):
            L.GitHubStore("", "khourix/kestrel")


if __name__ == "__main__":
    unittest.main()
