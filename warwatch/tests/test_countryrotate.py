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

    def test_ioda_starts_no_window_that_would_run_past_its_minutes(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 16, 1, 30, tzinfo=dt.timezone.utc)
        clock = [0.0]

        def get(url):
            clock[0] += 600                                     # each country's call takes ten minutes of the clock
            return _ioda_answer([100.0] * 3, [50.0] * 3)
        old = R.time.monotonic, R.IODA_WINDOW
        R.time.monotonic, R.IODA_WINDOW = (lambda: clock[0]), 3
        try:
            # three countries: a window is 30 minutes. At 30 the next would end at 60, inside 65: it runs. At 60 the
            # next would end at 90: it does not start, though 60 is under 65.
            written, calls = R.ioda([{"iso2": c} for c in ("LB", "IR", "SY")], get=get, now=now, base=base, pause=0,
                                    minutes=65, stamp=[])
        finally:
            R.time.monotonic, R.IODA_WINDOW = old
        self.assertEqual(len(written), 6)
        self.assertEqual(clock[0], 3600)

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
        read, calls = R.radar(rows, "t", get=get, now=now, base=base, budget=2, pause=0)
        self.assertEqual(read, ["FR"])                                # TV was asked today: it waits its turn
        vals, _ = CS.load(base, now)
        self.assertEqual(sorted(vals["web_traffic"]["FR"]), ["2026-12-14", "2026-12-15"])   # only the day after its last row
        self.assertEqual(vals["web_traffic"]["FR"]["2026-12-14"], 1.0)

    def test_radar_goes_back_with_what_is_left_build_countries_first_and_stops_where_radar_has_nothing(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 16, 13, 30, tzinfo=dt.timezone.utc)
        rows = [{"iso2": c} for c in ("FR", "LB")]
        asked = []

        def get(url):
            q = dict(x.split("=", 1) for x in url.split("?", 1)[1].split("&"))
            d0 = dt.date.fromisoformat(q["dateStart"][:10])
            d1 = dt.date.fromisoformat(q["dateEnd"][:10])                        # exclusive
            asked.append((q["location"], url.split("/radar/")[1].split("?")[0], d0.isoformat()))
            if d0 < dt.date(2026, 10, 1):                                          # Radar has nothing this early
                return {"success": True, "result": {"serie_0": {"timestamps": [], "values": []}, "meta": {"normalization": "MIN0_MAX"}}}
            n = (d1 - d0).days
            ts = [(d0 + dt.timedelta(days=i)).isoformat() + "T00:00:00Z" for i in range(n)]
            return {"success": True, "result": {"serie_0": {"timestamps": ts, "values": ["0.5"] * n},
                                                "meta": {"normalization": "PERCENTAGE"}}}
        stamped = []
        R.store.ok_stamp, saved = (lambda sid, t: stamped.append(sid)), R.store.ok_stamp
        try:
            ids = {"cfr_http_lebanon": ("LB", "web_traffic"), "cfr_http_france": ("FR", "web_traffic")}
            read, calls = R.radar(rows, "t", get=get, now=now, base=base, budget=6, pause=0, first="2026-09-01", build={"LB"},
                                  stamp=ids)
            self.assertEqual((read, calls), (["LB", "FR"], 6))
            self.assertEqual([a[0] for a in asked], ["LB", "LB", "FR", "FR", "LB", "LB"])   # forward, then LB goes back first
            self.assertEqual(asked[4][2], "2026-10-21")                    # the 28 days before LB's oldest row, 18 November
            self.assertEqual(sorted(stamped), ["cfr_http_france", "cfr_http_lebanon"])  # both reach yesterday
            vals, _ = CS.load(base, now)
            lb = vals["web_traffic"]["LB"]
            self.assertEqual((min(lb), max(lb), len(lb)), ("2026-10-21", "2026-12-15", 56))
            self.assertEqual(set(lb.values()), {1.0})          # a percentage is also kept as times usual in the record
            self.assertEqual(R.tried_load(base, "radar_back"), {"LB": "2026-10-21"})
            asked.clear()
            R.radar(rows, "t", get=get, now=now, base=base, budget=8, pause=0, first="2026-09-01", build={"LB"}, stamp={})
            # nothing forward today; FR (back to 18 Nov) is behind LB (21 Oct), but LB is the build's: LB first, then FR,
            # one window each a run
            self.assertEqual([(a[0], a[2]) for a in asked[::2]], [("LB", "2026-09-23"), ("FR", "2026-10-21")])
            self.assertEqual(R.tried_load(base, "radar_back"), {"FR": "2026-10-21", "LB": "2026-09-01"})   # LB: nothing there, done
            asked.clear()
            R.radar(rows, "t", get=get, now=now, base=base, budget=8, pause=0, first="2026-09-01", build={"LB"}, stamp={})
            self.assertEqual([(a[0], a[2]) for a in asked[::2]], [("FR", "2026-09-23")])
            asked.clear()
            R.radar(rows, "t", get=get, now=now, base=base, budget=8, pause=0, first="2026-09-01", build={"LB"}, stamp={})
            self.assertEqual(asked, [])                         # both have gone as far back as they can
        finally:
            R.store.ok_stamp = saved

    def test_web_attacks_are_a_source_of_their_own_and_the_build_reads_radar_from_the_record(self):
        base = os.path.join(tempfile.mkdtemp(), "country")
        now = dt.datetime(2026, 12, 16, 13, 30, tzinfo=dt.timezone.utc)
        asked = []

        def get(url):
            asked.append(url)
            ts = [(dt.date(2026, 11, 18) + dt.timedelta(days=i)).isoformat() + "T00:00:00Z" for i in range(28)]
            return {"success": True, "result": {"serie_0": {"timestamps": ts, "values": ["0.2"] * 27 + ["0.8"]},
                                                "meta": {"normalization": "MIN0_MAX"}}}
        CS.append_backfill(base, "radar", "2026-12-14", {"web_traffic": {"IR": 0.9}, "net_flows": {"IR": 0.8}})
        read, calls = R.radar([{"iso2": "IR"}], "t", get=get, now=now, base=base, budget=1, pause=0, source="radar_attacks",
                              build={"IR"}, stamp={})
        self.assertEqual((read, calls), (["IR"], 1))
        self.assertIn("/radar/attacks/layer7/timeseries?location=IR", asked[0])
        self.assertEqual(R.record("web_attacks", "IR", days=30, base=base, today=now.date())[-1], ("2026-12-15", 4.0))
        self.assertEqual(R.record("web_traffic", "IR", days=30, base=base, today=now.date()), [("2026-12-14", 0.9)])   # untouched
        self.assertEqual(set(R.radar_ids("radar_attacks")), {f"cfr_l7_{th}" for th in __import__("catalog").IODA})
        self.assertEqual(len(R.radar_ids("radar")), 30)
        import catalog
        s = next(x for x in catalog.SERIES if x["id"] == "cfr_l7_iran")
        self.assertEqual(s["needs"], [])                                 # the build no longer asks Radar
        saved = CS.root
        CS.root = lambda: base
        try:
            self.assertEqual(s["fetch"]()[-1], ("2026-12-15", 4.0))
            self.assertTrue(getattr(s["fetch"], "cached", False))
            with self.assertRaises(catalog.C.Pending):
                next(x for x in catalog.SERIES if x["id"] == "cfr_http_ukraine")["fetch"]()   # no rows yet for UA
        finally:
            CS.root = saved

    def test_the_build_reads_ooni_and_port_calls_from_the_record_a_count_reading_a_read_day_with_no_row_as_zero(self):
        import catalog
        base = os.path.join(tempfile.mkdtemp(), "country")
        today = dt.date.today()
        day = lambda k: (today - dt.timedelta(days=k)).isoformat()
        CS.append_backfill(base, "portwatch", day(3), {"port_calls": {"AE": 5.0, "SA": 2.0, "QA": 1.0}})
        CS.append_backfill(base, "portwatch", day(2), {"port_calls": {"AE": 4.0}})         # SA and QA: no calls that day
        CS.append_backfill(base, "ooni", day(2), {"net_tests": {"IR": 900.0}, "net_blocked": {"IR": 12.5}})
        CS.append_backfill(base, "ooni", day(1), {"net_tests": {"IR": 30.0}})              # too few web tests for a share
        self.assertEqual(R.record("port_calls", "SA", days=10, base=base, today=today), [(day(3), 2.0), (day(2), 0.0)])
        self.assertEqual(R.record("net_blocked", "IR", days=10, base=base, today=today), [(day(2), 12.5)])
        series = {x["id"]: x for x in catalog.SERIES}
        saved = CS.root
        CS.root = lambda: base
        try:
            self.assertEqual(series["ports_gulf"]["fetch"](), [(day(3), 8.0), (day(2), 4.0)])
            self.assertEqual(series["ooni_iran"]["fetch"](), [(day(2), 0.125)])           # a share, as OONI's own API gave
            with self.assertRaises(RuntimeError):
                series["ooni_ukraine"]["fetch"]()                # nothing read for UA: the fetch fails, the last copy shows
            CS.root = lambda: os.path.join(tempfile.mkdtemp(), "country")
            with self.assertRaises(RuntimeError):
                series["ports_iran"]["fetch"]()                  # the record has not read PortWatch: as if it were down
        finally:
            CS.root = saved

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


