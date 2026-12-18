"""The country table (countries.py, data/countries.csv, docs/COUNTRIES.md) and the theatre lookups config.py reads
from it. Run with test_warwatch.py.
The build fixtures copy the shape of GeoNames' countryInfo.txt and cities15000.txt and of the lake's travel snapshots
read on 12 December 2026."""
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402
import countries as K  # noqa: E402

ROWS = K.load()

HAND_FCDO = {
    "ukraine": ["ukraine", "belarus", "moldova"],
    "europe_east": ["poland", "lithuania", "latvia", "estonia", "finland"],
    "iran": ["iran", "iraq"],
    "iraq": ["iraq"],
    "gulf": ["saudi-arabia", "united-arab-emirates", "qatar", "bahrain", "kuwait", "oman"],
    "lebanon": ["lebanon"], "syria": ["syria"],
    "yemen": ["yemen", "saudi-arabia", "oman", "djibouti"],
    "israel": ["israel", "lebanon", "jordan", "egypt"],
    "taiwan": ["taiwan"], "scs": ["philippines", "vietnam"], "korea": ["south-korea", "north-korea"],
    "southasia": ["india", "pakistan"], "libya": ["libya"], "sudan": ["sudan", "south-sudan"],
    "drc": ["democratic-republic-of-the-congo"], "venezuela": ["venezuela", "colombia", "cuba"],
}
HAND_STATE_ISO = {
    "ukraine": ["UP", "BO", "MD"], "europe_east": ["PL", "LH", "LG", "EN", "FI"], "iran": ["IR", "IZ"], "iraq": ["IZ"],
    "gulf": ["SA", "AE", "QA", "BA", "KU", "MU"], "lebanon": ["LE"], "syria": ["SY"], "yemen": ["YM", "SA", "MU", "DJ"],
    "israel": ["IS", "LE", "JO", "EG"], "taiwan": ["TW"], "scs": ["RP", "VM"], "korea": ["KS", "KN"], "southasia": ["IN", "PK"],
    "libya": ["LY"], "sudan": ["SU", "OD"], "drc": ["CG"], "venezuela": ["VE", "CO", "CU"]}
HAND_STATE_NAME = {
    "UP": "Ukraine", "BO": "Belarus", "MD": "Moldova", "PL": "Poland", "LH": "Lithuania", "LG": "Latvia",
    "EN": "Estonia", "FI": "Finland", "IR": "Iran", "IZ": "Iraq", "YM": "Yemen", "SA": "Saudi Arabia",
    "MU": "Oman", "AE": "United Arab Emirates", "QA": "Qatar", "BA": "Bahrain", "KU": "Kuwait", "DJ": "Djibouti", "IS": "Israel",
    "LE": "Lebanon", "SY": "Syria", "JO": "Jordan", "EG": "Egypt", "TW": "Taiwan", "RP": "Philippines", "VM": "Vietnam",
    "KS": "South Korea", "KN": "North Korea", "IN": "India", "PK": "Pakistan", "LY": "Libya", "SU": "Sudan", "OD": "South Sudan",
    "CG": "Democratic Republic of the Congo", "VE": "Venezuela", "CO": "Colombia", "CU": "Cuba"}
HAND_GDELT_CC = {
    "ukraine": ["UP", "BO", "MD"], "europe_east": ["PL", "LH", "LG", "EN", "FI", "RO"], "iran": ["IR"], "iraq": ["IZ"],
    "gulf": ["SA", "AE", "QA", "BA", "KU", "MU"], "lebanon": ["LE"], "syria": ["SY"], "yemen": ["YM"], "israel": ["IS", "LE"],
    "taiwan": ["TW"], "scs": ["RP", "VM"], "korea": ["KS", "KN"], "southasia": ["IN", "PK"],
    "libya": ["LY"], "sudan": ["SU", "OD"], "drc": ["CG"], "venezuela": ["VE"]}


class CountryTable(unittest.TestCase):
    def test_one_row_per_country_and_unique_codes(self):
        self.assertGreaterEqual(len(ROWS), 245)
        for key in ("iso2", "iso3", "isonum", "fips", "map_name"):
            vals = [r[key] for r in ROWS if r[key]]
            self.assertEqual(len(vals), len(set(vals)), key)
        self.assertEqual(list(ROWS[0]), K.FIELDS)

    def test_every_theatre_country_is_on_the_map(self):
        by = K.index(ROWS, "map_name")
        for t, th in C.THEATRES.items():
            for name in th["countries"]:
                self.assertIn(name, by, (t, name))

    def test_every_theatre_lists_known_iso_codes(self):
        iso = K.index(ROWS, "iso2")
        for table in (C.ADVISE, C.EVENTS_IN):
            for t, codes in table.items():
                self.assertIn(t, C.THEATRES)
                for code in codes:
                    self.assertIn(code, iso, (t, code))
        for t, p in C.PARTNERS.items():
            for code in p["iso"]:
                self.assertIn(code, iso, (t, code))

    def test_generated_lookups_match_the_hand_written_ones_they_replaced(self):
        """config.py typed these by hand until 12 December 2026. A table rebuild that changes any of them must be deliberate."""
        self.assertEqual(C.FCDO, HAND_FCDO)
        self.assertEqual(C.STATE_ISO, HAND_STATE_ISO)
        self.assertEqual(C.STATE_NAME, HAND_STATE_NAME)
        self.assertEqual(C.GDELT_CC, HAND_GDELT_CC)

    def test_names_a_feed_writes_find_their_row(self):
        names = K.names_index(ROWS)
        for name, iso in (("Syrian Arab Republic", "SY"), ("Iran (Islamic Republic of)", "IR"), ("Republic of Korea", "KR"),
                          ("Viet Nam", "VN"), ("C\u00f4te d\u2019Ivoire", "CI"), ("United Republic of Tanzania", "TZ"),
                          ("Democratic Republic of the Congo", "CD"), ("Guinea-Bissau", "GW"), ("United States of America", "US")):
            self.assertEqual(names.get(K.norm(name)), iso, name)
        self.assertEqual(K.iso_aliases([{"alpha_2": "KR", "name": "Korea, Republic of", "common_name": "South Korea"},
                                        {"alpha_2": "TW", "name": "Taiwan, Province of China", "common_name": "Taiwan"}]),
                         {"KR": ["Korea, Republic of", "South Korea", "Republic of Korea"], "TW": ["Taiwan"]})

    def test_shared_us_codes_put_the_fips_owner_first(self):
        self.assertEqual([r["iso2"] for r in K.state_rows(ROWS, "IS")], ["IL", "PS"])

    def test_boxes_hold_their_capitals(self):
        """Larger countries only: the 50m map draws small islands a few kilometres off. Kiribati's box is its largest
        part, the Line Islands, far from Tarawa (docs/COUNTRIES.md)."""
        for r in ROWS:
            if r["iso2"] == "KI" or not r["lat_min"] or r["cap_lat"] == "" or int(r["population"]) < 1_000_000:
                continue
            b = K.box(r)
            self.assertTrue(b[0] <= float(r["cap_lat"]) <= b[1] and b[2] <= float(r["cap_lon"]) <= b[3], r["iso2"])

    def test_every_row_has_codes_for_the_feeds_that_cover_it(self):
        """Every country of a million people or more has every code. A government does not advise on its own country,
        Puerto Rico is covered under the USA, and Canada covers Palestine on its Israel page."""
        none = {"us_state": {"US", "PR"}, "uk_fcdo": {"GB", "PR"}, "ca_slug": {"CA", "PS"}, "de_id": {"DE", "PR"}}
        big = [r for r in ROWS if int(r["population"]) >= 1_000_000]
        self.assertGreater(len(big), 150)
        for r in big:
            for key in ("fips", "map_name", "lat_min", "cap_lat", "us_state", "uk_fcdo", "ca_slug", "de_id"):
                self.assertEqual(r[key] == "", r["iso2"] in none.get(key, ()), (r["iso2"], key))

def _topo():
    """Two shapes for France 20 degrees apart and a small island 2 degrees off, plus Ashmore and Cartier on 036."""
    sq = lambda x, y, w: [[x, y], [w, 0], [0, w], [-w, 0], [0, -w]]
    return {"type": "Topology", "transform": {"scale": [1, 1], "translate": [0, 0]},
            "arcs": [sq(0, 40, 8), sq(10, 42, 1), sq(30, 0, 4), sq(130, -30, 20), sq(123, -12, 1), sq(20, 42, 1)],
            "objects": {"countries": {"type": "GeometryCollection", "geometries": [
                {"type": "MultiPolygon", "id": "250", "properties": {"name": "France"}, "arcs": [[[0]], [[1]], [[2]]]},
                {"type": "Polygon", "id": "036", "properties": {"name": "Australia"}, "arcs": [[3]]},
                {"type": "Polygon", "id": "036", "properties": {"name": "Ashmore and Cartier Is."}, "arcs": [[4]]},
                {"type": "Polygon", "properties": {"name": "Kosovo"}, "arcs": [[5]]}]}}}


GEONAMES = """# GeoNames country info
#ISO\tISO3\tISO-Numeric\tfips\tCountry\tCapital\tArea(in sq km)\tPopulation\tContinent\ttld\tCurrencyCode\tCurrencyName\tPhone\tPostal Code Format\tPostal Code Regex\tLanguages\tgeonameid\tneighbours\tEquivalentFipsCode
FR\tFRA\t250\tFR\tFrance\tParis\t547030\t66987244\tEU\t.fr\tEUR\tEuro\t33\t\t\tfr\t3017382\tCH,DE,BE\t
AU\tAUS\t036\tAS\tAustralia\tCanberra\t7686850\t24992369\tOC\t.au\tAUD\tDollar\t61\t\t\ten\t2077456\t\t
XK\tXKX\t0\tKV\tKosovo\tPristina\t10908\t1845300\tEU\t.xk\tEUR\tEuro\t\t\t\tsq\t831053\tRS,AL\t
PS\tPSE\t275\tWE\tPalestinian Territory \tEast Jerusalem\t5970\t4569087\tAS\t.ps\tILS\tShekel\t970\t\t\tar\t6254930\tJO,IL,EG\t
IL\tISR\t376\tIS\tIsrael\tJerusalem\t20770\t8883800\tAS\t.il\tILS\tShekel\t972\t\t\the\t294640\tSY,JO,LB,EG,PS\t
GM\tGMB\t270\tGA\tGambia\tBanjul\t11300\t2280102\tAF\t.gm\tGMD\tDalasi\t220\t\t\ten\t2413451\tSN\t
TO\tTON\t776\tTN\tTonga\tNuku'alofa\t748\t103197\tOC\t.to\tTOP\tPa'anga\t676\t\t\tto\t4032283\t\t
CS\tSCG\t891\tYI\tSerbia and Montenegro\tBelgrade\t102350\t10829175\tEU\t.cs\tRSD\tDinar\t381\t\t\tcu\t8505033\tAL,HU\t
"""


def _city(name, cc, lat, lon, pop, alt=""):
    return "\t".join(["1", name, name, alt, str(lat), str(lon), "P", "PPLC", cc, "", "", "", "", "", str(pop)] + [""] * 4)


CITIES = "\n".join([_city("Paris", "FR", 48.853, 2.349, 2138551), _city("Paris", "FR", 46.0, 4.0, 2000),
                    _city("Canberra", "AU", -35.283, 149.128, 367752), _city("Prishtina", "XK", 42.67, 21.17, 161751, "Pristina"),
                    _city("Banjul", "GM", 13.453, -16.578, 34589)])
US = {"advisories": [
    {"Category": ["FR"], "Link": "https://travel.state.gov/x/destination.fra.html", "Title": "France - Level 2"},
    {"Category": ["IS"], "Link": "https://travel.state.gov/x/destination.isr.html", "Title": "Israel - Level 3"},
    {"Category": ["IS"], "Link": "https://travel.state.gov/x/destination.xgz.html", "Title": "Gaza - Level 4"},
    {"Category": ["TA"], "Link": "https://travel.state.gov/x/destination.ton.html", "Title": "Tonga - Level 1"},
    {"Category": ["TN"], "Link": "https://travel.state.gov/x/tonga-travel-advisory.html", "Title": "Tonga - Level 1"},
    {"Category": ["ZZ"], "Link": "https://travel.state.gov/x/atlantis.html", "Title": "Atlantis - Level 1"}]}
