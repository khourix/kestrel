"""Short names (shortnames.py): what a row says when its page already names the place."""
import csv
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import shortnames as N  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
NAMES = {"Iran", "Israel", "Qatar", "Bahrain", "Ukraine"}


class Signals(unittest.TestCase):
    def test_the_place_the_source_and_the_scoring_go(self):
        for label, short in (("Internet reachability (probed networks), IR (IODA)", "Internet reachability (probed networks)"),
                             ("Israel equity ETF", "Israel equity ETF"),        # what the signal is about, not where
                             ("Internet outage reports, summed over Qatar, Bahrain (IODA)", "Internet outage reports")):
            self.assertEqual(N.signal(label, NAMES), short)

    def test_two_signals_of_a_theatre_never_share_a_name(self):
        rows = [("a", "Attacks in Iran (ACLED)"), ("b", "Attacks in Iran (UCDP)"), ("c", "Ships (GFW)")]
        got = N.signals(rows, NAMES)
        self.assertEqual(len(set(got.values())), 3)
        self.assertEqual(got["c"], "Ships")


class Places(unittest.TestCase):
    def test_every_name_too_long_for_a_row_has_a_short_one(self):
        with open(os.path.join(DATA, "countries.csv"), newline="", encoding="utf-8") as f:
            rows = {r["iso3"]: r["name"] for r in csv.DictReader(f)}
        self.assertTrue(set(N.PLACE) <= set(rows))
        for iso3, short in N.PLACE.items():
            self.assertLess(len(short), len(rows[iso3]), iso3)


if __name__ == "__main__":
    unittest.main()