import struct  # noqa: E402
import zlib  # noqa: E402
import countryno2 as N  # noqa: E402


def _png16(rows, filt=0):
    """A 16-bit grey PNG of the rows, every line with one filter (0 none, 1 sub, 2 up), as Sentinel Hub might write it."""
    w, raw, prev = len(rows[0]), bytearray(), bytes(2 * len(rows[0]))
    for r in rows:
        line = struct.pack(f">{w}H", *r)
        enc = {0: line, 1: bytes((line[x] - (line[x - 2] if x >= 2 else 0)) & 255 for x in range(len(line))),
               2: bytes((line[x] - prev[x]) & 255 for x in range(len(line)))}[filt]
        raw += bytes([filt]) + enc
        prev = line
    chunk = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, len(rows), 16, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b""))


def _square_rows_rings():
    """Two square countries on a coarse grid: A from 0 to 10 E and 0 to 10 N, B from 20 to 24 E and 0 to 4 N."""
    rows = [{"iso2": "AA", "lat_min": "0", "lat_max": "10", "lon_min": "0", "lon_max": "10"},
            {"iso2": "BB", "lat_min": "0", "lat_max": "4", "lon_min": "20", "lon_max": "24"}]
    sq = lambda x, y, w: [[(x, y), (x + w, y), (x + w, y + w), (x, y + w)]]
    return rows, {"AA": sq(0, 0, 10), "BB": sq(20, 0, 4)}


