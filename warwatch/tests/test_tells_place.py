"""Tripwires at their own place (tells.evaluate_places, rollup, the place record and forward/tells_place.csv;
docs/TRIPWIRES_BY_PLACE_PLAN.md, KESTREL_SPEC.md section 6.4). Run with test_warwatch.py."""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import placeseries as PS  # noqa: E402
import tells  # noqa: E402

TODAY = "2026-12-11"


def _days(n, end=TODAY):
    e = dt.date.fromisoformat(end)
    return [(e - dt.timedelta(days=n - 1 - i)).isoformat() for i in range(n)]


def _tankers(surge_last=0, n=200):
    """A tanker count of 1 a day, with `surge_last` days of 6 at the end."""
    ds = _days(n)
    return [(d, 6.0 if i >= n - surge_last else 1.0) for i, d in enumerate(ds)]


class Fields(unittest.TestCase):
    def test_every_tripwire_names_its_place(self):
        for t in tells.TELLS:
            self.assertIn(t["place"], tells.PLACE_KINDS)
            self.assertTrue(all("{p}" in p and "." in p for p in t["pseries"]), t["id"])
        self.assertEqual(next(t for t in tells.TELLS if t["id"] == "tankers")["place"], "country")   # aircraft, not a lane


class Evaluate(unittest.TestCase):
    def test_on_off_and_not_watched(self):
        series = {"air_tanker.qat": _tankers(3), "air_tanker.irq": _tankers(0), "air_tanker.mlt": _tankers(3, n=60)}
        rows = tells.evaluate_places(lambda k: series.get(k, []), [("country", "qat"), ("country", "irq"), ("country", "mlt")],
                                     TODAY, record={})
        tk = {pid: next(r for r in rs if r["id"] == "tankers") for (_, pid), rs in rows.items()}
        self.assertTrue(tk["qat"]["on"])
        self.assertEqual(tk["qat"]["src"], "air_tanker.qat")
        self.assertEqual(tk["qat"]["since"], "2026-12-10")   # the 3-day mean reaches 4 a day on the second day of 6
        self.assertIs(tk["irq"]["on"], False)
        self.assertIsNone(tk["mlt"]["on"])        # under 90 days of data: "Not watched here", never off
        self.assertNotIn("sea", [r["id"] for r in rows[("country", "qat")]])   # a lane tripwire is not a country's

    def test_a_country_the_source_never_saw_does_not_watch(self):
        rec = ({"air_tanker": {"QA": {}}}, {"adsb": _days(200)})
        get = PS.lookup(record=rec, iso2_of={"qat": "QA"})
        self.assertEqual(get("air_tanker.qat"), [])


class Advice(unittest.TestCase):
    def test_once_a_day_and_a_late_uk_update_still_counts(self):
        class Store:
            def __init__(self):
                self.rows = {}

            def load(self, sid):
                return self.rows.get(sid, [])

            def append(self, sid, v, when):
                self.rows.setdefault(sid, []).append((when, v))
        st = Store()
        pages = {"irq": {"advice": [{"gov": "us", "level": 4}, {"gov": "uk", "date": "2026-12-09"}]}}
        morning = dt.datetime(2026, 12, 10, 6, tzinfo=dt.timezone.utc)
        self.assertEqual(PS.advice(pages, morning, st), 2)
        self.assertEqual(PS.advice(pages, morning, st), 0)
        pages["irq"]["advice"][1]["date"] = "2026-12-10"
        self.assertEqual(PS.advice(pages, morning.replace(hour=15), st), 1)
        self.assertEqual([v for _, v in st.rows["fcdo.irq"]], [0.0, 1.0])
        self.assertEqual([v for _, v in st.rows["state.irq"]], [4.0])
        # an update late on the 10th that no build saw that day counts on the 11th
        st.rows["fcdo.irq"] = [("2026-12-10T06:00", 0.0)]
        PS.advice(pages, morning + dt.timedelta(days=1), st)
        self.assertEqual(st.rows["fcdo.irq"][-1][1], 1.0)


