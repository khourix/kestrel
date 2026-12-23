"""Sea lanes as places (lanes.py, tools/lanes-build.py's lanes.geojson; KESTREL_SPEC.md sections 5.6, 6.5 and K5): every
lane has a shape, all 16 lane files of the demo render validate, an incident inside a shape counts and one outside does
not, and map/lanes.json keeps its budget. Run with test_kestrel.py."""
import datetime as dt
import gzip
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("KESTREL_HISTORY", tempfile.mkdtemp())
import contract  # noqa: E402
import countrydata  # noqa: E402
import dashboard  # noqa: E402
import demo  # noqa: E402
import geo  # noqa: E402
import lanes  # noqa: E402
import run  # noqa: E402
import theatres as TH  # noqa: E402

MAP_GZ = 20_000      # map/lanes.json, bytes gzipped (section 14)
SQUARE = {"type": "Polygon", "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]], [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]]}


class Shapes(unittest.TestCase):
    def test_every_lane_in_theatres_json_has_a_shape(self):
        self.assertEqual(set(lanes.load_shapes()), set(TH.load()["lanes"]))

    def test_inside_outside_and_a_hole(self):
        self.assertTrue(lanes.contains(SQUARE, 2, 2))
        self.assertFalse(lanes.contains(SQUARE, 12, 2))
        self.assertFalse(lanes.contains(SQUARE, 5, 5))        # in the hole

    def test_a_fixture_incident_inside_counts_and_one_outside_does_not(self):
        shape = lanes.load_shapes()["red_sea"]
        today = "2026-12-11"
        inc = [("2026-12-10", 20.0, 38.5),       # mid Red Sea
               ("2026-12-09", 30.0, 50.0),       # inland Iran
               ("2026-08-01", 20.0, 38.5)]       # inside, but older than 90 days
        self.assertEqual(lanes.incidents_in(shape, inc, today), [("2026-12-10", 20.0, 38.5)])


class LaneFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.data = dashboard.build_data(run.evaluate(demo.scenario("buildup")), "2026-12-12 04:30 UTC", True, demo.extras("buildup"), geo.load())
        countrydata.write(cls.tmp.name, demo=True, topo=geo.load(), into=cls.data)
        cls.n = lanes.write(cls.tmp.name, cls.data, now=dt.datetime(2026, 12, 12, 4, 30, tzinfo=dt.timezone.utc), demo=True)
        root = os.path.join(cls.tmp.name, "data", "v1")
        cls.lanes = {}
        for fn in sorted(os.listdir(os.path.join(root, "lane"))):
            with open(os.path.join(root, "lane", fn), encoding="utf-8") as f:
                cls.lanes[fn[:-5]] = json.load(f)
        with open(os.path.join(root, "map", "lanes.json"), "rb") as f:
            cls.map_bytes = f.read()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_all_16_lane_files_validate(self):
        self.assertEqual(len(self.lanes), 16)
        self.assertEqual(self.n, 17)
        schema = contract.load_schema("lane")
        bad = {k: p for k, v in self.lanes.items() for p in [contract.schema_problems(v, schema) + contract.validate(v)] if p}
        self.assertEqual(bad, {})

    def test_shores_theatres_and_tripwires(self):
        red = self.lanes["red_sea"]
        self.assertIn("yem", [s["id"] for s in red["shores"]])
        self.assertIn("yemen", [t["id"] for t in red["theatres"]])
        self.assertEqual(sorted(r["id"] for r in red["tripwires"]), [] if not red["tripwires"] else ["dark", "sea"])
        for r in red["tripwires"]:     # the contract's Tripwire shape (section 5.4), as a country's file carries them
            self.assertTrue({"id", "short", "name", "on", "tested"} <= set(r))
        bab = self.lanes["bab_el_mandeb"]
        self.assertEqual(len(bab["incidents"]), 1)            # the demo's incident in the strait; the Gulf of Aden one is not in it
        self.assertEqual(len(self.lanes["gulf_of_aden"]["incidents"]), 1)
        self.assertTrue(bab["lead"].startswith("Bab el-Mandeb: 1 incident in 30 days"))

    def test_an_incident_says_what_happened_to_which_ship_and_where(self):
        """Every row of a lane's list read "Incident reported to UKMTO" (makeover step 4)."""
        self.assertEqual(self.lanes["bab_el_mandeb"]["incidents"][0]["text"], "Attack on a tanker near the Bab el-Mandeb")
        self.assertEqual(self.lanes["gulf_of_aden"]["incidents"][0]["text"], "Incident reported to UKMTO")   # one with no words keeps the plain ones
        row = lambda t: [f"UKMTO 9: {t} 2026-12-10", "2026-12-10", "12.5", "43.33333"]
        said = lambda t: lanes.incident_words([row(t)]).get(("2026-12-10", 12.5, 43.333))
        self.assertEqual(said("Attack, Tanker tkr near Strait of Hormuz"), "Attack on a tanker near the Strait of Hormuz")
        self.assertEqual(said("Suspicious Activity, Other OTHER near Southern Arabian Gulf"), "Suspicious activity around a ship near the southern Persian Gulf")
        self.assertEqual(said("Advisory, Cargo - near UKMTO VRA"), "Advisory about a cargo ship")
        self.assertEqual(said("Hijack"), "Hijack of a ship")
        self.assertIsNone(said("Something new, Tanker near Gulf of Oman"))

    def test_an_incident_has_the_id_of_its_report(self):
        """A row of a lane's list opens the report's own page, which ships.json holds under the same id."""
        import shipreports
        got = self.lanes["bab_el_mandeb"]["incidents"][0]
        self.assertEqual(got["id"], [shipreports.ident(r[0], r[1]) for r in shipreports.demo(got["day"]) if r[4] == "Bab el Mandeb"][0])
        self.assertEqual(lanes.incident_ids([["UKMTO 9: Hijack 2026-12-10", "2026-12-10", "12.5", "43.33333"], ["Other 3", "2026-12-10", "1", "2"]]),
                         {("2026-12-10", 12.5, 43.333): "ukmto-2026-9"})

    def test_the_map_file_keeps_its_budget(self):
        self.assertLessEqual(len(gzip.compress(self.map_bytes)), MAP_GZ)


def _series(sid, end, days, value=lambda i: 10.0):
    e = dt.date.fromisoformat(end)
    return {"id": sid, "points": [((e - dt.timedelta(days=days - 1 - i)).isoformat(), value(i)) for i in range(days)]}


class Sources(unittest.TestCase):
    """The review of K5: PortWatch transits come first; GFW's vessel-hours stand in, labelled as hours and kept out of the
    lead; a stalled UKMTO list never reads as a calm lane."""
    TODAY = "2026-12-12"

    def _file(self, lid, series=(), ukmto_day="2026-12-11", nearest=None):
        tm = TH.load()
        return lanes.lane_file(lid, tm["lanes"][lid], lanes.load_shapes().get(lid), "2026-12-12 04:30 UTC", self.TODAY, tm, [],
                               list(series), [], ukmto_day=ukmto_day, nearest=nearest)

    def test_portwatch_transits_come_first(self):
        f = self._file("suez", [_series("choke_suez", "2026-12-11", 120), _series("portwatch_suez", "2026-12-11", 120)])
        tr = [s for s in f["signals"] if s["id"] in ("transits", "hours")]
        self.assertEqual([(s["id"], s["src"], s["label"]) for s in tr], [("transits", "portwatch_suez", "Ships through the canal")])
        self.assertIn("ships at 14% of the usual 74 a day", f["lead"])

    def test_a_closed_strait_never_reads_as_usual(self):
        """21 December 2026: months at 4 ships a day had become Hormuz's usual, so the page said "as usual" of a shut strait."""
        f = self._file("hormuz", [_series("portwatch_hormuz", "2026-12-11", 300, lambda i: 4.0)])
        s = next(x for x in f["signals"] if x["id"] == "transits")
        self.assertEqual((s["usual"], s["usual_of"]), (90, "2023 to 2025"))
        self.assertLess(s["usual_share"], .05)
        self.assertIn("ships at 4% of the usual 90 a day", f["lead"])

    def test_a_straits_page_and_its_theatres_question_give_one_number(self):
        import contract
        series = [_series("hormuz_cross_iran", "2026-12-12", 300, lambda i: 9.0), _series("portwatch_hormuz", "2026-12-07", 300, lambda i: 4.0 + i % 2)]
        s = next(x for x in self._file("hormuz", series)["signals"] if x["id"] == "transits")
        q = contract.question({"generated": "2026-12-12 04:30 UTC", "ship_attacks": [], "series": [{"id": x["id"], "l": "", "pts": x["points"]} for x in series]}, "iran")
        self.assertEqual((s["week"], s["week_to"], s["by"], s["also"]), (q["value"], q["last"], q["by"], q["also"]))
        self.assertEqual([x["by"] for x in s["also"]], ["hormuz.now"])

    def test_a_sea_ukmto_does_not_hear_from_has_no_count_of_its_reports(self):
        """The Baltic's page said "0 incidents in 30 days" from a list that covers the Indian Ocean, the Red Sea and the Gulf."""
        for lid in ("baltic_sea", "black_sea", "caribbean", "malacca"):
            f = self._file(lid)
            self.assertEqual([s["id"] for s in f["signals"]], [])
            self.assertNotIn("incidents in 30 days", f["lead"])
            self.assertEqual(f["health"]["families"], [])
        self.assertIn("0 incidents in 30 days", self._file("gulf_of_aden")["lead"])
        self.assertLessEqual(lanes.UKMTO_LANES, set(TH.load()["lanes"]))

    def test_a_sea_nobody_counts_names_the_nearest_strait_that_is_counted(self):
        lanes_of, shapes = TH.load()["lanes"], lanes.load_shapes()
        counted = [_series(f"portwatch_{f}", "2026-12-11", 120) for f in lanes.CHOKE_SERIES.values()]
        near = lambda lid, series=counted: (lanes.nearest_counted(lid, shapes, lanes_of, series) or {}).get("id")
        self.assertEqual([near(x) for x in ("persian_gulf", "red_sea", "black_sea", "south_china_sea", "caribbean")],
                         ["hormuz", "bab_el_mandeb", "bosporus", "taiwan_strait", "panama"])
        self.assertIsNone(near("baltic_sea"))                  # the Bosporus is 1,650 km off
        self.assertIsNone(near("hormuz"))                      # counted itself
        self.assertEqual(near("red_sea", [x for x in counted if x["id"] != "portwatch_bab"]), "suez")
        self.assertIsNone(near("persian_gulf", []))
        self.assertEqual(self._file("red_sea", nearest={"kind": "lane", "id": "suez", "name": "Suez Canal"})["nearest"]["id"], "suez")
        self.assertNotIn("nearest", self._file("red_sea"))

    def test_the_best_year_is_the_usual_elsewhere(self):
        pts = [(d, v) for d, v in _series("x", "2026-12-11", 800, lambda i: 100.0 if i < 450 else 40.0)["points"]]
        self.assertEqual(lanes.normal("bosporus", pts), (100.0, None))
        self.assertAlmostEqual(lanes.share(pts, lanes.normal("bosporus", pts)), .4)
        self.assertIsNone(lanes.normal("bosporus", pts[-200:]))      # under a year: the 90 days before, as until now
        self.assertAlmostEqual(lanes.share(pts[-200:]), 1.0)

    def test_attacks_count_each_incident_once(self):
        rows = [["UKMTO 250: Attack, Tanker near Gulf of Aden 2026-12-09", "2026-12-09", "11.8", "43.7"],
                ["UKMTO 250: Attack, Tanker near Gulf of Aden 2026-12-10", "2026-12-10", "11.8", "43.7"],
                ["UKMTO 251: Suspicious Activity near Gulf of Oman 2026-12-10", "2026-12-10", "25", "58"],
                ["UKMTO 240: Attack, Cargo near Strait of Hormuz 2026-11-01", "2026-11-01", "26.4", "56.4"], ["broken"], []]
        self.assertEqual([(a["n"], a["day"]) for a in lanes.attacks(rows, self.TODAY)], [("250", "2026-12-10")])
        shapes = lanes.load_shapes()
        self.assertEqual(lanes.lane_at(26.33, 56.27, shapes), "hormuz")     # the strait before the gulf around it
        self.assertIsNone(lanes.lane_at(28.25, 5.04, shapes))               # a misplaced point in the Sahara

    def test_gfw_hours_alone_are_labelled_and_kept_out_of_the_lead(self):
        f = self._file("hormuz", [_series("choke_hormuz", "2026-12-11", 120)])
        self.assertEqual([s["id"] for s in f["signals"] if s["id"] in ("transits", "hours")], ["hours"])
        self.assertNotIn("transits", f["lead"])

    def test_stale_transits_leave_the_lead(self):
        f = self._file("hormuz", [_series("portwatch_hormuz", "2026-11-20", 120)])   # 22 days old: past 8 days and the grace
        self.assertTrue(next(x for x in f["health"]["families"] if x["id"] == "transits")["late"])
        self.assertNotIn("transits", f["lead"])

    def test_a_stalled_ukmto_list_is_not_a_calm_lane(self):
        fresh, stalled, never = (self._file("red_sea", ukmto_day=d) for d in ("2026-12-11", "2026-11-01", None))
        inc = lambda f: next(s for s in f["signals"] if s["id"] == "sea_incidents")
        self.assertEqual(inc(fresh)["day"], "2026-12-11")
        self.assertIn("0 incidents in 30 days", fresh["lead"])
        for f in (stalled, never):
            self.assertNotIn("incidents", f["lead"])
        self.assertTrue(next(x for x in stalled["health"]["families"] if x["id"] == "sea_incidents")["late"])

    def test_the_ukmto_day_is_the_last_fetch_that_answered(self):
        stamps = {"ukmto_feed": "2026-11-01T06:00", "ukmto_iran": "2026-10-30T06:00"}
        self.assertEqual(lanes.ukmto_day(stamps.get), "2026-11-01")
        self.assertIsNone(lanes.ukmto_day({}.get))
        # a real (not demo) write with a stalled feed: every lane's lead leaves incidents out, though the cached list has days
        with tempfile.TemporaryDirectory() as tmp:
            lanes.write(tmp, {"generated": "2026-12-12 04:30 UTC"}, now=dt.datetime(2026, 12, 12, 4, 30, tzinfo=dt.timezone.utc),
                        ok_last=stamps.get)
            with open(os.path.join(tmp, "data", "v1", "lane", "red_sea.json"), encoding="utf-8") as f:
                red = json.load(f)
        self.assertNotIn("incidents", red["lead"])
        self.assertEqual(next(s for s in red["signals"] if s["id"] == "sea_incidents")["day"], "2026-11-01")
        self.assertTrue(next(x for x in red["health"]["families"] if x["id"] == "sea_incidents")["late"])

    def test_the_share_uses_calendar_windows(self):
        # a gap of 40 missing days inside the base: the 90 days before the newest 7 are still counted by date, not by row
        pts = [p for p in _series("x", "2026-12-11", 200, lambda i: 20.0 if i >= 193 else 10.0)["points"]
               if not ("2026-10-01" <= p[0] < "2026-11-10")]
        self.assertAlmostEqual(lanes.share(pts), 2.0)
        self.assertIsNone(lanes.share([]))


if __name__ == "__main__":
    unittest.main()