class No2Test(unittest.TestCase):
    def test_the_png_reader_undoes_each_filter(self):
        rows = [[0, 1, 65535, 300], [7, 7, 7, 7], [65535, 0, 2, 9]]
        for f in (0, 1, 2):
            self.assertEqual(N.png_gray16(_png16(rows, f)), (4, 3, [tuple(r) for r in rows]))
        with self.assertRaisesRegex(ValueError, "not a PNG"):
            N.png_gray16(b'{"error": {"status": 400, "reason": "Bad Request"}}')

    def test_cells_go_to_the_country_whose_outline_holds_their_centre(self):
        rows, rings = _square_rows_rings()
        got = N.cells(rows, rings, grid=2.0, north=12.0, south=-2.0)
        self.assertEqual(len(got["AA"]), 25)                    # five by five 2-degree cells inside 0 to 10
        self.assertEqual(len(got["BB"]), 4)
        self.assertIn((1, 90), got["AA"])                       # row 1 is 9 N, column 90 is 1 E

    def test_a_country_s_day_is_the_mean_of_its_cells_with_data_when_enough_could_be_seen(self):
        grid = [[0, 0, 0], [int((40 + N.OFFSET) * N.SCALE), int((20 + N.OFFSET) * N.SCALE), 0]]
        no2, cover = N.means(grid, {"AA": [(1, 0), (1, 1), (1, 2)], "BB": [(0, 0), (0, 1)],
                                    "CC": [(0, 2), (0, 1), (0, 0), (1, 0), (1, 2), (1, 1)]}, min_cover=0.4)
        self.assertEqual(no2, {"AA": 30.0})                      # CC: a third seen is too little
        self.assertEqual(cover, {"AA": 0.667, "BB": 0.0, "CC": 0.333})
        no2, _ = N.means(grid, {"CC": [(0, 2), (0, 1), (0, 0), (1, 0), (1, 2), (1, 1)]}, min_cover=0.3)
        self.assertEqual(no2, {"CC": 30.0})

    def test_a_run_reads_yesterday_then_goes_back_and_marks_an_old_empty_day_missing(self):
        rows, rings = _square_rows_rings()
        full = [[int((25 + N.OFFSET) * N.SCALE)] * N.WIDTH for _ in range(N.HEIGHT)]
        empty = [[0] * N.WIDTH for _ in range(N.HEIGHT)]
        answers = {"2026-12-17": empty, "2026-12-16": full, "2026-12-15": None, "2026-12-14": empty}
        asked = []

        def fetch(day):
            asked.append(day)
            if answers[day] is None:
                raise RuntimeError("HTTP Error 500")
            return _png16(answers[day], 2)
        with tempfile.TemporaryDirectory() as base:
            now = dt.datetime(2026, 12, 18, 6, tzinfo=dt.timezone.utc)
            written, n = N.run(rows, rings, fetch, now=now, base=base, budget=4, pause=0)
            self.assertEqual((asked, written, n), (["2026-12-17", "2026-12-16", "2026-12-15", "2026-12-14"], ["2026-12-16"], 4))
            done = CS.backfilled(base, "no2")
            self.assertEqual(done, {"2026-12-16": "*", "2026-12-14": "-"})   # the 17th is too recent to give up on
            vals, read = CS.load(base, now)
            self.assertEqual(vals["no2"], {"AA": {"2026-12-16": 25.0}, "BB": {"2026-12-16": 25.0}})
            self.assertEqual(N.todo(done, "2026-12-17", first="2026-12-13"), ["2026-12-17", "2026-12-15", "2026-12-13"])

    def test_the_request_asks_for_one_day_of_the_world_as_a_16_bit_picture(self):
        b = N.body("2026-12-17")
        self.assertEqual(b["input"]["data"][0]["type"], "sentinel-5p-l2")
        self.assertEqual(b["input"]["data"][0]["dataFilter"]["timeRange"], {"from": "2026-12-17T00:00:00Z", "to": "2026-12-17T23:59:59Z"})
        self.assertEqual((b["output"]["width"], b["output"]["height"]), (1440, 540))
        self.assertIn('sampleType: "UINT16"', b["evalscript"])


