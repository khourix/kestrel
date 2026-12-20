"""Sea lanes as places (lanes.py, tools/lanes-build.py's lanes.geojson; KESTREL_SPEC.md sections 5.6, 6.5 and K5): every
lane has a shape, all 16 lane files of the demo render validate, an incident inside a shape counts and one outside does
not, and map/lanes.json keeps its budget. Run with test_warwatch.py."""
import datetime as dt
import gzip
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("WARWATCH_HISTORY", tempfile.mkdtemp())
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
        bab = self.lanes["bab_el_mandeb"]
        self.assertEqual(len(bab["incidents"]), 1)            # the demo's incident in the strait; the Gulf of Aden one is not in it
        self.assertEqual(len(self.lanes["gulf_of_aden"]["incidents"]), 1)
        self.assertTrue(bab["lead"].startswith("Bab el-Mandeb: 1 incident in 30 days"))

    def test_the_map_file_keeps_its_budget(self):
        self.assertLessEqual(len(gzip.compress(self.map_bytes)), MAP_GZ)


if __name__ == "__main__":
    unittest.main()
