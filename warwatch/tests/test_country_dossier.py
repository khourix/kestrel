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
        self.assertEqual(set(ev[0]), {"date", "kind", "text", "theatre"})
        self.assertEqual(contract.country_events("ATA"), [])


class SignalsByCountry(unittest.TestCase):
    def test_one_file_has_every_scored_signal_and_the_groups_by_day(self):
        sig = lambda i, z, role="reading": {"id": i, "label": i.title(), "group": None if z is None else "Physical", "z": z, "role": role}
        pages_ = [{"iso3": "IRQ", "id": "irq", "name": "Iraq", "signals": [sig("fires", 2.4), sig("deaths", -0.5, "context")]},
                  {"iso3": "ATA", "id": "ata", "name": "Antarctica", "signals": [sig("fires", None)]}]
        rd = {"reading": {"trend": [["2026-12-10", None], ["2026-12-11", 4.0]]}, "days": {"geospatial": [1.0, 2.4], "financial": [None, None]}}
        out = contract.country_signals("2026-12-11 04:30 UTC", pages_, {"IRQ": rd, "ATA": {"reading": {"trend": []}, "days": {}}})
        self.assertEqual(contract.validate(out), [])
        self.assertEqual(out["dates"], ["2026-12-10", "2026-12-11"])
        self.assertEqual([c["id"] for c in out["countries"]], ["irq"])   # a country with no score has no row
        irq = out["countries"][0]
        self.assertEqual(irq["groups"], {"Physical": [1.0, 2.4]})        # a group never read is left out
        self.assertEqual([(out["families"][i]["id"], z, r) for i, z, r in irq["signals"]], [("fires", 2.4, 1), ("deaths", -0.5, 0)])


class Addresses(unittest.TestCase):
    def test_tabs_are_out_of_the_sitemap(self):
        self.assertEqual([t for t, _ in pages.TABS], ["signals", "ground", "history", "context"])
        listed = [p for p in ["country/irq/", "country/irq/signals/", "iran/"]
                  if not re.fullmatch(r"country/[a-z]{3}/\w+/", p)]
        self.assertEqual(listed, ["country/irq/", "iran/"])


if __name__ == "__main__":
    unittest.main()