class LightsTest(unittest.TestCase):
    def test_the_capitals_night_lights_go_to_the_record_when_enough_of_the_box_was_clear(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as base:
            with open(os.path.join(src, "2026.csv"), "w") as f:
                f.write("day,theatre,place,lat,lon,rad,good,tile\n"
                        "2026-12-10,yemen,Sanaa,15.37,44.19,8.7,1.0,h22v07\n"
                        "2026-12-10,capital,YE,15.35,44.2,8.5,0.9,h22v07\n"
                        "2026-12-10,capital,UA,50.45,30.52,12.0,0.1,h21v04\n"
                        "2026-12-11,capital,UA,50.45,30.52,,0.0,h21v04\n"
                        "2026-12-11,capital,YE,15.35,44.2,2.1,0.6,h22v07\n")
            self.assertEqual(CS.lights_record(src, base), 2)
            self.assertEqual(CS.lights_record(src, base), 2)                # rewritten, not appended
            vals, read = CS.load(base, dt.datetime(2026, 12, 12, tzinfo=dt.timezone.utc))
            self.assertEqual(vals["lights"], {"YE": {"2026-12-10": 8.5, "2026-12-11": 2.1}})   # Kyiv was under cloud
            self.assertEqual(vals["lights_clear"]["UA"], {"2026-12-10": 0.1, "2026-12-11": 0.0})
            self.assertEqual(read["lights"], ["2026-12-10", "2026-12-11"])


if __name__ == "__main__":
    unittest.main()


class CountryAcledTest(unittest.TestCase):
    """countryacled.py: ACLED's monthly sums by country in the record, from the lake's newest months, then back through HAPI."""

    def _hapi(self, asked, fail_at=None):
        def get(url, **k):
            if "encode_app_identifier" in url:
                return {"encoded_app_identifier": "abc"}
            import urllib.parse
            q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
            mo = q["start_date"][:7]
            if mo == fail_at:
                raise OSError("timed out")
            asked.append(mo)
            start = q["start_date"] + "T00:00:00"
            rows = [{"location_code": "COL", "admin_level": 2, "event_type": "political_violence", "events": 3, "fatalities": 1,
                     "reference_period_start": start},
                    {"location_code": "COL", "admin_level": 2, "event_type": "political_violence", "events": 0, "fatalities": 0,
                     "reference_period_start": start},
                    {"location_code": "VEN", "admin_level": 2, "event_type": "demonstration", "events": 0, "fatalities": 0,
                     "reference_period_start": start}]
            return {"data": rows[int(q["offset"]):]}
        return get

    def test_the_lake_months_are_copied_once_and_older_months_read_back_a_month_of_every_country_at_a_time(self):
        import countryacled as A
        base = os.path.join(tempfile.mkdtemp(), "country")
        payload = {"months": ["2026-11", "2026-12"], "fields": ["month", "iso3", "event_type", "events", "fatalities"],
                   "rows": [["2026-11", "COL", "political_violence", 386, 40], ["2026-11", "VEN", "demonstration", 0, 0],
                            ["2026-12", "COL", "political_violence", 120, 9]]}
        asked, t = [], [0]

        def clock():                    # each month read takes four minutes
            return t[0]
        get = self._hapi(asked)

        def timed(url, **k):
            if "offset=0" in url:
                t[0] += 240
            return get(url, **k)
        copied, n = A.run(payload, get=timed, base=base, minutes=10, first="2026-07", pause=0, clock=clock, log=lambda *a: None)
        self.assertEqual((copied, n), (2, 3))           # the third month starts at minute 8; the fourth would start at 12
        self.assertEqual(asked, ["2026-10", "2026-09", "2026-08"])
        rec = A.read(base)
        self.assertEqual(sorted(rec), ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"])
        # a row of zeros is kept: the country was covered that month
        self.assertEqual(rec["2026-11"], {("COL", "political_violence"): (386, 40), ("VEN", "demonstration"): (0, 0)})
        self.assertEqual(rec["2026-09"], {("COL", "political_violence"): (3, 1), ("VEN", "demonstration"): (0, 0)})
        # the next run: the same lake file copies nothing, and the run goes on back from the record's oldest month
        asked.clear()
        self.assertEqual(A.run(payload, get=get, base=base, first="2026-07", pause=0, log=lambda *a: None), (0, 1))
        self.assertEqual(asked, ["2026-07"])
        self.assertEqual(A.run(payload, get=get, base=base, first="2026-07", pause=0, log=lambda *a: None), (0, 0))
        # ACLED revises a month: the lake's new sums are a new block, and the last block wins
        payload["rows"][0][3] = 390
        self.assertEqual(A.run(payload, get=get, base=base, first="2026-07", pause=0, log=lambda *a: None), (1, 0))
        self.assertEqual(A.read(base)["2026-11"][("COL", "political_violence")], (390, 40))
        with open(os.path.join(A.folder(base), "2026.csv")) as f:
            self.assertEqual(f.read().count("2026-11,*"), 1)         # the year's file is written anew: one block a month

    def test_a_month_hapi_fails_on_is_left_for_the_next_run_and_an_empty_lake_month_replaces_nothing(self):
        import countryacled as A
        base = os.path.join(tempfile.mkdtemp(), "country")
        payload = {"months": ["2026-11", "2026-12"], "fields": ["month", "iso3", "event_type", "events", "fatalities"],
                   "rows": [["2026-11", "COL", "political_violence", 386, 40]]}
        asked = []
        self.assertEqual(A.run(payload, get=self._hapi(asked, fail_at="2026-09"), base=base, first="2026-08", pause=0,
                               log=lambda *a: None), (1, 1))
        self.assertEqual(sorted(A.read(base)), ["2026-10", "2026-11"])     # 2026-12 had no row: not marked read
        # a half-written block (the job stopped mid-month) is not a month read
        with open(os.path.join(A.folder(base), "2026.csv"), "a") as f:
            f.write("2026-09,COL,political_violence,3,1\n")
        self.assertNotIn("2026-09", A.read(base))
        asked.clear()
        A.run(payload, get=self._hapi(asked), base=base, first="2026-08", pause=0, log=lambda *a: None)
        self.assertEqual(asked, ["2026-09", "2026-08"])
        self.assertEqual(A.read(base)["2026-09"][("COL", "political_violence")], (3, 1))
        self.assertEqual(A.months_before("2026-02", "2025-11"), ["2026-01", "2025-12", "2025-11"])

    def test_the_attacks_a_month_the_pages_draw(self):
        import countryacled as A
        import theatres as TH
        V = "political_violence"
        rec = {"2026-09": {("ISR", V): (40, 9), ("LBN", "demonstration"): (7, 0)}, "2026-10": {("ISR", V): (30, 2), ("LBN", V): (12, 1)},
               "2026-11": {("ISR", V): (50, 3), ("LBN", V): (0, 0)}, "2026-12": {("ISR", V): (9, 1)}}
        got = A.monthly(rec, "2026-12-23", "2026-12-12")
        self.assertEqual((got["to"], got["months"]), ("2026-12-12", ["2026-09", "2026-10", "2026-11", "2026-12"]))
        self.assertEqual(got["by"], {"ISR": [40, 30, 50, 9], "LBN": [None, 12, 0, None]})       # not covered is not none
        self.assertEqual(A.last_months(got, ["ISR", "LBN"], 3), {"months": [42, 50, 9], "monthsTo": "2026-12-12"})
        self.assertEqual(A.last_months(got, ["LBN"], 4)["months"], [None, 12, 0, None])
        self.assertEqual((A.last_months(got, ["USA"], 3), A.last_months(None, ["ISR"], 3)), ({}, {}))
        # the counts run to 28 November: December's rows, if there are any, are not a month anyone has counted
        self.assertEqual((lambda g: (g["to"], g["months"][-1]))(A.monthly(rec, "2026-12-23", "2026-11-28")), ("2026-11-28", "2026-11"))
        # and without that day, only whole months count
        self.assertEqual((lambda g: (g["to"], g["months"][-1]))(A.monthly(rec, "2026-12-23")), ("2026-11-30", "2026-11"))
        self.assertIsNone(A.monthly({}, "2026-12-23"))
        demo = A.demo_months("2026-12-23")
        self.assertEqual((len(demo["months"]), demo["months"][-1], demo["to"]), (48, "2026-12", "2026-12-14"))
        self.assertEqual({c for m in TH.load()["theatres"].values() for c in m["core"]}, set(demo["by"]))

    def test_the_builds_acled_series_sum_their_countries_once_the_record_is_whole_and_ask_hapi_until_then(self):
        import catalog as C
        import countryacled as A
        import sources as S
        rec = {"2026-10": {("COL", "political_violence"): (350, 30), ("COL", "civilian_targeting"): (49, 5),
                           ("VEN", "political_violence"): (40, 2), ("VEN", "demonstration"): (300, 0)},
               "2026-11": {("COL", "political_violence"): (300, 30), ("VEN", "political_violence"): (0, 0)},
               "2026-09": {("ECU", "political_violence"): (9, 0)}}           # before Venezuela and Colombia were covered
        s = next(x for x in C.SERIES if x["id"] == "acled_viol_venezuela")
        old = (A.read, A.FIRST, S.fetch_hapi_events)
        A.read, A.FIRST = (lambda base=None: rec), "2026-09"
        S.fetch_hapi_events = lambda locs, kinds: [("hapi", tuple(locs))]
        try:
            C._ACLED_REC.clear()
            self.assertEqual(s["fetch"](), [("2026-10", 439.0), ("2026-11", 300.0)])    # no 2026-09: neither was covered
            C._ACLED_REC.clear()
            A.FIRST = "2026-08"                                            # the record does not reach its first month yet
            self.assertEqual(s["fetch"](), [("hapi", ("VEN", "COL"))])
            C._ACLED_REC.clear()
            A.FIRST = "2026-09"
            del rec["2026-10"]                                             # a gap: not whole either
            self.assertEqual(s["fetch"](), [("hapi", ("VEN", "COL"))])
        finally:
            A.read, A.FIRST, S.fetch_hapi_events = old
            C._ACLED_REC.clear()
