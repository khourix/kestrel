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

    def test_radar_days_become_ratios_to_the_answer_s_median_day_so_two_answers_compare(self):
        def answer(vals, norm="MIN0_MAX"):
            ts = [f"2026-12-{d:02d}T00:00:00Z" for d in range(10, 10 + len(vals))]
            return {"success": True, "result": {"serie_0": {"timestamps": ts, "values": [str(v) for v in vals]},
                                                "meta": {"normalization": norm}}}
        a = R.radar_parse(answer([1.0, 0.5, 0.5, 0.25]), "2026-12-10", "2026-12-13")
        b = R.radar_parse(answer([0.8, 0.4, 0.4, 0.2]), "2026-12-10", "2026-12-13")   # the same traffic, scaled to another max
        self.assertEqual(a, b)
        self.assertEqual(a["2026-12-13"], 0.5)                                          # half the median day
        self.assertEqual(R.radar_parse(answer([12.5], "PERCENTAGE"), "2026-12-10", "2026-12-10"), {"2026-12-10": 12.5})

    def test_radar_reads_the_countries_read_longest_ago_within_its_budget_and_writes_only_new_days(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 16, 13, 30, tzinfo=dt.timezone.utc)
        rows = [{"iso2": c} for c in ("FR", "LB", "TV")]
        asked = []

        def get(url):
            asked.append(url)
            if "location=TV" in url:
                return {"success": False, "errors": [{"message": "no data for this location"}]}
            ts = [(dt.date(2026, 11, 18) + dt.timedelta(days=i)).isoformat() + "T00:00:00Z" for i in range(28)]
            return {"success": True, "result": {"serie_0": {"timestamps": ts, "values": ["1.0"] * 27 + ["0.25"]},
                                                "meta": {"normalization": "MIN0_MAX"}}}
        CS.append_backfill(base, "radar", "2026-12-14", {"web_traffic": {"FR": 1.0}, "net_flows": {"FR": 1.0}})
        read, calls = R.radar(rows, "t", get=get, now=now, base=base, budget=4, pause=0)
        self.assertEqual((read, calls), (["LB"], 4))     # LB and TV have no rows, so they come first; TV had nothing
        self.assertTrue(all("dateStart=2026-11-18T00%3A00%3A00Z" in u for u in asked))
        vals, read_days = CS.load(base, now)
        self.assertEqual(vals["web_traffic"]["LB"]["2026-12-15"], 0.25)
        self.assertEqual(len(vals["web_traffic"]["LB"]), 28)
        self.assertEqual(R.tried_load(base, "radar"), {"LB": "2026-12-15", "TV": "2026-12-15"})
        asked.clear()
        read, calls = R.radar(rows, "t", get=get, now=now, base=base, budget=10, pause=0)
        self.assertEqual(read, ["FR"])                                # TV was asked today: it waits its turn
        vals, _ = CS.load(base, now)
        self.assertEqual(sorted(vals["web_traffic"]["FR"]), ["2026-12-14", "2026-12-15"])   # only the day after its last row
        self.assertEqual(vals["web_traffic"]["FR"]["2026-12-14"], 1.0)

    def test_google_news_searches_yesterday_first_and_a_day_not_searched_has_no_value(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 16, 13, 30, tzinfo=dt.timezone.utc)
        rows = [{"iso2": "LB", "name": "Lebanon"}, {"iso2": "ML", "name": "Mali"}]
        asked = []

        def count(query, day):
            asked.append((query.split('"')[1], day.isoformat()))
            return 40 if "Lebanon" in query else 3
        calls, fails = R.gnews(rows, day_count=count, now=now, base=base, budget=3, pause=0)
        self.assertEqual(asked, [("Lebanon", "2026-12-15"), ("Mali", "2026-12-15"), ("Lebanon", "2026-12-14")])
        self.assertIn("airstrike", R.gnews_query(rows[0]))
        vals, read = CS.load(base, now)
        self.assertEqual(vals["news_headlines"]["LB"], {"2026-12-14": 40.0, "2026-12-15": 40.0})
        self.assertEqual(CS.series(vals, read, "news_headlines", "ML"), [("2026-12-15", 3.0)])   # the 14th was not searched
        asked.clear()
        R.gnews(rows, day_count=count, now=now, base=base, budget=1, pause=0)
        self.assertEqual(asked, [("Mali", "2026-12-14")])            # what is left of the week, newest first


def _views(days, base=1000):
    """The pageviews API's answer: one item a day, timestamp YYYYMMDD00."""
    return {"items": [{"project": "x", "article": "y", "granularity": "daily", "timestamp": d.replace("-", "") + "00",
                       "access": "all-access", "agent": "user", "views": base + i} for i, d in enumerate(days)]}


