"""The country dossier's fields (KESTREL_SPEC.md 5.4 and 8.3, K6): a country's own tripwires in the contract's Tripwire shape,
the labelled events that name it, and its tab addresses kept out of the sitemap. Run with test_warwatch.py."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import contract  # noqa: E402
import pages  # noqa: E402


class Tripwires(unittest.TestCase):
    def test_place_rows_take_the_contract_shape(self):
        rows = [{"id": "tankers", "n": "Tankers move forward", "on": True, "date": "2026-12-10", "since": "2026-12-08",
                 "src": "air_tanker.irq", "says": "x", "tested": True, "record": {"episodes": 4, "hits": 1, "without": 3, "days": 9}},
                {"id": "airspace", "n": "Airspace closed", "on": None, "date": None, "since": None, "src": None, "says": "",
                 "tested": False, "record": None}]
        out = contract.place_tripwires(rows)
        self.assertEqual(out[0]["short"], "Tankers forward")
        self.assertEqual(out[0]["record"], {"episodes": 4, "hits": 1, "without": 3})
        self.assertEqual(out[0]["since"], "2026-12-08")
        self.assertIsNone(out[1]["on"])
        self.assertNotIn("record", out[1])
        schema = contract.load_schema("country")["properties"]["tripwires"]
        for r in out:
            self.assertEqual(contract.schema_problems(r, schema["items"]), [])


class Events(unittest.TestCase):
    def test_events_that_name_the_country_oldest_first(self):
        ev = contract.country_events("SYR")
        self.assertTrue(ev)
        self.assertEqual([e["date"] for e in ev], sorted(e["date"] for e in ev))
        self.assertEqual(set(ev[0]), {"date", "text", "theatre"})
        self.assertEqual(contract.country_events("ATA"), [])


class Addresses(unittest.TestCase):
    def test_tabs_are_out_of_the_sitemap(self):
        self.assertEqual([t for t, _ in pages.COUNTRY_TABS], ["signals", "ground", "history", "context"])
        listed = [p for p in ["country/irq/", "country/irq/signals/", "iran/"]
                  if not re.fullmatch(r"country/[a-z]{3}/\w+/", p)]
        self.assertEqual(listed, ["country/irq/", "iran/"])


if __name__ == "__main__":
    unittest.main()
