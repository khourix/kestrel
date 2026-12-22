"""The one list of country families (countryfamilies.py, KESTREL_SPEC.md section 6.1): it agrees with what the signal tests
read (validate_country.FAMILIES) and covers every family the country page shows (countrysignals.METRICS)."""
import importlib.util
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402
import countryfamilies as CF  # noqa: E402
import countrysignals as CS  # noqa: E402

# validate_country.FAMILIES as it stood on 19 December 2026, before the move: the refit must keep reading these facts
BEFORE = {
    "news_conflict": (("gdelt",), "count", "up", 1), "news_preforce": (("gdelt",), "count", "up", 1),
    "tr_conflict": (("gdelt_tr",), "count", "up", 1), "tr_preforce": (("gdelt_tr",), "count", "up", 1),
    "fires": (("firms_n20", "firms_n21"), "count", "up", 1), "air_mil": (("adsb",), "count", "up", 1),
    "air_badgps": (("gpsjam",), "share", "up", 1), "net_blocked": (("ooni",), "share", "up", 1),
    "airspace_warn": (("notam",), "count", "up", 1), "news_headlines": (("gnews",), "level", "up", 1),
    "sea_incidents": (("ukmto",), "count", "up", 1), "wiki_en": (("wiki",), "level", "up", 1),
    "wiki_local": (("wiki",), "level", "up", 1), "air_aircraft": (("gpsjam",), "count", "down", 1),
    "net_bgp": (("ioda",), "level", "down", 1), "net_ping": (("ioda",), "level", "down", 1),
    "web_traffic": (("radar",), "level", "down", 1), "net_flows": (("radar",), "level", "down", 1),
    "port_calls": (("portwatch",), "count", "down", 8), "lights": (("lights",), "level", "down", 1),
    "power_mean": (("entsoe",), "level", "down", 1),
}


class CountryFamiliesTest(unittest.TestCase):
    def test_the_tested_view_is_the_list_the_signal_tests_always_read_in_the_same_order(self):
        view = CF.tested_view()
        self.assertEqual(view, BEFORE)
        self.assertEqual(list(view), list(BEFORE))

    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("numpy", "scipy")), "needs numpy and scipy (the fit only)")
    def test_validate_country_reads_the_view(self):
        import validate_country as V
        self.assertEqual(V.FAMILIES, CF.tested_view())
        self.assertIs(V.SCALE, CF.SCALE)

    def test_every_metric_the_page_shows_has_a_row_with_the_same_sources_and_kind(self):
        for m, row in CS.METRICS.items():
            self.assertIn(m, CF.FAMILIES, m)
            self.assertEqual(CF.sources(m), row[0], m)
            self.assertEqual(CF.kind(m), row[3], m)

    def test_rows_are_well_formed(self):
        for f, (srcs, kind, direction, delay, domain, lagging) in CF.FAMILIES.items():
            self.assertTrue(srcs and all(isinstance(s, str) for s in srcs), f)
            self.assertIn(kind, CF.SCALE, f)
            self.assertIn(direction, ("up", "down"), f)
            self.assertTrue(isinstance(delay, int) and delay >= 1, f)
            self.assertTrue(domain is None or domain in C.DOMAINS, f)
            self.assertIsInstance(lagging, bool, f)
        self.assertEqual(set(CF.GROUP), set(C.DOMAINS))

    def test_only_a_level_is_shown_with_another_scale_than_its_test(self):
        for f in CF.FAMILIES:
            if CF.kind(f) == "level":
                self.assertEqual(CF.shown_scale(f), ("level", 0.01, 1.0 if f in ("net_bgp", "net_ping") else 0.0), f)
            else:
                self.assertEqual(CF.shown_scale(f), CF.SCALE[CF.kind(f)], f)

    def test_the_plan_table(self):
        """COUNTRY_LINES_PLAN.md: the sight-only families, the lagging one, and the three domains countries can use."""
        self.assertEqual({f for f in CF.FAMILIES if CF.domain(f) is None}, {"news_events", "tr_events", "net_tests"})
        self.assertEqual({f for f in CF.FAMILIES if CF.lagging(f)}, {"deaths"})
        self.assertEqual({CF.domain(f) for f in CF.FAMILIES} - {None}, {"information", "geospatial", "logistics"})
        self.assertEqual(CF.ALWAYS_CONTEXT, ("deaths",))
        self.assertEqual(CF.delay("deaths"), 45)
        self.assertEqual(CF.group("fires"), "Physical")
        self.assertIsNone(CF.group("net_tests"))
        for f in ("air_aircraft", "net_bgp", "net_ping", "web_traffic", "net_flows", "lights", "port_calls", "power_mean", "no2"):
            self.assertEqual(CF.direction(f), "down", f)


if __name__ == "__main__":
    unittest.main()