class WikiTest(unittest.TestCase):
    ROWS = [{"iso2": "UA", "name": "Ukraine"}, {"iso2": "GE", "name": "Georgia"}, {"iso2": "US", "name": "United States"}]

    def test_titles_come_from_wikidata_links_and_a_redirect_is_asked_on_its_own(self):
        asked = []

        def get(url):
            asked.append(url)
            if "Ukraine%7C" in url or "%7CUkraine" in url:      # the batch: Wikidata follows no redirect it cannot match
                return {"entities": {"Q212": {"sitelinks": {"enwiki": {"title": "Ukraine"}, "ukwiki": {"title": "Україна"},
                                                            "ruwiki": {"title": "Украина"}, "dewiki": {"title": "Ukraine"}}},
                                     "Q30": {"sitelinks": {"enwiki": {"title": "United States"}}},
                                     "Q230": {"sitelinks": {"enwiki": {"title": "Georgia (country)"}, "kawiki": {"title": "საქართველო"}}}}}
            return {"entities": {"-1": {"site": "enwiki", "title": "x", "missing": ""}}}
        got = R.wiki_resolve(self.ROWS, get, pause=0)
        self.assertEqual(got["UA"], [("en.wikipedia", "Ukraine"), ("uk.wikipedia", "Україна"), ("ru.wikipedia", "Украина")])
        self.assertEqual(got["US"], [("en.wikipedia", "United States")])                 # English is its own language
        self.assertEqual(got["GE"], [("en.wikipedia", "Georgia (country)"), ("ka.wikipedia", "საქართველო")])   # the override
        self.assertEqual(len(asked), 1)

    def test_a_country_is_read_from_the_day_after_its_last_row_and_written_only_when_every_article_answered(self):
        with tempfile.TemporaryDirectory() as base:
            CS.append_backfill(base, "wiki", "2026-12-14", {"wiki_en": {"UA": 5.0}, "wiki_local": {"UA": 3.0}})
            titles = {"UA": [("en.wikipedia", "Ukraine"), ("uk.wikipedia", "Україна"), ("ru.wikipedia", "Украина")],
                      "GE": [("en.wikipedia", "Georgia (country)"), ("ka.wikipedia", "საქართველო")],
                      "US": [("en.wikipedia", "United States")]}
            asked = []

            def get(url):
                asked.append(url)
                if "ka.wikipedia" in url:
                    raise RuntimeError("HTTP Error 500: Internal Server Error")
                if "ru.wikipedia" in url:
                    return _views(["2026-12-15", "2026-12-16"], 10)         # the 17th not posted yet in this language
                return _views(["2026-12-15", "2026-12-16", "2026-12-17"])
            now = dt.datetime(2026, 12, 18, 13, 30, tzinfo=dt.timezone.utc)
            read, calls = R.wiki(self.ROWS, get, now=now, base=base, pause=0, titles=titles)
            self.assertEqual((sorted(read), calls), (["UA", "US"], 6))
            self.assertIn("/Ukraine/daily/2026121500/2026121700", asked[-3])     # from the day after its last row
            self.assertIn("/Georgia_%28country%29/daily/2015070100/", next(u for u in asked if "Georgia" in u))   # never read
            vals, _ = CS.load(base, now)
            self.assertEqual(vals["wiki_en"]["UA"], {"2026-12-14": 5.0, "2026-12-15": 1000.0, "2026-12-16": 1001.0,
                                                     "2026-12-17": 1002.0})
            self.assertEqual(vals["wiki_local"]["UA"], {"2026-12-14": 3.0, "2026-12-15": 1010.0, "2026-12-16": 1012.0})
            self.assertNotIn("GE", vals["wiki_en"])          # one of its articles failed: no sum that would read as a fall
            self.assertNotIn("US", vals["wiki_local"])
            read, calls = R.wiki(self.ROWS, get, now=now, base=base, pause=0, titles=titles)
            self.assertEqual((read, calls), ([], 2))          # UA and US are up to date; Georgia is asked again

    def test_a_day_not_posted_yet_is_no_failure(self):
        with tempfile.TemporaryDirectory() as base:
            def get(url):
                raise RuntimeError("HTTP Error 404: Not Found {\"title\":\"Not found.\"}")
            read, calls = R.wiki(self.ROWS[:1], get, now=dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc), base=base,
                                 pause=0, titles={"UA": [("en.wikipedia", "Ukraine")]})
            self.assertEqual((read, calls), (["UA"], 1))
            self.assertEqual(CS.load(base, dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))[0]["wiki_en"], {})

    def test_the_title_list_is_kept_and_looked_up_again_after_a_week_or_when_the_lookup_breaks(self):
        with tempfile.TemporaryDirectory() as base:
            calls = []

            def resolve(rows, get):
                calls.append(1)
                return {r["iso2"]: [("en.wikipedia", r["name"])] for r in rows}
            today = dt.date(2026, 12, 18)
            got = R.wiki_titles(self.ROWS, None, base, today, resolve)
            self.assertEqual(len(got), 3)
            R.wiki_titles(self.ROWS, None, base, today + dt.timedelta(days=3), resolve)
            self.assertEqual(len(calls), 1)                                        # kept
            got = R.wiki_titles(self.ROWS, None, base, today + dt.timedelta(days=8), lambda rows, get: {"UA": []})
            self.assertEqual(len(got), 3)                                          # a lookup that lost most countries is not used

            def broken(rows, get):
                raise RuntimeError("HTTP Error 503")
            self.assertEqual(len(R.wiki_titles(self.ROWS, None, base, today + dt.timedelta(days=9), broken)), 3)


if __name__ == "__main__":
    unittest.main()
