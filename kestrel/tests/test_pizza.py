"""The pizza places by the Pentagon (pizza.py). The answers here have the shape SerpApi describes; none was read live. Run with
test_kestrel.py."""
import datetime as dt
import os
import sys
import tempfile
import unittest
import urllib.parse
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog  # noqa: E402
import config as C  # noqa: E402
import pizza  # noqa: E402
import run  # noqa: E402
import sources as S  # noqa: E402
import store  # noqa: E402

UTC = dt.timezone.utc
EARLY = dt.datetime(2026, 12, 29, 0, 5, tzinfo=UTC)     # 19:05 on 28 December in Washington
LATE = dt.datetime(2026, 12, 29, 2, 5, tzinfo=UTC)      # 21:05 the same evening


def times(live=None, usual="Usually a little busy", time="7 PM"):
    """popular_times as SerpApi documents it for a panel (serpapi.com/knowledge-graph)."""
    return {"live": {"time": time, "info": live or "Usually as busy as it gets", "typical_time_spent": "1.5-3.5 hours"},
            "graph_results": {"sunday": [{"time": "7 PM", "info": "Usually not too busy", "busyness_score": 20}],
                              "monday": [{"time": "6 PM", "info": "Usually not busy", "busyness_score": 5}, {"time": "7 PM", "info": usual, "busyness_score": 51}]}}


class Google:
    """Stands in for sources.get: answers a search with the panel of the place."""
    def __init__(self, live="Busier than usual"):
        self.live, self.asked, self.fail = dict.fromkeys("0123", live), [], set()

    def __call__(self, url, **kw):
        q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
        assert (q["engine"], q["location"], q["hl"]) == ("google", "Arlington,Virginia,United States", "en"), q
        i = next(str(i) for i, p in enumerate(pizza.PLACES) if p[0] in q["q"])
        if i in self.fail:
            raise RuntimeError(f"HTTP Error 503 {url}")
        self.asked.append(i)
        name, _, street = pizza.PLACES[int(i)]
        return {"knowledge_graph": {"title": name.upper(), "address": street + ", Arlington, VA 22202", "popular_times": times(self.live[i])}}