UK = {"countries": [{"country": {"name": "France", "slug": "france"}}, {"country": {"name": "The Gambia", "slug": "the-gambia"}},
                    {"country": {"name": "Palestine", "slug": "palestine"}}, {"country": {"name": "Kosovo", "slug": "kosovo"}},
                    {"country": {"name": "Narnia", "slug": "narnia"}}]}
CA = {"data": {"FR": {"eng": {"name": "France", "url-slug": "france"}}, "IL": {"eng": {"name": "Israel", "url-slug": "israel-and-palestine"}}}}
DE = {"response": {"contentList": ["1"], "209524": {"countryCode": "FR"}, "199999": {"countryCode": "FR"}, "5": {"countryCode": "QQ"}}}


class CountryBuild(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.gn, self.cities = os.path.join(self.dir, "countryInfo.txt"), os.path.join(self.dir, "cities15000.txt")
        with open(self.gn, "w") as f:
            f.write(GEONAMES)
        with open(self.cities, "w") as f:
            f.write(CITIES)
        self.rows, self.problems = K.build(self.gn, self.cities, _topo(), US, UK, CA, DE)
        self.by = K.index(self.rows, "iso2")

    def test_reads_geonames_and_drops_codes_that_no_longer_exist(self):
        self.assertEqual(sorted(self.by), ["AU", "FR", "GM", "IL", "PS", "TO", "XK"])
        fr = self.by["FR"]
        self.assertEqual((fr["iso3"], fr["isonum"], fr["fips"], fr["continent"], fr["neighbours"]), ("FRA", "250", "FR", "EU", "CH DE BE"))
        self.assertEqual(self.by["PS"]["name"], "Palestine")
        self.assertEqual(self.by["XK"]["neighbours"], "RS AL")

    def test_capital_is_the_biggest_city_of_that_name(self):
        self.assertEqual((self.by["FR"]["cap_lat"], self.by["FR"]["cap_lon"]), (48.853, 2.349))
        self.assertEqual(self.by["XK"]["cap_lat"], 42.67)   # matched on its other spelling
        self.assertEqual(self.by["TO"]["cap_lat"], "")

    def test_box_keeps_near_shapes_and_drops_far_ones(self):
        self.assertEqual(K.box(self.by["FR"]), (40.0, 48.0, 0.0, 11.0))
        self.assertEqual(self.by["AU"]["map_name"], "Australia")
        self.assertEqual(K.box(self.by["AU"]), (-30.0, -10.0, 130.0, 150.0))
        self.assertEqual(self.by["XK"]["map_name"], "Kosovo")

    def test_advisory_codes(self):
        self.assertEqual(self.by["FR"]["us_state"], "FR")
        self.assertEqual(self.by["PS"]["us_state"], "IS")
        self.assertEqual(self.by["TO"]["us_state"], "TN TA")   # an older page matched by title; the FIPS code goes first
        self.assertEqual((self.by["GM"]["uk_fcdo"], self.by["XK"]["uk_fcdo"]), ("the-gambia", "kosovo"))
        self.assertEqual(self.by["IL"]["ca_slug"], "israel-and-palestine")
        self.assertEqual(self.by["FR"]["de_id"], "199999")
        self.assertEqual(self.problems, ["us:Atlantis", "uk:narnia"])

    def test_json_copy_reads_like_the_text_file(self):
        rows = K.read_geonames(self.gn)
        path = os.path.join(self.dir, "countries.json")
        import json
        with open(path, "w") as f:
            json.dump({k: dict(v, isonumeric=int(v["isonumeric"])) for k, v in rows.items()}, f)
        again, _ = K.build(path, self.cities, _topo(), US, UK, CA, DE)
        self.assertEqual(again, self.rows)

    def test_write_and_load_round_trip(self):
        path = os.path.join(self.dir, "countries.csv")
        K.write(self.rows, path)
        back = K.load(path)
        self.assertEqual([r["iso2"] for r in back], [r["iso2"] for r in self.rows])
        with open(path, newline="") as f:
            self.assertEqual(next(csv.reader(f)), K.FIELDS)

    def test_lookups_for_a_new_theatre(self):
        got = K.lookups(self.rows, ["IL", "PS"])
        self.assertEqual((got["fcdo"], got["state"], got["gdelt"], got["iso"]), (["palestine"], ["IS"], ["IS", "WE"], ["IL", "PS"]))
        self.assertIsNone(got["box"])   # neither is on this fixture's map
        self.assertEqual(K.lookups(self.rows, ["FR", "AU"])["box"], (-30.0, 48.0, 0.0, 150.0))



# ---- country pages (countrydata.py) ---------------------------------------------------------------------------------
import datetime as dt  # noqa: E402
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402

import contract  # noqa: E402
import countrydata as D  # noqa: E402

NOW = dt.datetime(2026, 12, 12, 17, 0, tzinfo=dt.timezone.utc)
SNAPS = {   # shaped like the lake's files of 12 December 2026
    "travel_us": {"advisories": [
        {"Category": ["CG"], "Link": "https://travel.state.gov/x/destination.cod.html", "Title": "Democratic Republic of the Congo - Level 4: Do Not Travel",
         "Updated": "2026-07-14T00:00:00-04:00"},
        {"Category": ["IS"], "Link": "https://travel.state.gov/x/destination.xgz.html", "Title": "Gaza - Level 4: Do Not Travel", "Updated": "2026-08-25"},
        {"Category": ["IS"], "Link": "https://travel.state.gov/x/destination.xwb.html", "Title": "The West Bank - Level 3: Reconsider Travel", "Updated": "2026-08-20"},
        {"Category": ["TN"], "Link": "https://travel.state.gov/x/tonga-travel-advisory.html", "Title": "Tonga - Level 1: Exercise Normal Precautions"}]},
    "travel_uk": {"countries": [
        {"country": {"slug": "democratic-republic-of-the-congo"}, "alert_status": ["avoid_all_travel_to_parts", "avoid_all_but_essential_travel_to_parts"],
         "public_updated_at": "2026-10-08T10:00:00Z", "base_path": "/foreign-travel-advice/democratic-republic-of-the-congo", "change_description": "Ebola guidance."},
        {"country": {"slug": "iran"}, "alert_status": ["avoid_all_travel_to_whole_country"], "public_updated_at": "2026-11-18T10:00:00Z", "base_path": "/foreign-travel-advice/iran"},
        {"country": {"slug": "france"}, "alert_status": [], "public_updated_at": "2026-11-01T10:00:00Z", "base_path": "/foreign-travel-advice/france"}]},
    "travel_ca": {"data": {"CD": {"advisory-state": 3, "date-published": {"date": "2026-12-01 05:00:00"},
                                  "eng": {"advisory-text": "Avoid all travel", "url-slug": "democratic-republic-of-congo", "recent-updates": "Health section updated"}}}},
    "travel_de": {"response": {"contentList": ["203202"], "203202": {"countryCode": "CD", "partialWarning": True, "warning": False, "lastModified": 1796000000},
                               "202396": {"countryCode": "IR", "warning": True, "lastModified": 1796000000}}},
    "gdacs": {"orange_red_90d": [
        {"geometry": {"type": "Point", "coordinates": [26.5, -2.0]},
         "properties": {"eventtype": "DR", "eventid": 1, "alertlevel": "Orange", "iscurrent": "true", "name": "Drought in A, B, C, D",
                        "fromdate": "2026-05-21T00:00:00", "todate": "2026-12-10T00:00:00", "iso3": "COD", "url": {"report": "https://www.gdacs.org/report.aspx?eventid=1"},
                        "affectedcountries": [{"iso2": "CD"}, {"iso2": "BI"}, {"iso2": "CF"}, {"iso2": "RW"}]}},
        {"properties": {"eventtype": "FL", "eventid": 2, "alertlevel": "Red", "iscurrent": "false", "name": "Flood in Iran", "fromdate": "2026-09-01T00:00:00",
                        "todate": "2026-09-20T00:00:00", "iso3": "IRN", "affectedcountries": []}}],
              "all_levels_7d": [
        {"properties": {"eventtype": "EQ", "eventid": 3, "alertlevel": "Green", "iscurrent": "true", "name": "Earthquake in Iran", "iso3": "IRN",
                        "fromdate": "2026-12-11T00:00:00", "affectedcountries": [{"iso2": "IR"}]}},
        {"properties": {"eventtype": "DR", "eventid": 1, "alertlevel": "Orange", "iscurrent": "true", "name": "Drought again", "iso3": "COD",
                        "affectedcountries": [{"iso2": "CD"}]}}]},
    "who_don": {"notices": [
        {"Title": "Ebola disease caused by Bundibugyo virus- Democratic Republic of the Congo, Kenya and Nigeria", "PublicationDateAndTime": "2026-11-20T19:00:00Z", "UrlName": "2026-DON630"},
        {"Title": "Circulating vaccine-derived poliovirus type 1 – Syrian Arab Republic", "PublicationDateAndTime": "2026-11-23T19:00:00Z", "UrlName": "2026-DON628"},
        {"Title": "Cholera - Guinea-Bissau", "PublicationDateAndTime": "2026-12-01T19:00:00Z", "UrlName": "x"},
        {"Title": "Arboviral diseases - Global", "PublicationDateAndTime": "2026-12-03T16:00:00Z", "UrlName": "y"},
        {"Title": "Old notice - Kenya", "PublicationDateAndTime": "2026-08-01T00:00:00Z", "UrlName": "z"}]},
    "ioda": {"events": [
        {"location": "country/GE", "datasource": "ping-slash24", "start": 1797465600, "duration": 3600},
        {"location": "country/GE", "datasource": "ping-slash24", "start": 1797552000, "duration": 32400},
        {"location": "country/IL", "datasource": "merit-nt", "start": 1797552000, "duration": 32400},   # the telescope alone
        {"location": "country/FR", "datasource": "bgp", "start": 1797552000, "duration": 1200},          # 20 minutes
        # the routing feed dropping in eight countries at once: the feed, not the countries, except where probing saw it too
        *[{"location": "country/" + c, "datasource": "bgp", "start": 1797400000 + i * 60, "duration": 214000}
          for i, c in enumerate(("KI", "NR", "TV", "FM", "MH", "WS", "VU", "SB"))],
        {"location": "country/KI", "datasource": "ping-slash24", "start": 1797410000, "duration": 7200},
        {"location": "country/TO", "datasource": "bgp", "start": 1797500000, "duration": 212400},
        {"location": "country/TO", "datasource": "bgp", "start": 1790000000, "duration": 3600},
        {"location": "region/985", "datasource": "bgp", "start": 1797500000, "duration": 3600}]},
    "usgs": {"4.5_day": {"features": [
        {"id": "a", "geometry": {"coordinates": [53.0, 32.0, 10]}, "properties": {"mag": 5.1, "title": "M 5.1 - central Iran", "time": 1797480000000, "alert": "green", "url": "https://earthquake.usgs.gov/a"}},
        {"id": "b", "geometry": {"coordinates": [-30.9, 58.9, 10]}, "properties": {"mag": 5.0, "title": "M 5.0 - Reykjanes Ridge", "time": 1797480000000}}]}},
    "gdelt": {"day": "2026-12-10", "fields": ["sqldate", "country_fips", "adm1", "root_code", "quad_class", "events"],
              "rows": [["20261210", "IR", "IR07", "19", "4", 1500], ["20261210", "IR", "IR", "01", "1", 350], ["20261210", "CG", "CG", "14", "3", 106]]},
    # VIEWS: November 2026 (past by 12 December) to October 2027 for Iran; France at zero
    "views": {"meta": {"run": "fatalities003_2026_10_t01"}, "rows": [
        *[{"isoab": "IRN", "year": 2026 + (m > 12), "month": (m - 1) % 12 + 1, "main_mean": float(m)} for m in range(11, 23)],
        {"isoab": "FRA", "year": 2026, "month": 12, "main_mean": 0.004}]},
    # UCDP candidate 26.0.10: October's state-based deaths; one-sided violence (type 3) and a September straggler do not count
    "ucdp_candidate": {"version": "26.0.10", "events": [
        {"type_of_violence": 1, "best": 40, "date_start": "2026-10-03", "longitude": 51.4, "latitude": 35.7, "country": "Iran"},
        {"type_of_violence": 1, "best": 2, "date_start": "2026-10-20", "longitude": 56.3, "latitude": 26.6, "country": "Iran"},
        {"type_of_violence": 1, "best": 5, "date_start": "2026-10-09", "longitude": 52.0, "latitude": 24.0, "country": "Iran"},   # off the square: by name
        {"type_of_violence": 3, "best": 9, "date_start": "2026-10-03", "longitude": 51.4, "latitude": 35.7, "country": "Iran"},
        {"type_of_violence": 1, "best": 7, "date_start": "2026-09-28", "longitude": 51.4, "latitude": 35.7, "country": "Iran"},
        {"type_of_violence": 1, "best": 3, "date_start": "2026-10-11", "longitude": 25.0, "latitude": -4.0, "country": "DR Congo (Zaire)"}]},
    # conflictforecast.org: four of its country files, newest month only; the BEST model is the _all column
    "conflictforecast": {"files": {
        **{f"conflictforecast_{v}.csv": {"period": "202610", "fields": ["isocode", "period", f"{v}_text", f"{v}_all", "fatalities_UCDP"],
                                        "rows": [["IRN", "202610", "0.5", str(a), "47.0"], ["FRA", "202610", "0.01", str(b), "0.0"],
                                                 ["XKX", "202610", "0.2", "0.2", "0.0"]]}
           for v, a, b in (("ons_armedconf_03", 0.31234, 0.002), ("ons_armedconf_12", 0.6, 0.011), ("ons_anyviolence_03", 1.0, ""),
                           ("ons_anyviolence_12", 1.0, 0.09))},
        "conflictforecast_int_lnbest_12.csv": {"period": "202610", "fields": ["isocode", "period", "int_lnbest_12_all"],
                                               "rows": [["IRN", "202610", "6.2"]]}}},
    "jwc": {"ref": "JWLA-035", "url": "https://lmalloyds.com/wp-content/uploads/2026/09/JWLA-035-Black-Sea.pdf", "bytes": 187465,
            "sha256": "0" * 64, "reviewed": "September 2026"},
}
INFO = {s: {"stored": "2026-12-12T04:25:00Z", "ok": True, "why": None} for s in D.SOURCES}
import countrysignals as CS  # noqa: E402
# per-country signals as countrysignals.load() gives them: France heard and tested, Mali read with nothing there
SIG_READ = {s: ["2026-12-10", "2026-12-11"] for s in CS.SOURCES}
SIG_VALS = {"air_aircraft": {"FR": {"2026-12-10": 4100.0, "2026-12-11": 4200.0}}, "net_tests": {"FR": {"2026-12-11": 700.0}},
            "fires_n20": {"FR": {"2026-12-11": 3.0}}}


def _square_topo():
    """Iran as a square from 44 to 64 E and 25 to 40 N, and Georgia, for the quake test."""
    sq = lambda x, y, w, h: [[x, y], [w, 0], [0, h], [-w, 0], [0, -h]]
    return {"type": "Topology", "transform": {"scale": [1, 1], "translate": [0, 0]}, "arcs": [sq(44, 25, 20, 15), sq(40, 41, 6, 3)],
            "objects": {"countries": {"type": "GeometryCollection", "geometries": [
                {"type": "Polygon", "id": "364", "properties": {"name": "Iran"}, "arcs": [[0]]},
                {"type": "Polygon", "id": "268", "properties": {"name": "Georgia"}, "arcs": [[1]]}]}}}


class CountryPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index, cls.pages = D.build(ROWS, SNAPS, INFO, NOW, _square_topo())

    def test_one_file_per_country_with_valid_shapes(self):
        self.assertEqual(len(self.pages), len(ROWS))
        self.assertEqual({i["id"] for i in self.index}, set(self.pages))
        for cid in ("cod", "irn", "pse", "fra"):
            self.assertEqual(contract.validate(contract._head("country", "x", sources=INFO, **self.pages[cid])), [], cid)
        self.assertEqual(contract.validate(contract._head("countries", "x", countries=self.index, sources=INFO)), [])

    def test_travel_advice_in_each_government_s_words(self):
        cod = {a["gov"]: a for a in self.pages["cod"]["advice"]}
        self.assertEqual([a["gov"] for a in self.pages["cod"]["advice"]], ["us", "uk", "ca", "de"])
        self.assertEqual((cod["us"]["level"], cod["us"]["says"], cod["us"]["date"]), (4, "Level 4: Do Not Travel", "2026-07-14"))
        self.assertEqual(cod["uk"]["says"], "Advises against all travel to parts and all but essential travel to other parts")
        self.assertEqual((cod["uk"]["level"], cod["uk"]["parts"]), (3, ["Ebola guidance."]))
        self.assertEqual((cod["ca"]["level"], cod["ca"]["says"], cod["ca"]["url"]), (4, "Avoid all travel", "https://travel.gc.ca/destinations/democratic-republic-of-congo"))
        self.assertEqual((cod["de"]["level"], cod["de"]["says"]), (3, "Teilreisewarnung (travel warning for parts)"))
        irn = {a["gov"]: a for a in self.pages["irn"]["advice"]}
        self.assertEqual((irn["uk"]["level"], irn["de"]["level"]), (4, 4))
        self.assertEqual({a["gov"]: a["level"] for a in self.pages["fra"]["advice"]}, {"uk": 1})
        self.assertEqual(next(i for i in self.index if i["id"] == "cod")["advice"], 4)

    def test_gaza_and_the_west_bank_both_show_on_palestine(self):
        us = self.pages["pse"]["advice"][0]
        self.assertEqual((us["level"], us["parts"]), (4, ["Gaza: Level 4", "The West Bank: Level 3"]))

    def test_an_older_us_page_matches_by_its_title(self):
        self.assertEqual(self.pages["ton"]["advice"][0]["says"], "Level 1: Exercise Normal Precautions")

    def test_gdacs_keeps_orange_and_red_that_are_current(self):
        cod = [a for a in self.pages["cod"]["alerts"] if a["source"] == "GDACS"]
        self.assertEqual([(a["level"], a["title"]) for a in cod], [("Orange", "Drought across 4 countries")])
        self.assertTrue(any(a["source"] == "GDACS" for a in self.pages["bdi"]["alerts"]))
        self.assertFalse(any(a["source"] == "GDACS" for a in self.pages["irn"]["alerts"]))   # a Red flood that ended in September, and a Green quake

    def test_who_notices_attach_to_each_country_named(self):
        for cid in ("cod", "ken", "nga"):
            self.assertIn("Ebola disease caused by Bundibugyo virus", [a["title"] for a in self.pages[cid]["alerts"]], cid)
        self.assertEqual([a["title"] for a in self.pages["syr"]["alerts"]], ["Circulating vaccine-derived poliovirus type 1"])
        self.assertEqual([a["title"] for a in self.pages["gnb"]["alerts"]], ["Cholera"])   # a hyphen inside a name is not the split
        self.assertNotIn("Old notice", [a["title"] for a in self.pages["ken"]["alerts"]])   # older than 90 days
        self.assertEqual(self.pages["cod"]["alerts"][0]["url"].split("/")[-1], "2026-DON630")

    def test_ioda_outages_are_one_entry_per_country_and_method(self):
        ge = self.pages["geo"]["alerts"]
        self.assertEqual(len(ge), 1)
        self.assertTrue(ge[0]["title"].startswith("2 outage events since "), ge[0]["title"])
        self.assertIn("the longest 9 hours, seen by active probing", ge[0]["title"])

    def test_ioda_leaves_out_blips_the_telescope_alone_and_feed_wide_drops(self):
        ioda = {cid: [a for a in p["alerts"] if a["source"] == "IODA"] for cid, p in self.pages.items()}
        for cid in ("isr", "fra", "nru", "tuv", "fsm", "mhl", "wsm", "vut", "slb"):
            self.assertEqual(ioda[cid], [], cid)
        self.assertEqual(sorted(a["title"].split(", seen by ")[1] for a in ioda["kir"]), ["active probing", "routing (BGP)"])
        self.assertEqual(self.pages["ton"]["alerts"][0]["title"], "An outage lasting 59 hours, seen by routing (BGP)")   # the older event is past 7 days

    def test_usgs_quakes_land_on_the_country_they_hit(self):
        irn = [a for a in self.pages["irn"]["alerts"] if a["source"] == "USGS"]
        self.assertEqual([(a["title"], a["level"]) for a in irn], [("M 5.1 - central Iran", "PAGER green")])
        self.assertFalse(any(a["source"] == "USGS" for p in self.pages.values() for a in p["alerts"] if p["id"] != "irn"))   # at sea: nowhere

    def test_the_world_list_has_each_alert_once_with_a_point(self):
        marks = D.world_alerts(self.pages)
        self.assertEqual(contract.validate(contract._head("alerts", "x", alerts=marks, sources=INFO)), [])
        drought = [m for m in marks if m["title"] == "Drought across 4 countries"]
        self.assertEqual(len(drought), 1)   # one event on four countries: one mark at GDACS's point
        self.assertEqual((drought[0]["at"], drought[0]["ll"], len(drought[0]["countries"])), ("event", [26.5, -2.0], 4))
        ebola = [m for m in marks if m["title"] == "Ebola disease caused by Bundibugyo virus"]
        self.assertGreaterEqual({c["id"] for m in ebola for c in m["countries"]}, {"cod", "ken", "nga"})
        self.assertTrue(all(m["at"] == "country" and len(m["countries"]) == 1 for m in ebola))   # a notice names countries: a mark on each
        cod = next(m for m in ebola if m["countries"][0]["id"] == "cod")
        self.assertEqual(cod["ll"], self.pages["cod"]["ll"])   # at the capital
        quake = [m for m in marks if m["source"] == "USGS"]
        self.assertEqual([(m["at"], m["countries"][0]["id"]) for m in quake], [("event", "irn")])
        geo = [m for m in marks if m["source"] == "IODA" and m["countries"][0]["id"] == "geo"]
        self.assertEqual([(m["title"], len(m["lines"])) for m in geo], [("Internet outage in Georgia", 1)])
        self.assertEqual([m["date"] for m in marks], sorted((m["date"] for m in marks), reverse=True))

    def test_alerts_become_rows_for_what_changed(self):
        rows = D.alert_feed(D.world_alerts(self.pages), self.pages)
        brief = contract._head("brief", "x", headline="", counts={}, regions=[], theatres=[], feed=rows, model={}, health=None, replay=None)
        brief["global"] = {}
        self.assertEqual(contract.validate(brief), [])   # each row has the feed's own fields
        ebola = [r for r in rows if r["title"] == "Ebola disease caused by Bundibugyo virus"]
        self.assertEqual(len(ebola), 1)   # one WHO notice on three countries: one row naming them, though the map marks each capital
        self.assertEqual((ebola[0]["where"], ebola[0]["to"], ebola[0]["theatre"], ebola[0]["detail"], ebola[0]["hazard"]),
                         ("Democratic Republic of the Congo, Kenya and Nigeria", {"view": "country", "id": "cod"}, "drc",
                          "WHO Disease Outbreak News", "outbreak"))
        kir = next(r for r in rows if r["where"] == "Kiribati")
        self.assertEqual((kir["title"], kir["theatre"]), ("Internet outage", ""))   # not in a theatre: on World only
        self.assertEqual(kir["detail"], "An outage lasting 59 hours, seen by routing (BGP). An outage lasting 2 hours, seen by active probing. IODA")
        quake = next(r for r in rows if r["hazard"] == "earthquake")
        self.assertEqual((quake["where"], quake["theatre"], quake["detail"]), ("Iran", "iran", "USGS, PAGER green"))
        drought = next(r for r in rows if r["hazard"] == "drought")
        self.assertEqual((drought["where"], drought["detail"]), ("4 countries", "GDACS Orange alert"))
        self.assertTrue(all(r["date"] for r in rows))

    def test_only_an_authority_s_top_level_rings_the_bell(self):
        row = {"date": "2026-12-12", "kind": "alert", "theatre": "", "title": "x", "detail": "", "to": {}}
        tiers = {lv: contract.tier(dict(row, level=lv)) for lv in ("Red", "Orange", "PAGER red", "PAGER orange", "PAGER yellow", None)}
        self.assertEqual(tiers, {"Red": "key", "Orange": "routine", "PAGER red": "key", "PAGER orange": "key", "PAGER yellow": "routine", None: "routine"})

    def test_the_feed_keeps_two_outages_on_one_day(self):
        """Every outage row is titled "Internet outage", so the feed tells them apart by place."""
        rows = [{"date": "2026-12-12", "kind": "alert", "theatre": "", "title": "Internet outage", "detail": "IODA",
                 "to": {"view": "country", "id": c}, "hazard": "internet outage", "where": n, "level": None}
                for c, n in (("gab", "Gabon"), ("pry", "Paraguay"))]
        f = contract.feed({"generated": "2026-12-12 17:00 UTC", "theatres": {}, "hist": {}, "map": {}, "alert_feed": rows})
        self.assertEqual(sorted(x["where"] for x in f if x["kind"] == "alert"), ["Gabon", "Paraguay"])
        self.assertTrue(all(x["tier"] == "routine" for x in f if x["kind"] == "alert"))

    def test_the_outside_forecast_is_views_own_figure_from_this_month(self):
        v = self.pages["irn"]["outlook"]["views"]
        self.assertEqual((v["month"], v["expected"], v["data"], v["run"]), ("2026-12", 12.0, "2026-10", "fatalities003_2026_10_t01"))
        self.assertEqual((len(v["months"]), v["year"]), (11, float(sum(range(12, 23)))))   # November is past; the run ends in October 2027
        self.assertEqual(self.pages["fra"]["outlook"]["views"]["expected"], 0.0)
        self.assertIsNone(self.pages["cod"]["outlook"]["views"])   # VIEWS's file holds no row for it here
        self.assertEqual(next(i for i in self.index if i["id"] == "irn")["expected"], 12.0)

    def test_ucdp_counts_state_based_deaths_in_the_release_month(self):
        irn = self.pages["irn"]["outlook"]["ucdp"]
        self.assertEqual((irn["month"], irn["deaths"], irn["version"]), ("2026-10", 47, "26.0.10"))
        self.assertEqual(self.pages["cod"]["outlook"]["ucdp"]["deaths"], 3)   # no shape on this map: by UCDP's name
        self.assertEqual(self.pages["fra"]["outlook"]["ucdp"]["deaths"], 0)

    def test_conflictforecast_gives_its_best_models_chances_of_an_outbreak(self):
        cf = self.pages["irn"]["outlook"]["cf"]
        self.assertEqual((cf["data"], cf["armed3"], cf["armed12"], cf["any3"], cf["any12"]), ("2026-10", 0.312, 0.6, 1.0, 1.0))
        self.assertEqual(cf["url"], "https://conflictforecast.org/")
        fr = self.pages["fra"]["outlook"]["cf"]
        self.assertEqual((fr["armed12"], fr["any3"], fr["any12"]), (0.011, None, 0.09))   # a blank figure stays blank
        self.assertIsNone(self.pages["cod"]["outlook"]["cf"])   # no row in the files

    def test_the_war_risk_listing_names_the_country_or_the_waters_off_it(self):
        ir = self.pages["irn"]["outlook"]["jwc"]
        self.assertEqual((ir["ref"], ir["issued"], ir["country"]), ("JWLA-035", "2026-09-16", True))
        self.assertTrue(ir["waters"][0].startswith("Persian/Arabian Gulf"))
        self.assertTrue(ir["url"].endswith("JWLA-035-Black-Sea.pdf"))   # the lake's copy is the same circular
        ua = self.pages["ukr"]["outlook"]["jwc"]
        self.assertEqual((ua["country"], ua["waters"]), (False, ["Sea of Azov, Black Sea and inland waters"]))
        self.assertIn("offshore installations", self.pages["guy"]["outlook"]["jwc"]["scope"])
        self.assertIsNone(self.pages["fra"]["outlook"]["jwc"])
        old = D.jwc_listing(ROWS, {"ref": "JWLA-034", "url": "https://example.org/old.pdf"})
        self.assertEqual(old["IR"]["url"], D.JWC_URL)   # an older circular's link is not used for this one

    def test_us_maritime_advisories_name_the_countries_on_the_waters_they_list(self):
        snap = {"advisories": [
            {"num": "2026-006", "title": "Red Sea, Bab el Mandeb Strait, Gulf of Aden, Arabian Sea, and Somali Basin-Houthi Attacks "
             "on Commercial Vessels", "from": "2026-03-26", "until": "2026-09-22", "url": "https://example.org/6"},
            {"num": "2026-001", "title": "Gulf of Guinea-Piracy and Armed Robbery", "from": None, "until": None, "url": "u"},
            {"num": "2025-010", "title": "Venezuela-Military Activity off Guyana", "from": None, "until": None, "url": "u"}]}
        got = D.marad_listing(ROWS, snap)
        self.assertEqual([a["num"] for a in got["YE"]["advisories"]], ["2026-006"])
        self.assertEqual(got["SO"]["advisories"][0]["from"], "2026-03-26")          # the Somali Basin
        self.assertEqual(got["NG"]["advisories"][0]["num"], "2026-001")
        self.assertEqual(got["GN"]["advisories"], [])          # the Gulf of Guinea is not Guinea
        self.assertEqual(got["VE"]["advisories"][0]["num"], "2025-010")
        self.assertEqual(got["GY"]["advisories"], [])          # named in the subject, after the last dash, not in the waters
        self.assertEqual(got["FR"], {"advisories": [], "url": D.MARAD_URL})
        self.assertIsNone(D.marad_listing(ROWS, None))
        self.assertIsNone(self.pages["irn"]["outlook"]["marad"])      # no snapshot read: no line on the page

    def test_a_point_at_sea_goes_to_the_nearest_coast_within_reach_and_a_point_deep_inland_to_none(self):
        rings = D.shapes(_square_topo(), ROWS)
        self.assertEqual(D.nearest_shore(55.0, 24.0, ROWS, rings, 370), "IR")      # about 110 km off the south coast
        self.assertIsNone(D.nearest_shore(55.0, 20.0, ROWS, rings, 370))          # 550 km out: open water
        self.assertEqual(D.nearest_shore(63.5, 30.0, ROWS, rings, 370), "IR")      # on land, near the edge
        self.assertIsNone(D.nearest_shore(54.0, 32.0, ROWS, rings, 370))          # deep inside: a mistyped position

    def test_ukmto_incidents_count_on_the_country_they_are_off_and_every_day_since_the_first_is_read(self):
        with tempfile.TemporaryDirectory() as base:
            inc = CS.ukmto_incidents([["UKMTO 1", "2026-12-10", "12.5", "43.4"], ["UKMTO 9", "2026-12-12", "12.5", "43.4"],
                                      ["UKMTO 10", "2026-12-12", "12.5", "43.4"], ["UKMTO 2", "2026-12-12", "26.5", "56.4"],
                                      ["UKMTO 3", "2026-12-12", "3.0", "60.0"], ["UKMTO 4", "2026-12-15", "26.5", "56.4"],
                                      ["bad", "", "x", "y"]])
            self.assertEqual(len(inc), 5)                                   # the same day and place listed twice counts once
            shore = lambda lon, lat: {43: "YE", 56: "OM"}.get(int(lon))
            now = dt.datetime(2026, 12, 15, 9, tzinfo=dt.timezone.utc)
            self.assertEqual(CS.ukmto_record(inc, shore, now.date(), base), 5)   # 10 to 14 December; the 15th is today
            self.assertEqual(CS.ukmto_record(inc, shore, now.date(), base), 5)   # rewritten, not appended
            vals, read = CS.load(base, now)
            self.assertEqual(vals["sea_incidents"], {"YE": {"2026-12-10": 1.0, "2026-12-12": 1.0}, "OM": {"2026-12-12": 1.0}})
            self.assertEqual(read["ukmto"], ["2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-14"])
            self.assertEqual([v for _, v in CS.series(vals, read, "sea_incidents", "YE")], [1.0, 0.0, 1.0, 0.0, 0.0])

    def test_crisiswatch_names_the_newest_issue_s_lists_and_the_one_before(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "crisiswatch.csv")
        with open(p, "w") as f:
            f.write("2024-07-01,alert,venezuela\n2026-11-01,deteriorated,ukraine\n2026-11-01,alert,israel-palestine\n"
                    "2026-12-01,alert,democratic-republic-of-congo\n2026-12-01,deteriorated,democratic-republic-of-congo\n"
                    "2026-12-01,improved,korean-peninsula\n2026-12-01,alert,video\n2026-12-01,alert,iran\n")
        cw = D.crisiswatch_outlook(ROWS, p)
        self.assertEqual(cw["CD"]["issue"], "2026-12")
        cd = [r["name"] for r in ROWS if r["iso2"] == "CD"][0]
        self.assertEqual(cw["CD"]["entries"], [{"entry": cd, "lists": ["alert", "deteriorated"]}])   # its own name, the lists in order
        self.assertEqual(cw["KR"]["entries"], cw["KP"]["entries"])                    # an entry across two countries
        self.assertEqual(cw["KR"]["entries"][0]["entry"], "Korean Peninsula")
        self.assertEqual(cw["UA"]["entries"], [])                                     # listed only in the issue before
        self.assertEqual(cw["UA"]["prev"], {"issue": "2026-11", "entries": [{"entry": "Ukraine", "lists": ["deteriorated"]}]})
        self.assertEqual(cw["PS"]["prev"]["entries"][0]["entry"], "Israel/Palestine")
        self.assertIsNone(cw["VE"]["prev"])                                           # an older issue is not shown
        self.assertEqual(cw["IR"]["entries"][0]["entry"], "Iran")                     # matched by countries.csv's name
        self.assertNotIn("FR", cw)                                                    # never listed
        self.assertEqual(D.crisiswatch_outlook(ROWS, os.path.join(d, "none.csv")), {})
        self.assertIn("cw", self.pages["cod"]["outlook"])   # the build reads the kept lists

    def test_dtm_shows_each_operation_s_newest_round_and_never_adds_operations_together(self):
        def row(op, date, rnd, n, **k):
            return dict({"operation": op, "admin0Pcode": "COD", "reportingDate": date + "T00:00:00", "roundNumber": rnd,
                         "numPresentIdpInd": n}, **k)
        payload = {"since": "2023-12-15", "faults": {}, "countries": {
            "COD": [row("North Kivu crisis", "2026-06-30", 4, 1500000), row("North Kivu crisis", "2026-10-31", 5, 1700000),
                    row("North Kivu crisis", "2026-10-31", 5, 20000),          # a split row of the same round is added in
                    row("Ituri crisis", "2026-09-30", 2, "830000"), row("Ituri crisis", "2026-09-30", 2, None)],
            "Haiti": [{"Operation": "Haiti", "ReportingDate": "2026-11-15", "RoundNumber": 9, "NumPresentIdpInd": 1041000}],
            "XXX": [row("Nowhere", "2026-01-01", 1, 5)]}}
        dtm = D.dtm_outlook(payload, ROWS)
        cd = dtm["CD"]["rounds"]
        self.assertEqual([r["operation"] for r in cd], ["North Kivu crisis", "Ituri crisis"])    # newest first, side by side
        self.assertEqual(cd[0], {"operation": "North Kivu crisis", "idps": 1720000, "date": "2026-10-31", "round": 5,
                                 "prev": {"idps": 1500000, "date": "2026-06-30"}})
        self.assertEqual((cd[1]["idps"], cd[1]["prev"]), (830000, None))
        self.assertEqual(dtm["HT"]["rounds"][0]["idps"], 1041000)    # matched by name; field case ignored
        self.assertEqual(dtm["CD"]["url"], D.DTM_URL)
        self.assertEqual(set(dtm), {"CD", "HT"})                      # an unknown code is left out
        self.assertEqual(D.dtm_outlook(None, ROWS), {})
        self.assertIn("dtm", self.pages["cod"]["outlook"])
        self.assertEqual(contract.validate(contract._head("country", "x", sources=INFO, **self.pages["cod"])), [])

    def test_acled_shows_the_newest_complete_month_against_the_year_before_and_never_adds_kinds(self):
        months = [f"{2025 + (m > 12)}-{(m - 1) % 12 + 1:02d}" for m in range(11, 25)]     # 2025-11 to 2026-12
        rows = [[mo, "UKR", "political_violence", 100, 50] for mo in months[:-2]]          # twelve months of 100 before November
        rows += [["2026-11", "UKR", "political_violence", 400, 90], ["2026-11", "UKR", "civilian_targeting", 30, 12],
                 ["2026-11", "UKR", "demonstration", 7, 1], ["2026-12", "UKR", "political_violence", 999, 999],   # partial month
                 ["2026-10", "FRA", "demonstration", 80, 0], ["2026-11", "XXX", "demonstration", 5, 0], ["2026-11", "UKR", "other", 3, 0]]
        payload = {"asked": "2026-12-12", "months": months, "fields": ["month", "iso3", "event_type", "events", "fatalities"], "rows": rows}
        got = D.acled_outlook(payload, ROWS)
        self.assertEqual(got["UA"], {"month": "2026-11", "violence": 400, "deaths": 90, "civilians": 30, "demonstrations": 7,
                                     "usual": {"violence": 100, "deaths": 50, "civilians": 0, "demonstrations": 0}, "url": D.ACLED_URL})
        self.assertEqual((got["FR"]["violence"], got["FR"]["demonstrations"], got["FR"]["usual"]["demonstrations"]), (0, 0, 0))
        self.assertEqual(set(got), {"UA", "FR"})                        # an unknown code is left out; a country with no row has none
        self.assertEqual(D.acled_outlook(dict(payload, asked="2025-11-02"), ROWS), {})   # no complete month in the file
        self.assertEqual(D.acled_outlook(None, ROWS), {})
        short = dict(payload, months=months[-4:])
        self.assertIsNone(D.acled_outlook(short, ROWS)["UA"]["usual"])  # too few months before it for a usual month
        self.assertIsNone(self.pages["cod"]["outlook"]["acled"])         # no acled file read: no count, not a zero
        _, demo = D.build(ROWS, D.demo_snapshots(), INFO, NOW)
        a = demo["cod"]["outlook"]["acled"]
        self.assertEqual((a["month"], a["violence"], a["deaths"]), ("2026-11", 300 + 23, 500))
        self.assertEqual(contract.validate(contract._head("country", "x", sources=INFO, **demo["cod"])), [])

    def test_one_word_for_how_well_it_sees(self):
        """The map's "Sees poorly" layer and the country list read one word per country (countrydata.overall)."""
        row = {i["id"]: i for i in self.index}
        self.assertEqual((row["irn"]["sees"], row["fra"]["sees"]), ("good", "poor"))   # a theatre; thin news and no theatre
        self.assertEqual(row["irn"]["map"], "Iran")
        def g(news, th, air="unknown", net="unknown", adv="good"):
            return D.overall([{"family": "Travel advice", "grade": adv}, {"family": "News events", "grade": news},
                              {"family": "Air traffic", "grade": air}, {"family": "Internet tests", "grade": net},
                              {"family": "Satellite heat", "grade": "good"}, {"family": "Theatre signals", "grade": th}])
        self.assertEqual(g("poor", "good"), "fair")                   # a theatre with thin news and nothing else read
        self.assertEqual(g("poor", "good", "fair", "poor"), "good")   # a theatre where the aircraft are still heard
        self.assertEqual(g("poor", "good", "poor", "poor"), "fair")   # a theatre where all three are thin
        self.assertEqual(g("poor", "poor", "poor", "poor"), "poor")   # only satellites and governments speak
        self.assertEqual(g("poor", "poor", "good", "good"), "fair")   # plenty of aircraft and tests, but thin news
        self.assertEqual(g("good", "poor", "good", "poor"), "good")
        self.assertEqual(g("fair", "poor", "good", "good"), "good")
        self.assertEqual(g("good", "poor", "fair", "fair"), "fair")
        self.assertEqual(g("good", "poor"), "fair")                   # one good family read
        self.assertEqual(g("unknown", "poor", "poor", "unknown"), "poor")
        self.assertEqual(g("unknown", "poor"), "unknown")             # none of the three read: no claim either way
        self.assertEqual({i["sees"] for i in self.index} - {"good", "fair", "poor", "unknown"}, set())

    def test_how_well_it_sees(self):
        irn = {s["family"]: s for s in self.pages["irn"]["sees"]}
        self.assertEqual(irn["News events"], {"family": "News events", "grade": "good", "says": "GDELT coded 1,850 events here on 10 Dec"})
        self.assertEqual(irn["Travel advice"]["grade"], "fair")   # two of four in this fixture
        self.assertEqual(irn["Theatre signals"]["grade"], "good")
        fra = {s["family"]: s for s in self.pages["fra"]["sees"]}
        self.assertEqual((fra["News events"]["grade"], fra["Theatre signals"]["grade"], fra["Travel advice"]["grade"]), ("poor", "poor", "poor"))

    def test_aircraft_and_internet_tests_count_toward_how_well_it_sees(self):
        sig = (SIG_VALS, SIG_READ)
        _, pages = D.build(ROWS, SNAPS, INFO, NOW, signals=sig)
        fra = {s["family"]: s for s in pages["fra"]["sees"]}
        self.assertEqual(fra["Air traffic"], {"family": "Air traffic", "grade": "good",
                                              "says": "GPSJam heard 4,200 aircraft reports over France on 11 Dec"})
        self.assertEqual((fra["Internet tests"]["grade"], fra["Satellite heat"]["grade"]), ("fair", "good"))
        mli = {s["family"]: s for s in pages["mli"]["sees"]}
        self.assertEqual(mli["Air traffic"]["grade"], "poor")
        self.assertEqual(mli["Air traffic"]["says"], "GPSJam heard no aircraft over Mali on 11 Dec: no ADS-B receiver hears its sky")
        self.assertEqual(mli["Internet tests"]["says"], "OONI's volunteers ran no internet tests in Mali on 11 Dec")
        self.assertEqual(D.overall(pages["mli"]["sees"]), "poor")
        self.assertEqual(D.overall(pages["fra"]["sees"]), "fair")    # thin news in this fixture, plenty of aircraft
        self.assertEqual(contract.validate(contract._head("country", "x", sources=INFO, **pages["fra"])), [])
        self.assertEqual([x["id"] for x in pages["fra"]["signals"]], [m for m in CS.METRICS if m not in CS.SEEN_ONLY])   # no port rows here
        unread = {s["family"]: s for s in self.pages["fra"]["sees"]}   # built without signals
        self.assertEqual((unread["Air traffic"]["grade"], unread["Air traffic"]["says"]), ("unknown", "GPSJam's file has not been read yet"))
        self.assertEqual(self.pages["fra"]["signals"], [])

    def test_a_source_that_could_not_be_read_says_so(self):
        info = dict(INFO, gdelt={"stored": None, "ok": False, "why": "not stored yet"})
        snaps = {k: v for k, v in SNAPS.items() if k != "gdelt"}
        _, pages = D.build(ROWS, snaps, info, NOW)
        news = next(s for s in pages["irn"]["sees"] if s["family"] == "News events")
        self.assertEqual((news["grade"], news["says"]), ("unknown", "GDELT's file not stored yet"))

    def test_theatres_and_neighbours(self):
        self.assertEqual(self.pages["egy"]["theatres"], [{"id": "israel", "name": C.THEATRES["israel"]["name"]}])
        self.assertIn({"id": "rwa", "name": "Rwanda"}, self.pages["cod"]["neighbours"])
        self.assertEqual(self.pages["fra"]["theatres"], [])
        lon, lat = self.pages["cod"]["ll"]
        self.assertTrue(-90 <= lat <= 90 and -180 <= lon <= 180)

    def test_reads_the_newest_manifest_row_and_checks_its_hash(self):
        d = tempfile.mkdtemp()
        body = json.dumps({"countries": []}).encode()
        sha = hashlib.sha256(body).hexdigest()
        man = os.path.join(d, "manifest-2026.csv")
        with open(man, "w") as f:
            f.write("stored_at,source,release,asset,rows,json_bytes,gz_bytes,sha256\n")
            f.write(f"2026-12-11T04:25:00Z,travel_uk,lake-travel_uk-2026-12,old.json.gz,0,0,0,{sha}\n")
            f.write(f"2026-12-12T04:25:00Z,travel_uk,lake-travel_uk-2026-12,new.json.gz,0,0,0,{sha}\n")
            f.write(f"2026-12-12T04:25:00Z,ioda,lake-ioda-2026-12,ioda.json.gz,0,0,0,{'0' * 64}\n")
        rows = D.latest([man])
        self.assertEqual(rows["travel_uk"]["asset"], "new.json.gz")
        asked = []

        def get(url):
            asked.append(url)
            return gzip.compress(body)
        snaps, info = D.read_lake(rows, "khourix/warwatch", get)
        self.assertEqual(asked[0], "https://github.com/khourix/warwatch/releases/download/lake-travel_uk-2026-12/new.json.gz")
        self.assertEqual(snaps["travel_uk"], {"countries": []})
        self.assertEqual((info["ioda"]["ok"], info["ioda"]["why"]), (False, "could not be read: hash differs from the manifest"))
        self.assertEqual(info["gdelt"], {"stored": None, "ok": False, "why": "not stored yet"})

    def test_write_demo_files(self):
        d = tempfile.mkdtemp()
        n = D.write(d, demo=True, now=NOW)
        self.assertEqual(n, len(ROWS) + 2)   # the list, the alerts and a file per country
        self.assertEqual(contract.check_dir(os.path.join(d, "data", "v1"))[:1], ["brief.json: missing"])   # only the contract's own files are missing
        with open(os.path.join(d, "data", "v1", "country", "cod.json")) as f:
            cod = json.load(f)
        self.assertEqual(cod["kind"], "country")
        self.assertEqual(cod["sources"]["ioda"]["why"], "not read in the demo")
        with open(os.path.join(d, "data", "v1", "alerts.json")) as f:
            marks = json.load(f)["alerts"]
        self.assertEqual([(m["source"], m["countries"][0]["id"]) for m in marks], [("WHO", "cod")])


def _gz(obj):
    return gzip.compress(json.dumps(obj).encode())


class CountrySignals(unittest.TestCase):
    """Per-country daily signals from the lake's whole-world files (countrysignals.py, docs/PER_COUNTRY.md phase 1)."""
    FIPS = {r["fips"]: r["iso2"] for r in ROWS if r["fips"]}

    def test_gdelt_counts_every_event_conflict_and_the_pair_before_force(self):
        payload = {"day": "2026-12-11", "fields": ["sqldate", "country_fips", "adm1", "root_code", "quad_class", "events"],
                   "rows": [["20261211", "IR", "IR07", "19", "4", 100], ["20261211", "IR", "IR", "13", "3", 20],
                            ["20261211", "IR", "IR", "15", "2", 5], ["20261211", "FR", "FR", "01", "1", 9], ["20261211", "XX", "", "01", "1", 4]]}
        day, v = CS.derive("gdelt", payload, self.FIPS, None)
        self.assertEqual(day, "2026-12-11")
        self.assertEqual(v["news_events"], {"IR": 125.0, "FR": 9.0})
        self.assertEqual(v["news_conflict"], {"IR": 100.0})
        self.assertEqual(v["news_preforce"], {"IR": 25.0})

    def test_translated_news_is_counted_like_gdelt_under_its_own_names(self):
        payload = {"day": "2026-12-13", "fields": ["sqldate", "country_fips", "adm1", "root_code", "quad_class", "events"],
                   "rows": [["20261213", "ML", "ML08", "19", "4", 30], ["20261213", "ML", "ML", "15", "2", 7]]}
        day, v = CS.derive("gdelt_tr", payload, self.FIPS, None)
        self.assertEqual(day, "2026-12-13")
        self.assertEqual(v, {"tr_events": {"ML": 37.0}, "tr_conflict": {"ML": 30.0}, "tr_preforce": {"ML": 7.0}})
        self.assertIn("gdelt_tr", CS.SOURCES)
        self.assertEqual(CS.METRICS["tr_events"][0], ("gdelt_tr",))

    def test_fires_land_on_the_country_under_each_cell(self):
        locate = CS.locator(ROWS, D.shapes(_square_topo(), ROWS))
        payload = {"day": "2026-12-11", "fields": ["lat", "lon", "points", "high_confidence", "night", "frp_sum", "frp_max"],
                   "cells": [[32.0, 53.0, 4, 1, 0, 9.0, 3.0], [32.1, 53.1, 2, 0, 1, 1.0, 1.0], [0.0, -30.0, 7, 0, 0, 1.0, 1.0]]}
        self.assertEqual(CS.derive("firms_n21", payload, {}, locate), ("2026-12-11", {"fires_n21": {"IR": 6.0}}))

    def test_aircraft_heard_and_the_share_with_bad_gps(self):
        locate = CS.locator(ROWS, D.shapes(_square_topo(), ROWS))
        centres = {"a": (32.0, 53.0), "b": (33.0, 54.0), "g": (42.0, 43.0), "s": (0.0, -30.0)}
        payload = {"day": "2026-12-10", "cells": [["a", 30, 10], ["b", 5, 5], ["g", 9, 1], ["s", 50, 0]]}
        day, v = CS.derive("gpsjam", payload, {}, locate, centres.get)
        self.assertEqual(v["air_aircraft"], {"IR": 50.0, "GE": 10.0})
        self.assertEqual(v["air_badgps"], {"IR": 30.0})   # Georgia's 10 aircraft are too few for a share

    def test_internet_tests_and_the_share_of_web_tests_interfered_with(self):
        payload = {"day": "2026-12-11", "rows": [
            {"probe_cc": "IR", "test_name": "web_connectivity", "measurement_count": 200, "anomaly_count": 50},
            {"probe_cc": "IR", "test_name": "signal", "measurement_count": 10, "anomaly_count": 10},
            {"probe_cc": "ML", "test_name": "web_connectivity", "measurement_count": 12, "anomaly_count": 1},
            {"probe_cc": "ZZ", "test_name": "web_connectivity", "measurement_count": 99, "anomaly_count": 0}]}
        _, v = CS.derive("ooni", payload, {}, None)
        self.assertEqual(v["net_tests"], {"IR": 210.0, "ML": 12.0})
        self.assertEqual(v["net_blocked"], {"IR": 25.0})

    def test_the_newest_file_of_a_day_wins_and_a_read_day_without_a_row_is_zero(self):
        d = tempfile.mkdtemp()
        now = dt.datetime(2026, 12, 12, 12, 0, tzinfo=dt.timezone.utc)
        CS.append(d, "early.json.gz", "ooni", "2026-12-10", {"net_tests": {"IR": 5.0, "ML": 1.0}}, "2026-12-11T01:00:00Z")
        CS.append(d, "late.json.gz", "ooni", "2026-12-10", {"net_tests": {"IR": 50.0}}, "2026-12-11T12:17:00Z")
        CS.append(d, "next.json.gz", "ooni", "2026-12-11", {"net_tests": {"IR": 60.0}}, "2026-12-12T12:17:00Z")
        CS.append(d, "old.json.gz", "ooni", "2025-08-01", {"net_tests": {"IR": 1.0}}, "2025-08-02T12:17:00Z")
        vals, read = CS.load(d, now)
        self.assertEqual(read["ooni"], ["2026-12-10", "2026-12-11"])   # August 2025 is past the year's window
        self.assertEqual(vals["net_tests"]["IR"], {"2026-12-10": 50.0, "2026-12-11": 60.0})
        self.assertNotIn("ML", vals["net_tests"])                        # only in the early file
        self.assertEqual(CS.series(vals, read, "net_tests", "ML"), [("2026-12-10", 0.0), ("2026-12-11", 0.0)])
        self.assertEqual(CS.latest(vals, read, "net_tests"), ("2026-12-11", {"IR": 60.0}))

    def test_fires_are_the_mean_of_the_satellites_read_that_day(self):
        read = {"firms_n20": ["2026-12-10", "2026-12-11"], "firms_n21": ["2026-12-11"]}
        vals = {"fires_n20": {"IR": {"2026-12-10": 10.0, "2026-12-11": 4.0}}, "fires_n21": {"IR": {"2026-12-11": 7.0}}}
        self.assertEqual(CS.series(vals, read, "fires", "IR"), [("2026-12-10", 10.0), ("2026-12-11", 5.5)])

    def test_the_page_block_gives_a_usual_once_two_weeks_are_kept(self):
        days = [(dt.date(2026, 11, 1) + dt.timedelta(days=i)).isoformat() for i in range(40)]
        read = {s: days for s in CS.SOURCES}
        vals = {"news_events": {"IR": {d: float(i) for i, d in enumerate(days)}}}
        b = {x["id"]: x for x in CS.block(vals, read, "IR")}
        ev = b["news_events"]
        self.assertEqual((ev["day"], ev["latest"], ev["kept"], len(ev["points"])), (days[-1], 39.0, 40, CS.SPARK))
        self.assertEqual(ev["usual"], 19.0)   # the median of the 39 days before
        short = {x["id"]: x for x in CS.block(vals, {s: days[-5:] for s in CS.SOURCES}, "IR")}["news_events"]
        self.assertIsNone(short["usual"])
        self.assertEqual((b["air_badgps"]["latest"], b["air_badgps"]["points"]), (None, []))   # a share has no zero
        self.assertEqual(set(b["news_events"]), set(contract.ITEMS["country.signals"]))
        self.assertEqual(ev["weeks"][-1], [(dt.date.fromisoformat(days[-1]) - dt.timedelta(days=dt.date.fromisoformat(days[-1]).weekday())).isoformat(),
                                           round(sum(range(dt.date.fromisoformat(days[-1]).weekday() + 1)) / (dt.date.fromisoformat(days[-1]).weekday() + 1) + 39 - dt.date.fromisoformat(days[-1]).weekday(), 2)])

    def test_update_reads_each_lake_file_once_and_tries_a_bad_one_again(self):
        d = tempfile.mkdtemp()
        now = dt.datetime(2026, 12, 12, 13, 0, tzinfo=dt.timezone.utc)
        good = {"day": "2026-12-11", "rows": [{"probe_cc": "IR", "test_name": "signal", "measurement_count": 3, "anomaly_count": 0}]}
        man = os.path.join(d, "manifest-2026.csv")
        with open(man, "w") as f:
            f.write("stored_at,source,release,asset,rows,json_bytes,gz_bytes,sha256\n")
            for asset, body in (("ooni-good.json.gz", good), ("gdelt-bad.json.gz", None), ("travel.json.gz", {})):
                sha = hashlib.sha256(json.dumps(body).encode()).hexdigest() if body is not None else "0" * 64
                src = asset.split("-")[0].split(".")[0]
                f.write(f"2026-12-12T12:17:00Z,{src},lake-{src}-2026-12,{asset},1,0,0,{sha}\n")
            f.write(f"2026-11-01T12:17:00Z,ooni,lake-ooni-2026-11,ooni-old.json.gz,1,0,0,{'0' * 64}\n")   # older than LOOKBACK
        asked = []

        def get(url):
            asked.append(url.rsplit("/", 1)[1])
            return _gz(good) if "good" in url else _gz({"day": "2026-12-11"})
        base = os.path.join(d, "country")
        self.assertEqual(CS.update([man], "khourix/warwatch", ROWS, {}, get, now, base), 1)
        self.assertEqual(sorted(asked), ["gdelt-bad.json.gz", "ooni-good.json.gz"])
        asked.clear()
        self.assertEqual(CS.update([man], "khourix/warwatch", ROWS, {}, get, now, base), 0)
        self.assertEqual(asked, ["gdelt-bad.json.gz"])   # the hash still differs; the good file is not read again
        vals, read = CS.load(base, now)
        self.assertEqual((vals["net_tests"]["IR"], read), ({"2026-12-11": 3.0}, {"ooni": ["2026-12-11"]}))

    def test_ucdp_events_go_to_ucdps_country_unless_it_did_not_list_the_one_on_the_map(self):
        named = CS.ucdp_namer(ROWS)
        def at(where):
            return lambda lon, lat: where
        def ev(country, day="2024-03-01", lon=1.0, lat=1.0):
            return {"country": country, "date_start": day, "longitude": lon, "latitude": lat}
        self.assertEqual(CS.ucdp_place(ev("Israel"), at("PS"), named), "PS")            # Gaza: UCDP codes it as Israel
        self.assertEqual(CS.ucdp_place(ev("DR Congo (Zaire)"), at("RW"), named), "CD")  # Goma, which the coarse map puts in Rwanda
        self.assertEqual(CS.ucdp_place(ev("Ukraine"), at("RU"), named), "UA")           # Crimea, which the map puts in Russia
        self.assertEqual(CS.ucdp_place(ev("Sudan", "2005-06-01"), at("SS"), named), "SS")   # before South Sudan was a state
        self.assertEqual(CS.ucdp_place(ev("Sudan", "2012-04-10"), at("SS"), named), "SD")   # after it: UCDP's call
        self.assertEqual(CS.ucdp_place(ev("Serbia (Yugoslavia)", "1999-04-01"), at("XK"), named), "XK")
        self.assertEqual(CS.ucdp_place(ev("Myanmar (Burma)", lon=None), at(None), named), "MM")   # no point: UCDP's name
        self.assertEqual(CS.ucdp_place(ev("Somewhere"), at("ML"), named), "ML")         # a name the table lacks: the map
        self.assertIsNone(CS.ucdp_place(ev("Somewhere"), at(None), named))

    def test_a_ucdp_release_is_a_month_of_days_each_marked_read(self):
        d = tempfile.mkdtemp()
        now = dt.datetime(2026, 12, 14, 13, 0, tzinfo=dt.timezone.utc)
        rel = {"version": "26.0.10", "events": [
            {"date_start": "2026-10-05", "country": "Iran", "longitude": None, "latitude": None, "best": 40, "type_of_violence": 1},
            {"date_start": "2026-10-05", "country": "Iran", "longitude": None, "latitude": None, "best": 7, "type_of_violence": 3},
            {"date_start": "2026-10-31", "country": "Mali", "longitude": None, "latitude": None, "best": 0, "type_of_violence": 2},
            {"date_start": "2026-09-28", "country": "Iran", "longitude": None, "latitude": None, "best": 99, "type_of_violence": 1}]}
        man = os.path.join(d, "manifest-2026.csv")
        with open(man, "w") as f:
            f.write("stored_at,source,release,asset,rows,json_bytes,gz_bytes,sha256\n")
            f.write("2026-12-12T04:27:03Z,ucdp_candidate,lake-ucdp_candidate-2026-12,ucdp_candidate-x.json.gz,4,0,0,"
                    f"{hashlib.sha256(json.dumps(rel).encode()).hexdigest()}\n")
        base = os.path.join(d, "country")
        self.assertEqual(CS.update([man], "khourix/warwatch", ROWS, {}, lambda url: _gz(rel), now, base), 1)
        self.assertEqual(CS.update([man], "khourix/warwatch", ROWS, {}, lambda url: _gz(rel), now, base), 0)   # read once
        vals, read = CS.load(base, now)
        self.assertEqual((read["ucdp"][0], read["ucdp"][-1], len(read["ucdp"])), ("2026-10-01", "2026-10-31", 31))
        self.assertEqual(vals["deaths"]["IR"], {"2026-10-05": 47.0})        # the September straggler is left out
        self.assertEqual(vals["deaths_state"]["IR"], {"2026-10-05": 40.0})
        self.assertEqual(vals["conflict_events"]["ML"], {"2026-10-31": 1.0})
        pts = CS.series(vals, read, "deaths", "IR")
        self.assertEqual((pts[0], pts[4], len(pts)), (("2026-10-01", 0.0), ("2026-10-05", 47.0), 31))
        b = {x["id"]: x for x in CS.block(vals, read, "IR")}["deaths"]
        self.assertEqual((b["day"], b["latest"], b["source"]), ("2026-10-31", 0.0, "UCDP"))
        self.assertEqual(CS.from_ucdp(rel["events"], CS.ucdp_months("26.1"), None, CS.ucdp_namer(ROWS)), {})   # not a candidate

    def test_portwatch_days_are_written_once_and_a_country_without_ports_has_no_line(self):
        d = tempfile.mkdtemp()
        now = dt.datetime(2026, 12, 15, 9, 0, tzinfo=dt.timezone.utc)

        def pw(days):
            return {"fields": ["import", "portcalls"], "rows": [[x, c, 10, n] for x in days for c, n in (("COD", 2), ("IRN", 30))]}
        a, b = pw(["2026-12-01", "2026-12-02"]), pw(["2026-12-01", "2026-12-02", "2026-12-03"])
        b["rows"][0][3] = 99   # a later file's value for a day already read is not written again
        man = os.path.join(d, "manifest-2026.csv")
        with open(man, "w") as f:
            f.write("stored_at,source,release,asset,rows,json_bytes,gz_bytes,sha256\n")
            for stamp, asset, x in (("2026-12-13T06:10:00Z", "portwatch-a.json.gz", a), ("2026-12-14T06:10:00Z", "portwatch-b.json.gz", b),
                                    ("2026-12-15T06:10:00Z", "portwatch-c.json.gz", b)):
                f.write(f"{stamp},portwatch,lake-portwatch-2026-12,{asset},4,0,0,{hashlib.sha256(json.dumps(x).encode()).hexdigest()}\n")
        files = {"portwatch-a.json.gz": a, "portwatch-b.json.gz": b, "portwatch-c.json.gz": b}
        base = os.path.join(d, "country")
        self.assertEqual(CS.update([man], "khourix/warwatch", ROWS, {}, lambda url: _gz(files[url.rsplit("/", 1)[-1]]), now, base), 3)
        self.assertEqual(CS.update([man], "khourix/warwatch", ROWS, {}, lambda url: _gz(a), now, base), 0)   # each file once
        with open(os.path.join(base, "portwatch", "2026.csv")) as f:
            self.assertEqual(len(f.readlines()), 6)    # three days of two countries, each written once
        vals, read = CS.load(base, now)
        self.assertEqual(read["portwatch"], ["2026-12-01", "2026-12-02", "2026-12-03"])
        self.assertEqual(vals["port_calls"]["CD"], {"2026-12-01": 2.0, "2026-12-02": 2.0, "2026-12-03": 2.0})
        ids = lambda iso: [x["id"] for x in CS.block(vals, read, iso)]
        self.assertIn("port_calls", ids("IR"))
        self.assertNotIn("port_calls", ids("CH"))    # no row in the record: no line of zeros
        self.assertIn("deaths", ids("CH"))           # other counts still read a missing row as 0
        with self.assertRaises(ValueError):
            CS.from_portwatch({"fields": ["import"], "rows": []}, {})

    def test_airspace_warnings_come_from_the_news_job_and_a_country_with_no_notam_has_no_line(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 15, 13, 0, tzinfo=dt.timezone.utc)
        CS.append_backfill(base, "notam", "2026-12-13", {"airspace_warn": {"IR": 40.0, "FR": 0.0}, "notams": {"IR": 90.0, "FR": 300.0}})
        CS.append_backfill(base, "notam", "2026-12-14", {"airspace_warn": {"IR": 47.0}, "notams": {"IR": 95.0}})
        vals, read = CS.load(base, now)
        self.assertEqual(read["notam"], ["2026-12-13", "2026-12-14"])
        self.assertEqual(vals["airspace_warn"]["IR"], {"2026-12-13": 40.0, "2026-12-14": 47.0})
        self.assertEqual(CS.series(vals, read, "airspace_warn", "FR"), [("2026-12-13", 0.0), ("2026-12-14", 0.0)])
        ids = lambda iso: [x["id"] for x in CS.block(vals, read, iso)]
        self.assertIn("airspace_warn", ids("IR"))
        self.assertIn("airspace_warn", ids("FR"))       # in the feed with no warning: a line at 0
        self.assertNotIn("airspace_warn", ids("CD"))    # not in the feed: no line of zeros

    def test_entsoe_keeps_a_full_day_s_load_and_a_country_off_its_grid_has_no_line(self):
        d = tempfile.mkdtemp()
        now = dt.datetime(2026, 12, 15, 13, 0, tzinfo=dt.timezone.utc)

        def es(day, de):
            return {"day": day, "fields": ["mean_mw", "min_mw", "hours"], "missing": {"MT": "nothing reported (HTTP Error 400)"},
                    "areas": {"DE": [de, de - 9000.0, 24.0], "UA": [11000.0, 9000.0, 12.0]}}
        files = {"entsoe-a.json.gz": es("2026-12-13", 55000.0), "entsoe-b.json.gz": es("2026-12-14", 52000.5)}
        man = os.path.join(d, "manifest-2026.csv")
        with open(man, "w") as f:
            f.write("stored_at,source,release,asset,rows,json_bytes,gz_bytes,sha256\n")
            for stamp, asset in (("2026-12-14T12:20:00Z", "entsoe-a.json.gz"), ("2026-12-15T12:20:00Z", "entsoe-b.json.gz")):
                f.write(f"{stamp},entsoe,lake-entsoe-2026-12,{asset},2,0,0,{hashlib.sha256(json.dumps(files[asset]).encode()).hexdigest()}\n")
        base = os.path.join(d, "country")
        self.assertEqual(CS.update([man], "khourix/warwatch", ROWS, {}, lambda url: _gz(files[url.rsplit("/", 1)[-1]]), now, base), 2)
        vals, read = CS.load(base, now)
        self.assertEqual(read["entsoe"], ["2026-12-13", "2026-12-14"])
        self.assertEqual(vals["power_mean"]["DE"], {"2026-12-13": 55000.0, "2026-12-14": 52000.5})
        self.assertEqual(vals["power_min"]["DE"]["2026-12-14"], 43000.5)
        self.assertNotIn("UA", vals["power_mean"])    # half a day reported: not the day's mean
        ids = lambda iso: [x["id"] for x in CS.block(vals, read, iso)]
        self.assertIn("power_mean", ids("DE"))
        self.assertNotIn("power_mean", ids("UA"))     # no full day kept yet: no line
        self.assertNotIn("power_mean", ids("CD"))     # not on ENTSO-E's grid: no line of zeros
        self.assertEqual(CS.series(vals, read, "power_mean", "UA"), [])   # a level: a read day with no row is no value

    def test_military_aircraft_come_from_the_adsb_backfill_and_a_day_read_with_no_row_is_zero(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 15, 13, 0, tzinfo=dt.timezone.utc)
        mc = CS.MilCountries(lambda lo, la: "UA" if lo > 22 else "PL")
        mc.add("aaaaaa", ["mil", "tanker"], [[1, 50.0, 30.0], [2, 50.0, 20.0]])
        mc.add("bbbbbb", ["mil"], [[1, 50.0, 31.0]])
        CS.append_backfill(base, "adsb", "2026-12-13", mc.values())
        CS.append_backfill(base, "adsb", "2026-12-14", {"air_mil": {"UA": 3.0}})
        vals, read = CS.load(base, now)
        self.assertEqual(read["adsb"], ["2026-12-13", "2026-12-14"])
        self.assertEqual(vals["air_mil"]["UA"], {"2026-12-13": 2.0, "2026-12-14": 3.0})
        self.assertEqual(vals["air_tanker"]["PL"], {"2026-12-13": 1.0})
        self.assertEqual(CS.series(vals, read, "air_mil", "PL"), [("2026-12-13", 1.0), ("2026-12-14", 0.0)])
        sig = {x["id"]: x for x in CS.block(vals, read, "CH")}
        self.assertEqual(sig["air_mil"]["latest"], 0.0)          # every country gets the line: none heard is 0
        self.assertEqual(sig["air_mil"]["source"], "adsb.lol")

    def test_demo_values_make_valid_pages(self):
        _, pages = D.build(ROWS, SNAPS, INFO, NOW, signals=CS.demo())
        self.assertEqual(contract.validate(contract._head("country", "x", sources=INFO, **pages["cod"])), [])
        self.assertEqual({x["id"]: x["latest"] for x in pages["cod"]["signals"]}["air_aircraft"], 900.0)


def _zip(name, text):
    import io
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(name, text)
    return b.getvalue()


def _gdelt_line(day, fips, root, quad):
    f = [""] * 58
    f[1], f[28], f[29], f[30], f[33], f[34], f[51], f[52] = day, root, quad, "1", "1", "1", fips, fips
    return "\t".join(f)


def _gdelt2_line(day, fips, root, quad):
    f = [""] * 61
    f[1], f[28], f[29], f[30], f[33], f[34], f[53], f[54] = day, root, quad, "1", "1", "1", fips, fips
    return "\t".join(f)


class CountryBackfill(unittest.TestCase):
    """The record before the lake began, from each source's archive (countrybackfill.py, docs/PER_COUNTRY.md phase 2)."""
    NOW = dt.datetime(2026, 12, 13, 8, 0, tzinfo=dt.timezone.utc)

    def test_days_newest_first_less_those_done_or_read_by_the_build(self):
        import countrybackfill as B
        live = {"2026-12-10", "2026-12-11"}
        todo = B.days_todo("gdelt", self.NOW, {"2026-12-08": "*"}, live)
        self.assertEqual(todo[:2], ["2026-12-09", "2026-12-07"])     # the build's first day caps it; done days are skipped
        self.assertEqual(todo[-1], B.FIRST["gdelt"])
        self.assertEqual(B.days_todo("gpsjam", self.NOW, {}, set())[0], "2026-12-11")   # two days back, as the lake reads it
        yr = B.days_todo("ooni", self.NOW, {}, set(), (2019, 2019))
        self.assertEqual((yr[0], yr[-1], len(yr)), ("2019-12-31", "2019-01-01", 365))

    def test_a_run_reads_gdelt_and_ooni_once_and_marks_a_day_the_archive_lacks(self):
        import countrybackfill as B
        base = tempfile.mkdtemp()
        text = "\n".join([_gdelt_line("20261208", "IR", "19", "4"), _gdelt_line("20261208", "IR", "13", "3"),
                          _gdelt_line("20261101", "FR", "01", "1")])

        def get_bytes(url):
            if "20261208" in url:
                return _zip("20261208.export.CSV", text)
            raise RuntimeError("HTTP 404 @ data.gdeltproject.org")

        def get(url, **kw):
            if "test_name=web_connectivity" in url:
                return {"result": [{"measurement_start_day": "2026-12-11", "probe_cc": "IR", "measurement_count": 100, "anomaly_count": 30}]}
            return {"result": [{"measurement_start_day": "2026-12-11", "probe_cc": "IR", "measurement_count": 150},
                               {"measurement_start_day": "2026-12-10", "probe_cc": "ML", "measurement_count": 4}]}
        saved, pause = dict(B.FIRST), dict(B.PAUSE)
        B.FIRST.update(gdelt="2026-12-07", ooni="2026-12-09")
        B.PAUSE.update(gdelt=0, ooni=0)
        try:
            n = B.run(["gdelt", "ooni", "firms_n20"], 1, base, self.NOW, get, get_bytes, key="", rows=ROWS, rings={}, log=lambda *a: None)
            self.assertEqual(n, {"gdelt": 1, "ooni": 4})                 # FIRMS without a key is skipped
            done = CS.backfilled(base, "gdelt")
            self.assertEqual(done, {"2026-12-12": "-", "2026-12-11": "-", "2026-12-10": "-", "2026-12-09": "-",
                                    "2026-12-08": "*", "2026-12-07": "-"})
            self.assertEqual(B.run(["gdelt", "ooni"], 1, base, self.NOW, get, get_bytes, key="", rows=ROWS, rings={},
                                   log=lambda *a: None), {})            # nothing left to read
        finally:
            B.FIRST.clear()
            B.FIRST.update(saved)
            B.PAUSE.update(pause)
        vals, read = CS.load(base, self.NOW)
        self.assertEqual(read["gdelt"], ["2026-12-08"])                   # a day the archive lacks is not a day read
        self.assertEqual((vals["news_events"]["IR"], vals["news_conflict"]["IR"], vals["news_preforce"]["IR"]),
                         ({"2026-12-08": 2.0}, {"2026-12-08": 1.0}, {"2026-12-08": 1.0}))
        self.assertEqual(vals["news_events"]["FR"], {"2026-12-08": 1.0})  # an older event added that day counts on that day
        self.assertEqual(read["ooni"], ["2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12"])
        self.assertEqual((vals["net_tests"]["IR"], vals["net_blocked"]["IR"]), ({"2026-12-11": 150.0}, {"2026-12-11": 30.0}))
        self.assertEqual(CS.series(vals, read, "net_tests", "ML")[:3], [("2026-12-09", 0.0), ("2026-12-10", 4.0), ("2026-12-11", 0.0)])

    def test_translated_days_are_read_whole_and_a_day_the_archive_mostly_lacks_is_a_gap(self):
        import countrybackfill as B
        base = tempfile.mkdtemp()
        asked = []

        def get_bytes(url):
            asked.append(url)
            name = url.rsplit("/", 1)[1]
            if name.startswith("20261210"):
                return _zip(name[:-4], _gdelt2_line("20261210", "ML", "19", "4"))
            raise RuntimeError("HTTP 404 @ data.gdeltproject.org")      # 11 December: no files at all
        saved, pause = dict(B.FIRST), dict(B.PAUSE)
        B.FIRST.update(gdelt_tr="2026-12-10")
        B.PAUSE.update(gdelt_tr=0)
        try:
            n = B.run(["gdelt_tr"], 1, base, dt.datetime(2026, 12, 12, 8, 0, tzinfo=dt.timezone.utc), None, get_bytes,
                      key="", rows=ROWS, rings={}, log=lambda *a: None)
        finally:
            B.FIRST.clear()
            B.FIRST.update(saved)
            B.PAUSE.update(pause)
        self.assertEqual(n, {"gdelt_tr": 1})
        self.assertEqual(len(asked), 192)                                  # two days of 96 files
        self.assertEqual(CS.backfilled(base, "gdelt_tr"), {"2026-12-11": "-", "2026-12-10": "*"})
        vals, read = CS.load(base, dt.datetime(2026, 12, 12, 8, 0, tzinfo=dt.timezone.utc))
        self.assertEqual(read["gdelt_tr"], ["2026-12-10"])
        self.assertEqual((vals["tr_events"]["ML"], vals["tr_conflict"]["ML"]), ({"2026-12-10": 96.0}, {"2026-12-10": 96.0}))

    def test_a_day_the_build_read_wins_over_the_backfill(self):
        base = tempfile.mkdtemp()
        CS.append_backfill(base, "ooni", "2026-12-10", {"net_tests": {"IR": 5.0, "ML": 2.0}})
        CS.append_backfill(base, "ooni", "2026-12-09", {"net_tests": {"IR": 7.0}})
        CS.append(base, "ooni-x.json.gz", "ooni", "2026-12-10", {"net_tests": {"IR": 50.0}}, "2026-12-11T12:17:00Z")
        vals, read = CS.load(base, self.NOW)
        self.assertEqual(read["ooni"], ["2026-12-09", "2026-12-10"])
        self.assertEqual(vals["net_tests"]["IR"], {"2026-12-09": 7.0, "2026-12-10": 50.0})
        self.assertNotIn("ML", vals["net_tests"])

    def test_portwatch_is_read_a_week_of_every_country_at_a_time_and_written_as_each_week_is_read(self):
        import countrybackfill as B
        base = tempfile.mkdtemp()
        asked, fail = [], {"on": True}

        def get(url, retries=2, timeout=120):
            import urllib.parse as up
            where = dict(up.parse_qsl(url.split("?", 1)[1]))["where"]
            asked.append(where)
            if fail["on"]:
                return {"error": {"code": 500, "message": "down"}}
            a, b = where[14:24], where[-11:-1]
            days = ["2026-12-06", "2026-12-07", "2026-12-08", "2025-12-30"]
            feats = [{"attributes": {"date": int(dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp() * 1000),
                                     "ISO3": c, "portcalls": int(d[-1])}} for d in days if a <= d < b for c in ("COD", "IRN")]
            return {"features": feats}
        todo = ["2026-12-09", "2026-12-08", "2026-12-07", "2026-12-06", "2025-12-31"]
        B.PAUSE["portwatch"], pause = 0, B.PAUSE["portwatch"]
        try:
            iso3 = {"COD": "CD", "IRN": "IR"}
            self.assertEqual(B.portwatch_fill(base, todo, get, iso3, lambda *a: None, 9e12), 0)   # the first week failed
            self.assertEqual(CS.backfilled(base, "portwatch"), {})
            fail["on"] = False
            self.assertEqual(B.portwatch_fill(base, todo, get, iso3, lambda *a: None, 9e12), 5)
        finally:
            B.PAUSE["portwatch"] = pause
        self.assertEqual(asked[1:], ["date >= DATE '2026-12-03' AND date < DATE '2026-12-10'",
                                     "date >= DATE '2025-12-25' AND date < DATE '2026-01-01'"])   # one week each, newest first
        done = CS.backfilled(base, "portwatch")
        self.assertEqual(done, {"2026-12-09": "-", "2026-12-08": "*", "2026-12-07": "*", "2026-12-06": "*", "2025-12-31": "-"})
        r, rows = CS.read_year(base, "portwatch", "2026", set())
        self.assertEqual(rows["2026-12-08"], {"CD": ["8"], "IR": ["8"]})
        self.assertEqual(B.days_todo("portwatch", self.NOW, {}, set())[0], "2026-11-22")   # three weeks back

    def test_the_whole_record_a_month_at_a_time(self):
        base = tempfile.mkdtemp()
        for d in ("2024-01-01", "2024-01-02", "2024-02-01"):
            CS.append_backfill(base, "ooni", d, {"net_tests": {"IR": 10.0}, "net_blocked": {"IR": 20.0}} if d != "2024-01-02" else {})
        CS.append_backfill(base, "firms_n20", "2024-01-01", {"fires_n20": {"IR": 10.0}})
        CS.append_backfill(base, "firms_n21", "2024-01-01", {"fires_n21": {"IR": 20.0}})
        CS.append_backfill(base, "firms_n20", "2024-01-02", {"fires_n20": {"IR": 4.0}})
        CS.append_backfill(base, "gdelt_tr", "2024-01-01", {"tr_events": {"IR": 6.0}, "tr_preforce": {"IR": 2.0}})   # stored, not shown
        long = CS.monthly(base)
        months, span = long
        self.assertEqual(months["tr_events"]["by"]["IR"], [["2024-01", 6.0]])
        self.assertNotIn("tr_preforce", months)
        self.assertEqual(months["net_tests"]["by"]["IR"], [["2024-01", 5.0], ["2024-02", 10.0]])   # 10 then 0, a day each
        self.assertEqual(months["net_blocked"]["by"]["IR"], [["2024-01", 20.0], ["2024-02", 20.0]])  # a share has no zero
        self.assertEqual(months["fires"]["by"]["IR"], [["2024-01", 9.5]])   # (10 + 20) / 2 on the 1st, 4 on the 2nd
        self.assertEqual(span["ooni"], ("2024-01-01", 3))
        vals, read = CS.load(base, dt.datetime(2024, 2, 2, tzinfo=dt.timezone.utc))
        b = {x["id"]: x for x in CS.block(vals, read, "IR", long)}
        self.assertEqual((b["net_tests"]["since"], b["net_tests"]["kept"], b["net_tests"]["months"]),
                         ("2024-01-01", 3, [["2024-01", 5.0], ["2024-02", 10.0]]))
        self.assertEqual(b["net_tests"]["weeks"], [["2024-01-01", 5.0], ["2024-01-29", 10.0]])
        ml = {x["id"]: x for x in CS.block(vals, read, "ML", long)}
        self.assertEqual(ml["net_tests"]["months"], [["2024-01", 0.0], ["2024-02", 0.0]])   # read, and nothing there

    def test_ucdp_is_read_from_the_yearly_release_then_the_candidate_months_in_one_go(self):
        import countrybackfill as B
        base = tempfile.mkdtemp()
        page = ('<a href="https://ucdp.uu.se/downloads/ged/ged251-csv.zip">old</a>'
                '<a href="https://ucdp.uu.se/downloads/ged/ged261-csv.zip">26.1</a>'
                '<a href="https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_01_26_09.csv">Jan-Sep</a>'
                '<a href="https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_0_9.csv">Sep</a>'
                '<a href="https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_0_10.csv">Oct</a>')
        plan = B.ucdp_plan(page)
        self.assertEqual((min(plan), max(plan), len(plan)), ("1989-01", "2026-10", 37 * 12 + 10))
        self.assertTrue(plan["2025-12"].endswith("ged261-csv.zip"))
        self.assertTrue(plan["2026-08"].endswith("v26_01_26_09.csv"))
        self.assertTrue(plan["2026-09"].endswith("v26_0_9.csv"))     # a month's own file before the file of several
        head = "country,date_start,longitude,latitude,best,type_of_violence\n"
        files = {"ged261-csv.zip": _zip("GEDEvent_v26_1.csv", head + "Rwanda,1994-04-07 00:00:00.000,30.06,-1.95,500,3\n"
                                                                     "Iran,2026-01-02 00:00:00.000,51.4,35.7,9,1\n"),
                 "GEDEvent_v26_01_26_09.csv": (head + "Iran,2026-01-02,51.4,35.7,3,1\n").encode(),
                 "GEDEvent_v26_0_9.csv": (head + "Mali,2026-09-30,-4.0,17.0,6,2\n").encode(),
                 "GEDEvent_v26_0_10.csv": (head + "Mali,2026-10-01,-4.0,17.0,2,2\n").encode()}
        asked = []

        def get_bytes(url):
            asked.append(url.rsplit("/", 1)[1])
            return files[url.rsplit("/", 1)[1]]
        with open(os.path.join(base, "read.csv"), "w") as f:
            f.write("ucdp_candidate-x.json.gz,ucdp,2026-10-01\n")   # the build has read October from the lake
        n = B.run(["ucdp"], 1, base=base, now=self.NOW, get=lambda url, **k: page, get_bytes=get_bytes, rows=ROWS, rings={},
                  log=lambda *a: None)
        self.assertEqual(sorted(asked), ["GEDEvent_v26_01_26_09.csv", "GEDEvent_v26_0_9.csv", "ged261-csv.zip"])
        done = CS.backfilled(base, "ucdp")
        self.assertEqual((min(done), max(done), n["ucdp"]), ("1989-01-01", "2026-09-30", len(done)))
        vals, read = CS.load(base, self.NOW, days=400)
        self.assertEqual(vals["deaths"]["IR"], {"2026-01-02": 3.0})   # 2026 from the candidate file, not the yearly one
        self.assertEqual(vals["deaths"]["ML"], {"2026-09-30": 6.0})
        months, _ = CS.monthly(base)
        self.assertIn(["1994-04", round(500 / 30, 1)], months["deaths"]["by"]["RW"])
        self.assertEqual(B.run(["ucdp"], 1, base=base, now=self.NOW, get=lambda url, **k: page, get_bytes=get_bytes, rows=ROWS,
                               rings={}, log=lambda *a: None), {})   # every day before the build's first is done


if __name__ == "__main__":
    unittest.main()
