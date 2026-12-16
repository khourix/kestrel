"""Feeds read one country at a time on the country-rotate job (countryrotate.py, docs/PER_COUNTRY.md phase 4). Run with
test_warwatch.py. The IODA answers copy the shape of its v2 signals/raw/country answer: data[0] holds one entry per
datasource, values from `from`, one every `step` seconds."""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import countryrotate as R  # noqa: E402
import countrysignals as CS  # noqa: E402

T0 = int(dt.datetime(2026, 12, 13, tzinfo=dt.timezone.utc).timestamp())


def _ioda_answer(bgp, ping, sources=("bgp", "ping-slash24", "merit-nt"), step=43200):
    """Two values a day from 13 December 2026: bgp, ping are lists of day values (each day's two halves both get it)."""
    by = {"bgp": bgp, "ping-slash24": ping, "merit-nt": [5.0] * len(bgp)}
    return {"data": [[{"entityType": "country", "datasource": s, "from": T0, "until": T0 + 86400 * len(bgp), "step": step,
                       "values": [v for x in by[s] for v in (x, x)]} for s in sources]]}


class CountryRotateTest(unittest.TestCase):
    def test_ioda_answer_gives_daily_means_of_routing_and_probing_within_the_window(self):
        p = _ioda_answer([100.0, 90.0, 80.0], [50.0, None, 40.0])
        got = R.ioda_parse(p, "2026-12-13", "2026-12-14")
        self.assertEqual(got["bgp"], {"2026-12-13": 100.0, "2026-12-14": 90.0})      # the 15th is outside the window
        self.assertEqual(got["ping-slash24"], {"2026-12-13": 50.0})                   # a missing value is skipped
        self.assertNotIn("merit-nt", got)                                             # the telescope is not kept

    def test_a_signal_the_first_call_did_not_return_is_asked_for_on_its_own(self):
        asked = []

        def get(url):
            asked.append(url)
            if "datasource=ping-slash24" in url:
                return _ioda_answer([7.0], [3.0], sources=("ping-slash24",))
            return _ioda_answer([7.0], [3.0], sources=("bgp",))
        got, calls = R.ioda_window(get, "LB", "2026-12-13", "2026-12-13", pause=0)
        self.assertEqual(calls, 2)
        self.assertEqual(got, {"bgp": {"2026-12-13": 7.0}, "ping-slash24": {"2026-12-13": 3.0}})
        self.assertIn("/country/LB?from=1797120000&until=1797206400", asked[0])        # the whole day, no datasource
        self.assertNotIn("datasource", asked[0])

    def test_if_ioda_refuses_the_call_for_every_signal_the_run_asks_one_signal_at_a_time(self):
        asked, mode = [], {}

        def get(url):
            asked.append(url)
            if "datasource=" not in url:
                raise OSError("HTTP Error 400: Bad Request")
            src = url.split("datasource=")[1]
            return _ioda_answer([7.0], [3.0], sources=(src,))
        got, calls = R.ioda_window(get, "LB", "2026-12-13", "2026-12-13", pause=0, mode=mode)
        self.assertEqual((got, calls, mode), ({"bgp": {"2026-12-13": 7.0}, "ping-slash24": {"2026-12-13": 3.0}}, 3, {"each": True}))
        asked.clear()
        got, calls = R.ioda_window(get, "IR", "2026-12-13", "2026-12-13", pause=0, mode=mode)
        self.assertEqual(calls, 2)                                   # no more calls for every signal this run
        self.assertTrue(all("datasource=" in u for u in asked))

    def test_the_newest_missing_days_come_first_a_window_at_a_time(self):
        self.assertEqual(R.todo_window(set(), "2026-12-15", first="2026-12-01", window=3), ["2026-12-13", "2026-12-14", "2026-12-15"])
        done = {"2026-12-13", "2026-12-14", "2026-12-15"}
        self.assertEqual(R.todo_window(done, "2026-12-15", first="2026-12-01", window=3), ["2026-12-10", "2026-12-11", "2026-12-12"])
        self.assertEqual(R.todo_window(done | {"2026-12-11"}, "2026-12-16", first="2026-12-01", window=3), ["2026-12-16"])
        self.assertEqual(R.todo_window(done | {"2026-12-11", "2026-12-16"}, "2026-12-16", first="2026-12-01", window=3), ["2026-12-12"])
        self.assertEqual(R.todo_window({"2026-12-02", "2026-12-03"}, "2026-12-03", first="2026-12-02", window=3), [])

    def test_a_run_brings_every_country_up_to_yesterday_then_goes_back_within_its_budget(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 16, 1, 30, tzinfo=dt.timezone.utc)
        rows = [{"iso2": "LB"}, {"iso2": "IR"}]
        old = R.IODA_WINDOW, R.IODA_FIRST
        R.IODA_WINDOW, R.IODA_FIRST = 3, "2026-12-07"
        try:
            asked = []

            def get(url):
                asked.append(url)
                k = 2.0 if "/IR?" in url else 1.0
                return _ioda_answer([100.0 * k] * 3, [40.0 * k] * 3)
            # 2 countries a window: a budget of 3 calls reads one window only
            written, calls = R.ioda(rows, get=get, now=now, base=base, budget=3, pause=0, stamp=[])
            self.assertEqual(written, ["2026-12-13", "2026-12-14", "2026-12-15"])
            self.assertEqual(calls, 2)
            vals, read = CS.load(base, now)
            self.assertEqual(read["ioda"], ["2026-12-13", "2026-12-14", "2026-12-15"])
            self.assertEqual(vals["net_bgp"]["IR"]["2026-12-15"], 200.0)
            self.assertEqual(vals["net_ping"]["LB"]["2026-12-14"], 40.0)
            ids = lambda iso: [x["id"] for x in CS.block(vals, read, iso)]
            self.assertIn("net_bgp", ids("LB"))
            self.assertNotIn("net_bgp", ids("CD"))       # no IODA reading: no line
            self.assertEqual(R.record("net_bgp", "IR", days=10, base=base, today=now.date()),
                             [("2026-12-13", 200.0), ("2026-12-14", 200.0), ("2026-12-15", 200.0)])
            # the next run goes back: 10..12 December, then 7..9, then stops at IODA_FIRST
            written, calls = R.ioda(rows, get=get, now=now, base=base, budget=100, pause=0, stamp=[])
            self.assertEqual(written, ["2026-12-10", "2026-12-11", "2026-12-12", "2026-12-07", "2026-12-08", "2026-12-09"])
            self.assertEqual(R.ioda(rows, get=get, now=now, base=base, budget=100, pause=0, stamp=[]), ([], 0))
        finally:
            R.IODA_WINDOW, R.IODA_FIRST = old

    def test_when_ioda_is_down_no_day_is_marked_read(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 16, 1, 30, tzinfo=dt.timezone.utc)

        def get(url):
            raise OSError("HTTP Error 504: Gateway Time-out")
        written, calls = R.ioda([{"iso2": c} for c in ("LB", "IR", "SY")], get=get, now=now, base=base, pause=0, stamp=[])
        self.assertEqual(written, [])
        self.assertEqual(CS.backfilled(base, "ioda"), {})

    def test_the_build_reads_ioda_from_the_record_and_keeps_its_older_cached_days(self):
        import catalog
        import store
        s = next(x for x in catalog.SERIES if x["id"] == "ioda_bgp_lebanon")
        self.assertTrue(s["fetch"].cached)
        old = store.cache_load, R.record
        store.cache_load = lambda sid: [("2026-10-01", 10.0), ("2026-12-14", 11.0)] if sid == "ioda_bgp_lebanon" else []
        R.record = lambda metric, iso2, days=150, base=None, today=None: [("2026-12-14", 12.0), ("2026-12-15", 13.0)] \
            if (metric, iso2) == ("net_bgp", "LB") else []
        try:
            self.assertEqual(s["fetch"](), [("2026-10-01", 10.0), ("2026-12-14", 12.0), ("2026-12-15", 13.0)])
        finally:
            store.cache_load, R.record = old


if __name__ == "__main__":
    unittest.main()
