"""Candidate sites for the watch list (sitecandidates.py, docs/SITES.md). Run with test_warwatch.py. The Wikidata rows copy
the shape of a SPARQL JSON answer after sparql() flattens it: one row per item, class, country and operator."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sitecandidates as SC  # noqa: E402

WD = "http://www.wikidata.org/entity/"


def _site(sid, lat, lon, category="military", kind="air", src="wikidata", countries=(), operators=()):
    return {"id": sid, "name": sid, "lat": lat, "lon": lon, "category": category, "kind": kind, "src": src,
            "countries": set(countries), "operators": set(operators)}


class SiteCandidatesTest(unittest.TestCase):
    def test_wikidata_rows_make_one_site_per_item_with_its_countries_operators_and_kind(self):
        rows = [
            {"item": WD + "Q1", "label": "Al Dhafra Air Base", "coord": "Point(54.5481 24.2481)", "iso3": "ARE",
             "opIso3": "USA", "clsLabel": "military base"},
            {"item": WD + "Q1", "label": "Al Dhafra Air Base", "coord": "Point(54.5481 24.2481)", "iso3": "ARE",
             "opIso3": "ARE", "clsLabel": "airbase"},
            {"item": WD + "Q2", "label": "Tartus", "coord": "Point(35.87 34.9)", "clsLabel": "naval base"},
            {"item": WD + "Q3", "label": "On the Moon", "coord": "<http://www.wikidata.org/entity/Q405> Point(1 2)"},
            {"item": WD + "Q4", "label": "No place", "coord": "Point(0 0)"},
            {"item": "<" + WD + "Q5>", "label": "Upper case", "coord": "POINT(10.5 20.25)", "clsLabel": "Missile base"},
            {"item": WD + "Q6", "label": "On Earth", "coord": "<http://www.wikidata.org/entity/Q2> Point(3 4)"},
            {"item": WD + "Q7", "label": "Loring", "coord": "Point(-67.9 46.9)", "clsLabel": "airbase", "useLabel": "in use"},
            {"item": WD + "Q7", "label": "Loring", "coord": "Point(-67.9 46.9)", "clsLabel": "airbase", "useLabel": "closed"},
            {"item": WD + "Q8", "label": "Clark", "coord": "Point(120.5 15.2)", "clsLabel": "airbase", "until": "1991-11-26T00:00:00Z"},
            {"item": WD + "Q9", "label": "Subic", "coord": "Point(120.3 14.8)", "clsLabel": "naval base", "until": "1992-11-24T00:00:00Z"},
            {"item": WD + "Q9", "label": "Subic", "coord": "Point(120.3 14.8)", "clsLabel": "military base"},
            {"item": WD + "Q10", "label": "Old", "coord": "Point(5 5)", "clsLabel": "airbase",
             "rank": "http://wikiba.se/ontology#DeprecatedRank"},
            {"item": WD + "Q11", "label": "Loring", "coord": "Point(-67.9 46.9)", "clsLabel": "airbase",
             "desc": "former United States Air Force base in Maine"},
            {"item": WD + "Q12", "label": "Kulbakino", "coord": "Point(32.0 47.0)", "clsLabel": "airbase",
             "desc": "air base of the Ukrainian Air Force, a former Soviet base"},
            {"item": WD + "Q13", "coord": "Point(121.2 24.9)", "clsLabel": "airbase", "name_zh": "清泉崗空軍基地", "name_ja": "清泉崗"},
        ]
        got = {s["id"]: s for s in SC.from_wikidata(rows, "military", SC.military_kind)}
        self.assertEqual(sorted(got), ["wd:Q1", "wd:Q12", "wd:Q13", "wd:Q2", "wd:Q5", "wd:Q6", "wd:Q9"])   # another globe, 0,0, closed, ended
        self.assertEqual(got["wd:Q13"]["name"], "清泉崗空軍基地")                     # no English name: the first language found
        self.assertEqual(got["wd:Q9"]["kind"], "base")                       # its naval base statement ended in 1992
        self.assertEqual((got["wd:Q5"]["lat"], got["wd:Q5"]["lon"], got["wd:Q5"]["kind"]), (20.25, 10.5, "missile"))
        q1 = got["wd:Q1"]
        self.assertEqual((q1["lat"], q1["lon"]), (24.2481, 54.5481))         # WKT gives longitude first
        self.assertEqual(q1["kind"], "air")                                  # the airbase class beats the plain one
        self.assertEqual(q1["countries"], {"ARE"})
        self.assertEqual(q1["operators"], {"USA", "ARE"})
        self.assertEqual(got["wd:Q2"]["kind"], "naval")

    def test_sparql_falls_back_to_the_next_endpoint(self):
        asked = []

        def get(url, data=None, headers=None):
            asked.append(url)
            if "qlever" in url:
                raise RuntimeError("HTTP Error 403: Forbidden")
            return json.dumps({"results": {"bindings": [{"item": {"type": "uri", "value": WD + "Q7"}}]}}).encode()

        self.assertEqual(SC.sparql("SELECT ?item WHERE {}", get), [{"item": WD + "Q7"}])
        self.assertEqual(len(asked), 2)
        empty = json.dumps({"results": {"bindings": []}}).encode()
        answers = iter([empty, json.dumps({"results": {"bindings": [{"x": {"value": "1"}}]}}).encode()])
        self.assertEqual(SC.sparql("q", lambda *a, **k: next(answers)), [{"x": "1"}])   # no rows from the first: ask the next
        with self.assertRaises(RuntimeError):
            SC.sparql("q", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))

    def test_wri_keeps_large_plants_and_every_nuclear_one(self):
        text = ("country,name,gppd_idnr,capacity_mw,latitude,longitude,primary_fuel\n"
                "UKR,Zaporizhzhia,UKR0001,6000,47.51,34.58,Nuclear\n"
                "CHE,Beznau,CHE0001,365,47.55,8.23,Nuclear\n"
                "IRN,Damavand,IRN0001,2868,35.53,51.94,Gas\n"
                "IRN,Small,IRN0002,120,35.0,51.0,Gas\n"
                "XXX,Bad,X1,abc,1,2,Gas\n")
        got = {s["id"]: s for s in SC.from_wri(text)}
        self.assertEqual(sorted(got), ["wri:CHE0001", "wri:IRN0001", "wri:UKR0001"])
        self.assertEqual((got["wri:CHE0001"]["category"], got["wri:CHE0001"]["kind"]), ("nuclear", "nuclear"))
        self.assertEqual((got["wri:IRN0001"]["category"], got["wri:IRN0001"]["kind"]), ("energy", "power"))
        self.assertEqual(got["wri:UKR0001"]["countries"], {"UKR"})

    def test_world_port_index_columns_are_found_by_name_and_small_harbours_left_out(self):
        text = ("\ufeffOID_,World Port Index Number,Region Name,Main Port Name,Country Code,Latitude,Longitude,Harbor Size\n"
                "1,48870,Persian Gulf,BANDAR ABBAS,Iran,27.15,56.2167,Large\n"
                "2,48880,Persian Gulf,QESHM,Iran,26.95,56.27,Small\n"
                "3,46870,Red Sea,PORT SUDAN,Sudan,19.6,37.233,M\n")
        got = SC.from_wpi(text)
        self.assertEqual([(s["id"], s["name"]) for s in got], [("wpi:48870", "Bandar Abbas"), ("wpi:46870", "Port Sudan")])
        with self.assertRaises(RuntimeError):
            SC.from_wpi("a,b,c\n1,2,3\n")                                    # no such columns: the last list's ports stay

    def test_merge_keeps_the_first_source_and_drops_military_sites_at_a_base(self):
        sites = [
            _site("wri:A", 30.0, 50.0, "energy", "power", "wri"),
            _site("osm:w1", 30.005, 50.005, "energy", "oilgas", "osm"),        # 0.7 km from wri:A, same category: one site
            _site("wd:Q9", 30.0, 50.0, "nuclear", "nuclear"),                 # another category at the same spot stays
            _site("wd:Q10", 25.12, 51.32),                                    # at a base of bases.json
            _site("wd:Q11", 25.30, 51.32),                                    # 20 km away from it
            _site("wpi:7", 30.001, 50.0, "energy", "power", "wpi"),
        ]
        got = [s["id"] for s in SC.merge(sites, bases=[{"lat": 25.117, "lon": 51.315}])]
        self.assertEqual(got, ["wd:Q9", "wd:Q11", "wri:A"])

    def test_place_uses_the_map_then_the_shore_then_the_source_and_puts_crimea_in_ukraine(self):
        rows = [{"iso2": "RU", "iso3": "RUS", "map_name": "Russia", "lat_min": "40", "lat_max": "50", "lon_min": "30", "lon_max": "40"},
                {"iso2": "QA", "iso3": "QAT", "map_name": "Qatar", "lat_min": "24.4", "lat_max": "26.2", "lon_min": "50.7", "lon_max": "51.7"}]
        rings = {"RU": [[(30.0, 40.0), (40.0, 40.0), (40.0, 50.0), (30.0, 50.0)]],
                 "QA": [[(50.7, 24.4), (51.7, 24.4), (51.7, 26.2), (50.7, 26.2)]]}
        sites = SC.place([_site("belbek", 44.69, 33.57), _site("moscow", 45.0, 38.0, operators=["RUS"]),
                          _site("offshore", 25.0, 51.8), _site("far", 10.0, 10.0, countries=["NGA"]),
                          _site("nowhere", -10.0, -10.0)], rows, rings)
        got = {s["id"]: (s["iso3"], s["operator"]) for s in sites}
        self.assertEqual(got["belbek"], ("UKR", "RUS"))
        self.assertEqual(got["moscow"], ("RUS", "RUS"))
        self.assertEqual(got["offshore"], ("QAT", "QAT"))                     # about 10 km off the map's coast
        self.assertEqual(got["far"], ("NGA", "NGA"))                          # the map gives nothing: the source's country
        self.assertEqual(got["nowhere"], ("", ""))

    def test_build_keeps_added_days_and_a_failed_sources_rows(self):
        d = tempfile.mkdtemp()
        path, bases = os.path.join(d, "site_candidates.csv"), os.path.join(d, "bases.json")
        with open(bases, "w") as f:
            json.dump([{"lat": 25.117, "lon": 51.315}], f)
        rows = [{"iso2": "QA", "iso3": "QAT", "map_name": "Qatar", "lat_min": "24.4", "lat_max": "26.2", "lon_min": "50.7", "lon_max": "51.7"}]
        rings = {"QA": [[(50.7, 24.4), (51.7, 24.4), (51.7, 26.2), (50.7, 26.2)]]}
        first = {"wikidata": lambda: [_site("wd:Q1", 25.5, 51.2)], "wri": lambda: [_site("wri:Q", 25.0, 51.5, "energy", "power", "wri")],
                 "wpi": lambda: [], "osm": lambda: [], "gem": lambda: []}
        sites, report = SC.build(rows, rings, first, today=dt.date(2026, 12, 18), path=path, bases_path=bases)
        self.assertEqual(report["wikidata"], 1)
        self.assertTrue(report["wpi"].startswith("failed, kept 0"))
        second = dict(first, wikidata=lambda: [_site("wd:Q1", 25.5, 51.2), _site("wd:Q2", 25.9, 51.4)],
                      wri=lambda: (_ for _ in ()).throw(RuntimeError("HTTP Error 503")))
        sites, report = SC.build(rows, rings, second, today=dt.date(2027, 1, 3), path=path, bases_path=bases)
        got = {r["id"]: r for r in SC.read(path)}
        self.assertEqual(sorted(got), ["wd:Q1", "wd:Q2", "wri:Q"])
        self.assertEqual(got["wd:Q1"]["added"], "2026-12-18")                 # first seen stays
        self.assertEqual(got["wd:Q2"]["added"], "2027-01-03")
        self.assertEqual((got["wri:Q"]["iso3"], got["wri:Q"]["added"]), ("QAT", "2026-12-18"))   # kept from the last list
        self.assertTrue(report["wri"].startswith("failed, kept 1"))
        self.assertEqual({r["tier"] for r in got.values()}, {"3"})
        with open(path) as f:
            self.assertTrue(f.readline().startswith("# Contains data from Wikidata"))

    def test_a_failed_wikidata_question_keeps_only_its_own_rows(self):
        d = tempfile.mkdtemp()
        path, bases = os.path.join(d, "site_candidates.csv"), os.path.join(d, "bases.json")
        with open(bases, "w") as f:
            json.dump([], f)
        rows = [{"iso2": "QA", "iso3": "QAT", "map_name": "Qatar", "lat_min": "24.4", "lat_max": "26.2", "lon_min": "50.7", "lon_max": "51.7"}]
        rings = {"QA": [[(50.7, 24.4), (51.7, 24.4), (51.7, 26.2), (50.7, 26.2)]]}
        first = {"wikidata military": lambda: [_site("wd:Q1", 25.5, 51.2)],
                 "wikidata nuclear": lambda: [_site("wd:Q2", 25.0, 51.5, "nuclear", "nuclear")]}
        SC.build(rows, rings, first, today=dt.date(2026, 12, 18), path=path, bases_path=bases)
        second = {"wikidata military": lambda: [], "wikidata nuclear": lambda: [_site("wd:Q3", 25.9, 51.4, "nuclear", "nuclear")]}
        sites, report = SC.build(rows, rings, second, today=dt.date(2027, 1, 3), path=path, bases_path=bases)
        self.assertEqual(sorted(r["id"] for r in SC.read(path)), ["wd:Q1", "wd:Q3"])   # Q2 is gone: its question answered
        self.assertTrue(report["wikidata military"].startswith("failed, kept 1"))

    def test_fire_list_gives_named_refineries_and_ports_only(self):
        p = os.path.join(tempfile.mkdtemp(), "fire_sites.csv")
        with open(p, "w") as f:
            f.write("# licence line\nid,name,kind,lat,lon,src\n"
                    "osm:w1,Abadan Refinery,oilgas,30.35,48.28,osm\nosm:w2,,oilgas,30.0,48.0,osm\n"
                    "osm:w3,Bandar Abbas port,port,27.1,56.2,osm\nosm:w4,Some base,military,30,50,osm\n"
                    "gem:f:1,Ras Laffan LNG,oilgas,25.9,51.55,gem\nggfr:1,Field,flare,30,50,ggfr\n")
        got = [(s["id"], s["category"], s["kind"]) for s in SC.fire_list_sites(p)]
        self.assertEqual(got, [("osm:w1", "energy", "oilgas"), ("osm:w3", "transport", "port"), ("gem:f:1", "energy", "oilgas")])


if __name__ == "__main__":
    unittest.main()
