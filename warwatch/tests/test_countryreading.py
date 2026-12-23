"""A reading for every country (countryreading.py, docs/COUNTRY_LINES_PLAN.md, KESTREL_SPEC.md sections 6.2 and 15): the
join rule on a fixture signal_tests.json, deaths always context, too few domains gives why, a fixture with a known climb gives
a known level, and the forward record's hash chain. Run with test_warwatch.py."""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import countryfamilies as CF  # noqa: E402
import countryreading as CR  # noqa: E402

TESTS = {
    "news_conflict": {"AF": {"pass": False}, "AS": {"pass": True}, "OC": {"pass": None}, "world": {"pass": True}},
    "fires": {"AF": {"pass": True}, "AS": {"pass": True}, "OC": {"pass": None}, "world": {"pass": False}},
    "deaths": {"AF": {"pass": True}, "AS": {"pass": True}, "world": {"pass": True}},   # a pass never joins deaths
}


def _record(days=460, end="2026-12-11", climb=()):
    """Steady counts for two families in two domains, in Iraq; the families in `climb` triple in the last week."""
    e = dt.date.fromisoformat(end)
    ds = [(e - dt.timedelta(days=days - 1 - i)).isoformat() for i in range(days)]
    vals = {"news_conflict": {"IQ": {}}, "fires_n20": {"IQ": {}}, "fires_n21": {"IQ": {}}}
    for i, d in enumerate(ds):
        k = 3.0 if i >= days - 7 else 1.0
        vals["news_conflict"]["IQ"][d] = 40.0 * (k if "news_conflict" in climb else 1) + (i * 7 % 5)
        for s in ("fires_n20", "fires_n21"):
            vals[s]["IQ"][d] = 50.0 * (k if "fires" in climb else 1) + (i * 3 % 7)
    return vals, {"gdelt": ds, "firms_n20": ds, "firms_n21": ds}


class JoinRule(unittest.TestCase):
    def test_continent_pass_fail_null_to_world_and_untested(self):
        self.assertEqual(CR.test_of(TESTS, "news_conflict", "AS"), {"pass": True, "where": "AS"})
        self.assertEqual(CR.test_of(TESTS, "news_conflict", "AF"), {"pass": False, "where": "AF"})
        self.assertEqual(CR.test_of(TESTS, "news_conflict", "OC"), {"pass": True, "where": "world"})
        self.assertEqual(CR.test_of(TESTS, "fires", "OC"), {"pass": False, "where": "world"})
        self.assertEqual(CR.test_of(TESTS, "no2", "AS"), {"pass": None, "where": ""})
        self.assertEqual(CR.role(TESTS, "news_conflict", "AS"), "reading")
        self.assertEqual(CR.role(TESTS, "news_conflict", "AF"), "context")
        self.assertEqual(CR.role(TESTS, "news_conflict", "OC"), "reading")
        self.assertEqual(CR.role(TESTS, "fires", "OC"), "context")
        self.assertEqual(CR.role(TESTS, "no2", "AS"), "context")        # not yet tested
        self.assertEqual(CR.role(TESTS, "news_events", "AS"), "sight")

    def test_deaths_is_always_context(self):
        self.assertEqual(CR.role(TESTS, "deaths", "AS"), "context")
        self.assertIn("deaths", CF.ALWAYS_CONTEXT)

    def test_the_committed_file_gives_the_plans_list_for_asia(self):
        tests = CR.load_tests()
        joins = {f for f in CR.FAMS if CR.role(tests, f, "AS") == "reading"}
        for f in ("news_preforce", "tr_preforce", "fires", "net_blocked", "sea_incidents", "air_aircraft", "news_conflict", "air_mil"):
            self.assertIn(f, joins)
        for f in ("airspace_warn", "wiki_en", "lights", "no2", "web_attacks", "deaths"):
            self.assertNotIn(f, joins)