class Pizza(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.google = Google()
        for p in (mock.patch.object(store, "ROOT", self.tmp.name), mock.patch.object(S, "get", self.google),
                  mock.patch.dict(os.environ, {pizza.KEY: "s3cret-key"}), mock.patch.dict(pizza._LAST, clear=True),
                  mock.patch("builtins.print")):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_the_live_word_is_told_from_the_usual_one(self):
        for live, want in (("Busier than usual", True), ("Live: Busier than usual", True), ("Less busy than usual", False), ("As busy as usual", False),
                           ("As busy as it gets", True), ("A little busy", False), ("Not too busy", False), ("Quite something", None)):
            words, busier = pizza.live({"popular_times": times(live)}, EARLY)
            self.assertIs(busier, want, live)
            self.assertIn(words.split(" (")[0], live.lower())
        self.assertEqual(pizza.live({"popular_times": times()}, EARLY), ("no live word now", None))     # "Usually ...": not a look at the place
        self.assertEqual(pizza.live({"popular_times": {"graph_results": {}}}, EARLY), ("no live word now", None))
        self.assertEqual(pizza.live({}, EARLY), ("no busy hours listed", None))
        for at in ("7 PM", None):               # the usual of this hour in Washington, on this weekday
            self.assertIs(pizza.live({"popular_times": times("A little busy", "Usually not too busy", at)}, EARLY)[1], True)
        self.assertIs(pizza.live({"popular_times": times("A little busy", "Usually not too busy", "Now")}, EARLY)[1], True)
        self.assertIsNone(pizza.live({"popular_times": times("A little busy", time="8 PM")}, LATE)[1])

    def test_the_waiting_time_is_cut_off_googles_words(self):
        """As SerpApi sent them on 28 December 2026."""
        for sent, said, busier in (("Less busy than usualUsually up to 15 min wait", "less busy than usual", False),
                                   ("Busier than usualUp to 15 min wait", "busier than usual", True),
                                   ("Not too busyUsually no wait", "not too busy (usually not busy)", True)):
            self.assertEqual(pizza.live({"popular_times": times(sent, "Usually not busyUsually no wait")}, EARLY), (said, busier))
        self.assertEqual(pizza.live({"popular_times": times("Usually a little busyUsually no wait")}, EARLY), ("no live word now", None))

    def test_a_reading_needs_two_places_and_is_never_a_guessed_zero(self):
        self.assertEqual(pizza.reading([True, False, None, None]), 50.0)
        self.assertEqual(pizza.reading([False, False]), 0.0)        # two places really say so
        for few in ([], [None] * 4, [True, None]):
            self.assertIsNone(pizza.reading(few))

    def test_only_the_panel_of_the_place_at_the_address_is_taken(self):
        name, word, street = pizza.PLACES[0]
        for p, want in (({"title": name, "address": "1419 S Fern St, Arlington, VA 22202"}, True),
                        ({"title": name, "address": "3441 Fairfax Dr, Arlington, VA 22201"}, False), ({"title": name}, False),
                        ({"title": "Sushi", "address": "1419 S Fern St, Arlington, VA 22202"}, False)):
            self.assertEqual(bool(pizza.panel({"knowledge_graph": p}, word, street)), want)
        self.assertIsNone(pizza.panel({"local_results": {"places": []}}, word, street))

    def test_the_slots_follow_washingtons_clock_in_winter_and_summer(self):
        for h, m, want in ((23, 59, None), (0, 0, ("2026-12-28", "early")), (1, 24, ("2026-12-28", "early")), (1, 25, None),
                           (2, 0, ("2026-12-28", "late")), (3, 25, None)):
            day = 28 if h == 23 else 29
            self.assertEqual(pizza.slot_open(dt.datetime(2026, 12, day, h, m, tzinfo=UTC)), want)
        self.assertEqual(pizza.slot_open(dt.datetime(2026, 7, 1, 23, 0, tzinfo=UTC)), ("2026-07-01", "early"))

    def test_each_slot_is_read_once(self):
        pizza.refresh(EARLY)
        self.assertEqual(self.google.asked, ["0", "1", "2", "3"])
        pizza.refresh(EARLY + dt.timedelta(minutes=30))         # the next build finds the slot taken
        pizza.refresh(EARLY + dt.timedelta(hours=1, minutes=25))    # and no slot is open here
        self.assertEqual(len(self.google.asked), 4)
        self.google.live = dict.fromkeys("0123", "Less busy than usual")
        pizza.refresh(LATE)
        self.assertEqual(self.google.asked[4:], ["0", "1", "2", "3"])
        self.assertEqual(pizza.daily(), [("2026-12-28", 50.0)])         # 100 early and 0 late, on Washington's date
        self.assertEqual(pizza.used(store.cache_rows(pizza.READS), LATE), 8)

    def test_too_few_live_places_is_an_answer_and_is_not_asked_again(self):
        self.google.live = {"0": "Busier than usual", "1": None, "2": None, "3": None}
        pizza.refresh(EARLY)
        pizza.refresh(EARLY + dt.timedelta(minutes=30))
        self.assertEqual(len(self.google.asked), 4)
        self.assertEqual((pizza.daily(), store.cache_rows(pizza.READS)[0][3:]), ([], ["4", "1", "", "none"]))

    def test_the_log_says_what_each_place_showed(self):
        self.google.live["1"], self.google.fail = None, {"3"}
        real = self.google.__call__

        def get(url, **kw):
            out = real(url, **kw)
            return {"knowledge_graph": {"title": "We, The People", "address": "1 Main St"}} if self.google.asked[-1] == "2" else out
        with mock.patch.object(S, "get", get), mock.patch("builtins.print") as out, self.assertRaises(RuntimeError):
            pizza.refresh(EARLY)
        self.assertEqual(out.call_args.args[0], "pizza, early reading: Extreme Pizza: busier than usual; District Pizza Palace: no live word now; "
                         "We, The Pizza: another place came up (We, The People, 1 Main St); Nighthawk Brewery & Pizza: no answer")

    def test_a_failure_is_said_and_the_next_build_asks_again(self):
        self.google.fail = {"1", "2", "3"}
        with self.assertRaises(RuntimeError) as e:
            pizza.refresh(EARLY)
        self.assertNotIn("s3cret-key", str(e.exception))
        self.assertEqual(self.google.asked, ["0"])              # and the fourth is left once two have failed
        self.google.fail = {"3"}                                # one place down does not cost the evening
        pizza.refresh(EARLY + dt.timedelta(minutes=30))
        self.assertEqual(pizza.daily(), [("2026-12-28", 100.0)])
        self.assertEqual(pizza.used(store.cache_rows(pizza.READS), EARLY), 4)
        self.assertNotIn("s3cret-key", str(store.cache_rows(pizza.READS)))

    def test_an_error_inside_the_answer_is_a_failure_but_an_unknown_place_is_not(self):
        with mock.patch.object(S, "get", return_value={"error": "Your account s3cret-key has run out of searches."}):
            with self.assertRaisesRegex(RuntimeError, r"account \*\*\* has run out"):
                pizza._ask("a pizza place")
        with mock.patch.object(S, "get", return_value={"error": "Google hasn't returned any results for this query."}) as get:
            pizza.refresh(EARLY)
            pizza.refresh(EARLY + dt.timedelta(minutes=30))
            self.assertEqual((get.call_count, store.cache_rows(pizza.READS)[0][3:]), (4, ["4", "0", "", "none"]))

    def test_a_month_stays_inside_the_free_plan(self):
        now, days = EARLY, 70
        for _ in range(days * 48):
            try:
                pizza.refresh(now)
            except RuntimeError as e:
                self.assertIn("not asked", str(e))
            now += dt.timedelta(minutes=30)
        rows = store.cache_rows(pizza.READS)
        most = max(pizza.used([r for r in rows if r[0] <= t[0]], dt.datetime.strptime(t[0], "%Y-%m-%dT%H:%M").replace(tzinfo=UTC)) for t in rows)
        self.assertLessEqual(most, pizza.MONTH_CAP)
        self.assertLess(pizza.MONTH_CAP, 250)
        self.assertGreaterEqual(len(pizza.daily()), days - 1)       # and no evening is lost to the cap

    def test_the_series_keeps_its_evenings_when_the_service_is_down_and_the_page_says_why(self):
        self.assertRaises(C.Pending, lambda: self._series(EARLY - dt.timedelta(hours=9)))
        self.assertIsNone(pizza.newest())
        self.assertEqual(self._series(EARLY), [("2026-12-28", 100.0)])
        self.assertEqual(pizza.newest(), {"d": "2026-12-28", "v": 100.0})
        self.google.fail = set("0123")
        self.assertEqual(self._series(LATE), [("2026-12-28", 100.0)])
        self.assertRaisesRegex(RuntimeError, "503", pizza.newest)

    def _series(self, now):
        real = pizza.refresh
        with mock.patch.object(pizza, "refresh", lambda: real(now)), mock.patch("builtins.print"):
            return pizza.series()

    def test_it_is_outside_the_score_waits_for_its_key_and_goes_stale(self):
        s = next(s for s in catalog.SERIES if s["id"] == "pizza_busy")
        self.assertEqual((s["scored"], s["untested"], s["cached"], s["needs"]), (False, True, True, ["SERPAPI_KEY"]))
        self.assertFalse(any(x["id"] == "pizza_index" for x in catalog.SERIES))
        with mock.patch.dict(os.environ):
            del os.environ[pizza.KEY]
            with mock.patch("builtins.print"):
                rec = run.collect(only=["pizza_busy"])[0]
        self.assertEqual((rec["status"], rec["error"], self.google.asked), ("awaiting_key", "needs SERPAPI_KEY", []))
        age, limit, _ = run.data_age(s, [("2026-12-20", 100.0)], EARLY)
        self.assertGreater(age, limit)      # eight days without a reading: shown but too old, though every build "succeeded"


if __name__ == "__main__":
    unittest.main()
