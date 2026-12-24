"""The live lane's Python side (live/): its tables are Kestrel's own, and the trial's verdict is worked out right.
The lane itself is TypeScript, tested in live/tests/ by .github/workflows/live.yml."""
import importlib.util
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE = os.path.join(ROOT, "live")
sys.path.insert(0, os.path.join(ROOT, "kestrel"))


def _load(name):
    spec = importlib.util.spec_from_file_location("live_" + name, os.path.join(LIVE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class TestLiveTables(unittest.TestCase):
    def test_tables_are_current(self):
        T = _load("tables")
        with open(os.path.join(LIVE, "src", "tables.json"), encoding="utf-8") as f:
            self.assertTrue(f.read() == T.text(), "live/src/tables.json is behind Kestrel's tables: run python3 live/tables.py")

    def test_one_place_in_one_theatre(self):
        import config as C
        with open(os.path.join(LIVE, "src", "tables.json"), encoding="utf-8") as f:
            t = json.load(f)
        self.assertEqual([b[0] for b in t["boxes"]], list(C.BOXES), "the first box that holds a point wins, so the order counts")
        self.assertEqual({t["theatre"][c] for c in ("IL", "UA", "TW", "YE")}, {"israel", "ukraine", "taiwan", "yemen"})


def _health(**day):
    d = {"rounds": 5760, "gap": 20, "live": {"mil": 1.0, "news": 0.5}, "load": {"rows": 20000, "calls": 6000, "asked": 30000, "heard": 40000}}
    d.update(day)
    return {"ok": True, "lane": "trial", "awake": "a", "starts": 1, "round": "r", "streams": {"sirens": {"open": True, "heard": 3}},
            "feeds": [{"id": "mil", "status": "live"}, {"id": "news", "status": "late", "err": "HTTP 403"}],
            "days": {"2026-12-25": d, "2026-12-26": {"rounds": 10, "gap": 0, "live": {}, "load": {}}}}


class TestLiveTrial(unittest.TestCase):
    def setUp(self):
        self.T = _load("trial")

    def test_a_good_day_passes_and_names_the_slow_feeds(self):
        out, ok = self.T.report(_health())
        self.assertTrue(ok, out)
        self.assertIn("  news: live 50% of the day", out)
        self.assertTrue(any("HTTP 403" in x for x in out))

    def test_99_percent_is_the_line(self):
        self.assertTrue(self.T.report(_health(rounds=5703))[1])
        out, ok = self.T.report(_health(rounds=5701))
        self.assertFalse(ok)
        self.assertIn("FAIL  up less than 99% of the day", out)

    def test_over_a_free_limit_fails(self):
        self.assertFalse(self.T.report(_health(load={"rows": 100001, "calls": 6000}))[1])
        self.assertFalse(self.T.report(_health(load={"rows": 1, "calls": 6000, "heard": 1_900_000}))[1], "20 stream messages count as one request")

    def test_a_part_of_a_day_is_not_a_day(self):
        h = _health()
        del h["days"]["2026-12-26"]
        self.assertFalse(self.T.report(h)[1])
        self.assertTrue(self.T.report(h, first=True)[1], "the first reads are judged alone")


if __name__ == "__main__":
    unittest.main()