class Rollup(unittest.TestCase):
    def test_a_core_member_sets_the_theatre_and_a_party_does_not(self):
        series = {"air_tanker.qat": _tankers(3), "air_tanker.irn": _tankers(0), "air_tanker.rus": _tankers(3)}
        places = [("country", "qat"), ("country", "irn"), ("country", "rus")]
        rows = tells.evaluate_places(lambda k: series.get(k, []), places, TODAY, record={})
        up = {r["id"]: r for r in tells.rollup("gulf", rows, ["qat", "irn"], [], [], {"qat": "Qatar"})}
        self.assertTrue(up["tankers"]["on"])
        self.assertEqual(up["tankers"]["place"], {"kind": "country", "id": "qat", "name": "Qatar"})
        self.assertEqual(up["tankers"]["line"], "On in Qatar since 10 Dec")
        self.assertEqual(up["tankers"]["watched"], 2)
        self.assertIsNone(up["bases"]["on"])       # no watched site
        calm = {r["id"]: r for r in tells.rollup("iran", rows, ["irn"], [], [])}
        self.assertIs(calm["tankers"]["on"], False)   # Russia is on, but it is not Iran's core member


class Since(unittest.TestCase):
    def test_since_walks_back_through_the_current_run(self):
        tankers = next(t for t in tells.TELLS if t["id"] == "tankers")
        ds = _days(200)
        # a surge from day -20 to day -14, quiet 4 days, a surge again from day -9: one run, as an episode counts it
        hot = set(ds[-20:-13]) | set(ds[-9:])
        pts = [("air_tanker.qat", [(d, 6.0 if d in hot else 1.0) for d in ds])]
        start = tells._run_start(tankers, pts, TODAY)
        self.assertLessEqual(start, ds[-19])
        self.assertGreaterEqual(start, ds[-20])

    def test_seven_quiet_days_start_a_new_run(self):
        # firings on day D and D-8 (7 quiet days between) are two episodes, so since is D; D and D-7 are one
        tankers = next(t for t in tells.TELLS if t["id"] == "tankers")
        d = dt.date.fromisoformat(TODAY)
        real = tells.fires
        try:
            for gap, want in ((8, d), (7, d - dt.timedelta(days=7))):
                on = {d.isoformat(), (d - dt.timedelta(days=gap)).isoformat()}
                tells.fires = lambda tell, pts, day, on=on: (day in on, None)
                self.assertEqual(tells._run_start(tankers, [], TODAY), want.isoformat())
        finally:
            tells.fires = real


class Record(unittest.TestCase):
    def test_episodes_and_hits(self):
        d = dt.date(2026, 1, 1)
        fired = [d, d + dt.timedelta(days=1), d + dt.timedelta(days=20)]
        r = tells._episodes(fired, [d + dt.timedelta(days=3)], d, d + dt.timedelta(days=60))
        self.assertEqual((r["episodes"], r["hits"], r["without"], r["days"]), (2, 1, 1, 3))
        self.assertIsNone(tells._episodes(fired, None, d, d + dt.timedelta(days=60))["hits"])   # no events watched there

    def test_the_committed_record_keeps_its_theatre_part(self):
        o = tells.load_record()
        self.assertIn("per_theatre", o)
        self.assertIn("places", o)
        self.assertIn("tankers", o["places"]["kinds"])


class PlaceForward(unittest.TestCase):
    def test_a_day_closes_with_a_star_row_and_the_chain_verifies(self):
        rows = {("country", "qat"): [{"id": "tankers", "on": True, "src": "air_tanker.qat"}, {"id": "airlines", "on": False, "src": None}],
                ("site", "al_udeid"): [{"id": "bases", "on": None, "src": None}]}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "tells_place.csv")
            self.assertEqual(tells.forward_place_append(rows, "2026-12-10", p), 2)
            self.assertEqual(tells.forward_place_append({}, "2026-12-10", p), 0)    # once a day
            self.assertEqual(tells.forward_place_append({}, "2026-12-11", p), 1)    # nothing on: only the closing row
            n, bad = tells.forward_place_verify(p)
            self.assertEqual((n, bad), (3, None))
            with open(p) as f:
                text = f.read()
            self.assertIn("2026-12-11,*,*,*,", text)
            with open(p, "w") as f:
                f.write(text.replace("air_tanker.qat", "air_tanker.irq"))
            self.assertIsNotNone(tells.forward_place_verify(p)[1])


if __name__ == "__main__":
    unittest.main()