class ShownLevels(unittest.TestCase):
    """A level outside the reading has a floor; the same level in the reading is scored as its test scored it."""

    def _ping(self, passes):
        ds = [(dt.date(2026, 12, 11) - dt.timedelta(days=459 - i)).isoformat() for i in range(460)]
        rec = ({"net_ping": {"AI": {d: 6.0 if i >= 453 else 7.0 for i, d in enumerate(ds)}}}, {"ioda": ds})
        rs, roles = CR.rows(rec, "AIA", "NA", {"net_ping": {"world": {"pass": passes}}}, iso2="AI", today="2026-12-12")
        r = next(r for r in rs if r["family"] == "net_ping")
        return roles["net_ping"], r["scored"], r["score"]["z"]

    def test_one_block_of_seven_is_not_strong_beside_a_reading(self):
        self.assertEqual(self._ping(False), ("context", False, -1.0))

    def test_a_level_in_the_reading_keeps_the_scale_of_its_test(self):
        self.assertEqual(self._ping(True), ("reading", True, -5.0))


class Reading(unittest.TestCase):
    def test_one_domain_gives_no_reading_and_says_why(self):
        tests = {"news_conflict": {"world": {"pass": True}}}
        rd = CR.read(_record(), "IRQ", "AS", tests, iso2="IQ", today="2026-12-11", shown=False)
        self.assertIsNone(rd["score"])
        self.assertIsNone(rd["level"])
        self.assertEqual(rd["why"], "Not enough to read: only the news is watched here.")
        self.assertEqual([p["id"] for p in rd["domains"]], ["information"])

    def test_a_stale_family_is_not_live(self):
        tests = {"news_conflict": {"world": {"pass": True}}, "fires": {"world": {"pass": True}}}
        rd = CR.read(_record(), "IRQ", "AS", tests, iso2="IQ", today="2026-12-30", shown=False)
        self.assertIsNone(rd["score"])
        self.assertEqual(rd["why"], "Not enough to read: no signal in the reading is live here.")

    def test_a_known_climb_gives_a_known_level_and_a_steady_record_reads_normal(self):
        tests = {"news_conflict": {"world": {"pass": True}}, "fires": {"world": {"pass": True}}}
        plain = (0.0, 1.0)   # the engine's own lines; the committed pooled calibration is tested on its own below
        calm = CR.read(_record(), "IRQ", "AS", tests, iso2="IQ", today="2026-12-11", shown=False, cal=plain)
        self.assertEqual(calm["level"], "Normal")
        hot = CR.read(_record(climb=("news_conflict", "fires")), "IRQ", "AS", tests, iso2="IQ", today="2026-12-11", shown=False, cal=plain)
        self.assertEqual(hot["level"], "Critical")
        self.assertGreaterEqual(hot["score"], 90)   # 90 sits on the Critical line
        self.assertEqual({p["id"] for p in hot["domains"]}, {"information", "geospatial"})
        self.assertEqual(set(hot["lines"]), {"watch", "elevated", "critical"})
        self.assertFalse(hot["shown"])

    def test_a_context_family_never_moves_the_reading(self):
        both = {"news_conflict": {"world": {"pass": True}}, "fires": {"world": {"pass": True}}}
        news_ctx = {"news_conflict": {"world": {"pass": False}}, "fires": {"world": {"pass": True}}}
        a = CR.read(_record(climb=("news_conflict",)), "IRQ", "AS", news_ctx, iso2="IQ", today="2026-12-11", shown=False)
        self.assertIsNone(a["score"])            # news is context, so one domain is left
        b = CR.read(_record(climb=("news_conflict",)), "IRQ", "AS", both, iso2="IQ", today="2026-12-11", shown=False)
        self.assertIsNotNone(b["score"])

    def test_shown_follows_reading_active(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write('{"reading_active": 1}')
        try:
            self.assertTrue(CR._weights_active(f.name))
        finally:
            os.unlink(f.name)
        self.assertTrue(CR._weights_active())   # the committed file: switched on by the gate PR (K2b), check 1 having passed

    def test_a_window_of_zeros_is_not_live(self):
        # Tuvalu-like: the news is watched, fires never seen there (zero every day) -> one live domain, no reading
        tests = {"news_conflict": {"world": {"pass": True}}, "fires": {"world": {"pass": True}}}
        rec = _record()
        for s in ("fires_n20", "fires_n21"):
            rec[0][s]["IQ"] = {d: 0.0 for d in rec[0][s]["IQ"]}
        rd = CR.read(rec, "IRQ", "AS", tests, iso2="IQ", today="2026-12-11", shown=False)
        self.assertIsNone(rd["score"])
        self.assertEqual(rd["why"], "Not enough to read: only the news is watched here.")
        rs, _ = CR.rows(rec, "IRQ", "AS", tests, iso2="IQ", today="2026-12-11")
        self.assertIsNone(next(r for r in rs if r["family"] == "fires")["score"])
        self.assertTrue(CR.flat([("2026-12-10", 0.0), ("2026-12-11", 0.0)]))
        self.assertFalse(CR.flat([("2026-12-10", 0.0), ("2026-12-11", 1.0)]))

    def test_directed_reads_a_direction_as_the_engine_does(self):
        row = {"score": {"z": -2.0}, "direction": "up"}
        self.assertEqual(CR.directed(row), -2.0)
        self.assertEqual(CR.directed({**row, "direction": "down"}), 2.0)
        self.assertEqual(CR.directed({**row, "direction": "both"}), 2.0)

    def test_a_pooled_calibration_moves_the_lines_and_is_read_from_the_file(self):
        tests = {"news_conflict": {"world": {"pass": True}}, "fires": {"world": {"pass": True}}}
        rs, _ = CR.rows(_record(), "IRQ", "AS", tests, iso2="IQ", today="2026-12-11")
        plain = CR.from_rows(rs, "IRQ", shown=False, cal=(0.0, 1.0), with_shape=True)
        lower = CR.from_rows(rs, "IRQ", shown=False, cal=(-0.5, 1.0))
        self.assertEqual(plain["zc"], lower["zc"])               # the calibration moves the lines, not the reading
        self.assertGreater(lower["score"], plain["score"])       # lower lines put the same reading higher
        self.assertEqual([d for d, _ in plain["_shape"]], list(CR.C.DOMAINS))
        self.assertNotIn("_shape", lower)
        self.assertEqual(CR.calib(), (0.0, 1.0))                 # check 1 passed without the fallback (docs/COUNTRY_LINES.md)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write('{"reading_calib": [-0.3, 0.9]}')
        try:
            self.assertEqual(CR.calib(f.name), (-0.3, 0.9))
        finally:
            os.unlink(f.name)

    def test_trend_and_signal_fields(self):
        tests = {"news_conflict": {"world": {"pass": True}}, "fires": {"world": {"pass": True}}}
        rec = _record(climb=("news_conflict", "fires"))
        tr = CR.trend(rec, "IRQ", "AS", tests, days=10, iso2="IQ", today="2026-12-11")
        self.assertEqual([d for d, _ in tr][-1], "2026-12-11")
        self.assertEqual(len(tr), 10)
        self.assertLess(tr[0][1], tr[-1][1])
        parts = {}
        self.assertEqual(CR.trend(rec, "IRQ", "AS", tests, days=10, iso2="IQ", today="2026-12-11", parts=parts), tr)
        self.assertEqual({len(v) for v in parts.values()}, {10})
        self.assertLess(parts["geospatial"][0], parts["geospatial"][-1])   # the fires climb
        self.assertEqual(parts["financial"], [None] * 10)                  # nothing is watched there
        rs, roles = CR.rows(rec, "IRQ", "AS", tests, iso2="IQ", today="2026-12-11")
        sf = CR.signal_fields(rs, roles, tests, "AS")
        self.assertEqual(sf["fires"]["role"], "reading")
        self.assertEqual(sf["fires"]["group"], "Physical")
        self.assertGreater(sf["fires"]["z"], 2)
        self.assertEqual(sf["news_events"]["role"], "sight")
        self.assertEqual(sf["air_aircraft"]["direction"], "down")
        self.assertTrue(sf["fires"]["live"])
        b = sf["fires"]["base"]
        self.assertGreater(b["sd"], 0)
        self.assertGreater(b["n"], 0)
        self.assertIn("modified z", b["how"])
        self.assertIsNone(sf["news_events"]["base"])
        self.assertFalse(sf["news_events"]["live"])
        dead = next(iter(CR.CF.ALWAYS_CONTEXT))
        self.assertEqual(sf[dead]["role"], "context")
        self.assertEqual(sf[dead]["test"], {"pass": None, "where": "always"})
        quiet = [r for r in rs if r["score"] is None and r["domain"]]
        self.assertTrue(all(not sf[r["family"]]["live"] for r in quiet))

    def test_live_and_asof_mark_the_same_families_live_whatever_their_delay(self):
        """Review of K2b: port calls run 8 days late by design. The build (today) and the checks (asof) must read them live
        alike, so the build scores the families the gate counted."""
        e = dt.date(2026, 12, 20)
        ds = [(e - dt.timedelta(days=459 - i)).isoformat() for i in range(460)]
        port = [d for d in ds if d <= "2026-12-11"]   # the newest port calls are 9 days old, as PortWatch runs
        vals = {"news_conflict": {"IQ": {d: 40.0 + (i * 7 % 5) for i, d in enumerate(ds)}},
                "port_calls": {"IQ": {d: 30.0 + (i * 3 % 4) for i, d in enumerate(port)}}}
        rec = (vals, {"gdelt": ds, "portwatch": port})
        live = lambda rs: sorted(r["family"] for r in rs if r["score"])
        today, _ = CR.rows(rec, "IRQ", "AS", {}, iso2="IQ", today="2026-12-20")
        asof, _ = CR.rows(rec, "IRQ", "AS", {}, iso2="IQ", asof="2026-12-20")
        self.assertIn("port_calls", live(today))
        self.assertEqual(live(today), live(asof))

    def test_asof_reads_each_family_up_to_its_delay(self):
        rs, _ = CR.rows(_record(), "IRQ", "AS", {}, iso2="IQ", asof="2026-12-11")
        fires = next(r for r in rs if r["family"] == "fires")
        self.assertEqual(fires["points"][-1][0], "2026-12-10")


class Forward(unittest.TestCase):
    def test_appends_once_a_day_and_the_chain_verifies(self):
        rd = {"IRQ": {"reading": {"score": 12.34, "level": "Normal", "zc": 0.5, "domains": [1, 2]}},
              "AFG": {"reading": {"score": None, "level": None, "zc": None, "domains": [1]}}}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "reading.csv")
            self.assertEqual(CR.append_forward(rd, "2026-12-20", p, active=0), 2)
            self.assertEqual(CR.append_forward(rd, "2026-12-20", p, active=0), 0)
            self.assertEqual(CR.append_forward(rd, "2026-12-21", p, active=0), 2)
            ok, bad, rows = CR.forward_verify(p)
            self.assertTrue(ok)
            self.assertEqual([r["iso3"] for r in rows], ["AFG", "IRQ", "AFG", "IRQ"])
            self.assertEqual(rows[1]["reading"], "12.3")
            self.assertEqual(rows[0]["reading"], "")
            with open(p) as f:
                text = f.read()
            with open(p, "w") as f:
                f.write(text.replace("12.3", "99.9", 1))
            self.assertFalse(CR.forward_verify(p)[0])


if __name__ == "__main__":
    unittest.main()
